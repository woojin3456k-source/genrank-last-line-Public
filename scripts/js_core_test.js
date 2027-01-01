#!/usr/bin/env node
/* v2 계산 코어(static/core.js) 검증 하네스. 결과를 JSON으로 stdout에 출력한다.
   check.py 가 같은 입력의 Python 계산 결과와 비교한다.
   사용: node scripts/js_core_test.js dist/index.html */
'use strict';
const fs = require('fs');
const vm = require('vm');
const path = require('path');

const htmlPath = process.argv[2] || path.join(__dirname, '..', 'dist', 'index.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const m = html.match(/<script id="page-data" type="application\/json">([\s\S]*?)<\/script>/);
if (!m) { console.error('page-data not found'); process.exit(2); }
const D = JSON.parse(m[1].replace(/<\\\//g, '</'));

const ctx = { console };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'static', 'core.js'), 'utf8'), ctx);
const C = ctx.LastLineCore;

const cases = [
  { goalMin: 310, weekly: 30, budget: 250000, onlyUpcoming: true },
  { goalMin: 285, weekly: 50, budget: 150000, onlyUpcoming: true },
  { goalMin: 360, weekly: 20, budget: 400000, onlyUpcoming: false },
  { goalMin: 480, weekly: 30, budget: 250000, onlyUpcoming: true },
  { goalMin: 310, weekly: 30, budget: 50000, onlyUpcoming: true }
];
const out = {};
out.rerank = cases.map(function (c) {
  return C.rerank(D.races, D.shoes, Object.assign({ todayIso: D.today, group: 'full' }, c));
});
const seoul = D.races.find(function (r) { return r.slug === '서울마라톤'; });
const sdist = seoul.distances[0];
const daegu = D.races.find(function (r) { return r.slug === '대구마라톤'; });
const ddist = daegu.distances[0];
out.calc = [
  C.calc(seoul, sdist, 285).sentence,
  C.calc(seoul, sdist, 310).sentence,
  C.calc(seoul, sdist, 310).verdict,
  C.calc(daegu, ddist, 350).worst
];
out.plan = [C.planFor(seoul, sdist, 310, 30), C.planFor(seoul, sdist, 285, 30)];
out.goals = [
  C.validateGoal('0:30', 'full'), C.validateGoal('99:00', 'full'), C.validateGoal('4:75', 'full'),
  C.validateGoal('', 'full'), C.validateGoal('4:45', 'full'), C.validateGoal('abc', 'full')
].map(function (g) { return { ok: g.ok, code: g.code || null, min: g.min || null, msg: g.msg || null }; });
out.nums = [
  C.validateNumber('0', { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: 30 }),
  C.validateNumber('-5', { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: 30 }),
  C.validateNumber('abc', { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: 30 }),
  C.validateNumber('30', { label: '주간 러닝 거리', unit: ' km', min: 1, max: 400, def: 30 }),
  C.validateNumber('40000', { label: '러닝화 예산', unit: ' 원', min: 50000, max: 1000000, def: 250000 }),
  C.validateNumber('250000', { label: '러닝화 예산', unit: ' 원', min: 50000, max: 1000000, def: 250000 })
].map(function (g) { return { ok: g.ok, code: g.code || null, value: g.ok ? g.value : null, msg: g.msg || null }; });

out.ics = C.buildICS([{
  uid: 'test-1@lastline-before-finish', date: '2027-03-21',
  summary: '서울마라톤 대회일 (풀 42.195km 컷 5:00) — 완주 전 마지막 한 줄',
  description: '긴 설명; 쉼표, 세미콜론\\역슬래시\n둘째 줄 ' + '가나다라마바사아자차카타파하'.repeat(6),
  location: '광화문광장 → 잠실종합운동장', url: 'https://example.com/race'
}], '20270101T080000Z');

let v = C.vaultEmpty();
v = C.vaultAddHistory(v, { t: '2027-01-01', goal: '5:10', goalMin: 310, weekly: 30, budget: 250000, top: '도쿄 마라톤', moved: 8 });
v = C.vaultAddHistory(v, { t: '2027-01-01', goal: '5:00', goalMin: 300, weekly: 35, budget: 250000, top: '도쿄 마라톤', moved: 8 });
C.vaultToggleRace(v, '서울마라톤'); C.vaultToggleRace(v, '대구마라톤');
C.vaultToggleShoe(v, '나이키-페가수스-41'); C.vaultSetShoeUsed(v, '나이키-페가수스-41', 120);
const raw = C.vaultSerialize(v);
out.vault = {
  raw: raw,
  parsed: C.vaultParse(raw),
  bad: C.vaultParse('{broken'),
  toggled: (function () { const x = C.vaultParse(raw); const added = C.vaultToggleRace(x, '서울마라톤'); return { added: added, races: x.races }; })(),
  shoeCalc: C.vaultShoeCalc(D.shoes.find(function (s) { return s.slug === '나이키-페가수스-41'; }), 120, 30, '2027-01-01')
};
process.stdout.write(JSON.stringify(out));
