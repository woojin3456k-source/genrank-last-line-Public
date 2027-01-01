"""컷오프·페이스 계산 (정적 HTML 기본값 렌더용). 브라우저의 static/app.js 와 같은 식을 쓴다."""
from __future__ import annotations

import math


def fmt_hms(minutes: float) -> str:
    """285 → '4:45', 285.5 → '4:45:30', 75 → '1:15'."""
    total = int(round(minutes * 60))
    if total < 0:
        s = fmt_hms(-minutes)
        return "-" + s
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if s == 0:
        return f"{h}:{m:02d}"
    return f"{h}:{m:02d}:{s:02d}"


def fmt_pace(seconds_per_km: float, floor: bool = True) -> str:
    s = math.floor(seconds_per_km) if floor else int(round(seconds_per_km))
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
    gap = int(round(abs(pace_gap)))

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
