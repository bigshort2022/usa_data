/* Exam Hall: plain exam-format practice on top of engine.js.
   SIEHALL.open(app, onClose) where app = { bank, P, save(), day(), rng }. Builds its own DOM. */
(function () {
  'use strict';
  var CSS = [
    '.hall{position:fixed;inset:0;z-index:50;overflow:auto;background:#070b16;color:#eef2ff;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}',
    '.hall *{box-sizing:border-box}',
    '.hall-in{max-width:820px;margin:0 auto;padding:18px 16px 60px}',
    '.hall-top{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:14px}',
    '.hall-top h1{font-size:22px;margin:0 auto 0 0}',
    '.hall button{font:inherit;border-radius:8px;border:1px solid rgba(140,170,255,.35);background:transparent;color:#eef2ff;padding:8px 14px;cursor:pointer}',
    '.hall button.on,.hall button.go{background:#e6c35c;color:#0b1020;border-color:#e6c35c;font-weight:700}',
    '.hall button:disabled{opacity:.55;cursor:default}',
    '.hall .card{background:rgba(16,24,48,.9);border:1px solid rgba(140,170,255,.28);border-radius:14px;padding:16px 18px;margin-bottom:12px}',
    '.hall .tag{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#e6c35c}',
    '.hall .stem{font-size:19px;font-weight:650;margin:6px 0 12px}',
    '.hall .opt{display:flex;gap:10px;width:100%;text-align:left;margin:6px 0;padding:10px 12px}',
    '.hall .opt b{flex:none;width:24px;height:24px;line-height:24px;text-align:center;border-radius:6px;background:#26345e}',
    '.hall .opt.pick{border-color:#e6c35c;background:rgba(230,195,92,.12)}',
    '.hall .opt.good{border-color:#57e3a0;background:rgba(87,227,160,.14)}',
    '.hall .opt.bad{border-color:#ff6b7a;background:rgba(255,107,122,.14)}',
    '.hall .fb p{margin:6px 0}.hall .fb .k{color:#9fb0d8;font-size:13px;display:block}',
    '.hall .dim{color:#9fb0d8;font-size:14px}',
    '.hall .row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px}',
    '.hall table{width:100%;border-collapse:collapse;font-size:14px}',
    '.hall td,.hall th{text-align:left;padding:6px 8px;border-bottom:1px solid rgba(140,170,255,.2);vertical-align:top}',
    '.hall .good-t{color:#57e3a0}.hall .bad-t{color:#ff6b7a}',
    '.hall .timer{font-variant-numeric:tabular-nums;font-weight:700;margin-left:auto}'
  ].join('\n');
  var NAMES = { 1: '1 Capital markets', 2: '2 Products and risks', 3: '3 Trading and accounts', 4: '4 Regulation', 0: 'Off-syllabus' };
  var LET = ['A', 'B', 'C', 'D'];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function add(parent) { for (var i = 1; i < arguments.length; i++) if (arguments[i]) parent.appendChild(arguments[i]); return parent; }
  function btn(text, cls, fn) { var b = el('button', cls, text); b.type = 'button'; b.onclick = fn; return b; }
  function para(label, text) { var p = el('p'); add(p, el('span', 'k', label)); p.appendChild(document.createTextNode(text)); return p; }

  function open(app, onClose) {
    var SIE = window.SIE, timer = null, keyFn = null;
    if (!document.getElementById('hall-css')) { var st = el('style'); st.id = 'hall-css'; st.textContent = CSS; document.head.appendChild(st); }
    var root = el('div', 'hall'), inner = el('div', 'hall-in'), top = el('div', 'hall-top'), body = el('div');
    root.setAttribute('role', 'dialog'); root.setAttribute('aria-label', 'Exam Hall');
    var tabs = {};
    function tab(name, label, fn) { tabs[name] = btn(label, '', function () { go(name, fn); }); return tabs[name]; }
    function go(name, fn) {
      stopTimer(); setKeys(null);
      Object.keys(tabs).forEach(function (k) { tabs[k].className = k === name ? 'on' : ''; });
      body.textContent = ''; fn();
    }
    function stopTimer() { if (timer) { clearInterval(timer); timer = null; } }
    function setKeys(fn) { if (keyFn) document.removeEventListener('keydown', keyFn, true); keyFn = fn; if (fn) document.addEventListener('keydown', fn, true); }
    function close() { stopTimer(); setKeys(null); root.remove(); if (onClose) onClose(); }
    add(top, el('h1', '', 'Exam Hall'), tab('review', 'Review', review), tab('mock', 'Mock exam', mockSetup),
        tab('progress', 'Progress', progress), btn('Back', '', close));
    add(inner, top, body); root.appendChild(inner); document.body.appendChild(root);

    /* ---------- one question, shown and marked ---------- */
    function questionCard(q, head, onAnswer) {
      var card = el('div', 'card'), t0 = performance.now(), done = false, buttons = [];
      add(card, el('div', 'tag', head), el('div', 'stem', q.stem));
      var fb = el('div', 'fb');
      q.options.forEach(function (o, i) {
        var b = btn('', 'opt', function () { choose(i); });
        add(b, el('b', '', LET[i]), el('span', '', o.text));
        buttons.push(b); card.appendChild(b);
      });
      card.appendChild(fb);
      function choose(i) {
        if (done) return; done = true;
        var o = q.options[i];
        buttons.forEach(function (b, k) { b.disabled = true; if (q.options[k].ok) b.className = 'opt good'; });
        if (!o.ok) buttons[i].className = 'opt bad';
        add(fb, el('p', o.ok ? 'good-t' : 'bad-t', o.ok ? 'Correct.' : 'Not quite. The answer is ' + LET[q.options.findIndex(function (x) { return x.ok; })] + '.'));
        if (!o.ok && o.why) fb.appendChild(para('Why your choice is wrong', o.why));
        if (q.explain) fb.appendChild(para('Why the answer is right', q.explain));
        if (q.plain) fb.appendChild(para('In plain words', q.plain));
        if (q.changed) fb.appendChild(para('Rule change to know', q.changed));
        onAnswer(o.ok, performance.now() - t0, o.ok ? '' : o.text, card);
      }
      return { card: card, choose: choose };
    }

    /* ---------- review: due concepts, then new ones ---------- */
    function review() {
      var day = app.day(), list = SIE.queue(app.P, app.bank, day, { rng: app.rng });
      var dueN = list.filter(function (c) { var s = app.P.concepts[c.id]; return s && s.box > 0; }).length;
      if (!list.length) {
        add(body, add(el('div', 'card'), el('div', 'stem', 'Nothing is due today.'),
          el('p', 'dim', 'Every concept you have seen is scheduled for a later day. Sit a mock exam, or come back tomorrow.')));
        return;
      }
      add(body, el('p', 'dim', dueN + ' due for review, ' + (list.length - dueN) + ' new. Due concepts come first, weakest first.'));
      var c = list[0], q = SIE.ask(c, app.rng);
      var qc = questionCard(q, NAMES[c.exam_section || 0], function (ok, ms, wrongText, card) {
        SIE.record(app.P, c.id, ok, day, ms, wrongText); app.save();
        var s = app.P.concepts[c.id];
        add(card, add(el('div', 'row'), btn('Next', 'go', function () { go('review', review); }),
          el('span', 'dim', ok ? 'Next review in ' + (s.due - day) + ' day' + (s.due - day === 1 ? '' : 's') + '.' : 'Back to the start of the schedule; it returns today.')));
        card.querySelector('button.go').focus();
      });
      body.appendChild(qc.card);
      setKeys(function (e) { var n = '1234'.indexOf(e.key); if (n >= 0 && n < 4) { qc.choose(n); e.preventDefault(); } });
    }

    /* ---------- mock exam ---------- */
    function mockSetup() {
      var card = el('div', 'card');
      add(card, el('div', 'stem', 'Sit a timed exam in plain exam format'),
        el('p', '', 'Questions are drawn by exam weight: 16% capital markets, 44% products and risks, 31% trading and accounts, 9% regulation. No feedback until you submit.'),
        el('p', 'dim', 'This bank has ' + app.bank.concepts.length + ' concepts, so a long exam repeats concepts, with different numbers where it can. The real exam needs 70. The ready signal here is 80 overall with no section under 70, twice, on the full-length exam.'),
        add(el('div', 'row'), btn('Quick: 25 questions, 35 minutes', 'go', function () { run(25, 35); }),
          btn('Full: 80 questions, 1 hour 45 minutes', '', function () { run(80, 105); })));
      body.appendChild(card);
    }
    function run(n, minutes) {
      var qs = SIE.mock(app.bank, n, app.rng), ans = qs.map(function () { return null; }), at = 0;
      var ends = Date.now() + minutes * 60000, confirming = false;
      body.textContent = '';
      var bar = el('div', 'row'), where = el('span', 'tag'), clock = el('span', 'timer'), card = el('div', 'card'), nav = el('div', 'row');
      add(bar, where, clock); add(body, bar, card, nav);
      function tick() {
        var left = Math.max(0, ends - Date.now()), m = Math.floor(left / 60000), s = Math.floor(left % 60000 / 1000);
        clock.textContent = m + ':' + (s < 10 ? '0' : '') + s + ' left';
        if (left <= 0) finish();
      }
      function draw() {
        var q = qs[at];
        where.textContent = 'Question ' + (at + 1) + ' of ' + n + ' · ' + ans.filter(function (a) { return a != null; }).length + ' answered';
        card.textContent = ''; card.appendChild(el('div', 'stem', q.stem));
        q.options.forEach(function (o, i) {
          var b = btn('', 'opt' + (ans[at] === i ? ' pick' : ''), function () { ans[at] = i; draw(); });
          add(b, el('b', '', LET[i]), el('span', '', o.text)); card.appendChild(b);
        });
        nav.textContent = '';
        var prev = btn('Previous', '', function () { at--; confirming = false; draw(); }); prev.disabled = at === 0;
        var next = btn('Next', 'go', function () { at++; confirming = false; draw(); }); next.disabled = at === n - 1;
        var open = ans.filter(function (a) { return a == null; }).length;
        var sub = btn(confirming ? 'Yes, submit' + (open ? ' with ' + open + ' unanswered' : '') : 'Submit exam', confirming ? 'go' : '',
          function () { if (confirming) finish(); else { confirming = true; draw(); } });
        add(nav, prev, next, sub);
      }
      function finish() {
        stopTimer(); setKeys(null);
        var g = SIE.grade(qs, ans), day = app.day();
        qs.forEach(function (q, i) { if (ans[i] != null) SIE.record(app.P, q.id, q.options[ans[i]].ok, day, null, q.options[ans[i]].ok ? '' : q.options[ans[i]].text); });
        app.P.mocks.push({ day: day, total: g.total, right: g.right, pct: g.pct, by: g.by, ready: g.ready });
        app.save(); result(qs, ans, g);
      }
      setKeys(function (e) {
        var k = '1234'.indexOf(e.key);
        if (k >= 0) { ans[at] = k; draw(); e.preventDefault(); }
        else if (e.key === 'ArrowRight' && at < n - 1) { at++; confirming = false; draw(); }
        else if (e.key === 'ArrowLeft' && at > 0) { at--; confirming = false; draw(); }
      });
      draw(); tick(); timer = setInterval(tick, 1000);
    }
    function result(qs, ans, g) {
      body.textContent = '';
      var card = el('div', 'card');
      add(card, el('div', 'stem', 'Score: ' + g.right + ' of ' + g.total + ', ' + g.pct + '%'),
        el('p', g.pct >= 70 ? 'good-t' : 'bad-t', g.pct >= 70 ? 'Above the 70 passing line.' : 'Below the 70 passing line.'),
        el('p', 'dim', g.ready ? (g.total >= 75 ? 'This counts as one of the two ready results.' : 'Strong, but only the full-length exam counts toward the ready signal.')
          : 'Not a ready result: that needs 80 overall and no section under 70.'));
      var t = el('table'), tb = el('tbody');
      [1, 2, 3, 4].forEach(function (k) {
        var r = g.by[k], pct = r[1] ? Math.round(100 * r[0] / r[1]) : 0, tr = el('tr');
        add(tr, el('td', '', NAMES[k]), el('td', '', r[0] + ' of ' + r[1]), el('td', pct >= 70 ? 'good-t' : 'bad-t', pct + '%')); tb.appendChild(tr);
      });
      t.appendChild(tb); card.appendChild(t); body.appendChild(card);
      var missed = qs.map(function (q, i) { return { q: q, a: ans[i] }; }).filter(function (x) { return x.a == null || !x.q.options[x.a].ok; });
      if (missed.length) body.appendChild(el('p', 'dim', missed.length + ' to review:'));
      missed.forEach(function (x) {
        var c = el('div', 'card'), right = x.q.options.filter(function (o) { return o.ok; })[0];
        add(c, el('div', 'tag', NAMES[x.q.section || 0]), el('div', 'stem', x.q.stem));
        if (x.a == null) c.appendChild(para('Your answer', 'None'));
        else { c.appendChild(para('Your answer', x.q.options[x.a].text)); if (x.q.options[x.a].why) c.appendChild(para('Why it is wrong', x.q.options[x.a].why)); }
        c.appendChild(para('Correct answer', right.text));
        if (x.q.explain) c.appendChild(para('Why', x.q.explain));
        body.appendChild(c);
      });
      add(body, add(el('div', 'row'), btn('Another exam', 'go', function () { go('mock', mockSetup); }), btn('See progress', '', function () { go('progress', progress); })));
    }

    /* ---------- progress ---------- */
    function progress() {
      var s = SIE.summary(app.P, app.bank, app.day());
      var card = el('div', 'card');
      add(card, el('div', 'stem', s.ready ? 'Ready signal reached' : 'Not ready yet'),
        el('p', 'dim', 'Ready means two full-length exams at 80 or better with no section under 70. So far: ' + s.readyMocks + ' of 2, from ' + s.mocks + ' exam' + (s.mocks === 1 ? '' : 's') + ' sat. It is a signal, not a guarantee.'));
      var t = el('table'), th = el('tr'), tb = el('tbody');
      ['Exam section', 'Concepts', 'Seen', 'Solid', 'Mastered', 'Due now'].forEach(function (h) { th.appendChild(el('th', '', h)); });
      tb.appendChild(th);
      function row(name, r) { var tr = el('tr'); add(tr, el('td', '', name), el('td', '', r.n), el('td', '', r.seen), el('td', '', r.solid), el('td', '', r.mastered), el('td', '', r.due)); tb.appendChild(tr); }
      Object.keys(s.sections).sort().forEach(function (k) { row(NAMES[k], s.sections[k]); });
      row('All', s.total);
      t.appendChild(tb); card.appendChild(t);
      card.appendChild(el('p', 'dim', 'Solid: right three times in a row. Mastered: right on three different days, each inside a minute.'));
      body.appendChild(card);
      if (s.weakest.length) {
        var w = el('div', 'card'), wt = el('table'), wb = el('tbody'), h = el('tr');
        w.appendChild(el('div', 'stem', 'Weakest concepts'));
        ['Concept', 'Right', 'Answer you pick by mistake'].forEach(function (x) { h.appendChild(el('th', '', x)); }); wb.appendChild(h);
        s.weakest.forEach(function (x) { var tr = el('tr'); add(tr, el('td', '', x.title), el('td', '', Math.round(x.acc * 100) + '% of ' + x.seen), el('td', '', x.confused)); wb.appendChild(tr); });
        wt.appendChild(wb); w.appendChild(wt); body.appendChild(w);
      }
      var armed = false, reset = btn('Reset all progress', '', function () {
        if (!armed) { armed = true; reset.textContent = 'Click again to erase everything'; return; }
        app.P.concepts = {}; app.P.mocks = []; app.save(); go('progress', progress);
      });
      add(body, add(el('div', 'row'), reset, el('span', 'dim', app.saved === false ? 'This browser is not saving progress; it lasts only until the page closes.' : 'Progress is saved in this browser only.')));
    }

    go('review', review);
    return { close: close };
  }

  window.SIEHALL = { open: open };
})();
