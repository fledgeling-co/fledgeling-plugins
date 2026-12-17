#!/usr/bin/env python3
"""Pass-through proxy in front of Relay for the braindump compaction eval.

Logs each /v1/messages request body that carries Claude Code's compaction prompt,
and breaks Relay's strict compaction match (one character in the trailer anchor) so
Relay's wire-side addendum splice does not contaminate the eval arms. Everything
else is forwarded byte for byte.
"""
import http.client, http.server, json, os, sys, threading, time, socketserver
UP_HOST, UP_PORT = "127.0.0.1", int(os.environ.get("BD_UPSTREAM_PORT", "8858"))
LOG = os.environ.get("BD_CAPTURE_DIR", os.path.expanduser("~/.cache/braindump-evals/capture"))
os.makedirs(LOG, exist_ok=True)
TRAILER = b"\\n\\nREMINDER: Do NOT call any tools."      # JSON-escaped form in the body
TRAILER_SAFE = b"\\n\\nREMINDER: Do not call any tools."
PREAMBLE = b"CRITICAL: Respond with TEXT ONLY"

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _fwd(self):
        n = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(n) if n else b""
        is_compact = PREAMBLE in body and TRAILER in body
        stem = None
        if is_compact:
            body = body.replace(TRAILER, TRAILER_SAFE)
            ts = time.strftime("%Y%m%dT%H%M%S")
            stem = os.path.join(LOG, f"compact-{ts}-{os.getpid()}-{threading.get_ident()}")
            with open(stem + ".json", "wb") as fh:
                fh.write(body)
        hdrs = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "connection", "accept-encoding")}
        hdrs["content-length"] = str(len(body))
        c = http.client.HTTPConnection(UP_HOST, UP_PORT, timeout=3600)
        c.request(self.command, self.path, body=body, headers=hdrs)
        r = c.getresponse()
        self.send_response(r.status)
        te = None
        for k, v in r.getheaders():
            kl = k.lower()
            if kl in ("transfer-encoding", "connection", "content-length"):
                continue
            self.send_header(k, v)
        self.send_header("transfer-encoding", "chunked")
        self.send_header("connection", "close")
        self.end_headers()
        tee = bytearray() if stem else None
        while True:
            chunk = r.read1(65536) if hasattr(r, "read1") else r.read(65536)
            if not chunk:
                break
            if tee is not None and len(tee) < 64_000_000:
                tee += chunk
            self.wfile.write(b"%x\r\n" % len(chunk) + chunk + b"\r\n"); self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n"); self.wfile.flush()
        if tee is not None:
            usage = {"status": r.status}
            for line in bytes(tee).split(b"\n"):
                if not line.startswith(b"data:"):
                    continue
                try:
                    ev = json.loads(line[5:])
                except Exception:
                    continue
                if ev.get("type") == "message_start":
                    usage.update((ev.get("message") or {}).get("usage") or {})
                    usage["model"] = (ev.get("message") or {}).get("model")
                elif ev.get("type") == "message_delta":
                    usage.update({k: v for k, v in (ev.get("usage") or {}).items() if v is not None})
                    usage["stop_reason"] = (ev.get("delta") or {}).get("stop_reason")
            with open(stem + ".usage.json", "w") as fh:
                json.dump(usage, fh)
        self.close_connection = True
    do_POST = do_GET = do_PUT = do_DELETE = do_HEAD = _fwd

class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8899
    S(("127.0.0.1", port), H).serve_forever()
