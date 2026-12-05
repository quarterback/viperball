// Conference realignment (templates/_realign.html). The hidden conf__<school>
// inputs are the form values; this script keeps them in step with a two
// conference view where schools are ticked and moved or swapped.
(function () {
  document.querySelectorAll('[data-rl]').forEach(function (root) {
    var MIN = +root.dataset.min || 8, MAX = +root.dataset.max || 20;
    var src = JSON.parse(root.querySelector('.rl-confs').textContent || '[]');
    var fields = root.querySelector('.rl-fields');
    var ui = root.querySelector('.rl-ui');
    var selA = root.querySelector('.rl-sel-a'), selB = root.querySelector('.rl-sel-b');
    var sides = { a: root.querySelector('[data-side="a"]'), b: root.querySelector('[data-side="b"]') };
    var status = root.querySelector('.rl-status');
    var allList = root.querySelector('.rl-all-list');
    var newName = root.querySelector('.rl-new-name');
    var form = root.closest('form');

    // State: ordered conference names, school info, school -> conference.
    var order = [], info = {}, home = {};
    src.forEach(function (c) {
      order.push(c.name);
      c.teams.forEach(function (t) { info[t.n] = t; home[t.n] = c.name; });
    });
    var ticked = { a: {}, b: {} };
    var cur = {
      a: root.dataset.a && order.indexOf(root.dataset.a) >= 0 ? root.dataset.a : order[0],
      b: root.dataset.b && order.indexOf(root.dataset.b) >= 0 ? root.dataset.b : order[1] || order[0]
    };

    function members(conf) {
      return Object.keys(home).filter(function (t) { return home[t] === conf; }).sort();
    }
    function sizeProblem(n) {
      if (n === 0) return 'Empty. Move schools in or leave it empty to drop it.';
      if (n < MIN) return 'Needs ' + (MIN - n) + ' more to reach ' + MIN + '.';
      if (n > MAX) return (n - MAX) + ' over the limit of ' + MAX + '.';
      return '';
    }
    function problems() {
      var out = [];
      order.forEach(function (c) {
        var n = members(c).length;
        if (n > 0 && (n < MIN || n > MAX)) out.push(c + ' has ' + n);
      });
      return out;
    }

    function fillSelects() {
      [selA, selB].forEach(function (sel, i) {
        var side = i ? 'b' : 'a';
        sel.innerHTML = '';
        order.forEach(function (c) {
          var o = document.createElement('option');
          o.value = c;
          o.textContent = c + ' (' + members(c).length + ')';
          if (c === cur[side]) o.selected = true;
          sel.appendChild(o);
        });
      });
    }

    function drawSide(side) {
      var el = sides[side], conf = cur[side];
      var list = el.querySelector('.rl-list');
      var names = members(conf);
      el.querySelector('.rl-name').value = conf;
      el.querySelector('.rl-count b').textContent = names.length;
      var note = el.querySelector('.rl-note');
      var p = sizeProblem(names.length);
      note.textContent = p;
      note.hidden = !p;
      list.innerHTML = '';
      if (!names.length) {
        var li = document.createElement('li');
        li.className = 'rl-empty';
        li.textContent = 'No schools yet.';
        list.appendChild(li);
      }
      names.forEach(function (t) {
        var m = info[t] || {};
        var li = document.createElement('li');
        var lab = document.createElement('label');
        var box = document.createElement('input');
        box.type = 'checkbox';
        box.checked = !!ticked[side][t];
        box.addEventListener('change', function () {
          if (box.checked) ticked[side][t] = true; else delete ticked[side][t];
          lab.classList.toggle('on', box.checked);
          drawMoves();
        });
        var chip = document.createElement('i');
        chip.style.background = m.c || '#3a3f48';
        var nm = document.createElement('span');
        nm.textContent = t;
        var st = document.createElement('small');
        st.textContent = m.s || '';
        lab.className = box.checked ? 'on' : '';
        lab.append(box, chip, nm, st);
        li.appendChild(lab);
        list.appendChild(li);
      });
    }

    function count(side) { return Object.keys(ticked[side]).length; }
    function drawMoves() {
      var same = cur.a === cur.b;
      var na = count('a'), nb = count('b');
      var ab = root.querySelector('[data-move="ab"]');
      var ba = root.querySelector('[data-move="ba"]');
      var sw = root.querySelector('[data-move="swap"]');
      ab.textContent = 'Move ' + (na || '') + (na === 1 ? ' school' : ' schools') + ' to ' + cur.b;
      ba.textContent = 'Move ' + (nb || '') + (nb === 1 ? ' school' : ' schools') + ' to ' + cur.a;
      sw.textContent = 'Swap ticked schools';
      ab.disabled = same || !na;
      ba.disabled = same || !nb;
      sw.disabled = same || !na || !nb;
    }

    function drawAll() {
      allList.innerHTML = '';
      order.forEach(function (c) {
        var n = members(c).length;
        var li = document.createElement('li');
        var b = document.createElement('button');
        b.type = 'button';
        var s = document.createElement('span');
        s.textContent = c;
        var k = document.createElement('b');
        k.textContent = n;
        b.append(s, k);
        if (n > 0 && (n < MIN || n > MAX)) li.className = 'bad';
        b.addEventListener('click', function () {
          if (c !== cur.a) { cur.b = cur.a; cur.a = c; }
          ticked = { a: {}, b: {} };
          draw();
          selA.focus();
        });
        li.appendChild(b);
        allList.appendChild(li);
      });
    }

    function drawStatus() {
      var bad = problems();
      var used = order.filter(function (c) { return members(c).length; }).length;
      if (bad.length) {
        status.textContent = 'Fix before starting: ' + bad.join(', ') + '. Each conference needs ' + MIN + ' to ' + MAX + ' schools.';
        status.classList.add('bad');
      } else {
        status.textContent = used + ' conferences, ' + Object.keys(home).length + ' schools. Every conference has ' + MIN + ' to ' + MAX + '.';
        status.classList.remove('bad');
      }
    }

    function writeFields() {
      fields.innerHTML = '';
      Object.keys(home).forEach(function (t) {
        if (!home[t]) return;
        var inp = document.createElement('input');
        inp.type = 'hidden';
        inp.name = 'conf__' + t;
        inp.value = home[t];
        fields.appendChild(inp);
      });
    }

    function draw() {
      fillSelects();
      drawSide('a');
      drawSide('b');
      drawMoves();
      drawAll();
      drawStatus();
      writeFields();
    }

    function move(from, to) {
      Object.keys(ticked[from]).forEach(function (t) { home[t] = cur[to]; });
      ticked[from] = {};
    }
    root.querySelector('[data-move="ab"]').addEventListener('click', function () { move('a', 'b'); draw(); });
    root.querySelector('[data-move="ba"]').addEventListener('click', function () { move('b', 'a'); draw(); });
    root.querySelector('[data-move="swap"]').addEventListener('click', function () {
      var goB = Object.keys(ticked.a), goA = Object.keys(ticked.b);
      goB.forEach(function (t) { home[t] = cur.b; });
      goA.forEach(function (t) { home[t] = cur.a; });
      ticked = { a: {}, b: {} };
      draw();
    });

    selA.addEventListener('change', function () { cur.a = selA.value; ticked.a = {}; draw(); });
    selB.addEventListener('change', function () { cur.b = selB.value; ticked.b = {}; draw(); });

    // Rename a conference from either side's name box.
    ['a', 'b'].forEach(function (side) {
      var box = sides[side].querySelector('.rl-name');
      box.addEventListener('change', function () {
        var old = cur[side], nu = box.value.trim().replace(/\s+/g, ' ');
        if (!nu || nu === old) { box.value = old; return; }
        if (order.indexOf(nu) >= 0) {
          status.textContent = 'There is already a conference named ' + nu + '.';
          status.classList.add('bad');
          box.value = old;
          return;
        }
        order[order.indexOf(old)] = nu;
        Object.keys(home).forEach(function (t) { if (home[t] === old) home[t] = nu; });
        if (cur.a === old) cur.a = nu;
        if (cur.b === old) cur.b = nu;
        draw();
      });
    });

    root.querySelector('.rl-new-add').addEventListener('click', function () {
      var nu = newName.value.trim().replace(/\s+/g, ' ');
      if (!nu) { newName.focus(); return; }
      if (order.indexOf(nu) >= 0) {
        status.textContent = 'There is already a conference named ' + nu + '.';
        status.classList.add('bad');
        return;
      }
      order.push(nu);
      cur.b = nu;
      ticked.b = {};
      newName.value = '';
      draw();
      status.textContent = nu + ' added. Tick schools on the left and move them in. It needs ' + MIN + ' to start.';
    });
    newName.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); root.querySelector('.rl-new-add').click(); }
    });

    if (form) {
      form.addEventListener('submit', function (e) {
        // Enter in a name box should rename, not submit.
        if (e.submitter == null && document.activeElement && root.contains(document.activeElement)) {
          e.preventDefault();
          document.activeElement.blur();
          return;
        }
        if (problems().length) {
          e.preventDefault();
          var d = root.closest('details');
          if (d) d.open = true;
          drawStatus();
          status.focus();
          status.scrollIntoView({ block: 'center' });
        }
      });
    }

    ui.hidden = false;
    draw();
  });
})();
