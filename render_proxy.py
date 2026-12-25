"""Tiny reverse proxy for the Binance USDT-M futures endpoints the BTC Bottom
Radar dashboard needs.

Deployed on Render (Singapore): the dashboard's server cannot reach
fapi.binance.com (SNI-blocked); Cloudflare Workers get 403 and GitHub Actions
get 451 (US). Only the two path prefixes below are forwarded.
"""

import os
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = "https://fapi.binance.com"
ALLOWED_PREFIXES = ("/fapi/v1/", "/futures/data/")
PORT = int(os.environ.get("PORT", "10000"))

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.binance.com",
    "Referer": "https://www.binance.com/",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
            return
        if not parsed.path.startswith(ALLOWED_PREFIXES):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"not allowed")
            return
        url = UPSTREAM + parsed.path + (("?" + parsed.query) if parsed.query else "")
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                status = resp.status
                body = resp.read()
                ctype = resp.headers.get("content-type", "application/json")
        except urllib.error.HTTPError as exc:
            status = exc.code
            body = exc.read()
            ctype = exc.headers.get("content-type", "text/plain")
        except Exception as exc:  # noqa: BLE001
            self.send_response(502)
            self.end_headers()
            self.wfile.write(("proxy error: %s" % exc).encode()[:300])
            return
        self.send_response(status)
        self.send_header("content-type", ctype)
        self.send_header("cache-control", "no-store")
        self.send_header("x-upstream-status", str(status))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep Render logs quiet
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
