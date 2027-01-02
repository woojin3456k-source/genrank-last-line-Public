#!/usr/bin/env python3
"""v2 브라우저 검수: SSR↔JS 일치, 상호작용, localStorage 저장/복원, .ics 다운로드, 빈 결과·오류,
PC(1280)·모바일(390) 레이아웃 가로 넘침 0건, 스크린샷 저장.

    LD_LIBRARY_PATH=... PLAYWRIGHT_BROWSERS_PATH=... python3 scripts/qa_browser.py
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
DIST = APP / "dist"
OUT = APP.parent / "v3-shots"
DOCS = APP / "docs"
OUT.mkdir(parents=True, exist_ok=True)
DOCS.mkdir(parents=True, exist_ok=True)
PORT = 8791
BASE = f"http://127.0.0.1:{PORT}/"

from playwright.sync_api import sync_playwright  # noqa: E402

fails: list[str] = []
notes: list[str] = []


def check(cond, msg):
    if cond:
        notes.append("OK  " + msg)
    else:
        fails.append(msg)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=str(DIST))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def attach_err(pg, errs):
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" and "cdn.jsdelivr" not in m.text and "Failed to load resource" not in m.text else None)


def main() -> int:
    srv = start_server()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1280, "height": 720}, accept_downloads=True)
        ctx.set_default_timeout(6000)
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=f"http://127.0.0.1:{PORT}")
        errs: list[str] = []
        pg = ctx.new_page()
        attach_err(pg, errs)
        pg.goto(BASE, wait_until="load")
        pg.wait_for_timeout(700)

        # ---- 1) SSR ↔ JS 일치 (JS 끈 페이지와 비교) ----
        ctx_nojs = b.new_context(viewport={"width": 1280, "height": 900}, java_script_enabled=False)
        ctx_nojs.set_default_timeout(6000)
        pn = ctx_nojs.new_page()
        pn.goto(BASE, wait_until="load")
        for sel in ["#rr-flip", "#rr-top", "#rr-top-sub", "#rr-ai-top", "#rr-ai-top-sub", "#rr-flips", "#rr-flip-sub",
                    "#hero-flip", "#hero-mini", "#hero-stamp", "#rr-current", "#hero-src", "#rr-src", "#cut-genrank", "#cut-filter-hint",
                    "#sc-big", "#sc-sub", "#sc-goal", "#sc-weekly", "#sc-budget", "#sc-moved", "#sc-shoe",
                    "#rr-race-tbody", "#rr-shoe-tbody", "#rr-shoe-out", "#cut-tbody", "#cost-tbody"]:
            a, c = norm(pn.inner_text(sel)), norm(pg.inner_text(sel))
            check(a == c, f"SSR↔JS 일치 {sel}" + ("" if a == c else f"\n   SSR: {a[:160]}\n   JS : {c[:160]}"))
        ctx_nojs.close()
        check(pg.locator("#rr-race-tbody tr").count() == 8, "기본 재정렬 대회 행 8개(예정 8개: 탈락 1 + 통과 7)")
        check(pg.locator("#rr-shoe-tbody tr").count() == 8, "기본 재정렬 러닝화 행 8개(예산 25만원)")
        check(pg.locator("#rr-shoe-out .elim-item").count() == 2, "예산 초과 제외 2개 표시")
        check("서울마라톤" in pg.inner_text("#rr-flip") and "-10분" in pg.inner_text("#rr-flip"), "기본 반전 문장: AI 1위 서울마라톤 -10분 탈락")
        check("도쿄 마라톤" in pg.inner_text("#rr-top"), "기본 내 조건 1위 = 도쿄 마라톤")
        check(pg.evaluate("document.getElementById('data-banner').hidden") is True, "스냅샷 정상 로드 시 배지 숨김")
        check(pg.evaluate("location.hash").startswith("#goal=5:10") or "%3A" in pg.evaluate("location.hash"), "주소 해시에 재정렬 조건 기록 " + pg.evaluate("location.hash"))

        # ---- 1b) v3: 첫 화면(above the fold) 입력·실시간 판정 + 반전 요약 카드 ----
        def in_view(page, sel, vh, vw):
            r = page.evaluate("(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return [r.left,r.top,r.right,r.bottom,r.width,r.height];}", sel)
            if not r:
                return False, None
            ok = (r[4] > 0 and r[5] > 0 and r[0] >= -1 and r[1] >= -1 and r[2] <= vw + 1 and r[3] <= vh + 1)
            return ok, [round(x) for x in r]

        for sel in ["#rr-goal", '#rr-presets [data-min="285"]', '#rr-presets [data-min="310"]', "#rr-weekly", "#rr-budget", "#hero-flip"]:
            ok, r = in_view(pg, sel, 720, 1280)
            check(ok, f"PC 1280×720 첫 뷰포트 안에 {sel}" + ("" if ok else f" rect={r}"))
        check(pg.inner_text('#rr-presets [data-min="285"]').strip() == "4:45" and pg.inner_text('#rr-presets [data-min="310"]').strip() == "5:10", "목표 기록 프리셋 4:45·5:10 표시")
        check(pg.inner_text("#hero-flip") == pg.inner_text("#rr-flip"), "히어로 실시간 판정 문장 = 재정렬 결과 문장")
        hv_b = pg.evaluate("(s)=>{const r=document.querySelector(s).getBoundingClientRect(); return [r.top,r.bottom];}", "#hero-verdict")
        fc_t = pg.evaluate("(s)=>{const r=document.querySelector(s).getBoundingClientRect(); return [r.top,r.bottom];}", "#flipcard")
        check(fc_t[0] >= hv_b[1] - 1 and (fc_t[0] - hv_b[1]) <= 30, f"반전 요약 카드가 첫 화면 결과 바로 아래 (결과 하단 {round(hv_b[1])} → 카드 상단 {round(fc_t[0])})")
        fc_txt = pg.inner_text("#flipcard")
        check("5개의 서로 다른 1위" in fc_txt and "Naver AI Tab" in fc_txt and "밸롭 썬더R2" in fc_txt and "아식스 노바블라스트 시리즈" in fc_txt, "반전 카드: 6개 AI가 낸 5개의 다른 1위·모델별 1위")
        check(pg.get_attribute("#hero-verdict", "role") == "status" and pg.get_attribute("#hero-verdict", "aria-live") == "polite", "히어로 판정 role=status · aria-live=polite")
        pg.screenshot(path=str(DOCS / "desktop-v3.png"), full_page=False)
        # 첫 화면 프리셋 클릭 → 실시간 재계산
        pg.click('#rr-presets [data-min="285"]'); pg.wait_for_timeout(150)
        hf445 = pg.inner_text("#hero-flip")
        check(pg.input_value("#rr-goal") == "4:45" and "+15분 여유(주의)" in hf445 and "도쿄 마라톤" in hf445 and hf445 == pg.inner_text("#rr-flip"), "4:45 프리셋 클릭 → 첫 화면 판정 즉시 갱신(+15분 주의 → 안전 등급 1위 도쿄)")
        check(pg.get_attribute('#rr-presets [data-min="285"]', "aria-pressed") == "true" and pg.get_attribute('#rr-presets [data-min="310"]', "aria-pressed") == "false", "선택 프리셋 aria-pressed 동기화")
        pg.click('#rr-presets [data-min="240"]'); pg.wait_for_timeout(150)
        check(pg.input_value("#rr-goal") == "4:00" and "내 조건에서도 1위" in pg.inner_text("#hero-flip"), "4:00 프리셋 클릭 → 순위 유지 판정")
        pg.click('#rr-presets [data-min="310"]'); pg.wait_for_timeout(150)
        check(pg.input_value("#rr-goal") == "5:10" and "서울마라톤" in pg.inner_text("#hero-flip") and "-10분 탈락" in pg.inner_text("#hero-flip"), "5:10 프리셋 클릭 → 반전 판정 복귀")

        # ---- 1c) v4: GenRank 원본 페이지 직접 링크 ----
        src_bad = pg.evaluate("""() => {
          const bad = [];
          document.querySelectorAll('#main a').forEach(a => {
            const t = (a.textContent || '').trim();
            if (!/원본|원답변|원본 페이지/.test(t)) return;
            if (!a.href.startsWith('https://www.genrank.com/')) bad.push('host:' + t + ':' + a.href);
            if (a.target !== '_blank' || !(a.rel || '').includes('noopener')) bad.push('attrs:' + t);
          });
          return bad;
        }""")
        check(len(src_bad) == 0, "v4 본문의 모든 ‘GenRank 원본/원답변’ 링크가 genrank.com + 새 창(noopener)" + ("" if not src_bad else " " + str(src_bad[:4])))
        src_n = pg.evaluate("""() => {
          const q = (s) => [...document.querySelectorAll(s)];
          const eachHas = (rows, sel) => rows.filter(r => !r.querySelector(sel)).length;
          const ent = 'a[href*="/ko-kr/e/"]';
          return {
            total: document.querySelectorAll('#main a[href^="https://www.genrank.com/"]').length,
            rrRace: [q('#rr-race-tbody tr').length, eachHas(q('#rr-race-tbody tr'), ent)],
            rrShoe: [q('#rr-shoe-tbody tr').length, eachHas(q('#rr-shoe-tbody tr'), ent)],
            cut: [q('#cut-tbody tr').length, eachHas(q('#cut-tbody tr'), ent)],
            cost: [q('#cost-tbody tr').length, eachHas(q('#cost-tbody tr'), ent)],
            xray: [q('.tbl-xray tbody tr').length, eachHas(q('.tbl-xray tbody tr'), ent)],
            rankRows: [q('#rank .tbl tbody tr').length, eachHas(q('#rank .tbl tbody tr'), ent)],
            picks: q('#flipcard .fc-picks a[href*="/ko-kr/e/"]').length,
            bib: !!document.querySelector('.bib-src a[href*="/ko-kr/e/"]'),
            stat: q('.stat-src').length,
            ledgerSrc: q('.src-line a[href*="/ko-kr/q/"]').length
          };
        }""")
        check(src_n["total"] >= 100, f"v4 홈 본문 GenRank 직결 링크 {src_n['total']}개(≥100)")
        for key, label in [("rrRace", "재정렬 대회 행"), ("rrShoe", "재정렬 러닝화 행"), ("cut", "컷오프 행"), ("cost", "원가 행"), ("xray", "X-ray 행"), ("rankRows", "순위판 행")]:
            tot, miss = src_n[key]
            check(tot > 0 and miss == 0, f"v4 {label} {tot}개 모두 GenRank 엔티티 링크 포함" + ("" if miss == 0 else f" 누락 {miss}"))
        check(src_n["picks"] == 6, f"v4 반전 카드 6개 모델 1위에 GenRank 엔티티 링크({src_n['picks']}/6)")
        check(src_n["bib"] is True, "v4 서울마라톤 배번호 카드에 GenRank 원본 링크")
        check(src_n["stat"] == 3 and src_n["ledgerSrc"] >= 2, f"v4 통계 카드 3개·원답변 ledger 출처 링크 {src_n['ledgerSrc']}개")
        hs = pg.inner_text("#hero-src")
        check("GenRank 도쿄 마라톤 원본 페이지" in hs and pg.locator("#hero-src a").count() >= 2, "v4 첫 화면 판정 옆 GenRank 원본 페이지 링크: " + hs[:80])
        pg.click('#rr-presets [data-min="240"]'); pg.wait_for_timeout(150)
        hs400 = pg.inner_text("#hero-src")
        check("도쿄" not in hs400 and "서울마라톤" in hs400 and pg.locator("#hero-src a").count() == 2, "v4 4:00 프리셋 → 원본 링크가 서울마라톤(2개)으로 갱신: " + hs400[:70])
        pg.click('#rr-presets [data-min="310"]'); pg.wait_for_timeout(150)
        check("도쿄 마라톤" in pg.inner_text("#hero-src"), "v4 5:10 복귀 → 원본 링크 도쿄 마라톤 포함 재갱신")
        # 컷오프 결과 패널의 원본 링크가 선택 대회를 따라 바뀜
        pg.locator("#cut-tbody tr", has_text="대구마라톤").locator("td").first.click(); pg.wait_for_timeout(150)
        cg = pg.get_attribute("#cut-genrank", "href") or ""
        check("%EB%8C%80%EA%B5%AC" in cg.upper() or "대구" in pg.inner_text("#cut-genrank"), "v4 컷오프 결과 GenRank 링크가 선택 대회(대구)로 갱신: " + pg.inner_text("#cut-genrank"))
        pg.locator("#cut-tbody tr", has_text="서울마라톤").first.locator("td").first.click(); pg.wait_for_timeout(120)

        # ---- 2) PC 레이아웃: 가로 넘침 0 ----
        ov = pg.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        check(ov[0] <= ov[1] + 1, f"PC 1280 가로 넘침 없음 ({ov[0]} ≤ {ov[1]})")
        pg.screenshot(path=str(OUT / "desktop-full.png"), full_page=True)
        for sel, name in [("#rerank", "desktop-rerank"), ("#cutoff", "desktop-cutoff"), ("#cost", "desktop-cost"), ("#archive", "desktop-archive")]:
            pg.locator(sel).screenshot(path=str(OUT / f"{name}.png"))

        # ---- 3) 재정렬 상호작용 ----
        pg.fill("#rr-goal", "4:00")
        pg.wait_for_timeout(120)
        check("내 조건에서도 1위" in pg.inner_text("#rr-flip"), "4:00 입력 → 순위 유지 문장(반전 없음)")
        check(pg.locator("#rr-race-tbody tr").count() == 8 and pg.locator("#rr-race-tbody tr.is-out").count() == 0, "4:00 입력 → 탈락 0개, 8개 모두 통과")
        pg.fill("#rr-goal", "6:00"); pg.wait_for_timeout(120)
        check(pg.locator("#rr-race-tbody tr.is-out").count() == 1 and "서울마라톤" in pg.inner_text("#rr-race-tbody tr.is-out"), "6:00 입력 → AI 1위 서울마라톤 컷 초과 탈락")
        check("도쿄 마라톤" in pg.inner_text("#rr-top"), "6:00 입력 → 내 조건 1위 도쿄 마라톤")
        pg.fill("#rr-goal", "4:00"); pg.wait_for_timeout(120)
        pg.fill("#rr-goal", "0:30")
        pg.wait_for_timeout(120)
        check(pg.is_visible("#rr-error") and "2:00~10:00" in pg.inner_text("#rr-error"), "목표 0:30 → 범위 검증 오류 배너")
        check("내 조건에서도 1위" in pg.inner_text("#rr-flip"), "잘못된 입력 중 직전 유효 결과 유지")
        check(pg.get_attribute("#rr-goal", "aria-invalid") == "true", "오류 입력 aria-invalid=true")
        pg.click("#rr-error [data-restore-btn]")
        pg.wait_for_timeout(120)
        check(pg.input_value("#rr-goal") == "4:45" and pg.is_hidden("#rr-error"), "복원 버튼 → 기본값 4:45, 오류 배너 닫힘")
        pg.fill("#rr-goal", "99:00"); pg.wait_for_timeout(100)
        check(pg.is_visible("#rr-error"), "목표 99:00 → 검증 오류")
        pg.click("#rr-error [data-restore-btn]"); pg.wait_for_timeout(80)
        pg.fill("#rr-goal", "5:10"); pg.wait_for_timeout(120)
        pg.fill("#rr-weekly", "0"); pg.wait_for_timeout(120)
        check(pg.is_visible("#rr-error") and "1~400" in pg.inner_text("#rr-error"), "주간 거리 0 → 검증 오류")
        check(pg.input_value("#cost-weekly") == "30", "공유 주간 거리 입력은 유효값 30 유지")
        pg.click("#rr-error [data-restore-btn]"); pg.wait_for_timeout(100)
        pg.fill("#rr-weekly", "-5"); pg.wait_for_timeout(100)
        check(pg.is_visible("#rr-error"), "주간 거리 -5 → 검증 오류")
        pg.click("#rr-error [data-restore-btn]"); pg.wait_for_timeout(100)
        pg.fill("#rr-budget", ""); pg.wait_for_timeout(100)
        check(pg.is_visible("#rr-error") and "비어 있습니다" in pg.inner_text("#rr-error"), "예산 빈 값(문자 입력은 number 칸에서 빈 값) → 검증 오류")
        pg.click("#rr-error [data-restore-btn]"); pg.wait_for_timeout(100)
        check(pg.input_value("#rr-budget") == "250000", "예산 복원 → 250000")
        # 빈 결과: 예산 50000 → 러닝화 0개
        pg.fill("#rr-budget", "50000"); pg.wait_for_timeout(150)
        check(pg.is_visible("#rr-shoe-empty") and pg.is_hidden("#rr-shoe-table"), "예산 50,000원 → 러닝화 빈 상태 카드")
        check("가장 싼 러닝화" in pg.inner_text("#rr-shoe-empty-b"), "빈 상태 문구에 최저가 안내")
        pg.locator("#rr-shoe-empty").scroll_into_view_if_needed(); pg.wait_for_timeout(120)
        pg.screenshot(path=str(DOCS / "empty-budget-v4.png"), full_page=False)
        pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(80)
        pg.click("#rr-shoe-reset"); pg.wait_for_timeout(150)
        check(pg.is_visible("#rr-shoe-table") and pg.input_value("#rr-budget") == "250000", "빈 상태 복원 버튼 → 예산 250000, 표 복귀")
        # 전원 탈락 빈 상태: 2:00
        pg.fill("#rr-goal", "8:00"); pg.wait_for_timeout(150)
        check(pg.is_visible("#rr-race-empty") and pg.is_hidden("#rr-race-table"), "8:00 → 대회 전원 탈락 빈 상태 카드")
        pg.click("#rr-race-reset"); pg.wait_for_timeout(150)
        check(pg.is_visible("#rr-race-table") and pg.input_value("#rr-goal") == "5:10", "전원 탈락 복원 버튼 → 5:10, 표 복귀")
        # 지난 대회 포함
        pg.click("[data-rr-past='1']"); pg.wait_for_timeout(150)
        check(pg.locator("#rr-race-tbody tr").count() == 12, "지난 대회 포함 → 풀코스 12개 대회")
        pg.click("[data-rr-past='0']"); pg.wait_for_timeout(150)
        check(pg.locator("#rr-race-tbody tr").count() == 8, "예정 대회만 → 8개")

        # ---- 4) 공유 링크·해시 ----
        pg.click("#rr-copy"); pg.wait_for_timeout(250)
        check("복사했습니다" in pg.inner_text("#rr-copy-status"), "공유 링크 복사 성공 문구: " + pg.inner_text("#rr-copy-status")[:60])
        clip = pg.evaluate("navigator.clipboard.readText()")
        check("#goal=5:10" in clip and "budget=250000" in clip, "클립보드에 해시 링크: " + clip[-50:])
        pg.click("#rr-copy-text"); pg.wait_for_timeout(200)
        check("요약 문구를 복사했습니다" in pg.inner_text("#rr-copy-status"), "요약 문구 복사 성공")
        pg2 = ctx.new_page()
        pg2.goto(clip.replace("5:10", "5:30") + "&weekly=45&budget=180000", wait_until="load")
        pg2.wait_for_timeout(500)
        check(pg2.input_value("#rr-goal") == "5:30" and pg2.input_value("#rr-weekly") == "45" and pg2.input_value("#rr-budget") == "180000", "해시 파라미터로 입력·결과 복원")
        check("5:30" in pg2.inner_text("#rr-flip") and "180,000원" in pg2.inner_text("#sc-budget"), "해시 복원 결과가 화면에 반영")
        pg2.close()

        # ---- 5) 컷오프 표 필터·빈 상태 ----
        pg.fill("#cut-search", "없는대회xyz"); pg.wait_for_timeout(150)
        check(pg.is_visible("#cut-empty") and pg.is_hidden("#cut-table"), "검색 0건 → 빈 상태 카드 + 표 숨김")
        check(pg.inner_text("#cut-tbl-count") == "0", "검색 0건 → 개수 0 표시")
        check("검색어를 지우거나" in pg.inner_text("#cut-empty-b") and pg.inner_text("#cut-empty-reset") == "필터 초기화", "빈 상태 카드 안내 문구 + [필터 초기화] 버튼")
        pg.locator("#cut-empty").scroll_into_view_if_needed(); pg.wait_for_timeout(120)
        pg.screenshot(path=str(DOCS / "empty-state-v4.png"), full_page=False)
        pg.evaluate("document.querySelector('#cutoff').scrollIntoView()"); pg.wait_for_timeout(120)
        pg.click("#cut-empty-reset"); pg.wait_for_timeout(150)
        check(pg.is_visible("#cut-table") and pg.locator("#cut-tbody tr").count() == 12 and pg.input_value("#cut-search") == "", "필터 초기화 → 12개 복귀, 검색어 비움")
        pg.fill("#cut-search", "대구"); pg.wait_for_timeout(120)
        check(pg.locator("#cut-tbody tr").count() == 1 and "대구마라톤" in pg.inner_text("#cut-tbody"), "검색 '대구' → 1개")
        pg.fill("#cut-search", ""); pg.wait_for_timeout(120)
        pg.click("[data-cut-filter='over']"); pg.wait_for_timeout(150)
        check(pg.locator("#cut-tbody tr").count() == 0 and pg.is_visible("#cut-empty"), "4:45 + '컷 초과만' 조합 → 0건 빈 상태")
        pg.fill("#cut-search", "대구"); pg.wait_for_timeout(120)
        check(pg.is_visible("#cut-empty"), "필터+검색 조합 0건 유지")
        pg.click("#cut-empty-reset"); pg.wait_for_timeout(150)

        # ---- 6) 컷오프 검증·목표 달성 플랜 ----
        pg.fill("#cut-goal", "0:30"); pg.wait_for_timeout(120)
        check(pg.is_visible("#cut-error") and "2:00~10:00" in pg.inner_text("#cut-error"), "컷오프 목표 0:30 → 검증 오류")
        pg.click("#cut-error [data-restore-btn]"); pg.wait_for_timeout(120)
        check(pg.input_value("#cut-goal") == "4:45", "컷오프 복원 → 4:45")
        pg.fill("#cut-goal", "5:10"); pg.wait_for_timeout(150)
        check("-10분" in pg.inner_text("#cut-margin") or "0:10 느리다" in pg.inner_text("#cut-line"), "5:10 → 서울마라톤 컷 초과 표시")
        check(pg.is_visible("#cut-plan-btn"), "컷 초과 시 목표 달성 플랜 버튼 표시")
        pg.click("#cut-plan-btn"); pg.wait_for_timeout(150)
        plan = pg.inner_text("#cut-plan")
        check(pg.is_visible("#cut-plan") and "km당 14초" in plan and "51 km" in plan, "목표 달성 플랜: km당 14초 단축·주간 51km")
        check("대안 대회" in plan and pg.locator("#cut-plan [data-plan-pick]").count() >= 1, "플랜에 대안 대회 추천 표시")
        pg.locator("#cut-plan [data-plan-pick]").first.click(); pg.wait_for_timeout(200)
        check(pg.is_hidden("#cut-plan"), "대안 대회 클릭 → 선택 변경·플랜 닫힘")
        pg.fill("#cut-goal", "4:45"); pg.wait_for_timeout(150)
        check(pg.is_hidden("#cut-plan-btn"), "컷 안에 들면 플랜 버튼 숨김")
        # 동작: 공식 링크·ics
        href = pg.get_attribute("#cut-official", "href")
        check(href.startswith("http") and pg.get_attribute("#cut-official", "target") == "_blank", "공식 대회 페이지 링크 연결: " + href[:50])
        ics_href = pg.get_attribute("#cut-ics", "href")
        r = pg.request.get(BASE + ics_href.lstrip("./"))
        check(r.ok and b"BEGIN:VCALENDAR" in r.body(), "컷오프 결과 .ics 링크 200 + VCALENDAR")
        # ico 다운로드 이벤트
        with pg.expect_download() as dl:
            pg.click("#cut-ics")
        d = dl.value
        pth = d.path()
        data = Path(pth).read_text(encoding="utf-8")
        check(d.suggested_filename.endswith(".ics") and "BEGIN:VEVENT" in data and "훈련 시작 D-12주" in data, "브라우저 .ics 다운로드: " + d.suggested_filename)

        # ---- 7) 보관함(localStorage) ----
        pg.fill("#cut-goal", "5:10"); pg.wait_for_timeout(150)
        pg.locator("#cut-tbody tr", has_text="서울마라톤").locator("td").first.click(); pg.wait_for_timeout(150)
        pg.click("#cut-book"); pg.wait_for_timeout(220)
        check(pg.get_attribute("#cut-book", "aria-pressed") == "true", "대회 보관 버튼 눌림 상태")
        show = pg.evaluate("localStorage.getItem('lastline_v2_vault')")
        check(show and "서울마라톤" in show, "localStorage에 대회 저장")
        check("서울마라톤" in pg.inner_text("#arch-races") and pg.locator("#arch-races [data-arch-race]").count() == 1, "보관함에 대회 카드 표시")
        # 대구(관문 표 있음) 보관
        pg.fill("#cut-goal", "5:50"); pg.wait_for_timeout(150)
        pg.locator("#cut-tbody tr", has_text="대구마라톤").locator("[data-book-race]").click(); pg.wait_for_timeout(220)
        check("대구마라톤" in pg.inner_text("#arch-races") and "관문" in pg.inner_text("#arch-races"), "관문 있는 대회 보관 → CP 관문표 표시")
        check(pg.locator("#arch-races .tbl-splits-mini tbody tr").count() >= 5, "대구마라톤 CP 관문표 행 렌더")
        # 러닝화 보관 + 누적 주행거리
        pg.locator("#rr-shoe-tbody tr", has_text="나이키 페가수스 41").locator("[data-book-shoe]").click(); pg.wait_for_timeout(220)
        check(pg.locator("#arch-shoes [data-arch-shoe]").count() == 1, "러닝화 보관 카드 표시")
        used = pg.locator("[data-shoe-used='나이키-페가수스-41']")
        used.fill("120"); used.dispatch_event("change"); pg.wait_for_timeout(200)
        txt = pg.inner_text("#arch-shoes")
        check("530 km" in txt and "18%" in txt, "누적 120km → 남은 수명 530km · 18% 소진")
        check("2027-05" in txt or "2027-06" in txt, "남은 수명·주간 30km로 교체 예상일 계산")
        saved = json.loads(pg.evaluate("localStorage.getItem('lastline_v2_vault')"))
        check(any(x["slug"] == "나이키-페가수스-41" and x["usedKm"] == 120 for x in saved["shoes"]), "localStorage에 누적 주행거리 120 저장")
        # 잘못된 누적 거리
        used = pg.locator("[data-shoe-used='나이키-페가수스-41']")
        used.fill("9999"); used.dispatch_event("change"); pg.wait_for_timeout(200)
        check("0~650" in pg.inner_text("#arch-status") or "650" in pg.inner_text("#arch-status"), "누적 9999 → 검증 메시지, 저장 안 함")
        check(pg.input_value("[data-shoe-used='나이키-페가수스-41']") == "120", "잘못된 값은 직전 저장값 120으로 되돌림")
        # 동적 .ics 다운로드
        with pg.expect_download() as dl2:
            pg.click("[data-ics-shoe='나이키-페가수스-41']")
        d2 = dl2.value
        data2 = Path(d2.path()).read_text(encoding="utf-8")
        check(d2.suggested_filename.endswith(".ics") and "BEGIN:VCALENDAR" in data2 and "530km" in data2, "보관함 러닝화 교체일 .ics 다운로드")
        # 목표 기록 변화 추이
        pg.fill("#rr-goal", "5:30"); pg.locator("#rr-goal").dispatch_event("change"); pg.wait_for_timeout(200)
        pg.fill("#rr-goal", "5:00"); pg.locator("#rr-goal").dispatch_event("change"); pg.wait_for_timeout(200)
        hist_txt = pg.inner_text("#arch-history")
        check("5:30" in hist_txt and "5:00" in hist_txt and "단축" in hist_txt, "목표 기록 변화 추이: 5:30 → 5:00 단축 기록")
        check(pg.locator("#arch-history tbody tr").count() >= 2, "변화 추이 표 행 2개 이상")
        pg.screenshot(path=str(OUT / "desktop-archive-filled.png"), full_page=False)
        pg.locator("#archive").screenshot(path=str(OUT / "desktop-archive.png"))

        # ---- 8) 새로고침 후 보관함 복원 ----
        pg.reload(wait_until="load"); pg.wait_for_timeout(700)
        check(pg.locator("#arch-races [data-arch-race]").count() == 2, "새로고침 후 보관 대회 2개 복원")
        check(pg.locator("#arch-shoes [data-arch-shoe]").count() == 1 and pg.input_value("[data-shoe-used='나이키-페가수스-41']") == "120", "새로고침 후 러닝화·누적거리 복원")
        check("5:30" in pg.inner_text("#arch-history") and "5:00" in pg.inner_text("#arch-history"), "새로고침 후 목표 기록 추이 복원")
        check(pg.locator("#cut-book").get_attribute("aria-pressed") == "true", "새로고침 후 대회 ☆ 상태 복원")
        # 보관 해제
        pg.locator("#arch-races [data-arch-race='서울마라톤'] [data-book-race]").click(); pg.wait_for_timeout(220)
        check(pg.locator("#arch-races [data-arch-race]").count() == 1, "보관 해제 → 대회 카드 1개")
        # 전체 삭제
        pg.click("#arch-hist-clear"); pg.wait_for_timeout(220)
        check("아직 저장한 목표 기록이 없습니다" in pg.inner_text("#arch-history"), "기록 전체 삭제 → 빈 상태")

        # ---- 9) 데이터 배너: 스냅샷 로드 실패 + 다시 시도 · 2초 이상 느린 응답 ----
        pg3 = ctx.new_page(); attach_err(pg3, errs)
        pg3.route("**/data/genrank-snapshot.json", lambda route: route.abort())
        pg3.goto(BASE, wait_until="load"); pg3.wait_for_timeout(700)
        check(pg3.is_visible("#data-banner") and "불러오지 못했습니다" in pg3.inner_text("#data-banner"), "스냅샷 로드 실패 → 안내 배지 표시")
        check("서울마라톤" in pg3.inner_text("#rr-flip"), "스냅샷 실패에도 재정렬은 내장 데이터로 동작")
        check(pg3.is_visible("#data-retry"), "스냅샷 실패 배지에 [다시 시도] 버튼")
        pg3.unroute("**/data/genrank-snapshot.json")
        pg3.click("#data-retry"); pg3.wait_for_timeout(700)
        check(pg3.is_hidden("#data-banner") and pg3.is_hidden("#snap-loading"), "다시 시도 성공 → 오류 배지 닫힘")
        pg3.close()

        # 2초 이상 지연: 스켈레톤 → 느린 응답 안내 배너 + 재시도 버튼 → 도착하면 사라짐
        pg6 = ctx.new_page(); attach_err(pg6, errs)
        held = []
        pg6.route("**/data/genrank-snapshot.json", lambda route: held.append(route))
        pg6.goto(BASE, wait_until="domcontentloaded"); pg6.wait_for_timeout(600)
        check(pg6.is_visible("#snap-loading") and pg6.locator("#snap-loading .skeleton").count() >= 3, "스냅샷 로딩 중 스켈레톤·로딩 문구 표시")
        check(pg6.is_hidden("#snap-slow"), "로딩 2초 미만에는 느린 응답 배너 숨김")
        check(pg6.get_attribute("#snap-status", "role") == "status" and pg6.get_attribute("#snap-status", "aria-live") == "polite", "로딩 상태 영역 role=status · aria-live=polite")
        pg6.wait_for_timeout(1700)
        check(pg6.is_visible("#snap-slow") and "시간이 걸리고 있어요" in pg6.inner_text("#snap-slow") and "기본 스냅샷으로 먼저 계산합니다" in pg6.inner_text("#snap-slow"), "2초 이상 지연 → 친절한 느린 응답 안내 배너")
        check(pg6.is_visible("#snap-retry"), "느린 응답 배너에 [다시 시도] 버튼")
        check("서울마라톤" in pg6.inner_text("#hero-flip") and pg6.input_value("#rr-goal") == "5:10", "지연 중에도 기본 스냅샷으로 먼저 계산")
        snap_txt = (DIST / "data" / "genrank-snapshot.json").read_text(encoding="utf-8")
        if held:
            held[0].fulfill(status=200, content_type="application/json; charset=utf-8", body=snap_txt)
        pg6.wait_for_timeout(500)
        check(pg6.is_hidden("#snap-slow") and pg6.is_hidden("#snap-loading"), "스냅샷 도착 → 느린 응답 배너·스켈레톤 사라짐")
        pg6.close()

        # ---- 10) localStorage 차단 환경 ----
        ctx_block = b.new_context(viewport={"width": 1280, "height": 900})
        ctx_block.set_default_timeout(6000)
        ctx_block.add_init_script("Object.defineProperty(window,'localStorage',{configurable:true,get:function(){throw new Error('blocked');}});")
        pg4 = ctx_block.new_page(); attach_err(pg4, errs)
        pg4.goto(BASE, wait_until="load"); pg4.wait_for_timeout(700)
        check(pg4.is_visible("#arch-storage-warn"), "localStorage 차단 → 보관함 안내 배너")
        check("서울마라톤" in pg4.inner_text("#rr-flip"), "localStorage 차단에도 계산·재정렬 동작")
        pg4.click("#cut-book"); pg4.wait_for_timeout(150)
        check("서울마라톤" in pg4.inner_text("#arch-races"), "차단 환경에서도 세션 내 보관(메모리) 동작")
        ctx_block.close()

        # ---- 11) 모바일 390 레이아웃 ----
        ctx_m = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx_m.set_default_timeout(6000)
        pm = ctx_m.new_page(); attach_err(pm, errs)
        pm.goto(BASE, wait_until="load"); pm.wait_for_timeout(700)
        ovm = pm.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        check(ovm[0] <= ovm[1] + 1, f"모바일 390 가로 넘침 없음 ({ovm[0]} ≤ {ovm[1]})")
        for sel in ["#rr-goal", '#rr-presets [data-min="285"]', '#rr-presets [data-min="310"]', "#rr-weekly", "#rr-budget", "#hero-flip"]:
            ok, r = in_view(pm, sel, 844, 390)
            check(ok, f"모바일 390×844 첫 뷰포트 안에 {sel}" + ("" if ok else f" rect={r}"))
        check(pm.inner_text("#hero-flip") == pm.inner_text("#rr-flip"), "모바일 히어로 판정 = 재정렬 결과 문장")
        pm.screenshot(path=str(DOCS / "mobile-v3.png"), full_page=False)
        # 요소가 화면 밖으로 잘리지 않았는지: 주요 버튼·입력의 오른쪽 경계 ≤ 뷰포트
        clipped = pm.evaluate("""() => {
          const bad = [];
          document.querySelectorAll('#rerank button, #rerank input, #rerank a.btn, #cutoff button, #cutoff input, #cutoff a.btn, #archive button, .share-row button, .filterbar input, .hero-v3 button, .hero-v3 input, .hero-v3 a.btn').forEach(el => {
            if (el.closest('.scroll-x')) return;
            const r = el.getBoundingClientRect();
            if (r.width > 0 && (r.right > window.innerWidth + 1 || r.left < -1)) bad.push((el.id || el.textContent || el.tagName).slice(0, 30) + ':' + Math.round(r.left) + '-' + Math.round(r.right));
          });
          return bad;
        }""")
        check(len(clipped) == 0, "모바일 주요 버튼·입력 뷰포트 밖 잘림 0건" + ("" if not clipped else " " + str(clipped[:5])))
        overlap = pm.evaluate("""() => {
          const sels = ['#hero-verdict', '#flipcard', '#rr-result', '#rr-sharecard', '#rr-race-table', '#rr-shoe-table', '#cut-result', '#cost-table', '.filterbar', '#archive'];
          const rects = sels.map(s => { const e = document.querySelector(s); return e ? [s, e.getBoundingClientRect()] : null; }).filter(Boolean).filter(x => x[1].width > 0);
          const bad = [];
          for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
            const a = rects[i][1], c = rects[j][1];
            const ox = Math.min(a.right, c.right) - Math.max(a.left, c.left);
            const oy = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
            if (ox > 2 && oy > 2) bad.push(rects[i][0] + ' x ' + rects[j][0]);
          }
          return bad;
        }""")
        check(len(overlap) == 0, "모바일 주요 섹션 겹침 0건" + ("" if not overlap else " " + str(overlap)))
        pm.screenshot(path=str(OUT / "mobile-full.png"), full_page=True)
        for sel, name in [("#rerank", "mobile-rerank"), ("#cutoff", "mobile-cutoff"), ("#cost", "mobile-cost"), ("#archive", "mobile-archive")]:
            pm.locator(sel).screenshot(path=str(OUT / f"{name}.png"))
        pm.fill("#rr-goal", "0:30"); pm.wait_for_timeout(150)
        check(pm.is_visible("#rr-error"), "모바일에서도 검증 오류 배너 표시")
        pm.screenshot(path=str(OUT / "mobile-error.png"), full_page=False)
        ctx_m.close()

        # ---- 12) 대회 페이지 · 러닝화 페이지 ----
        pr = ctx.new_page(); attach_err(pr, errs)
        pr.goto(BASE + "race/%EC%84%9C%EC%9A%B8%EB%A7%88%EB%9D%BC%ED%86%A4/", wait_until="load"); pr.wait_for_timeout(600)
        check(pr.locator("#r-line").count() == 1 and "15분 여유" in pr.inner_text("#r-line"), "대회 페이지 SSR 계산 유지")
        pr.fill("#goal", "0:30"); pr.wait_for_timeout(150)
        check(pr.is_visible("#race-error") and "2:00~10:00" in pr.inner_text("#race-error"), "대회 페이지 목표 0:30 → 검증 오류")
        pr.click("#race-error [data-restore-btn]"); pr.wait_for_timeout(150)
        pr.fill("#goal", "5:10"); pr.wait_for_timeout(150)
        check(pr.is_visible("#race-plan-btn"), "대회 페이지 5:10 → 목표 달성 플랜 버튼")
        pr.click("#race-plan-btn"); pr.wait_for_timeout(150)
        check(pr.is_visible("#race-plan") and "km당 14초" in pr.inner_text("#race-plan") and "대안 대회" in pr.inner_text("#race-plan"), "대회 페이지 목표 달성 플랜 + 대안 대회")
        pr.click("#race-book"); pr.wait_for_timeout(200)
        check(pr.get_attribute("#race-book", "aria-pressed") == "true", "대회 페이지 ☆ 보관 동작")
        check(pr.get_attribute("#race-ics", "href").endswith("calendar/race-01.ics"), "대회 페이지 .ics 링크")
        check(pr.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")[0] <= 1280, "대회 페이지 가로 넘침 없음")
        pr.screenshot(path=str(OUT / "desktop-race-page.png"), full_page=False)
        pr.close()

        ps = ctx.new_page(); attach_err(ps, errs)
        ps.goto(BASE + "shoe/%EB%82%98%EC%9D%B4%ED%82%A4-%ED%8E%98%EA%B0%80%EC%88%98%EC%8A%A4-41/", wait_until="load"); ps.wait_for_timeout(600)
        check("245원" in ps.inner_text("#s-cost"), "러닝화 페이지 1km당 245원 SSR 유지")
        ps.fill("#in-used", "120"); ps.wait_for_timeout(150)
        check("530km" in ps.inner_text("#s-left"), "러닝화 페이지 누적 120km → 남은 530km")
        ps.fill("#in-weekly", "0"); ps.wait_for_timeout(150)
        check(ps.is_visible("#shoe-error") and "1~400" in ps.inner_text("#shoe-error"), "러닝화 페이지 주간 0 → 검증 오류")
        ps.click("#shoe-error [data-restore-btn]"); ps.wait_for_timeout(150)
        check(ps.input_value("#in-weekly") == "30", "러닝화 페이지 주간 거리 복원 30")
        check(ps.get_attribute("#shoe-book", "aria-pressed") == "true", "러닝화 페이지: 홈에서 보관한 ☆ 상태가 같은 출처 localStorage로 복원")
        ps.click("#shoe-book"); ps.wait_for_timeout(220)
        check(ps.get_attribute("#shoe-book", "aria-pressed") == "false", "러닝화 페이지 ☆ 클릭 → 보관 해제")
        ps.click("#shoe-book"); ps.wait_for_timeout(220)
        check(ps.get_attribute("#shoe-book", "aria-pressed") == "true", "러닝화 페이지 ☆ 다시 클릭 → 보관")
        with ps.expect_download() as dl3:
            ps.click("#shoe-ics-live")
        d3 = dl3.value
        data3 = Path(d3.path()).read_text(encoding="utf-8")
        check(d3.suggested_filename.endswith(".ics") and "BEGIN:VCALENDAR" in data3, "러닝화 페이지 내 조건 .ics 다운로드")
        ps.close()

        # ---- 13) 목록 페이지 ----
        pl = ctx.new_page(); attach_err(pl, errs)
        pl.goto(BASE + "races/", wait_until="load"); pl.wait_for_timeout(400)
        check(pl.locator("table tbody tr").count() == 16, "/races/ 목록 16개 대회")
        pl.goto(BASE + "shoes/", wait_until="load"); pl.wait_for_timeout(400)
        check(pl.locator("table tbody tr").count() == 10, "/shoes/ 목록 10종 러닝화")
        pl.close()

        # ---- 14) v3·v4 문서 스크린샷·JS 오류 0 ----
        for src, dst in [("desktop-v3.png", "desktop-v4.png"), ("mobile-v3.png", "mobile-v4.png")]:
            if (DOCS / src).exists():
                (DOCS / dst).write_bytes((DOCS / src).read_bytes())
        for fn, wmin in [("desktop-v3.png", 1280), ("mobile-v3.png", 390), ("desktop-v4.png", 1280), ("mobile-v4.png", 390)]:
            fp = DOCS / fn
            raw = fp.read_bytes() if fp.exists() else b""
            pw_ok = raw[:8] == b"\x89PNG\r\n\x1a\n" and int.from_bytes(raw[16:20], "big") >= wmin and int.from_bytes(raw[20:24], "big") > 0
            check(pw_ok, f"docs/{fn} 저장 (PNG {int.from_bytes(raw[16:20], 'big') if raw else 0}×{int.from_bytes(raw[20:24], 'big') if raw else 0})")
        real_errs = [e for e in errs if "cdn.jsdelivr" not in e]
        check(len(real_errs) == 0, "브라우저 JS 오류 0건" + ("" if not real_errs else " " + str(real_errs[:5])))

        b.close()
    srv.shutdown()

    for n in notes:
        print("✓", n)
    if fails:
        print("\n실패:")
        for f in fails:
            print(" ✗", f)
        return 1
    print(f"\n브라우저 검수 통과 {len(notes)}건 · 스크린샷 {OUT}")
    return 0


def run():
    try:
        return main()
    except Exception as e:  # noqa: BLE001
        fails.append("EXCEPTION: " + repr(e))
        for n in notes:
            print("✓", n)
        print("\n실패:")
        for f in fails:
            print(" ✗", f)
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
