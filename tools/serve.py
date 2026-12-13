"""Serve site/ locally, telling the browser to revalidate every file.

    python3 tools/serve.py [port]        (default 8000)

Plain `python3 -m http.server` sends no Cache-Control header, so browsers keep
old copies of edited files for a while; this server avoids that.
"""
import functools
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
handler = functools.partial(NoCacheHandler, directory=str(SITE))
with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
    print(f"Serving {SITE} at http://127.0.0.1:{port}/")
    server.serve_forever()
