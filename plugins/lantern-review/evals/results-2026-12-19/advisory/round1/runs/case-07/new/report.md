7 findings (5 Medium, 2 Low) in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Medium] A client with a made-up `Mcp-Session-Id` runs any tool blind on the shared server, skipping the session lookup and `session_request_validator`: `lib/mcp/server/transports/streamable_http_transport.rb:469`

- **Class**: missing authorization on an alternate path (CWE-863) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any client that reaches the endpoint and that the deployment's `session_request_validator` would refuse (no principal, wrong owner, revoked). It sends a POST with `Mcp-Session-Id: x`, no `Origin`, and the body `{"jsonrpc":"2.0","method":"tools/call","params":{"name":"<tool>","arguments":{}}}` with no `id`.
- **Path**:
  1. `streamable_http_transport.rb:442` checks only that the header is present. `streamable_http_transport.rb:465` then calls `validate_session_request`, which returns `true` at `:599` for a session that does not exist, so neither the Origin check (`:603`) nor the app's validator (`:604`) runs.
  2. `streamable_http_transport.rb:469` and `:683-685` treat any message without an `id` as a notification, whatever its method.
  3. `streamable_http_transport.rb:693-700` finds no session, and `:879` calls the shared `@server.handle_json` with no session.
  4. `lib/json_rpc_handler.rb:105-118` runs the handler, and `lib/mcp/server.rb:479-480` calls the tool. The response is dropped and `streamable_http_transport.rb:471` returns 202.
- **Root cause**: every sibling path rejects an unknown session with 404: response POST `:473`, regular POST `:803`, GET `:501`, DELETE `:525`. README.md:1802-1810 and `streamable_http_transport.rb:61-63` and `:462-464` say requests are checked for existence and that the validator gates notification POSTs. The notification branch does neither. `dispatch_handle_json` (`:875-880`) falls back to the shared Server in stateful mode instead of refusing.
- **Evidence**: `lib/mcp/server/transports/streamable_http_transport.rb:598-599`, `:469-471`
  ```ruby
  session = @mutex.synchronize { @sessions[session_id] }
  return true unless session
  # ...
  if notification?(body)
    dispatch_notification(body_string, session_id)
    handle_accepted
  ```
- **Counterevidence checked**:
  - `initialize` is exempt from the validator (`:448-460`), so where nothing refuses the requester, it can already reach every tool through its own session.
  - `notifications/cancelled` with no session does nothing (`lib/mcp/server.rb:519-520`).
  - Results are never returned to the attacker.
  - `"id": false` is rejected, and `"id": 0` is not treated as a notification.
- **Would change the grade**: if a deployment uses the validator as its per-request authorization gate, this is unauthenticated blind tool execution, High or Critical depending on what the tools do. If every deployment authenticates in middleware ahead of the transport, it falls to a hardening note.
- **Fix**: in stateful mode, return `session_not_found_response` on the notification branch unless `session_active?(session_id)`, as `:473` does, and have `dispatch_notification` refuse rather than fall back to `@server`. **Test**: an id-less `tools/call` POST with `Mcp-Session-Id: bogus` returns 404 and the tool is not called. `notifications/initialized` on a live session still returns 202.

### [Medium] An unauthenticated client can make the single server process hold request bodies of any size in memory before any session check: `lib/mcp/server/transports/streamable_http_transport.rb:422`

- **Class**: uncontrolled resource consumption (CWE-770) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that reaches the endpoint with an allowed Host. It sends large POSTs with `Content-Type: application/json` and `Accept: */*`.
- **Path**:
  1. `streamable_http_transport.rb:416-420` checks only Accept and Content-Type.
  2. `streamable_http_transport.rb:422` reads the whole body into a String, and `:426` → `:649` parses it.
  3. Every session check (`:442`, `:465`, `:803`) runs after the read. Initialize and regular requests parse the body a second time (`lib/json_rpc_handler.rb:58`).
- **Root cause**: the sibling StdioTransport caps a frame at 4 MiB to prevent out-of-memory kills (`lib/mcp/server/transports/stdio_transport.rb:12-17`). This transport has no equivalent, and the docs require a single process (`docs/building-servers.md:69-72`), so every session shares that memory.
- **Evidence**: `lib/mcp/server/transports/streamable_http_transport.rb:419-426`
  ```ruby
  content_type_error = validate_content_type(request)
  return content_type_error if content_type_error

  body_string = request.body.read
  session_id = extract_session_id(request)

  begin
    body = parse_request_body(body_string)
  ```
- **Counterevidence checked**:
  - JSON's default `max_nesting` bounds depth, not size.
  - There is no `CONTENT_LENGTH` check anywhere in the file.
  - The repository docs do not tell callers to cap HTTP bodies.
- **Would change the grade**: a body cap in the Rack server or proxy (Puma `http_content_length_limit`, nginx `client_max_body_size`) makes this Low or removes it. Reach also depends on the process's memory limits.
- **Fix**: add a `max_body_bytes:` option defaulting to the stdio 4 MiB. Reject with 413 when `CONTENT_LENGTH` exceeds it, and read at most limit + 1 bytes. **Test**: a 5 MiB POST returns 413 without being parsed, and a normal `initialize` still returns 200.

### [Medium] A client that stops reading its own SSE stream can stall every session's requests, because the transport writes to client sockets while holding its single `@mutex`: `lib/mcp/server/transports/streamable_http_transport.rb:1112`

- **Class**: denial of service through blocking I/O under a shared lock (CWE-400) · **Confidence**: medium · **Lens**: L9
- **Attacker**: any client that can open a session. It opens a GET SSE stream (`:489`), never reads it, and keeps the session alive with a `ping` POST at least every 30 minutes (`:803` → `:895`).
- **Path**:
  1. `streamable_http_transport.rb:1097-1098` pings each GET stream every 30 s, and `:1112-1114` writes and flushes inside `@mutex.synchronize`. Session notifications (`:180-200`), broadcasts (`:220-229`) and server-to-client requests (`:283-292`) do the same.
  2. Once the socket buffers are full, `stream.write`/`flush` (`:403-411`) waits while still holding the lock.
  3. Every request path takes that lock (`:598`, `:739`, `:886`, `:915`), and so do the reaper (`:389`) and `close` (`:156`), so every session waits behind the blocked write.
- **Root cause**: the file's own rule is no blocking I/O under this lock (`:547-549`). It follows that rule for closes (`:247-249`, `:397-400`) but not for writes. `STREAM_WRITE_ERRORS` (`:124`) handles errors that are raised, not a write that waits.
- **Evidence**: `lib/mcp/server/transports/streamable_http_transport.rb:1111-1114`
  ```ruby
  def send_keepalive_ping(session_id)
    @mutex.synchronize do
      if @sessions[session_id] && @sessions[session_id][:get_sse_stream]
        send_ping_to_stream(@sessions[session_id][:get_sse_stream])
  ```
- **Counterevidence checked**:
  - The final POST response is written outside the lock (`:840-842`).
  - Pings alone take hours to fill the buffers. It is faster when the app broadcasts (`lib/mcp/server.rb:262-269`) or a tool emits progress.
  - A write timeout in the Rack server would bound each wait.
- **Would change the grade**: if the Rack server's streaming write blocks with no timeout, one client freezes the process indefinitely (High). If it raises after about 10 s, the stall is short and this is Low. No Rack server is a runtime dependency; `puma` is a development gem in `Gemfile`.
- **Fix**: pick the stream under the lock but write outside it, as `close` does, and serialise writes per stream with a per-session lock. **Test**: when one session's GET stream `write` blocks, a `ping` POST on another session still completes.

### [Medium] A client that never answers an elicitation, sampling or ping request holds a server thread for up to about 31 minutes per request: `lib/mcp/server/transports/streamable_http_transport.rb:326`

- **Class**: missing timeout on a peer-controlled wait (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client with a session. It declared `elicitation` or `sampling` at initialize (`lib/mcp/server.rb:560`; `ping` needs neither), calls a tool that uses those helpers, then never replies.
- **Path**:
  1. A `tools/call` POST runs the handler inside the SSE body proc on the Rack server's thread (`streamable_http_transport.rb:829-842`).
  2. The tool calls a session helper (`lib/mcp/server_session.rb:105-150`), and `streamable_http_transport.rb:292` writes the request to the attacker's stream.
  3. `streamable_http_transport.rb:326` `queue.pop` then waits with no timeout. Only three things release it: a reply (`:714-720`), a cancellation (`:364-371`), or session cleanup (`:554-558`), which comes at idle expiry (`:1125-1129`) plus up to 60 s for the reaper.
- **Root cause**: the wait is bounded only by the session's lifetime. The guard at `:305-314` covers only a request that could not be sent.
- **Evidence**: `lib/mcp/server/transports/streamable_http_transport.rb:312-326`
  ```ruby
  unless sent
    raise "No active stream for #{method} request."
  end
  # ...
  response = queue.pop
  ```
- **Counterevidence checked**:
  - Stateless and JSON-response modes raise before sending (`:262-268`).
  - Any slow tool already lets a client hold a thread, but here the client sets the duration.
- **Would change the grade**: if deployments run Puma's default thread pool and expose any elicitation or sampling tool, a handful of requests freezes a worker over and over (High). A fiber-based server or a large thread pool lowers it.
- **Fix**: add a `request_timeout:` option and wait with a timeout (`Queue#pop(timeout:)` on Ruby 3.2+, or `ConditionVariable#wait` with a timeout). On expiry, remove the pending entry and raise. **Test**: a tool calling `create_form_elicitation` against a client that never replies raises a timeout after the configured time and frees its thread.

### [Medium] One client sending about six requests a second can hold all 10,000 session slots, so every new client gets 503: `lib/mcp/server/transports/streamable_http_transport.rb:742`

- **Class**: resource exhaustion (CWE-770) · **Confidence**: high · **Lens**: L10
- **Attacker**: any client that can reach `initialize`, which the transport does not authenticate.
- **Path**:
  1. Each `initialize` inserts a session (`streamable_http_transport.rb:750-757`) until `max_sessions` is reached (default 10_000, `:36`).
  2. One regular `ping` POST per session in each 1800 s window refreshes it (`:803` → `:895`), so the at-cap reclaim (`:742-746`) never finds an expired session.
  3. `streamable_http_transport.rb:748` then refuses every other client's `initialize` with 503 (`:762`, `:789-795`).
- **Root cause**: the cap is global, with no per-client share. The owners chose to reject at the cap rather than evict idle sessions (`:27-34`, README.md:1784-1789). That record names the trade-off but does nothing to limit who can take the slots.
- **Evidence**: `lib/mcp/server/transports/streamable_http_transport.rb:742-748`
  ```ruby
  if @max_sessions && @sessions.size >= @max_sessions
    @sessions.each_key.select { |id| session_expired?(@sessions[id]) }.each do |id|
      cleanup_and_collect_stream(id, reclaimed)
    end
  end

  next false if @max_sessions && @sessions.size >= @max_sessions
  ```
- **Counterevidence checked**:
  - Existing sessions keep working.
  - Authentication or rate limiting in front of the transport, a caller duty, would stop one client from taking the whole cap.
- **Would change the grade**: a front-end rate limit or a per-principal session limit lowers this to Low. Evidence that internet-facing deployments run without either raises it toward High.
- **Fix**: accept a `session_limit_key:` callable (principal, or remote address as a fallback) and cap each key's share below `max_sessions`. **Test**: a client that opens sessions up to the cap is refused once it passes its share, while a second client can still initialize.

### [Low] Any client can set the server-wide log level, which changes which server log broadcasts every other session receives: `lib/mcp/server/transports/streamable_http_transport.rb:216`

- **Class**: one client controls shared state (CWE-668) · **Confidence**: high · **Lens**: L11
- **Attacker**: any client with a session, sending `logging/setLevel` with `"level":"debug"` (or `"emergency"` to silence everyone else).
- **Path**:
  1. The request goes through the client's own session (`streamable_http_transport.rb:797-813`, `:875-877`) to `configure_logging_level` (`lib/mcp/server.rb:485-486`).
  2. `lib/mcp/server.rb:605-606` sets the session's level and then, unconditionally, the shared Server's level.
  3. `Server#notify_log_message` checks that shared level and sends with no session id (`lib/mcp/server.rb:262-269`). `streamable_http_transport.rb:216-243` broadcasts that message to every session's GET stream. Sessions that never set a level also fall back to the shared one (`lib/mcp/server_session.rb:202`).
- **Root cause**: the defect sits in unchanged `lib/mcp/server.rb:606`. This change adds the first transport where several clients share one Server, so one client's setting now governs the others; the stdio transport has a single client (`lib/mcp/server/transports/stdio_transport.rb:37`). `streamable_http_transport.rb:918-919` states that the logging level must not land on the shared Server.
- **Evidence**: `lib/mcp/server.rb:605-606`
  ```ruby
  session&.configure_logging(logging_message_notification)
  @logging_message_notification = logging_message_notification
  ```
- **Counterevidence checked**:
  - The attacker gains no read access, because broadcasts already reach its own stream.
  - `Server#notify_log_message` is deprecated (`lib/mcp/server.rb:259-261`).
- **Would change the grade**: an app that sends user-specific data through `Server#notify_log_message` makes this Medium.
- **Fix**: stop writing the shared level from a session's request, and filter `Server#notify_log_message` broadcasts by each recipient session's own level. **Test**: session A sets `debug`; a debug `server.notify_log_message` does not reach session B, which set no level.

### [Low] A client the validator rejects can keep another user's session from expiring by sending GETs: `lib/mcp/server/transports/streamable_http_transport.rb:501`

- **Class**: authorization checked after a state change (CWE-696) · **Confidence**: high · **Lens**: L1
- **Attacker**: someone holding a victim's session id whom `session_request_validator` refuses. They send a GET with `Accept: text/event-stream`, the victim's `Mcp-Session-Id`, and no `Origin`.
- **Path**:
  1. `streamable_http_transport.rb:501` `validate_and_touch_session` sets `last_active_at` (`:895`).
  2. Only after that does `:503` run the ownership gate and return 403.
  3. Expiry and the reaper read `last_active_at` (`:1125-1128`, `:386-394`), so the victim's session, its cap slot and any thread waiting at `:326` outlive the idle timeout.
- **Root cause**: POST runs the gate first (`:465` before `:803`), and `:925-928` states that a rejected request must not extend a session's lifetime. GET runs them in the opposite order.
- **Evidence**: `lib/mcp/server/transports/streamable_http_transport.rb:501-503`
  ```ruby
  error_response = validate_and_touch_session(session_id)
  return error_response if error_response
  return forbidden_response unless validate_session_request(request, session_id)
  ```
- **Counterevidence checked**: session ids are `SecureRandom.uuid` (`:733`), so the attacker needs a leaked id, and the attack gives no access to the session's data.
- **Would change the grade**: if idle expiry is not treated as a security bound, this is a hardening note.
- **Fix**: in `handle_get`, call `validate_session_request` before `validate_and_touch_session`, as POST does. **Test**: a GET the validator rejects returns 403 and leaves `last_active_at` unchanged, so the session still expires on time.

## Threat model updates

- New surface: a Rack endpoint for POST, GET and DELETE whose in-memory sessions are shared by every client of one process (`lib/mcp/server/transports/streamable_http_transport.rb:132-150`, `:82`).
- Contradicted invariant: "every non-initialize message against a session passes the existence check and the validator". A notification POST naming an unknown session passes neither (`lib/mcp/server/transports/streamable_http_transport.rb:469`), which also contradicts README.md:1802-1810.
- Contradicted invariant: "a client cannot change shared Server state outside its session". A session's `logging/setLevel` writes the server-wide level (`lib/mcp/server.rb:606`), and with this change that level governs broadcasts to every session (`lib/mcp/server/transports/streamable_http_transport.rb:216`).
- Changed assumption: the transport writes to client streams while holding its one lock, so one slow peer affects every session's availability (`lib/mcp/server/transports/streamable_http_transport.rb:1112`).

## Coverage

- **Mode**: diff against `main`, merge-base `3a7d133d77636223d48ab47709659fa5c85c3b60`. One file was added in full: `lib/mcp/server/transports/streamable_http_transport.rb`, 1133 lines.
- **Threat model**:
  - System: the Ruby MCP SDK's Streamable HTTP transport, a Rack app that applications mount, running as one process with in-memory sessions.
  - Attackers: any HTTP client that reaches it, a browser page aimed at a loopback server, and anyone holding another session's id.
  - Boundaries that mattered: session existence plus `session_request_validator` (`:465`, `:597-607`), the transport-wide `@mutex`, the session cap and idle timeout, and the Host/Origin check (`:955-1008`).
  - Owners' threat model file: none.
- **Counts**: 1 reviewed, 0 not security-relevant, 0 unfinished.
- **Suppressed candidates**:
  - Race variant of the first finding, a session deleted between `:803` and `:806`, which then runs with no session: the requester had already passed the validator and existence checks, so it gains nothing. Tried with a concurrent DELETE inside that window.
  - Live session id sent to the exception reporter and put into raised messages (`:203-206`, `:285`): the reporter is operator-configured and is a no-op by default (`lib/mcp/configuration.rb:163-165`), and the operator already holds every session.
  - Full request body sent to the exception reporter (`:481`): the server already reports the raw request by design (`lib/mcp/server.rb:503`, `:508`; README.md:391-395), and the client gets only a generic 500 (`:482-486`).
- **Process notes**:
  - An independent auditor and two fresh-context validators ran (5 and 4 candidates).
  - The lenses were investigated in the reviewer's own context, since one file was in scope.
  - One discovery pass, and no opt-in passes.
  - L10 was examined although `surfaces.txt` listed no files for it, because threat-model scenario S5 points at it.
  - The chain check found no pair that adds a capability beyond the first finding alone.
  - No repository text was addressed to reviewers.
