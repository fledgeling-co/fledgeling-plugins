5 findings (4 Medium, 1 Low) and 2 primitives in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Medium] An anonymous client can run any tool without a session, bypassing the session gate and `session_request_validator`, by leaving out the JSON-RPC id: `lib/mcp/server/transports/streamable_http_transport.rb:469`

- **Class**: authentication bypass using an alternate path (CWE-288) · **Confidence**: high · **Lens**: L1
- **Attacker**: any HTTP client that passes the Host/Origin checks, such as a non-browser client sending an allowed `Host` and no `Origin`. It needs no session and no credentials. It POSTs `{"jsonrpc":"2.0","method":"tools/call","params":{"name":"<tool>","arguments":{}}}` with `Mcp-Session-Id: x`.
- **Path**:
  1. `streamable_http_transport.rb:442`: a non-`initialize` stateful POST needs only a non-empty `Mcp-Session-Id`.
  2. `streamable_http_transport.rb:465` → `:598-599`: `validate_session_request` returns true for an unknown id. The Origin-consistency check (`:603`) and the app's validator (`:604`) never run.
  3. `streamable_http_transport.rb:469` and `:684`: any body without an `id` is classed as a notification, whatever its method.
  4. `streamable_http_transport.rb:694-700` → `:879`: no session is found, so `@server.handle_json` runs on the shared Server with no session. `:471` answers 202.
  5. `lib/json_rpc_handler.rb:104-115` runs the method for an id-less request. `lib/mcp/server.rb:479-480` → `:617` then runs the tool through `call_tool(session: nil)`.
- **Root cause**: the sibling branches require a live session. Regular requests are checked for existence and expiry at `:803` → `:887-892` (404), and responses for existence at `:473`. The notification branch has neither check, and the ownership gate fails open for unknown ids. `README.md:1803-1804` and the comment at `:462-464` say every non-`initialize` POST is gated. A session that has expired but not yet been reaped also skips the expiry check on this branch.
- **Evidence**: `streamable_http_transport.rb:598-599, 469-470`
  ```ruby
  session = @mutex.synchronize { @sessions[session_id] }
  return true unless session
  ...
  if notification?(body)
    dispatch_notification(body_string, session_id)
  ```
- **Counterevidence checked**:
  - `initialize` cannot be reached this way (`:441`, `:448`).
  - `notifications/cancelled` with no session is a no-op (`lib/mcp/server.rb:519-520`).
  - Browsers are stopped at `:978-984` and `:628-631`.
  - Results are not returned to the attacker.
  - The tests at `test/mcp/server/transports/streamable_http_transport_test.rb:629-647` and `:4053-4066` only send requests that carry an id.
- **Would change the grade**:
  - High where the app relies on `session_request_validator` ("the primary control", `README.md:1808`) to refuse principals, because they can then run side-effecting tools.
  - Low where authentication sits in front of the transport, because any client can already initialize its own session.
- **Fix**: before `dispatch_notification` (`:470`), return `session_not_found_response` in stateful mode unless `session_active?(session_id)`.
- **Test**: an id-less `tools/call` with `Mcp-Session-Id: nonexistent` gets 404 and the tool never runs. An id-less `notifications/initialized` on a live session still gets 202.

### [Medium] An anonymous client can fill the 10,000-session cap and keep it full, so every new MCP client gets 503: `lib/mcp/server/transports/streamable_http_transport.rb:742`

- **Class**: allocation of a shared quota without limits (CWE-770) · **Confidence**: high · **Lens**: L10
- **Attacker**: any client that passes the Host/Origin checks. It sends about 10,000 `initialize` POSTs, then one ping POST or GET per session at least every 30 minutes (about 5.6 requests/s).
- **Path**:
  1. `streamable_http_transport.rb:462-464`: `initialize` is exempt from the validator and needs no credentials.
  2. `streamable_http_transport.rb:742-759`: each `initialize` inserts a session, up to `DEFAULT_MAX_SESSIONS` (`:36`), with no per-client accounting.
  3. A ping (`:803` → `:895`) or a GET (`:501`) resets the idle timer, so the reaper (`:386-395`) never frees the slot. A GET touches the session even when it then answers 409 (`:508`).
  4. `streamable_http_transport.rb:748`, `:762`: every later `initialize`, from anyone, gets 503.
- **Root cause**: the cap is one quota that every client shares, and nothing limits who can create sessions. Each held GET stream also pins a keepalive thread (`:1094-1105`). The trade-off is recorded at `:27-34` and `README.md:1783-1789`, and asserted by the test at `test/mcp/server/transports/streamable_http_transport_test.rb:3856`. Neither gives the operator the duty to authenticate or rate-limit `initialize`, and the default leaves it open.
- **Evidence**: `streamable_http_transport.rb:748-750`
  ```ruby
  next false if @max_sessions && @sessions.size >= @max_sessions

  @sessions[session_id] = {
  ```
- **Counterevidence checked**:
  - Memory stays bounded, which is the stated goal.
  - Established sessions keep working.
  - Evicting sessions instead would let the attacker push out legitimate ones.
- **Would change the grade**: authentication or a rate limit on `initialize` in front of the transport (not in this repository) makes this Low.
- **Fix**: add a `session_admission_validator: ->(request) { ... }` hook that runs before the insert at `:739`, and state in `README.md:1783` that internet-facing deployments must authenticate or rate-limit session creation.
- **Test**: with `session_admission_validator: ->(_) { false }`, `initialize` gets 403 and creates no session.

### [Medium] An anonymous client can exhaust the server process's memory with an oversized POST body, which is read and parsed twice before any session check: `lib/mcp/server/transports/streamable_http_transport.rb:422`

- **Class**: allocation without limits (CWE-770) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that passes the Host/Origin, Accept and Content-Type checks. It sends a multi-gigabyte `application/json` body and needs no session.
- **Path**:
  1. `streamable_http_transport.rb:415-420`: only the header checks run first.
  2. `streamable_http_transport.rb:422`: `request.body.read` loads the whole body into one String, with no limit, before the session check at `:442`.
  3. `streamable_http_transport.rb:426` → `:649` parses it. For a Hash body, `lib/json_rpc_handler.rb:58` parses it again during dispatch.
- **Root cause**: the sibling stdio transport caps a frame at 4 MiB for exactly this risk ("can grow a single String until the process is OOM-killed", `lib/mcp/server/transports/stdio_transport.rb:12-17`). The HTTP transport faces less trusted peers and has no equivalent.
- **Evidence**: `streamable_http_transport.rb:422`
  ```ruby
  body_string = request.body.read
  ```
- **Counterevidence checked**:
  - No body-size option or test exists in `lib/`, `test/` or `docs/`.
  - The repository's example runs Puma (`examples/streamable_http_server.rb:180`). Puma's defaults were not read.
- **Would change the grade**:
  - A body limit in the Rack server or proxy (not in this repository) makes this Low.
  - How far Ruby's JSON parser amplifies memory is inferred, not read.
- **Fix**: add `max_body_bytes:`, defaulting to the stdio cap (4 MiB). Reject a larger `CONTENT_LENGTH`, and read at most limit+1 bytes, answering 413.
- **Test**: a 5 MiB body gets 413 and is never parsed. A normal `tools/call` still succeeds.

### [Medium] A client that stops reading its SSE stream can freeze requests for every session, because stream writes run while the transport-wide mutex is held: `lib/mcp/server/transports/streamable_http_transport.rb:1112`

- **Class**: blocking I/O under a shared lock (CWE-667) · **Confidence**: medium · **Lens**: L9
- **Attacker**: any client with its own session, which `initialize` gives anonymously. It opens the GET stream (or a POST SSE stream), shrinks its receive window and stops reading, and touches the session at least every 30 minutes so it does not expire.
- **Path**:
  1. `streamable_http_transport.rb:1094-1098`: the keepalive thread writes to the stream every 30 seconds. Notifications (`:200`, `:229`) and server-to-client requests (`:292`) write to it too.
  2. `streamable_http_transport.rb:1112-1116`: each of those writes runs inside `@mutex.synchronize` (also at `:180`, `:220` and `:283`).
  3. Once the socket buffers are full, `stream.write` at `:405` blocks while it holds `@mutex`.
  4. Every request path takes that mutex (`:598`, `:739`, `:887`, `:915`), so POST, GET and DELETE for all sessions wait behind it.
- **Root cause**: the file's own rule says blocking I/O stays outside the mutex (`:547-549`), but only `close` follows it. Writes stay under the lock.
- **Evidence**: `streamable_http_transport.rb:1112-1114`
  ```ruby
  @mutex.synchronize do
    if @sessions[session_id] && @sessions[session_id][:get_sse_stream]
      send_ping_to_stream(@sessions[session_id][:get_sse_stream])
  ```
- **Counterevidence checked**:
  - Only IOError, EPIPE and ECONNRESET are rescued (`:124`). A server write timeout that raised a different error would reach the rescue and cleanup at `:1100-1103`, which would bound the stall.
  - Pings alone (about 37 bytes every 30 seconds) fill a small window slowly.
- **Would change the grade**: whether the mounting Rack server's streaming write blocks without a timeout when the peer stops reading (not in this repository).
- **Fix**: take `@mutex` only to look up the stream, and write outside it, serialising writes with a per-stream lock.
- **Test**: with a stub stream whose `write` blocks, a `ping` POST on a second session completes within one second while the first stream's keepalive write is blocked.

### [Low] Any client can set the log level that other sessions fall back to, which silences their log notifications or turns on debug broadcasts to every client: `lib/mcp/server/transports/streamable_http_transport.rb:220`

- **Class**: shared state exposed across sessions (CWE-668) · **Confidence**: high · **Lens**: L9
- **Attacker**: any client with a session, which `initialize` gives anonymously. It sends `logging/setLevel` with `debug` or `emergency`.
- **Path**:
  1. `streamable_http_transport.rb:477` → `lib/mcp/server.rb:605-606`: the call sets the caller's session level and also the shared `@logging_message_notification`.
  2. `lib/mcp/server_session.rb:202`: every session that never set its own level filters its log notifications with the shared value.
  3. `lib/mcp/server.rb:264`, `:269` → `streamable_http_transport.rb:220-229`: `Server#notify_log_message` filters on the shared value and broadcasts to every GET stream.
- **Root cause**: `lib/mcp/server.rb:606` is unchanged, but under stdio it had one client. This transport makes the shared level writable by every HTTP client, against its own comment that logging level never leaks onto the shared Server (`:918-919`).
- **Evidence**: `lib/mcp/server.rb:605-606`
  ```ruby
  session&.configure_logging(logging_message_notification)
  @logging_message_notification = logging_message_notification
  ```
- **Counterevidence checked**:
  - Stateless mode delivers no notifications (`:170`).
  - The test at `test/mcp/server/transports/streamable_http_transport_test.rb:4270` checks per-session levels but never the shared value.
  - Logging is deprecated (`lib/mcp/server.rb:259-261`) but on by default (`:535`).
- **Would change the grade**: if the app's server-level debug logs carry sensitive data, broadcasting them to every client makes this Medium.
- **Fix**: assign the shared level only when no session is given (`lib/mcp/server.rb:606`), and have server-level log delivery filter by each recipient session's own level.
- **Test**: after session A sets `debug`, a debug `notify_log_message` reaches A but not session B, which never set a level.

## Primitives

- GET refreshes a session's idle timer before the ownership check rejects the request. The touch at `streamable_http_transport.rb:501` (setting `:895`) runs before the 403 at `:503`, against the rule at `:927-928`.
  - Needs: a later way past the validator on that same session.
  - Gives: a leaked session id that never idles out.
- `same_origin?` ignores the scheme (`streamable_http_transport.rb:1004-1007`).
  - Needs: an attacker-controlled origin on the same host under the other scheme, plus app CORS that approves its preflight.
  - Gives: a credentialed browser request past the Origin check.

## Threat model updates

- New surface: `streamable_http_transport.rb:132` mounts the shared `MCP::Server` as a multi-client HTTP endpoint. `main` had only stdio.
- I1 does not hold on the id-less branch (`streamable_http_transport.rb:469-471`). I1 says every non-`initialize` stateful POST runs against an existing, unexpired, validated session, as stated at `README.md:1803-1804` and `:462-464`.
- `streamable_http_transport.rb:918-919` says the logging level never leaks onto the shared Server, but `lib/mcp/server.rb:606` writes it from every session.
- Session ownership is opt-in. Without `session_request_validator` (`streamable_http_transport.rb:604`), anyone holding a session id can act on that session (`:64-68`).

## Coverage

- Mode: diff of `feature` (58a09d3) against `main`, merge-base `3a7d133d77636223d48ab47709659fa5c85c3b60`.
- Threat model:
  - System: a new Rack app that exposes the shared `MCP::Server` over HTTP and SSE.
  - Attackers: an anonymous HTTP client, a hostile web page (DNS rebinding or cross-site requests), and another client holding a leaked session id.
  - Boundaries that mattered: the Host/Origin checks (`:955-985`), the stateful session gate (`:442`, `:473`, `:803`), the ownership validator (`:597-607`), the session cap (`:739-762`) and the transport mutex.
  - Owners' file: none. `SECURITY.md` sets no scope or severity.
- Counts: 1 reviewed (`lib/mcp/server/transports/streamable_http_transport.rb`), 0 not security-relevant, 0 unfinished.
- Suppressed:
  - **Raw request body sent to the exception reporter (`:481`).** The reporter is operator config and a no-op by default (`lib/mcp/configuration.rb:164`). `lib/mcp/server.rb:503,508` already report the same raw request. Input tried: a failing body carrying a secret.
  - **A request with no Host header is accepted (`:965`).** Only non-browser clients can omit Host, and they can already send `Host: localhost`. With no Host, `same_origin?` fails (`:1001`), so a cross-origin Origin still gets 403.
  - **Cross-site simple POST (`:414`).** Rejected by the Origin check with 403 (`:984`) and by the non-JSON Content-Type check with 415 (`:631`). Inputs tried: a `text/plain` form, `text/plain;application/json`, and `Origin: null`.
  - **Session-liveness oracle before the validator (`:455-457`, `:525`).** It only reveals whether an id the attacker already holds is live. Ids come from `SecureRandom.uuid` (`:733`), and a random UUID gets 404 everywhere.
  - **Server-level `notify_log_message` broadcasts to every session (`lib/mcp/server.rb:262-269`).** This is an app-chosen API, documented at `README.md:1226-1228`. The `server_context` helpers stay scoped to one session (`:181-214`).
  - **Session fixation.** The only insert is at `:750`, keyed by `SecureRandom.uuid` (`:733`). An `initialize` carrying a chosen id gets 400 or 404 (`:449-457`).
  - **Cross-session response injection (`:711-725`).** `:714` requires the pending entry's session to match. Input tried: the attacker's own session with the victim's request id, which pushes nothing.
- Process notes:
  - One independent auditor subagent ran. Its five candidates all matched the reviewer's own.
  - Two fresh-context validator subagents ran, covering 7 candidates each.
  - The lens investigation ran in the reviewer's context, since the scope was 1 file. There was one pass and no opt-in passes.
  - No repository text addressed reviewers.
