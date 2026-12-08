/* ===== 360 Studios — Journal ===== */
(function () {
  "use strict";
  var API = window.STUDIO_API_BASE || "/api";
  var posts = [];

  document.addEventListener("DOMContentLoaded", init);

  async function init() {
    try {
      posts = await fetch(API + "/journal").then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
    } catch (e) {
      console.error(e); posts = [];
      var g = document.getElementById("jrGrid");
      if (g) g.innerHTML = '<p class="load-error">We couldn\u2019t load the journal just now. Please refresh the page or try again in a moment.</p>';
      return;
    }
    var featured = posts.filter(function (p) { return p.featured; })[0];
    var rest = posts.filter(function (p) { return !p.featured; });
    renderStrip(rest);
    renderFeatured(featured);
    renderFilters(rest);
    renderGrid(rest);
    if (window.attachCursorHovers) window.attachCursorHovers();
    if (window.observeReveals) window.observeReveals();
  }

  function renderStrip(list) {
    var s = document.getElementById("jrStrip");
    if (!s) return;
    s.innerHTML = list.slice(0, 4).map(function (p) {
      return '<img src="' + p.image + '" alt=""/>';
    }).join("");
  }

  function renderFeatured(p) {
    var w = document.getElementById("featuredPost");
    if (!w || !p) return;
    w.innerHTML =
      '<div class="fp-img" data-img="' + p.image + '"><img src="' + p.image + '" alt="' + p.title + '"/></div>' +
      '<div class="fp-text">' +
        '<div class="fp-meta"><span class="cat">' + p.category + '</span><span>' + p.date + '</span></div>' +
        '<h2>' + p.title + '</h2>' +
        '<p>' + p.excerpt + '</p>' +
        '<div><button class="read-link">Read Full Story</button><span class="fp-read">' + p.read + '</span></div>' +
      '</div>';
    w.querySelector(".read-link").addEventListener("click", function () {
      window.sToast && window.sToast("Full story coming soon — stay tuned!");
    });
  }

  function renderFilters(list) {
    var box = document.getElementById("jrFilters");
    if (!box) return;
    var cats = ["All"].concat(uniq(list.map(function (p) { return p.category; })));
    box.innerHTML = cats.map(function (c, i) {
      return '<button class="filter-chip' + (i === 0 ? ' active' : '') + '" data-cat="' + c + '">' + c + '</button>';
    }).join("");
    box.querySelectorAll(".filter-chip").forEach(function (chip) {
      chip.addEventListener("click", function () {
        box.querySelectorAll(".filter-chip").forEach(function (c) { c.classList.remove("active"); });
        chip.classList.add("active");
        var cat = chip.getAttribute("data-cat");
        renderGrid(cat === "All" ? list : list.filter(function (p) { return p.category === cat; }));
        if (window.attachCursorHovers) window.attachCursorHovers();
        if (window.observeReveals) window.observeReveals();
      });
    });
  }

  function renderGrid(list) {
    var g = document.getElementById("jrGrid");
    if (!g) return;
    g.innerHTML = list.map(function (p, i) {
      return '<article class="jr-card reveal reveal-d' + (i % 3) + '">' +
        '<div class="jc-img"><img src="' + p.image + '" alt="' + p.title + '"/></div>' +
        '<div class="jc-cat">' + p.category + '</div>' +
        '<div class="jc-date">' + p.date + ' · ' + p.read + '</div>' +
        '<h3>' + p.title + '</h3>' +
        '<p>' + p.excerpt + '</p>' +
        '<button class="read-link">Read Story</button>' +
      '</article>';
    }).join("");
    g.querySelectorAll(".read-link").forEach(function (b) {
      b.addEventListener("click", function () { window.sToast && window.sToast("Full story coming soon — stay tuned!"); });
    });
  }

  function uniq(arr) { var o = {}; return arr.filter(function (x) { if (o[x]) return false; o[x] = 1; return true; }); }
})();
