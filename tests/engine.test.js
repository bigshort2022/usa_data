const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const SIE = require(path.join(__dirname, '..', 'web', 'engine.js'));
const bank = require(path.join(__dirname, '..', 'web', 'bank.json'));

test('bank is usable: four options, one correct, every wrong answer explained', () => {
  assert.ok(bank.concepts.length >= 60);
  for (const c of bank.concepts) for (const it of c.items) for (const v of it.variants) {
    assert.strictEqual(v.wrong.length, 3, c.id);
    assert.ok(v.wrong.every(w => w.why), c.id + ' has a wrong answer with no reason');
  }
});

test('a miss resets to the shortest gap; correct answers widen it', () => {
  const p = SIE.blank();
  let s = SIE.record(p, 'x', true, 100, 5000);
  assert.deepStrictEqual([s.box, s.due], [2, 101], 'right on first sight skips the same-day repeat');
  s = SIE.record(p, 'x', true, 101, 5000);
  assert.deepStrictEqual([s.box, s.due], [3, 104]);
  assert.deepStrictEqual([SIE.record(p, 'y', false, 100).box, SIE.record(p, 'y', true, 100).box], [1, 2]);
  s = SIE.record(p, 'x', false, 104, 5000, 'tempting wrong answer');
  assert.deepStrictEqual([s.box, s.due, s.wrong['tempting wrong answer']], [1, 104, 1]);
  for (let i = 0; i < 9; i++) s = SIE.record(p, 'x', true, 200 + i, 1000);
  assert.deepStrictEqual([s.box, s.due], [5, 208 + 16]);
});

test('mastery needs three different days and answers inside a minute', () => {
  const p = SIE.blank();
  SIE.record(p, 'x', true, 1, 1000); SIE.record(p, 'x', true, 1, 1000); SIE.record(p, 'x', true, 1, 1000);
  assert.strictEqual(SIE.mastered(p.concepts.x), false, 'same day three times is not mastery');
  SIE.record(p, 'x', true, 2, 90000);
  assert.strictEqual(p.concepts.x.days.length, 1, 'a slow answer does not count');
  SIE.record(p, 'x', true, 3, 1000); SIE.record(p, 'x', true, 4, 1000);
  assert.strictEqual(SIE.mastered(p.concepts.x), true);
});

test('queue puts due concepts first, weakest first, then unseen ones', () => {
  const p = SIE.blank(), ids = bank.concepts.map(c => c.id);
  SIE.record(p, ids[0], true, 10);                                     // box 2, due day 11
  SIE.record(p, ids[1], false, 10);                                    // box 1, due day 10
  SIE.record(p, ids[2], true, 10); SIE.record(p, ids[2], true, 10); SIE.record(p, ids[2], true, 10); // due day 13
  const q = SIE.queue(p, bank, 11).map(c => c.id);
  assert.deepStrictEqual(q.slice(0, 2), [ids[1], ids[0]]);
  assert.ok(!q.includes(ids[2]), 'not due yet');
  assert.strictEqual(q.length, bank.concepts.length - 1);
  assert.ok(SIE.queue(p, bank, 11, { section: 4 }).every(c => c.exam_section === 4));
  assert.strictEqual(SIE.queue(p, bank, 11, { limit: 5 }).length, 5);
});

test('ask shuffles options and keeps exactly one correct', () => {
  const r = SIE.rng(42), seen = new Set();
  for (let i = 0; i < 200; i++) {
    const q = SIE.ask(bank.concepts[i % bank.concepts.length], r);
    assert.strictEqual(q.options.filter(o => o.ok).length, 1);
    assert.strictEqual(new Set(q.options.map(o => o.text)).size, 4, q.id);
    seen.add(q.options.findIndex(o => o.ok));
  }
  assert.strictEqual(seen.size, 4, 'the correct answer should land in every position');
});

test('mock exam follows the exam weights and is repeatable from a seed', () => {
  assert.deepStrictEqual(SIE.split(80), { 1: 13, 2: 35, 3: 25, 4: 7 });
  assert.deepStrictEqual(SIE.split(25), { 1: 4, 2: 11, 3: 8, 4: 2 });
  const m = SIE.mock(bank, 80, SIE.rng(7));
  assert.strictEqual(m.length, 80);
  const count = {}; m.forEach(q => count[q.section] = (count[q.section] || 0) + 1);
  assert.deepStrictEqual(count, { 1: 13, 2: 35, 3: 25, 4: 7 });
  const again = SIE.mock(bank, 80, SIE.rng(7));
  assert.deepStrictEqual(again.map(q => q.stem), m.map(q => q.stem));
  const keys = m.map(q => q.id + '/' + q.item + '/' + q.variant);
  assert.ok(new Set(keys).size >= 70, 'few exact repeats: ' + new Set(keys).size);
});

test('grading applies both readiness tests: 80 overall and no section under 70', () => {
  const m = SIE.mock(bank, 80, SIE.rng(3));
  const right = m.map(q => q.options.findIndex(o => o.ok));
  assert.deepStrictEqual([SIE.grade(m, right).pct, SIE.grade(m, right).ready], [100, true]);
  const blankSheet = m.map(() => null);
  assert.strictEqual(SIE.grade(m, blankSheet).right, 0);
  const weak4 = m.map((q, i) => q.section === 4 ? (right[i] + 1) % 4 : right[i]);   // miss all of section 4
  const g = SIE.grade(m, weak4);
  assert.ok(g.pct >= 80 && g.weak.includes(4) && g.ready === false);
});

test('summary and storage round-trip, and bad storage falls back to a clean start', () => {
  const p = SIE.blank(), mem = {};
  const store = { getItem: k => mem[k] ?? null, setItem: (k, v) => { mem[k] = v; } };
  bank.concepts.forEach(c => { for (let d = 0; d < 3; d++) SIE.record(p, c.id, true, d, 1000); });
  p.mocks.push({ ready: true, total: 80, pct: 85 }, { ready: true, total: 80, pct: 90 });
  assert.ok(SIE.save(store, p));
  const s = SIE.summary(SIE.load(store), bank, 50);
  assert.strictEqual(s.total.mastered, bank.concepts.length);
  assert.ok(s.hallOpen && s.ready && s.total.due === bank.concepts.length);
  assert.deepStrictEqual(SIE.load({ getItem() { throw new Error('blocked'); } }), SIE.blank());
  assert.strictEqual(SIE.save({ setItem() { throw new Error('full'); } }, p), false);
  assert.deepStrictEqual(SIE.load({ getItem: () => '{not json' }), SIE.blank());
});
