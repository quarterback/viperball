/* Finances & NIL page behavior. The shared script in base.html builds the
   sort buttons; this file adds what the finance tables need on top:
   - the Rank column shows the national rank for the column being sorted;
   - the sort is kept in the address (sort and dir), so filters, the back
     button and shared links keep it;
   - the scroll position of the page and of the table box comes back when
     you return from a program;
   - a select marked data-autosubmit sends its form when changed (each
     form also has a button, so it works without scripts). */
(function () {
  function ready(fn) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn);
    else fn();
  }
  ready(function () {
    var url = new URL(location.href);
    document.querySelectorAll('select[data-autosubmit]').forEach(function (s) {
      s.addEventListener('change', function () { if (s.form) s.form.submit(); });
    });
    document.querySelectorAll('table.fin-table[data-ranked]').forEach(function (table) {
      var ths = table.querySelectorAll('thead th');
      function renumber(key) {
        table.querySelectorAll('tbody tr').forEach(function (tr) {
          var cell = tr.querySelector('.c-rank');
          if (!cell) return;
          var v = tr.getAttribute('data-rk-' + key);
          cell.textContent = v || '';
        });
        var head = table.querySelector('thead .c-rank .rk-of');
        if (head) {
          var th = table.querySelector('thead th[data-key="' + key + '"]');
          head.textContent = th ? ' (' + th.getAttribute('data-label') + ')' : '';
        }
      }
      ths.forEach(function (th) {
        th.addEventListener('click', function () {
          var key = th.getAttribute('data-key');
          if (key) renumber(key);
          var dir = th.classList.contains('sort-asc') ? 'asc' : 'desc';
          var u = new URL(location.href);
          if (key) { u.searchParams.set('sort', key); u.searchParams.set('dir', dir); }
          history.replaceState(null, '', u.toString());
          document.querySelectorAll('input[name="sort"]').forEach(function (i) { i.value = key || ''; });
          document.querySelectorAll('input[name="dir"]').forEach(function (i) { i.value = dir; });
        });
      });
      var want = url.searchParams.get('sort');
      if (want) {
        var th = table.querySelector('thead th[data-key="' + want + '"]');
        var btn = th && th.querySelector('button');
        if (btn) {
          var dir = url.searchParams.get('dir') === 'asc' ? 'asc' : 'desc';
          btn.click();
          if (dir === 'desc' && th.classList.contains('sort-asc')) btn.click();
        }
      }
    });
    // Scroll position, per address.
    var key = 'fin-scroll:' + location.pathname + location.search;
    try {
      var saved = JSON.parse(sessionStorage.getItem(key) || 'null');
      if (saved) {
        var box = document.querySelector('.fin-scroll');
        if (box && saved.box) box.scrollTop = saved.box;
        if (saved.y) window.scrollTo(0, saved.y);
      }
    } catch (e) {}
    window.addEventListener('pagehide', function () {
      try {
        var box = document.querySelector('.fin-scroll');
        sessionStorage.setItem('fin-scroll:' + location.pathname + location.search,
          JSON.stringify({ y: window.scrollY, box: box ? box.scrollTop : 0 }));
        if (document.querySelector('[data-fin-programs]')) sessionStorage.setItem('fin-programs', location.href);
      } catch (e) {}
    });
    // "Programs" links on a program's pages go back to the table as it was left.
    try {
      var back = sessionStorage.getItem('fin-programs');
      if (back) {
        document.querySelectorAll('a[data-fin-back]').forEach(function (a) {
          var b = new URL(back);
          if (b.pathname === new URL(a.href).pathname) a.href = back;
        });
      }
    } catch (e) {}
  });
})();
