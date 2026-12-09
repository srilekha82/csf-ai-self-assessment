// Tabs, the heatmap clicks and links to a tab (#id). Plain JavaScript, no libraries. The page's data is the JSON in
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
    var id = decodeURIComponent(location.hash.slice(1));
    var target = id ? document.getElementById(id) : null;
    if (!target) { return; }
    var panel = target.closest ? target.closest(".tabpanel") : null;
    if (panel) { showTab(panel.id); }
    target.scrollIntoView();
  }
  window.addEventListener("hashchange", followHash);
  if (buttons.length) { showTab(buttons[0].getAttribute("aria-controls")); }
  followHash();

  // Heatmap: a cell lists its subcategories; a row shows its detail
  var list = document.getElementById("cell-list");
  var detail = document.getElementById("row-detail");
  function showDetail(id) {
    var o = DATA.outcomes[id];
    if (!detail || !o) { return; }
    detail.innerHTML = "";
    detail.appendChild(el("h3", {}, id));
    detail.appendChild(el("p", {}, o.description));
    var dl = el("dl", {"class": "detail"});
    o.detail.forEach(function (pair) {
      dl.appendChild(el("dt", {}, pair[0]));
      dl.appendChild(el("dd", {}, pair[1]));
    });
    if (!o.detail.length) { dl.appendChild(el("dd", {"class": "muted"}, DATA.labels.none)); }
    detail.appendChild(dl);
  }
  function showCell(key) {
    var c = DATA.cells[key];
    if (!list || !c) { return; }
    list.innerHTML = "";
    detail.innerHTML = "";
    list.appendChild(el("h3", {}, c.title));
    list.appendChild(el("p", {"class": "muted"}, c.label));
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
      tr.addEventListener("click", function () { showDetail(s.id); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showDetail(s.id); } });
      table.appendChild(tr);
    });
    list.appendChild(table);
  }
  Array.prototype.forEach.call(document.querySelectorAll(".cell[data-key]"), function (cell) {
    var key = cell.getAttribute("data-key");
    cell.addEventListener("click", function () { showCell(key); });
    cell.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showCell(key); } });
  });
})();
