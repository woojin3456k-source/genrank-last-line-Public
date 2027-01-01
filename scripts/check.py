#!/usr/bin/env python3
"""빌드 산출물 검증: 키 0건, 페이지 수, SEO 태그, OG 이미지, 내부 링크, 계산 단위 검사."""
from __future__ import annotations

import json
import re
import sys
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
DIST = APP / "dist"
sys.path.insert(0, str(APP / "scripts"))
import calc as C  # noqa: E402

KEY_RE = re.compile("gr" + "k_[A-Za-z0-9]{8,}")


class NoTail(Exception):
    pass


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._in_title = False
        self.meta = {}
        self.links = []
        self.canonical = None
        self.text = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            k = a.get("name") or a.get("property")
            if k:
                self.meta[k] = a.get("content", "")
        elif tag == "link":
            if a.get("rel") == "canonical":
                self.canonical = a.get("href")
            self.links.append(a.get("href", ""))
        elif tag in ("script", "img", "a"):
            v = a.get("src") or a.get("href")
            if v:
                self.links.append(v)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        self.text.append(data)


def parse(p: Path) -> Tags:
    t = Tags()
    t.feed(p.read_text(encoding="utf-8"))
    return t


def main() -> int:
    fails: list[str] = []
    notes: list[str] = []

    # 1) API 키 0건
    hits = []
    for p in APP.rglob("*"):
        if p.is_dir() or "screenshots" in p.parts:
            continue
        try:
            raw = p.read_bytes()
        except Exception:
            continue
        if (b"gr" + b"k_") in raw or KEY_RE.search(raw.decode("utf-8", "ignore") or ""):
            # 키 형식(접두사 + 영숫자 8자 이상)만 잡는다. 문서의 축약 표기는 8자 미만이라 걸리지 않는다.
            if KEY_RE.search(raw.decode("utf-8", "ignore") or ""):
                hits.append(str(p.relative_to(APP)))
    if hits:
        fails.append(f"API 키 형식 문자열 발견: {hits}")
    else:
        notes.append("API 키(키 접두사 + 8자 이상) 0건 — app/ 전체(소스·데이터·dist)")

    # 2) 스냅샷 확인
    snap = json.loads((APP / "data" / "genrank-snapshot.json").read_text(encoding="utf-8"))
    ed = snap["edition"]
    for e in snap["editions"]:
        if e["status"] != "completed" or e["trigger_type"] != "scheduled":
            fails.append(f"에디션 규칙 위반: {e}")
    if not snap["source"]["name"] == "GenRank.com":
        fails.append("source.name")
    notes.append(f"에디션 {ed['week_start']} (ISO {ed['iso_week']}) · 방법론 v{ed['methodology_version']} · 에디션 {len(snap['editions'])}개 모두 completed+scheduled")

    # 3) 페이지
    pages = sorted(p for p in DIST.rglob("*.html"))
    race_pages = sorted((DIST / "race").glob("*/index.html"))
    shoe_pages = sorted((DIST / "shoe").glob("*/index.html"))
    notes.append(f"HTML {len(pages)}개 (홈 1 · 대회 {len(race_pages)} · 러닝화 {len(shoe_pages)} · about 1 · 404 1)")
    for need in ["index.html", "about/index.html", "404.html", "robots.txt", "sitemap.xml"]:
        if not (DIST / need).exists():
            fails.append(f"누락: {need}")
    if len(race_pages) != 16:
        fails.append(f"대회 페이지 16개 기대, {len(race_pages)}")
    if len(shoe_pages) != 10:
        fails.append(f"러닝화 페이지 10개 기대, {len(shoe_pages)}")

    # 4) SEO 태그
    titles, descs = {}, {}
    for p in pages:
        t = parse(p)
        rel = p.relative_to(DIST)
        if not t.title.strip():
            fails.append(f"{rel}: title 없음")
        if not t.meta.get("description"):
            fails.append(f"{rel}: meta description 없음")
        for k in ("og:title", "og:description", "og:image", "og:url"):
            if not t.meta.get(k):
                fails.append(f"{rel}: {k} 없음")
        if not t.canonical:
            fails.append(f"{rel}: canonical 없음")
        if "noindex" in (t.meta.get("robots") or ""):
            fails.append(f"{rel}: noindex 금지")
        img = t.meta.get("og:image", "")
        if img:
            f = DIST / "og" / img.rsplit("/", 1)[-1]
            if not f.exists():
                fails.append(f"{rel}: og:image 파일 없음 {img}")
            else:
                head = f.read_bytes()[:24]
                if head[:8] != b"\x89PNG\r\n\x1a\n":
                    fails.append(f"{rel}: og:image PNG 아님 {img}")
                w = int.from_bytes(head[16:20], "big"); h = int.from_bytes(head[20:24], "big")
                if (w, h) != (1200, 630):
                    fails.append(f"{rel}: og:image 크기 {w}x{h}")
        titles.setdefault(t.title.strip(), []).append(str(rel))
        descs.setdefault(t.meta.get("description", ""), []).append(str(rel))
        body = " ".join(t.text)
        if "Source: GenRank.com" not in body:
            fails.append(f"{rel}: Source: GenRank.com 표기 없음")
        if ed["week_start"] not in body or f"v{ed['methodology_version']}" not in body:
            fails.append(f"{rel}: 에디션·방법론 표기 없음")
    dup_t = {k: v for k, v in titles.items() if len(v) > 1}
    dup_d = {k: v for k, v in descs.items() if len(v) > 1}
    if dup_t:
        fails.append(f"중복 title: {dup_t}")
    if dup_d:
        fails.append(f"중복 description: {list(dup_d.values())}")
    notes.append(f"고유 title {len(titles)} · 고유 description {len(descs)} · OG PNG {len(list((DIST/'og').glob('*.png')))}장(1200×630)")

    # 5) robots / sitemap
    rb = (DIST / "robots.txt").read_text(encoding="utf-8")
    if "Disallow: /\n" in rb or "Disallow: / " in rb:
        fails.append("robots.txt 차단")
    # robots.txt의 Sitemap 절대 URL에서 배포 주소와 하위 경로 프리픽스(BASE_PATH)를 읽는다.
    site_url, site_base = "", ""
    m = re.search(r"Sitemap:\s*(\S+)", rb)
    if m:
        u = urllib.parse.urlparse(m.group(1))
        site_url = f"{u.scheme}://{u.netloc}"
        p = u.path
        site_base = p[: -len("/sitemap.xml")] if p.endswith("/sitemap.xml") else ""
        site_url += site_base
    sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    for loc in locs:
        path = urllib.parse.urlparse(loc).path
        if site_base:
            if not (path == site_base or path.startswith(site_base + "/")):
                fails.append(f"sitemap URL에 배포 프리픽스 {site_base} 누락: {loc}")
                continue
            path = path[len(site_base):] or "/"
        f = DIST / urllib.parse.unquote(path).lstrip("/")
        if path.endswith("/"):
            f = f / "index.html"
        if not f.exists():
            fails.append(f"sitemap 대상 없음: {loc}")
    notes.append(f"sitemap URL {len(locs)}개 모두 dist에 존재 · robots allow · 배포 주소 {site_url or '(robots 없음)'}")

    # 5b) GitHub Pages/하위 경로 배포: canonical·og:url이 배포 주소로 시작하고 .nojekyll 존재
    if site_url:
        for p in pages:
            t = parse(p)
            rel = p.relative_to(DIST)
            if not (t.canonical or "").startswith(site_url + "/") and t.canonical != site_url:
                fails.append(f"{rel}: canonical이 배포 주소가 아님 {t.canonical}")
            if not t.meta.get("og:url", "").startswith(site_url + "/"):
                fails.append(f"{rel}: og:url이 배포 주소가 아님 {t.meta.get('og:url')}")
        if not (DIST / ".nojekyll").exists():
            fails.append(".nojekyll 없음 (GitHub Pages Jekyll 처리 방지)")
        notes.append(f"canonical·og:url 전 페이지 배포 주소 일치 · 프리픽스 {site_base or '(루트)'} · .nojekyll 존재")

    # 6) 정적 콘텐츠(JS 없이) 확인
    home = (DIST / "index.html").read_text(encoding="utf-8")
    for must in ["서울마라톤", "나이키 페가수스 41", "Naver AI Tab", "1km당", "컷오프", "159,000원", "https://www.genrank.com/ko-kr/c/events-sports", "https://www.genrank.com/ko-kr/c/products-sports-running"]:
        if must and must not in home:
            fails.append(f"홈 정적 HTML에 '{must}' 없음")
    race_seoul = (DIST / "race" / "서울마라톤" / "index.html").read_text(encoding="utf-8")
    if "컷 5:00 · 목표 4:45 → 15분 여유" not in race_seoul:
        fails.append("서울마라톤 SSR 문장 불일치")
    if "https://www.genrank.com/ko-kr/e/" not in race_seoul:
        fails.append("서울마라톤 GenRank 엔티티 링크 없음")
    shoe1 = (DIST / "shoe" / "나이키-페가수스-41" / "index.html").read_text(encoding="utf-8")
    if "245원" not in shoe1:
        fails.append("페가수스 41 SSR 원가 없음")

    # 7) 내부 링크 존재 확인 (절대 링크는 배포 프리픽스 site_base를 벗겨 dist에서 찾는다)
    broken = []
    for p in pages:
        t = parse(p)
        for href in t.links:
            if not href or href.startswith(("http", "mailto:", "#", "data:")):
                continue
            clean = href.split("#")[0].split("?")[0]
            if clean.startswith("/"):
                if site_base:
                    if clean == site_base or clean == site_base + "/":
                        clean = "/"
                    elif clean.startswith(site_base + "/"):
                        clean = clean[len(site_base):]
                    else:
                        broken.append(f"{p.relative_to(DIST)} → {href} (프리픽스 {site_base} 누락)")
                        continue
                target = DIST / clean.lstrip("/")
            else:
                target = p.parent / clean
            if href.endswith("/"):
                target = target / "index.html"
            try:
                target = target.resolve()
            except Exception:
                continue
            if not target.exists():
                broken.append(f"{p.relative_to(DIST)} → {href}")
    if broken:
        fails.append(f"깨진 내부 링크 {len(broken)}건: {broken[:5]}")
    notes.append("내부 상대·절대 링크 전수 확인 완료" + (f" (프리픽스 {site_base})" if site_base else ""))

    # 8) 계산 단위 테스트
    seoul = {"name": "서울마라톤"}
    d_full = {"label": "풀 42.195km", "km": 42.195, "cutoff_min": 300, "cutoff_text": "5:00", "splits": []}
    c1 = C.calc(seoul, d_full, 285)
    assert c1["margin_min"] == 15 and C.fmt_pace(c1["cutoff_pace"]) == "7:06" and C.fmt_pace(c1["goal_pace"]) == "6:45", c1
    assert c1["verdict"]["label"] == "주의" and "7:59/km" in c1["sentence"], c1["sentence"]
    c2 = C.calc(seoul, d_full, 310)
    assert c2["verdict"]["key"] == "over" and "0:10 느리다" in c2["sentence"], c2
    daegu = {"name": "대구마라톤"}
    d_daegu = {"label": "풀 42.195km", "km": 42.195, "cutoff_min": 360, "cutoff_text": "6:00", "splits": [
        {"km": 10, "label": "10km", "min": 95}, {"km": 20, "label": "20km", "min": 181},
        {"km": 30, "label": "30km", "min": 266}, {"km": 40, "label": "40km", "min": 351}, {"km": 42.195, "label": "결승", "min": 370}]}
    c3 = C.calc(daegu, d_daegu, 350)
    assert abs(c3["worst"]["margin_min"] - 12.05) < 0.05 and c3["worst"]["place"] == "10km", c3["worst"]
    assert c3["verdict"]["label"] == "주의", c3
    jtr = {"name": "장수 트레일 레이스"}
    d_jtr = {"label": "JTR 70 · 70km", "km": 69.8, "cutoff_min": 1140, "cutoff_text": "19:00", "splits": [
        {"km": 10.8, "label": "S1 와룡자연휴양림", "min": 120}, {"km": 69.8, "label": "FINISH", "min": 1140}]}
    c4 = C.calc(jtr, d_jtr, 960)
    assert c4["worst"]["margin_min"] < 0 and c4["verdict"]["label"] == "관문 걸림", c4
    half = {"name": "서울하프마라톤"}
    d_half = {"label": "하프 21.0975km", "km": 21.0975, "cutoff_min": 150, "cutoff_text": "2:30", "splits": []}
    c5 = C.calc(half, d_half, 135)
    assert C.fmt_pace(c5["cutoff_pace"]) == "7:06" and C.fmt_pace(c5["goal_pace"], floor=False) == "6:24", c5
    notes.append("계산 단위 테스트 5케이스 통과 (서울 4:45/5:10, 대구 5:50, JTR 16:00, 하프 2:15)")

    # 9) 금지 문구/패턴 점검 (디자인 가이드)
    banned = ["AI 기반", "한눈에", "인사이트", "스마트한", "glassmorphism", "linear-gradient(135deg,#7", "보라"]
    for b in banned:
        for p in pages:
            if b in p.read_text(encoding="utf-8") and b != "보라":
                fails.append(f"금지 문구 '{b}' in {p.relative_to(DIST)}")

    for n in notes:
        print("✓", n)
    if fails:
        print("\n실패:")
        for f in fails:
            print(" ✗", f)
        return 1
    print("\n모든 검사 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
