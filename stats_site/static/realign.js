// Conference realignment board (templates/_realign.html). The hidden
// conf__<school> inputs are the form values; this script keeps them in step
// with a board of conference columns. Tap schools to select them anywhere on
// the board, then press Move here on a column, or swap two schools.
(function () {
  document.querySelectorAll('[data-rl]').forEach(function (root) {
    var MIN = +root.dataset.min || 8, MAX = +root.dataset.max || 20;
    var src = JSON.parse(root.querySelector('.rl-confs').textContent || '[]');
    var TIERS = JSON.parse((root.querySelector('.rl-tiers') || {}).textContent || '{}');
    var fields = root.querySelector('.rl-fields');
    var ui = root.querySelector('.rl-ui');
    var board = root.querySelector('.rl-board');
    var status = root.querySelector('.rl-status');
    var dock = root.querySelector('.rl-dock');
    var swapBtn = root.querySelector('.rl-swap');
    var clearBtn = root.querySelector('.rl-clear');
    var q = root.querySelector('.rl-q');
    var newName = root.querySelector('.rl-new-name');
    var form = root.closest('form');

    var order = [], info = {}, home = {}, sel = {}, open = {}, note = '';
    src.forEach(function (c) {
      order.push(c.name);
      c.teams.forEach(function (t) { info[t.n] = t; home[t.n] = c.name; });
    });
    if (root.dataset.focus) open[root.dataset.focus] = true;

    function members(conf) {
      return Object.keys(home).filter(function (t) { return home[t] === conf; }).sort();
    }
    function picked() { return Object.keys(sel); }
    function badConfs() {
      return order.filter(function (c) { var n = members(c).length; return n > 0 && (n < MIN || n > MAX); });
    }
    function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
    function chipColors(e, t) {
      var c = t.c || ['#3a3f48', '#16181d'];
      e.style.setProperty('--c1', c[0] || '#3a3f48');
      e.style.setProperty('--c2', c[1] || '#16181d');
    }

    function drawBoard() {
      var focusName = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.school : null;
      var term = q.value.trim().toLowerCase();
      var sels = picked();
      board.innerHTML = '';
      order.forEach(function (conf) {
        var names = members(conf), n = names.length;
        var col = el('section', 'rl-col');
        col.setAttribute('aria-label', conf);
        var bad = n > 0 && (n < MIN || n > MAX);
        if (bad || (n === 0)) col.classList.toggle('bad', bad);
        var hasFound = term && names.some(function (t) { return t.toLowerCase().indexOf(term) >= 0; });
        if (open[conf] || hasFound || names.some(function (t) { return sel[t]; })) col.classList.add('open');

        var head = el('div', 'rl-head');
        var tg = el('button', 'rl-toggle', '▾');
        tg.type = 'button';
        tg.setAttribute('aria-label', (col.classList.contains('open') ? 'Hide ' : 'Show ') + conf);
        tg.addEventListener('click', function () { open[conf] = !col.classList.contains('open'); drawBoard(); });
        var nm = el('input', 'rl-name');
        nm.type = 'text'; nm.value = conf; nm.setAttribute('aria-label', 'Conference name');
        nm.addEventListener('change', function () { rename(conf, nm.value); });
        nm.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); nm.blur(); } });
        head.append(tg, nm);
        if (TIERS[conf]) { var ti = el('span', 'rl-tier', 'T' + TIERS[conf]); ti.title = 'Talent tier ' + TIERS[conf] + ' of 5'; head.appendChild(ti); }
        var ct = el('span', 'rl-count', String(n)); ct.setAttribute('aria-label', n + ' schools'); head.appendChild(ct);
        col.appendChild(head);

        if (bad) col.appendChild(el('p', 'rl-warn', n < MIN ? 'Needs ' + (MIN - n) + ' more' : (n - MAX) + ' over the limit of ' + MAX));

        var incoming = sels.filter(function (t) { return home[t] !== conf; });
        if (incoming.length) {
          var here = el('button', 'rl-here', 'Move ' + incoming.length + (incoming.length === 1 ? ' school' : ' schools') + ' here');
          here.type = 'button';
          here.setAttribute('aria-label', 'Move ' + incoming.length + ' selected to ' + conf);
          here.addEventListener('click', function () {
            incoming.forEach(function (t) { home[t] = conf; delete sel[t]; });
            note = incoming.length === 1 ? incoming[0] + ' moved to ' + conf + '.' : incoming.length + ' schools moved to ' + conf + '.';
            open[conf] = true;
            changed();
          });
          col.appendChild(here);
        }

        if (!names.length) col.appendChild(el('p', 'rl-empty', 'Empty. Move schools in, or leave it empty to drop it.'));
        else {
          var ul = el('ul', 'rl-rows');
          names.forEach(function (t) {
            var m = info[t] || {};
            var li = el('li');
            var b = el('button', 'rl-row');
            b.type = 'button';
            b.dataset.school = t;
            b.setAttribute('aria-pressed', sel[t] ? 'true' : 'false');
            if (term && t.toLowerCase().indexOf(term) >= 0) b.classList.add('found');
            var chip = el('i', 'rl-chip'); chipColors(chip, m);
            b.append(chip, el('span', null, t), el('small', null, m.s || ''));
            b.addEventListener('click', function () {
              if (sel[t]) delete sel[t]; else sel[t] = true;
              note = '';
              drawBoard(); drawDock();
            });
            li.appendChild(b);
            ul.appendChild(li);
          });
          col.appendChild(ul);
        }
        board.appendChild(col);
      });
      if (focusName) {
        var again = board.querySelector('.rl-row[data-school="' + (window.CSS && CSS.escape ? CSS.escape(focusName) : focusName) + '"]');
        if (again) again.focus({ preventScroll: true });
      }
    }

    function swapPair() {
      var s = picked();
      return s.length === 2 && home[s[0]] !== home[s[1]] ? s : null;
    }
    function drawDock() {
      var s = picked(), bad = badConfs(), pair = swapPair();
      swapBtn.hidden = !pair;
      if (pair) swapBtn.textContent = 'Swap ' + pair[0] + ' and ' + pair[1];
      clearBtn.hidden = !s.length;
      dock.classList.toggle('on', s.length > 0);
      var used = order.filter(function (c) { return members(c).length; }).length;
      var msg;
      if (pair) msg = '2 schools selected. Swap them, or press Move here on the conference they should both join.';
      else if (s.length) msg = s.length + (s.length === 1 ? ' school selected. ' : ' schools selected. ') + 'Press Move here on the conference they should join.';
      else if (bad.length) msg = 'Fix before starting: ' + bad.map(function (c) { return c + ' has ' + members(c).length; }).join(', ') + '. Each conference needs ' + MIN + ' to ' + MAX + '.';
      else msg = (note ? note + ' ' : '') + used + ' conferences, ' + Object.keys(home).length + ' schools, all within ' + MIN + ' to ' + MAX + '.';
      status.textContent = msg;
      status.classList.toggle('bad', !s.length && bad.length > 0);
    }

    function writeFields() {
      fields.innerHTML = '';
      Object.keys(home).forEach(function (t) {
        var inp = document.createElement('input');
        inp.type = 'hidden'; inp.name = 'conf__' + t; inp.value = home[t];
        fields.appendChild(inp);
      });
      root.dispatchEvent(new CustomEvent('rl-change', { bubbles: true }));
    }
    function changed() { drawBoard(); drawDock(); writeFields(); }

    function rename(old, raw) {
      var nu = raw.trim().replace(/\s+/g, ' ');
      if (!nu || nu === old) { drawBoard(); return; }
      if (order.indexOf(nu) >= 0) { note = 'There is already a conference named ' + nu + '.'; drawBoard(); drawDock(); return; }
      order[order.indexOf(old)] = nu;
      Object.keys(home).forEach(function (t) { if (home[t] === old) home[t] = nu; });
      if (TIERS[old]) TIERS[nu] = TIERS[old];
      if (open[old]) open[nu] = true;
      note = old + ' is now ' + nu + '.';
      changed();
    }

    swapBtn.addEventListener('click', function () {
      var pair = swapPair(); if (!pair) return;
      var a = home[pair[0]];
      home[pair[0]] = home[pair[1]];
      home[pair[1]] = a;
      sel = {};
      note = pair[0] + ' and ' + pair[1] + ' swapped.';
      changed();
    });
    clearBtn.addEventListener('click', function () { sel = {}; note = ''; drawBoard(); drawDock(); });

    q.addEventListener('input', function () {
      drawBoard();
      var f = board.querySelector('.rl-row.found');
      if (f) f.scrollIntoView({ block: 'nearest' });
    });
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        e.preventDefault();
        var f = board.querySelectorAll('.rl-row.found');
        if (f.length === 1) { f[0].click(); q.value = ''; drawBoard(); }
        else if (f.length) f[0].focus();
      }
    });

    function addConf() {
      var nu = newName.value.trim().replace(/\s+/g, ' ');
      if (!nu) { newName.focus(); return; }
      if (order.indexOf(nu) >= 0) { note = 'There is already a conference named ' + nu + '.'; drawDock(); return; }
      order.push(nu);
      open[nu] = true;
      newName.value = '';
      var s = picked();
      if (s.length) { s.forEach(function (t) { home[t] = nu; }); sel = {}; note = nu + ' added with ' + s.length + (s.length === 1 ? ' school.' : ' schools.'); }
      else note = nu + ' added. Select schools and press Move here on it. It needs ' + MIN + '.';
      changed();
      var cols = board.querySelectorAll('.rl-col');
      cols[cols.length - 1].scrollIntoView({ block: 'nearest' });
    }
    root.querySelector('.rl-new-add').addEventListener('click', addConf);
    newName.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); addConf(); } });

    if (form) {
      form.addEventListener('submit', function (e) {
        if (badConfs().length) {
          e.preventDefault();
          var d = root.closest('details');
          if (d) d.open = true;
          sel = {};
          drawDock();
          status.focus();
          status.scrollIntoView({ block: 'center' });
        }
      });
    }

    ui.hidden = false;
    drawBoard();
    drawDock();
  });
})();
