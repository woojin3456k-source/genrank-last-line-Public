"""컷오프·페이스 계산 (정적 HTML 기본값 렌더용). 브라우저의 static/app.js 와 같은 식을 쓴다."""
from __future__ import annotations

import math


def fmt_hms(minutes: float) -> str:
    """285 → '4:45', 285.5 → '4:45:30', 75 → '1:15'."""
    total = r0(minutes * 60)
    if total < 0:
        s = fmt_hms(-minutes)
        return "-" + s
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if s == 0:
        return f"{h}:{m:02d}"
    return f"{h}:{m:02d}:{s:02d}"


def fmt_pace(seconds_per_km: float, floor: bool = True) -> str:
    s = math.floor(seconds_per_km) if floor else r0(seconds_per_km)
    m, sec = divmod(max(s, 0), 60)
    return f"{m}:{sec:02d}"


def fmt_km(km: float) -> str:
    if abs(km - 42.195) < 1e-6:
        return "42.195"
    if abs(km - round(km)) < 1e-6:
        return str(int(round(km)))
    return f"{km:.1f}".rstrip("0").rstrip(".")


def place_text(label: str, km: float) -> str:
    """'10km' + 10 → '10km' (중복 방지), 'S1 와룡' + 10.8 → 'S1 와룡 10.8km'."""
    k = fmt_km(km)
    return label if k in label else f"{label} {k}km"


def verdict(margin_min: float, worst_margin=None) -> dict:
    if margin_min < 0:
        return {"key": "over", "label": "컷 초과"}
    if worst_margin is not None and worst_margin < 0:
        return {"key": "over", "label": "관문 걸림"}
    bottle = margin_min if worst_margin is None else min(margin_min, worst_margin)
    if bottle < 10:
        return {"key": "tight", "label": "아슬"}
    if bottle < 30:
        return {"key": "caution", "label": "주의"}
    return {"key": "ok", "label": "여유"}


def calc(race: dict, dist: dict, goal_min: float) -> dict:
    km = float(dist["km"])
    cutoff = float(dist["cutoff_min"])
    goal_min = float(goal_min)
    margin = cutoff - goal_min
    goal_pace = goal_min * 60.0 / km  # sec/km
    cutoff_pace = cutoff * 60.0 / km
    pace_gap = cutoff_pace - goal_pace  # +면 목표가 더 빠름

    splits = []
    for sp in dist.get("splits") or []:
        arrive = goal_pace * float(sp["km"]) / 60.0  # 분
        m = float(sp["min"]) - arrive
        req_pace = float(sp["min"]) * 60.0 / float(sp["km"])
        risk = "high" if m < 10 else ("mid" if m < 20 else "ok")
        splits.append({
            "km": sp["km"], "label": sp["label"], "place": place_text(sp["label"], float(sp["km"])),
            "cutoff_min": sp["min"], "note": sp.get("note", ""),
            "arrive_min": arrive, "margin_min": m, "required_pace": req_pace, "risk": risk,
        })
    worst = min(splits, key=lambda x: x["margin_min"]) if splits else None
    v = verdict(margin, worst["margin_min"] if worst else None)
    bottleneck = margin if worst is None else min(margin, worst["margin_min"])

    allowed_remaining_pace = None
    remaining_km = None
    if km > 30:
        remaining_km = km - 30.0
        allowed_remaining_pace = (cutoff * 60.0 - goal_pace * 30.0) / remaining_km

    # 문장 생성
    name = race["name"]
    dlabel = dist["label"]
    ctext = dist["cutoff_text"]
    goal_txt = fmt_hms(goal_min)
    pace_txt = fmt_pace(goal_pace, floor=False) + "/km"
    cpace_txt = fmt_pace(cutoff_pace, floor=True) + "/km"
    gap = r0(abs(pace_gap))

    if margin < 0:
        head = (f"{name} {dlabel} 컷 {ctext}보다 목표 {goal_txt}이 {fmt_hms(-margin)} 느리다 — "
                f"컷 페이스 {cpace_txt}보다 km당 {gap}초 이상 빨라야 들어온다.")
        if worst and worst["risk"] == "high":
            head += f" 가장 먼저 걸리는 곳은 {worst['place']}(여유 {worst['margin_min']:+.0f}분)."
        sentence = head
        tail = ""
    else:
        if splits and worst is not None:
            wtxt = (f"{worst['margin_min']:.0f}분 앞선다" if worst["margin_min"] >= 0 else f"{abs(worst['margin_min']):.0f}분 늦는다")
            head = (f"{name} {dlabel} 컷 {ctext} · 목표 {goal_txt} → {margin:.0f}분 여유. "
                    f"가장 먼저 걸리는 곳은 {worst['place']} — 목표 페이스로 {wtxt}.")
        elif allowed_remaining_pace is not None:
            head = (f"{name} {dlabel} 컷 {ctext} · 목표 {goal_txt} → {margin:.0f}분 여유. "
                    f"30km를 {pace_txt}로 지나면 남은 {fmt_km(remaining_km)}km는 {fmt_pace(allowed_remaining_pace, floor=True)}/km까지 늘려도 안에 든다.")
        else:
            head = (f"{name} {dlabel} 컷 {ctext} · 목표 {goal_txt} → {margin:.0f}분 여유. "
                    f"1km {pace_txt}면 컷 페이스 {cpace_txt}보다 km당 {gap}초 빠르다.")
        if v["key"] == "tight":
            tail = f" 가장 빠듯한 곳의 여유 {bottleneck:.0f}분은 급수대 정지 시간도 안 된다 — 컷 페이스보다 km당 {max(gap, 1) + 3}초는 앞서 잡아라."
        else:
            tail = ""
        sentence = head + tail

    return {
        "km": km, "cutoff_min": cutoff, "goal_min": goal_min, "margin_min": margin,
        "goal_pace": goal_pace, "cutoff_pace": cutoff_pace, "pace_gap": pace_gap,
        "verdict": v, "splits": splits, "worst": worst,
        "allowed_remaining_pace": allowed_remaining_pace, "remaining_km": remaining_km,
        "sentence": sentence,
        "goal_text": goal_txt, "cutoff_text": ctext, "label": dlabel,
    }


# ====================== v2: 재정렬 · 플랜 · 캘린더(.ics) ======================
import re as _re
import datetime as _dt

GROUP_LABEL = {
    "full": "풀 42.195km", "half": "하프 21.0975km", "10k": "10km", "5k": "5km",
    "ultra": "울트라·트레일 50km+", "trail20": "트레일 20km급", "trail10": "트레일 10km급",
}
GROUP_LIMITS = {
    "full": (120, 600), "half": (60, 300), "10k": (25, 150), "5k": (12, 90),
    "ultra": (240, 2880), "trail20": (90, 720), "trail10": (45, 480),
}
DEFAULT_GOAL = {"full": 285, "half": 135, "10k": 75, "5k": 45, "ultra": 660, "trail20": 300, "trail10": 180}
WEEKLY_MIN, WEEKLY_MAX = 1, 400
BUDGET_MIN, BUDGET_MAX = 50000, 1000000


def parse_date_iso(text: str):
    m = _re.search(r"(\d{4})-(\d{2})-(\d{2})", text or "")
    return m.group(0) if m else None


def fmt_won(n) -> str:
    return f"{int(round(n)):,}원"


def r0(x) -> int:
    """JS Math.round 와 같은 반올림(음수 포함: floor(x+0.5))."""
    return int(math.floor(float(x) + 0.5))


def _add_days(iso: str, days: int) -> str:
    return (_dt.date.fromisoformat(iso) + _dt.timedelta(days=days)).isoformat()


def rerank(races, shoes, goal_min, weekly, budget, only_upcoming=True, today_iso="2027-01-01", group="full"):
    """AI 순위(GenRank) + 공식 컷오프·정가를 내 조건(목표 기록·주간 거리·예산)으로 다시 매긴다.

    JS static/core.js 의 rerank() 와 같은 결과를 내야 한다(SSR ↔ JS 일치 검사).
    races 항목: {slug,name,rank,score,date_iso,date_text,genrank_url,official_url,official_label,
                official_is_official,registration,distances:[{group,km,cutoff_min,cutoff_text,label,splits,...}]}
    shoes 항목: {slug,name,rank,score,price,role,lifespan_default,genrank_url}
    """
    goal_min = float(goal_min)
    weekly = float(weekly)
    budget = float(budget)
    goal_text = fmt_hms(goal_min)

    rows = []
    past_count = 0
    for r in races:
        dist = next((d for d in r.get("distances", []) if d.get("group") == group), None)
        if not dist:
            continue
        is_past = bool(r.get("date_iso")) and r["date_iso"] < today_iso
        if only_upcoming and is_past:
            past_count += 1
            continue
        c = calc(r, dist, goal_min)
        worst = c.get("worst")
        reason = None
        if c["margin_min"] < 0:
            reason = "cut"
        elif worst and worst["margin_min"] < 0:
            reason = "gate"
        rows.append({
            "slug": r["slug"], "name": r["name"], "ai_rank": r["rank"], "score": r["score"],
            "date_iso": r.get("date_iso"), "date_text": r.get("date_text"),
            "cutoff_text": dist["cutoff_text"], "cutoff_min": dist["cutoff_min"], "km": dist["km"],
            "margin": c["margin_min"], "verdict_key": c["verdict"]["key"], "verdict_label": c["verdict"]["label"],
            "worst_place": worst["place"] if worst else None,
            "worst_margin": worst["margin_min"] if worst else None,
            "reason": reason, "my_rank": None,
            "genrank_url": r.get("genrank_url"), "official_url": r.get("official_url"),
            "official_label": r.get("official_label"), "official_is_official": bool(r.get("official_is_official")),
            "registration": r.get("registration"),
            "ics": f"calendar/race-{int(r['rank']):02d}.ics",
        })

    eliminated = sorted([x for x in rows if x["reason"]], key=lambda x: x["ai_rank"])
    GRADE_ORDER = {"ok": 0, "caution": 1, "tight": 2}
    survivors = sorted([x for x in rows if not x["reason"]], key=lambda x: (GRADE_ORDER.get(x["verdict_key"], 3), x["ai_rank"]))
    for i, x in enumerate(survivors):
        x["my_rank"] = i + 1
    all_sorted = sorted(rows, key=lambda x: x["ai_rank"])
    ai_top = all_sorted[0] if all_sorted else None
    top = survivors[0] if survivors else None
    moved = len(eliminated) + len([x for x in survivors if x["my_rank"] != x["ai_rank"]])
    flip = bool(top and ai_top and top["slug"] != ai_top["slug"])

    if not rows:
        flip_sentence = "조건에 맞는 대회가 없습니다."
        sc_big = "조건에 맞는 대회 0개"
    elif not survivors:
        fastest = min(rows, key=lambda x: x["cutoff_min"])
        flip_sentence = (f"{goal_text}로는 {GROUP_LABEL.get(group, group)} {len(rows)}개 대회 모두 컷을 넘습니다. "
                         f"가장 늦은 컷은 {fastest['name']} {fastest['cutoff_text']} — 목표를 그보다 빠르게 잡거나 다른 종목을 골라 보세요.")
        sc_big = f"{goal_text}로는 {len(rows)}개 대회 모두 탈락"
    elif flip:
        at = ai_top
        if at.get("reason") == "gate":
            flip_sentence = (f"AI 1위 {at['name']}, 내 {goal_text}에는 {at.get('worst_place') or '구간'} 관문에서 {r0(at.get('worst_margin') or 0):+d}분 탈락. "
                             f"내 조건 1위는 GenRank {top['ai_rank']}위 {top['name']} (여유 {r0(top['margin']):+d}분).")
            sc_big = f"AI 1위 {at['name']}는 내 {goal_text}에서 관문 탈락. 내 조건 1위는 {top['name']}."
        elif at.get("reason"):
            flip_sentence = (f"AI 1위 {at['name']}, 내 {goal_text}에는 {r0(at['margin']):+d}분 탈락. "
                             f"내 조건 1위는 GenRank {top['ai_rank']}위 {top['name']} (여유 {r0(top['margin']):+d}분).")
            sc_big = f"AI 1위 {at['name']}는 내 {goal_text}에서 탈락. 내 조건 1위는 {top['name']}."
        else:
            flip_sentence = (f"AI 1위 {at['name']}는 내 {goal_text}에 {r0(at['margin']):+d}분 여유({at['verdict_label']})지만, "
                             f"안전 등급이 더 높은 GenRank {top['ai_rank']}위 {top['name']} (여유 {r0(top['margin']):+d}분)이 내 조건 1위.")
            sc_big = f"AI 1위 {at['name']}는 {r0(at['margin']):+d}분 여유({at['verdict_label']}). 안전 등급이 더 높은 {top['name']}가 내 조건 1위."
    else:
        flip_sentence = f"AI 1위 {top['name']}, 내 조건에서도 1위 (여유 {r0(top['margin']):+d}분)."
        sc_big = f"AI 1위 {top['name']}가 내 조건에서도 1위."

    if top:
        sc_sub = (f"GenRank {top['ai_rank']}위 → 내 {top['my_rank']}위 · 여유 {r0(top['margin']):+d}분 · "
                  f"탈락 {len(eliminated)}개 · 순위 이동 {moved}개")
    else:
        sc_sub = f"탈락 {len(eliminated)}개 · 컷 안에 드는 대회 없음"

    # ---- 러닝화 ----
    inb, outb = [], []
    for s in shoes:
        cost = s["price"] / s["lifespan_default"]
        weeks = s["lifespan_default"] / weekly
        item = {
            "slug": s["slug"], "name": s["name"], "ai_rank": s["rank"], "score": s.get("score"),
            "price": s["price"], "cost": cost, "monthly": cost * weekly * 4.345, "weeks": weeks,
            "replace_date": _add_days(today_iso, int(math.ceil(weeks * 7))),
            "role": s.get("role"), "life": s["lifespan_default"], "my_rank": None,
            "genrank_url": s.get("genrank_url"), "ics": f"calendar/shoe-{int(s['rank']):02d}.ics",
        }
        if s["price"] <= budget:
            inb.append(item)
        else:
            item["over"] = s["price"] - budget
            outb.append(item)
    inb.sort(key=lambda x: (x["cost"], x["price"], x["ai_rank"]))
    for i, x in enumerate(inb):
        x["my_rank"] = i + 1
    outb.sort(key=lambda x: x["ai_rank"])
    shoe_top = inb[0] if inb else None
    fall = min(inb, key=lambda x: x["ai_rank"] - x["my_rank"]) if inb else None
    if fall and fall["ai_rank"] - fall["my_rank"] >= 0:
        fall = None
    if not inb:
        cheapest = min(shoes, key=lambda s: s["price"]) if shoes else None
        shoe_sentence = (f"예산 {fmt_won(budget)} 안에 드는 러닝화가 없습니다. 가장 싼 러닝화는 {cheapest['name']} {fmt_won(cheapest['price'])} — "
                         f"예산을 {fmt_won(cheapest['price'])} 이상으로 올려 보세요." if cheapest else "러닝화 데이터가 없습니다.")
        sc_shoe = f"예산 {fmt_won(budget)} 안 러닝화 0개"
    else:
        shoe_sentence = (f"예산 {fmt_won(budget)} 안 1km 최저는 {shoe_top['name']} {r0(shoe_top['cost']):,}원/km "
                         f"(GenRank {shoe_top['ai_rank']}위 → 내 {shoe_top['my_rank']}위).")
        if outb:
            names = "·".join(f"{x['name']}({fmt_won(x['price'])})" for x in outb[:3])
            shoe_sentence += f" 예산 초과로 제외: {names}."
        if fall:
            shoe_sentence += f" 가장 많이 밀린 신발은 GenRank {fall['ai_rank']}위 {fall['name']} → 내 {fall['my_rank']}위."
        sc_shoe = f"예산 {fmt_won(budget)} 안 1km 최저 {shoe_top['name']} {r0(shoe_top['cost']):,}원/km · 예산 초과 {len(outb)}개"

    return {
        "goal_min": goal_min, "goal_text": goal_text, "weekly": weekly, "budget": budget,
        "only_upcoming": bool(only_upcoming), "group": group,
        "races_total": len(races), "races_scanned": len(rows), "past_count": past_count,
        "race_ranked": survivors, "race_eliminated": eliminated, "race_empty": len(rows) == 0,
        "race_survivors_empty": len(survivors) == 0,
        "ai_top": ai_top, "race_top": top, "flip": flip, "moved": moved, "flip_sentence": flip_sentence,
        "shoes_in": inb, "shoes_out": outb, "shoes_empty": len(inb) == 0,
        "shoe_top": shoe_top, "shoe_fall": fall, "shoe_sentence": shoe_sentence,
        "sc_big": sc_big, "sc_sub": sc_sub, "sc_shoe": sc_shoe,
    }


def plan(race, dist, goal_min, weekly):
    """컷 미달(또는 관문 걸림)일 때 목표 달성 플랜. JS planFor()와 같은 식."""
    c = calc(race, dist, goal_min)
    km = float(dist["km"])
    margin = c["margin_min"]
    worst = c.get("worst")
    gate = False
    if margin < 0:
        shave = -margin
        need_pace = r0(abs(c["pace_gap"]))
        base_pace = c["cutoff_pace"]
        zone_km = km
    elif worst and worst["margin_min"] < 0:
        gate = True
        shave = -worst["margin_min"]
        need_pace = int(math.ceil(c["goal_pace"] - worst["required_pace"]))
        base_pace = worst["required_pace"]
        zone_km = worst["km"]
    else:
        return {"needed": False}
    buffer_raw = 600.0 / zone_km
    buffer_sec = r0(buffer_raw)
    total_sec = need_pace + buffer_sec
    safe_pace = base_pace - buffer_raw
    target_weekly = max(weekly, int(math.ceil(km * 1.2)))
    return {
        "needed": True, "gate": gate, "worst_place": worst["place"] if (gate and worst) else None,
        "shave_min": shave, "need_pace_sec": need_pace, "buffer_sec": buffer_sec, "total_pace_sec": total_sec,
        "pace_goal_text": fmt_hms(goal_min), "pace_cut_text": fmt_hms(dist["cutoff_min"]),
        "goal_pace_text": fmt_pace(c["goal_pace"], floor=False), "cut_pace_text": fmt_pace(base_pace, floor=True),
        "safe_pace_text": fmt_pace(safe_pace, floor=False),
        "weekly_now": weekly, "weekly_target": target_weekly, "weekly_add": max(0, target_weekly - weekly),
        "summary": (f"km당 {need_pace}초 단축하면 컷({'관문' if gate else '결승'} {fmt_pace(base_pace, floor=True)}/km)에 들어오고, "
                    f"10분 여유까지 두려면 km당 {total_sec}초({fmt_pace(safe_pace, floor=False)}/km) 빨라야 한다. "
                    f"주간 {weekly}km → {target_weekly}km (+{max(0, target_weekly - weekly)}km/주)."),
    }


# ---------- iCalendar (.ics) ----------
def ics_escape(text) -> str:
    s = str(text or "")
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")


def ics_fold(line: str, limit: int = 75) -> str:
    """RFC 5545: 75옥텟 초과 줄은 CRLF + 공백으로 접는다(UTF-8 문자 경계 유지)."""
    out, cur, cur_b = [], "", 0
    for ch in line:
        b = len(ch.encode("utf-8"))
        if cur_b + b > limit:
            out.append(cur)
            cur = " " + ch
            cur_b = 1 + b
        else:
            cur += ch
            cur_b += b
    out.append(cur)
    return "\r\n".join(out)


def make_ics(events, dtstamp: str, calname: str = "완주 전 마지막 한 줄") -> str:
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//완주 전 마지막 한 줄//Last Line v2//KO",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{ics_escape(calname)}",
    ]
    for ev in events:
        iso = ev["date"]
        end_iso = _add_days(iso, 1)
        lines += [
            "BEGIN:VEVENT", f"UID:{ev['uid']}", f"DTSTAMP:{dtstamp}",
            "DTSTART;VALUE=DATE:" + iso.replace("-", ""), "DTEND;VALUE=DATE:" + end_iso.replace("-", ""),
            "SUMMARY:" + ics_escape(ev["summary"]),
        ]
        if ev.get("description"):
            lines.append("DESCRIPTION:" + ics_escape(ev["description"]))
        if ev.get("location"):
            lines.append("LOCATION:" + ics_escape(ev["location"]))
        if ev.get("url"):
            lines.append("URL:" + ev["url"])
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(ics_fold(x) for x in lines) + "\r\n"
