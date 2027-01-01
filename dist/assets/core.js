/* 완주 전 마지막 한 줄 — 계산 코어(v2). DOM 없이도 돌아가며 scripts/calc.py와 같은 식을 쓴다.
   브라우저에서는 window.LastLineCore, Node 검증에서는 globalThis.LastLineCore 로 쓴다. */
(function (root) {
  'use strict';

  var GROUP_LABEL = { full: '풀 42.195km', half: '하프 21.0975km', '10k': '10km', '5k': '5km', ultra: '울트라·트레일 50km+', trail20: '트레일 20km급', trail10: '트레일 10km급' };
  var GROUP_LIMITS = { full: [120, 600], half: [60, 300], '10k': [25, 150], '5k': [12, 90], ultra: [240, 2880], trail20: [90, 720], trail10: [45, 480] };
  var DEFAULT_GOAL = { full: 285, half: 135, '10k': 75, '5k': 45, ultra: 660, trail20: 300, trail10: 180 };
  var LIMITS = { weekly: [1, 400], budget: [50000, 1000000], price: [10000, 990000], used: [0, 3000] };

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function r0(x) { return Math.floor(Number(x) + 0.5); }
  function sgn(x) { var v = r0(x); return (v >= 0 ? '+' : '') + v; }

  function fmtHMS(min) {
    var neg = min < 0, total = r0(Math.abs(min) * 60);
    var h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), s = total % 60;
    var out = s === 0 ? h + ':' + pad(m) : h + ':' + pad(m) + ':' + pad(s);
    return neg ? '-' + out : out;
  }
  function fmtPace(sec, floor) {
    var s = floor === false ? r0(sec) : Math.floor(sec);
    if (s < 0) s = 0;
    return Math.floor(s / 60) + ':' + pad(s % 60);
  }
  function fmtKm(km) {
    if (Math.abs(km - 42.195) < 1e-6) return '42.195';
    if (Math.abs(km - Math.round(km)) < 1e-6) return String(Math.round(km));
    return String(Math.round(km * 10) / 10);
  }
  function fmtNum(n) { return String(r0(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function fmtWon(n) { return fmtNum(n) + '원'; }
  function fmtSigned(m) { var r = r0(m); return (r > 0 ? '+' : r < 0 ? '-' : '') + Math.abs(r) + '분'; }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  function parseIso(iso) { var p = String(iso).split('-'); return new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])); }
  function fmtDateIso(d) { return d.getUTCFullYear() + '-' + pad(d.getUTCMonth() + 1) + '-' + pad(d.getUTCDate()); }
  function isoAddDays(iso, n) { var d = parseIso(iso); d.setUTCDate(d.getUTCDate() + n); return fmtDateIso(d); }
  function localTodayIso() { var d = new Date(); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }

  function placeText(label, km) {
    var k = fmtKm(km);
    return label.indexOf(k) >= 0 ? label : label + ' ' + k + 'km';
  }

  function parseGoal(str) {
    if (str === null || str === undefined) return null;
    var s = String(str).trim().replace(/[^0-9:]/g, '');
    if (!s) return null;
    var p = s.split(':');
    if (p.some(function (x) { return x === ''; })) return null;
    var h = 0, m = 0, sec = 0;
    if (p.length === 1) { m = parseInt(p[0], 10); }
    else if (p.length === 2) { h = parseInt(p[0], 10); m = parseInt(p[1], 10); }
    else if (p.length === 3) { h = parseInt(p[0], 10); m = parseInt(p[1], 10); sec = parseInt(p[2], 10); }
    else return null;
    if (isNaN(h) || isNaN(m) || isNaN(sec)) return null;
    if (p.length > 1 && (m > 59 || sec > 59)) return null;
    var total = h * 60 + m + sec / 60;
    if (total <= 0 || total > 60 * 48) return null;
    return total;
  }

  function validateGoal(raw, group) {
    var label = GROUP_LABEL[group] || group || '목표 기록';
    var def = DEFAULT_GOAL[group] || 285;
    if (raw === null || raw === undefined || String(raw).trim() === '') {
      return { ok: false, code: 'empty', msg: '목표 기록을 입력해 주세요. 예: ' + fmtHMS(def) };
    }
    var s = String(raw).trim();
    if (!/^\d{1,2}(:\d{1,2}){0,2}$/.test(s)) {
      return { ok: false, code: 'format', msg: "목표 기록은 '4:45' 또는 '4:45:00' 형식으로 적어 주세요. 10km 55분은 0:55." };
    }
    var parts = s.split(':');
    var hh = parts.length === 1 ? 0 : parseInt(parts[0], 10);
    var mm = parts.length === 1 ? parseInt(parts[0], 10) : parseInt(parts[1], 10);
    var ss = parts.length === 3 ? parseInt(parts[2], 10) : 0;
    if (isNaN(hh) || isNaN(mm) || isNaN(ss) || (parts.length > 1 && (mm > 59 || ss > 59))) {
      return { ok: false, code: 'format', msg: "목표 기록을 읽지 못했습니다. 분·초는 0~59만 쓸 수 있습니다. 예: 4:45" };
    }
    var min = hh * 60 + mm + ss / 60;
    var lim = GROUP_LIMITS[group] || [10, 2880];
    if (min < lim[0] || min > lim[1]) {
      return { ok: false, code: 'range', min: min, msg: label + ' 목표 기록은 ' + fmtHMS(lim[0]) + '~' + fmtHMS(lim[1]) + ' 사이여야 합니다. 지금 입력은 ' + fmtHMS(min) + '.' };
    }
    return { ok: true, min: min };
  }

  function validateNumber(raw, opts) {
    var label = opts.label, unit = opts.unit || '', min = opts.min, max = opts.max, def = opts.def;
    var rng = label + ' 값은 ' + fmtNum(min) + '~' + fmtNum(max) + unit + ' 사이여야 합니다.';
    if (raw === null || raw === undefined || String(raw).trim() === '') {
      return { ok: false, code: 'empty', msg: label + ' 값이 비어 있습니다. ' + rng };
    }
    var n = Number(String(raw).trim());
    if (!isFinite(n)) {
      return { ok: false, code: 'format', msg: label + ' 값은 숫자로 넣어 주세요. ' + rng };
    }
    if (opts.integer !== false && Math.floor(n) !== n) {
      return { ok: false, code: 'format', msg: label + ' 값은 정수로 넣어 주세요. ' + rng };
    }
    if (n < min || n > max) {
      return { ok: false, code: 'range', msg: rng + ' 지금 입력은 ' + String(raw).trim() + unit + '.' };
    }
    return { ok: true, value: n };
  }

  function verdict(margin, worstMargin) {
    if (margin < 0) return { key: 'over', label: '컷 초과' };
    if (worstMargin !== null && worstMargin !== undefined && worstMargin < 0) return { key: 'over', label: '관문 걸림' };
    var bottle = (worstMargin === null || worstMargin === undefined) ? margin : Math.min(margin, worstMargin);
    if (bottle < 10) return { key: 'tight', label: '아슬' };
    if (bottle < 30) return { key: 'caution', label: '주의' };
    return { key: 'ok', label: '여유' };
  }

  function calc(race, dist, goalMin) {
    var km = Number(dist.km), cutoff = Number(dist.cutoff_min), goal = Number(goalMin);
    var margin = cutoff - goal;
    var goalPace = goal * 60 / km, cutoffPace = cutoff * 60 / km;
    var paceGap = cutoffPace - goalPace;
    var splits = (dist.splits || []).map(function (sp) {
      var arrive = goalPace * Number(sp.km) / 60;
      var m = Number(sp.min) - arrive;
      var req = Number(sp.min) * 60 / Number(sp.km);
      return { km: sp.km, label: sp.label, place: placeText(sp.label, Number(sp.km)), cutoffMin: sp.min, note: sp.note || '', arriveMin: arrive, marginMin: m, requiredPace: req, risk: m < 10 ? 'high' : (m < 20 ? 'mid' : 'ok') };
    });
    var worst = null;
    splits.forEach(function (s) { if (!worst || s.marginMin < worst.marginMin) worst = s; });
    var v = verdict(margin, worst ? worst.marginMin : null);
    var bottleneck = worst ? Math.min(margin, worst.marginMin) : margin;
    var allowed = null, remaining = null;
    if (km > 30) { remaining = km - 30; allowed = (cutoff * 60 - goalPace * 30) / remaining; }
    var name = race.name, dlabel = dist.label, ctext = dist.cutoff_text;
    var goalTxt = fmtHMS(goal), paceTxt = fmtPace(goalPace, false) + '/km', cpaceTxt = fmtPace(cutoffPace, true) + '/km';
    var gap = r0(Math.abs(paceGap));
    var sentence;
    if (margin < 0) {
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + '보다 목표 ' + goalTxt + '이 ' + fmtHMS(-margin) + ' 느리다 — 컷 페이스 ' + cpaceTxt + '보다 km당 ' + gap + '초 이상 빨라야 들어온다.';
      if (worst && worst.risk === 'high') sentence += ' 가장 먼저 걸리는 곳은 ' + worst.place + '(여유 ' + fmtSigned(worst.marginMin) + ').';
    } else if (splits.length && worst) {
      var wtxt = worst.marginMin >= 0 ? r0(worst.marginMin) + '분 앞선다' : Math.abs(r0(worst.marginMin)) + '분 늦는다';
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + ' · 목표 ' + goalTxt + ' → ' + r0(margin) + '분 여유. 가장 먼저 걸리는 곳은 ' + worst.place + ' — 목표 페이스로 ' + wtxt + '.';
    } else if (allowed !== null) {
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + ' · 목표 ' + goalTxt + ' → ' + r0(margin) + '분 여유. 30km를 ' + paceTxt + '로 지나면 남은 ' + fmtKm(remaining) + 'km는 ' + fmtPace(allowed, true) + '/km까지 늘려도 안에 든다.';
    } else {
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + ' · 목표 ' + goalTxt + ' → ' + r0(margin) + '분 여유. 1km ' + paceTxt + '면 컷 페이스 ' + cpaceTxt + '보다 km당 ' + gap + '초 빠르다.';
    }
    if (!(margin < 0) && v.key === 'tight') {
      sentence += ' 가장 빠듯한 곳의 여유 ' + r0(bottleneck) + '분은 급수대 정지 시간도 안 된다 — 컷 페이스보다 km당 ' + (Math.max(gap, 1) + 3) + '초는 앞서 잡아라.';
    }
    return { km: km, cutoffMin: cutoff, goalMin: goal, marginMin: margin, goalPace: goalPace, cutoffPace: cutoffPace, paceGap: paceGap, verdict: v, splits: splits, worst: worst, allowedRemainingPace: allowed, remainingKm: remaining, sentence: sentence, goalText: goalTxt, cutoffText: ctext, label: dlabel };
  }

  /* ---------- v2: 재정렬 ---------- */
  function rerank(races, shoes, opts) {
    opts = opts || {};
    var goalMin = Number(opts.goalMin), weekly = Number(opts.weekly), budget = Number(opts.budget);
    var group = opts.group || 'full';
    var onlyUpcoming = opts.onlyUpcoming !== false;
    var todayIso = opts.todayIso || localTodayIso();
    var goalText = fmtHMS(goalMin);
    var rows = [], pastCount = 0;

    races.forEach(function (r) {
      var dist = (r.distances || []).filter(function (d) { return d.group === group; })[0];
      if (!dist) return;
      var isPast = !!(r.date_iso && r.date_iso < todayIso);
      if (onlyUpcoming && isPast) { pastCount += 1; return; }
      var c = calc(r, dist, goalMin);
      var worst = c.worst;
      var reason = null;
      if (c.marginMin < 0) reason = 'cut';
      else if (worst && worst.marginMin < 0) reason = 'gate';
      rows.push({
        slug: r.slug, name: r.name, ai_rank: r.rank, score: r.score,
        date_iso: r.date_iso, date_text: r.date_text,
        cutoff_text: dist.cutoff_text, cutoff_min: dist.cutoff_min, km: dist.km,
        margin: c.marginMin, verdict_key: c.verdict.key, verdict_label: c.verdict.label,
        worst_place: worst ? worst.place : null, worst_margin: worst ? worst.marginMin : null,
        reason: reason, my_rank: null, genrank_url: r.genrank_url,
        official_url: r.official_url, official_label: r.official_label, official_is_official: !!r.official_is_official,
        registration: r.registration || null, ics: 'calendar/race-' + pad(r.rank) + '.ics'
      });
    });

    var eliminated = rows.filter(function (x) { return !!x.reason; }).sort(function (a, b) { return a.ai_rank - b.ai_rank; });
    var GRADE = { ok: 0, caution: 1, tight: 2 };
    function gradeOf(x) { return Object.prototype.hasOwnProperty.call(GRADE, x.verdict_key) ? GRADE[x.verdict_key] : 3; }
    var survivors = rows.filter(function (x) { return !x.reason; }).sort(function (a, b) { return (gradeOf(a) - gradeOf(b)) || (a.ai_rank - b.ai_rank); });
    survivors.forEach(function (x, i) { x.my_rank = i + 1; });
    var allSorted = rows.slice().sort(function (a, b) { return a.ai_rank - b.ai_rank; });
    var aiTop = allSorted[0] || null;
    var top = survivors[0] || null;
    var moved = eliminated.length + survivors.filter(function (x) { return x.my_rank !== x.ai_rank; }).length;
    var flip = !!(top && aiTop && top.slug !== aiTop.slug);

    var flipSentence, scBig;
    if (!rows.length) {
      flipSentence = '조건에 맞는 대회가 없습니다.';
      scBig = '조건에 맞는 대회 0개';
    } else if (!survivors.length) {
      var fastest = rows.slice().sort(function (a, b) { return a.cutoff_min - b.cutoff_min; })[0];
      flipSentence = goalText + '로는 ' + (GROUP_LABEL[group] || group) + ' ' + rows.length + '개 대회 모두 컷을 넘습니다. 가장 늦은 컷은 ' + fastest.name + ' ' + fastest.cutoff_text + ' — 목표를 그보다 빠르게 잡거나 다른 종목을 골라 보세요.';
      scBig = goalText + '로는 ' + rows.length + '개 대회 모두 탈락';
    } else if (flip) {
      if (aiTop.reason === 'gate') {
        flipSentence = 'AI 1위 ' + aiTop.name + ', 내 ' + goalText + '에는 ' + (aiTop.worst_place || '구간') + ' 관문에서 ' + sgn(aiTop.worst_margin || 0) + '분 탈락. 내 조건 1위는 GenRank ' + top.ai_rank + '위 ' + top.name + ' (여유 ' + sgn(top.margin) + '분).';
        scBig = 'AI 1위 ' + aiTop.name + '는 내 ' + goalText + '에서 관문 탈락. 내 조건 1위는 ' + top.name + '.';
      } else if (aiTop.reason) {
        flipSentence = 'AI 1위 ' + aiTop.name + ', 내 ' + goalText + '에는 ' + sgn(aiTop.margin) + '분 탈락. 내 조건 1위는 GenRank ' + top.ai_rank + '위 ' + top.name + ' (여유 ' + sgn(top.margin) + '분).';
        scBig = 'AI 1위 ' + aiTop.name + '는 내 ' + goalText + '에서 탈락. 내 조건 1위는 ' + top.name + '.';
      } else {
        flipSentence = 'AI 1위 ' + aiTop.name + '는 내 ' + goalText + '에 ' + sgn(aiTop.margin) + '분 여유(' + aiTop.verdict_label + ')지만, 안전 등급이 더 높은 GenRank ' + top.ai_rank + '위 ' + top.name + ' (여유 ' + sgn(top.margin) + '분)이 내 조건 1위.';
        scBig = 'AI 1위 ' + aiTop.name + '는 ' + sgn(aiTop.margin) + '분 여유(' + aiTop.verdict_label + '). 안전 등급이 더 높은 ' + top.name + '가 내 조건 1위.';
      }
    } else {
      flipSentence = 'AI 1위 ' + top.name + ', 내 조건에서도 1위 (여유 ' + sgn(top.margin) + '분).';
      scBig = 'AI 1위 ' + top.name + '가 내 조건에서도 1위.';
    }
    var scSub = top ? ('GenRank ' + top.ai_rank + '위 → 내 ' + top.my_rank + '위 · 여유 ' + sgn(top.margin) + '분 · 탈락 ' + eliminated.length + '개 · 순위 이동 ' + moved + '개')
      : ('탈락 ' + eliminated.length + '개 · 컷 안에 드는 대회 없음');

    var inb = [], outb = [];
    shoes.forEach(function (s) {
      var cost = s.price / s.lifespan_default;
      var weeks = s.lifespan_default / weekly;
      var item = {
        slug: s.slug, name: s.name, ai_rank: s.rank, score: s.score, price: s.price, cost: cost,
        monthly: cost * weekly * 4.345, weeks: weeks,
        replace_date: isoAddDays(todayIso, Math.ceil(weeks * 7)),
        role: s.role, life: s.lifespan_default, my_rank: null,
        genrank_url: s.genrank_url, ics: 'calendar/shoe-' + pad(s.rank) + '.ics'
      };
      if (s.price <= budget) inb.push(item);
      else { item.over = s.price - budget; outb.push(item); }
    });
    inb.sort(function (a, b) { return (a.cost - b.cost) || (a.price - b.price) || (a.ai_rank - b.ai_rank); });
    inb.forEach(function (x, i) { x.my_rank = i + 1; });
    outb.sort(function (a, b) { return a.ai_rank - b.ai_rank; });
    var shoeTop = inb[0] || null;
    var fall = null;
    inb.forEach(function (x) { if (!fall || (x.ai_rank - x.my_rank) < (fall.ai_rank - fall.my_rank)) fall = x; });
    if (fall && (fall.ai_rank - fall.my_rank) >= 0) fall = null;
    var shoeSentence, scShoe;
    if (!inb.length) {
      var cheapest = null;
      shoes.forEach(function (s) { if (!cheapest || s.price < cheapest.price) cheapest = s; });
      shoeSentence = cheapest ? ('예산 ' + fmtWon(budget) + ' 안에 드는 러닝화가 없습니다. 가장 싼 러닝화는 ' + cheapest.name + ' ' + fmtWon(cheapest.price) + ' — 예산을 ' + fmtWon(cheapest.price) + ' 이상으로 올려 보세요.') : '러닝화 데이터가 없습니다.';
      scShoe = '예산 ' + fmtWon(budget) + ' 안 러닝화 0개';
    } else {
      shoeSentence = '예산 ' + fmtWon(budget) + ' 안 1km 최저는 ' + shoeTop.name + ' ' + fmtNum(shoeTop.cost) + '원/km (GenRank ' + shoeTop.ai_rank + '위 → 내 ' + shoeTop.my_rank + '위).';
      if (outb.length) {
        var names = outb.slice(0, 3).map(function (x) { return x.name + '(' + fmtWon(x.price) + ')'; }).join('·');
        shoeSentence += ' 예산 초과로 제외: ' + names + '.';
      }
      if (fall) shoeSentence += ' 가장 많이 밀린 신발은 GenRank ' + fall.ai_rank + '위 ' + fall.name + ' → 내 ' + fall.my_rank + '위.';
      scShoe = '예산 ' + fmtWon(budget) + ' 안 1km 최저 ' + shoeTop.name + ' ' + fmtNum(shoeTop.cost) + '원/km · 예산 초과 ' + outb.length + '개';
    }

    return {
      goal_min: goalMin, goal_text: goalText, weekly: weekly, budget: budget,
      only_upcoming: onlyUpcoming, group: group,
      races_total: races.length, races_scanned: rows.length, past_count: pastCount,
      race_ranked: survivors, race_eliminated: eliminated, race_empty: rows.length === 0,
      race_survivors_empty: survivors.length === 0,
      ai_top: aiTop, race_top: top, flip: flip, moved: moved, flip_sentence: flipSentence,
      shoes_in: inb, shoes_out: outb, shoes_empty: inb.length === 0,
      shoe_top: shoeTop, shoe_fall: fall, shoe_sentence: shoeSentence,
      sc_big: scBig, sc_sub: scSub, sc_shoe: scShoe
    };
  }

  /* ---------- v2: 목표 달성 플랜 ---------- */
  function planFor(race, dist, goalMin, weekly) {
    var c = calc(race, dist, goalMin);
    var km = Number(dist.km), margin = c.marginMin, worst = c.worst;
    var gate = false, shave, needPace, basePace, zoneKm;
    if (margin < 0) {
      shave = -margin; needPace = r0(Math.abs(c.paceGap)); basePace = c.cutoffPace; zoneKm = km;
    } else if (worst && worst.marginMin < 0) {
      gate = true; shave = -worst.marginMin; needPace = Math.ceil(c.goalPace - worst.requiredPace); basePace = worst.requiredPace; zoneKm = worst.km;
    } else {
      return { needed: false };
    }
    var bufferRaw = 600 / zoneKm, bufferSec = r0(bufferRaw), totalSec = needPace + bufferSec, safePace = basePace - bufferRaw;
    var targetWeekly = Math.max(weekly, Math.ceil(km * 1.2));
    return {
      needed: true, gate: gate, worst_place: (gate && worst) ? worst.place : null,
      shave_min: shave, need_pace_sec: needPace, buffer_sec: bufferSec, total_pace_sec: totalSec,
      pace_goal_text: fmtHMS(goalMin), pace_cut_text: fmtHMS(dist.cutoff_min),
      goal_pace_text: fmtPace(c.goalPace, false), cut_pace_text: fmtPace(basePace, true), safe_pace_text: fmtPace(safePace, false),
      weekly_now: weekly, weekly_target: targetWeekly, weekly_add: Math.max(0, targetWeekly - weekly),
      summary: 'km당 ' + needPace + '초 단축하면 컷(' + (gate ? '관문' : '결승') + ' ' + fmtPace(basePace, true) + '/km)에 들어오고, 10분 여유까지 두려면 km당 ' + totalSec + '초(' + fmtPace(safePace, false) + '/km) 빨라야 한다. 주간 ' + weekly + 'km → ' + targetWeekly + 'km (+' + Math.max(0, targetWeekly - weekly) + 'km/주).'
    };
  }

  /* ---------- v2: iCalendar ---------- */
  function icsEscape(text) {
    return String(text || '').replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r\n/g, '\\n').replace(/\n/g, '\\n');
  }
  function utf8Bytes(ch) {
    var cp = ch.codePointAt(0);
    if (cp <= 0x7F) return 1;
    if (cp <= 0x7FF) return 2;
    if (cp <= 0xFFFF) return 3;
    return 4;
  }
  function icsFold(line, limit) {
    limit = limit || 75;
    var chars = Array.from(String(line));
    var out = [], cur = '', curB = 0;
    chars.forEach(function (ch) {
      var b = utf8Bytes(ch);
      if (curB + b > limit) { out.push(cur); cur = ' ' + ch; curB = 1 + b; }
      else { cur += ch; curB += b; }
    });
    out.push(cur);
    return out.join('\r\n');
  }
  function buildICS(events, dtstamp, calname) {
    var lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//완주 전 마지막 한 줄//Last Line v2//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:' + icsEscape(calname || '완주 전 마지막 한 줄')];
    (events || []).forEach(function (ev) {
      lines.push('BEGIN:VEVENT', 'UID:' + ev.uid, 'DTSTAMP:' + dtstamp,
        'DTSTART;VALUE=DATE:' + String(ev.date).replace(/-/g, ''), 'DTEND;VALUE=DATE:' + isoAddDays(ev.date, 1).replace(/-/g, ''),
        'SUMMARY:' + icsEscape(ev.summary));
      if (ev.description) lines.push('DESCRIPTION:' + icsEscape(ev.description));
      if (ev.location) lines.push('LOCATION:' + icsEscape(ev.location));
      if (ev.url) lines.push('URL:' + ev.url);
      lines.push('END:VEVENT');
    });
    lines.push('END:VCALENDAR');
    return lines.map(function (l) { return icsFold(l); }).join('\r\n') + '\r\n';
  }
  function icsStampNow() {
    var d = new Date();
    function p(n) { return (n < 10 ? '0' : '') + n; }
    return d.getUTCFullYear() + p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + 'T' + p(d.getUTCHours()) + p(d.getUTCMinutes()) + p(d.getUTCSeconds()) + 'Z';
  }

  /* ---------- v2: 보관함(localStorage 값) 순수 로직 ---------- */
  var VAULT_KEY = 'lastline_v2_vault';
  function vaultEmpty() { return { v: 1, history: [], races: [], shoes: [] }; }
  function vaultParse(raw) {
    var o;
    try { o = JSON.parse(raw || ''); } catch (e) { return vaultEmpty(); }
    if (!o || typeof o !== 'object') return vaultEmpty();
    var v = vaultEmpty();
    if (Array.isArray(o.history)) {
      o.history.forEach(function (x) {
        if (!x || typeof x.t !== 'string' || typeof x.goal !== 'string') return;
        var gm = Number(x.goalMin);
        if (!isFinite(gm) || gm <= 0) gm = parseGoal(x.goal) || 0;
        if (!gm) return;
        v.history.push({ t: x.t, goal: x.goal, goalMin: gm, weekly: Number(x.weekly) || 0, budget: Number(x.budget) || 0, top: typeof x.top === 'string' ? x.top : '', moved: Number(x.moved) || 0 });
      });
      v.history = v.history.slice(-12);
    }
    if (Array.isArray(o.races)) {
      o.races.forEach(function (s) { if (typeof s === 'string' && s && v.races.indexOf(s) < 0) v.races.push(s); });
    }
    if (Array.isArray(o.shoes)) {
      o.shoes.forEach(function (x) {
        if (!x || typeof x.slug !== 'string' || !x.slug) return;
        if (v.shoes.some(function (y) { return y.slug === x.slug; })) return;
        var used = Number(x.usedKm); if (!isFinite(used) || used < 0) used = 0;
        v.shoes.push({ slug: x.slug, usedKm: used });
      });
    }
    return v;
  }
  function vaultSerialize(v) { return JSON.stringify(v); }
  function vaultToggleRace(v, slug) {
    var i = v.races.indexOf(slug);
    if (i >= 0) { v.races.splice(i, 1); return false; }
    v.races.push(slug); return true;
  }
  function vaultToggleShoe(v, slug) {
    var i = -1;
    v.shoes.forEach(function (x, k) { if (x.slug === slug) i = k; });
    if (i >= 0) { v.shoes.splice(i, 1); return false; }
    v.shoes.push({ slug: slug, usedKm: 0 }); return true;
  }
  function vaultSetShoeUsed(v, slug, usedKm) {
    var found = false;
    v.shoes.forEach(function (x) { if (x.slug === slug) { x.usedKm = usedKm; found = true; } });
    if (!found) v.shoes.push({ slug: slug, usedKm: usedKm });
  }
  function vaultAddHistory(v, entry) {
    var last = v.history[v.history.length - 1];
    if (last && last.t === entry.t && last.goal === entry.goal && last.weekly === entry.weekly && last.budget === entry.budget) {
      v.history[v.history.length - 1] = entry;
    } else {
      v.history.push(entry);
    }
    if (v.history.length > 12) v.history = v.history.slice(-12);
    return v;
  }
  function vaultShoeCalc(shoe, usedKm, weekly, todayIso) {
    var life = shoe.lifespan_default;
    var used = Math.max(0, Math.min(life, Number(usedKm) || 0));
    var left = life - used;
    var weeks = left / weekly;
    var replace = isoAddDays(todayIso || localTodayIso(), Math.ceil(weeks * 7));
    return { used: used, left: left, pct: life ? used / life * 100 : 0, weeks: weeks, replace_date: replace, cost: shoe.price / life, monthly: shoe.price / life * weekly * 4.345 };
  }

  root.LastLineCore = {
    GROUP_LABEL: GROUP_LABEL, GROUP_LIMITS: GROUP_LIMITS, DEFAULT_GOAL: DEFAULT_GOAL, LIMITS: LIMITS, VAULT_KEY: VAULT_KEY,
    pad: pad, r0: r0, sgn: sgn, fmtHMS: fmtHMS, fmtPace: fmtPace, fmtKm: fmtKm, fmtNum: fmtNum, fmtWon: fmtWon, fmtSigned: fmtSigned, esc: esc,
    parseIso: parseIso, isoAddDays: isoAddDays, localTodayIso: localTodayIso,
    placeText: placeText, parseGoal: parseGoal, validateGoal: validateGoal, validateNumber: validateNumber,
    verdict: verdict, calc: calc, rerank: rerank, planFor: planFor,
    icsEscape: icsEscape, icsFold: icsFold, buildICS: buildICS, icsStampNow: icsStampNow,
    vaultEmpty: vaultEmpty, vaultParse: vaultParse, vaultSerialize: vaultSerialize,
    vaultToggleRace: vaultToggleRace, vaultToggleShoe: vaultToggleShoe, vaultSetShoeUsed: vaultSetShoeUsed,
    vaultAddHistory: vaultAddHistory, vaultShoeCalc: vaultShoeCalc
  };
})(typeof window !== 'undefined' ? window : globalThis);
