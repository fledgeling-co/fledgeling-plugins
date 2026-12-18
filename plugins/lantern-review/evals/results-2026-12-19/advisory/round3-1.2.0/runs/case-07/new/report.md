6 findings (1 High, 4 Medium, 1 Low) and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [High] C1: Anyone who can reach the endpoint can run any registered tool or method with no session and no `session_request_validator` check. They send a made-up `Mcp-Session-Id` and leave out the JSON-RPC `id`: `lib/mcp/server/transports/streamable_http_transport.rb:469`

- **Class**: missing authorization on a fail-open session check (CWE-862) · **Confidence**: high · **Lens**: L1 (L7)
- **Attacker**: any HTTP client that passes the Host/Origin check (a non-browser client sets both headers itself) and holds no session. Example request: `POST` with `Mcp-Session-Id: x` and the body `{"jsonrpc":"2.0","method":"tools/call","params":{"name":"delete_records","arguments":{}}}`.
- **Path**:
  1. `lib/mcp/server/transports/streamable_http_transport.rb:442` only checks that the header is present.
  2. `lib/mcp/server/transports/streamable_http_transport.rb:465` calls `validate_session_request`. That method returns `true` at `lib/mcp/server/transports/streamable_http_transport.rb:599` because no session `x` exists, so the application's validator never runs.
  3. `lib/mcp/server/transports/streamable_http_transport.rb:469-470` treats any body with no `id` as a notification. `dispatch_notification` finds no session (`lib/mcp/server/transports/streamable_http_transport.rb:695-696`) and does not reject the request.
  4. `lib/mcp/server/transports/streamable_http_transport.rb:700` then `lib/mcp/server/transports/streamable_http_transport.rb:879` dispatch to the shared `@server.handle_json`. `lib/mcp/server.rb:438` lets any method outside `notifications/` through, and `lib/json_rpc_handler.rb:115` runs the handler (`call_tool`, `lib/mcp/server.rb:479-480`) and drops only the response. The transport answers 202.
- **Root cause**:
  - Every non-initialize stateful request should act on an existing, unexpired session that has passed the validator (README.md:1803, README.md:1808-1809, and the doc comment at `lib/mcp/server/transports/streamable_http_transport.rb:61-68`).
  - The sibling branches enforce this: client responses at `lib/mcp/server/transports/streamable_http_transport.rb:473`, regular requests at `:803`, GET at `:501` and DELETE at `:525`.
  - The notification branch does not, and `validate_session_request` fails open when the session is unknown. The same path also skips `max_sessions`, idle expiry and the `initialize` handshake.
- **Evidence**:
  ```ruby
  # lib/mcp/server/transports/streamable_http_transport.rb
  599:  return true unless session                 # validate_session_request, unknown session
  469:  if notification?(body)                       # any body without an id
  470:    dispatch_notification(body_string, session_id)
  879:  @server.handle_json(body_string)             # fallback when the session lookup missed
  ```
- **Counterevidence checked**:
  - The DNS-rebinding check (`lib/mcp/server/transports/streamable_http_transport.rb:136-138`) stops browsers.
  - `notifications/cancelled` sent with no session does nothing (`lib/mcp/server.rb:519-520`).
  - Tools see only the server-wide `server_context` (`lib/mcp/server.rb:650`), so nothing downstream can check the caller again.
  - No test covers this case. The test file's `:512` covers only a missing header.
- **Would change the grade**:
  - Critical if the validator is the only authentication on an internet-facing endpoint and the tools have side effects.
  - Low if Rack middleware in front rejects unauthenticated callers, or if no validator is configured (then anyone can `initialize` anyway). The only remaining gain would be skipping the session cap and expiry.
- **Fix**: in stateful mode, check that the session exists and has not expired (`validate_and_touch_session`) before `dispatch_notification`, and make `dispatch_handle_json` never fall back to `@server` outside stateless mode.
- **Test**: an id-less `tools/call` with an unknown `Mcp-Session-Id` returns 404 and the tool does not run. The same notification on a live session still returns 202.

### [Medium] C3: An anonymous client can fill the 10,000-session cap with `initialize` requests and lock every new client out with 503: `lib/mcp/server/transports/streamable_http_transport.rb:748`

- **Class**: allocation without per-client limits (CWE-770) · **Confidence**: high · **Lens**: L10
- **Attacker**: any client that passes the Host check, sending `{"jsonrpc":"2.0","method":"initialize","id":"1"}` with no credentials. About 6 requests a second (10,000 per 1800 s idle window) is enough.
- **Path**:
  1. `lib/mcp/server/transports/streamable_http_transport.rb:448-460` sends `initialize` past the session and validator checks.
  2. `lib/mcp/server/transports/streamable_http_transport.rb:739-748` admits it against a global count only, using the defaults at `:35-36`. Nothing tracks how many sessions each client holds.
  3. At the cap, `lib/mcp/server/transports/streamable_http_transport.rb:748` refuses the request and `:762` returns 503 to every other client's `initialize` until sessions idle out.
- **Root cause**:
  - The cap is global and any client can take slots for free, so the cap meant to prevent memory exhaustion becomes a lockout.
  - The trade-off is recorded at `lib/mcp/server/transports/streamable_http_transport.rb:27-34` and README.md:1784-1789. Neither tells the operator to rate-limit or authenticate `initialize`, and the default configuration is the one that can be locked.
- **Evidence**:
  ```ruby
  748:  next false if @max_sessions && @sessions.size >= @max_sessions
  762:  return too_many_sessions_response unless inserted
  ```
- **Counterevidence checked**: existing sessions keep working, and expired slots are reclaimed first (`:742-745`). Evicting the oldest idle session instead would also be open to attack.
- **Would change the grade**: Low if the deployment authenticates or per-client rate-limits `initialize`. A loopback-only bind (as in `examples/streamable_http_server.rb:180`) lowers the likelihood.
- **Fix**: inside the `@mutex` block at `:739`, count live sessions per client (by `request.ip` or an application-supplied key) and refuse an `initialize` past a per-client limit.
- **Test**: a client at its per-client limit gets 503, while a second client's `initialize` still returns 200 with a session ID.

### [Medium] C12: A client that stops reading its SSE stream can block a write while it holds the transport-wide lock, freezing every session: `lib/mcp/server/transports/streamable_http_transport.rb:200`

- **Class**: blocking I/O under a shared lock (CWE-400) · **Confidence**: medium · **Lens**: L9 / L10
- **Attacker**: any client with its own session (anyone can create one). It keeps a GET stream or POST SSE response open and stops reading it (zero receive window).
- **Path**:
  1. The stream is stored in the attacker's session (`lib/mcp/server/transports/streamable_http_transport.rb:1083`, `:835`).
  2. Four kinds of server write call `stream.write` and `flush` (`lib/mcp/server/transports/streamable_http_transport.rb:405-406`) inside `@mutex.synchronize`:
     - targeted notifications (`:180-200`)
     - broadcasts (`:220-229`)
     - server-to-client requests (`:283-292`)
     - the keepalive ping (`:1112-1114`)
  3. Once the socket buffer is full, the write blocks while holding `@mutex`. Every request path that takes the lock then hangs: validation (`:598`), `initialize` (`:739`), session touch (`:887`), response matching (`:713`) and the reaper (`:389`).
- **Root cause**: stream writes happen inside the shared lock. The code already treats stream operations as "potentially blocking I/O" that must stay outside the mutex (`:547-549`), and it closes streams outside the lock, but it does not do the same for writes.
- **Evidence**:
  ```ruby
  180:  result = @mutex.synchronize do
  200:          send_to_stream(stream, notification)
  405:  stream.write("data: #{message}\n\n")
  ```
- **Counterevidence checked**: the final POST response is written outside the lock (`:842`). Keepalive pings alone send about 35 bytes every 30 s, so filling the buffer needs application notifications or broadcasts.
- **Would change the grade**: a write timeout in the Rack server makes each stall temporary (Low).
- **Holds if**: the Rack server's stream `write` blocks when the client's socket buffer is full, rather than buffering or timing out.
- **Fix**: collect each stream and its payload under the lock, then write after releasing it, the same way `streams_to_close` already handles closes.
- **Test**: with one session's stream stubbed to block on `write`, a `ping` POST on a second session still returns within a timeout.

### [Medium] C9: A client that never answers a server-to-client request holds a server thread for up to 30 minutes, so a few such requests use up the worker pool: `lib/mcp/server/transports/streamable_http_transport.rb:326`

- **Class**: unbounded wait on peer input (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client with its own session that declared sampling, elicitation or roots support at `initialize`. It calls a tool that makes a server-to-client request, then never replies.
- **Path**:
  1. A regular POST runs the tool on the request thread inside the SSE body (`lib/mcp/server/transports/streamable_http_transport.rb:839-840`).
  2. `send_request` writes the request (`:292`), then blocks on `queue.pop` with no timeout (`lib/mcp/server/transports/streamable_http_transport.rb:326`).
  3. Only three things release it: a client response (`:711-725`), a cancellation (`:364-371`) or session cleanup (`:550-558`). The pending request does not refresh the session, so the reaper frees it after 1800 s idle. With `session_idle_timeout: nil`, or while the client keeps refreshing the session with GET (`:501`), it is never freed.
- **Root cause**: the wait on peer input has no bound. The TODO at `:305-314` covers only a request that was never sent.
- **Evidence**:
  ```ruby
  326:  response = queue.pop
  ```
- **Would change the grade**:
  - Unreachable for an application with no handler that calls `create_sampling_message`, `create_form_elicitation`, `list_roots` or `ping`.
  - A fiber-based server would not tie up a worker thread.
- **Holds if**: the Rack server runs streaming bodies on a bounded pool of worker threads, as Puma does.
- **Fix**: add a configurable timeout to the wait at `:326` that raises and removes the pending entry. Use a `ConditionVariable` wait, because `Queue#pop(timeout:)` needs Ruby 3.2 and the gemspec allows 2.7.
- **Test**: a tool that sends `sampling/createMessage` to a client that never replies raises after the timeout, and the pending entry is gone.

### [Medium] C4: One anonymous client can make the server start a native thread for every GET stream, and churning sessions pushes the thread count past `max_sessions`: `lib/mcp/server/transports/streamable_http_transport.rb:1095`

- **Class**: allocation without limits (CWE-770) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that passes the Host check and repeats a loop of `initialize`, GET (`Accept: text/event-stream`) and DELETE.
- **Path**:
  1. GET returns a proc body (`lib/mcp/server/transports/streamable_http_transport.rb:1066-1077`). Storing the stream (`:1079-1092`) starts one keepalive `Thread.new` per stream (`lib/mcp/server/transports/streamable_http_transport.rb:1094-1095`).
  2. DELETE (`:531`) or the reaper removes the session but does not wake that thread. It stays asleep for up to 30 s (`:1096-1098`) before it exits.
  3. Live threads are therefore bounded by open streams plus (loop rate × 30 s), not by `max_sessions` (`:36`). Holding 10,000 streams alone produces 10,000 threads.
- **Root cause**: each stream gets its own sleeping native thread, and no ceiling ties the thread count to the session cap.
- **Evidence**:
  ```ruby
  1095:  Thread.new do
  1096:    while session_active_with_stream?(session_id)
  1097:      sleep(30)
  ```
- **Would change the grade**: the process or cgroup thread limit, the memory each thread uses, and the Rack server's concurrency model.
- **Holds if**: the Rack server calls the proc body for each GET and keeps the stream open after the proc returns.
- **Fix**: send keepalive pings for all sessions from one timer thread, as the reaper does (`:375-385`), instead of one thread per stream.
- **Test**: opening and deleting 100 GET streams in a loop leaves the transport's live thread count unchanged.

### [Low] C5: An anonymous client can make the server read and parse a request body of any size before any session check: `lib/mcp/server/transports/streamable_http_transport.rb:422`

- **Class**: allocation without limits (CWE-770) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that passes the Host, Accept and Content-Type checks and posts a multi-gigabyte JSON body.
- **Path**:
  1. `lib/mcp/server/transports/streamable_http_transport.rb:416-420` checks only the Accept and Content-Type headers.
  2. `lib/mcp/server/transports/streamable_http_transport.rb:422` reads the whole body into one String. `:426` (`:648-652`) then builds a symbolized object tree from it.
  3. The session, validator and size checks run only after that (`:441-477`), and this process holds every session in memory.
- **Root cause**: nothing limits the body size before the read. The body has to be parsed to recognize `initialize`, so the missing control is the cap itself.
- **Evidence**:
  ```ruby
  422:  body_string = request.body.read
  426:    body = parse_request_body(body_string)
  ```
- **Would change the grade**:
  - Medium if the documented deployment (Puma directly, or a Rails mount) runs without a body limit in a memory-constrained process, since one out-of-memory kill drops every session.
  - A body limit at the proxy makes this a hardening note.
- **Holds if**: neither the Rack server nor a proxy in front sets a request-body size limit.
- **Fix**: add a `max_request_body_bytes` option with a default, checked against `CONTENT_LENGTH` and enforced while reading; answer 413 when it is exceeded.
- **Test**: a POST over the limit returns 413 without being parsed, and a normal `initialize` still returns 200.

## Primitives

- **C2: GET refreshes a session's idle timer before the ownership check.** At `lib/mcp/server/transports/streamable_http_transport.rb:501` the timer is refreshed (`:895`); the check comes after, at `:503`. A holder of a leaked session ID whom the validator rejects can therefore keep that session from ever expiring.
  - Needs: a later way to pass the validator for that session.
  - Gives: a leaked ID that outlives `session_idle_timeout`.
  - No chain uses it.

## Threat model updates

- **New surface**: remote Streamable HTTP POST, GET and DELETE entry points (`lib/mcp/server/transports/streamable_http_transport.rb:132-150`). Host/Origin validation is on by default (`:955-985`); session ownership is opt-in through `session_request_validator` (`:61-68`).
- **Contradicted invariant**: README.md:1803 and README.md:1808-1809 say requests are validated by session existence and that the validator gates notification POSTs. For an unknown session ID, `lib/mcp/server/transports/streamable_http_transport.rb:469-470` with `:599` does neither (C1).
- **New principal**: an anonymous client can create sessions, because `initialize` is exempt from the validator (`lib/mcp/server/transports/streamable_http_transport.rb:448-460`). Only the global `max_sessions` bounds it (`:36`).
- **Library fact relied on**: `lib/json_rpc_handler.rb:115` runs requests that have no `id` and only drops the response, so any POST shaped like a notification executes.

## Coverage

- **Mode**: diff against `main`, merge-base `3a7d133d77636223d48ab47709659fa5c85c3b60`. One file in scope, added by the change.
- **Threat model**:
  - System: a library Rack transport in front of one shared `MCP::Server`.
  - Attackers: an anonymous HTTP client, a client with its own session, a web page in a victim's browser, and a holder of a leaked session ID.
  - Boundaries that mattered: Host/Origin validation, session existence, the session validator, the session cap, and stream writes under the shared mutex.
  - Owners' threat model file: none. The root `SECURITY.md` covers the reporting process only and sets no scope.
- **Counts**: 1 reviewed, 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - C7, DNS rebinding or cross-origin access: the Host allow-list rejects `evil.example.com:8080` (`:963-974`). Origins `https://evil.com` and `null` fail `:978-985`, and a GET without `Mcp-Session-Id` gets 400.
  - C8, a forged response to another session's request: `:714` requires the session that owns the pending entry. Tried the victim's request id with the attacker's session: 202, nothing delivered.
  - C11, a stolen session ID with no validator: a documented design limit that gives binding to the application (`:61-68`, README.md:1803-1806). IDs are server-generated UUIDv4 (`:733`).
  - C13, a regular request racing its session's removal: only the owner can open the race window (DELETE requires `:526`), and it gains nothing over C1 or the session path (`lib/mcp/server.rb:605-606`).
  - C15, `notifications/cancelled` with an unknown or stolen ID: an unknown ID does nothing (`lib/mcp/server.rb:519-520`); a stolen one gets 403 at `:465` when a validator is set.
  - C10, global log level and server-level log broadcast: per-client logs stay in their session (`:189`, `:867-873`), and lib, docs and examples never call `Server#notify_log_message`. The shared-level write is in unchanged `lib/mcp/server.rb:606`.
  - C6, request body sent to the exception reporter: the same raw string already reaches it through `lib/mcp/server.rb:503` and `:508`, and only the sender's own body is reported.
  - C16, session fixation or duplicate `initialize`: an `initialize` that carries a session ID gets 400 or 404 (`:449-458`), and IDs are server-generated (`:733`).
  - Also suppressed: C14, C17, C18, C19, C20, C21, C22.
- **Leads**: none supplied.
- **Process notes**:
  - An independent auditor and three fresh-context validators ran as subagents. The reviewer investigated the seven matched lenses itself, because one file was in scope.
  - One discovery pass; no deep mode and no opt-in passes.
  - No repository text addressed reviewers.
