// School grid (templates/_school_grid.html). The native selects are the form
// values; this script hides them and lets the player fill each slot from one
// grid of school tiles with conference tabs, a national search and Random.
// Tapping a tile fills the active slot and moves on to the next open one.
// Tapping a slot makes it active so its school can be replaced.
(function () {
  var dataEl = document.getElementById('sg-data');
  if (!dataEl) return;
  var ALL = JSON.parse(dataEl.textContent || '[]');
  var CONF_ORDER = JSON.parse((document.getElementById('sg-confs') || {}).textContent || '[]');
  var SHORT = JSON.parse((document.getElementById('sg-conf-short') || {}).textContent || '{}');
  // A tab shows a short name; a long name with no short form gets initials.
  function shortName(c) {
    if (SHORT[c]) return SHORT[c];
    if (c.length <= 10) return c;
    return c.split(/\s+/).map(function (w) { return /^\d/.test(w) ? w : w.charAt(0).toUpperCase(); }).join('');
  }
  var byName = {}, byKey = {};
  ALL.forEach(function (t) { byName[t.n] = t; byKey[t.k] = t; });

  function lum(hex) {
    var h = (hex || '#333333').replace('#', '');
    if (h.length === 3) h = h.replace(/(.)/g, '$1$1');
    var n = parseInt(h, 16), r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  }
  function paint(el, t) {
    var c1 = (t.c && t.c[0]) || '#3a3f48', c2 = (t.c && t.c[1]) || '#16181d';
    el.style.setProperty('--c1', c1);
    el.style.setProperty('--c2', c2);
    el.style.setProperty('--sg-fg', lum(c1) > 0.62 ? '#121419' : '#ffffff');
  }
  window.sgPaint = paint;
  window.sgSchools = { all: ALL, byName: byName, confOrder: CONF_ORDER };

  document.querySelectorAll('[data-sg]').forEach(function (root) {
    var key = root.dataset.valueKey || 'name';
    var selects = Array.prototype.slice.call(root.querySelectorAll('.sg-native select'));
    var native = root.querySelector('.sg-native');
    var ui = root.querySelector('.sg-ui');
    var slotsEl = root.querySelector('.sg-slots');
    var tabsEl = root.querySelector('.sg-tabs');
    var grid = root.querySelector('.sg-grid');
    var q = root.querySelector('.sg-q');
    var where = root.querySelector('.sg-where');
    var match = root.classList.contains('sg-match');

    // The schools this screen can pick come from the first select's options.
    var pool = [];
    Array.prototype.forEach.call(selects[0].options, function (o) {
      if (!o.value) return;
      var t = key === 'key' ? byKey[o.value] : byName[o.value];
      if (t) pool.push(t);
    });
    function valueOf(t) { return key === 'key' ? t.k : t.n; }
    function schoolAt(i) {
      var v = selects[i].value;
      return v ? (key === 'key' ? byKey[v] : byName[v]) : null;
    }
    var confs = CONF_ORDER.filter(function (c) { return pool.some(function (t) { return t.cf === c; }); });
    pool.forEach(function (t) { if (confs.indexOf(t.cf) < 0) confs.push(t.cf); });

    var active = 0;
    for (var i = 0; i < selects.length; i++) { if (!selects[i].value) { active = i; break; } }
    var first = schoolAt(0) || schoolAt(active);
    var tab = first ? first.cf : confs[0];
    var focusIdx = 0;

    function emit(name, detail) { root.dispatchEvent(new CustomEvent(name, { detail: detail, bubbles: true })); }
    function slotOf(t) {
      for (var i = 0; i < selects.length; i++) if (selects[i].value === valueOf(t)) return i;
      return -1;
    }
    function mark(i) { return selects[i].dataset.short || String(i + 1); }

    function drawSlots() {
      slotsEl.innerHTML = '';
      selects.forEach(function (sel, i) {
        if (match && i === 1) {
          var vs = document.createElement('span');
          vs.className = 'sg-vs';
          vs.setAttribute('aria-hidden', 'true');
          vs.textContent = 'VS';
          slotsEl.appendChild(vs);
        }
        var t = schoolAt(i);
        var b = document.createElement('div');
        b.className = 'sg-slot';
        b.setAttribute('role', 'button');
        b.tabIndex = 0;
        b.setAttribute('aria-pressed', i === active ? 'true' : 'false');
        b.setAttribute('aria-label', sel.dataset.label + ': ' + (t ? t.n : 'open') + (i === active ? ', picking now' : ''));
        var mk = document.createElement('span');
        mk.className = 'sg-slot-mark';
        mk.textContent = mark(i);
        var chip = document.createElement('span');
        chip.className = 'sg-slot-chip';
        if (t) { paint(chip, t); chip.textContent = t.a; }
        else { chip.style.setProperty('--c1', '#1d2027'); chip.style.setProperty('--c2', '#1d2027'); chip.style.setProperty('--sg-fg', '#80868f'); chip.textContent = '?'; }
        var tx = document.createElement('span');
        tx.className = 'sg-slot-text';
        var sm = document.createElement('small');
        sm.textContent = sel.dataset.label.toUpperCase();
        var nm = document.createElement('b');
        nm.textContent = t ? t.n : (i === active ? 'Pick a school below' : 'Open');
        if (!t) nm.className = 'open';
        tx.append(sm, nm);
        if (match) {
          b.append(chip, mk, tx);
          if (t) {
            var sub = document.createElement('span');
            sub.textContent = [t.m, t.cf].filter(Boolean).join(' · ');
            tx.appendChild(sub);
            if (t.r && t.r.length) {
              var dl = document.createElement('dl');
              dl.className = 'sg-rates';
              t.r.forEach(function (r) {
                var d = document.createElement('div');
                var dt = document.createElement('dt'); dt.textContent = r[0];
                var bar = document.createElement('i'); var fill = document.createElement('b');
                fill.style.width = Math.max(0, Math.min(100, (r[1] - 40) / 59 * 100)) + '%';
                bar.appendChild(fill);
                var dd = document.createElement('dd'); dd.textContent = r[1];
                d.append(dt, bar, dd);
                dl.appendChild(d);
              });
              b.appendChild(dl);
            }
          }
        } else {
          b.append(mk, chip, tx);
        }
        if (t && !sel.dataset.req) {
          var x = document.createElement('button');
          x.type = 'button';
          x.className = 'sg-clear';
          x.setAttribute('aria-label', 'Clear ' + sel.dataset.label);
          x.textContent = '×';
          x.addEventListener('click', function (e) {
            e.stopPropagation();
            sel.value = '';
            active = i;
            changed();
          });
          b.appendChild(x);
        }
        function pick() { active = i; if (t) { tab = t.cf; q.value = ''; } draw(); emit('sg-focus', { school: t ? t.n : null }); }
        b.addEventListener('click', pick);
        b.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
        slotsEl.appendChild(b);
      });
    }

    function drawTabs() {
      tabsEl.innerHTML = '';
      var picked = {};
      selects.forEach(function (s, i) { var t = schoolAt(i); if (t) picked[t.cf] = (picked[t.cf] || 0) + 1; });
      ['', ].concat(confs).forEach(function (c) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'sg-tab';
        b.setAttribute('role', 'tab');
        b.setAttribute('aria-selected', (!q.value && c === tab) ? 'true' : 'false');
        b.textContent = c ? shortName(c) : 'All';
        if (c) { b.title = c; b.setAttribute('aria-label', c + (picked[c] ? ', ' + picked[c] + ' picked' : '')); }
        if (c && picked[c]) {
          var n = document.createElement('i');
          n.textContent = picked[c];
          n.setAttribute('aria-label', picked[c] + ' picked');
          b.appendChild(n);
        }
        b.addEventListener('click', function () { tab = c; q.value = ''; focusIdx = 0; drawGrid(); drawTabs(); });
        tabsEl.appendChild(b);
      });
      var on = tabsEl.querySelector('[aria-selected="true"]');
      if (on && on.scrollIntoView) {
        var l = on.offsetLeft - tabsEl.clientWidth / 2 + on.clientWidth / 2;
        tabsEl.scrollLeft = Math.max(0, l);
      }
    }

    function shown() {
      var term = q.value.trim().toLowerCase();
      if (term) {
        return pool.filter(function (t) {
          return (t.n + ' ' + t.a + ' ' + t.m + ' ' + t.ci + ' ' + t.st).toLowerCase().indexOf(term) >= 0;
        });
      }
      return pool.filter(function (t) { return !tab || t.cf === tab; });
    }

    function drawGrid() {
      var list = shown();
      grid.innerHTML = '';
      var term = q.value.trim();
      if (term) where.textContent = list.length + (list.length === 1 ? ' school matches ' : ' schools match ') + '“' + term + '” across the league.';
      else if (tab) where.textContent = tab + ', ' + list.length + ' schools. Picking for ' + selects[active].dataset.label.toLowerCase() + '.';
      else where.textContent = 'All ' + list.length + ' schools. Picking for ' + selects[active].dataset.label.toLowerCase() + '.';
      if (!list.length) {
        var e = document.createElement('p');
        e.className = 'sg-empty';
        e.textContent = 'No school matches that search.';
        grid.appendChild(e);
        return;
      }
      if (focusIdx >= list.length) focusIdx = list.length - 1;
      list.forEach(function (t, idx) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'sg-tile';
        b.setAttribute('role', 'option');
        paint(b, t);
        var at = slotOf(t);
        b.setAttribute('aria-selected', at >= 0 ? 'true' : 'false');
        b.setAttribute('aria-label', t.n + (at >= 0 ? ', ' + selects[at].dataset.label : '') + ', ' + t.cf);
        b.tabIndex = idx === focusIdx ? 0 : -1;
        var mk = document.createElement('span'); mk.className = 'mk'; mk.textContent = at >= 0 ? mark(at) : '';
        var ab = document.createElement('span'); ab.className = 'ab'; ab.textContent = t.a;
        var nm = document.createElement('span'); nm.className = 'nm';
        var s = document.createElement('span'); s.textContent = t.n; nm.appendChild(s);
        b.append(mk, ab, nm);
        b.title = t.n;
        b.addEventListener('click', function () {
          focusIdx = idx;
          // A pick from the national search lands on that school's conference.
          if (q.value) { q.value = ''; tab = t.cf; focusIdx = 0; }
          choose(t);
        });
        b.addEventListener('mouseenter', function () { emit('sg-focus', { school: t.n }); });
        b.addEventListener('focus', function () { focusIdx = idx; emit('sg-focus', { school: t.n }); });
        b.addEventListener('keydown', function (e) { keys(e, idx, list.length); });
        grid.appendChild(b);
      });
    }
    grid.addEventListener('mouseleave', function () { emit('sg-focus', { school: null }); });

    function cols() {
      var tiles = grid.querySelectorAll('.sg-tile');
      if (tiles.length < 2) return 1;
      var top = tiles[0].offsetTop, n = 0;
      for (var i = 0; i < tiles.length && tiles[i].offsetTop === top; i++) n++;
      return Math.max(1, n);
    }
    function keys(e, idx, len) {
      var step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols(), ArrowUp: -cols(), Home: -idx, End: len - 1 - idx }[e.key];
      if (step === undefined) return;
      e.preventDefault();
      var n = Math.max(0, Math.min(len - 1, idx + step));
      var tiles = grid.querySelectorAll('.sg-tile');
      tiles[idx].tabIndex = -1;
      tiles[n].tabIndex = 0;
      focusIdx = n;
      tiles[n].focus();
    }

    function choose(t) {
      var at = slotOf(t);
      if (at === active) { emit('sg-focus', { school: t.n }); return; }
      if (at >= 0) selects[at].value = '';  // a school sits in one slot only
      selects[active].value = valueOf(t);
      // Move on to the next open slot, if there is one.
      var moved = false;
      for (var k = 1; k <= selects.length; k++) {
        var j = (active + k) % selects.length;
        if (!selects[j].value) { active = j; moved = true; break; }
      }
      // In a matchup the next tap goes to the other side.
      if (!moved && match) active = (active + 1) % selects.length;
      changed(t);
    }

    function randomFrom(list) {
      var open = list.filter(function (t) { return slotOf(t) < 0; });
      if (!open.length) return null;
      return open[Math.floor(Math.random() * open.length)];
    }
    root.querySelector('.sg-random').addEventListener('click', function () {
      var t = randomFrom(shown().length ? shown() : pool);
      if (!t) return;
      choose(t);
    });
    var ra = root.querySelector('.sg-random-all');
    if (ra) ra.addEventListener('click', function () {
      selects.forEach(function (s) { s.value = ''; });
      selects.forEach(function (s, i) { var t = randomFrom(pool); if (t) s.value = valueOf(t); });
      active = 0;
      changed();
    });

    q.addEventListener('input', function () { focusIdx = 0; drawGrid(); drawTabs(); });
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        e.preventDefault();
        var list = shown();
        if (list.length === 1) { q.value = ''; tab = list[0].cf; choose(list[0]); }
        else { var f = grid.querySelector('.sg-tile'); if (f) f.focus(); }
      } else if (e.key === 'Escape') { q.value = ''; drawGrid(); drawTabs(); }
    });

    function draw() { drawSlots(); drawTabs(); drawGrid(); }
    function changed(t) {
      selects.forEach(function (s) { s.dispatchEvent(new Event('change', { bubbles: true })); });
      draw();
      emit('sg-change', { schools: selects.map(function (s, i) { var x = schoolAt(i); return x ? x.n : null; }), picked: t ? t.n : null });
    }
    // Let a page select a school in this grid (for example from a preview).
    root.sgChoose = function (name) { var t = byName[name]; if (t) { tab = t.cf; q.value = ''; choose(t); } };

    // Required slots are checked here, since the browser cannot point at a
    // hidden select.
    selects.forEach(function (s) { if (s.required) { s.dataset.req = '1'; s.required = false; } });
    var form = root.closest('form');
    if (form) form.addEventListener('submit', function (e) {
      for (var i = 0; i < selects.length; i++) {
        if (selects[i].dataset.req && !selects[i].value) {
          e.preventDefault();
          active = i;
          draw();
          where.textContent = 'Pick a school for ' + selects[i].dataset.label.toLowerCase() + ' first.';
          root.scrollIntoView({ block: 'start' });
          var f = grid.querySelector('.sg-tile');
          if (f) f.focus({ preventScroll: true });
          return;
        }
      }
    });

    native.hidden = true;
    native.style.display = 'none';
    ui.hidden = false;
    draw();
    emit('sg-change', { schools: selects.map(function (s, i) { var x = schoolAt(i); return x ? x.n : null; }), picked: null });
  });
})();
