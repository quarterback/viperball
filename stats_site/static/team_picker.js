// Game style team picker (templates/_team_picker.html). The native select is
// the real form field; this script hides it and drives it from a panel with
// arrows, the team's colors and ratings, and a search list.
(function () {
  var dataEl = document.getElementById('tp-data');
  if (!dataEl) return;
  var teams = JSON.parse(dataEl.textContent || '[]');

  document.querySelectorAll('[data-tp]').forEach(function (root) {
    var select = root.querySelector('.tp-native');
    var panel = root.querySelector('.tp-panel');
    var key = root.dataset.valueKey || 'name';
    var card = root.querySelector('.tp-card');
    var q = root.querySelector('.tp-q');
    var list = root.querySelector('.tp-list');
    var byValue = {};
    teams.forEach(function (t) { byValue[t[key]] = t; });
    var values = Array.prototype.map.call(select.options, function (o) { return o.value; });

    function show() {
      var t = byValue[select.value];
      card.classList.toggle('empty', !t);
      card.style.setProperty('--c1', t ? t.colors[0] : '#3a3f48');
      card.style.setProperty('--c2', t ? (t.colors[1] || '#e9ebef') : '#3a3f48');
      card.querySelector('.tp-crest b').textContent = t ? (t.abbr || t.name.slice(0, 3)).toUpperCase() : '?';
      card.querySelector('.tp-name').textContent = t ? t.name : select.options[select.selectedIndex].text;
      card.querySelector('.tp-sub').textContent = t ? [t.mascot, t.conf, t.town].filter(Boolean).join(' · ') : 'Use the arrows or search to pick a school.';
      var dl = card.querySelector('.tp-ratings');
      dl.innerHTML = '';
      (t ? t.ratings : []).forEach(function (r) {
        var row = document.createElement('div');
        var dt = document.createElement('dt'); dt.textContent = r[0];
        var bar = document.createElement('i'); var fill = document.createElement('i');
        fill.style.width = Math.max(0, Math.min(100, r[1])) + '%'; bar.appendChild(fill);
        var dd = document.createElement('dd'); dd.textContent = r[1];
        row.appendChild(dt); row.appendChild(bar); row.appendChild(dd); dl.appendChild(row);
      });
      select.dispatchEvent(new Event('change', { bubbles: true }));
    }
    function step(d) {
      var i = values.indexOf(select.value);
      i = (i + d + values.length) % values.length;
      select.value = values[i];
      show();
    }
    function fill() {
      var text = q.value.trim().toLowerCase();
      list.innerHTML = '';
      if (!text) { list.hidden = true; return; }
      teams.filter(function (t) {
        return values.indexOf(t[key]) >= 0 && (t.name.toLowerCase().indexOf(text) >= 0 || (t.mascot || '').toLowerCase().indexOf(text) >= 0 || (t.abbr || '').toLowerCase() === text);
      }).slice(0, 40).forEach(function (t, n) {
        var li = document.createElement('li');
        li.setAttribute('role', 'option');
        li.setAttribute('aria-selected', n === 0 ? 'true' : 'false');
        li.dataset.value = t[key];
        var sw = document.createElement('i'); sw.style.background = t.colors[0];
        var nm = document.createElement('span'); nm.textContent = t.name;
        var cf = document.createElement('small'); cf.textContent = t.conf;
        li.appendChild(sw); li.appendChild(nm); li.appendChild(cf);
        li.addEventListener('mousedown', function (e) { e.preventDefault(); choose(t[key]); });
        list.appendChild(li);
      });
      list.hidden = !list.children.length;
    }
    function choose(v) { select.value = v; q.value = ''; list.hidden = true; show(); }

    root.querySelector('.tp-arrow.prev').addEventListener('click', function () { step(-1); });
    root.querySelector('.tp-arrow.next').addEventListener('click', function () { step(1); });
    card.tabIndex = 0;
    card.setAttribute('aria-label', 'Team for ' + (root.querySelector('.tp-label').textContent || '') + '. Left and right arrows change it.');
    card.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') { e.preventDefault(); step(-1); }
      if (e.key === 'ArrowRight') { e.preventDefault(); step(1); }
    });
    q.addEventListener('input', fill);
    q.addEventListener('blur', function () { setTimeout(function () { list.hidden = true; }, 100); });
    q.addEventListener('keydown', function (e) {
      var items = Array.prototype.slice.call(list.children);
      var cur = items.findIndex(function (li) { return li.getAttribute('aria-selected') === 'true'; });
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        if (!items.length) return;
        var n = (cur + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
        items.forEach(function (li, i) { li.setAttribute('aria-selected', i === n ? 'true' : 'false'); });
        items[n].scrollIntoView({ block: 'nearest' });
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (items[cur]) choose(items[cur].dataset.value);
      } else if (e.key === 'Escape') { list.hidden = true; }
    });
    select.addEventListener('tp-refresh', show);
    panel.hidden = false;
    root.classList.add('ready');
    show();
  });
})();
