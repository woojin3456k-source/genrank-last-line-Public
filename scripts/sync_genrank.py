#!/usr/bin/env python3
"""GenRank.com API v2 → data/genrank-snapshot.json

- 키는 환경변수 GENRANK_API_KEY 에서만 읽는다. (없으면 --env 또는 ../.env 파일에서 읽음)
- 키는 어떤 출력·스냅샷·로그에도 쓰지 않는다.
- 에디션은 runs 중 status=completed & trigger_type=scheduled 만 사용한다.
- 주간 갱신 후 다시 실행하면 새 에디션으로 스냅샷이 갱신된다:
    python3 scripts/sync_genrank.py
    python3 scripts/sync_genrank.py --from-samples ../samples   # 오프라인(샘플) 재현
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = APP_DIR / "data" / "genrank-snapshot.json"
BASE_URL = "https://www.genrank.com/api/v2"
LANG = "ko"

# 논리 이름 → (API 경로, 쿼리) / 샘플 파일명
ROUTES = {
    "runs": ("/runs", {"language": LANG, "weeks": 8}, "runs.json"),
    "events_detail": ("/categories/events-sports", {"language": LANG}, "events-sports-detail.json"),
    "events_rankings": ("/categories/events-sports/rankings", {"language": LANG, "limit": 50}, "events-sports-rankings.json"),
    "events_history": ("/categories/events-sports/history", {"language": LANG, "weeks": 12, "top": 10}, "events-sports-history.json"),
    "events_questions": ("/categories/events-sports/questions", {"language": LANG}, "events-sports-questions.json"),
    "events_citations": ("/categories/events-sports/citations", {"language": LANG, "limit": 10, "urls": 1}, "events-sports-citations.json"),
    "running_detail": ("/categories/products-sports-running", {"language": LANG}, "products-sports-running-detail.json"),
    "running_rankings": ("/categories/products-sports-running/rankings", {"language": LANG, "limit": 50}, "products-sports-running-rankings.json"),
    "running_matrix": ("/categories/products-sports-running/matrix", {"language": LANG, "limit": 15}, "products-sports-running-matrix.json"),
    "running_questions": ("/categories/products-sports-running/questions", {"language": LANG}, "products-sports-running-questions.json"),
    "q_marathon": ("/questions/sports-best-general-5/results", {"language": LANG}, "q-sports-best-general-5-results.json"),
    "q_shoes": ("/questions/sports-running-best-general/results", {"language": LANG}, "q-sports-running-best-general-results.json"),
    "models": ("/models", {"language": LANG}, "models-ko.json"),
    "methodology": ("/methodology", {"language": LANG}, "methodology-ko.json"),
    "entity_seoul": ("/entities/" + urllib.parse.quote("서울마라톤") + "/overview", {"language": LANG}, "entity-seoul-marathon-overview.json"),
}

# API 경로 목록은 README·/about 에 그대로 노출된다.
API_ROUTES_DOC = [
    {"name": "주간 실행 · 에디션", "method": "GET", "path": "/runs?language=ko&weeks=8", "use": "status=completed · trigger_type=scheduled 인 행만 골라 최신 에디션(week_start) 확정"},
    {"name": "스포츠 이벤트 랭킹", "method": "GET", "path": "/categories/events-sports/rankings?language=ko&limit=50", "use": "마라톤·러닝 대회 순위·점수·전주 순위"},
    {"name": "스포츠 이벤트 10주 추이", "method": "GET", "path": "/categories/events-sports/history?language=ko&weeks=12&top=10", "use": "주별 방법론 버전·순위 추이"},
    {"name": "스포츠 이벤트 질문", "method": "GET", "path": "/categories/events-sports/questions?language=ko", "use": "질문 목록·측정 주수·상태"},
    {"name": "스포츠 이벤트 인용 출처", "method": "GET", "path": "/categories/events-sports/citations?language=ko&limit=10&urls=1", "use": "AI 답변이 인용한 도메인 분포"},
    {"name": "스포츠 이벤트 카테고리", "method": "GET", "path": "/categories/events-sports?language=ko", "use": "카테고리 메타·롤업"},
    {"name": "러닝화 랭킹", "method": "GET", "path": "/categories/products-sports-running/rankings?language=ko&limit=50", "use": "러닝화 상위 순위"},
    {"name": "러닝화 표면×엔티티 매트릭스", "method": "GET", "path": "/categories/products-sports-running/matrix?language=ko&limit=15", "use": "최근 4주 모델별 멘션 수"},
    {"name": "러닝화 질문", "method": "GET", "path": "/categories/products-sports-running/questions?language=ko", "use": "질문 목록"},
    {"name": "러닝화 카테고리", "method": "GET", "path": "/categories/products-sports-running?language=ko", "use": "카테고리 메타"},
    {"name": "질문 결과 — 국내 마라톤", "method": "GET", "path": "/questions/sports-best-general-5/results?language=ko", "use": "6개 AI 서비스의 원답변·엔티티 순위·인용"},
    {"name": "질문 결과 — 러닝화", "method": "GET", "path": "/questions/sports-running-best-general/results?language=ko", "use": "6개 AI 서비스의 러닝화 추천 편차"},
    {"name": "측정 패널", "method": "GET", "path": "/models?language=ko", "use": "활성 모델·가중치"},
    {"name": "방법론", "method": "GET", "path": "/methodology?language=ko", "use": "현재·다음 버전과 예고 changelog"},
    {"name": "엔티티 개요 — 서울마라톤", "method": "GET", "path": "/entities/서울마라톤/overview?language=ko", "use": "함께 언급된 대회·인용 출처·질문별 순위"},
]


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class ApiError(RuntimeError):
    pass


def api_get(path: str, params: dict, key: str, tries: int = 3) -> dict:
    qs = urllib.parse.urlencode(params)
    url = f"{BASE_URL}{path}?{qs}"
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {key}",
            "Accept": "application/json",
            "User-Agent": "LastLineBeforeFinish/1.0 (static SSG data sync)",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 429 and attempt < tries - 1:
                wait = 5
                try:
                    wait = min(int(json.loads(body).get("retry_after_seconds", 5)) + 1, 45)
                except Exception:
                    pass
                time.sleep(wait)
                continue
            # 키가 들어가지 않도록 메시지를 정리한다.
            raise ApiError(f"HTTP {e.code} {path}: {body[:300]}") from None
        except urllib.error.URLError as e:
            raise ApiError(f"network error {path}: {e.reason}") from None
    raise ApiError(f"rate limited {path}")


def fetch_live(key: str) -> dict:
    raw = {}
    for name, (path, params, _sample) in ROUTES.items():
        raw[name] = api_get(path, params, key)
        time.sleep(0.25)  # 분당 한도(30) 여유
    return raw


def fetch_samples(sample_dir: Path) -> dict:
    raw = {}
    for name, (_path, _params, sample) in ROUTES.items():
        p = sample_dir / sample
        if not p.exists():
            raise SystemExit(f"샘플 파일이 없습니다: {p}")
        raw[name] = json.loads(p.read_text(encoding="utf-8"))
    return raw


def pick_editions(runs: dict) -> list[dict]:
    """status=completed & trigger_type=scheduled 행만. 같은 주에 여러 런이 있으면 문항 수가 가장 많은 런을 에디션으로 본다."""
    by_week: dict[str, dict] = {}
    for r in runs.get("runs", []):
        if r.get("status") != "completed" or r.get("trigger_type") != "scheduled":
            continue
        if r.get("language") != LANG or r.get("scope") != "national":
            continue
        w = r["week_start"]
        cur = by_week.get(w)
        if cur is None or (r.get("questions_completed") or 0) > (cur.get("questions_completed") or 0):
            by_week[w] = r
    out = []
    for w in sorted(by_week, reverse=True):
        r = by_week[w]
        out.append({
            "week_start": w,
            "trigger_type": r["trigger_type"],
            "status": r["status"],
            "questions_total": r.get("questions_total"),
            "questions_completed": r.get("questions_completed"),
            "started_at": r.get("started_at"),
            "completed_at": r.get("completed_at"),
        })
    return out


def iso_week_label(week_start: str) -> str:
    # GenRank 주차 표기: week_start(일)부터 7일(일~토)을 한 주로 묶어, 월요일이 속한 ISO 주 번호를 쓴다.
    # 예) 2026-12-27(일) 에디션 → 2026-53 (GenRank 페이지 표기와 동일)
    d = dt.date.fromisoformat(week_start) + dt.timedelta(days=1)
    y, w, _ = d.isocalendar()
    return f"{y}-{w:02d}"


def slim_rankings(r: dict) -> dict:
    return {
        "week_start": r.get("week_start"),
        "previous_week": r.get("previous_week"),
        "methodology_version": r.get("methodology_version"),
        "total": r.get("total"),
        "rankings": [
            {"id": x["id"], "slug": x["slug"], "name": x["name"], "rank": x["rank"], "score": x["score"], "previous_rank": x.get("previous_rank")}
            for x in r.get("rankings", [])
        ],
    }


def slim_history(h: dict) -> dict:
    return {
        "weeks": h.get("weeks", []),
        "entities": [{"id": e["id"], "slug": e.get("slug"), "name": e["name"], "current_rank": e.get("current_rank")} for e in h.get("entities", [])],
        "points": h.get("points", []),
    }


def slim_questions(q: dict) -> dict:
    out = []
    for x in q.get("questions", []):
        out.append({
            "id": x.get("id"), "slug": x["slug"], "text": x["text"], "intent": x.get("intent"),
            "status": x.get("status"), "weeks_measured": x.get("weeks_measured"),
            "first_measured_week": x.get("first_measured_week"),
            "rank_score": (x.get("rank") or {}).get("score"),
        })
    return {"total": q.get("total", len(out)), "questions": out}


def slim_citations(c: dict) -> dict:
    return {
        "week_start": c.get("week_start"),
        "weeks": c.get("weeks", []),
        "answers": [
            {"model_id": a["model_id"], "asked": a.get("asked"), "answers": a.get("answers"), "cited_answers": a.get("cited_answers")}
            for a in c.get("answers", [])
        ],
        "domains": [
            {"domain": d["domain"], "type": d.get("type"), "responses": d.get("responses"), "questions": d.get("questions"), "models": d.get("models")}
            for d in c.get("domains", [])[:10]
        ],
    }


def slim_matrix(m: dict) -> dict:
    return {
        "window": m.get("window"),
        "surfaces": m.get("surfaces", []),
        "rows": [
            {
                "id": r["id"], "slug": r.get("slug"), "name": r["name"], "rank": r["rank"], "pinned": r.get("pinned", False),
                "total": r.get("total"),
                "cells": [{"model_id": c["model_id"], "trials": c["trials"], "mentions": c["mentions"]} for c in r.get("cells", [])],
            }
            for r in m.get("rows", [])
        ],
    }


def slim_results(q: dict) -> dict:
    responses = []
    for r in q.get("responses", []):
        text = (r.get("response_text") or "").strip()
        responses.append({
            "model_id": r["model_id"], "status": r.get("status"), "route": r.get("route"),
            "measured_at": r.get("measured_at"),
            "entities": [{"id": e.get("id"), "slug": e.get("slug"), "name": e["name"], "rank": e.get("rank"), "role": e.get("role")} for e in r.get("entities", [])],
            "citations": [{"url": c.get("url"), "domain": c.get("domain"), "title": c.get("title"), "type": c.get("type")} for c in r.get("citations", [])],
            "response_excerpt": text[:1400] + ("…" if len(text) > 1400 else ""),
        })
    return {
        "question": {"slug": q["question"]["slug"], "text": q["question"]["text"], "categories": q["question"].get("categories", [])},
        "week_start": q.get("week_start"),
        "methodology_version": q.get("methodology_version"),
        "models": [{"model_id": m["model_id"], "name": m.get("name"), "provider": m.get("provider"), "weight": m.get("weight")} for m in q.get("models", [])],
        "responses": responses,
    }


def slim_models(m: dict) -> dict:
    return {
        "models": [
            {"model_id": x["model_id"], "name": x["name"], "provider": x.get("provider"), "weight": x.get("weight"), "collection": x.get("collection")}
            for x in m.get("models", [])
        ],
        "retired_count": len(m.get("retired", [])),
    }


def slim_methodology(m: dict) -> dict:
    upcoming = []
    for c in m.get("changelog", []):
        try:
            fs = m.get("next") or {}
            is_upcoming = c.get("date", "") >= (fs.get("effective_from") or "9999-12-31")
        except Exception:
            is_upcoming = False
        if is_upcoming:
            s = re.sub(r"\s+", " ", c.get("summary", "")).strip()
            upcoming.append({"version": c.get("version"), "date": c.get("date"), "summary": s[:700] + ("…" if len(s) > 700 else "")})
    return {
        "current": m.get("current"), "next": m.get("next"),
        "upcoming": upcoming,
        "question_rank_formula": m.get("question_rank_formula"),
        "publish_gate": m.get("publish_gate"),
        "url": m.get("url"),
    }


def slim_entity(e: dict) -> dict:
    ent = e.get("entity", {})
    return {
        "entity": {k: ent.get(k) for k in ("id", "slug", "name", "type", "description", "aliases", "region_id")},
        "score_summary": ent.get("score_summary"),
        "categories": [
            {"key": c["key"], "name_ko": c.get("name_ko"), "rank": c.get("rank"), "total": c.get("total"), "score": c.get("score"), "mentions_4w": c.get("mentions_4w"), "questions": c.get("questions")}
            for c in e.get("categories", [])
        ],
        "questions": [
            {"slug": q["slug"], "text": q["text"], "status": q.get("status"), "inclusion_rate_4w": q.get("inclusion_rate_4w"), "mean_rank": q.get("mean_rank")}
            for q in e.get("questions", [])
        ],
        "co_mentions": [{"name": c["name"], "answers": c.get("answers")} for c in e.get("co_mentions", [])[:12]],
        "sources": [{"domain": s.get("domain"), "answers": s.get("answers")} for s in e.get("sources", [])[:8]],
        "trend": e.get("trend", []),
    }


def build_snapshot(raw: dict, mode: str) -> dict:
    warnings: list[str] = []
    editions = pick_editions(raw["runs"])
    if not editions:
        raise SystemExit("completed+scheduled 에디션을 찾지 못했습니다.")
    latest = editions[0]

    er = slim_rankings(raw["events_rankings"])
    rr = slim_rankings(raw["running_rankings"])
    for label, rk in (("events-sports", er), ("products-sports-running", rr)):
        if rk["week_start"] != latest["week_start"]:
            warnings.append(f"{label} rankings week_start {rk['week_start']} != 최신 에디션 {latest['week_start']}")
        if rk["methodology_version"] != er["methodology_version"]:
            warnings.append(f"{label} methodology_version {rk['methodology_version']} vs events-sports {er['methodology_version']}")

    mv = er["methodology_version"]
    mv_by_week = {w["week_start"]: w["methodology_version"] for w in raw["events_history"].get("weeks", [])}
    for ed in editions:
        ed["methodology_version"] = mv_by_week.get(ed["week_start"], mv if ed["week_start"] == latest["week_start"] else None)
    for w in raw["events_history"].get("weeks", []):
        mv_by_week.setdefault(w["week_start"], w["methodology_version"])

    def cat_detail(d: dict) -> dict:
        c = d.get("category", {})
        return {
            "key": c.get("key"), "name_ko": c.get("name_ko"), "level": c.get("level"),
            "questions": c.get("questions"), "brands": c.get("brands"), "leaders": c.get("leaders", []),
            "ancestors": [{"key": a["key"], "name_ko": a.get("name_ko")} for a in d.get("ancestors", [])],
            "rollup": d.get("rollup"),
        }

    snapshot = {
        "source": {
            "name": "GenRank.com",
            "api_base": BASE_URL,
            "language": LANG,
            "api_version": raw["runs"].get("meta", {}).get("api_version"),
            "credit": "Source: GenRank.com",
            "license_url": "https://www.genrank.com/terms#data-license",
        },
        "sync": {
            "mode": mode,
            "synced_at": dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds"),
            "edition_rule": "status=completed & trigger_type=scheduled (같은 주 복수 런은 문항 수 최다)",
            "routes": API_ROUTES_DOC,
            "warnings": warnings,
        },
        "edition": {
            "week_start": latest["week_start"],
            "iso_week": iso_week_label(latest["week_start"]),
            "previous_week": er["previous_week"],
            "methodology_version": mv,
            "questions_completed": latest.get("questions_completed"),
            "completed_at": latest.get("completed_at"),
            "generated_at": raw["events_rankings"].get("meta", {}).get("generated_at"),
        },
        "editions": editions,
        "methodology": slim_methodology(raw["methodology"]),
        "models": slim_models(raw["models"]),
        "categories": {
            "events-sports": {
                "detail": cat_detail(raw["events_detail"]),
                "rankings": er,
                "history": slim_history(raw["events_history"]),
                "questions": slim_questions(raw["events_questions"]),
                "citations": slim_citations(raw["events_citations"]),
            },
            "products-sports-running": {
                "detail": cat_detail(raw["running_detail"]),
                "rankings": rr,
                "matrix": slim_matrix(raw["running_matrix"]),
                "questions": slim_questions(raw["running_questions"]),
            },
        },
        "questions": {
            "marathon": slim_results(raw["q_marathon"]),
            "shoes": slim_results(raw["q_shoes"]),
        },
        "entity_seoul_marathon": slim_entity(raw["entity_seoul"]),
    }
    return snapshot


def main() -> int:
    ap = argparse.ArgumentParser(description="GenRank.com API v2 → data/genrank-snapshot.json")
    ap.add_argument("--from-samples", metavar="DIR", help="API 없이 샘플 JSON 폴더에서 재생성")
    ap.add_argument("--env", metavar="FILE", default=str(APP_DIR.parent / ".env"), help="GENRANK_API_KEY 가 든 .env 경로")
    ap.add_argument("--out", metavar="FILE", default=str(DEFAULT_SNAPSHOT))
    args = ap.parse_args()

    if args.from_samples:
        raw = fetch_samples(Path(args.from_samples).resolve())
        mode = "samples"
    else:
        load_env_file(Path(args.env))
        key = os.environ.get("GENRANK_API_KEY", "").strip()
        if not key:
            print("GENRANK_API_KEY 가 없습니다. 환경변수 또는 --env 파일을 지정하세요.", file=sys.stderr)
            return 2
        raw = fetch_live(key)
        mode = "live"

    snapshot = build_snapshot(raw, mode)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
    ed = snapshot["edition"]
    print(f"snapshot 저장: {out} ({out.stat().st_size:,} bytes)")
    print(f"에디션 week_start={ed['week_start']} (ISO {ed['iso_week']}) · methodology {ed['methodology_version']} · 완료 문항 {ed['questions_completed']:,} · mode={mode}")
    for w in snapshot["sync"]["warnings"]:
        print("경고:", w)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
