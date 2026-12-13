"""Range 対応の小さな HTTP サーバー。受けたリクエストを 1 行ずつ標準出力に書く（読み方の観察用）。

使い方: python scripts/range_server.py DIR PORT
"""

from __future__ import annotations

import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(sys.argv[1]).resolve()


class Handler(BaseHTTPRequestHandler):
    def _serve(self, body: bool) -> None:
        path = (BASE / self.path.lstrip("/")).resolve()
        if not path.is_relative_to(BASE) or not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        rng = self.headers.get("Range")
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng or "")
        lo, hi = 0, len(data) - 1
        if m and m[1]:
            lo, hi = int(m[1]), min(int(m[2]) if m[2] else hi, hi)
        elif m and m[2]:
            lo = max(len(data) - int(m[2]), 0)
        chunk = data[lo:hi + 1]
        self.send_response(206 if m else 200)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(chunk)))
        if m:
            self.send_header("Content-Range", f"bytes {lo}-{hi}/{len(data)}")
        self.end_headers()
        note = ""
        if body:
            try:
                self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                note = " (クライアントが途中で切断)"
        print(f"{self.command} {self.path} Range={rng} -> {len(chunk) if body else 0} / {len(data)}{note}", flush=True)

    def do_GET(self) -> None:
        self._serve(True)

    def do_HEAD(self) -> None:
        self._serve(False)

    def log_message(self, *args: object) -> None:
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), Handler).serve_forever()
