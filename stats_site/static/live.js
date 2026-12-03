/* Live replay of a finished game (college/live.html).
   The route embeds every stored play as JSON in #live-data. Field spots are
   on a home view of the field: 0 is the home goal line, 100 the away goal
   line, so home always attacks to the right. No build step, no libraries. */
(function () {
  'use strict';
  var dataEl = document.getElementById('live-data');
  if (!dataEl) return;
  var D = JSON.parse(dataEl.textContent);
  var P = D.plays || [];
  var HALF = D.half || 0;
  var HAS_HALF = HALF > 0 && HALF < P.length;
  var TEAM = { home: D.home, away: D.away };
  var ABBR = { home: D.home_abbr, away: D.away_abbr };
  var QWORD = { 1: 'first', 2: 'second', 3: 'third', 4: 'fourth' };

  var n = 0;              // plays shown so far
  var halfOpen = false;   // the halftime report is up
  var timer = null;
  var pace = 1800;

  function $(id) { return document.getElementById(id); }
  var feed = $('lv-feed'), empty = $('lv-empty'), status = $('lv-status');
  var btnPlay = $('lv-play'), btnNext = $('lv-next'), btnScore = $('lv-score-next');
  var btnHalf = $('lv-to-half'), btnEnd = $('lv-to-end'), btnRestart = $('lv-restart');
  var halfBox = $('lv-half'), finalBox = $('lv-final');
  var svg = $('lv-svg'), trail = $('lv-trail'), los = $('lv-los'), gain = $('lv-gain'), ball = $('lv-ball');
  var SVGNS = 'http://www.w3.org/2000/svg';

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function x(spot) { return 10 + Math.max(0, Math.min(100, spot)); }
  function say(msg) { status.textContent = ''; window.setTimeout(function () { status.textContent = msg; }, 30); }

  function item(pl) {
    var li = el('li', pl.k ? 'k-' + pl.k : '');
    var meta = el('div', 'lv-meta-row');
    meta.appendChild(el('span', 'lv-clock', 'Q' + pl.q + ' ' + pl.c));
    var tm = el('span', 'lv-tm ' + pl.o, ABBR[pl.o]);
    tm.setAttribute('title', TEAM[pl.o] + ' ball');
    tm.setAttribute('aria-label', TEAM[pl.o] + ' ball');
    meta.appendChild(tm);
    li.appendChild(meta);
    var body = el('div', 'lv-body');
    body.appendChild(el('p', 'vb-label', pl.sit));
    if (pl.head) body.appendChild(el('h4', pl.k ? 'k-' + pl.k + '-h' : '', pl.head));
    body.appendChild(el('p', 'vb-call', pl.call));
    var chips = (pl.det || []).slice();
    if (pl.sc) chips.unshift('+' + pl.pts + ' · ' + D.home + ' ' + pl.hs + ', ' + D.away + ' ' + pl.as);
    if (chips.length) {
      var c = el('div', 'vb-chips');
      chips.forEach(function (d) { c.appendChild(el('span', 'vb-chip', d)); });
      body.appendChild(c);
    }
    li.appendChild(body);
    return li;
  }

  function rebuild() {
    feed.setAttribute('aria-busy', 'true');
    while (feed.firstChild) feed.removeChild(feed.firstChild);
    var frag = document.createDocumentFragment();
    for (var i = n - 1; i >= 0; i--) frag.appendChild(item(P[i]));
    feed.appendChild(frag);
    feed.setAttribute('aria-busy', 'false');
  }

  function board() {
    var cur = n ? P[n - 1] : null;
    $('lv-hs').textContent = cur ? cur.hs : '0';
    $('lv-as').textContent = cur ? cur.as : '0';
    var clock = $('lv-clock'), sit = $('lv-sit'), poss = $('lv-poss');
    if (!cur) {
      // There is no kickoff in Viperball; before the first snap, show the opening down and distance.
      clock.textContent = 'Q1 10:00'; sit.textContent = P.length ? P[0].sit : ''; poss.textContent = 'Press Next play to start';
    } else if (n >= P.length) {
      clock.textContent = 'Final'; sit.textContent = cur.sit; poss.textContent = 'Last play of the game';
    } else if (halfOpen) {
      clock.textContent = 'Half'; sit.textContent = '';
      poss.textContent = D.second_half_receiver ? D.second_half_receiver + ' receives to start the third' : '';
    } else {
      clock.textContent = 'Q' + cur.q + ' ' + cur.c; sit.textContent = cur.sit;
      poss.textContent = TEAM[cur.o] + ' ball, attacking ' + (cur.o === 'home' ? 'right' : 'left');
    }
    empty.hidden = n > 0;
  }

  function field() {
    while (trail.firstChild) trail.removeChild(trail.firstChild);
    var cur = n ? P[n - 1] : null;
    if (!cur) {
      los.setAttribute('visibility', 'hidden'); gain.setAttribute('visibility', 'hidden');
      ball.setAttribute('cx', '60');
      svg.setAttribute('aria-label', 'The field before the first snap');
      return;
    }
    for (var i = n - 1; i >= 0 && P[i].dr === cur.dr; i--) {
      var ln = document.createElementNS(SVGNS, 'line');
      ln.setAttribute('x1', x(P[i].at)); ln.setAttribute('x2', x(P[i].to));
      ln.setAttribute('y1', '12'); ln.setAttribute('y2', '12');
      ln.setAttribute('stroke', '#ffffff'); ln.setAttribute('stroke-opacity', '0.75');
      ln.setAttribute('stroke-width', '0.7'); ln.setAttribute('stroke-linecap', 'round');
      trail.appendChild(ln);
    }
    los.setAttribute('x1', x(cur.at)); los.setAttribute('x2', x(cur.at)); los.setAttribute('visibility', 'visible');
    gain.setAttribute('x1', x(cur.gain)); gain.setAttribute('x2', x(cur.gain));
    gain.setAttribute('visibility', cur.gain === cur.at ? 'hidden' : 'visible');
    ball.setAttribute('cx', x(cur.to));
    svg.setAttribute('aria-label', 'Field position: ' + TEAM[cur.o] + ' ball, ' + cur.sit +
      ', attacking ' + (cur.o === 'home' ? 'right' : 'left') + '.');
  }

  function stats() {
    var second = n > HALF && HAS_HALF;
    var from = second ? HALF : 0;
    var t = { home: { yd: 0, ru: 0, ka: 0, kc: 0, to: 0 }, away: { yd: 0, ru: 0, ka: 0, kc: 0, to: 0 } };
    for (var i = from; i < n; i++) {
      var s = P[i].st, side = t[s.s];
      side.yd += s.yd; side.ru += s.ru; side.ka += s.ka; side.kc += s.kc; side.to += s.to;
    }
    ['home', 'away'].forEach(function (k) {
      var c = k === 'home' ? 'h' : 'a';
      $('lv-yd-' + c).textContent = t[k].yd;
      $('lv-ru-' + c).textContent = t[k].ru;
      $('lv-kp-' + c).textContent = t[k].kc + '/' + t[k].ka;
      $('lv-to-' + c).textContent = t[k].to;
    });
    $('lv-stats-h').textContent = second ? 'Second half so far' : 'First half so far';
    var cur = n ? P[n - 1] : null;
    var through = $('lv-through');
    if (!cur) through.textContent = 'Before the first snap.';
    else if (n >= P.length) through.textContent = 'Second half, final.';
    else if (halfOpen) through.textContent = 'The whole first half.';
    else through.textContent = 'Through ' + cur.c + ' of the ' + (QWORD[cur.q] || 'extra') + ' quarter.';
  }

  function nextScoreIndex() {
    for (var i = n; i < P.length; i++) if (P[i].sc) return i;
    return -1;
  }

  function buttons() {
    var done = n >= P.length;
    btnNext.disabled = done;
    btnPlay.disabled = done;
    btnEnd.disabled = done;
    btnHalf.disabled = !HAS_HALF || n >= HALF;
    btnScore.disabled = done || nextScoreIndex() < 0;
    btnRestart.disabled = n === 0;
    btnPlay.textContent = timer ? 'Pause' : 'Play';
    btnPlay.setAttribute('aria-pressed', timer ? 'true' : 'false');
  }

  function panels() {
    halfBox.hidden = !halfOpen;
    finalBox.hidden = n < P.length;
  }

  function draw() { board(); field(); stats(); panels(); buttons(); }

  function stop() {
    if (timer) { window.clearInterval(timer); timer = null; }
  }

  function step() {
    if (halfOpen) { halfOpen = false; }
    if (n >= P.length) { stop(); draw(); return; }
    n += 1;
    feed.insertBefore(item(P[n - 1]), feed.firstChild);
    if (HAS_HALF && n === HALF) {
      halfOpen = true; stop();
      say('Halftime. ' + D.home + ' ' + P[n - 1].hs + ', ' + D.away + ' ' + P[n - 1].as + '.');
    }
    if (n >= P.length) {
      stop();
      say('Final. ' + D.home + ' ' + P[n - 1].hs + ', ' + D.away + ' ' + P[n - 1].as + '.');
    }
    draw();
  }

  function jumpTo(k, focus) {
    stop();
    n = Math.max(0, Math.min(P.length, k));
    halfOpen = HAS_HALF && n === HALF;
    rebuild();
    draw();
    var cur = n ? P[n - 1] : null;
    if (n >= P.length) {
      say('Final. ' + D.home + ' ' + cur.hs + ', ' + D.away + ' ' + cur.as + '.');
      if (focus) $('final-h').focus();
    } else if (halfOpen) {
      say('Halftime. ' + D.home + ' ' + cur.hs + ', ' + D.away + ' ' + cur.as + '.');
      if (focus) $('half-h').focus();
    } else if (cur) {
      say(cur.head ? cur.head + '. ' + cur.call : cur.call);
    }
  }

  btnNext.addEventListener('click', step);
  btnPlay.addEventListener('click', function () {
    if (timer) { stop(); buttons(); return; }
    step();
    if (n < P.length && !halfOpen) timer = window.setInterval(step, pace);
    buttons();
  });
  btnScore.addEventListener('click', function () {
    var i = nextScoreIndex();
    if (i < 0) return;
    var target = i + 1;
    if (HAS_HALF && n < HALF && target > HALF) target = HALF;
    jumpTo(target, target === HALF);
  });
  btnHalf.addEventListener('click', function () { jumpTo(HALF, true); });
  btnEnd.addEventListener('click', function () { jumpTo(P.length, true); });
  btnRestart.addEventListener('click', function () { jumpTo(0, false); say('Back to the first snap.'); });
  $('lv-resume').addEventListener('click', function () {
    halfOpen = false;
    draw();
    btnNext.focus();
    say('Second half. Press Next play.');
  });
  Array.prototype.forEach.call(document.querySelectorAll('.lv-pace button'), function (b) {
    b.addEventListener('click', function () {
      pace = +b.getAttribute('data-pace');
      Array.prototype.forEach.call(document.querySelectorAll('.lv-pace button'), function (o) {
        o.setAttribute('aria-pressed', o === b ? 'true' : 'false');
      });
      if (timer) { stop(); timer = window.setInterval(step, pace); }
    });
  });

  if (D.start === 'half' && HAS_HALF) jumpTo(HALF, false);
  else draw();
})();
