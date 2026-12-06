// The nations editor (templates/_nationality_editor.html): live totals,
// players a class for each nation, Round to 100 and Reset to defaults.
// The form works without this; the server scales percents to 100 on save.
(function () {
  function fmt(n) { return Math.round(n).toLocaleString(); }

  function setUp(form) {
    var domestic = parseInt(form.dataset.domestic, 10) || 0;
    var minDom = parseFloat(form.dataset.min) || 0;
    var rows = Array.prototype.map.call(form.querySelectorAll('.ne-row'), function (row) {
      var pct = row.querySelector('.ne-pct');
      var box = row.querySelector('input[type=checkbox]');
      return { row: row, pct: pct, box: box, key: pct.name.slice(5),
               count: row.querySelector('[data-count]') };
    });

    function value(r) {
      if (!r.box.checked) return 0;
      var v = parseFloat(r.pct.value);
      return isFinite(v) && v > 0 ? v : 0;
    }

    // Largest remainders, the same way the game splits a class.
    function allot(count, weights) {
      var keys = Object.keys(weights), total = 0;
      keys.forEach(function (k) { total += weights[k]; });
      var out = {};
      if (count <= 0 || total <= 0) { keys.forEach(function (k) { out[k] = 0; }); return out; }
      var quotas = keys.map(function (k) { return count * weights[k] / total; });
      var amounts = quotas.map(Math.floor), given = 0;
      amounts.forEach(function (a) { given += a; });
      var order = keys.map(function (_, i) { return i; }).sort(function (a, b) {
        return (quotas[b] - amounts[b]) - (quotas[a] - amounts[a]) || a - b;
      });
      for (var i = 0; i < count - given; i++) amounts[order[i]] += 1;
      keys.forEach(function (k, i) { out[k] = amounts[i]; });
      return out;
    }

    function update() {
      var total = 0, dom = 0, weights = {};
      rows.forEach(function (r) {
        var v = value(r);
        r.row.classList.toggle('on', r.box.checked);
        total += v;
        if (r.key === 'domestic') dom = v; else if (v > 0) weights[r.key] = v;
      });
      var share = total > 0 ? 1 - dom / total : 0;
      var overseas = share < 1 ? Math.round(domestic * share / (1 - share)) : 0;
      var counts = allot(overseas, weights);
      rows.forEach(function (r) {
        var n = r.key === 'domestic' ? domestic : (counts[r.key] || 0);
        if (r.count) r.count.textContent = fmt(n) + ' a class';
      });
      form.querySelector('[data-total]').textContent = total.toFixed(2) + '%';
      form.querySelector('[data-share]').textContent = (share * 100).toFixed(1) + '%';
      form.querySelector('[data-overseas]').textContent = fmt(overseas);
      var warn = form.querySelector('[data-warn]'), msg = '';
      if (total > 0 && dom / total * 100 < minDom - 1e-9) {
        msg = 'The United States needs at least ' + minDom + ' percent.';
      } else if (Math.abs(total - 100) > 0.005) {
        msg = 'Total is ' + total.toFixed(2) + ' percent. Saving scales it to 100.';
      }
      warn.textContent = msg;
      warn.hidden = !msg;
    }

    form.querySelector('[data-round]').addEventListener('click', function () {
      var total = 0;
      rows.forEach(function (r) { total += value(r); });
      if (total > 0) {
        var sum = 0, biggest = null;
        rows.forEach(function (r) {
          if (!r.box.checked) return;
          var v = Math.round(value(r) * 10000 / total) / 100;
          r.pct.value = v.toFixed(2);
          sum += v;
          if (!biggest || v > parseFloat(biggest.pct.value)) biggest = r;
        });
        // Rounding each row can leave a few hundredths over or under;
        // the largest row takes them so the total is exactly 100.
        if (biggest) biggest.pct.value = (parseFloat(biggest.pct.value) + (100 - sum)).toFixed(2);
      }
      update();
    });
    form.querySelector('[data-reset]').addEventListener('click', function () {
      rows.forEach(function (r) {
        r.pct.value = r.pct.dataset.default;
        if (!r.box.disabled) r.box.checked = parseFloat(r.pct.dataset.default) > 0;
      });
      update();
    });
    rows.forEach(function (r) {
      r.pct.addEventListener('input', function () {
        if (!r.box.disabled && value(r) === 0 && parseFloat(r.pct.value) > 0) r.box.checked = true;
        update();
      });
      r.box.addEventListener('change', update);
    });
    update();
  }

  document.querySelectorAll('[data-ne]').forEach(setUp);
})();
