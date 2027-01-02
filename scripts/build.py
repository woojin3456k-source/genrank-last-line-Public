#!/usr/bin/env python3
"""정적 사이트 빌드: data/genrank-snapshot.json + data/domain/*.json → dist/

    python3 scripts/build.py            # dist/ 생성 (+ public/og PNG 갱신)
    python3 scripts/build.py --skip-og  # OG 이미지 재생성 생략
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import shutil
import sys
import urllib.parse
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR / "scripts"))
import calc as C  # noqa: E402
import og as OG  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
SITE_URL = os.environ.get("SITE_URL", "https://genrank-lastline.pages.dev").rstrip("/")
# GitHub Pages 프로젝트 사이트처럼 하위 경로에 배포할 때의 URL 프리픽스 (예: /genrank-last-line).
# 비어 있으면 루트 배포. 404.html처럼 페이지 깊이와 무관한 절대 링크에만 쓴다.
BASE_PATH = os.environ.get("BASE_PATH", "").strip().rstrip("/")
if BASE_PATH and not BASE_PATH.startswith("/"):
    BASE_PATH = "/" + BASE_PATH
GENRANK = "https://www.genrank.com/ko-kr"
GR_CAT_EVENTS = f"{GENRANK}/c/events-sports"
GR_CAT_RUNNING = f"{GENRANK}/c/products-sports-running"
GR_METHOD = "https://www.genrank.com/methodology?hl=ko"
GR_TERMS = "https://www.genrank.com/terms#data-license"

WEEKLY_DEFAULT = 30
RR_DEFAULT = {"goal": 310, "weekly": 30, "budget": 250000}
GROUP_ORDER = ["full", "half", "10k", "5k", "ultra", "trail20", "trail10"]
GROUP_LABEL = {
    "full": "풀 42.195km", "half": "하프 21.0975km", "10k": "10km", "5k": "5km",
    "ultra": "울트라·트레일 50km+", "trail20": "트레일 20km급", "trail10": "트레일 10km급",
}
GROUP_PRESETS = {
    "full": [("4:00", 240), ("4:30", 270), ("4:45", 285), ("5:00", 300), ("5:30", 330), ("6:00", 360)],
    "half": [("1:45", 105), ("2:00", 120), ("2:15", 135), ("2:30", 150)],
    "10k": [("0:50", 50), ("1:00", 60), ("1:15", 75), ("1:30", 90)],
    "5k": [("0:25", 25), ("0:35", 35), ("0:45", 45), ("1:00", 60)],
    "ultra": [("11:00", 660), ("13:00", 780), ("15:00", 900), ("19:00", 1140)],
    "trail20": [("4:00", 240), ("5:00", 300), ("6:00", 360), ("7:00", 420)],
    "trail10": [("2:00", 120), ("3:00", 180), ("4:00", 240)],
}

RACE_Q_ALIAS = {
    "jtbc-서울마라톤-마라톤-대회": "JTBC 서울마라톤 (마라톤 대회)",
    "경주-벚꽃마라톤": "경주 벚꽃마라톤",
    "서울하프마라톤": "서울하프마라톤",
}

SHOE_Q_ALIAS = {
    "나이키-페가수스-41": "나이키 페가수스 41",
    "아식스-노바블라스트5": "아식스 노바블라스트5",
    "나이키-하이브리드-rn": None,
    "아디다스-아디오스-프로-4": "아디다스 아디오스 프로 4",
    "asics-novablast-6-2": "ASICS Novablast 6",
    "adidas-adizero-evo-sl-2": "Adidas Adizero Evo SL",
    "뉴발란스-1080-v15": "뉴발란스 1080 v15",
    "나이키-페가수스42": "나이키 페가수스42",
    "nike-alphafly-3-2": "Nike Alphafly 3",
    "호카-본디-9": "호카 본디 9",
}


# ---------- 포맷 필터 ----------
def won(n):
    return f"{int(round(n)):,}원"


def score1(x):
    return f"{x:.1f}"


def pct(x):
    return f"{x * 100:.0f}%"


def e_url(slug: str) -> str:
    return f"{GENRANK}/e/{urllib.parse.quote(slug)}"


def q_url(slug: str) -> str:
    return f"{GENRANK}/q/{urllib.parse.quote(slug)}"


def delta(rank, prev):
    if prev is None:
        return {"text": "NEW", "cls": "new"}
    if prev > rank:
        return {"text": f"▲{prev - rank}", "cls": "up"}
    if prev < rank:
        return {"text": f"▼{rank - prev}", "cls": "down"}
    return {"text": "유지", "cls": "same"}


def safe_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


# ---------- 분석 ----------
def model_divergence(results: dict, models_by_id: dict, url_by_name: dict | None = None):
    """질문 결과에서 모델별 엔티티 순위·인용 통계. url_by_name: 엔티티 이름 → GenRank 엔티티 페이지 URL."""
    url_by_name = url_by_name or {}
    per_entity: dict[str, dict] = {}
    per_model = []
    for r in results["responses"]:
        mid = r["model_id"]
        m = models_by_id.get(mid, {})
        ent = [{"name": e["name"], "rank": e["rank"], "url": url_by_name.get(e["name"])} for e in sorted(r["entities"], key=lambda x: (x["rank"] is None, x["rank"]))]
        for e in ent:
            per_entity.setdefault(e["name"], {})[mid] = e["rank"]
        doms = {}
        for c in r["citations"]:
            doms[c["domain"]] = doms.get(c["domain"], 0) + 1
        per_model.append({
            "model_id": mid, "name": m.get("name", mid), "weight": m.get("weight"),
            "status": r["status"], "route": r["route"],
            "entities": ent, "top": ent[0]["name"] if ent else None,
            "top_url": ent[0]["url"] if ent else None,
            "citations": len(r["citations"]),
            "domains": sorted(doms.items(), key=lambda kv: -kv[1]),
        })
    return per_entity, per_model


def build():
    snapshot = load_json(APP_DIR / "data" / "genrank-snapshot.json")
    races_doc = load_json(APP_DIR / "data" / "domain" / "races.json")
    shoes_doc = load_json(APP_DIR / "data" / "domain" / "shoes.json")

    edition = snapshot["edition"]
    synced_at = snapshot["sync"]["synced_at"]
    synced_short = synced_at[:16].replace("T", " ")
    now = dt.datetime.now(KST)
    today = now.date().isoformat()
    dom_checked = races_doc["meta"]["checked_date"]

    events = snapshot["categories"]["events-sports"]
    running = snapshot["categories"]["products-sports-running"]
    er = events["rankings"]
    rr = running["rankings"]
    models = snapshot["models"]["models"]
    models_by_id = {m["model_id"]: m for m in models}
    surface_order = [s["model_id"] for s in running["matrix"]["surfaces"]]
    surfaces = running["matrix"]["surfaces"]

    # --- 질문 결과 분석 ---
    # 질문 원답변에 나온 이름 → GenRank 사이트 엔티티 페이지 URL(/ko-kr/e/{slug})
    race_url_by_name = {x["name"]: e_url(x["slug"]) for x in er["rankings"]}
    shoe_url_by_name = {x["name"]: e_url(x["slug"]) for x in rr["rankings"]}
    q_mar = snapshot["questions"]["marathon"]
    q_shoe = snapshot["questions"]["shoes"]
    mar_ent, mar_models = model_divergence(q_mar, models_by_id, race_url_by_name)
    shoe_ent, shoe_models = model_divergence(q_shoe, models_by_id, shoe_url_by_name)

    # 러닝화 편차 지표
    naver_tab = next((m for m in shoe_models if m["model_id"] == "serpapi/naver-ai-mode"), None)
    others = {e["name"] for m in shoe_models if m["model_id"] != "serpapi/naver-ai-mode" for e in m["entities"]}
    nav_tab_top5 = naver_tab["entities"][:5] if naver_tab else []
    nav_tab_unique = [e["name"] for e in nav_tab_top5 if e["name"] not in others]
    distinct_first_shoes = sorted({m["top"] for m in shoe_models if m["top"]})
    distinct_first_mar = sorted({m["top"] for m in mar_models if m["top"]})
    named_models_by_entity = {}
    for name, ranks in shoe_ent.items():
        named_models_by_entity[name] = len(ranks)

    # --- 이벤트 히스토리 ---
    hist = events["history"]
    hist_weeks = hist["weeks"]
    hist_weeks_sorted = sorted(hist_weeks, key=lambda w: w["week_start"])
    week_index = {w["week_start"]: i for i, w in enumerate(hist_weeks_sorted)}
    hist_ents_by_id = {e["id"]: e for e in hist["entities"]}
    hist_ranks = {e["id"]: {} for e in hist["entities"]}
    for p in hist["points"]:
        if p["week_start"] in week_index and p["entity_id"] in hist_ranks:
            hist_ranks[p["entity_id"]][p["week_start"]] = p["rank"]

    # --- 대회 뷰 ---
    ev_rank_by_slug = {x["slug"]: x for x in er["rankings"]}
    races_view = []
    for race in races_doc["races"]:
        rk = ev_rank_by_slug.get(race["slug"])
        if rk is None:
            raise SystemExit(f"대회 {race['slug']} 가 GenRank events-sports 상위 50에 없습니다.")
        dists = []
        for d in race["distances"]:
            dd = dict(d)
            dd["group_label"] = GROUP_LABEL.get(d.get("group"), d.get("group"))
            dd["cutoff_pace"] = d["cutoff_min"] * 60.0 / d["km"]
            dd["calc"] = C.calc(race, d, d["default_goal_min"])
            dists.append(dd)
        qname = RACE_Q_ALIAS.get(race["slug"], race["name"])
        q_ranks = mar_ent.get(qname, {})
        h_ent = next((e for e in hist["entities"] if e["slug"] == rk["slug"]), None)
        hist_series = []
        if h_ent:
            for w in sorted(hist_weeks, key=lambda x: x["week_start"]):
                hist_series.append({"week_start": w["week_start"], "mv": w["methodology_version"], "rank": hist_ranks[h_ent["id"]].get(w["week_start"])})
        date_iso = C.parse_date_iso(race.get("date", ""))
        srcs = race.get("sources") or []
        official_src = next((s for s in srcs if "공식" in s["label"]), srcs[0] if srcs else None)
        races_view.append({
            **race,
            "distances": dists,
            "date_iso": date_iso, "date_text": race.get("date"),
            "official_url": official_src["url"] if official_src else None,
            "official_label": official_src["label"] if official_src else None,
            "official_is_official": bool(official_src and "공식" in official_src["label"]),
            "registration": race.get("registration"),
            "ics": f"calendar/race-{rk['rank']:02d}.ics",
            "genrank_rank": rk["rank"], "genrank_score": rk["score"], "genrank_prev": rk["previous_rank"],
            "genrank_slug": rk["slug"], "genrank_url": e_url(rk["slug"]),
            "genrank_delta": delta(rk["rank"], rk["previous_rank"]),
            "genrank_total": er["total"],
            "status_label": races_doc["meta"]["status_labels"][race["status"]],
            "q_ranks": q_ranks, "q_named": len(q_ranks), "q_best": min(q_ranks.values()) if q_ranks else None,
            "hist_series": hist_series,
            "default_dist": dists[0],
        })
    races_view.sort(key=lambda r: r["genrank_rank"])

    # 확인 안 된 러닝 이벤트 (GenRank 순위만)
    unverified = []
    for u in races_doc.get("unverified_running_events", []):
        rk = ev_rank_by_slug.get(u["genrank_slug"])
        if rk:
            unverified.append({**u, "rank": rk["rank"], "score": rk["score"], "prev": rk["previous_rank"], "genrank_url": e_url(rk["slug"]), "delta": delta(rk["rank"], rk["previous_rank"])})
    unverified.sort(key=lambda x: x["rank"])

    # --- 러닝화 뷰 ---
    run_rank_by_slug = {x["slug"]: x for x in rr["rankings"]}
    matrix_by_slug = {row["slug"]: row for row in running["matrix"]["rows"]}
    lc = shoes_doc["meta"]["lifespan_classes"]
    shoes_view = []
    for shoe in shoes_doc["shoes"]:
        rk = run_rank_by_slug.get(shoe["slug"])
        if rk is None:
            raise SystemExit(f"러닝화 {shoe['slug']} 가 GenRank 러닝화 상위 50에 없습니다.")
        lcl = lc[shoe["lifespan_class"]]
        row = matrix_by_slug.get(shoe["slug"])
        cells = []
        if row:
            cmap = {c["model_id"]: c for c in row["cells"]}
            for mid in surface_order:
                c = cmap.get(mid, {"mentions": 0, "trials": 0})
                cells.append({"model_id": mid, "name": models_by_id.get(mid, {}).get("name", mid), "mentions": c["mentions"], "trials": c["trials"]})
        mentions = [c["mentions"] for c in cells] or [0]
        mx = max(mentions)
        mn = min(mentions)
        max_models = [c["name"] for c in cells if c["mentions"] == mx]
        min_models = [c["name"] for c in cells if c["mentions"] == mn]
        qname = SHOE_Q_ALIAS.get(shoe["slug"], shoe["name"])
        q_ranks = shoe_ent.get(qname, {}) if qname else {}
        total_mentions = sum(mentions)
        total_trials = sum(c["trials"] for c in cells) or (row["total"]["trials"] if row else 0)
        cost = shoe["price_krw"] / lcl["default"]
        weeks = lcl["default"] / WEEKLY_DEFAULT
        rep_date = (now.date() + dt.timedelta(days=math.ceil(weeks * 7))).isoformat()
        shoes_view.append({
            **shoe,
            "lifespan": lcl,
            "ics": f"calendar/shoe-{rk['rank']:02d}.ics",
            "cost_per_km": cost,
            "weeks": weeks,
            "replace_date": rep_date,
            "genrank_rank": rk["rank"], "genrank_score": rk["score"], "genrank_prev": rk["previous_rank"],
            "genrank_slug": rk["slug"], "genrank_url": e_url(rk["slug"]),
            "genrank_delta": delta(rk["rank"], rk["previous_rank"]),
            "genrank_total": rr["total"],
            "matrix_cells": cells, "mentions_total": total_mentions, "trials_total": total_trials,
            "mentions_max": mx, "mentions_min": mn, "max_models": max_models, "min_models": min_models,
            "q_ranks": q_ranks, "q_named": len(q_ranks), "q_best": min(q_ranks.values()) if q_ranks else None,
            "mentions_per_trial": (total_mentions / total_trials) if total_trials else 0,
        })
    shoes_view.sort(key=lambda s: s["genrank_rank"])

    # ---------- 출력 준비 ----------
    dist_dir = APP_DIR / "dist"
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    (dist_dir / "assets").mkdir(parents=True)
    (dist_dir / "data").mkdir(parents=True)

    env = Environment(loader=FileSystemLoader(str(APP_DIR / "templates")), autoescape=select_autoescape(["html", "xml"]))
    env.filters.update({"won": won, "score1": score1, "pct": pct, "hms": C.fmt_hms, "pace": lambda s: C.fmt_pace(s, floor=True), "km": C.fmt_km,
                        "sgn": lambda x: f"{C.r0(x):+d}", "num0": lambda x: f"{C.r0(x):,}"})
    env.globals.update({"SITE_URL": SITE_URL, "BASE_PATH": BASE_PATH, "GENRANK": GENRANK, "GR_CAT_EVENTS": GR_CAT_EVENTS, "GR_CAT_RUNNING": GR_CAT_RUNNING, "GR_METHOD": GR_METHOD, "GR_TERMS": GR_TERMS, "q_url": q_url, "e_url": e_url,
        "pace": lambda v: C.fmt_pace(v, floor=True), "hms": C.fmt_hms, "km": C.fmt_km, "won": won, "score1": score1, "pct": pct,
        "sgn": lambda x: f"{C.r0(x):+d}", "num0": lambda x: f"{C.r0(x):,}"})

    common = {
        "edition": edition, "synced_short": synced_short, "synced_at": synced_at, "today": today,
        "domain_checked": dom_checked, "models": models, "methodology": snapshot["methodology"],
        "source": snapshot["source"], "surfaces": surfaces, "sync_mode": snapshot["sync"]["mode"],
    }

    # ---------- OG ----------
    og_items = []
    home_default_goal = 285
    full_group = [r for r in races_view if any(d["group"] == "full" for d in r["distances"])]
    seoul = next(r for r in races_view if r["slug"] == "서울마라톤")
    seoul_calc = seoul["distances"][0]["calc"]
    og_items.append({
        "name": "home", "tag": "RACE CUTOFF × SHOE COST VERIFIER",
        "big": "완주 전 마지막 한 줄",
        "mid_lines": ["AI 1위 대회·러닝화를 내 기록으로 다시 계산"],
        "small": f"{seoul['name']} {seoul['distances'][0]['cutoff_text']} 컷 · {shoes_view[0]['name']} {shoes_view[0]['cost_per_km']:.0f}원/km · 6개 AI 편차 X-ray",
    })
    for r in races_view:
        d0 = r["distances"][0]
        c0 = d0["calc"]
        sign = "+" if c0["margin_min"] >= 0 else "-"
        og_items.append({
            "name": f"race-{r['genrank_rank']:02d}", "tag": f"GENRANK SPORTS EVENT #{r['genrank_rank']:02d} · {r['season']}",
            "big": f"{r['genrank_rank']:02d} {r['name']}",
            "mid_lines": [f"컷오프 {d0['cutoff_text']} · 목표 {c0['goal_text']} → {abs(c0['margin_min']):.0f}분 {'여유' if c0['margin_min'] >= 0 else '부족'}"],
            "small": f"{d0['label']} · 1km 목표 {C.fmt_pace(c0['goal_pace'], floor=False)} vs 컷 {C.fmt_pace(c0['cutoff_pace'])} · Source: GenRank.com",
        })
    for s in shoes_view:
        og_items.append({
            "name": f"shoe-{s['genrank_rank']:02d}", "tag": f"GENRANK RUNNING SHOE #{s['genrank_rank']:02d} · {s['role']}",
            "big": f"{s['genrank_rank']:02d} {s['name']}",
            "mid_lines": [f"{won(s['price_krw'])} ÷ {s['lifespan']['default']}km = {s['cost_per_km']:.0f}원/km"],
            "small": f"주 {WEEKLY_DEFAULT}km면 {s['weeks']:.0f}주 뒤 교체 · 6개 AI 4주 멘션 {s['mentions_max']}회 ↔ {s['mentions_min']}회 · Source: GenRank.com",
        })
    og_items.append({
        "name": "about", "tag": "DATA & METHODOLOGY",
        "big": "출처와 계산 규칙",
        "mid_lines": ["GenRank.com 공개 API v2 · 공식 요강은 별도 정리"],
        "small": f"에디션 {edition['week_start']} · {edition['iso_week']}주 · 방법론 v{edition['methodology_version']} · API 경로 15개",
    })
    og_dir = APP_DIR / "public" / "og"
    if "--skip-og" not in sys.argv:
        OG.write_og(og_dir, og_items, edition)
    shutil.copytree(og_dir, dist_dir / "og")
    og_file = {it["name"]: f"/og/{it['name']}.png" for it in og_items}

    # ---------- 홈 ----------
    # 풀코스 기본 목표(4:45)로 비교표 SSR
    home_rows = []
    for r in full_group:
        d = next(x for x in r["distances"] if x["group"] == "full")
        c = C.calc(r, d, home_default_goal)
        home_rows.append({"race": r, "dist": d, "calc": c})
    home_rows.sort(key=lambda x: -x["calc"]["margin_min"])
    home_default = min(home_rows, key=lambda x: (x["dist"]["cutoff_min"], x["race"]["genrank_rank"]))

    # 기본 원가순 정렬 (SSR)
    shoes_by_cost = sorted(shoes_view, key=lambda s: s["cost_per_km"])

    # 홈 X-ray 매트릭스 행: 상위 10 러닝화
    xray_rows = []
    for s in shoes_view:
        xray_rows.append({
            "name": s["name"], "slug": s["slug"], "rank": s["genrank_rank"], "cells": s["matrix_cells"],
            "total": s["mentions_total"], "trials": s["trials_total"], "max": s["mentions_max"], "min": s["mentions_min"],
            "genrank_url": s["genrank_url"],
        })

    # 10주 추이 (히스토리 상위 엔티티 중 러닝 대회)
    hist_race_rows = []
    running_slugs = {r["genrank_slug"] for r in races_view}
    for he in hist["entities"]:
        if he["slug"] in running_slugs and he["slug"] in ev_rank_by_slug:
            hist_race_rows.append({
                "name": he["name"], "slug": he["slug"], "current_rank": he["current_rank"],
                "weeks": [hist_ranks[he["id"]].get(w["week_start"]) for w in hist_weeks_sorted],
                "local": next((r for r in races_view if r["genrank_slug"] == he["slug"]), None),
            })
    hist_race_rows.sort(key=lambda x: (x["current_rank"] is None, x["current_rank"]))

    home_data = {
        "page": "home",
        "today": today,
        "weekly_default": WEEKLY_DEFAULT,
        "default_group": "full",
        "default_goal": home_default_goal,
        "groups": [{"key": g, "label": GROUP_LABEL[g], "presets": [{"label": lb, "min": m} for lb, m in GROUP_PRESETS[g]]} for g in GROUP_ORDER],
        "base": "./",
        "edition": {"week_start": edition["week_start"], "iso_week": edition["iso_week"], "methodology_version": edition["methodology_version"]},
        "rerank_default": {"goal": RR_DEFAULT["goal"], "weekly": RR_DEFAULT["weekly"], "budget": RR_DEFAULT["budget"]},
        "races": [
            {"slug": r["slug"], "name": r["name"], "rank": r["genrank_rank"], "score": r["genrank_score"],
             "date_iso": r["date_iso"], "date_text": r["date_text"], "date_note": r.get("date_note"), "place": r.get("place"),
             "genrank_url": r["genrank_url"], "ics": r["ics"],
             "official_url": r["official_url"], "official_label": r["official_label"], "official_is_official": r["official_is_official"],
             "registration": r.get("registration"), "status_label": r["status_label"],
             "distances": [{"key": d["key"], "group": d["group"], "label": d["label"], "km": d["km"], "cutoff_min": d["cutoff_min"], "cutoff_text": d["cutoff_text"], "default_goal_min": d["default_goal_min"], "splits": d.get("splits", [])} for d in r["distances"]]}
            for r in races_view
        ],
        "shoes": [
            {"slug": s["slug"], "name": s["name"], "rank": s["genrank_rank"], "score": s["genrank_score"], "price": s["price_krw"], "role": s["role"],
             "genrank_url": s["genrank_url"], "ics": s["ics"], "weeks": s["weeks"], "replace_date": s["replace_date"],
             "lifespan_default": s["lifespan"]["default"], "lifespan_lo": s["lifespan"]["lo"], "lifespan_hi": s["lifespan"]["hi"], "lifespan_label": s["lifespan"]["label"]}
            for s in shoes_view
        ],
    }
    rr_default = C.rerank(home_data["races"], home_data["shoes"], RR_DEFAULT["goal"], RR_DEFAULT["weekly"], RR_DEFAULT["budget"], True, today, "full")

    t_home = env.get_template("index.html")
    home_html = t_home.render(
        **common, base="./", page_title="완주 전 마지막 한 줄 — 첫 화면에서 내 목표 기록으로 AI 1위 마라톤·러닝화 다시 계산",
        page_desc="GenRank.com 2026-12-27 에디션(v7.3). 첫 화면에 목표 기록·주간 거리·예산을 넣으면 AI 1위 마라톤 대회 16개 컷오프와 러닝화 10종 1km당 원가가 즉시 다시 계산되고, 6개 AI가 낸 5개의 다른 1위까지 바로 보인다.",
        canonical=f"{SITE_URL}/", og_image=f"{SITE_URL}{og_file['home']}", og_type="website",
        seoul=seoul, shoe_no1=shoes_view[0],
        races=races_view, unverified=unverified, shoes=shoes_view, shoes_by_cost=shoes_by_cost,
        home_rows=home_rows, home_default=home_default, home_default_goal=home_default_goal,
        shoe_models=shoe_models, mar_models=mar_models, xray_rows=xray_rows,
        naver_tab=naver_tab, nav_tab_top5=nav_tab_top5, nav_tab_unique=nav_tab_unique,
        distinct_first_shoes=distinct_first_shoes, distinct_first_mar=distinct_first_mar,
        hist_weeks=hist_weeks_sorted, hist_race_rows=hist_race_rows,
        events=events, running=running, er=er, rr=rr, categories=snapshot["categories"],
        q_mar=q_mar, q_shoe=q_shoe, models_by_id=models_by_id,
        routes=snapshot["sync"]["routes"], weekly_default=WEEKLY_DEFAULT,
        page_data_json=safe_json(home_data), page_data=home_data,
        rr_default=rr_default, RR_DEFAULT=RR_DEFAULT,
    )
    (dist_dir / "index.html").write_text(home_html, encoding="utf-8")

    # ---------- 대회 페이지 ----------
    t_race = env.get_template("race.html")
    race_urls = []
    for r in races_view:
        d0 = r["distances"][0]
        c0 = d0["calc"]
        path = f"/race/{urllib.parse.quote(r['slug'])}/"
        race_urls.append(path)
        title = f"{r['name']} 컷오프 {d0['cutoff_text']} — 목표 기록 여유 계산 | 완주 전 마지막 한 줄"
        desc = (f"{r['name']}({r['date']}). {d0['label']} 제한시간 {d0['cutoff_text']}, 1km 컷 페이스 {C.fmt_pace(d0['cutoff_pace'])}. "
                f"목표 기록을 넣으면 컷오프 여유·가장 먼저 걸리는 구간·허용 페이스를 계산한다. "
                f"GenRank 스포츠 이벤트 {r['genrank_rank']}위/{r['genrank_total']} (에디션 {edition['week_start']}, v{edition['methodology_version']}).")
        others = [x for x in races_view if x["slug"] != r["slug"] and any(dd["group"] == d0["group"] for dd in x["distances"])][:5]
        alt_races = [
            {"slug": x["slug"], "name": x["name"], "rank": x["genrank_rank"], "score": x["genrank_score"], "genrank_url": x["genrank_url"],
             "distances": [{"group": dd["group"], "label": dd["label"], "km": dd["km"], "cutoff_min": dd["cutoff_min"], "cutoff_text": dd["cutoff_text"], "default_goal_min": dd["default_goal_min"], "splits": dd.get("splits", [])} for dd in x["distances"]]}
            for x in races_view if x["slug"] != r["slug"]
        ]
        data = {
            "page": "race", "base": "../../", "slug": r["slug"], "name": r["name"], "rank": r["genrank_rank"],
            "score": r["genrank_score"], "genrank_url": r["genrank_url"], "ics": r["ics"],
            "official_url": r["official_url"], "official_label": r["official_label"], "official_is_official": r["official_is_official"],
            "registration": r.get("registration"), "date_iso": r["date_iso"], "date_text": r["date_text"],
            "edition": {"week_start": edition["week_start"], "iso_week": edition["iso_week"], "methodology_version": edition["methodology_version"]},
            "today": today, "weekly_default": WEEKLY_DEFAULT, "alt_races": alt_races,
            "distances": [{"key": d["key"], "group": d["group"], "label": d["label"], "km": d["km"], "cutoff_min": d["cutoff_min"], "cutoff_text": d["cutoff_text"], "default_goal_min": d["default_goal_min"], "splits": d.get("splits", []), "basis_text": d["basis"], "eligibility": d.get("eligibility"), "splits_note": d.get("splits_note", "")} for d in r["distances"]],
        }
        og_race = og_file[f"race-{r['genrank_rank']:02d}"]
        html_out = t_race.render(
            **common, base="../../", page_title=title, page_desc=desc,
            canonical=f"{SITE_URL}{path}", og_image=f"{SITE_URL}{og_race}",
            og_type="article", race=r, d0=d0, c0=c0, others=others,
            models_order=[models_by_id.get(m["model_id"], {}) for m in q_mar["models"]],
            mar_models=mar_models, q_mar=q_mar, hist_weeks=hist_weeks_sorted,
            page_data_json=safe_json(data),
        )
        out = dist_dir / "race" / r["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html_out, encoding="utf-8")

    # ---------- 러닝화 페이지 ----------
    t_shoe = env.get_template("shoe.html")
    shoe_urls = []
    compare_base = [{"slug": s["slug"], "name": s["name"], "price": s["price_krw"], "lifespan": s["lifespan"]["default"]} for s in shoes_view]
    for s in shoes_view:
        path = f"/shoe/{urllib.parse.quote(s['slug'])}/"
        shoe_urls.append(path)
        title = f"{s['name']} 1km당 원가 {s['cost_per_km']:.0f}원 — AI 추천 편차 | 완주 전 마지막 한 줄"
        desc = (f"{s['name']} 정가 {won(s['price_krw'])}. 수명 {s['lifespan']['default']}km 가정 시 1km당 {s['cost_per_km']:.0f}원, "
                f"주 {WEEKLY_DEFAULT}km 러너는 약 {s['weeks']:.0f}주 뒤 교체. 6개 AI 서비스 4주 멘션 {s['mentions_max']}회 ↔ {s['mentions_min']}회. "
                f"GenRank 러닝화 {s['genrank_rank']}위/{s['genrank_total']} (에디션 {edition['week_start']}, v{edition['methodology_version']}).")
        data = {
            "page": "shoe", "base": "../../", "slug": s["slug"], "name": s["name"], "rank": s["genrank_rank"],
            "score": s["genrank_score"], "genrank_url": s["genrank_url"], "ics": s["ics"], "replace_date": s["replace_date"],
            "price": s["price_krw"], "lifespan_default": s["lifespan"]["default"], "lifespan_lo": s["lifespan"]["lo"], "lifespan_hi": s["lifespan"]["hi"],
            "lifespan_label": s["lifespan"]["label"], "weekly_default": WEEKLY_DEFAULT, "today": today,
            "edition": {"week_start": edition["week_start"], "iso_week": edition["iso_week"], "methodology_version": edition["methodology_version"]},
            "compare": compare_base,
        }
        og_shoe = og_file[f"shoe-{s['genrank_rank']:02d}"]
        html_out = t_shoe.render(
            **common, base="../../", page_title=title, page_desc=desc,
            canonical=f"{SITE_URL}{path}", og_image=f"{SITE_URL}{og_shoe}",
            og_type="article", shoe=s, compare=shoes_view, weekly_default=WEEKLY_DEFAULT,
            matrix_window=running["matrix"]["window"], models_by_id=models_by_id,
            models_order=[models_by_id.get(m["model_id"], {}) for m in q_shoe["models"]],
            shoe_models=shoe_models, q_shoe=q_shoe, page_data_json=safe_json(data),
        )
        out = dist_dir / "shoe" / s["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html_out, encoding="utf-8")

    # ---------- about ----------
    t_about = env.get_template("about.html")
    about_html = t_about.render(
        **common, base="../", page_title="데이터와 방법론 — 완주 전 마지막 한 줄",
        page_desc="GenRank.com API v2 데이터와 공식 요강·공식몰에서 정리한 컷오프·가격의 출처 구분, 사용한 API 경로 15개, 에디션·방법론 표기 규칙, 갱신 방법, AI 도구 사용 범위.",
        canonical=f"{SITE_URL}/about/", og_image=f"{SITE_URL}{og_file['about']}", og_type="article",
        routes=snapshot["sync"]["routes"], upcoming=snapshot["methodology"]["upcoming"],
        categories=snapshot["categories"],
        editions=snapshot["editions"], model_list=models, domains_events=events["citations"]["domains"],
        question_rank_formula=snapshot["methodology"].get("question_rank_formula"),
        page_data_json=safe_json({"page": "about", "base": "../", "edition": {"week_start": edition["week_start"], "iso_week": edition["iso_week"], "methodology_version": edition["methodology_version"]}, "today": today}), page_data={"page": "about"},
    )
    (dist_dir / "about").mkdir(parents=True, exist_ok=True)
    (dist_dir / "about" / "index.html").write_text(about_html, encoding="utf-8")

    # ---------- 404 ----------
    t_404 = env.get_template("404.html")
    html_404 = t_404.render(**common, base=f"{BASE_PATH}/", page_title="페이지를 찾지 못했습니다 — 완주 전 마지막 한 줄",
                            page_desc="주소가 바뀌었거나 없는 페이지입니다. 전체 대회·러닝화 목록으로 돌아가세요.",
                            canonical=f"{SITE_URL}/404.html", og_image=f"{SITE_URL}{og_file['home']}", og_type="website",
                            races=races_view, shoes=shoes_view, page_data_json=safe_json({"page": "404", "base": f"{BASE_PATH}/", "edition": {"week_start": edition["week_start"], "iso_week": edition["iso_week"], "methodology_version": edition["methodology_version"]}, "today": today}))
    (dist_dir / "404.html").write_text(html_404, encoding="utf-8")

    # ---------- 캘린더(.ics) ----------
    cal_dir = dist_dir / "calendar"
    cal_dir.mkdir(parents=True, exist_ok=True)
    dtstamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ics_count = 0
    for r in races_view:
        events = []
        iso = r["date_iso"]
        d0 = r["distances"][0]
        if iso:
            reg = r.get("registration") or {}
            desc_lines = [
                f"{r['name']} ({r['date']}) · {r['place']}",
                "종목: " + ", ".join(f"{d['label']} 컷 {d['cutoff_text']}" for d in r["distances"]),
                f"제한시간 출처: {r['status_label']} (대회 공식 요강 별도 정리 · 기준일 {dom_checked})",
            ]
            if reg.get("text"):
                desc_lines.append("접수: " + reg["text"])
            desc_lines.append(f"출처: GenRank.com · {edition['week_start']} · 방법론 v{edition['methodology_version']}")
            desc_lines.append("접수 전 해당 연도 공식 요강·접수 일정을 다시 확인하세요.")
            race_url = f"{SITE_URL}/race/{urllib.parse.quote(r['slug'])}/"
            events.append({
                "uid": f"race-{r['genrank_rank']:02d}-day@lastline-before-finish",
                "date": iso, "summary": f"대회일 — {r['name']} ({d0['label']} 컷 {d0['cutoff_text']})",
                "description": "\n".join(desc_lines), "location": r.get("place"), "url": race_url,
            })
            train_iso = (dt.date.fromisoformat(iso) - dt.timedelta(weeks=12)).isoformat()
            events.append({
                "uid": f"race-{r['genrank_rank']:02d}-train@lastline-before-finish",
                "date": train_iso, "summary": f"훈련 시작 D-12주 — {r['name']}",
                "description": f"{r['name']} 대회일({r['date']}) 12주 전. 사이트에서 내 목표 기록으로 컷오프·관문표를 계산하세요.\n출처: GenRank.com · {edition['week_start']} · 방법론 v{edition['methodology_version']}",
                "url": f"{SITE_URL}/#cutoff",
            })
            deadline = reg.get("deadline")
            if deadline and deadline >= today:
                events.append({
                    "uid": f"race-{r['genrank_rank']:02d}-regdeadline@lastline-before-finish",
                    "date": deadline, "summary": f"접수 마감 — {r['name']}",
                    "description": (reg.get("text", "") + (f"\n출처: {reg.get('source')}" if reg.get("source") else "") + "\n접수 전 공식 페이지에서 확인하세요."),
                    "url": r.get("official_url") or race_url,
                })
            open_dates = [x for x in (reg.get("open_dates") or []) if x >= today]
            if open_dates:
                events.append({
                    "uid": f"race-{r['genrank_rank']:02d}-regopen@lastline-before-finish",
                    "date": open_dates[0], "summary": f"접수 시작 — {r['name']}",
                    "description": (reg.get("text", "") + (f"\n출처: {reg.get('source')}" if reg.get("source") else "") + "\n접수 전 공식 페이지에서 확인하세요."),
                    "url": r.get("official_url") or race_url,
                })
        if events:
            (cal_dir / f"race-{r['genrank_rank']:02d}.ics").write_bytes(C.make_ics(events, dtstamp).encode("utf-8"))
            ics_count += 1
    for s in shoes_view:
        ev = [{
            "uid": f"shoe-{s['genrank_rank']:02d}-replace@lastline-before-finish",
            "date": s["replace_date"],
            "summary": f"러닝화 교체 검토 — {s['name']} ({s['lifespan']['default']}km 기준)",
            "description": (f"{s['name']} 정가 {won(s['price_krw'])} ÷ {s['lifespan']['default']}km = {s['cost_per_km']:.0f}원/km. "
                            f"주 {WEEKLY_DEFAULT}km 기준 교체 예정일. 내 누적 주행거리에 맞춘 교체일은 사이트 보관함에서 계산한다.\n"
                            f"출처: GenRank.com · {edition['week_start']} · 방법론 v{edition['methodology_version']}"),
            "url": f"{SITE_URL}/shoe/{urllib.parse.quote(s['slug'])}/",
        }]
        (cal_dir / f"shoe-{s['genrank_rank']:02d}.ics").write_bytes(C.make_ics(ev, dtstamp).encode("utf-8"))
        ics_count += 1

    # ---------- 전체 목록 페이지 (/races/, /shoes/) ----------
    t_races = env.get_template("races.html")
    races_html = t_races.render(
        **common, base="../", page_title="마라톤 대회 16개 전체 목록 — 컷오프·GenRank 순위 | 완주 전 마지막 한 줄",
        page_desc="GenRank 스포츠 이벤트 순위에서 뽑은 러닝 대회 16개의 공식 컷오프, 대회일, GenRank 순위, 개별 대회 페이지 링크, 캘린더(.ics)를 한 번에 본다.",
        canonical=f"{SITE_URL}/races/", og_image=f"{SITE_URL}{og_file['home']}", og_type="website",
        races=races_view, unverified=unverified, page_data_json=safe_json({"page": "list", "base": "../", "edition": {"week_start": edition["week_start"], "iso_week": edition["iso_week"], "methodology_version": edition["methodology_version"]}, "today": today}),
    )
    (dist_dir / "races").mkdir(parents=True, exist_ok=True)
    (dist_dir / "races" / "index.html").write_text(races_html, encoding="utf-8")
    t_shoes = env.get_template("shoes.html")
    shoes_html = t_shoes.render(
        **common, base="../", page_title="러닝화 10종 전체 목록 — 1km당 원가·GenRank 순위 | 완주 전 마지막 한 줄",
        page_desc="GenRank 러닝화 및 러닝 장비 상위 10종의 국내 정가, 수명 가정, 1km당 원가, GenRank 순위, 개별 러닝화 페이지 링크를 한 번에 본다.",
        canonical=f"{SITE_URL}/shoes/", og_image=f"{SITE_URL}{og_file['home']}", og_type="website",
        shoes=shoes_view, weekly_default=WEEKLY_DEFAULT, page_data_json=safe_json({"page": "list", "base": "../", "edition": {"week_start": edition["week_start"], "iso_week": edition["iso_week"], "methodology_version": edition["methodology_version"]}, "today": today}),
    )
    (dist_dir / "shoes").mkdir(parents=True, exist_ok=True)
    (dist_dir / "shoes" / "index.html").write_text(shoes_html, encoding="utf-8")

    # ---------- robots / sitemap ----------
    (dist_dir / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\nSitemap: " + SITE_URL + "/sitemap.xml\n", encoding="utf-8")
    urls = ["/", "/races/", "/shoes/", "/about/"] + race_urls + shoe_urls
    today_iso = today
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        pri = "1.0" if u == "/" else ("0.8" if u.startswith(("/race", "/shoe")) else "0.5")
        sm.append(f"  <url><loc>{SITE_URL}{u}</loc><lastmod>{today_iso}</lastmod><changefreq>weekly</changefreq><priority>{pri}</priority></url>")
    sm.append("</urlset>")
    (dist_dir / "sitemap.xml").write_text("\n".join(sm) + "\n", encoding="utf-8")

    # ---------- GitHub Pages: Jekyll 처리 끄기 ----------
    (dist_dir / ".nojekyll").write_text("", encoding="utf-8")

    # ---------- 자산 복사 ----------
    for name in ("styles.css", "core.js", "app.js", "favicon.svg"):
        shutil.copy2(APP_DIR / "static" / name, dist_dir / "assets" / name)
    shutil.copy2(APP_DIR / "data" / "genrank-snapshot.json", dist_dir / "data" / "genrank-snapshot.json")
    # v3 검수 스크린샷(docs/desktop-v3.png, docs/mobile-v3.png)을 라이브 사이트에서도 받을 수 있게 복사
    if (APP_DIR / "docs").exists():
        shutil.copytree(APP_DIR / "docs", dist_dir / "docs")

    print(f"build 완료: {dist_dir}")
    print(f"  홈 1 · 대회 {len(races_view)} · 러닝화 {len(shoes_view)} · 목록 2 · about 1 · 404 · sitemap {len(urls)} URL · OG {len(og_items)}장 · 캘린더 .ics {ics_count}개")
    print(f"  에디션 {edition['week_start']} (ISO {edition['iso_week']}) · v{edition['methodology_version']} · 오늘 {today}")
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
