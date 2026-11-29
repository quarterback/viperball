/* Game page: the tabs, the copy button and the field tape.
   Plain script, no build step. The tape reads the JSON the route embeds in
   #tape-data: plays (one per snap, split into clock, situation, headline,
   sentence and details) and drives. Player spots are drawn from a fixed
   formation (OFF and DEF below, from the design canvas) around the line of
   scrimmage and the hash the engine recorded for the snap. */
(function () {
  'use strict';

  /* ── Tabs ─────────────────────────────────────────────── */
  var tablist = document.querySelector('.gm-tabs[role=tablist]');
  var tabs = tablist ? Array.prototype.slice.call(tablist.querySelectorAll('[role=tab]')) : [];
  function panelOf(tab) { return document.getElementById(tab.getAttribute('aria-controls')); }
  function nameOf(tab) { return tab.id.replace(/^tab-/, ''); }
  function show(name, focus) {
    var hit = null;
    tabs.forEach(function (t) {
      var on = nameOf(t) === name;
      if (on) hit = t;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      var p = panelOf(t);
      if (p) p.hidden = !on;
    });
    if (hit && focus) hit.focus();
    if (name === 'field' && tape) tape.draw();
    return !!hit;
  }
  function fromHash(scroll) {
    var h = (location.hash || '').slice(1);
    if (!h) return false;
    var m = /^field-(\d+)$/.exec(h);
    if (m && tape) { show('field'); tape.go(+m[1]); scrollToTabs(); return true; }
    if (show(h)) { if (scroll) scrollToTabs(); return true; }
    var el = document.getElementById(h);
    if (el) {
      var panel = el.closest('[role=tabpanel]');
      if (panel) { show(panel.id.replace(/^panel-/, '')); el.scrollIntoView(); return true; }
    }
    return false;
  }
  function scrollToTabs() { if (tablist) tablist.scrollIntoView({ block: 'start' }); }
  if (tabs.length) {
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () {
        show(nameOf(t));
        if (history.replaceState) history.replaceState(null, '', '#' + nameOf(t));
      });
      t.addEventListener('keydown', function (e) {
        var j = null;
        if (e.key === 'ArrowRight') j = (i + 1) % tabs.length;
        else if (e.key === 'ArrowLeft') j = (i - 1 + tabs.length) % tabs.length;
        else if (e.key === 'Home') j = 0;
        else if (e.key === 'End') j = tabs.length - 1;
        if (j === null) return;
        e.preventDefault();
        show(nameOf(tabs[j]), true);
        if (history.replaceState) history.replaceState(null, '', '#' + nameOf(tabs[j]));
      });
    });
    window.addEventListener('hashchange', function () { fromHash(true); });
  }

  /* ── Copy box score ───────────────────────────────────── */
  window.copyGameBox = function (btn) {
    var lines = [];
    var line = document.querySelector('.gm-line');
    if (line && window.tableToText) lines.push(window.tableToText(line), '');
    var panel = document.getElementById('panel-box');
    if (panel) {
      panel.querySelectorAll('h2, h3, table').forEach(function (el) {
        if (el.tagName === 'TABLE') {
          if (el.closest('table') !== el) return;
          var t = window.tableToText ? window.tableToText(el) : el.innerText;
          if (t) lines.push(t, '');
        } else {
          lines.push('--- ' + el.textContent.trim() + ' ---');
        }
      });
    }
    var text = lines.join('\n').replace(/\n{3,}/g, '\n\n').trim();
    var label = btn.textContent;
    var done = function () { btn.textContent = 'Copied'; setTimeout(function () { btn.textContent = label; }, 2000); };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () {});
  };

  /* ── The tape ─────────────────────────────────────────── */
  var tape = null;
  var dataEl = document.getElementById('tape-data');
  if (dataEl) {
    try { tape = makeTape(JSON.parse(dataEl.textContent)); } catch (err) { if (window.console) console.error(err); }
  }

  if (tabs.length && !fromHash(false)) show(nameOf(tabs[0]));

  function makeTape(D) {
    var PLAYS = D.plays || [], DRIVES = D.drives || [];
    if (!PLAYS.length) return null;
    var OFF = [
      { id: 'l1', pos: 'OL', dx: -0.8, dy: -7 }, { id: 'l2', pos: 'OL', dx: -0.8, dy: -3.5 }, { id: 'l3', pos: 'OL', dx: -0.8, dy: 0 },
      { id: 'l4', pos: 'OL', dx: -0.8, dy: 3.5 }, { id: 'l5', pos: 'OL', dx: -0.8, dy: 7 },
      { id: 'zb', pos: 'ZB', dx: -6.5, dy: 0 }, { id: 'sbA', pos: 'SB', dx: -4.2, dy: -4.5 }, { id: 'sbB', pos: 'SB', dx: -4.2, dy: 4.5 },
      { id: 'hb', pos: 'HB', dx: -2.4, dy: -12 }, { id: 'wb', pos: 'WB', dx: -1.6, dy: 12 }, { id: 'vp', pos: 'VP', dx: -1.6, dy: 17 }
    ];
    var DEF = [
      { dx: 1.4, dy: -3.5 }, { dx: 1.4, dy: 3.5 }, { dx: 1.4, dy: 11 }, { dx: 5, dy: -9 }, { dx: 5, dy: 0 }, { dx: 5, dy: 8 },
      { dx: 10, dy: -17 }, { dx: 10, dy: 16 }, { dx: 12.5, dy: 1 }, { dx: 20, dy: -9 }, { dx: 21, dy: 10 }
    ];
    var $ = function (id) { return document.getElementById(id); };
    var layer = $('tp-layer'), svg = $('tp-svg');
    var state = { i: 0, timer: null, speed: 1 };
    var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
    var clampY = function (y) { return Math.max(2.2, Math.min(51.1, y)); };
    var clampX = function (x) { return Math.max(0.8, Math.min(119.2, x)); };
    var num = function (tag) { var m = /\d+/.exec(tag || ''); return m ? m[0] : ''; };
    var pos = function (tag) { return (tag || '').replace(/\d+$/, ''); };
    var pts = function (v) { return String(+(+v).toFixed(1)); };

    /* Put each player of the lineup in a slot that suits the position. */
    function slots(lineup) {
      var free = OFF.slice(), out = [];
      var tags = lineup.map(function (s) { return (s || '').split(' ')[0]; });
      var rest = [];
      tags.forEach(function (t) {
        var k = -1;
        for (var j = 0; j < free.length; j++) if (free[j].pos === pos(t)) { k = j; break; }
        if (k < 0) { rest.push(t); return; }
        out.push({ tag: t, s: free[k] }); free.splice(k, 1);
      });
      rest.forEach(function (t) { if (free.length) out.push({ tag: t, s: free.shift() }); });
      return out;
    }

    function draw() {
      var p = PLAYS[state.i];
      var dir = p.side === 'home' ? 1 : -1;
      var los = p.side === 'home' ? 10 + p.fp : 110 - p.fp;
      var hy = clampY(p.hy), ey = clampY(p.ey);
      var g = [], at = {};
      g.push('<line x1="' + los + '" y1="0" x2="' + los + '" y2="53.333" stroke="#3b82f6" stroke-width=".45"/>');
      if (p.togo && p.kind !== 'fg' && p.kind !== 'other') {
        var gx = clampX(los + dir * p.togo);
        if (gx > 10 && gx < 110) g.push('<line x1="' + gx + '" y1="0" x2="' + gx + '" y2="53.333" stroke="#f2c94c" stroke-width=".45"/>');
      }
      var offSide = p.side, defSide = p.side === 'home' ? 'away' : 'home';
      var offense = slots(p.off || []), labels = [];
      var keyTags = [p.carrier, p.kicker, p.target].filter(Boolean);
      (p.def || []).forEach(function (t, k) {
        var d = DEF[k % DEF.length];
        g.push(marker(los + dir * d.dx, clampY(hy + d.dy), (t || '').split(' ')[0], defSide));
      });
      offense.forEach(function (o) {
        var x = los + dir * o.s.dx, y = clampY(hy + o.s.dy);
        at[o.tag] = [x, y];
        g.push(marker(x, y, o.tag, offSide));
        if (keyTags.indexOf(o.tag) >= 0) labels.push([x, y, (p.labels || {})[o.tag] || o.tag]);
      });
      var ball = [los, hy], path = '', run = '', cross = '';
      var from = at[p.carrier] || at[p.kicker] || [los - dir * 2, hy];
      if (p.kind === 'run' || p.kind === 'lateral') {
        var ex = clampX(los + dir * p.gain);
        if (p.result === 'touchdown') ex = p.side === 'home' ? 113 : 7;
        run = 'M' + from[0] + ' ' + from[1] + ' C ' + (from[0] + dir * 2) + ' ' + (from[1] + (ey - from[1]) * 0.9) + ', ' + (ex - dir * 3) + ' ' + ey + ', ' + ex + ' ' + ey;
        ball = [ex, ey];
      } else if (p.kind === 'kick') {
        var k0 = at[p.kicker] || from;
        var tx, ty;
        if (p.complete && p.result !== 'lateral_intercepted') {
          tx = clampX(los + dir * Math.max(p.gain, 1)); ty = ey;
          if (p.result === 'touchdown') tx = p.side === 'home' ? 113 : 7;
        } else {
          var r0 = at[p.target] || [los + dir * 8, hy];
          tx = clampX(r0[0] + dir * 8); ty = r0[1];
        }
        path = 'M' + k0[0] + ' ' + k0[1] + ' Q ' + ((k0[0] + tx) / 2) + ' ' + (Math.min(k0[1], ty) - 9) + ' ' + tx + ' ' + ty;
        if (p.result === 'kick_pass_incomplete') cross = 'M' + (tx - 1) + ' ' + (ty - 1) + ' L ' + (tx + 1) + ' ' + (ty + 1) + ' M' + (tx + 1) + ' ' + (ty - 1) + ' L ' + (tx - 1) + ' ' + (ty + 1);
        ball = [tx, ty];
      } else if (p.kind === 'fg') {
        var gpx = p.side === 'home' ? 119.5 : 0.5;
        path = 'M' + from[0] + ' ' + from[1] + ' Q ' + ((from[0] + gpx) / 2) + ' ' + (hy - 14) + ' ' + gpx + ' 26.67';
        ball = [gpx, 26.67];
      } else if (p.kind === 'punt') {
        var px = clampX(los + dir * Math.max(30, p.gain || 40));
        path = 'M' + from[0] + ' ' + from[1] + ' Q ' + ((from[0] + px) / 2) + ' ' + (hy - 12) + ' ' + px + ' ' + ey;
        ball = [px, ey];
      }
      if (path) g.push('<path d="' + path + '" fill="none" stroke="#fff" stroke-width=".4" stroke-dasharray="1 .8" stroke-linecap="round"/>');
      if (run) g.push('<path d="' + run + '" fill="none" stroke="#ffd166" stroke-width=".55" stroke-linecap="round"/>');
      if (cross) g.push('<path d="' + cross + '" fill="none" stroke="#fff" stroke-width=".5" stroke-linecap="round"/>');
      g.push('<ellipse cx="' + ball[0] + '" cy="' + ball[1] + '" rx=".95" ry=".65" fill="#8a4b1e" stroke="#fff" stroke-width=".22"/>');
      labels.forEach(function (l) {
        var w = l[2].length * 1.05 + 1.6, lx = Math.max(w / 2 + .3, Math.min(120 - w / 2 - .3, l[0]));
        var ly = l[1] > 48 ? l[1] - 4.6 : l[1] + 2;
        g.push('<rect x="' + (lx - w / 2) + '" y="' + ly + '" width="' + w + '" height="2.5" rx=".5" fill="#0f1115"/>' +
               '<text x="' + lx + '" y="' + (ly + 1.8) + '" text-anchor="middle" font-family="Geist, sans-serif" font-weight="600" font-size="1.7" fill="#fff">' + esc(l[2]) + '</text>');
      });
      layer.innerHTML = g.join('');
      svg.setAttribute('aria-label', (D.names[p.side] || '') + ' ball' + (p.sit ? ', ' + p.sit : '') + '. ' + p.head + '.');

      $('tp-hs').textContent = pts(p.hs);
      $('tp-as').textContent = pts(p.as);
      $('tp-clock').textContent = 'Q' + p.q + (p.clock ? ' ' + p.clock : '');
      $('tp-dd').textContent = p.dd ? p.dd + ' at ' + p.spot : D.names[p.side] + ' ball';
      $('tp-flag').hidden = !p.flag;
      var sc = $('tp-scored');
      if (p.score && p.change) {
        sc.hidden = false;
        sc.textContent = (p.result === 'touchdown' || /_td$/.test(p.result) ? 'TOUCHDOWN ' : 'SCORE ') + p.change.split(' ')[0];
        sc.className = 'tp-badge tp-scored' + (p.change.indexOf(D.names.away) > 0 && p.change.indexOf(D.names.home) < 0 ? ' away' : '');
      } else sc.hidden = true;
      $('tp-num').textContent = 'Play ' + (state.i + 1) + ' of ' + PLAYS.length + (p.sit ? ' · ' + p.sit : '');
      $('tp-head').textContent = p.head;
      $('tp-text').textContent = p.text;
      $('tp-meta').innerHTML = (p.meta || []).map(function (m) { return '<span class="vb-chip">' + esc(m) + '</span>'; }).join('');
      $('tp-change').textContent = p.change ? p.change + ' · ' + p.scoreLine : '';
      $('tp-prev').disabled = state.i === 0;
      $('tp-next').disabled = state.i === PLAYS.length - 1;
      drawDrive(p);
    }

    function marker(x, y, tag, side) {
      var fill = side === 'home' ? 'var(--tp-home)' : 'var(--tp-away)';
      return '<g><circle cx="' + x + '" cy="' + y + '" r="1.35" fill="' + fill + '" stroke="#fff" stroke-width=".22"/>' +
             '<text x="' + x + '" y="' + (y + .45) + '" text-anchor="middle" font-family="Geist, sans-serif" font-weight="700" font-size="1.2" fill="#fff">' + esc(num(tag)) + '</text></g>';
    }

    var lastDrive = -2;
    function drawDrive(p) {
      var list = $('tp-drive');
      var di = p.drive == null ? -1 : p.drive;
      document.querySelectorAll('.tp-cell[data-drive]').forEach(function (c) { c.classList.toggle('on', +c.getAttribute('data-drive') === di); });
      if (di !== lastDrive) {
        lastDrive = di;
        var rows = PLAYS.filter(function (q) { return q.drive === p.drive; });
        var d = DRIVES[di];
        $('tp-drive-from').textContent = d ? d.from : '';
        list.innerHTML = rows.map(function (q) {
          var start = q.side === 'home' ? q.fp : q.fp, end = Math.max(0, Math.min(100, q.fp + (q.kind === 'run' || q.kind === 'lateral' || q.complete || q.kind === 'flag' ? q.gain : 0)));
          var lo = Math.min(start, end), w = Math.max(1.2, Math.abs(end - start));
          var color = q.score ? 'var(--tp-home)' : (q.kind === 'flag' ? '#d9a400' : (end > start ? '#2a62c9' : '#9aa1ab'));
          return '<li><button type="button" data-i="' + q.i + '"><span class="c">' + esc(q.clock) + '</span>' +
            '<span class="h"><b>' + esc(q.head) + '</b><span>' + esc(q.dd ? q.dd + ' at ' + q.spot : '') + '</span></span>' +
            '<span class="bar" aria-hidden="true"><i style="left:' + lo + '%;width:' + w + '%;background:' + color + '"></i></span></button></li>';
        }).join('');
      }
      list.querySelectorAll('button').forEach(function (b) {
        var on = +b.getAttribute('data-i') === p.i;
        if (on) { b.setAttribute('aria-current', 'true'); if (b.scrollIntoView && list.scrollHeight > list.clientHeight) list.scrollTop = b.offsetTop - list.offsetTop - 40; }
        else b.removeAttribute('aria-current');
      });
    }

    function go(i) { state.i = Math.max(0, Math.min(PLAYS.length - 1, i)); draw(); }
    function stop() { if (state.timer) clearInterval(state.timer); state.timer = null; $('tp-play').textContent = 'Play drive'; }
    function play() {
      if (state.timer) { stop(); return; }
      var d = PLAYS[state.i].drive;
      state.timer = setInterval(function () {
        var n = PLAYS[state.i + 1];
        if (!n || n.drive !== d) { stop(); return; }
        go(state.i + 1);
      }, 1800 / state.speed);
      $('tp-play').textContent = 'Pause';
    }
    function jump(kind) {
      for (var k = 1; k <= PLAYS.length; k++) {
        var j = (state.i + k) % PLAYS.length, q = PLAYS[j];
        if ((kind === 'score' && q.score) ||
            (kind === 'flag' && q.flag) || (kind !== 'score' && kind !== 'flag' && q.kind === kind)) { stop(); go(j); return; }
      }
    }
    $('tp-prev').addEventListener('click', function () { stop(); go(state.i - 1); });
    $('tp-next').addEventListener('click', function () { stop(); go(state.i + 1); });
    $('tp-play').addEventListener('click', play);
    document.querySelectorAll('.tp-speed [data-speed]').forEach(function (b) {
      b.addEventListener('click', function () {
        state.speed = +b.getAttribute('data-speed');
        document.querySelectorAll('.tp-speed [data-speed]').forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
        if (state.timer) { stop(); play(); }
      });
    });
    document.querySelectorAll('.tp-jump [data-jump]').forEach(function (b) {
      b.addEventListener('click', function () { jump(b.getAttribute('data-jump')); });
    });
    $('tp-drive').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-i]');
      if (b) { stop(); go(+b.getAttribute('data-i')); }
    });
    document.querySelectorAll('.tp-cell[data-drive]').forEach(function (c) {
      c.addEventListener('click', function () {
        var d = DRIVES[+c.getAttribute('data-drive')];
        if (d && d.first != null) { stop(); go(d.first); }
      });
    });
    document.getElementById('tape').addEventListener('keydown', function (e) {
      if (e.target.closest('input, select, textarea')) return;
      if (e.key === 'ArrowRight') { e.preventDefault(); stop(); go(state.i + 1); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); stop(); go(state.i - 1); }
    });
    /* Start on the first scoring play, so the field opens on something worth seeing. */
    var first = 0;
    for (var s = 0; s < PLAYS.length; s++) if (PLAYS[s].score && PLAYS[s].change && /^\+[1-9]/.test(PLAYS[s].change)) { first = s; break; }
    state.i = first;
    draw();
    return { go: go, draw: draw };
  }
})();
