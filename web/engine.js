/* SIE learning engine: spaced review, saved progress, mock exams. No dependencies.
   Works in a browser (window.SIE) and in Node (require). All functions are pure except load/save. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.SIE = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var GAPS = [0, 1, 3, 7, 16];            // days until next review after reaching box 1..5
  var WEIGHTS = { 1: 16, 2: 44, 3: 31, 4: 9 };
  var KEY = 'sie-progress-v1';
  var FAST_MS = 60000;                     // an answer counts toward mastery only inside a minute

  function rng(seed) {                     // mulberry32: small, repeatable random numbers
    var a = (seed >>> 0) || 1;
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function shuffle(list, r) {
    var a = list.slice();
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(r() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function dayNumber(ms, offsetMinutes) {  // local calendar day as an integer
    return Math.floor((ms - (offsetMinutes || 0) * 60000) / 86400000);
  }
  function blank() { return { v: 1, concepts: {}, mocks: [] }; }
  function load(storage) {
    try {
      var p = JSON.parse(storage.getItem(KEY));
      if (p && p.v === 1 && p.concepts) { p.mocks = p.mocks || []; return p; }
    } catch (e) { /* storage missing or corrupt: start clean */ }
    return blank();
  }
  function save(storage, p) {
    try { storage.setItem(KEY, JSON.stringify(p)); return true; } catch (e) { return false; }
  }
  function state(p, id) {
    return p.concepts[id] || (p.concepts[id] = { box: 0, due: 0, seen: 0, right: 0, days: [], wrong: {} });
  }
  function record(p, id, ok, day, ms, wrongText) {
    var s = state(p, id);
    s.seen++;
    if (ok) {
      s.right++;
      s.box = s.box === 0 ? 2 : Math.min(5, s.box + 1);   // right the first time ever: skip the same-day repeat
      s.due = day + GAPS[s.box - 1];
      if ((ms == null || ms <= FAST_MS) && s.days.indexOf(day) < 0) s.days.push(day);
    } else {
      s.box = 1;
      s.due = day;
      if (wrongText) s.wrong[wrongText] = (s.wrong[wrongText] || 0) + 1;
    }
    return s;
  }
  function mastered(s) { return !!s && s.days.length >= 3; }

  function queue(p, bank, day, opts) {     // due concepts first (weakest first), then unseen ones
    opts = opts || {};
    var r = opts.rng || rng(day + 7);
    var pool = bank.concepts.filter(function (c) { return !opts.section || c.exam_section === opts.section; });
    var due = [], fresh = [];
    pool.forEach(function (c) {
      var s = p.concepts[c.id];
      if (!s || s.box === 0) fresh.push(c);
      else if (s.due <= day) due.push(c);
    });
    due = shuffle(due, r).sort(function (a, b) { return p.concepts[a.id].box - p.concepts[b.id].box; });
    var out = due.concat(shuffle(fresh, r));
    return opts.limit ? out.slice(0, opts.limit) : out;
  }

  function ask(concept, r, pick) {         // one question with shuffled options
    var ii = pick && pick.item != null ? pick.item : Math.floor(r() * concept.items.length);
    var vs = concept.items[ii].variants;
    var vi = pick && pick.variant != null ? pick.variant : Math.floor(r() * vs.length);
    var v = vs[vi];
    var options = [{ text: v.correct, ok: true, why: '' }].concat(v.wrong.map(function (w) {
      return { text: w.text, ok: false, why: w.why || '' };
    }));
    return { id: concept.id, section: concept.exam_section, title: concept.title, plain: concept.plain,
             changed: concept.changed || '', item: ii, variant: vi, stem: v.stem,
             options: shuffle(options, r), explain: v.explain || '' };
  }

  function split(n) {                      // questions per section by exam weight, largest remainder
    var out = {}, used = 0, rema = [];
    Object.keys(WEIGHTS).forEach(function (k) {
      var x = n * WEIGHTS[k] / 100; out[k] = Math.floor(x); used += out[k]; rema.push([x - out[k], k]);
    });
    rema.sort(function (a, b) { return b[0] - a[0]; });
    for (var i = 0; used < n; i++, used++) out[rema[i % rema.length][1]]++;
    return out;
  }

  function mock(bank, n, r) {              // a weighted exam; repeats concepts only with new numbers where it can
    var want = split(n), out = [];
    Object.keys(want).forEach(function (k) {
      var sec = Number(k);
      var concepts = shuffle(bank.concepts.filter(function (c) { return c.exam_section === sec; }), r);
      if (!concepts.length) return;
      var piles = concepts.map(function (c) {
        var all = [];
        c.items.forEach(function (it, ii) { it.variants.forEach(function (_, vi) { all.push({ item: ii, variant: vi }); }); });
        return { c: c, picks: shuffle(all, r), at: 0 };
      });
      var got = 0, guard = 0;
      while (got < want[k] && guard < want[k] * 50) {
        var pile = piles[guard++ % piles.length];
        var pk = pile.picks[pile.at % pile.picks.length];
        pile.at++;
        out.push(ask(pile.c, r, pk));
        got++;
      }
    });
    return shuffle(out, r);
  }

  function grade(questions, answers) {     // answers[i] = index of the chosen option, or null
    var by = { 1: [0, 0], 2: [0, 0], 3: [0, 0], 4: [0, 0] }, right = 0;
    questions.forEach(function (q, i) {
      var ok = answers[i] != null && q.options[answers[i]] && q.options[answers[i]].ok;
      if (by[q.section]) { by[q.section][1]++; if (ok) by[q.section][0]++; }
      if (ok) right++;
    });
    var pct = questions.length ? Math.round(100 * right / questions.length) : 0;
    var low = Object.keys(by).filter(function (k) { return by[k][1] && by[k][0] / by[k][1] < 0.7; }).map(Number);
    return { right: right, total: questions.length, pct: pct, by: by, weak: low, ready: pct >= 80 && !low.length };
  }

  function summary(p, bank, day) {
    var secs = {}, tot = { n: 0, seen: 0, solid: 0, mastered: 0, due: 0 }, weakest = [];
    bank.concepts.forEach(function (c) {
      var k = c.exam_section || 0, s = p.concepts[c.id];
      var row = secs[k] || (secs[k] = { n: 0, seen: 0, solid: 0, mastered: 0, due: 0 });
      [row, tot].forEach(function (t) {
        t.n++;
        if (s && s.seen) t.seen++;
        if (s && s.box >= 3) t.solid++;
        if (mastered(s)) t.mastered++;
        if (s && s.box >= 1 && s.due <= day) t.due++;
      });
      if (s && s.seen) weakest.push({ id: c.id, title: c.title, section: k, acc: s.right / s.seen, seen: s.seen, box: s.box,
        confused: Object.keys(s.wrong).sort(function (a, b) { return s.wrong[b] - s.wrong[a]; })[0] || '' });
    });
    weakest.sort(function (a, b) { return a.acc - b.acc || a.box - b.box; });
    var mocks = p.mocks || [], passes = mocks.filter(function (m) { return m.ready && m.total >= 75; }).length;
    return { sections: secs, total: tot, weakest: weakest.slice(0, 10),
             hallOpen: tot.n > 0 && tot.solid / tot.n >= 0.9, mocks: mocks.length, readyMocks: passes, ready: passes >= 2 };
  }

  return { GAPS: GAPS, WEIGHTS: WEIGHTS, KEY: KEY, rng: rng, shuffle: shuffle, dayNumber: dayNumber, blank: blank,
           load: load, save: save, state: state, record: record, mastered: mastered, queue: queue, ask: ask,
           split: split, mock: mock, grade: grade, summary: summary };
});
