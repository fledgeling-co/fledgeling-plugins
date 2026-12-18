4 findings (4 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] Any client that reaches the endpoint runs any server method under a made-up session ID by leaving out the JSON-RPC `id`, which skips session existence, expiry and `session_request_validator`: `lib/mcp/server/transports/streamable_http_transport.rb:493`

- **Class**: fail-open authorization check (CWE-863) · **Confidence**: high · **Lens**: L1
- **Attacker**: any non-browser client that can reach the mounted endpoint and holds no session. It POSTs `{"jsonrpc":"2.0","method":"tools/call","params":{"name":"<tool>","arguments":{}}}` with `Mcp-Session-Id: x` and gets 202 back.
- **Path**:
  1. `streamable_http_transport.rb:465` checks only that the header is present. `:488` calls `validate_session_request`, which returns `true` for an unknown ID (`:621-622`) before the Origin check (`:626`) or the app validator (`:627`) runs.
  2. `:492` treats any body without an `id` as a notification (`:733`), and `:493` dispatches it with no existence or expiry check.
  3. `:743-749` finds no session and calls the shared `@server.handle_json` (`:928`). `lib/json_rpc_handler.rb:105-115` runs the handler for a nil id, and `lib/mcp/server.rb:438` refuses only id-bearing `notifications/*`, so `call_tool` (`server.rb:617`) runs with `session: nil`.
- **Root cause**: no non-initialize message should reach dispatch unless it names a live session that passes the ownership gate. The response branch enforces that (`:496` `session_exists?`) and so does the request branch (`:852` `validate_and_touch_session`). The notification branch skips both, and the gate fails open when the session is missing. That breaks the promise at README.md:1803-1810.
- **Evidence**:
  ```ruby
  # streamable_http_transport.rb:621-622
  session = @mutex.synchronize { @sessions[session_id] }
  return true unless session
  # streamable_http_transport.rb:492-494
  if notification?(body)
    dispatch_notification(body_string, session_id)
    handle_accepted
  ```
- **Counterevidence checked**: With no validator and no auth (the default), an outsider can `initialize` and reach the same tools. The extra gain there is bypassing `max_sessions`, idle expiry and DELETE. Results come back blind. Browsers are stopped by the preflight (OPTIONS returns 405 at `:168-169`). `notifications/cancelled` with no session is a no-op (`server.rb:519-520`).
- **Would change the grade**: High where access is gated by `session_request_validator` rather than authenticating middleware (README.md:1808 calls the validator the primary control), and Critical if side-effecting tools are also internet-facing. Low where authenticating middleware fronts the transport.
- **Fix**: in stateful mode, call `validate_and_touch_session(session_id)` before `dispatch_notification` at `:493` and return its 404, and make `validate_session_request` return `false` for an unknown ID. **Test**: an id-less `tools/call` POST with `Mcp-Session-Id: unknown` returns 404 and the tool does not run. `notifications/initialized` on a live session still returns 202.

### [Medium] A client that never answers a server-to-client request pins a server worker thread for as long as it keeps its session alive: `lib/mcp/server/transports/streamable_http_transport.rb:347`

- **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client that can `initialize` (anyone, in the default configuration) and declares the sampling, elicitation or roots capability.
- **Path**:
  1. `:500` → `:862` → `:889` runs the tool inside the Rack body on the request thread.
  2. A tool that calls `create_sampling_message`, `create_form_elicitation`, `list_roots` or `ping` (`lib/mcp/server_session.rb:105-142`) reaches `send_request`. It writes the request (`:313`) and blocks on `queue.pop`, which has no deadline (`:347`).
  3. Only a client response (`:763`), a cancel (`:385`) or session cleanup (`:573-581`) releases it. The attacker never answers and keeps the session alive with `ping` POSTs (`:852` → `:944`), so N concurrent calls hold N threads.
- **Root cause**: server-to-client requests have no timeout and no per-session in-flight cap, and the TODO at `:326-332` acknowledges the open-ended wait. README.md:121-124 requires a single process, so every client shares one thread pool.
- **Evidence**:
  ```ruby
  # streamable_http_transport.rb:333-335, 347
  unless sent
    raise "No active stream for #{method} request."
  end
  response = queue.pop
  ```
- **Counterevidence checked**: Stateless and JSON-response modes raise instead of waiting (`:283-289`), and so does a session with no open stream (`:333-335`). Without pings, the reaper frees the thread after 1800 s plus up to 60 s (`:35`, `:146`).
- **Would change the grade**: The attack needs an exposed tool that issues server-to-client requests; with none, this is Informational. The Rack server's thread-pool size and request timeouts are not in the repository.
- **Fix**: wait with a deadline (`queue.pop(timeout:)` on Ruby 3.2+, or a `ConditionVariable#wait` with a timeout to keep 2.7 support), then raise and clear the pending entry when it expires. **Test**: a tool calling `create_sampling_message` against a client that never responds ends with an error after the timeout instead of blocking.

### [Medium] A client that stops reading its SSE stream can block a write while the transport-wide lock is held, which stalls every other session: `lib/mcp/server/transports/streamable_http_transport.rb:221`

- **Class**: blocking I/O under a global lock (CWE-400) · **Confidence**: medium · **Lens**: L9, L10
- **Attacker**: any client with its own session.
- **Path**:
  1. The attacker opens a GET stream (`:512-533`) or an SSE POST (`:862`) and stops reading until the socket buffers fill.
  2. The next write to that stream runs inside `@mutex.synchronize`: targeted notifications (`:221`), broadcasts (`:250`), server-to-client requests (`:313`) and keepalive pings (`:1161-1163`). `stream.write` (`:426`) blocks.
  3. Every request takes the same `@mutex` (`:621`, `:788`, `:935`, `:964`), so all other clients queue behind the blocked write.
- **Root cause**: the file closes streams outside the lock because closing may block (`:570-572`), yet it writes to them under the lock.
- **Evidence**:
  ```ruby
  # streamable_http_transport.rb:1161-1163
  @mutex.synchronize do
    if @sessions[session_id] && @sessions[session_id][:get_sse_stream]
      send_ping_to_stream(@sessions[session_id][:get_sse_stream])
  ```
- **Counterevidence checked**: Pings alone send about 35 bytes every 30 s (`:431`, `:1146`), far too little to fill the buffers. Filling them needs a tool that streams progress or log notifications to the attacker's POST stream, or frequent broadcasts. Final responses are written outside the lock (`:891`).
- **Would change the grade**: The Rack server's write behaviour decides the reach: a bounded write timeout limits each stall to that timeout, while an unbounded blocking write takes down the whole transport. It also depends on whether exposed tools emit sizeable notifications.
- **Fix**: snapshot the stream under the lock and write outside it, behind a per-stream write mutex. **Test**: while one session's stream `write` blocks, a `ping` POST on another session still completes.

### [Medium] One unauthenticated client can hold all 10,000 session slots, so every new client gets 503: `lib/mcp/server/transports/streamable_http_transport.rb:797`

- **Class**: allocation without per-client limits (CWE-770) · **Confidence**: high · **Lens**: L10
- **Attacker**: any client that reaches the endpoint, since `initialize` needs no session or credential.
- **Path**:
  1. Each `initialize` goes `:471-483` → `:776` and inserts a session (`:799-806`), under a global cap of 10,000 (`:36`).
  2. At the cap, `:791-797` reclaims only expired slots, and `:811` returns 503 to every new client.
  3. The attacker stops its slots from expiring (1800 s, `:35`) with one `ping` POST per session per half hour (`:852` → `:944`), about 6 requests a second. Each slot can also open a GET stream with its own keepalive thread (`:1124`, `:1143`).
- **Root cause**: the cap is global, with no per-client share and no admission hook, so an `initialize` flood becomes a lockout instead of memory exhaustion. That trade-off is chosen at `:27-34` and README.md:1784-1789.
- **Evidence**:
  ```ruby
  # streamable_http_transport.rb:791-797
  if @max_sessions && @sessions.size >= @max_sessions
    @sessions.each_key.select { |id| session_expired?(@sessions[id]) }.each do |id|
      cleanup_and_collect_stream(id, reclaimed)
    end
  end
  next false if @max_sessions && @sessions.size >= @max_sessions
  ```
- **Counterevidence checked**: Established sessions keep working, and both limits are tunable. The transport has no client identity to divide the cap by (`:76-80`).
- **Would change the grade**: Low where authenticating middleware or per-client rate limiting fronts the transport. High for an unauthenticated internet-facing deployment where new sessions must stay available.
- **Fix**: take an admission callback (`->(request) { true | false }`) and check it before the insert at `:799`, so deployers can cap sessions per authenticated client or address. **Test**: with a callback that allows 2 sessions per `REMOTE_ADDR`, a third `initialize` from one address is refused while another address still gets 200.

## Hardening notes

- GET refreshes the idle timer (`streamable_http_transport.rb:524`) before the ownership gate (`:526`), so a caller who then gets 403 still keeps a victim's session alive. Check ownership first, as POST does (`:488` before `:852`).
- Full request bodies (`:504`) and a still-live session ID (`:226`) go to the exception reporter. Redact params and drop session IDs before any deployer-supplied tracker sees them; the default reporter is a no-op (`lib/mcp/configuration.rb:163-164`).

## Coverage

- Mode: diff, `feature` against `main`, merge-base `3a7d133d77636223d48ab47709659fa5c85c3b60`.
- Threat model: the change adds `StreamableHTTPTransport`, a Rack app that deployers mount in front of an `MCP::Server`. It has no built-in authentication (README.md:1803-1806).
  Attackers: remote clients with or without a session, browser pages using DNS rebinding, and holders of leaked session IDs.
  Boundaries that mattered: the Host/Origin check (`:1004-1057`), session existence and expiry, the ownership gate (`:620`, `:932`), and the body, nesting and session caps.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished (1 file in scope).
- Suppressed:
  - DNS rebinding from a browser: Host is checked against the loopback and allow lists (`:1012-1023`), and a foreign or opaque Origin is rejected (`:1027-1057`). This applies to every method (`:158`).
  - Session fixation: an `initialize` that carries an `Mcp-Session-Id` is refused (`:472-481`), and session IDs come from `SecureRandom.uuid` (`:782`).
  - Cross-session response injection: `handle_response` requires the pending entry's own session (`:763`), and request ids are random UUIDs (`lib/mcp/transport.rb:55-57`).
  - Request-scoped notification leak: for a `related_request_id`, `active_stream` never falls back to the GET stream (`:916-922`).
  - Stolen ID cancelling a victim's request: the validator gates live sessions (`:488`), and with an unknown ID the cancel is a no-op (`lib/mcp/server.rb:519-520`).
  - Oversized or deeply nested bodies: both the declared and the actual size are capped (`:676-685`), and nesting is capped at 64 (`:698`).
- Process:
  - An independent auditor subagent and one fresh-context validator subagent ran.
  - Lenses L1, L3, L7, L9, L10 and L11 were investigated in the reviewer's own context, because one file is below the packet threshold.
  - This was a single pass. No repository text addressed reviewers or agents.
