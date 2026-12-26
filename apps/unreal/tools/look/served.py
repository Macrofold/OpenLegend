"""Read what a running local game server shows its player. The session cookie stays in memory and is never printed."""
import http.client, json, time, uuid

class Tab:
    def __init__(self, port):
        self.port = port
        _, headers, _ = self.call("/auth/login")
        cookie = next(v.split(";")[0] for v in headers.get_all("Set-Cookie") if v.startswith("ol_session="))
        self.base = {"Cookie": cookie, "X-OL-Client": "watch-" + uuid.uuid4().hex[:12]}
    def call(self, path, headers=None):
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        try:
            link.request("GET", path, headers=headers or {})
            reply = link.getresponse(); return reply.status, reply.headers, reply.read()
        finally: link.close()
    def state(self):
        for _ in range(60):  # The server asks to wait while a view changes.
            status, _, body = self.call("/api/state", headers=self.base)
            if status not in (409, 429, 503): break  # 503: busy. A loaded Mac answers it now and then.
            time.sleep(1)
        if status != 200: raise RuntimeError(f"state {status}: {body[:200]!r}")
        return json.loads(body)
