4 findings (3 Medium, 1 Low), 1 needing follow-up and 3 primitives in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] An anonymous client can run any registered tool or method by sending an id-less request with a made-up session ID, skipping the session checks and `session_request_validator`: `lib/mcp/server/transports/streamable_http_transport.rb:492`

- **Class**: missing authorization on a sibling path, plus an ownership gate that fails open (CWE-862) · **Confidence**: high · **Lens**: L1
- **Attacker**: any client that passes the Host check, holding no session. It POSTs with `Mcp-Session-Id: x` and the body `{"jsonrpc":"2.0","method":"tools/call","params":{"name":"<tool>","arguments":{}}}`, with no `id`.
- **Path**:
  1. `lib/mcp/server/transports/streamable_http_transport.rb:464-469` lets the request through because a session ID is present.
  2. `:488` calls `validate_session_request`. For a session that does not exist it returns true at `:622`, so the app's validator never runs.
  3. `:492` and `:732-733` treat any body without an `id` as a notification. `:738-749` finds no session, and `:928` calls `@server.handle_json` on the shared server.
  4. `lib/json_rpc_handler.rb:115` calls the handler for a nil id, and `lib/mcp/server.rb:479-480` runs `call_tool` with `session: nil`. The transport answers 202 (`:494`).
- **Root cause**: the invariant is that every non-initialize request naming a session is checked for existence before it acts. Its siblings enforce this: response POSTs check `session_exists?` (`:496`), and regular requests call `validate_and_touch_session` (`:852`). Both return 404. The notification branch has neither check. README.md:1808-1809 calls the validator "the primary control" on every non-initialize POST.
- **Evidence**: `:622` `return true unless session` · `:492-493` `if notification?(body)` / `dispatch_notification(body_string, session_id)` · `:733` `!body[:id] && !!body[:method]`
- **Counterevidence checked**: an id-less `initialize` still reaches `handle_initialization` (`:471`); `notifications/cancelled` with a nil session does nothing (`lib/mcp/server.rb:519-520`); results are dropped (`lib/json_rpc_handler.rb:179`), so the attacker acts blind; a live session ID, even an expired one, still goes through the validator.
- **Would change the grade**: High where the app authorizes through `session_request_validator` and leaves `initialize` open. Low or nothing where Rack middleware authenticates every request in front of the transport.
- **Fix**: in stateful mode, call `validate_and_touch_session(session_id)` on the notification branch before dispatching, as `:852` does for regular requests. **Test**: an id-less `tools/call` with `Mcp-Session-Id: unknown` returns 404 and the tool is not called; `notifications/initialized` on a live session still returns 202.

### [Medium] One client that stops reading its SSE stream can hang every other session, because stream writes run while the transport-wide mutex is held: `lib/mcp/server/transports/streamable_http_transport.rb:221`

- **Class**: blocking I/O under a global lock (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client with its own session. It sends `initialize`, opens the GET stream or a POST SSE `tools/call`, then stops reading the socket while keeping the connection open.
- **Path**:
  1. `send_notification` takes `@mutex` (`:201`) and writes inside it, at `:221` for one session and `:250` for a broadcast. `send_request` also writes under it (`:304`, `:313`), and so do keepalive pings (`:1161-1163`).
  2. Once the peer's receive window and the server's send buffer fill, `write` blocks with the lock held. `STREAM_WRITE_ERRORS` (`:145`) catches errors only, and a zero window raises none.
  3. Every request path needs the same lock: the ownership gate (`:621`), the session touch (`:935`), `initialize` (`:788`) and the reaper (`:410`). So every session's POST, GET and DELETE waits.
- **Root cause**: unauthenticated traffic must not be able to stall other clients. The file states the rule at `:570-572` (keep blocking I/O outside the mutex), but applies it only to `close`, not to `write`.
- **Evidence**: `:1161-1163` `@mutex.synchronize do` / `if @sessions[session_id] && @sessions[session_id][:get_sse_stream]` / `send_ping_to_stream(@sessions[session_id][:get_sse_stream])`
- **Counterevidence checked**: the final response write (`:891`) is outside the lock. Pings alone (about 35 bytes every 30 s, `:1146`) take hours to fill a buffer, so a fast stall needs the app to write more to that client: progress or log notifications, list-changed broadcasts, sampling requests.
- **Would change the grade**: the Rack server's write semantics. A server-side write timeout bounds each stall. README.md:122-125 recommends Puma, which is not in this repository.
- **Fix**: pick the stream and payload under the lock and write after releasing it, as `streams_to_close` already does for `close`. Use a per-stream write lock if ordering matters. **Test**: with a stream double whose `write` blocks, a `ping` POST on another session still completes.

### [Medium] A client can pin one server thread per tool call, for as long as it keeps its session alive, by never answering the server's elicitation or sampling request: `lib/mcp/server/transports/streamable_http_transport.rb:347`

- **Class**: attacker-controlled wait with no timeout (CWE-400) · **Confidence**: medium · **Lens**: L10
- **Attacker**: any client with its own session that declares `elicitation` or `sampling` at `initialize`. That declaration is the only check (`lib/mcp/server_session.rb:131`). The app must have a tool that sends such a request.
- **Path**:
  1. A POST `tools/call` in SSE mode runs the tool inside the response body proc, on the server's request thread (`:878-889`).
  2. The tool's request reaches `send_request`, which writes it (`:313`) and then waits on `queue.pop` with no timeout (`:347`).
  3. The wait ends only on a client response (`:763`), a client cancellation (`:385-392`) or session cleanup (`:576-581`). Cleanup comes after 1800 s idle, but any other request from the client resets that clock (`:944`). With `session_idle_timeout: nil`, nothing ends it.
- **Root cause**: the wait's lifetime is set by the client. The guard at `:326-335` raises only when the request could not be sent, not when no answer comes.
- **Evidence**: `:347` `response = queue.pop`
- **Counterevidence checked**: the client must declare the capability, and the app must ship a tool that uses it.
- **Would change the grade**: the server's worker model. With a fixed thread pool (README.md:122-125 points at Puma), a handful of calls stalls all clients. A server that runs streaming bodies off the pool would make this Low.
- **Fix**: bound the wait with a configurable timeout and raise when it expires, using `ConditionVariable#wait` with a timeout (the gem supports Ruby 2.7). **Test**: a tool calling `create_form_elicitation` against a client that never answers raises after the timeout and its request completes.

### [Low] An anonymous client can send about 10,000 `initialize` POSTs to make the transport refuse every new session with 503 for at least 30 minutes, and can renew the lockout: `lib/mcp/server/transports/streamable_http_transport.rb:797`

- **Class**: a shared cap with no per-client bound (CWE-770) · **Confidence**: high · **Lens**: L10
- **Attacker**: any client that reaches the endpoint. `initialize` needs no session and is exempt from the validator (`:471-483`).
- **Path**:
  1. Each `initialize` inserts a session (`:788-807`) until `@sessions.size` reaches `max_sessions`, which defaults to 10,000 (`:36`).
  2. At the cap, after reclaiming only expired slots (`:791-795`), every new `initialize` gets 503 (`:797`, `:811`).
  3. The attacker stops its sessions expiring (1800 s, `:35`) with one request per session every 30 minutes (`:944`), about 6 requests per second.
- **Root cause**: the cap bounds memory but ignores who holds the slots. The comment at `:27-34` records rejection at the cap as a deliberate trade-off; that does not remove the lockout.
- **Evidence**: `:797` `next false if @max_sessions && @sessions.size >= @max_sessions` · `:811` `return too_many_sessions_response unless inserted`
- **Counterevidence checked**: established sessions keep working, because the cap gates only new `initialize` requests, which is why this is Low. Without the cap, the same flood would exhaust memory.
- **Would change the grade**: Medium for an internet-facing deployment with no authentication or rate limiting in front of the transport. Nothing where middleware authenticates `initialize`.
- **Fix**: add an optional per-principal session limit, keyed by an app-supplied `->(request) { key }` and checked under the same mutex at `:797`. **Test**: once one key holds its limit of sessions, its next `initialize` is refused while another key still gets a session.

## Needs follow-up

- **CPU cost of a multi-million-digit integer in an anonymous body**: `lib/mcp/server/transports/streamable_http_transport.rb:698`. The body (up to 4 MiB, `:48`) is parsed before any session check (`:449`), and again in `lib/json_rpc_handler.rb:58`. JSON integers become bignums with no limit on digits. The settling fact is the measured `JSON.parse` time for a 4 MiB run of digits on the deployed Ruby, compared with a 4 MiB ordinary body. If it is well over 100 ms per request, this is a finding at Medium at most.

## Primitives

- The `Mcp-Session-Id` is a bearer credential when no `session_request_validator` is set (`streamable_http_transport.rb:627-629`). It needs a leaked session ID; no code path leaks one. It would give control of the victim's session: cancel its requests, claim its free GET stream and answer server-initiated requests, or DELETE it. No chain uses it.
- GET refreshes the session's idle clock before the ownership check (`:524-526`, touch at `:944`), against the rule at `:974-977`. It needs a leaked ID plus a later way past the validator. It would give that session an indefinite lifetime despite 403s. No chain uses it.
- `same_origin?` ignores scheme and merges default ports (`:1048-1057`), so `http://example.com` matches `Host: example.com` on an https server. It needs an app CORS layer that reflects that origin with credentials, plus script on the other-scheme origin. It would give a pass through the Origin check. No chain uses it.

## Hardening notes

- `streamable_http_transport.rb:504` sends the whole request body, including tool arguments, to the configured exception reporter. `lib/mcp/server.rb:503,508` already does the same; consider redacting arguments.
- `request_hostname` keeps the text before the first colon (`:1041`), so `Host: localhost:anything` matches `localhost`. Only non-browser clients can send that, and they gain nothing. Strict port parsing would make the allow-list exact.

## Threat model updates

- New surface: an HTTP entry point (`streamable_http_transport.rb:153`) that authenticates nothing and leaves session ownership to an optional app callback (`:73-80`, `:627`).
- The invariant that every non-initialize request naming a session is checked for existence and ownership is contradicted by the notification branch, which acts on unknown sessions (`:492-493`, `:622`).
- The comment at `:974-977` says rejected callers must not extend a session's lifetime; GET does (`:524-526`).
- The comment at `:570-572` says blocking I/O stays outside the mutex; the writes at `:221`, `:250`, `:313` and `:1163` happen inside it.

## Coverage

- Diff mode against `main`, merge-base `3a7d133`. In scope: `lib/mcp/server/transports/streamable_http_transport.rb` (added, 1,182 lines).
- Threat model: the MCP Ruby SDK library, whose Streamable HTTP transport is a Rack app that applications mount. Attackers: a remote client of the endpoint (the transport authenticates nothing), a browser page targeting a loopback server, and a holder of another user's session ID. Boundaries that mattered: the Host and Origin rebinding check (`:1004-1057`), the session existence and ownership gates (`:620-630`, `:932-957`), the resource caps and the shared `@mutex`. Owners' threat model: none. `SECURITY.md` covers the reporting process only.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed or not applicable:
  - Race between `:852` and `:855-858` that falls back to the shared server: the caller has already passed both checks for its own session, so it gains nothing.
  - Log broadcast to every session (`:237-259`): `Server#notify_log_message` is a documented broadcast; per-client logs stay per session (`lib/mcp/server_context.rb:41-44`); `lib/mcp/server.rb:606` is unchanged.
  - Missing Host (`:1014`) or Origin (`:1029`) accepted: rebinding browsers always send Host; Origin-less browser requests cannot set `Mcp-Session-Id` (400, `:522`). Tried: rebound Host, `Origin: null`, no-cors GET.
  - Origin-consistency gate skipped without Origin (`:626`): a non-browser client can replay the stored Origin anyway; the real gap is the bearer-ID primitive.
- Process: an independent auditor subagent ran first. The reviewer investigated L1, L3, L7, L9, L10, L11 and L12 in its own context (one file). Two fresh-context validator subagents decided all 14 candidates. One pass, with no deep mode and no opt-in passes. Nothing chains. No repository text addressed reviewers.
