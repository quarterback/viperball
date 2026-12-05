// Playbook menus: a card under each menu showing what the chosen book holds
// (templates/_style_pick.html, book_card_assets). With no book chosen it
// shows the base book of the style picked above.
(function () {
  var el = document.getElementById('bk-data');
  if (!el) return;
  var DATA = JSON.parse(el.textContent || '{}');
  var BOOKS = DATA.books || {}, PKGS = DATA.packages || {};
  var FORM = { heavy: 'Heavy', tight: 'Tight', split: 'Split', spread: 'Spread' };
  function node(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }

  document.querySelectorAll('select[data-book]').forEach(function (sel) {
    var side = sel.dataset.book;
    var form = sel.form || document;
    var styleSel = form.querySelector('select[name="' + sel.dataset.style + '"]');
    // Wrap the menu (or its label) with its card so grids keep each pair together.
    var anchor = sel.closest('label') || sel;
    var wrap = node('div', 'bk');
    anchor.parentNode.insertBefore(wrap, anchor);
    wrap.appendChild(anchor);
    var card = node('div', 'bk-card');
    card.hidden = true;
    wrap.appendChild(card);

    function draw() {
      var id = sel.value, fallback = false;
      if (!id && styleSel) { id = 'house:' + side + ':' + styleSel.value + ':base:1'; fallback = true; }
      var b = BOOKS[id];
      card.innerHTML = '';
      if (!b) { card.hidden = true; return; }
      var pk = b.packages.map(function (p) { return [p, PKGS[p]]; }).filter(function (x) { return x[1]; });
      var scout = (window.spData || {})[side] || {};
      var school = scout[b.school] || {};
      // Formation the book leans on: the most common across its packages.
      var count = {};
      pk.forEach(function (x) { x[1].formations.forEach(function (f) { count[f] = (count[f] || 0) + 1; }); });
      var lean = Object.keys(count).sort(function (a, c) { return count[c] - count[a]; })[0];
      if (window.spField) {
        if (side === 'offense') card.appendChild(window.spField('offense', { formations: [lean || (school.formations || ['split'])[0]] }));
        else card.appendChild(window.spField('defense', { alignment: school.alignment || 'balanced', look: school.look || '' }));
      }
      var inn = node('div', 'bk-in');
      var head = node('div');
      head.appendChild(node('span', 'bk-tag', fallback ? 'NO BOOK PICKED: THE SCHOOL BASE BOOK' : 'PLAYBOOK'));
      head.appendChild(node('p', 'bk-big', b.name));
      var sub = 'Base school ' + (school.name || b.school) + (school.football ? ' (' + school.football + ')' : '');
      if (side === 'offense' && lean) sub += '. Leans on ' + FORM[lean] + ' formation';
      if (side === 'defense' && school.look) sub += '. ' + school.look;
      head.appendChild(node('p', 'bk-sub', sub));
      inn.appendChild(head);
      // The roster the book asks for, once each.
      var seen = {}, needs = [];
      pk.forEach(function (x) { x[1].needs.forEach(function (n) { if (!seen[n.tag]) { seen[n.tag] = 1; needs.push(n); } }); });
      if (needs.length) {
        var nd = node('div');
        nd.appendChild(node('span', 'bk-tag', 'ROSTER IT NEEDS'));
        var ul = node('ul', 'bk-needs');
        needs.forEach(function (n) { var li = node('li', null, n.tag); if (n.plain) li.title = n.plain; ul.appendChild(li); });
        nd.appendChild(ul);
        inn.appendChild(nd);
      }
      var list = node('ul', 'bk-pk');
      pk.sort(function (a, c) { return (c[0] === b.lead) - (a[0] === b.lead); });
      pk.forEach(function (x) {
        var p = x[1], li = node('li');
        var nm = node('b', null, p.name);
        li.appendChild(nm);
        if (x[0] === b.lead) li.appendChild(node('i', null, 'LEAD'));
        if (p.summary) li.appendChild(node('p', 'bk-sum', p.summary));
        var bits = [];
        if (p.formations.length) bits.push(p.formations.map(function (f) { return FORM[f] || f; }).join(', '));
        if (p.plays.length) bits.push(p.plays.join(', '));
        if (p.when.length) bits.push('When: ' + p.when.join(', ').toLowerCase());
        if (bits.length) li.appendChild(node('p', null, bits.join(' · ')));
        list.appendChild(li);
      });
      inn.appendChild(list);
      card.appendChild(inn);
      card.hidden = false;
    }
    sel.addEventListener('change', draw);
    if (styleSel) styleSel.addEventListener('change', draw);
    draw();
  });
})();
