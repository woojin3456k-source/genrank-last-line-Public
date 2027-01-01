#!/usr/bin/env python3
"""선택 사항 — 서버 프록시 (정적 배포에는 필요 없음).

정적 사이트는 API 키가 필요 없다. 이 파일은 "브라우저에서 GenRank를 실시간 호출"하고 싶을 때
키를 서버에만 두고 중계하기 위한 최소 예제다.

    GENRANK_API_KEY=... python3 server/proxy.py 8788

- GET /api/genrank/<허용된 경로>?<쿼리>  → https://www.genrank.com/api/v2/<경로>?<쿼리> 로 전달
- 허용 경로는 아래 ALLOW 목록의 접두사만. 키는 응답·로그에 쓰지 않는다.
- dist/ 도 함께 서빙한다.
"""
from __future__ import annotations

import http.server
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
DIST = APP / "dist"
BASE = "https://www.genrank.com/api/v2"
ALLOW = [
    "/runs", "/models", "/methodology", "/categories/events-sports", "/categories/products-sports-running",
    "/questions/sports-best-general-5/results", "/questions/sports-running-best-general/results",
    "/entities/",
]


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(DIST), **kw)

    def do_GET(self):
        if self.path.startswith("/api/genrank/"):
            return self.proxy()
        return super().do_GET()

    def proxy(self):
        key = os.environ.get("GENRANK_API_KEY", "").strip()
        if not key:
            return self.json(503, {"error": "GENRANK_API_KEY not configured on server", "code": "UNAVAILABLE"})
        parsed = urllib.parse.urlparse(self.path)
        sub = "/" + parsed.path[len("/api/genrank/"):]
        if not any(sub == a or sub.startswith(a + "/") or sub.startswith(a + "?") or (a.endswith("/") and sub.startswith(a)) for a in ALLOW):
            return self.json(403, {"error": "path not allowed", "code": "FORBIDDEN"})
        url = BASE + sub + (("?" + parsed.query) if parsed.query else "")
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                                                   "User-Agent": "LastLineBeforeFinish/1.0 (optional server proxy)"})
        try:
            with urllib.request.urlopen(req, timeout=25) as res:
                body = res.read()
                self.send_response(res.status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "public, max-age=300")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        except urllib.error.HTTPError as e:
            body = e.read()
            self.send_response(e.code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        except Exception:
            self.json(502, {"error": "upstream unavailable", "code": "UNAVAILABLE"})

    def json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # 쿼리스트링에 키가 없으므로 그대로 기록해도 안전하지만, 경로만 남긴다.
        sys.stderr.write("%s %s\n" % (self.command, self.path.split("?")[0]))


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8788
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler) as srv:
        print(f"http://127.0.0.1:{port}/  (static dist + /api/genrank/* 프록시)")
        srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
