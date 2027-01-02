/* 완주 전 마지막 한 줄 — v2 브라우저 계산기·보관함. 입력값은 브라우저 밖으로 나가지 않는다. */
(function () {
  'use strict';
  var C = window.LastLineCore;
  var dataEl = document.getElementById('page-data');
  function dataError() { var el = document.getElementById('data-error'); if (el) el.hidden = false; }
  if (!dataEl || !C) { dataError(); return; }
  var D;
  try { D = JSON.parse(dataEl.textContent); } catch (e) { dataError(); return; }

  var $ = function (id) { return document.getElementById(id); };
  var esc = C.esc, pad = C.pad, r0 = C.r0, sgn = C.sgn, fmtHMS = C.fmtHMS, fmtPace = C.fmtPace, fmtKm = C.fmtKm, fmtNum = C.fmtNum, fmtWon = C.fmtWon, fmtSigned = C.fmtSigned;
  var BASE = D.base || './';

  /* GenRank 원본 페이지 링크 (표·카드 옆에 붙는 직접 출처 링크) */
  function genrankLinks(items) {
    return items.filter(function (x) { return x && x.name && x.url; }).map(function (x) {
      return '<a href="' + esc(x.url) + '" target="_blank" rel="noopener">GenRank ' + esc(x.name) + ' 원본 페이지 →</a>';
    }).join(' · ');
  }

  /* ---------- 데이터 스냅샷 로딩(스켈레톤)·느린 응답 안내·재시도 배지 ---------- */
  (function snapshotCheck() {
    if (!window.fetch) return;
    var sc = document.querySelector('script[src$="assets/app.js"]');
    var src = sc ? (sc.getAttribute('src') || '') : '';
    var base = src.replace(/assets\/app\.js.*$/, '');
    var SLOW_MS = 2000;
    var loadingEl = $('snap-loading'), slowEl = $('snap-slow'), retrySlow = $('snap-retry'), bannerEl = $('data-banner'), mainEl = $('main');
    var slowTimer = null;

    function setBusy(on) { if (mainEl) mainEl.setAttribute('aria-busy', on ? 'true' : 'false'); }
    function showBanner(msg, withRetry) {
      if (!bannerEl) return;
      bannerEl.textContent = '';
      var span = document.createElement('span');
      span.textContent = msg;
      bannerEl.appendChild(span);
      if (withRetry) {
        var btn = document.createElement('button');
        btn.type = 'button'; btn.className = 'btn btn-ghost btn-xs'; btn.id = 'data-retry'; btn.textContent = '다시 시도';
        btn.addEventListener('click', load);
        bannerEl.appendChild(btn);
      }
      bannerEl.hidden = false;
    }
    function hideBanner() { if (bannerEl) { bannerEl.hidden = true; bannerEl.textContent = ''; } }
    function load() {
      hideBanner();
      if (slowEl) slowEl.hidden = true;
      if (loadingEl) loadingEl.hidden = false;
      setBusy(true);
      clearTimeout(slowTimer);
      slowTimer = setTimeout(function () { if (loadingEl && !loadingEl.hidden && slowEl) slowEl.hidden = false; }, SLOW_MS);
      fetch(base + 'data/genrank-snapshot.json', { cache: 'no-store' }).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      }).then(function (s) {
        clearTimeout(slowTimer);
        if (loadingEl) loadingEl.hidden = true;
        if (slowEl) slowEl.hidden = true;
        setBusy(false);
        var ew = s && s.edition && s.edition.week_start, cur = D.edition && D.edition.week_start;
        if (ew && cur && ew > cur) showBanner('새 에디션(' + ew + ')이 있습니다. 새로고침하면 최신 주 순위로 다시 계산합니다.', false);
      }).catch(function () {
        clearTimeout(slowTimer);
        if (loadingEl) loadingEl.hidden = true;
        if (slowEl) slowEl.hidden = true;
        setBusy(false);
        var ed = D.edition ? (D.edition.week_start + ' · v' + D.edition.methodology_version) : '';
        showBanner('데이터 스냅샷 파일을 불러오지 못했습니다. 화면은 내장 스냅샷(' + ed + ')으로 계산합니다. [다시 시도]를 눌러 다시 불러와 보세요.', true);
      });
    }
    if (retrySlow) retrySlow.addEventListener('click', load);
    load();
  })();

  /* ---------- 오류 배너 공통 ---------- */
  function showErr(el, msg, restoreLabel, onRestore, inputEl) {
    if (!el) return;
    el.innerHTML = '<span>' + esc(msg) + '</span> <button type="button" class="btn btn-ghost btn-xs" data-restore-btn>' + esc(restoreLabel) + '</button>';
    el.hidden = false;
    var btn = el.querySelector('[data-restore-btn]');
    if (btn) btn.addEventListener('click', function () { clearErr(el, inputEl); onRestore(); if (inputEl) inputEl.focus(); });
    if (inputEl) inputEl.setAttribute('aria-invalid', 'true');
  }
  function clearErr(el, inputEl) { if (el) { el.hidden = true; el.innerHTML = ''; } if (inputEl) inputEl.removeAttribute('aria-invalid'); }

  /* ---------- 보관함 저장소 ---------- */
  var storageOk = true;
  try { var tk = '__lastline_test__'; window.localStorage.setItem(tk, '1'); window.localStorage.removeItem(tk); } catch (e) { storageOk = false; }
  var memRaw = null;
  function readVaultRaw() { if (storageOk) { try { return window.localStorage.getItem(C.VAULT_KEY); } catch (e) { storageOk = false; } } return memRaw; }
  function writeVaultRaw(raw) { memRaw = raw; if (storageOk) { try { window.localStorage.setItem(C.VAULT_KEY, raw); } catch (e) { storageOk = false; } } }
  var vault = C.vaultParse(readVaultRaw());
  function persist() { writeVaultRaw(C.vaultSerialize(vault)); }
  function setArchiveStatus(msg) { var el = $('arch-status'); if (el) el.textContent = msg; }

  function syncBookButtons() {
    document.querySelectorAll('[data-book-race]').forEach(function (b) {
      var on = vault.races.indexOf(b.dataset.bookRace) >= 0;
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.classList.toggle('is-on', on);
      b.setAttribute('title', on ? '보관함에서 빼기' : '보관함에 넣기');
      if (b.classList.contains('bkm-btn')) b.textContent = on ? '★ 보관됨 (빼기)' : '☆ 보관함에 넣기';
      else if (b.classList.contains('bkm')) b.textContent = on ? '★' : '☆';
    });
    document.querySelectorAll('[data-book-shoe]').forEach(function (b) {
      var on = vault.shoes.some(function (x) { return x.slug === b.dataset.bookShoe; });
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.classList.toggle('is-on', on);
      b.setAttribute('title', on ? '보관함에서 빼기' : '보관함에 넣기');
      if (b.classList.contains('bkm-btn')) b.textContent = on ? '★ 보관됨 (빼기)' : '☆ 보관함에 넣기';
      else if (b.classList.contains('bkm')) b.textContent = on ? '★' : '☆';
    });
  }

  function downloadICS(filename, text) {
    try {
      var blob = new Blob([text], { type: 'text/calendar;charset=utf-8' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url; a.download = filename; a.style.display = 'none';
      document.body.appendChild(a); a.click();
      setTimeout(function () { try { URL.revokeObjectURL(url); a.parentNode.removeChild(a); } catch (e) {} }, 600);
      return true;
    } catch (e) { return false; }
  }

  function copyText(text, statusEl, okMsg) {
    function done(ok) {
      if (!statusEl) return;
      statusEl.textContent = ok ? okMsg : ('복사가 막혔습니다. 아래 주소를 직접 복사하세요: ' + text);
    }
    function fallback() {
      try {
        var ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        var ok = document.execCommand && document.execCommand('copy');
        ta.parentNode.removeChild(ta); done(!!ok);
      } catch (e) { done(false); }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }).catch(fallback);
    } else fallback();
  }

  /* ================= HOME ================= */
  if (D.page === 'home') {
    var rr = { goalMin: (D.rerank_default && D.rerank_default.goal) || 310, weekly: (D.rerank_default && D.rerank_default.weekly) || 30, budget: (D.rerank_default && D.rerank_default.budget) || 250000, onlyUpcoming: true };
    var resRR = null;

    /* ---- 공유 링크 해시 ---- */
    function rrHash() {
      return '#goal=' + fmtHMS(rr.goalMin) + '&weekly=' + rr.weekly + '&budget=' + rr.budget + (rr.onlyUpcoming ? '' : '&past=1');
    }
    function rrUrl() { return location.href.split('#')[0] + rrHash(); }
    function updateHash() { try { history.replaceState(null, '', rrHash()); } catch (e) {} }
    function applyHash() {
      var h = location.hash.replace(/^#/, '');
      if (h.indexOf('=') < 0) return;
      var p = {};
      h.split('&').forEach(function (kv) { var i = kv.indexOf('='); if (i > 0) p[kv.slice(0, i)] = decodeURIComponent(kv.slice(i + 1).replace(/\+/g, ' ')); });
      if (p.goal) { var g = C.validateGoal(p.goal, 'full'); if (g.ok) { rr.goalMin = g.min; $('rr-goal').value = fmtHMS(g.min); } }
      if (p.weekly) { var w = C.validateNumber(p.weekly, { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: 30 }); if (w.ok) { rr.weekly = w.value; $('rr-weekly').value = w.value; $('cost-weekly').value = w.value; } }
      if (p.budget) { var b = C.validateNumber(p.budget, { label: '러닝화 예산', unit: ' 원', min: 50000, max: 1000000, def: 250000 }); if (b.ok) { rr.budget = b.value; $('rr-budget').value = b.value; } }
      if (p.past === '1') { rr.onlyUpcoming = false; setPastSeg(false); }
    }
    function setPastSeg(upcoming) {
      document.querySelectorAll('[data-rr-past]').forEach(function (b) {
        var on = (b.dataset.rrPast === '0') === upcoming;
        b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    }

    /* ---- 재정렬 표 행 ---- */
    function raceRowHtml(r) {
      var ranked = r.my_rank !== null && r.my_rank !== undefined;
      var cls = ranked ? (r.my_rank === 1 ? ' class="is-top"' : '') : ' class="is-out"';
      var vk = r.reason ? 'over' : r.verdict_key;
      var myCell = ranked ? '<strong class="my-rank">#' + pad(r.my_rank) + '</strong><small class="sub">내 조건</small>' : '<span class="vtag v-over">탈락</span>';
      var role = esc(r.date_text || '') + (ranked ? (' · 여유 ' + sgn(r.margin) + '분' + (r.worst_place ? ' · 가장 먼저 ' + esc(r.worst_place) : '')) : (' · 컷 ' + esc(r.cutoff_text) + (r.reason === 'gate' ? ' · ' + esc(r.worst_place || '') + ' 관문 ' + sgn(r.worst_margin) + '분' : '')));
      var vlabel = r.reason ? (r.reason === 'gate' ? '관문 걸림' : '컷 초과') : r.verdict_label;
      var marginCls = r.margin < 0 ? ' neg' : '';
      return '<tr data-slug="' + esc(r.slug) + '" data-verdict="' + vk + '"' + cls + '>' +
        '<td class="num"><span class="ai-rank">#' + pad(r.ai_rank) + '</span><small class="sub">GenRank</small></td>' +
        '<td class="num">' + myCell + '</td>' +
        '<td><a href="race/' + esc(r.slug) + '/">' + esc(r.name) + '</a><small class="role">' + role + '</small></td>' +
        '<td class="num">' + esc(r.cutoff_text) + '</td>' +
        '<td class="num' + marginCls + '">' + sgn(r.margin) + '분</td>' +
        '<td><span class="vtag v-' + vk + '">' + esc(vlabel) + '</span></td>' +
        '<td class="nowrap"><a class="gref" href="' + esc(r.genrank_url) + '" target="_blank" rel="noopener" aria-label="' + esc(r.name) + ' GenRank 원본 페이지">GenRank 원본 →</a> <a href="' + BASE + r.ics + '" download>.ics</a> <button type="button" class="bkm" data-book-race="' + esc(r.slug) + '" aria-pressed="false" aria-label="' + esc(r.name) + ' 보관함에 넣기" title="보관함에 넣기">☆</button></td>' +
        '</tr>';
    }
    function shoeRowHtml(r) {
      var cls = r.my_rank === 1 ? ' class="is-top"' : '';
      return '<tr data-slug="' + esc(r.slug) + '" data-verdict="ok"' + cls + '>' +
        '<td class="num"><span class="ai-rank">#' + pad(r.ai_rank) + '</span><small class="sub">GenRank</small></td>' +
        '<td class="num"><strong class="my-rank">#' + pad(r.my_rank) + '</strong><small class="sub">내 조건</small></td>' +
        '<td><a href="shoe/' + esc(r.slug) + '/">' + esc(r.name) + '</a><small class="role">' + esc(r.role) + ' · 수명 ' + r.life + 'km 가정</small></td>' +
        '<td class="num">' + fmtWon(r.price) + '</td>' +
        '<td class="num strong">' + fmtNum(r.cost) + '원<small>/km</small></td>' +
        '<td class="num">' + fmtNum(r.monthly) + '원</td>' +
        '<td class="num hide-sm">' + Math.round(r.weeks) + '주<small class="sub">' + r.replace_date + '</small></td>' +
        '<td class="nowrap"><a class="gref" href="' + esc(r.genrank_url) + '" target="_blank" rel="noopener" aria-label="' + esc(r.name) + ' GenRank 원본 페이지">GenRank 원본 →</a> <a href="' + BASE + r.ics + '" download>.ics</a> <button type="button" class="bkm" data-book-shoe="' + esc(r.slug) + '" aria-pressed="false" aria-label="' + esc(r.name) + ' 보관함에 넣기" title="보관함에 넣기">☆</button></td>' +
        '</tr>';
    }

    function renderRR() {
      var res = C.rerank(D.races, D.shoes, { goalMin: rr.goalMin, weekly: rr.weekly, budget: rr.budget, onlyUpcoming: rr.onlyUpcoming, todayIso: C.localTodayIso(), group: 'full' });
      resRR = res;
      var panel = $('rr-result');
      var stateWord = res.race_survivors_empty ? '전원 탈락' : (res.flip ? '반전 1위' : '순위 유지');
      panel.setAttribute('data-verdict', res.flip ? 'over' : 'ok');
      $('rr-stamp').textContent = stateWord;
      $('rr-flip').textContent = res.flip_sentence;
      var aiTop = res.ai_top, top = res.race_top;
      $('rr-ai-top').textContent = aiTop ? aiTop.name : '—';
      $('rr-ai-top-sub').textContent = aiTop ? ('GenRank #' + pad(aiTop.ai_rank) + ' · ' + sgn(aiTop.margin) + '분 ' + (aiTop.reason ? '탈락' : '통과')) : '—';
      $('rr-top').textContent = top ? top.name : '없음';
      $('rr-top-sub').textContent = top ? ('GenRank #' + pad(top.ai_rank) + ' → 내 #' + pad(top.my_rank) + ' · 여유 ' + sgn(top.margin) + '분') : '컷 안에 드는 대회가 없습니다';
      $('rr-flips').textContent = res.moved;
      $('rr-flip-sub').textContent = '탈락 ' + res.race_eliminated.length + '개 + 순위 이동';

      /* 첫 화면(히어로) 실시간 판정 + 현재 조건 요약 */
      var hv = $('hero-verdict');
      if (hv) hv.setAttribute('data-verdict', res.race_survivors_empty ? 'over' : (res.flip ? 'over' : 'ok'));
      var hStamp = $('hero-stamp'); if (hStamp) hStamp.textContent = stateWord;
      var hFlip = $('hero-flip'); if (hFlip) hFlip.textContent = res.flip_sentence;
      var hMini = $('hero-mini');
      if (hMini) {
        var mini = '';
        if (aiTop) mini = 'AI 1위 ' + aiTop.name + ' ' + sgn(aiTop.margin) + '분 ' + (aiTop.reason ? '탈락' : '통과');
        if (top) mini += (mini ? ' ' : '') + '→ 내 조건 1위 ' + top.name + ' (여유 ' + sgn(top.margin) + '분)';
        else if (aiTop) mini += ' → 컷 안에 드는 대회 없음';
        hMini.textContent = mini + ' · 바뀐 순위 ' + res.moved + '개';
      }
      var rrCur = $('rr-current');
      if (rrCur) rrCur.textContent = '목표 ' + fmtHMS(rr.goalMin) + ' · 주간 ' + rr.weekly + 'km · 예산 ' + fmtWon(rr.budget);

      /* 판정 옆 GenRank 원본 페이지 직접 링크 */
      var pair = [];
      if (aiTop) pair.push({ name: aiTop.name, url: aiTop.genrank_url });
      if (top) pair.push({ name: top.name, url: top.genrank_url });
      var hSrc = $('hero-src'); if (hSrc) hSrc.innerHTML = genrankLinks(pair);
      var rSrc = $('rr-src');
      if (rSrc) { var p2 = pair.slice(); if (res.shoe_top) p2.push({ name: res.shoe_top.name, url: res.shoe_top.genrank_url }); rSrc.innerHTML = genrankLinks(p2); }

      var tbody = $('rr-race-tbody'), table = $('rr-race-table'), empty = $('rr-race-empty');
      tbody.innerHTML = res.race_ranked.map(raceRowHtml).join('') + res.race_eliminated.map(raceRowHtml).join('');
      if (res.race_survivors_empty) {
        table.hidden = true; empty.hidden = false;
        $('rr-race-empty-k').textContent = res.race_empty ? '조건에 맞는 대회가 없습니다' : '컷 안에 드는 대회가 없습니다';
        $('rr-race-empty-b').textContent = res.race_empty ? '예정 대회가 없습니다. [2026년 지난 대회 포함]을 눌러 보세요.' : res.flip_sentence;
      } else { table.hidden = false; empty.hidden = true; }

      var st = $('rr-shoe-table'), se = $('rr-shoe-empty');
      $('rr-shoe-tbody').innerHTML = res.shoes_in.map(shoeRowHtml).join('');
      if (res.shoes_empty) {
        st.hidden = true; se.hidden = false;
        $('rr-shoe-empty-k').textContent = '예산 안에 드는 러닝화가 없습니다';
        $('rr-shoe-empty-b').textContent = res.shoe_sentence;
      } else { st.hidden = false; se.hidden = true; }
      $('rr-shoe-out').innerHTML = res.shoes_out.map(function (r) {
        return '<span class="elim-item">예산 초과 제외 · <strong>' + esc(r.name) + '</strong> ' + fmtWon(r.price) + ' (' + fmtWon(r.over) + ' 초과) · <a href="' + esc(r.genrank_url) + '" target="_blank" rel="noopener">GenRank 원본 #' + pad(r.ai_rank) + ' →</a></span>';
      }).join('');

      $('sc-big').textContent = res.sc_big;
      $('sc-sub').textContent = res.sc_sub;
      $('sc-goal').textContent = res.goal_text;
      $('sc-weekly').textContent = res.weekly + ' km';
      $('sc-budget').textContent = fmtWon(res.budget);
      $('sc-moved').textContent = res.moved + '개';
      $('sc-shoe').textContent = res.shoe_sentence;
      $('rr-race-sub').textContent = '풀 42.195km · ' + (rr.onlyUpcoming ? '예정 대회만' : '2026년 지난 대회 포함') + ' · 안전 등급 → GenRank 순위';
      document.querySelectorAll('#rr-presets .chip').forEach(function (b) { var on = Number(b.dataset.min) === r0(rr.goalMin); b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      syncBookButtons();
      updateHash();
      return res;
    }

    function rrCopyText(res) {
      var lines = [
        '내 기록으로 다시 짠 AI 순위 — 목표 ' + res.goal_text + ' · 주간 ' + res.weekly + 'km · 예산 ' + fmtWon(res.budget),
        res.flip_sentence,
        '러닝화: ' + res.shoe_sentence,
        '출처: GenRank.com · ' + (D.edition ? D.edition.week_start + ' · 방법론 v' + D.edition.methodology_version : ''),
        rrUrl()
      ];
      return lines.join('\n');
    }

    /* ---- 재정렬 입력 ---- */
    var rrGoalIn = $('rr-goal'), rrWeeklyIn = $('rr-weekly'), rrBudgetIn = $('rr-budget'), rrErr = $('rr-error');
    function setWeekly(v) {
      rr.weekly = v; rrWeeklyIn.value = v;
      var cw = $('cost-weekly'); if (cw) cw.value = v;
    }
    function logHistory(auto) {
      if (!resRR) return;
      var entry = { t: C.localTodayIso(), goal: fmtHMS(rr.goalMin), goalMin: rr.goalMin, weekly: rr.weekly, budget: rr.budget, top: resRR.race_top ? resRR.race_top.name : '', moved: resRR.moved };
      C.vaultAddHistory(vault, entry); persist(); setTimeout(renderArchive, 0);
      setArchiveStatus((auto ? '목표 기록 변화를 보관함에 기록했습니다: ' : '목표 기록을 보관함에 저장했습니다: ') + entry.t + ' · ' + entry.goal + ' · 주 ' + entry.weekly + 'km · 예산 ' + fmtWon(entry.budget));
    }
    rrGoalIn.addEventListener('input', function () {
      var v = C.validateGoal(rrGoalIn.value, 'full');
      if (!v.ok) {
        showErr(rrErr, v.msg, '기본값 ' + fmtHMS(C.DEFAULT_GOAL.full) + '으로 복원', function () { rr.goalMin = C.DEFAULT_GOAL.full; rrGoalIn.value = fmtHMS(rr.goalMin); renderRR(); }, rrGoalIn);
        return;
      }
      clearErr(rrErr, rrGoalIn);
      rr.goalMin = v.min; renderRR();
    });
    rrGoalIn.addEventListener('change', function () {
      var v = C.validateGoal(rrGoalIn.value, 'full');
      if (!v.ok) return;
      if (v.min !== rr.goalMin) { rr.goalMin = v.min; renderRR(); }
      var last = vault.history[vault.history.length - 1];
      if (!last || last.goal !== fmtHMS(rr.goalMin) || last.weekly !== rr.weekly || last.budget !== rr.budget) logHistory(true);
    });
    rrWeeklyIn.addEventListener('input', function () {
      var v = C.validateNumber(rrWeeklyIn.value, { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: 30 });
      if (!v.ok) { showErr(rrErr, v.msg, '기본값 30 km로 복원', function () { setWeekly(30); renderRR(); renderCost(); renderArchive(); }, rrWeeklyIn); return; }
      clearErr(rrErr, rrWeeklyIn); setWeekly(v.value); renderRR(); renderCost(); renderArchive();
    });
    rrBudgetIn.addEventListener('input', function () {
      var v = C.validateNumber(rrBudgetIn.value, { label: '러닝화 예산', unit: ' 원', min: 50000, max: 1000000, def: 250000 });
      if (!v.ok) { showErr(rrErr, v.msg, '기본값 250,000원으로 복원', function () { rr.budget = 250000; rrBudgetIn.value = 250000; renderRR(); }, rrBudgetIn); return; }
      clearErr(rrErr, rrBudgetIn); rr.budget = v.value; renderRR();
    });
    document.querySelectorAll('#rr-presets .chip').forEach(function (b) {
      b.addEventListener('click', function () { rr.goalMin = Number(b.dataset.min); rrGoalIn.value = fmtHMS(rr.goalMin); clearErr(rrErr, rrGoalIn); renderRR(); });
    });
    document.querySelectorAll('[data-rr-past]').forEach(function (b) {
      b.addEventListener('click', function () { rr.onlyUpcoming = b.dataset.rrPast === '0'; setPastSeg(rr.onlyUpcoming); renderRR(); });
    });
    var rrRaceReset = $('rr-race-reset'); if (rrRaceReset) rrRaceReset.addEventListener('click', function () { rr.goalMin = 310; rrGoalIn.value = '5:10'; clearErr(rrErr, rrGoalIn); renderRR(); rrGoalIn.focus(); });
    var rrShoeReset = $('rr-shoe-reset'); if (rrShoeReset) rrShoeReset.addEventListener('click', function () { rr.budget = 250000; rrBudgetIn.value = 250000; clearErr(rrErr, rrBudgetIn); renderRR(); rrBudgetIn.focus(); });
    $('rr-copy').addEventListener('click', function () { var st = $('rr-copy-status'); updateHash(); copyText(rrUrl(), st, '공유 링크를 복사했습니다: ' + rrHash()); });
    $('rr-copy-text').addEventListener('click', function () { var st = $('rr-copy-status'); copyText(rrCopyText(resRR), st, '요약 문구를 복사했습니다.'); });
    $('rr-save-goal').addEventListener('click', function () { logHistory(false); });

    /* ================= HOME · 컷오프 ================= */
    var groupSel = $('cut-group'), goalIn = $('cut-goal'), presetsEl = $('cut-presets');
    var tbody = $('cut-tbody'), panel = $('cut-result'), cutTable = $('cut-table'), cutEmpty = $('cut-empty');
    var cutErr = $('cut-error'), cutSearch = $('cut-search');
    var GROUP_DEFAULT = C.DEFAULT_GOAL;
    var state = { group: D.default_group, goalMin: D.default_goal, selected: null, weekly: rr.weekly, query: '', filter: 'all' };
    var cutPlanOpen = false;

    function groupDef(key) { return D.groups.filter(function (g) { return g.key === key; })[0]; }
    function rowsFor(group, goalMin) {
      var out = [];
      D.races.forEach(function (r) {
        var dist = r.distances.filter(function (d) { return d.group === group; })[0];
        if (!dist) return;
        out.push({ race: r, dist: dist, c: C.calc(r, dist, goalMin) });
      });
      out.sort(function (a, b) { return (b.c.marginMin - a.c.marginMin) || (a.race.rank - b.race.rank); });
      return out;
    }
    function renderPresets() {
      var g = groupDef(state.group);
      presetsEl.innerHTML = (g ? g.presets : []).map(function (p) {
        return '<button type="button" class="chip' + (r0(p.min) === r0(state.goalMin) ? ' is-on' : '') + '" data-min="' + p.min + '">' + esc(p.label) + '</button>';
      }).join('');
      presetsEl.querySelectorAll('.chip').forEach(function (b) {
        b.addEventListener('click', function () { state.goalMin = Number(b.dataset.min); goalIn.value = fmtHMS(state.goalMin); clearErr(cutErr, goalIn); renderCut(false); });
      });
    }
    function cutRowHtml(row) {
      var worstTxt = row.c.worst ? esc(row.c.worst.place) + ' · ' + fmtSigned(row.c.worst.marginMin) : '<span class="mut">관문 시각 비공개</span>';
      return '<tr data-slug="' + esc(row.race.slug) + '" data-verdict="' + row.c.verdict.key + '"' + (row.race.slug === state.selected ? ' class="is-sel"' : '') + ' tabindex="0">' +
        '<td><a href="race/' + esc(row.race.slug) + '/"><span class="rno">' + pad(row.race.rank) + '</span>' + esc(row.race.name) + '</a></td>' +
        '<td class="num">' + esc(row.dist.cutoff_text) + '</td>' +
        '<td class="num' + (row.c.marginMin < 0 ? ' neg' : '') + '">' + fmtSigned(row.c.marginMin) + '</td>' +
        '<td class="hide-sm">' + worstTxt + '</td>' +
        '<td><span class="vtag v-' + row.c.verdict.key + '">' + esc(row.c.verdict.label) + '</span></td>' +
        '<td class="nowrap"><a class="gref" href="' + esc(row.race.genrank_url) + '" target="_blank" rel="noopener" aria-label="' + esc(row.race.name) + ' GenRank 원본 페이지">GenRank 원본 →</a> <a href="' + BASE + row.race.ics + '" download>.ics</a> <button type="button" class="bkm" data-book-race="' + esc(row.race.slug) + '" aria-pressed="false" aria-label="' + esc(row.race.name) + ' 보관함에 넣기" title="보관함에 넣기">☆</button></td></tr>';
    }
    function matchCut(row) {
      if (state.filter === 'pass' && row.c.verdict.key === 'over') return false;
      if (state.filter === 'over' && row.c.verdict.key !== 'over') return false;
      if (state.query) {
        var q = state.query.toLowerCase();
        return row.race.name.toLowerCase().indexOf(q) >= 0 || String(row.race.slug).toLowerCase().indexOf(q) >= 0;
      }
      return true;
    }
    function renderCut(resetSelection) {
      var rows = rowsFor(state.group, state.goalMin);
      var g = groupDef(state.group);
      $('cut-tbl-goal').textContent = fmtHMS(state.goalMin);
      $('cut-tbl-group').textContent = g ? g.label : state.group;
      if (resetSelection || !rows.some(function (r) { return r.race.slug === state.selected; })) {
        var strict = rows.slice().sort(function (a, b) { return (a.dist.cutoff_min - b.dist.cutoff_min) || (a.race.rank - b.race.rank); })[0];
        state.selected = strict ? strict.race.slug : null;
      }
      var filtered = rows.filter(matchCut);
      $('cut-tbl-count').textContent = filtered.length;
      tbody.innerHTML = filtered.map(cutRowHtml).join('');
      if (!filtered.length) {
        cutTable.hidden = true; cutEmpty.hidden = false;
        if (!rows.length) {
          $('cut-empty-k').textContent = '이 종목에 등록된 대회가 없습니다';
          $('cut-empty-b').textContent = (g ? g.label : state.group) + ' 종목에는 컷오프를 확인한 대회가 아직 없습니다. [풀 42.195km로 되돌리기]를 누르면 대회 목록이 다시 보입니다.';
          $('cut-empty-reset').textContent = '풀 42.195km로 되돌리기';
        } else {
          var fl = state.filter === 'pass' ? '통과 가능' : (state.filter === 'over' ? '컷 초과만' : '전체');
          $('cut-empty-k').textContent = '조건에 맞는 대회가 0개입니다';
          $('cut-empty-b').textContent = (state.query ? '‘' + state.query + '’ 검색' : '검색어 없음') + ' + ‘' + fl + '’ 필터 결과가 없습니다. 검색어를 지우거나 [필터 초기화]를 누르면 ' + rows.length + '개 대회가 다시 보입니다.';
          $('cut-empty-reset').textContent = '필터 초기화';
        }
      } else { cutTable.hidden = false; cutEmpty.hidden = true; }
      tbody.querySelectorAll('tr').forEach(function (tr) {
        function pick(ev) {
          if (ev.target && ev.target.closest && ev.target.closest('a,button')) return;
          state.selected = tr.dataset.slug; renderPanel(rows); renderCut(false);
        }
        tr.addEventListener('click', pick);
        tr.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); if (ev.target === tr) pick(ev); } });
      });
      renderPanel(rows);
      renderPresets();
      syncBookButtons();
    }
    function renderPanel(rows) {
      var row = rows.filter(function (r) { return r.race.slug === state.selected; })[0] || rows[0];
      if (!row) return;
      var c = row.c, race = row.race;
      panel.setAttribute('data-verdict', c.verdict.key);
      $('cut-stamp').textContent = c.verdict.label;
      $('cut-line').textContent = c.sentence;
      $('cut-cutoff').textContent = c.cutoffText;
      $('cut-cpace').textContent = '1km ' + fmtPace(c.cutoffPace, true);
      $('cut-goaltxt').textContent = c.goalText;
      $('cut-gpace').textContent = '1km ' + fmtPace(c.goalPace, true);
      $('cut-margin').textContent = fmtSigned(c.marginMin);
      $('cut-rem').textContent = c.allowedRemainingPace !== null ? ('30km 뒤 ' + fmtKm(c.remainingKm) + 'km는 ' + fmtPace(c.allowedRemainingPace, true) + '/km까지') : (c.worst ? (c.worst.place + ' 여유 ' + fmtSigned(c.worst.marginMin)) : ('1km ' + fmtPace(c.goalPace, true)));
      var off = $('cut-official');
      if (off) { off.href = race.official_url || '#'; off.textContent = race.official_is_official ? '대회 공식 페이지에서 접수·요강 확인 →' : '대회 정보·접수 확인 링크 → (2차 정리)'; }
      var gr = $('cut-genrank');
      if (gr) { gr.href = race.genrank_url || '#'; gr.textContent = 'GenRank ' + race.name + ' 원본 페이지 →'; gr.setAttribute('aria-label', race.name + ' GenRank 원본 페이지'); }
      var ics = $('cut-ics'); if (ics) ics.href = BASE + race.ics;
      var book = $('cut-book'); if (book) { book.dataset.bookRace = race.slug; book.setAttribute('aria-label', race.name + ' 보관함에 넣기'); }
      var pb = $('cut-plan-btn'); if (pb) { pb.hidden = c.verdict.key !== 'over'; pb.textContent = '목표 달성 플랜 보기'; pb.setAttribute('aria-expanded', 'false'); }
      var planBox = $('cut-plan'); if (planBox) { planBox.hidden = true; planBox.innerHTML = ''; }
      cutPlanOpen = false;
      syncBookButtons();
    }
    function planHtml(row, allRows) {
      var p = C.planFor(row.race, row.dist, state.goalMin, state.weekly);
      if (!p.needed) return '<p class="plan-sum">이 대회는 목표 기록이 이미 컷 안에 듭니다. 목표를 늦추거나 관문을 확인해 보세요.</p>';
      var alts = allRows.filter(function (r) { return r.race.slug !== row.race.slug && r.c.verdict.key === 'ok' && r.c.marginMin >= 30; }).sort(function (a, b) { return (b.c.marginMin - a.c.marginMin) || (a.race.rank - b.race.rank); }).slice(0, 3);
      var altHtml = alts.length ? alts.map(function (r) {
        return '<li><button type="button" class="linkbtn" data-plan-pick="' + esc(r.race.slug) + '">' + esc(r.race.name) + '</button> <small>컷 ' + esc(r.dist.cutoff_text) + ' · 여유 ' + fmtSigned(r.c.marginMin) + ' · <a href="' + esc(r.race.genrank_url) + '" target="_blank" rel="noopener">GenRank 원본 #' + pad(r.race.rank) + ' →</a></small></li>';
      }).join('') : '<li>같은 종목에 여유 30분 이상인 대안 대회가 없습니다. 종목을 바꿔 보세요.</li>';
      return '<p class="plan-k">목표 달성 플랜 · ' + esc(row.race.name) + ' ' + esc(row.dist.label) + '</p>' +
        '<p class="plan-sum">' + esc(p.summary) + '</p>' +
        '<div class="plan-grid">' +
        '<div><span>필요 페이스 단축</span><b>km당 ' + p.need_pace_sec + '초</b><small>' + esc(p.goal_pace_text) + '/km → ' + esc(p.cut_pace_text) + '/km' + (p.gate ? ' · ' + esc(p.worst_place || '관문') + ' 기준' : '') + '</small></div>' +
        '<div><span>10분 여유까지</span><b>km당 ' + p.total_pace_sec + '초</b><small>' + esc(p.safe_pace_text) + '/km</small></div>' +
        '<div><span>주간 거리</span><b>' + p.weekly_now + ' → ' + p.weekly_target + ' km</b><small>' + (p.weekly_add > 0 ? '+' + p.weekly_add + 'km/주' : '이미 충분') + '</small></div>' +
        '</div>' +
        '<p class="plan-alt-k">대안 대회 — 같은 종목 · 컷 여유 30분 이상 (누르면 그 대회로 바꿔 계산)</p><ul class="plan-alt">' + altHtml + '</ul>' +
        '<p class="hint">주간 최소 거리 = 레이스 거리 × 1.2는 편집 가정(참고 경험칙)이고 개인차가 크다. 페이스 단축 초는 공식 컷오프와 목표 기록의 차이로만 계산한다. <button type="button" class="linkbtn" id="cut-plan-close">플랜 닫기</button></p>';
    }
    goalIn.addEventListener('input', function () {
      var v = C.validateGoal(goalIn.value, state.group);
      if (!v.ok) {
        showErr(cutErr, v.msg, '기본값 ' + fmtHMS(GROUP_DEFAULT[state.group] || 285) + '으로 복원', function () { state.goalMin = GROUP_DEFAULT[state.group] || 285; goalIn.value = fmtHMS(state.goalMin); renderCut(true); }, goalIn);
        return;
      }
      clearErr(cutErr, goalIn); state.goalMin = v.min; renderCut(false);
    });
    groupSel.addEventListener('change', function () {
      state.group = groupSel.value;
      state.goalMin = GROUP_DEFAULT[state.group] || 285;
      goalIn.value = fmtHMS(state.goalMin);
      clearErr(cutErr, goalIn);
      renderCut(true);
    });
    if (cutSearch) cutSearch.addEventListener('input', function () { state.query = cutSearch.value.trim(); renderCut(false); });
    document.querySelectorAll('[data-cut-filter]').forEach(function (b) {
      b.addEventListener('click', function () {
        state.filter = b.dataset.cutFilter;
        document.querySelectorAll('[data-cut-filter]').forEach(function (x) { var on = x === b; x.classList.toggle('is-on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
        renderCut(false);
      });
    });
    function resetCutFilter() {
      state.query = ''; state.filter = 'all'; if (cutSearch) cutSearch.value = '';
      document.querySelectorAll('[data-cut-filter]').forEach(function (x) { var on = x.dataset.cutFilter === 'all'; x.classList.toggle('is-on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
      renderCut(false); if (cutSearch) cutSearch.focus();
    }
    function cutEmptyReset() {
      if (!rowsFor(state.group, state.goalMin).length) {
        state.group = 'full'; groupSel.value = 'full';
        state.goalMin = GROUP_DEFAULT['full'] || 285; goalIn.value = fmtHMS(state.goalMin);
        clearErr(cutErr, goalIn);
        resetCutFilter();
        return;
      }
      resetCutFilter();
    }
    var cfr = $('cut-filter-reset'); if (cfr) cfr.addEventListener('click', resetCutFilter);
    var cer = $('cut-empty-reset'); if (cer) cer.addEventListener('click', cutEmptyReset);
    var planBtn = $('cut-plan-btn');
    if (planBtn) planBtn.addEventListener('click', function () {
      var planBox = $('cut-plan');
      if (cutPlanOpen) { planBox.hidden = true; planBox.innerHTML = ''; cutPlanOpen = false; planBtn.textContent = '목표 달성 플랜 보기'; planBtn.setAttribute('aria-expanded', 'false'); return; }
      var rows = rowsFor(state.group, state.goalMin);
      var row = rows.filter(function (r) { return r.race.slug === state.selected; })[0];
      if (!row) return;
      planBox.innerHTML = planHtml(row, rows);
      planBox.hidden = false; cutPlanOpen = true;
      planBtn.textContent = '목표 달성 플랜 숨기기'; planBtn.setAttribute('aria-expanded', 'true');
      planBox.querySelectorAll('[data-plan-pick]').forEach(function (b) {
        b.addEventListener('click', function () { state.selected = b.dataset.planPick; renderCut(false); $('cut-result').scrollIntoView({ block: 'nearest' }); });
      });
      var pc = $('cut-plan-close'); if (pc) pc.addEventListener('click', function () { planBox.hidden = true; planBox.innerHTML = ''; cutPlanOpen = false; planBtn.textContent = '목표 달성 플랜 보기'; planBtn.setAttribute('aria-expanded', 'false'); planBtn.focus(); });
    });

    /* ================= HOME · 러닝화 원가 ================= */
    var weeklyIn = $('cost-weekly'), costTbody = $('cost-tbody'), costLine = $('cost-line'), costErr = $('cost-error');
    var costSort = 'cost';
    function costRowHtml(r) {
      var s = r.s;
      return '<tr data-slug="' + esc(s.slug) + '" data-rank="' + s.rank + '" data-cost="' + r.cost + '">' +
        '<td><a href="shoe/' + esc(s.slug) + '/"><span class="rno">' + pad(s.rank) + '</span>' + esc(s.name) + '<small class="role">' + esc(s.role) + ' · ' + s.lifespan_default + 'km</small></a></td>' +
        '<td class="num">' + fmtWon(s.price) + '</td>' +
        '<td class="num strong">' + fmtNum(r.cost) + '원<small>/km</small></td>' +
        '<td class="num">' + Math.round(r.weeks) + '주<small class="sub">' + r.date + '</small></td>' +
        '<td class="nowrap"><a class="gref" href="' + esc(s.genrank_url) + '" target="_blank" rel="noopener" aria-label="' + esc(s.name) + ' GenRank 원본 페이지">GenRank 원본 →</a> <a href="' + BASE + s.ics + '" download>.ics</a> <button type="button" class="bkm" data-book-shoe="' + esc(s.slug) + '" aria-pressed="false" aria-label="' + esc(s.name) + ' 보관함에 넣기" title="보관함에 넣기">☆</button></td></tr>';
    }
    function renderCost() {
      var w = rr.weekly, todayIso = C.localTodayIso();
      var rows = D.shoes.map(function (s) {
        var cost = s.price / s.lifespan_default;
        var weeks = s.lifespan_default / w;
        return { s: s, cost: cost, weeks: weeks, date: C.isoAddDays(todayIso, Math.ceil(weeks * 7)) };
      });
      if (costSort === 'cost') rows.sort(function (a, b) { return (a.cost - b.cost) || (a.s.rank - b.s.rank); });
      else rows.sort(function (a, b) { return a.s.rank - b.s.rank; });
      costTbody.innerHTML = rows.map(costRowHtml).join('');
      var byCost = rows.slice().sort(function (a, b) { return a.cost - b.cost; });
      var lo = byCost[0], hi = byCost[byCost.length - 1];
      costLine.innerHTML = '가장 비싼 <em>' + esc(hi.s.name) + '</em>은 ' + fmtWon(hi.s.price) + ' ÷ ' + hi.s.lifespan_default + 'km = <em>1km당 ' + fmtNum(hi.cost) + '원</em>. 가장 싼 <em>' + esc(lo.s.name) + '</em>은 ' + fmtWon(lo.s.price) + ' ÷ ' + lo.s.lifespan_default + 'km = <em>1km당 ' + fmtNum(lo.cost) + '원</em>. ' + (hi.cost / lo.cost).toFixed(1) + '배 차이 — 주 ' + w + 'km면 교체 주기 ' + Math.round(hi.weeks) + '주 vs ' + Math.round(lo.weeks) + '주.';
      syncBookButtons();
    }
    weeklyIn.addEventListener('input', function () {
      var v = C.validateNumber(weeklyIn.value, { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: 30 });
      if (!v.ok) { showErr(costErr, v.msg, '기본값 30 km로 복원', function () { setWeekly(30); clearErr(costErr, weeklyIn); renderCost(); renderRR(); renderArchive(); }, weeklyIn); return; }
      clearErr(costErr, weeklyIn); setWeekly(v.value); renderCost(); renderRR(); renderArchive();
    });
    document.querySelectorAll('.seg-btn[data-sort]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        costSort = btn.dataset.sort;
        document.querySelectorAll('.seg-btn[data-sort]').forEach(function (b) { b.classList.toggle('is-on', b === btn); b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); });
        renderCost();
      });
    });

    /* ================= HOME · 보관함 ================= */
    var EMPTY_HIST = '<div class="empty-block"><p class="empty-k">아직 저장한 목표 기록이 없습니다</p><p class="empty-b">위 재정렬에서 목표 기록을 바꾸거나 [현재 목표 기록 보관함에 저장]을 누르면 날짜·기록·주간 거리·예산이 여기에 쌓인다.</p></div>';
    var EMPTY_RACES = '<div class="empty-block"><p class="empty-k">아직 보관한 대회가 없습니다</p><p class="empty-b">컷오프 표나 재정렬 표의 ☆를 누르면 여기에 내 목표 기준 페이스·구간 관문표와 공식 페이지·캘린더(.ics)가 함께 남는다. <a href="#cutoff">컷오프 표로 가기</a></p></div>';
    var EMPTY_SHOES = '<div class="empty-block"><p class="empty-k">아직 보관한 러닝화가 없습니다</p><p class="empty-b">1km 원가 표나 재정렬 표의 ☆를 누르면 누적 주행거리를 넣어 남은 수명·교체 예정일·.ics를 계산할 수 있다. <a href="#cost">러닝화 표로 가기</a></p></div>';
    function fmtDelta(m) { var v = r0(m); return v >= 60 ? (Math.floor(v / 60) + '시간 ' + (v % 60) + '분') : (v + '분'); }
    function renderArchive() {
      var histEl = $('arch-history'); if (!histEl) return;
      var warn = $('arch-storage-warn'); if (warn) warn.hidden = storageOk;
      $('arch-hist-count').textContent = vault.history.length + '건';
      $('arch-hist-clear').hidden = vault.history.length === 0;
      if (!vault.history.length) histEl.innerHTML = EMPTY_HIST;
      else {
        var goals = vault.history.map(function (h) { return h.goalMin; });
        var minG = Math.min.apply(null, goals), maxG = Math.max.apply(null, goals);
        var bars = vault.history.map(function (h) {
          var pct = maxG === minG ? 60 : 20 + 80 * (maxG - h.goalMin) / (maxG - minG);
          return '<span class="hbar" style="height:' + Math.round(pct) + '%" title="' + esc(h.t) + ' ' + esc(h.goal) + '"></span>';
        }).join('');
        var rows = vault.history.map(function (h, i) {
          var prev = i > 0 ? vault.history[i - 1] : null;
          var delta = '첫 기록';
          if (prev) { var d = h.goalMin - prev.goalMin; delta = d === 0 ? '유지' : (d < 0 ? '▼ ' + fmtDelta(Math.abs(d)) + ' 단축' : '▲ ' + fmtDelta(d) + ' 느려짐'); }
          return '<tr><td>' + esc(h.t) + '</td><td><strong>' + esc(h.goal) + '</strong></td><td>' + delta + '</td><td class="num">' + h.weekly + ' km</td><td class="num">' + fmtWon(h.budget) + '</td><td>' + esc(h.top || '—') + '</td><td><button type="button" class="xbtn" data-hist-del="' + i + '" aria-label="' + esc(h.t) + ' ' + esc(h.goal) + ' 기록 삭제">×</button></td></tr>';
        }).reverse().join('');
        histEl.innerHTML = '<div class="hist-bars" aria-hidden="true">' + bars + '</div><div class="scroll-x"><table class="tbl tbl-mini tbl-hist2"><thead><tr><th>날짜</th><th>목표</th><th>변화</th><th class="num">주간</th><th class="num">예산</th><th>반전 1위</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>';
      }

      $('arch-race-count').textContent = vault.races.length + '개';
      var racesEl = $('arch-races');
      if (!vault.races.length) racesEl.innerHTML = EMPTY_RACES;
      else {
        racesEl.innerHTML = vault.races.map(function (slug) {
          var race = D.races.filter(function (r) { return r.slug === slug; })[0];
          if (!race) return '<div class="arch-item"><p class="hint">이번 스냅샷에 없는 대회입니다: ' + esc(slug) + '</p><button type="button" class="btn btn-ghost btn-xs" data-book-race="' + esc(slug) + '">보관 해제</button></div>';
          var dist = race.distances.filter(function (d) { return d.group === 'full'; })[0] || race.distances[0];
          var goalMin = dist.group === 'full' ? rr.goalMin : dist.default_goal_min;
          var c = C.calc(race, dist, goalMin);
          var splitsHtml;
          if (c.splits.length) {
            splitsHtml = '<div class="scroll-x"><table class="tbl tbl-mini tbl-splits-mini"><thead><tr><th>관문</th><th class="num">거리</th><th class="num">관문 시각</th><th class="num">목표 도착</th><th class="num">여유</th><th>판정</th></tr></thead><tbody>' + c.splits.map(function (s) {
              var rc = s.risk === 'high' ? 'over' : (s.risk === 'mid' ? 'tight' : 'ok');
              return '<tr><td>' + esc(s.label) + '</td><td class="num">' + fmtKm(s.km) + 'km</td><td class="num">' + fmtHMS(s.cutoffMin) + '</td><td class="num">' + fmtHMS(s.arriveMin) + '</td><td class="num' + (s.marginMin < 0 ? ' neg' : '') + '">' + fmtSigned(s.marginMin) + '</td><td><span class="vtag v-' + rc + '">' + (s.risk === 'high' ? '위험' : (s.risk === 'mid' ? '주의' : '통과')) + '</span></td></tr>';
            }).join('') + '</tbody></table></div>';
          } else {
            splitsHtml = '<p class="hint">구간 관문 시각 비공개 — 결승 컷 기준으로만 판정합니다.' + (c.allowedRemainingPace !== null ? ' 30km 뒤 ' + fmtKm(c.remainingKm) + 'km 허용 페이스 ' + fmtPace(c.allowedRemainingPace, true) + '/km.' : '') + '</p>';
          }
          return '<article class="arch-item" data-arch-race="' + esc(slug) + '">' +
            '<div class="arch-head"><h5>' + esc(race.name) + '</h5><span class="vtag v-' + c.verdict.key + '">' + esc(c.verdict.label) + '</span></div>' +
            '<p class="arch-meta">' + esc(race.date_text || '') + ' · ' + esc(dist.label) + ' 컷 ' + esc(dist.cutoff_text) + ' · 목표 ' + fmtHMS(goalMin) + ' (' + (dist.group === 'full' ? '재정렬 목표' : '기본 목표') + ') · 1km 목표 ' + fmtPace(c.goalPace, false) + '</p>' +
            '<p class="arch-line">' + esc(c.sentence) + '</p>' + splitsHtml +
            '<div class="arch-actions"><a class="btn btn-ghost btn-xs" href="race/' + esc(slug) + '/">대회 페이지</a><a class="btn btn-ghost btn-xs" href="' + esc(race.official_url || '#') + '" target="_blank" rel="noopener">' + (race.official_is_official ? '공식 페이지' : '안내 링크') + '</a><a class="btn btn-ghost btn-xs" href="' + BASE + race.ics + '" download>캘린더 .ics</a><a class="btn btn-ghost btn-xs" href="' + esc(race.genrank_url) + '" target="_blank" rel="noopener">GenRank 원본 페이지 →</a><button type="button" class="btn btn-ghost btn-xs" data-book-race="' + esc(slug) + '">보관 해제</button></div>' +
            '</article>';
        }).join('');
      }

      $('arch-shoe-count').textContent = vault.shoes.length + '개';
      var shoesEl = $('arch-shoes');
      if (!vault.shoes.length) shoesEl.innerHTML = EMPTY_SHOES;
      else {
        shoesEl.innerHTML = vault.shoes.map(function (item) {
          var s = D.shoes.filter(function (x) { return x.slug === item.slug; })[0];
          if (!s) return '<div class="arch-item"><p class="hint">이번 스냅샷에 없는 러닝화입니다: ' + esc(item.slug) + '</p><button type="button" class="btn btn-ghost btn-xs" data-book-shoe="' + esc(item.slug) + '">보관 해제</button></div>';
          var cal = C.vaultShoeCalc(s, item.usedKm, rr.weekly, C.localTodayIso());
          return '<article class="arch-item" data-arch-shoe="' + esc(s.slug) + '">' +
            '<div class="arch-head"><h5>' + esc(s.name) + '</h5><span class="arch-role">' + esc(s.role) + '</span></div>' +
            '<p class="arch-meta">정가 ' + fmtWon(s.price) + ' ÷ ' + s.lifespan_default + 'km = ' + fmtNum(cal.cost) + '원/km · 월 ' + fmtNum(cal.monthly) + '원 (주 ' + rr.weekly + 'km)</p>' +
            '<label class="fld fld-used" for="used-' + esc(s.slug) + '"><span class="lbl">누적 주행거리 <small>0~' + s.lifespan_default + 'km</small></span><span class="input-unit"><input id="used-' + esc(s.slug) + '" type="number" min="0" max="' + s.lifespan_default + '" step="10" value="' + cal.used + '" inputmode="numeric" data-shoe-used="' + esc(s.slug) + '"> km</span></label>' +
            '<div class="life-bar" aria-hidden="true"><span style="width:' + Math.max(0, Math.min(100, Math.round(cal.pct))) + '%"></span></div>' +
            '<div class="arch-stats"><div><span>남은 수명</span><b>' + cal.left + ' km</b><small>' + Math.round(cal.pct) + '% 소진</small></div><div><span>교체 예상일</span><b>' + cal.replace_date + '</b><small>약 ' + Math.round(cal.weeks) + '주 뒤 (주 ' + rr.weekly + 'km)</small></div><div><span>남은 수명 원가</span><b>' + fmtWon(cal.cost * cal.left) + '</b><small>1km당 ' + fmtNum(cal.cost) + '원</small></div></div>' +
            '<div class="arch-actions"><button type="button" class="btn btn-ghost btn-xs" data-ics-shoe="' + esc(s.slug) + '">교체 예정일 .ics</button><a class="btn btn-ghost btn-xs" href="shoe/' + esc(s.slug) + '/">러닝화 페이지</a><a class="btn btn-ghost btn-xs" href="' + esc(s.genrank_url) + '" target="_blank" rel="noopener">GenRank 원본 페이지 →</a><button type="button" class="btn btn-ghost btn-xs" data-book-shoe="' + esc(s.slug) + '">보관 해제</button></div>' +
            '</article>';
        }).join('');
      }
      syncBookButtons();
    }
    var histClear = $('arch-hist-clear');
    if (histClear) histClear.addEventListener('click', function () { vault.history = []; persist(); setArchiveStatus('목표 기록을 모두 지웠습니다.'); setTimeout(renderArchive, 0); });

    /* ---- 공용 위임: 보관 토글 · 기록 삭제 · 러닝화 .ics · 누적거리 ---- */
    document.addEventListener('click', function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      var rb = t.closest('[data-book-race]');
      if (rb) {
        var slug = rb.dataset.bookRace;
        var added = C.vaultToggleRace(vault, slug);
        persist(); syncBookButtons(); setTimeout(renderArchive, 0);
        setArchiveStatus((added ? '보관함에 넣었습니다: ' : '보관함에서 뺐습니다: ') + slug);
        return;
      }
      var sb = t.closest('[data-book-shoe]');
      if (sb) {
        var sslug = sb.dataset.bookShoe;
        var sAdded = C.vaultToggleShoe(vault, sslug);
        persist(); syncBookButtons(); setTimeout(renderArchive, 0);
        setArchiveStatus((sAdded ? '보관함에 넣었습니다: ' : '보관함에서 뺐습니다: ') + sslug);
        return;
      }
      var hd = t.closest('[data-hist-del]');
      if (hd) {
        var idx = Number(hd.dataset.histDel);
        if (idx >= 0 && idx < vault.history.length) { vault.history.splice(idx, 1); persist(); setArchiveStatus('기록을 삭제했습니다.'); setTimeout(renderArchive, 0); }
        return;
      }
      var isb = t.closest('[data-ics-shoe]');
      if (isb) {
        var shSlug = isb.dataset.icsShoe;
        var shoe = D.shoes.filter(function (x) { return x.slug === shSlug; })[0];
        var vs = vault.shoes.filter(function (x) { return x.slug === shSlug; })[0];
        if (!shoe) return;
        var cal = C.vaultShoeCalc(shoe, vs ? vs.usedKm : 0, rr.weekly, C.localTodayIso());
        var events = [{
          uid: 'shoe-' + pad(shoe.rank) + '-replace-' + C.localTodayIso() + '@lastline-before-finish',
          date: cal.replace_date,
          summary: '러닝화 교체 검토 — ' + shoe.name + ' (' + cal.left + 'km 남음)',
          description: shoe.name + ' · 정가 ' + fmtWon(shoe.price) + ' ÷ ' + shoe.lifespan_default + 'km = ' + fmtNum(cal.cost) + '원/km\n누적 ' + cal.used + 'km · 남은 수명 ' + cal.left + 'km · 주 ' + rr.weekly + 'km 기준 교체 예정일 계산.\n출처: GenRank.com · ' + (D.edition ? D.edition.week_start + ' · 방법론 v' + D.edition.methodology_version : ''),
          url: location.href.split('#')[0] + 'shoe/' + encodeURIComponent(shoe.slug) + '/'
        }];
        if (downloadICS('lastline-shoe-' + pad(shoe.rank) + '-replace.ics', C.buildICS(events, C.icsStampNow()))) setArchiveStatus('러닝화 교체 예정일 .ics를 받았습니다: ' + shoe.name + ' · ' + cal.replace_date);
        else setArchiveStatus('달력 파일을 만들지 못했습니다. 브라우저 다운로드 설정을 확인해 주세요.');
        return;
      }
    });
    document.addEventListener('change', function (ev) {
      var t = ev.target;
      if (!t || !t.dataset || !t.dataset.shoeUsed) return;
      var slug = t.dataset.shoeUsed;
      var shoe = D.shoes.filter(function (x) { return x.slug === slug; })[0];
      if (!shoe) return;
      var v = C.validateNumber(t.value, { label: '누적 주행거리', unit: ' km', min: 0, max: shoe.lifespan_default, def: 0, integer: false });
      if (!v.ok) {
        var cur = vault.shoes.filter(function (x) { return x.slug === slug; })[0];
        t.value = cur ? cur.usedKm : 0;
        setArchiveStatus(v.msg + ' 저장하지 않았습니다.');
        t.focus();
        return;
      }
      C.vaultSetShoeUsed(vault, slug, v.value); persist(); setTimeout(renderArchive, 0);
      var cal = C.vaultShoeCalc(shoe, v.value, rr.weekly, C.localTodayIso());
      setArchiveStatus('누적 주행거리 저장: ' + shoe.name + ' ' + cal.used + 'km → 남은 수명 ' + cal.left + 'km · 교체 예상일 ' + cal.replace_date);
    });

    /* ---- 초기화 ---- */
    applyHash();
    document.querySelectorAll('[data-cut-filter]').forEach(function (x) { var on = x.dataset.cutFilter === 'all'; x.classList.toggle('is-on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    renderRR();
    renderCut(true);
    renderCost();
    renderArchive();
    return;
  }

  /* ================= RACE ================= */
  if (D.page === 'race') {
    var race = { name: D.name };
    var goalEl = $('goal'), panelR = $('calc-result'), presetsR = $('goal-presets');
    var splitWrap = $('split-wrap'), splitTitle = $('split-title'), splitNote = $('split-note');
    var raceErr = $('race-error');
    var stateR = { idx: 0, goalMin: D.distances[0].default_goal_min };
    var racePlanOpen = false;

    function curDist() { return D.distances[stateR.idx]; }
    function renderTabs() {
      document.querySelectorAll('.dist-btn').forEach(function (b) {
        var on = Number(b.dataset.idx) === stateR.idx;
        b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    }
    function renderPresetsR() {
      var d = curDist(); var c = d.cutoff_min;
      var opts = [['컷-30분', c - 30], ['컷-15분', c - 15], ['컷-5분', c - 5], ['컷 그대로', c], ['컷+10분', c + 10]];
      presetsR.innerHTML = opts.filter(function (o) { return o[1] > 0; }).map(function (o) {
        return '<button type="button" class="chip' + (r0(o[1]) === r0(stateR.goalMin) ? ' is-on' : '') + '" data-min="' + o[1] + '">' + esc(o[0]) + ' <small>' + fmtHMS(o[1]) + '</small></button>';
      }).join('');
      presetsR.querySelectorAll('.chip').forEach(function (b) {
        b.addEventListener('click', function () { stateR.goalMin = Number(b.dataset.min); goalEl.value = fmtHMS(stateR.goalMin); clearErr(raceErr, goalEl); renderCalcR(); });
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
        var rc = s.risk === 'high' ? 'over' : (s.risk === 'mid' ? 'tight' : 'ok');
        return '<tr data-risk="' + s.risk + '">' +
          '<td>' + esc(s.label) + (s.note ? '<small class="role">' + esc(s.note) + '</small>' : '') + '</td>' +
          '<td class="num">' + fmtKm(s.km) + 'km</td>' +
          '<td class="num">' + fmtHMS(s.cutoffMin) + '</td>' +
          '<td class="num">' + fmtHMS(s.arriveMin) + '</td>' +
          '<td class="num' + (s.marginMin < 0 ? ' neg' : '') + '">' + fmtSigned(s.marginMin) + '</td>' +
          '<td class="num hide-sm">' + fmtPace(s.requiredPace, true) + '/km</td>' +
          '<td><span class="vtag v-' + rc + '">' + (s.risk === 'high' ? '위험' : (s.risk === 'mid' ? '주의' : '통과')) + '</span></td></tr>';
      }).join('');
      splitWrap.innerHTML = '<table class="tbl tbl-splits" id="split-table"><thead><tr><th>지점</th><th class="num">거리</th><th class="num">관문(누적)</th><th class="num">목표 페이스 도착</th><th class="num">여유</th><th class="num hide-sm">필요 평균</th><th>판정</th></tr></thead><tbody>' + rows + '</tbody></table>';
    }
    function renderCalcR() {
      var d = curDist(); var c = C.calc(race, d, stateR.goalMin);
      panelR.setAttribute('data-verdict', c.verdict.key);
      $('r-stamp').textContent = c.verdict.label;
      $('r-line').textContent = c.sentence;
      $('r-cutoff').textContent = c.cutoffText;
      $('r-cpace').textContent = '1km ' + fmtPace(c.cutoffPace, true);
      $('r-goal').textContent = c.goalText;
      $('r-gpace').textContent = '1km ' + fmtPace(c.goalPace, true);
      $('r-margin').textContent = fmtSigned(c.marginMin);
      $('r-rem').textContent = c.allowedRemainingPace !== null ? ('30km 뒤 ' + fmtKm(c.remainingKm) + 'km는 ' + fmtPace(c.allowedRemainingPace, true) + '/km까지') : (c.worst ? (c.worst.label + ' ' + fmtKm(c.worst.km) + 'km 여유 ' + fmtSigned(c.worst.marginMin)) : ('1km ' + fmtPace(c.goalPace, true) + ' · 컷보다 ' + r0(c.paceGap) + '초/ km'));
      var basis = $('basis');
      if (basis) basis.textContent = '기준: ' + d.basis_text + (d.eligibility ? ' · ' + d.eligibility : '');
      renderSplits(c, d);
      renderPresetsR();
      var pb = $('race-plan-btn'); if (pb) { pb.hidden = c.verdict.key !== 'over'; pb.textContent = '목표 달성 플랜 보기'; pb.setAttribute('aria-expanded', 'false'); }
      var planBox = $('race-plan'); if (planBox) { planBox.hidden = true; planBox.innerHTML = ''; }
      racePlanOpen = false;
    }
    document.querySelectorAll('.dist-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        stateR.idx = Number(b.dataset.idx);
        stateR.goalMin = curDist().default_goal_min;
        goalEl.value = fmtHMS(stateR.goalMin);
        clearErr(raceErr, goalEl);
        renderTabs(); renderCalcR();
      });
    });
    goalEl.addEventListener('input', function () {
      var v = C.validateGoal(goalEl.value, curDist().group);
      if (!v.ok) {
        showErr(raceErr, v.msg, '기본값 ' + fmtHMS(curDist().default_goal_min) + '으로 복원', function () { stateR.goalMin = curDist().default_goal_min; goalEl.value = fmtHMS(stateR.goalMin); renderCalcR(); }, goalEl);
        return;
      }
      clearErr(raceErr, goalEl); stateR.goalMin = v.min; renderCalcR();
    });
    var rpb = $('race-plan-btn');
    if (rpb) rpb.addEventListener('click', function () {
      var planBox = $('race-plan'); var d = curDist();
      if (racePlanOpen) { planBox.hidden = true; planBox.innerHTML = ''; racePlanOpen = false; rpb.textContent = '목표 달성 플랜 보기'; rpb.setAttribute('aria-expanded', 'false'); return; }
      var p = C.planFor(race, d, stateR.goalMin, D.weekly_default);
      if (!p.needed) return;
      var alts = [];
      (D.alt_races || []).forEach(function (alt) {
        var ad = (alt.distances || []).filter(function (x) { return x.group === d.group; })[0];
        if (!ad) return;
        var ac = C.calc(alt, ad, stateR.goalMin);
        if (ac.verdict.key === 'ok' && ac.marginMin >= 30) alts.push({ alt: alt, d: ad, c: ac });
      });
      alts.sort(function (a, b) { return (b.c.marginMin - a.c.marginMin) || (a.alt.rank - b.alt.rank); });
      var altHtml = alts.slice(0, 3).map(function (x) {
        return '<li><a href="../' + esc(x.alt.slug) + '/">' + esc(x.alt.name) + '</a> <small>컷 ' + esc(x.d.cutoff_text) + ' · 여유 ' + fmtSigned(x.c.marginMin) + ' · <a href="' + esc(x.alt.genrank_url || '#') + '" target="_blank" rel="noopener">GenRank 원본 #' + pad(x.alt.rank) + ' →</a></small></li>';
      }).join('') || '<li>같은 종목에 여유 30분 이상인 대안 대회가 없습니다. 종목을 바꿔 보세요.</li>';
      planBox.innerHTML = '<p class="plan-k">목표 달성 플랜 · ' + esc(D.name) + ' ' + esc(d.label) + '</p>' +
        '<p class="plan-sum">' + esc(p.summary) + '</p>' +
        '<div class="plan-grid">' +
        '<div><span>필요 페이스 단축</span><b>km당 ' + p.need_pace_sec + '초</b><small>' + esc(p.goal_pace_text) + '/km → ' + esc(p.cut_pace_text) + '/km' + (p.gate ? ' · ' + esc(p.worst_place || '관문') + ' 기준' : '') + '</small></div>' +
        '<div><span>10분 여유까지</span><b>km당 ' + p.total_pace_sec + '초</b><small>' + esc(p.safe_pace_text) + '/km</small></div>' +
        '<div><span>주간 거리</span><b>' + p.weekly_now + ' → ' + p.weekly_target + ' km</b><small>' + (p.weekly_add > 0 ? '+' + p.weekly_add + 'km/주' : '이미 충분') + '</small></div>' +
        '</div>' +
        '<p class="plan-alt-k">대안 대회 — 같은 종목 · 컷 여유 30분 이상</p><ul class="plan-alt">' + altHtml + '</ul>' +
        '<p class="hint">주간 최소 거리 = 레이스 거리 × 1.2는 편집 가정(참고 경험칙)이고 개인차가 크다. 페이스 단축 초는 공식 컷오프와 목표 기록의 차이로만 계산한다. <button type="button" class="linkbtn" id="race-plan-close">플랜 닫기</button></p>';
      planBox.hidden = false; racePlanOpen = true;
      rpb.textContent = '목표 달성 플랜 숨기기'; rpb.setAttribute('aria-expanded', 'true');
      var pc = $('race-plan-close'); if (pc) pc.addEventListener('click', function () { planBox.hidden = true; planBox.innerHTML = ''; racePlanOpen = false; rpb.textContent = '목표 달성 플랜 보기'; rpb.setAttribute('aria-expanded', 'false'); rpb.focus(); });
    });
    document.addEventListener('click', function (ev) {
      var t = ev.target; if (!t || !t.closest) return;
      var rb = t.closest('[data-book-race]');
      if (rb) { var added = C.vaultToggleRace(vault, rb.dataset.bookRace); persist(); syncBookButtons(); }
    });
    renderTabs(); renderCalcR(); syncBookButtons();
    return;
  }

  /* ================= SHOE ================= */
  if (D.page === 'shoe') {
    var wIn = $('in-weekly'), pIn = $('in-price'), lIn = $('in-life'), uIn = $('in-used'), shoeErr = $('shoe-error');
    var st = { weekly: D.weekly_default, price: D.price, life: D.lifespan_default, used: 0 };
    function renderShoe() {
      var weekly = st.weekly, price = st.price, life = st.life, used = Math.min(life, st.used);
      var cost = price / life;
      var left = life - used;
      var weeks = left / weekly;
      $('out-life').textContent = life + ' km';
      $('s-cost').innerHTML = fmtNum(cost) + '원<small>/km</small>';
      var todayIso = C.localTodayIso();
      var date = C.isoAddDays(todayIso, Math.ceil(weeks * 7));
      $('s-date').textContent = date;
      $('s-weeks').textContent = '주 ' + weekly + 'km면 약 ' + Math.round(weeks) + '주 뒤';
      $('s-month').textContent = fmtWon(cost * weekly * 4.345);
      $('s-month-note').textContent = '주 ' + weekly + 'km · 월 4.345주';
      $('s-left').textContent = left + 'km';
      $('s-left-note').textContent = used === 0 ? '아직 신지 않았다' : '이미 ' + used + 'km · ' + Math.round(used / life * 100) + '% 소진';
    }
    wIn.addEventListener('input', function () {
      var v = C.validateNumber(wIn.value, { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: D.weekly_default });
      if (!v.ok) { showErr(shoeErr, v.msg, '기본값 ' + D.weekly_default + 'km로 복원', function () { st.weekly = D.weekly_default; wIn.value = D.weekly_default; renderShoe(); }, wIn); return; }
      clearErr(shoeErr, wIn); st.weekly = v.value; renderShoe();
    });
    pIn.addEventListener('input', function () {
      var v = C.validateNumber(pIn.value, { label: '구매 가격', unit: ' 원', min: 10000, max: 990000, def: D.price });
      if (!v.ok) { showErr(shoeErr, v.msg, '정가 ' + fmtWon(D.price) + '로 복원', function () { st.price = D.price; pIn.value = D.price; renderShoe(); }, pIn); return; }
      clearErr(shoeErr, pIn); st.price = v.value; renderShoe();
    });
    lIn.addEventListener('input', function () { st.life = Number(lIn.value) || D.lifespan_default; renderShoe(); });
    uIn.addEventListener('input', function () {
      var v = C.validateNumber(uIn.value, { label: '이미 신은 거리', unit: ' km', min: 0, max: st.life, def: 0, integer: false });
      if (!v.ok) { showErr(shoeErr, v.msg, '0km로 복원', function () { st.used = 0; uIn.value = 0; renderShoe(); }, uIn); return; }
      clearErr(shoeErr, uIn); st.used = v.value; renderShoe();
    });
    var live = $('shoe-ics-live');
    if (live) live.addEventListener('click', function () {
      var used = Math.min(st.life, st.used), left = st.life - used, weeks = left / st.weekly;
      var date = C.isoAddDays(C.localTodayIso(), Math.ceil(weeks * 7));
      var events = [{ uid: 'shoe-' + pad(D.rank) + '-replace-' + C.localTodayIso() + '@lastline-before-finish', date: date, summary: '러닝화 교체 검토 — ' + D.name + ' (' + left + 'km 남음)', description: D.name + ' · 구매가 ' + fmtWon(st.price) + ' ÷ 수명 ' + st.life + 'km = ' + fmtNum(st.price / st.life) + '원/km\n누적 ' + used + 'km · 남은 수명 ' + left + 'km · 주 ' + st.weekly + 'km 기준 교체 예정일 계산.\n출처: GenRank.com · ' + (D.edition ? D.edition.week_start + ' · 방법론 v' + D.edition.methodology_version : ''), url: location.href.split('#')[0] }];
      downloadICS('lastline-shoe-' + pad(D.rank) + '-replace.ics', C.buildICS(events, C.icsStampNow()));
    });
    document.addEventListener('click', function (ev) {
      var t = ev.target; if (!t || !t.closest) return;
      var sb = t.closest('[data-book-shoe]');
      if (sb) { C.vaultToggleShoe(vault, sb.dataset.bookShoe); persist(); syncBookButtons(); }
    });
    renderShoe(); syncBookButtons();
    return;
  }
})();
