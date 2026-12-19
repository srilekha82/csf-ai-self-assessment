// Tabs, the heatmap clicks, the outcome window and links to a tab (#id) or an outcome (#outcome=<id>). Plain JavaScript, no libraries. The page's data is the JSON in
// <script id="report-data">, written by report.py.
(function () {
  "use strict";
  var dataNode = document.getElementById("report-data");
  var DATA = dataNode ? JSON.parse(dataNode.textContent) : {cells: {}, outcomes: {}, labels: {}};

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text !== undefined && text !== null) { n.textContent = String(text); }
    return n;
  }

  // Tabs
  var buttons = Array.prototype.slice.call(document.querySelectorAll(".tabs button"));
  function showTab(id) {
    buttons.forEach(function (b) {
      var on = b.getAttribute("aria-controls") === id;
      b.setAttribute("aria-selected", on ? "true" : "false");
      document.getElementById(b.getAttribute("aria-controls")).hidden = !on;
    });
  }
  buttons.forEach(function (b) {
    b.addEventListener("click", function () {
      showTab(b.getAttribute("aria-controls"));
      history.replaceState(null, "", "#" + b.getAttribute("aria-controls"));
    });
  });
  function followHash() {
    var id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (e) { return; }   // a malformed #... is ignored
    if (id.indexOf("outcome=") === 0) { openOutcome(id.slice(8)); return; }
    var target = id ? document.getElementById(id) : null;
    if (!target) { return; }
    var panel = target.closest ? target.closest(".tabpanel") : null;
    if (panel) { showTab(panel.id); }
    target.scrollIntoView();
  }
  window.addEventListener("hashchange", followHash);
  if (buttons.length) { showTab(buttons[0].getAttribute("aria-controls")); }

  // The outcome window: the roadmap part (DATA.plan) when the outcome has steps, then the profile's columns
  var dialog = document.getElementById("outcome");
  var body = document.getElementById("outcome-body");
  function pairs(list, rows) {
    var dl = el("dl", {"class": "detail"});
    rows.forEach(function (pair) {
      if (pair[0]) { dl.appendChild(el("dt", {}, pair[0])); }
      dl.appendChild(el("dd", {}, pair[1]));
    });
    list.appendChild(dl);
  }
  function openOutcome(id) {
    var plan = (DATA.plan || {})[id], o = DATA.outcomes[id];
    if (!dialog || !body || (!plan && !o)) { return; }
    body.innerHTML = "";
    body.appendChild(el("h2", {"id": "outcome-title"}, id));
    body.appendChild(el("p", {}, (plan || o).description));
    if (plan) {
      pairs(body, plan.facts);
      if (plan.systems) {
        var sys = el("details");
        sys.appendChild(el("summary", {}, plan.systems.title));
        var ul = el("ul");
        plan.systems.items.forEach(function (u) {
          var li = el("li", {}, u.title);
          if (u.threat) { li.appendChild(el("div", {"class": "muted"}, u.threat)); }
          ul.appendChild(li);
        });
        sys.appendChild(ul);
        body.appendChild(sys);
      }
      if (plan.outcomes) {   // a group line: the outcomes it covers, each opening its own window
        body.appendChild(el("h3", {}, plan.outcomes.title));
        var members = el("ul");
        plan.outcomes.ids.forEach(function (oid) {
          var li = el("li", {"class": "pick", "tabindex": "0", "role": "button"}, oid + (DATA.outcomes[oid] ? ": " + DATA.outcomes[oid].description : ""));
          pickable(li, oid);
          members.appendChild(li);
        });
        body.appendChild(members);
      }
      body.appendChild(el("h3", {}, DATA.labels.steps));
      plan.steps.forEach(function (s) {
        var box = el("div", {"class": "modal-step"});
        box.appendChild(el("h4", {}, s.title));
        pairs(box, s.lines);
        body.appendChild(box);
      });
      if (plan.nist) {
        var nist = el("details");
        nist.appendChild(el("summary", {}, DATA.labels.nist));
        nist.appendChild(el("p", {"class": "pre"}, plan.nist));
        body.appendChild(nist);
      }
    }
    if (o && o.detail.length) {
      var prof = el("details");
      prof.appendChild(el("summary", {}, DATA.labels.profile));
      pairs(prof, o.detail);
      body.appendChild(prof);
    }
    if (dialog.showModal) { if (!dialog.open) { dialog.showModal(); } } else { dialog.setAttribute("open", ""); }
  }
  if (dialog) {
    dialog.addEventListener("click", function (e) { if (e.target === dialog) { dialog.close(); } });
  }
  function pickable(node, id) {
    node.addEventListener("click", function () { openOutcome(id); });
    node.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openOutcome(id); } });
  }
  Array.prototype.forEach.call(document.querySelectorAll("tr[data-outcome]"), function (tr) {
    pickable(tr, tr.getAttribute("data-outcome"));
  });

  // Heatmap: a cell lists its subcategories; a line opens the outcome window
  var list = document.getElementById("cell-list");
  function showCell(key) {
    var c = DATA.cells[key];
    if (!list || !c) { return; }
    list.innerHTML = "";
    list.appendChild(el("h3", {}, c.title));
    list.appendChild(el("p", {"class": "muted"}, c.label));
    if (c.rated) { list.appendChild(el("p", {"class": "muted"}, c.rated)); }
    var table = el("table");
    var head = el("tr");
    DATA.labels.columns.forEach(function (h, i) { head.appendChild(el("th", i > 0 && i < 4 ? {"class": "num"} : {}, h)); });
    table.appendChild(head);
    c.subs.forEach(function (s) {
      var tr = el("tr", {"class": "pick", "tabindex": "0", "role": "button"});
      tr.appendChild(el("td", {}, s.id + (s.there ? " ✓" : "")));
      tr.appendChild(el("td", {"class": "num"}, s.current));
      tr.appendChild(el("td", {"class": "num"}, s.target));
      tr.appendChild(el("td", {"class": "num"}, s.gap));
      tr.appendChild(el("td", {}, s.priority));
      pickable(tr, s.id);
      table.appendChild(tr);
    });
    list.appendChild(table);
  }
  Array.prototype.forEach.call(document.querySelectorAll(".cell[data-key]"), function (cell) {
    var key = cell.getAttribute("data-key");
    cell.addEventListener("click", function () { showCell(key); });
    cell.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showCell(key); } });
  });
  followHash();   // last: the outcome window must exist first
})();
