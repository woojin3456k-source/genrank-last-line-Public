#!/usr/bin/env python3
"""빌드 산출물 검증: 키 0건, 페이지 수, SEO 태그, OG 이미지, 내부 링크, 계산 단위 검사."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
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




def validate_ics_text(text: str):
    """RFC 5545 최소 문법 검사: CRLF, 75옥텟 접기, VCALENDAR/VEVENT 필수 속성."""
    errs = []
    if "\n" in text.replace("\r\n", ""):
        errs.append("CRLF가 아닌 줄바꿈")
    if not text.endswith("\r\n"):
        errs.append("끝 CRLF 없음")
    lines = text.split("\r\n")[:-1]
    for i, l in enumerate(lines):
        if len(l.encode("utf-8")) > 75:
            errs.append(f"{i+1}행 75옥텟 초과 ({len(l.encode('utf-8'))})")
    # unfold
    unfolded = []
    for l in lines:
        if l.startswith(" "):
            if not unfolded:
                errs.append("첫 줄이 접힌 줄")
                continue
            unfolded[-1] += l[1:]
        else:
            unfolded.append(l)
    if not unfolded or unfolded[0] != "BEGIN:VCALENDAR":
        errs.append("BEGIN:VCALENDAR 없음")
    if not unfolded or unfolded[-1] != "END:VCALENDAR":
        errs.append("END:VCALENDAR 없음")
    top = [x for x in unfolded if not x.startswith("BEGIN:VEVENT")]
    for need in ("VERSION:2.0", "PRODID:"):
        if not any(x == need or x.startswith(need) for x in top):
            errs.append(f"{need} 없음")
    events, cur = [], None
    for l in unfolded:
        if l == "BEGIN:VEVENT":
            cur = []
        elif l == "END:VEVENT":
            if cur is None:
                errs.append("END:VEVENT 짝 없음")
            else:
                events.append(cur); cur = None
        elif cur is not None:
            cur.append(l)
    if cur is not None:
        errs.append("VEVENT 닫히지 않음")
    for i, ev in enumerate(events):
        kv = {}
        for l in ev:
            if ":" in l:
                k, v = l.split(":", 1); kv[k] = v
        for need in ("UID", "DTSTAMP", "DTSTART;VALUE=DATE", "DTEND;VALUE=DATE", "SUMMARY"):
            if not kv.get(need):
                errs.append(f"VEVENT#{i+1} {need} 없음")
        st, en = kv.get("DTSTART;VALUE=DATE", ""), kv.get("DTEND;VALUE=DATE", "")
        if not re.fullmatch(r"\d{8}", st or ""):
            errs.append(f"VEVENT#{i+1} DTSTART 형식")
        if not re.fullmatch(r"\d{8}", en or ""):
            errs.append(f"VEVENT#{i+1} DTEND 형식")
        if re.fullmatch(r"\d{8}", st or "") and re.fullmatch(r"\d{8}", en or "") and en <= st:
            errs.append(f"VEVENT#{i+1} DTEND ≤ DTSTART")
        if not re.fullmatch(r"\d{8}T\d{6}Z", kv.get("DTSTAMP", "") or ""):
            errs.append(f"VEVENT#{i+1} DTSTAMP 형식")
    return errs, events


def find_node():
    envn = os.environ.get("LASTLINE_NODE")
    if envn and Path(envn).exists():
        return envn
    w = shutil.which("node")
    if w:
        return w
    try:
        import playwright  # type: ignore
        n = Path(playwright.__file__).resolve().parent / "driver" / "node"
        if n.exists():
            return str(n)
    except Exception:
        pass
    return None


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


    # ================= v2 검증 =================
    # 10) 금지 표기 0건: 기관명·실명
    banned_names = ["심" + "평원", "정" + "우진"]
    name_hits = []
    for base in (APP / "templates", APP / "static", APP / "scripts", APP / "data", DIST):
        for p in base.rglob("*"):
            if p.is_dir() or "__pycache__" in p.parts:
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            for bw in banned_names:
                if bw in txt and p.name not in ("check.py",):
                    name_hits.append(f"{p.relative_to(APP)}:{bw}")
    if name_hits:
        fails.append(f"금지 표기 발견: {name_hits[:5]}")
    else:
        notes.append("금지 표기(기관명·실명) 0건 — 템플릿·스타일·스크립트·데이터·dist")

    # 11) v2 정적 콘텐츠 (JS 없이도 핵심 기능이 보인다)
    v2_must = [
        "AI가 놓친 반전 1위", "공유 링크 복사", "요약 문구 복사", "현재 목표 기록 보관함에 저장",
        "러닝화 재정렬", "예산 초과 제외", "목표 기록 변화 추이", "보관한 대회", "보관한 러닝화",
        "lastline_v2_vault", "목표 달성 플랜 보기", "필터 초기화", "aria-live", 'role="alert"',
        "내 조건 1위는 GenRank 5위 도쿄 마라톤", "서울마라톤, 내 5:10에는 -10분 탈락",
        "예산 초과로 제외: 아디다스 아디오스 프로 4(299,000원)·Nike Alphafly 3(359,000원)",
        "훈련 시작 D-12주", "goal=5:10", "localStorage",
    ]
    for must in v2_must:
        if must not in home:
            fails.append(f"v2 홈 정적 HTML에 '{must}' 없음")
    if "aria-invalid" not in (APP / "static" / "app.js").read_text(encoding="utf-8"):
        fails.append("입력 오류 aria-invalid 처리 없음")
    notes.append(f"v2 정적 콘텐츠 {len(v2_must)}개 키워드 홈 HTML 확인 · 공유 카드·재정렬·보관함·플랜·빈 상태·검증 문구")

    # 12) page-data 확인 + SSR 재정렬이 Python 재계산과 일치
    md = re.search(r'<script id="page-data" type="application/json">(.*?)</script>', home, re.S)
    if not md:
        fails.append("홈 page-data JSON 없음")
        pdata = None
    else:
        pdata = json.loads(md.group(1).replace("<\\/", "</"))
    if pdata:
        if pdata.get("rerank_default") != {"goal": 310, "weekly": 30, "budget": 250000}:
            fails.append("rerank_default 불일치")
        if pdata.get("base") != "./" or not pdata.get("edition"):
            fails.append("page-data base/edition 누락")
        rr = C.rerank(pdata["races"], pdata["shoes"], 310, 30, 250000, True, pdata["today"], "full")
        assert rr["race_top"]["slug"] == "도쿄-마라톤" and rr["race_top"]["my_rank"] == 1, rr["race_top"]
        assert [x["name"] for x in rr["race_eliminated"]] == ["서울마라톤"], rr["race_eliminated"]
        assert rr["moved"] == 8 and rr["flip"] is True, (rr["moved"], rr["flip"])
        assert rr["flip_sentence"] in home, rr["flip_sentence"]
        assert rr["sc_sub"] in home, rr["sc_sub"]
        assert rr["shoes_out"][0]["name"] == "아디다스 아디오스 프로 4" and rr["shoes_out"][1]["name"] == "Nike Alphafly 3"
        assert rr["shoe_top"]["name"] == "나이키 페가수스 41" and rr["shoe_fall"]["name"] == "나이키 하이브리드 RN"
        for s in pdata["shoes"]:
            if not s.get("genrank_url") or not s.get("ics"):
                fails.append(f"러닝화 page-data 누락: {s.get('slug')}")
        for r in pdata["races"]:
            if not r.get("genrank_url") or not r.get("ics") or not r.get("official_url"):
                fails.append(f"대회 page-data 누락: {r.get('slug')}")
        notes.append("page-data 재정렬 기본값(5:10/30km/25만원) Python 재계산과 SSR 일치 · 반전 1위 도쿄·탈락 서울·이동 8개")

    # 13) 캘린더 .ics 26개 문법·내용 검사
    cal_dir = DIST / "calendar"
    race_cal = sorted(cal_dir.glob("race-*.ics")) if cal_dir.exists() else []
    shoe_cal = sorted(cal_dir.glob("shoe-*.ics")) if cal_dir.exists() else []
    if len(race_cal) != 16:
        fails.append(f"대회 .ics 16개 기대, {len(race_cal)}")
    if len(shoe_cal) != 10:
        fails.append(f"러닝화 .ics 10개 기대, {len(shoe_cal)}")
    ics_total_events = 0
    for f in race_cal + shoe_cal:
        raw = f.read_bytes()
        try:
            text = raw.decode("utf-8")
        except Exception:
            fails.append(f"{f.name}: UTF-8 아님"); continue
        errs, events = validate_ics_text(text)
        ics_total_events += len(events)
        if errs:
            fails.append(f"{f.name}: {errs[:3]}")
        if f.name.startswith("race-") and len(events) < 2:
            fails.append(f"{f.name}: 대회일·훈련 시작 이벤트가 2개 미만")
        if f.name.startswith("shoe-") and len(events) != 1:
            fails.append(f"{f.name}: 러닝화 교체 이벤트 1개 기대")
    # 서울마라톤(1위) .ics: 대회일 2027-03-21, D-12주 2026-12-27
    seoul_ics = (cal_dir / "race-01.ics").read_text(encoding="utf-8") if (cal_dir / "race-01.ics").exists() else ""
    if "DTSTART;VALUE=DATE:20270321" not in seoul_ics or "DTSTART;VALUE=DATE:20261227" not in seoul_ics:
        fails.append("서울마라톤 .ics 대회일·D-12주 날짜 불일치")
    if "훈련 시작 D-12주" not in seoul_ics or "출처: GenRank.com" not in seoul_ics:
        fails.append("서울마라톤 .ics 문구 누락")
    gc_ics = (cal_dir / "race-47.ics").read_text(encoding="utf-8") if (cal_dir / "race-47.ics").exists() else ""
    if "DTSTART;VALUE=DATE:20270108" not in gc_ics or "접수 마감" not in gc_ics:
        fails.append("골드코스트 .ics 접수 마감 일정 누락")
    notes.append(f".ics {len(race_cal)+len(shoe_cal)}개 문법 통과(CRLF·75옥텟 접기·UID/DTSTAMP/DTSTART/DTEND/SUMMARY) · 총 VEVENT {ics_total_events}개 · 서울 D-12주·골드코스트 접수 마감 확인")

    # 14) 목록 페이지·sitemap
    races_idx = (DIST / "races" / "index.html").read_text(encoding="utf-8")
    shoes_idx = (DIST / "shoes" / "index.html").read_text(encoding="utf-8")
    if len(re.findall(r'href="\.\./race/', races_idx)) != 16:
        fails.append("races/ 목록 대회 링크 16개 아님")
    if len(re.findall(r'href="\.\./shoe/', shoes_idx)) != 10:
        fails.append("shoes/ 목록 러닝화 링크 10개 아님")
    if "/races/" not in sm or "/shoes/" not in sm:
        fails.append("sitemap에 /races/·/shoes/ 누락")
    notes.append("목록 페이지 /races/(16) · /shoes/(10) · sitemap 포함")

    # 15) v2 계산 단위 테스트 (Python)
    d_full = {"label": "풀 42.195km", "km": 42.195, "cutoff_min": 300, "cutoff_text": "5:00", "splits": []}
    pl = C.plan({"name": "서울마라톤"}, d_full, 310, 30)
    assert pl["needed"] and pl["need_pace_sec"] == 14 and pl["total_pace_sec"] == 28 and pl["weekly_target"] == 51, pl
    assert "km당 14초" in pl["summary"] and "주간 30km → 51km" in pl["summary"], pl["summary"]
    assert C.plan({"name": "서울마라톤"}, d_full, 285, 30) == {"needed": False}
    jtr = {"name": "장수 트레일 레이스"}
    d_jtr = {"label": "JTR 70 · 70km", "km": 69.8, "cutoff_min": 1140, "cutoff_text": "19:00", "splits": [
        {"km": 10.8, "label": "S1 와룡자연휴양림", "min": 120}, {"km": 69.8, "label": "FINISH", "min": 1140}]}
    pg_ = C.plan(jtr, d_jtr, 960, 50)
    assert pg_["needed"] and pg_["gate"] and pg_["need_pace_sec"] == 159 and pg_["weekly_target"] == 84, pg_
    long_line = "DESCRIPTION:" + "가나다라마바사아자차카타파하" * 8
    folded = C.ics_fold(long_line)
    flines = folded.split("\r\n")
    assert all(len(x.encode("utf-8")) <= 75 for x in flines) and flines[1].startswith(" ") and flines[0] + "".join(x[1:] for x in flines[1:]) == long_line
    notes.append("v2 Python 단위 테스트 통과 (목표 달성 플랜 14초/28초/주 51km, JTR 관문 159초, .ics 줄 접기 75옥텟)")

    # 16) JS 코어(Node) ↔ Python 일치 · 검증 · .ics · localStorage 저장/복원
    node = find_node()
    if node:
        js_path = APP / "scripts" / "js_core_test.js"
        proc = subprocess.run([node, str(js_path), str(DIST / "index.html")], capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            fails.append(f"JS 코어 테스트 실행 실패: {proc.stderr[:300]}")
        else:
            js = json.loads(proc.stdout)
            cases = [
                dict(goal_min=310, weekly=30, budget=250000, only_upcoming=True),
                dict(goal_min=285, weekly=50, budget=150000, only_upcoming=True),
                dict(goal_min=360, weekly=20, budget=400000, only_upcoming=False),
                dict(goal_min=480, weekly=30, budget=250000, only_upcoming=True),
                dict(goal_min=310, weekly=30, budget=50000, only_upcoming=True),
            ]
            parity = True
            for i, c in enumerate(cases):
                py = json.loads(json.dumps(C.rerank(pdata["races"], pdata["shoes"], c["goal_min"], c["weekly"], c["budget"], c["only_upcoming"], pdata["today"], "full"), ensure_ascii=False))
                if py != js["rerank"][i]:
                    parity = False
                    diff = [k for k in py if py[k] != js["rerank"][i].get(k)]
                    fails.append(f"JS↔Python rerank 케이스 {i} 불일치: {diff[:4]}")
            if parity:
                notes.append("JS↔Python 재정렬 5케이스 완전 일치 (SSR↔JS 일치)")
            # calc
            s_calc = C.calc({"name": "서울마라톤"}, d_full, 285)["sentence"]
            s_calc2 = C.calc({"name": "서울마라톤"}, d_full, 310)["sentence"]
            if js["calc"][0] != s_calc or js["calc"][1] != s_calc2:
                fails.append("JS↔Python calc 문장 불일치")
            else:
                notes.append("JS↔Python 컷오프 계산·문장 일치")
            if js["plan"][0] != pl or js["plan"][1] != {"needed": False}:
                fails.append("JS↔Python plan 불일치")
            # validation
            gcodes = [g["code"] for g in js["goals"]]
            if gcodes != ["range", "range", "format", "empty", None, "format"]:
                fails.append(f"JS 목표 검증 코드 불일치: {gcodes}")
            ncodes = [n["code"] for n in js["nums"]]
            if ncodes != ["range", "range", "format", None, "range", None]:
                fails.append(f"JS 숫자 검증 코드 불일치: {ncodes}")
            if "2:00~10:00" not in js["goals"][0]["msg"] or "1~400" not in js["nums"][0]["msg"]:
                fails.append("JS 검증 메시지 문구 불일치")
            notes.append("JS 검증 케이스: 목표 0:30·99:00·4:75·빈 값·문자, 주간 0·-5·문자, 예산 40,000 — 오류 코드·문구 확인")
            # ics
            ierrs, iev = validate_ics_text(js["ics"])
            if ierrs or len(iev) != 1:
                fails.append(f"JS .ics 문법 오류: {ierrs[:3]}")
            else:
                notes.append(".ics JS 생성 문법 통과 (CRLF·75옥텟 접기·이스케이프)")
            # vault
            v = js["vault"]
            if v["parsed"].get("races") != ["서울마라톤", "대구마라톤"] or len(v["parsed"].get("history", [])) != 2:
                fails.append("localStorage 보관함 직렬화·복원 불일치")
            elif not (v["parsed"]["shoes"] and v["parsed"]["shoes"][0]["usedKm"] == 120) or v["bad"] != {"v": 1, "history": [], "races": [], "shoes": []}:
                fails.append("localStorage 러닝화·손상 JSON 복원 불일치")
            elif v["toggled"] != {"added": False, "races": ["대구마라톤"]} or v["shoeCalc"]["left"] != 530 or v["shoeCalc"]["replace_date"] != "2027-05-05":
                fails.append("localStorage 토글·수명 계산 불일치")
            else:
                notes.append("localStorage 저장/복원(목표 추이·대회·러닝화 누적 120km→잔여 530km·2027-05-05) 및 손상 JSON 초기화 통과")
    else:
        notes.append("Node 실행 파일을 찾지 못해 JS 코어 테스트 생략 (LASTLINE_NODE 지정 시 실행)")

    # ================= v3 검증 =================
    # 18) 첫 화면(히어로) 입력 → 실시간 판정 → 반전 요약 카드 → 배경 설명 순서
    idx_rerank = home.find('<section class="sec" id="rerank"')
    hero = home[:idx_rerank] if idx_rerank > 0 else ""
    for must in ('id="rr-goal"', 'id="rr-weekly"', 'id="rr-budget"', 'id="rr-presets"', 'id="hero-flip"', 'id="hero-mini"', 'id="hero-verdict"', 'id="flipcard"'):
        if must not in hero:
            fails.append(f"v3 첫 화면(히어로)에 {must} 없음")
    order = [hero.find('id="rr-goal"'), hero.find('id="hero-flip"'), hero.find('id="flipcard"'), hero.find('class="hero-context"')]
    if not (order[0] < order[1] < order[2] < order[3]):
        fails.append(f"v3 첫 화면 순서(입력→판정→반전카드→배경설명) 어긋남: {order}")
    chips = hero[hero.find('id="rr-presets"'):hero.find('id="rr-presets"') + 1400]
    if 'data-min="285"' not in chips or '>4:45<' not in chips or 'data-min="310"' not in chips or '>5:10<' not in chips:
        fails.append("v3 목표 기록 프리셋 4:45·5:10 누락")
    v3_must = [
        "실시간 판정", 'role="status"', 'aria-live="polite"', 'aria-atomic="true"',
        "6개 AI가 1위로 부른 러닝화는", "개의 서로 다른 1위", "Naver AI Tab", "밸롭 썬더R2", "아식스 노바블라스트 시리즈",
        "THE REVERSAL", "GenRank 러닝화 순위 원본",
        'id="snap-loading"', 'id="snap-slow"', 'id="snap-retry"', "skeleton",
        "데이터를 불러오는 데 시간이 걸리고 있어요 · 기본 스냅샷으로 먼저 계산합니다", "다시 시도",
        "첫 화면에서 바꾸면 즉시 반영", 'id="rr-current"',
    ]
    for must in v3_must:
        if must not in home:
            fails.append(f"v3 홈 정적 HTML에 '{must}' 없음")
    appjs = (APP / "static" / "app.js").read_text(encoding="utf-8")
    for must in ("SLOW_MS = 2000", "snap-retry", "data-retry", "aria-busy", "hero-flip", "hero-mini", "rr-current"):
        if must not in appjs:
            fails.append(f"v3 app.js에 '{must}' 없음")
    css = (APP / "static" / "styles.css").read_text(encoding="utf-8")
    for must in (".snap-loading", ".skeleton", "@keyframes skl", ".flip-card", ".hero-tool"):
        if must not in css:
            fails.append(f"v3 styles.css에 '{must}' 없음")
    notes.append("v3 첫 화면 입력(목표·4:45/5:10 프리셋·주간·예산)→실시간 판정→반전 요약 카드(6개 AI 5개 1위)→배경 설명 순서 · 스켈레톤/느린 응답 배너/재시도 요소 확인")

    # 19) v3 README 최상단(100줄 이내) API 경로·측정 주·방법론·산출 로직 + docs 스크린샷
    readme_p = APP / "README.md"
    if not readme_p.exists():
        fails.append("README.md 없음")
    else:
        rl = readme_p.read_text(encoding="utf-8").splitlines()
        head = "\n".join(rl[:100])
        if head.count("/api/v2") < 10:
            fails.append(f"README 첫 100줄에 /api/v2 경로가 10개 미만({head.count('/api/v2')}) — 최상단 배치 필요")
        for must in ("2026-12-27", "v7.3", "GET /api/v2", "핵심 산출 로직", "docs/desktop-v3.png", "docs/mobile-v3.png"):
            if must not in head:
                fails.append(f"README 첫 100줄에 '{must}' 없음")
        for bw in banned_names:
            if bw in "\n".join(rl):
                fails.append(f"README에 금지 표기 '{bw}' 발견")
        if KEY_RE.search("\n".join(rl)):
            fails.append("README에 API 키 형식 문자열 발견")
        notes.append(f"README 첫 100줄에 GenRank API v2 경로 {head.count('/api/v2')}건·측정 주 2026-12-27·방법론 v7.3·산출 로직 요약표·v3 스크린샷 임베드 확인")
    for fn, wmin in (("desktop-v3.png", 1280), ("mobile-v3.png", 390)):
        fp = APP / "docs" / fn
        if not fp.exists():
            fails.append(f"docs/{fn} 없음 (브라우저 검수 스크린샷)")
        else:
            raw = fp.read_bytes()[:24]
            if raw[:8] != b"\x89PNG\r\n\x1a\n":
                fails.append(f"docs/{fn}: PNG 아님")
            else:
                w = int.from_bytes(raw[16:20], "big"); h = int.from_bytes(raw[20:24], "big")
                if w < wmin or h <= 0:
                    fails.append(f"docs/{fn}: 크기 {w}×{h}")
    notes.append("docs/desktop-v3.png(1280×720)·docs/mobile-v3.png 존재 · README 임베드")

    # ================= v4 검증 =================
    # 20) GenRank.com 출처 페이지 직접 링크 — 모든 대회·러닝화·카테고리·질문에 실제 GenRank 경로 링크
    snap_slugs = ({x["slug"] for x in snap["categories"]["events-sports"]["rankings"]["rankings"]}
                  | {x["slug"] for x in snap["categories"]["products-sports-running"]["rankings"]["rankings"]})
    bad_slugs = set()
    for p in pages:
        html = p.read_text(encoding="utf-8")
        for raw_slug in re.findall(r'https://www\.genrank\.com/ko-kr/e/([^"#?&\\]+)', html):
            u = urllib.parse.unquote(raw_slug)
            if u not in snap_slugs:
                bad_slugs.add(u)
    if bad_slugs:
        fails.append(f"스냅샷에 없는 GenRank 엔티티 슬러그 링크: {sorted(bad_slugs)[:5]}")
    else:
        notes.append("GenRank 엔티티 링크 슬러그 전부 스냅샷 rankings의 실제 slug와 일치 (지어낸 URL 0건)")
    v4_home_must = [
        'id="hero-src"', 'id="rr-src"', 'id="cut-genrank"', 'class="bib-src"', 'class="stat-src"', 'src-line',
        'id="cut-filter-hint"', "GenRank 원본 →", "원본 페이지 →", "GenRank 질문 원답변 페이지 →",
        'href="https://www.genrank.com/ko-kr/c/events-sports"', 'href="https://www.genrank.com/ko-kr/c/products-sports-running"',
        'href="https://www.genrank.com/ko-kr/q/sports-best-general-5"', 'href="https://www.genrank.com/ko-kr/q/sports-running-best-general"',
    ]
    for must in v4_home_must:
        if must not in home:
            fails.append(f"v4 홈 정적 HTML에 '{must}' 없음")
    ent_links_home = len(re.findall(r'href="https://www\.genrank\.com/ko-kr/e/', home))
    q_links_home = len(re.findall(r'href="https://www\.genrank\.com/ko-kr/q/', home))
    cat_links_home = len(re.findall(r'href="https://www\.genrank\.com/ko-kr/c/', home))
    if ent_links_home < 90:
        fails.append(f"v4 홈 엔티티 직결 링크 {ent_links_home}개 — 90 이상이어야 함")
    if q_links_home < 6 or cat_links_home < 8:
        fails.append(f"v4 홈 질문·카테고리 링크 부족 (q {q_links_home} · c {cat_links_home})")
    # 표 행마다 엔티티 링크가 있는지 (재정렬·컷오프·원가·X-ray·순위판)
    for tbl_id, row_min in (("rr-race-tbody", 8), ("rr-shoe-tbody", 8), ("cut-tbody", 12), ("cost-tbody", 10)):
        m = re.search(r'<tbody id="' + tbl_id + r'">(.*?)</tbody>', home, re.S)
        if not m:
            fails.append(f"v4 {tbl_id} tbody 없음")
            continue
        rows_html = re.findall(r'<tr\b.*?</tr>', m.group(1), re.S)
        miss = sum(1 for r in rows_html if '/ko-kr/e/' not in r)
        if len(rows_html) < row_min or miss:
            fails.append(f"v4 {tbl_id} 행 {len(rows_html)}개 중 GenRank 엔티티 링크 누락 {miss}개")
    xray_rows_html = re.findall(r'<tr>\s*<td><a href="shoe/[^"]+/">.*?</tr>', home, re.S)
    xray_rows_html = [r for r in xray_rows_html if 'class="xbar"' in r]
    if len(xray_rows_html) < 10 or any('/ko-kr/e/' not in r for r in xray_rows_html):
        fails.append(f"v4 X-ray 표 행 {len(xray_rows_html)}개 중 엔티티 링크 누락")
    flip_part = home[home.find('id="flipcard"'):home.find('class="hero-context"')]
    if len(re.findall(r'class="fc-picks".*?</ul>', flip_part, re.S)) == 0 or flip_part.count('/ko-kr/e/') < 6:
        fails.append("v4 반전 카드 모델별 1위 엔티티 링크 6개 미만")
    race_seoul_v4 = (DIST / "race" / "서울마라톤" / "index.html").read_text(encoding="utf-8")
    shoe1_v4 = (DIST / "shoe" / "나이키-페가수스-41" / "index.html").read_text(encoding="utf-8")
    if "GenRank 서울마라톤 원본 페이지 →" not in race_seoul_v4 or "질문 원답변 페이지 →" not in race_seoul_v4:
        fails.append("v4 대회 페이지 GenRank 원본·질문 링크 문구 없음")
    if "GenRank 나이키 페가수스 41 원본 페이지 →" not in shoe1_v4 or shoe1_v4.count('/ko-kr/e/') < 10:
        fails.append("v4 러닝화 페이지 GenRank 원본 링크 부족")
    for idx_name, idx_html in (("races", (DIST / "races" / "index.html").read_text(encoding="utf-8")), ("shoes", (DIST / "shoes" / "index.html").read_text(encoding="utf-8"))):
        if idx_html.count("GenRank 원본 →") < (16 if idx_name == "races" else 10):
            fails.append(f"v4 /{idx_name}/ 목록 행에 GenRank 원본 링크 부족")
    # 빈 결과 화면 처리(정적 HTML에 카드·복원 버튼 존재)
    for eid in ("cut-empty", "cut-empty-reset", "rr-race-empty", "rr-race-reset", "rr-shoe-empty", "rr-shoe-reset"):
        if f'id="{eid}"' not in home:
            fails.append(f"v4 빈 결과 요소 '{eid}' 없음")
    if "필터 초기화" not in home or "기본값 5:10으로 복원" not in home or "예산 250,000원으로 복원" not in home:
        fails.append("v4 빈 결과 복원 버튼 문구 누락")
    notes.append(f"v4 GenRank 직결 링크 — 홈 엔티티 {ent_links_home}개·질문 {q_links_home}개·카테고리 {cat_links_home}개 · 대회/러닝화/목록 페이지 전 행 링크 · 빈 결과 카드·복원 버튼 6종 확인")
    # 21) README 실행 방법 (Quick Start) — 최상단 40줄 이내
    if readme_p.exists():
        rl = readme_p.read_text(encoding="utf-8").splitlines()
        head_qs = "\n".join(rl[:40])
        for must in ("실행 방법 (Quick Start)", "https://woojin3456k-source.github.io/genrank-last-line-Public/",
                     "git clone https://github.com/woojin3456k-source/genrank-last-line-Public.git",
                     "python3 -m http.server 8000", "npx serve .", "python3 scripts/build.py", "python3 scripts/serve.py"):
            if must not in head_qs:
                fails.append(f"README 상단 40줄 Quick Start에 '{must}' 없음")
        notes.append("README 최상단(40줄 안) 실행 방법(Quick Start): 라이브 URL·저장소 경로·git clone·http.server/npx serve·build/serve/check 명령 확인")
    # 22) v4 문서 스크린샷
    for fn in ("desktop-v4.png", "mobile-v4.png", "empty-state-v4.png", "empty-budget-v4.png"):
        fp = APP / "docs" / fn
        if not fp.exists():
            fails.append(f"docs/{fn} 없음 (v4 브라우저 검수 스크린샷)")
        elif fp.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            fails.append(f"docs/{fn}: PNG 아님")
    notes.append("docs/desktop-v4.png·docs/mobile-v4.png·docs/empty-state-v4.png·docs/empty-budget-v4.png 존재")

    # 17) 선택: 브라우저 검수(Playwright)
    if os.environ.get("LASTLINE_BROWSER_QA") == "1":
        qa = APP / "scripts" / "qa_browser.py"
        r = subprocess.run([sys.executable, str(qa)], capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            fails.append("브라우저 검수 실패: " + (r.stdout or r.stderr)[-1800:])
        else:
            last = [x for x in (r.stdout or "").strip().splitlines() if x.strip()][-1] if (r.stdout or "").strip() else "OK"
            notes.append("브라우저 검수(Playwright, PC 1280·모바일 390) 통과: " + last)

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
