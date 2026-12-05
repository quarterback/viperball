// Team style menus (templates/_style_pick.html): show the Viperball name with
// its football name on the closed menu, and a scouting card for the choice.
(function () {
  var el = document.getElementById('sp-data');
  if (!el) return;
  var DATA = JSON.parse(el.textContent || '{}');
  var NS = 'http://www.w3.org/2000/svg';
  var FORM = { heavy: 'Heavy', tight: 'Tight', split: 'Split', spread: 'Spread' };
  var LANES = { tight: [96, 125, 194, 224], split: [65, 112, 208, 255], spread: [38, 91, 229, 282], heavy: [99, 130, 190, 219] };

  // A small field: the offense left of the dashed line, the defense right.
  // The same shapes the Playbooks page draws.
  function field(kind, s) {
    var W = 340, H = 150;
    var sx = function (x) { return (x - 250) * 1.55; }, sy = function (y) { return 12 + (y - 30) * 0.5; };
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.setAttribute('role', 'img');
    function add(tag, attrs) { var n = document.createElementNS(NS, tag); for (var k in attrs) n.setAttribute(k, attrs[k]); svg.appendChild(n); }
    for (var i = 1; i < 6; i++) add('line', { x1: i * W / 6, y1: 0, x2: i * W / 6, y2: H, stroke: '#2a6a40', 'stroke-width': 1 });
    add('line', { x1: sx(352), y1: 0, x2: sx(352), y2: H, stroke: '#e9ebef', 'stroke-width': 2, 'stroke-dasharray': '4 4' });
    var oc = kind === 'offense' ? '#ff7a2e' : '#6b7280', dc = kind === 'defense' ? '#3b9cff' : '#4b5563';
    function dot(x, y, c) { add('circle', { cx: sx(x), cy: sy(y), r: 6, fill: c, stroke: '#0b0d12', 'stroke-width': 1.5 }); }
    var front = [118, 139, 160, 181, 202];
    var lanes = LANES[kind === 'offense' ? s.formations[0] : 'split'] || LANES.split;
    front.forEach(function (y) { dot(339, y, oc); });
    dot(307, 160, oc); dot(278, 160, oc);
    lanes.forEach(function (y, i) { dot(i % 2 ? 301 : 330, y, oc); });
    var al = kind === 'defense' ? s.alignment : 'balanced';
    var back = al === 'spread' ? [40, 92, 133, 189, 229, 279] : [72, 108, 140, 180, 212, 248];
    front.forEach(function (y) { dot(al === 'stacked' ? 362 : 375, y, dc); });
    back.forEach(function (y) { dot(al === 'aggressive' ? 414 : 451, y, dc); });
    svg.setAttribute('aria-label', kind === 'offense'
      ? 'Lines up in ' + (FORM[s.formations[0]] || s.formations[0]) + ' formation'
      : s.look);
    return svg;
  }

  window.spField = field;
  window.spData = DATA;

  function node(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }

  document.querySelectorAll('[data-sp]').forEach(function (root) {
    var kind = root.dataset.sp;
    var table = DATA[kind] || {};
    var sel = root.querySelector('select');
    var face = root.querySelector('.sp-face');
    var card = root.querySelector('.sp-card');
    function draw() {
      var s = table[sel.value];
      if (!s) { root.classList.remove('on'); face.hidden = true; card.hidden = true; return; }
      root.classList.add('on');
      face.hidden = false;
      face.querySelector('b').textContent = s.name;
      face.querySelector('small').textContent = s.football;
      card.innerHTML = '';
      if (kind !== 'st') card.appendChild(field(kind, s));
      var inn = node('div', 'sp-in');
      inn.appendChild(node('span', 'sp-tag', 'PLAYS LIKE'));
      inn.appendChild(node('p', 'sp-big', s.football || s.name));
      var sub = kind === 'offense'
        ? 'Lines up mostly ' + (FORM[s.formations[0]] || '') + (s.formations[1] ? ', then ' + (FORM[s.formations[1]] || '') : '')
        : kind === 'defense' ? s.look : 'Compared with the other special teams units';
      inn.appendChild(node('p', 'sp-sub', sub));
      s.bars.forEach(function (b) {
        var row = node('div', 'sp-bar', b[0]);
        var track = node('i'); var fill = node('b');
        fill.style.width = Math.max(0, Math.min(100, b[1])) + '%';
        track.appendChild(fill);
        row.appendChild(track);
        row.appendChild(node('span', null, String(b[1])));
        inn.appendChild(row);
      });
      card.appendChild(inn);
      card.hidden = false;
    }
    sel.addEventListener('change', draw);
    draw();
  });
})();
