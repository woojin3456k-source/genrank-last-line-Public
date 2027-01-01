#!/usr/bin/env python3
"""로컬 미리보기 서버: dist/ 정적 파일을 그대로 서빙한다.

    python3 scripts/serve.py            # http://127.0.0.1:8787
    python3 scripts/serve.py 9000
"""
from __future__ import annotations

import http.server
import os
import sys
from functools import partial
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"


class Handler(http.server.SimpleHTTPRequestHandler):
    def send_error(self, code, message=None, explain=None):
        # 없는 경로는 404.html(정적)로 응답
        page = DIST / "404.html"
        if code == 404 and page.exists():
            body = page.read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
            return
        super().send_error(code, message, explain)

    def guess_type(self, path):
        if str(path).endswith(".svg"):
            return "image/svg+xml"
        return super().guess_type(path)


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    if not DIST.exists():
        print("dist/가 없습니다. 먼저 python3 scripts/build.py 를 실행하세요.", file=sys.stderr)
        return 2
    handler = partial(Handler, directory=str(DIST))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as srv:
        print(f"http://127.0.0.1:{port}/  (dist: {DIST})")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
