// Delta unit selects (templates/_delta_pick.html): under each select, say
// what the chosen scheme does and which package it leads with. With
// "Staff's choice" selected, describe what the staff runs now, if known.
(function () {
  var el = document.getElementById('dp-data');
  if (!el) return;
  var units = {};
  JSON.parse(el.textContent || '[]').forEach(function (u) {
    var byId = {};
    u.schemes.forEach(function (s) { byId[s.sid] = s; });
    units[u.key] = byId;
  });

  function describe(p, s, staff) {
    p.textContent = '';
    if (!s) {
      p.textContent = 'The head coach picks, leaning on the coordinator as much as she delegates.';
      return;
    }
    var lead = document.createElement('b');
    lead.textContent = s.lead;
    p.appendChild(document.createTextNode((staff ? 'The staff runs ' + s.label + '. ' : '') + s.text + ' Leads with '));
    p.appendChild(lead);
    p.appendChild(document.createTextNode(': ' + s.lead_text));
  }

  document.querySelectorAll('[data-dp] [data-unit]').forEach(function (box) {
    var table = units[box.dataset.unit] || {};
    var sel = box.querySelector('select');
    var p = box.querySelector('.dp-text');
    function draw() {
      if (sel.value) describe(p, table[sel.value], false);
      else describe(p, table[p.dataset.staff], true);
    }
    sel.addEventListener('change', draw);
    draw();
  });
})();
