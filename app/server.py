import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import config
from .db import DB
from .pipeline import Pipeline


def make_handler(pipeline):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body):
            data = json.dumps(body, indent=2).encode()
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            size = int(self.headers.get("content-length", 0))
            if size > 100_000:
                return self.reply(413, {"error": "too large"})
            raw = self.rfile.read(size)
            secret = config.get("WEBHOOK_SECRET")
            if secret:
                good = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
                if not hmac.compare_digest(good, self.headers.get("x-signature", "")):
                    return self.reply(401, {"error": "bad signature"})
            if self.path == "/sweep":
                cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
                return self.reply(200, {"swept": pipeline.sweep(cutoff.isoformat(timespec="seconds"))})
            source = self.path.removeprefix("/webhook/")
            if source not in ("instagram", "website"):
                return self.reply(404, {"error": "not found"})
            try:
                payload = json.loads(raw)
                assert isinstance(payload, dict)
            except (ValueError, AssertionError):
                return self.reply(400, {"error": "invalid JSON object"})
            result = pipeline.ingest(source, payload)
            self.reply(503 if "error" in result else 200, result)

    return Handler


if __name__ == "__main__":
    config.load_env()
    db = DB(config.get("DB_PATH", "leads.db"))
    print("Listening on http://127.0.0.1:8000  (POST /webhook/instagram, /webhook/website, /sweep)")
    ThreadingHTTPServer(("127.0.0.1", 8000), make_handler(Pipeline(db))).serve_forever()
