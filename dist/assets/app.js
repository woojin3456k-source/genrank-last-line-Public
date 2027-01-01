/* 완주 전 마지막 한 줄 — 브라우저 계산기. 입력값은 브라우저 밖으로 나가지 않는다. */
(function () {
  'use strict';
  var dataEl = document.getElementById('page-data');
  if (!dataEl) return;
  var D;
  try { D = JSON.parse(dataEl.textContent); } catch (e) { return; }
  var $ = function (id) { return document.getElementById(id); };
  var pad = function (n) { return (n < 10 ? '0' : '') + n; };
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };

  function fmtHMS(min) {
    var neg = min < 0; var total = Math.round(Math.abs(min) * 60);
    var h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), s = total % 60;
    var out = s === 0 ? h + ':' + pad(m) : h + ':' + pad(m) + ':' + pad(s);
    return neg ? '-' + out : out;
  }
  function fmtPace(sec, floor) {
    var s = floor === false ? Math.round(sec) : Math.floor(sec);
    if (s < 0) s = 0;
    return Math.floor(s / 60) + ':' + pad(s % 60);
  }
  function fmtKm(km) {
    if (Math.abs(km - 42.195) < 1e-6) return '42.195';
    if (Math.abs(km - Math.round(km)) < 1e-6) return String(Math.round(km));
    return String(Math.round(km * 10) / 10);
  }
  function placeText(label, km) {
    var k = fmtKm(km);
    return label.indexOf(k) >= 0 ? label : label + ' ' + k + 'km';
  }
  function fmtNum(n) { return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function fmtWon(n) { return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '원'; }
  function fmtSigned(m) { var r = Math.round(m); return (r > 0 ? '+' : r < 0 ? '-' : '') + Math.abs(r) + '분'; }
  function fmtSigned0(m) { var r = Math.round(m); return (r >= 0 ? '+' : '-') + Math.abs(r); }
  function todayDate() { var d = new Date(); return new Date(d.getFullYear(), d.getMonth(), d.getDate()); }
  function fmtDate(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function addDays(d, n) { var x = new Date(d.getTime()); x.setDate(x.getDate() + n); return x; }

  function parseGoal(str) {
    if (!str) return null;
    var s = String(str).trim().replace(/[^0-9:]/g, '');
    if (!s) return null;
    var p = s.split(':');
    if (p.some(function (x) { return x === ''; })) return null;
    var h = 0, m = 0, sec = 0;
    if (p.length === 1) { m = parseInt(p[0], 10); }
    else if (p.length === 2) { h = parseInt(p[0], 10); m = parseInt(p[1], 10); }
    else if (p.length === 3) { h = parseInt(p[0], 10); m = parseInt(p[1], 10); sec = parseInt(p[2], 10); }
    else return null;
    if ([h, m, sec].some(isNaN)) return null;
    if (p.length > 1 && (m > 59 || sec > 59)) return null;
    var total = h * 60 + m + sec / 60;
    if (total <= 0 || total > 60 * 48) return null;
    return total;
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
      var arrive = goalPace * sp.km / 60;
      var m = sp.min - arrive;
      var req = sp.min * 60 / sp.km;
      return { km: sp.km, label: sp.label, place: placeText(sp.label, sp.km), note: sp.note || '', cutoffMin: sp.min, arriveMin: arrive, marginMin: m, requiredPace: req, risk: m < 10 ? 'high' : (m < 20 ? 'mid' : 'ok') };
    });
    var worst = null;
    splits.forEach(function (s) { if (!worst || s.marginMin < worst.marginMin) worst = s; });
    var v = verdict(margin, worst ? worst.marginMin : null);
    var bottleneck = worst ? Math.min(margin, worst.marginMin) : margin;
    var allowed = null, remaining = null;
    if (km > 30) { remaining = km - 30; allowed = (cutoff * 60 - goalPace * 30) / remaining; }
    var name = race.name, dlabel = dist.label, ctext = dist.cutoff_text;
    var goalTxt = fmtHMS(goal), paceTxt = fmtPace(goalPace, false), cpaceTxt = fmtPace(cutoffPace, true);
    var gap = Math.round(Math.abs(paceGap));
    var sentence;
    if (margin < 0) {
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + '보다 목표 ' + goalTxt + '이 ' + fmtHMS(-margin) + ' 느리다 — 컷 페이스 ' + cpaceTxt + '/km보다 km당 ' + gap + '초 이상 빨라야 들어온다.';
      if (worst && worst.risk === 'high') sentence += ' 가장 먼저 걸리는 곳은 ' + worst.place + '(여유 ' + fmtSigned0(worst.marginMin) + '분).';
    } else if (splits.length && worst) {
      var wtxt = worst.marginMin >= 0 ? Math.round(worst.marginMin) + '분 앞선다' : Math.abs(Math.round(worst.marginMin)) + '분 늦는다';
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + ' · 목표 ' + goalTxt + ' → ' + Math.round(margin) + '분 여유. 가장 먼저 걸리는 곳은 ' + worst.place + ' — 목표 페이스로 ' + wtxt + '.';
    } else if (allowed !== null) {
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + ' · 목표 ' + goalTxt + ' → ' + Math.round(margin) + '분 여유. 30km를 ' + paceTxt + '/km로 지나면 남은 ' + fmtKm(remaining) + 'km는 ' + fmtPace(allowed, true) + '/km까지 늘려도 안에 든다.';
    } else {
      sentence = name + ' ' + dlabel + ' 컷 ' + ctext + ' · 목표 ' + goalTxt + ' → ' + Math.round(margin) + '분 여유. 1km ' + paceTxt + '/km면 컷 페이스 ' + cpaceTxt + '/km보다 km당 ' + gap + '초 빠르다.';
    }
    if (!(margin < 0) && v.key === 'tight') {
      sentence += ' 가장 빠듯한 곳의 여유 ' + Math.round(bottleneck) + '분은 급수대 정지 시간도 안 된다 — 컷 페이스보다 km당 ' + (Math.max(gap, 1) + 3) + '초는 앞서 잡아라.';
    }
    return { km: km, cutoffMin: cutoff, goalMin: goal, marginMin: margin, goalPace: goalPace, cutoffPace: cutoffPace, paceGap: paceGap, verdict: v, splits: splits, worst: worst, allowedRemainingPace: allowed, remainingKm: remaining, sentence: sentence, goalText: goalTxt, cutoffText: ctext, label: dlabel };
  }

  function remText(c) {
    if (c.allowedRemainingPace !== null) return '30km 뒤 ' + fmtKm(c.remainingKm) + 'km는 ' + fmtPace(c.allowedRemainingPace, true) + '/km까지';
    if (c.worst) return c.worst.place + ' 여유 ' + fmtSigned(c.worst.marginMin);
    return '1km ' + fmtPace(c.goalPace, true);
  }
  function riskLabel(r) { return r === 'high' ? '위험' : (r === 'mid' ? '주의' : '통과'); }
  function riskClass(r) { return r === 'high' ? 'over' : (r === 'mid' ? 'tight' : 'ok'); }

  /* ================= HOME ================= */
  if (D.page === 'home') {
    var groupSel = $('cut-group'), goalIn = $('cut-goal'), presetsEl = $('cut-presets');
    var tbody = $('cut-tbody'), panel = $('cut-result');
    var GROUP_DEFAULT = { full: 285, half: 135, '10k': 75, '5k': 45, ultra: 660, trail20: 300, trail10: 180 };
    var state = { group: D.default_group, goalMin: D.default_goal, selected: null, weekly: D.weekly_default, sort: 'cost' };

    function groupDef(key) { return D.groups.filter(function (g) { return g.key === key; })[0]; }
    function rowsFor(group, goalMin) {
      var out = [];
      D.races.forEach(function (r) {
        var dist = r.distances.filter(function (d) { return d.group === group; })[0];
        if (!dist) return;
        out.push({ race: r, dist: dist, c: calc(r, dist, goalMin) });
      });
      out.sort(function (a, b) { return b.c.marginMin - a.c.marginMin || a.race.rank - b.race.rank; });
      return out;
    }
    function renderPresets() {
      var g = groupDef(state.group);
      presetsEl.innerHTML = (g ? g.presets : []).map(function (p) {
        return '<button type="button" class="chip' + (Math.round(p.min) === Math.round(state.goalMin) ? ' is-on' : '') + '" data-min="' + p.min + '">' + esc(p.label) + '</button>';
      }).join('');
      presetsEl.querySelectorAll('.chip').forEach(function (b) {
        b.addEventListener('click', function () {
          state.goalMin = Number(b.dataset.min); goalIn.value = fmtHMS(state.goalMin); renderCut(true);
        });
      });
    }
    function renderCut(resetSelection) {
      var rows = rowsFor(state.group, state.goalMin);
      var g = groupDef(state.group);
      $('cut-tbl-goal').textContent = fmtHMS(state.goalMin);
      $('cut-tbl-group').textContent = g ? g.label : state.group;
      $('cut-tbl-count').textContent = rows.length;
      if (resetSelection || !rows.some(function (r) { return r.race.slug === state.selected; })) {
        // 기본 선택: 종목에서 컷오프가 가장 빡빡한 대회(동률이면 GenRank 상위)
        var strict = rows.slice().sort(function (a, b) { return a.dist.cutoff_min - b.dist.cutoff_min || a.race.rank - b.race.rank; })[0];
        state.selected = strict ? strict.race.slug : null;
      }
      tbody.innerHTML = rows.map(function (row) {
        var worstTxt = row.c.worst ? row.c.worst.place + ' · ' + fmtSigned(row.c.worst.marginMin) : '<span class="mut">관문 시각 비공개</span>';
        return '<tr data-slug="' + esc(row.race.slug) + '" data-verdict="' + row.c.verdict.key + '"' + (row.race.slug === state.selected ? ' class="is-sel"' : '') + '>' +
          '<td><a href="race/' + encodeURIComponent(row.race.slug) + '/"><span class="rno">' + pad(row.race.rank) + '</span>' + esc(row.race.name) + '</a></td>' +
          '<td class="num">' + esc(row.dist.cutoff_text) + '</td>' +
          '<td class="num' + (row.c.marginMin < 0 ? ' neg' : '') + '">' + fmtSigned(row.c.marginMin) + '</td>' +
          '<td class="hide-sm">' + worstTxt + '</td>' +
          '<td><span class="vtag v-' + row.c.verdict.key + '">' + row.c.verdict.label + '</span></td></tr>';
      }).join('');
      tbody.querySelectorAll('tr').forEach(function (tr) {
        tr.addEventListener('click', function (ev) {
          if (ev.target && ev.target.tagName === 'A') return;
          state.selected = tr.dataset.slug; renderPanel(rows); renderCut(false);
        });
      });
      renderPanel(rows);
      renderPresets();
    }
    function renderPanel(rows) {
      var row = rows.filter(function (r) { return r.race.slug === state.selected; })[0] || rows[0];
      if (!row) return;
      var c = row.c;
      panel.setAttribute('data-verdict', c.verdict.key);
      $('cut-stamp').textContent = c.verdict.label;
      $('cut-line').textContent = c.sentence;
      $('cut-cutoff').textContent = c.cutoffText;
      $('cut-cpace').textContent = '1km ' + fmtPace(c.cutoffPace, true);
      $('cut-goaltxt').textContent = c.goalText;
      $('cut-gpace').textContent = '1km ' + fmtPace(c.goalPace, true);
      $('cut-margin').textContent = fmtSigned(c.marginMin);
      $('cut-rem').textContent = remText(c);
    }
    goalIn.addEventListener('input', function () {
      var v = parseGoal(goalIn.value);
      if (v === null) {
        panel.setAttribute('data-verdict', 'over');
        $('cut-line').textContent = "목표 기록을 '4:45' 또는 '4:45:00' 형식으로 적어 달라. 10km 55분은 0:55.";
        return;
      }
      state.goalMin = v; renderCut(false);
    });
    groupSel.addEventListener('change', function () {
      state.group = groupSel.value;
      state.goalMin = GROUP_DEFAULT[state.group] || 285;
      goalIn.value = fmtHMS(state.goalMin);
      renderCut(true);
    });
    renderCut(true);

    /* --- cost table --- */
    var weeklyIn = $('cost-weekly'), costTbody = $('cost-tbody'), costLine = $('cost-line');
    function renderCost() {
      var w = Math.max(1, Number(weeklyIn.value) || D.weekly_default);
      var today = todayDate();
      var rows = D.shoes.map(function (s) {
        var cost = s.price / s.lifespan_default;
        var weeks = s.lifespan_default / w;
        return { s: s, cost: cost, weeks: weeks, date: fmtDate(addDays(today, Math.ceil(weeks * 7))) };
      });
      if (state.sort === 'cost') rows.sort(function (a, b) { return a.cost - b.cost || a.s.rank - b.s.rank; });
      else rows.sort(function (a, b) { return a.s.rank - b.s.rank; });
      costTbody.innerHTML = rows.map(function (r) {
        var s = r.s;
        return '<tr data-slug="' + esc(s.slug) + '" data-rank="' + s.rank + '" data-cost="' + r.cost + '">' +
          '<td><a href="shoe/' + encodeURIComponent(s.slug) + '/"><span class="rno">' + pad(s.rank) + '</span>' + esc(s.name) + '<small class="role">' + esc(s.role) + ' · ' + s.lifespan_default + 'km</small></a></td>' +
          '<td class="num">' + fmtWon(s.price) + '</td>' +
          '<td class="num strong">' + fmtNum(r.cost) + '원<small>/km</small></td>' +
          '<td class="num">' + Math.round(r.weeks) + '주<small class="sub">' + r.date + '</small></td></tr>';
      }).join('');
      var byCost = rows.slice().sort(function (a, b) { return a.cost - b.cost; });
      var lo = byCost[0], hi = byCost[byCost.length - 1];
      costLine.innerHTML = '가장 비싼 <em>' + esc(hi.s.name) + '</em>은 ' + fmtWon(hi.s.price) + ' ÷ ' + hi.s.lifespan_default + 'km = <em>1km당 ' + fmtNum(hi.cost) + '원</em>. 가장 싼 <em>' + esc(lo.s.name) + '</em>은 ' + fmtWon(lo.s.price) + ' ÷ ' + lo.s.lifespan_default + 'km = <em>1km당 ' + fmtNum(lo.cost) + '원</em>. ' + (hi.cost / lo.cost).toFixed(1) + '배 차이 — 주 ' + w + 'km면 교체 주기 ' + Math.round(hi.weeks) + '주 vs ' + Math.round(lo.weeks) + '주.';
    }
    weeklyIn.addEventListener('input', renderCost);
    document.querySelectorAll('.seg-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.sort = btn.dataset.sort;
        document.querySelectorAll('.seg-btn').forEach(function (b) { b.classList.toggle('is-on', b === btn); b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); });
        renderCost();
      });
    });
    renderCost();
    return;
  }

  /* ================= RACE ================= */
  if (D.page === 'race') {
    var race = { name: D.name };
    var goalEl = $('goal'), panelR = $('calc-result'), presetsR = $('goal-presets');
    var splitWrap = $('split-wrap'), splitTitle = $('split-title'), splitNote = $('split-note');
    var stateR = { idx: 0, goalMin: D.distances[0].default_goal_min };

    function curDist() { return D.distances[stateR.idx]; }
    function renderTabs() {
      document.querySelectorAll('.dist-btn').forEach(function (b) {
        var on = Number(b.dataset.idx) === stateR.idx;
        b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    }
    function renderPresetsR() {
      var d = curDist(); var c = d.cutoff_min;
      var opts = [['컷-' + 30 + '분', c - 30], ['컷-15분', c - 15], ['컷-5분', c - 5], ['컷 그대로', c], ['컷+10분', c + 10]];
      presetsR.innerHTML = opts.filter(function (o) { return o[1] > 0; }).map(function (o) {
        return '<button type="button" class="chip' + (Math.round(o[1]) === Math.round(stateR.goalMin) ? ' is-on' : '') + '" data-min="' + o[1] + '">' + esc(o[0]) + ' <small>' + fmtHMS(o[1]) + '</small></button>';
      }).join('');
      presetsR.querySelectorAll('.chip').forEach(function (b) {
        b.addEventListener('click', function () { stateR.goalMin = Number(b.dataset.min); goalEl.value = fmtHMS(stateR.goalMin); renderCalcR(); });
      });
    }
    function renderSplits(c, d) {
      splitTitle.textContent = d.label + ' 기준';
      splitNote.textContent = d.splits_note || '구간별 시각표가 공개되면 이 표에 반영한다.';
      if (!c.splits.length) {
        splitWrap.innerHTML = '<div class="empty-block" id="split-empty"><p class="empty-k">구간 관문 시각 비공개</p><p class="empty-b">이 대회는 공식 요강에 지점별 통과 시각표가 글자로 공개돼 있지 않다. 결승 제한시간만으로 판정하고, 30km 지점 이후 허용 페이스를 함께 계산한다.</p></div>';
        return;
      }
      var rows = c.splits.map(function (s) {
        return '<tr data-risk="' + s.risk + '">' +
          '<td>' + esc(s.label) + (s.note ? '<small class="role">' + esc(s.note) + '</small>' : '') + '</td>' +
          '<td class="num">' + fmtKm(s.km) + 'km</td>' +
          '<td class="num">' + fmtHMS(s.cutoffMin) + '</td>' +
          '<td class="num">' + fmtHMS(s.arriveMin) + '</td>' +
          '<td class="num' + (s.marginMin < 0 ? ' neg' : '') + '">' + fmtSigned(s.marginMin) + '</td>' +
          '<td class="num hide-sm">' + fmtPace(s.requiredPace, true) + '/km</td>' +
          '<td><span class="vtag v-' + riskClass(s.risk) + '">' + riskLabel(s.risk) + '</span></td></tr>';
      }).join('');
      splitWrap.innerHTML = '<table class="tbl tbl-splits" id="split-table"><thead><tr><th>지점</th><th class="num">거리</th><th class="num">관문(누적)</th><th class="num">목표 페이스 도착</th><th class="num">여유</th><th class="num hide-sm">필요 평균</th><th>판정</th></tr></thead><tbody>' + rows + '</tbody></table>';
    }
    function renderCalcR() {
      var d = curDist(); var c = calc(race, d, stateR.goalMin);
      panelR.setAttribute('data-verdict', c.verdict.key);
      $('r-stamp').textContent = c.verdict.label;
      $('r-line').textContent = c.sentence;
      $('r-cutoff').textContent = c.cutoffText;
      $('r-cpace').textContent = '1km ' + fmtPace(c.cutoffPace, true);
      $('r-goal').textContent = c.goalText;
      $('r-gpace').textContent = '1km ' + fmtPace(c.goalPace, true);
      $('r-margin').textContent = fmtSigned(c.marginMin);
      $('r-rem').textContent = remText(c);
      var basis = $('basis');
      if (basis) basis.textContent = '기준: ' + d.basis_text + (d.eligibility ? ' · ' + d.eligibility : '');
      renderSplits(c, d);
      renderPresetsR();
    }
    document.querySelectorAll('.dist-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        stateR.idx = Number(b.dataset.idx);
        stateR.goalMin = curDist().default_goal_min;
        goalEl.value = fmtHMS(stateR.goalMin);
        renderTabs(); renderCalcR();
      });
    });
    goalEl.addEventListener('input', function () {
      var v = parseGoal(goalEl.value);
      if (v === null) {
        panelR.setAttribute('data-verdict', 'over');
        $('r-line').textContent = "목표 기록을 '4:45' 또는 '4:45:00' 형식으로 적어 달라.";
        return;
      }
      stateR.goalMin = v; renderCalcR();
    });
    renderTabs(); renderCalcR();
    return;
  }

  /* ================= SHOE ================= */
  if (D.page === 'shoe') {
    var wIn = $('in-weekly'), pIn = $('in-price'), lIn = $('in-life'), uIn = $('in-used');
    function renderShoe() {
      var weekly = Math.max(1, Number(wIn.value) || D.weekly_default);
      var price = Math.max(0, Number(pIn.value) || D.price);
      var life = Math.max(1, Number(lIn.value) || D.lifespan_default);
      var used = Math.max(0, Math.min(life, Number(uIn.value) || 0));
      var cost = price / life;
      var left = life - used;
      var weeks = left / weekly;
      var today = todayDate();
      $('out-life').textContent = life + ' km';
      $('s-cost').innerHTML = Math.round(cost).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '원<small>/km</small>';
      $('s-date').textContent = fmtDate(addDays(today, Math.ceil(weeks * 7)));
      $('s-weeks').textContent = '주 ' + weekly + 'km면 약 ' + Math.round(weeks) + '주 뒤';
      var month = cost * weekly * 4.345;
      $('s-month').textContent = Math.round(month).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '원';
      $('s-month-note').textContent = '주 ' + weekly + 'km · 월 4.345주';
      $('s-left').textContent = left + 'km';
      $('s-left-note').textContent = used === 0 ? '아직 신지 않았다' : '이미 ' + used + 'km · ' + Math.round(used / life * 100) + '% 소진';
    }
    [wIn, pIn, lIn, uIn].forEach(function (el) { el.addEventListener('input', renderShoe); });
    renderShoe();
    return;
  }
})();
