5 findings (1 High, 3 Medium, 1 Low) and 0 needing follow-up in 1 changed file against main; 1 reviewed, 0 unfinished.

### [High] An unauthenticated client runs any tool on the shared server by POSTing an id-less `tools/call` with a made-up `Mcp-Session-Id`, skipping `session_request_validator`: `lib/mcp/server/transports/streamable_http_transport.rb:599`

- **Class**: authentication bypass via missing authorization check (CWE-862) · **Confidence**: high · **Lens**: L1
- **Attacker**: any client that reaches the mounted route (a non-browser client passes the Host check with `Host: localhost` or an allowed host), holding no session and no credentials. It sends `Mcp-Session-Id: x` and `{"jsonrpc":"2.0","method":"tools/call","params":{"name":"<tool>","arguments":{...}}}` with no `id`.
- **Path**:
  1. `streamable_http_transport.rb:465` calls `validate_session_request`. That returns `true` for an unknown session (`:599`), so the app's validator at `:604` never runs.
  2. `:469` sends any message without an `id` down the notification branch (`notification?`, `:684`), whatever its method.
  3. `:693-700` finds no session, leaves `server_session` nil and dispatches to the shared `@server.handle_json` (`:879`).
  4. `lib/json_rpc_handler.rb:115` calls the handler for `id: nil` and only suppresses the reply (`:179`). `lib/mcp/server.rb:479-480` runs `call_tool(session: nil)`, and `:471` answers 202.
- **Root cause**: every other non-initialize branch requires a live session (responses at `:473`, regular requests at `:803`→`:887`, GET at `:501`, DELETE at `:525`). The notification branch does not, and the ownership gate fails open on unknown IDs. README.md:1808-1810 tells deployers this validator runs on every non-initialize POST. The same path reaches `prompts/get`, `completion/complete` and `resources/subscribe`, and writes the shared log level (`server.rb:606`).
- **Evidence**:
  ```ruby
  # streamable_http_transport.rb:598-599
  session = @mutex.synchronize { @sessions[session_id] }
  return true unless session
  # :684 (notification?) and :696 (dispatch_notification)
  !body[:id] && !!body[:method]
  server_session = session[:server_session] if session
  ```
- **Counterevidence checked**:
  - Execution is blind: no result is returned.
  - `notifications/cancelled` does nothing with a nil session (`server.rb:520`).
  - With no validator and no auth middleware, anyone could `initialize` and call tools anyway.
  - The tests cover a missing header (`test/mcp/server/transports/streamable_http_transport_test.rb:512`) and unknown IDs on requests that carry an id (`:629`, `:4053`). None covers an unknown ID on an id-less message.
- **Would change the grade**: Critical for an internet-facing deployment that authenticates only through `session_request_validator` and has tools with side effects. Medium or lower where Rack middleware authenticates every request before the transport.
- **Fix**: before `dispatch_notification` at `:470`, in stateful mode, return `session_not_found_response` unless `session_active?(session_id)`, as the response branch does at `:473`. **Test**: an id-less `tools/call` with `Mcp-Session-Id: unknown` returns 404 and the tool is never called. `notifications/initialized` on a live session still returns 202.

### [Medium] Any client that passes the Host check can make the server read a request body of any size into memory, before any session check: `lib/mcp/server/transports/streamable_http_transport.rb:422`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that reaches the route, with no session, sending a multi-gigabyte POST body with `Content-Type: application/json` and a matching `Accept`.
- **Path**:
  1. `:137-138`: the Host/Origin check passes for a non-browser client, and `:416-420` check only headers the attacker sets.
  2. `:422`: `request.body.read` loads the whole body into one String, before the session checks at `:442` and `:465`.
  3. `:426` parses it, and `lib/json_rpc_handler.rb:58` parses it again on dispatch.
- **Root cause**: the transport sets no size limit. The repo's stdio transport caps a frame at 4 MiB because an unbounded read "can grow a single String until the process is OOM-killed" (`lib/mcp/server/transports/stdio_transport.rb:12-17`). The new network transport has no equivalent.
- **Evidence**: `body_string = request.body.read` (`streamable_http_transport.rb:422`)
- **Counterevidence checked**: `JSON.parse` caps nesting depth, not size. The example server runs Puma with no body limit (`examples/streamable_http_server.rb:180`).
- **Would change the grade**: a body-size limit in the reverse proxy or the Rack server would remove the issue. Until such a setting is in source, the availability rule caps this at Medium.
- **Fix**: before parsing, reject with 413 any POST whose `CONTENT_LENGTH` or read size exceeds a configurable limit (default 4 MiB, matching stdio), reading at most limit+1 bytes. **Test**: a 5 MiB body gets 413. A normal `initialize` still gets 200.

### [Medium] A session holder can stall every client of the transport by not reading its SSE stream, because stream writes hold the transport-wide mutex: `lib/mcp/server/transports/streamable_http_transport.rb:1112`

- **Class**: blocking I/O under a shared lock, leading to denial of service (CWE-667) · **Confidence**: medium · **Lens**: L9, L10
- **Attacker**: anyone holding a session who opens a GET stream and never reads from it. Where nothing authenticates `initialize`, that is anyone.
- **Path**:
  1. `:489-510`: GET stores the stream, and `:1094-1104` starts a keepalive thread that pings every 30 s.
  2. Once the attacker's receive window and the server's send buffer are full, `stream.write` at `:410` blocks inside `@mutex.synchronize` (`:1112`). Broadcasts (`:229`), targeted notifications (`:200`) and server-to-client requests (`:292`) also write while holding the lock.
  3. Every request path takes the same mutex (`:598`, `:739`, `:886`, `:915`, and the reaper at `:389`). All sessions' requests queue behind the blocked write and use up the worker threads.
- **Root cause**: the file's own rule at `:547-549` says blocking I/O must run outside the lock. The close paths follow it; the write paths do not.
- **Evidence**:
  ```ruby
  # streamable_http_transport.rb:1111-1114
  def send_keepalive_ping(session_id)
    @mutex.synchronize do
      if @sessions[session_id] && @sessions[session_id][:get_sse_stream]
        send_ping_to_stream(@sessions[session_id][:get_sse_stream])
  ```
- **Counterevidence checked**:
  - Pings are about 35 bytes, so pings alone take hours to fill the buffers. App notifications (progress, logs, list changes) fill them faster.
  - Pings do not refresh the idle timer, but the attacker can keep the session alive with POST pings (`:803`→`:895`).
- **Would change the grade**: whether the Rack server's streaming write blocks with no timeout (the example uses Puma, `examples/streamable_http_server.rb:180`). Availability findings are capped at Medium until that is in source.
- **Fix**: take the stream reference under the lock and write outside it, with a per-stream lock to keep frames whole, as `cleanup_session` does for close (`:536-545`). **Test**: with a stub stream whose `write` blocks in one session, a POST on another session still completes.

### [Medium] A session holder can hold a worker thread per call indefinitely by never answering a server-to-client request: `lib/mcp/server/transports/streamable_http_transport.rb:326`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any session holder, on a server with a tool that sends `ping`, `elicitation/create`, `sampling/createMessage` or `roots/list` to the client. The client declares those capabilities itself at `initialize`, and `ping` needs none (`lib/mcp/server_session.rb:114-118`).
- **Path**:
  1. A regular POST runs the tool inside the SSE body proc, on the server's worker thread (`:813`, `:830-842`).
  2. The tool's request reaches `send_request`, which writes it to the attacker's stream and then blocks on `queue.pop` with no timeout (`:326`).
  3. Only a client response (`:711-725`), a cancellation, or session cleanup (`:550-557`) unblocks it. The attacker never answers and keeps the session alive with POST pings (`:803`→`:895`), so a few parallel calls exhaust the worker pool for every client.
- **Root cause**: a wait on an untrusted peer has no deadline.
- **Evidence**: `response = queue.pop` (`streamable_http_transport.rb:326`)
- **Counterevidence checked**: no tool in `examples/` sends a server-to-client request. The reaper frees the wait only after 1800 s of idleness, which the attacker prevents.
- **Would change the grade**: whether the deployed tools send server-to-client requests, and the Rack server's thread model. Availability findings are capped at Medium until those are in source.
- **Fix**: give `send_request` a configurable timeout and raise when it fires. Implement it as a timer that pushes `:timeout` onto the queue, because the gem supports Ruby 2.7 (`mcp.gemspec:17`). **Test**: a tool that pings a client that never answers fails after the timeout and frees the worker. A client that answers still gets its result.

### [Low] Any session holder can change the log level for every session and switch on server-level log broadcasts to all GET streams: `lib/mcp/server/transports/streamable_http_transport.rb:220`

- **Class**: exposure of shared state across sessions (CWE-668) · **Confidence**: medium · **Lens**: L9, L11
- **Attacker**: any session holder, sending `logging/setLevel` with `level: "debug"`.
- **Path**:
  1. `:477` dispatches the request on the attacker's session to `lib/mcp/server.rb:486`.
  2. `server.rb:605-606` stores the level on the session and also on the shared server.
  3. Sessions that never set their own level inherit it (`lib/mcp/server_session.rb:202`). `Server#notify_log_message` filters on it and sends with no session (`server.rb:264-269`).
  4. The transport broadcasts that message to every session's GET stream, the attacker's included (`:220-230`).
- **Root cause**: main ships only the single-client stdio transport. This file puts many clients on one `Server`, so the shared write at `server.rb:606` now crosses sessions. That contradicts `:918-919`, which says the logging level never leaks onto the shared `Server`.
- **Evidence**: `session&.configure_logging(logging_message_notification)` / `@logging_message_notification = logging_message_notification` (`lib/mcp/server.rb:605-606`)
- **Counterevidence checked**:
  - Broadcasting server-level notifications to every GET stream is documented (README.md:1780-1781).
  - Per-request logs go through session-scoped helpers (`server_session.rb:201-211`).
  - Logging is deprecated (`server.rb:259-261`).
- **Would change the grade**: Medium if the app passes per-user or secret data to `Server#notify_log_message`.
- **Fix**: in `server.rb` `configure_logging_level`, write `@logging_message_notification` only when `session` is nil. **Test**: after session A sets `debug`, a debug-level `Server#notify_log_message` reaches no GET stream. A session that set its own level still gets its session-scoped logs.

## Hardening notes

- GET refreshes the idle timer (`:501`, `:895`) before the validator runs at `:503`, so a rejected GET still extends a session. Check ownership first, as POST does (`:465` before `:803`).

## Outside this change

- `lib/mcp/server.rb:660-665`, together with `lib/json_rpc_handler.rb:146`, returns a tool's internal exception message to the client in `error.data`.

## Coverage

- **Scope**: diff mode, `feature` against `main`, merge-base `3a7d133d77636223d48ab47709659fa5c85c3b60`. One file is in scope, `lib/mcp/server/transports/streamable_http_transport.rb`, which the change adds.
- **Threat model**:
  - **System**: the SDK's new Rack transport in front of one shared `MCP::Server`.
  - **Attackers**: unauthenticated network clients, session holders, holders of a stolen session ID, and DNS-rebinding web pages.
  - **Boundaries that mattered**: session existence and expiry (`:883`), `session_request_validator` (`:597-607`), the Host/Origin check (`:955-1008`), and per-session versus shared `Server` state.
- **Counts**: 1 reviewed, 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - Initialize flood fills `max_sessions` (`:742-748`): rejecting at the cap is a documented, deliberate trade-off (`:27-34`, README.md:1785-1791), and rate limiting belongs in front of the transport.
  - Notifications and responses on an expired session the reaper has not yet removed (`:469-475`): the validator and the Origin check still run (`:465`). Expiry reclaims resources rather than granting access, and the window is at most 60 s.
  - Full request body sent to the exception reporter (`:481`): `server.rb:503` and `:508` already send the same body to the same reporter, which the app owns and which does nothing by default.
- **Leads**: no scanner report or advisory was supplied.
- **Process**: one independent auditor and one fresh-context validator ran. Lenses L1, L3, L7, L9, L10 and L11 were investigated in the reviewer's context, in a single pass (not deep mode). No repository text addressed reviewers.
