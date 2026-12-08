/* ===== 360 Studios — Portfolio page =====
   Data comes from the same /api/stats and /api/projects endpoints as before.
   Photos open in the shared full-screen viewer (js/lightbox.js), exactly like the home and client galleries. */
(function () {
  "use strict";
  var S = window.S || {};
  var API = window.STUDIO_API_BASE || "/api";
  var BATCH = 16;            // photographs revealed per "Load more"
  var ROW = 8;               // must match grid-auto-rows in portfolio.css
  var projects = [];
  var photos = [];           // every photograph from every project, flat
  var filter = "All";
  var shown = 0;
  var list = [];             // photographs for the active filter, in display order

  function esc(s) { return (S.esc || function (x) { return String(x == null ? "" : x).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); })(s); }
  function pad(n) { return String(n).padStart(2, "0"); }
  function $(id) { return document.getElementById(id); }
  function get(path) {
    return fetch(API + path, { headers: { Accept: "application/json" } }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }

  /* Curated cover + detail frame for the known collections (falls back to the first two photos). */
  var FEATURE = {
    "wedding-photography": ["wedding-27", "wedding-12"],
    "jewellery-photography": ["jewellery-03", "jewellery-05"],
    "product-photography": ["product-02", "product-01"]
  };
  function pick(p, i) {
    var want = FEATURE[p.slug || p.id];
    var imgs = p.images && p.images.length ? p.images : [p.image];
    if (want && want[i]) {
      var hit = imgs.filter(function (u) { return u.indexOf(want[i] + ".") > -1; })[0];
      if (hit) return hit;
    }
    return imgs[i] || imgs[0];
  }

  document.addEventListener("DOMContentLoaded", init);

  function init() {
    Promise.all([
      get("/stats").catch(function () { return null; }),
      get("/projects")
    ]).then(function (res) {
      projects = res[1] || [];
      photos = flatten(projects);
      renderStats(res[0]);
      renderCollections(projects);
      renderFilters();
      applyFilter("All");
      var c = $("archCount"); if (c) c.textContent = photos.length;
      if (!projects.length) {
        var sw = $("storiesWrap"); if (sw) sw.innerHTML = '<p class="load-error">Stories are coming soon.</p>';
      }
    }).catch(function (e) {
      console.error("Portfolio load error", e);
      var msg = '<p class="load-error">We couldn\u2019t load our stories just now. Please refresh the page or try again in a moment.</p>';
      var sw = $("storiesWrap"); if (sw) sw.innerHTML = msg;
      var g = $("archiveGrid"); if (g) g.innerHTML = "";
      var st = $("pfStats"); if (st) st.hidden = true;
    });
    window.addEventListener("resize", debounce(layoutAll, 120));
  }

  function debounce(fn, ms) { var t; return function () { clearTimeout(t); t = setTimeout(fn, ms); }; }

  /* ---------- data ---------- */
  function flatten(ps) {
    var out = [];
    ps.forEach(function (p) {
      var items = (p.image_items && p.image_items.length) ? p.image_items : (p.images || [p.image]).map(function (u) { return { url: u, alt: "" }; });
      items.forEach(function (it, i) {
        if (!it.url) return;
        out.push({ src: it.url, alt: it.alt || (p.title + " — photograph " + (i + 1)), cat: p.category, pid: p.id, title: p.title });
      });
    });
    return out;
  }

  /* Spread categories proportionally so "All" is not 64 weddings followed by a handful of other work. */
  function interleave(groups) {
    var total = groups.reduce(function (n, g) { return n + g.length; }, 0), used = groups.map(function () { return 0; }), out = [];
    for (var i = 0; i < total; i++) {
      var best = -1, bestScore = Infinity;
      groups.forEach(function (g, k) {
        if (used[k] >= g.length) return;
        var score = (used[k] + 0.5) / g.length;
        if (score < bestScore) { bestScore = score; best = k; }
      });
      out.push(groups[best][used[best]++]);
    }
    return out;
  }

  /* ---------- stats (only figures that have a value; counts are always real) ---------- */
  function renderStats(s) {
    var wrap = $("pfStats"); if (!wrap) return;
    s = s || {};
    var items = [
      { n: s.weddings, l: "Weddings Captured" },
      { n: s.years, l: "Years of Artistry" },
      { n: s.countries, l: "Countries Covered" },
      { n: s.moments, l: "Moments Preserved" },
      { n: photos.length ? String(photos.length) : "", l: "Photographs Showcased" },
      { n: projects.length ? String(projects.length) : "", l: projects.length === 1 ? "Collection" : "Collections" }
    ].filter(function (i) { return i.n !== undefined && i.n !== null && String(i.n).trim() !== ""; }).slice(0, 4);
    if (!items.length) { wrap.hidden = true; return; }
    wrap.style.setProperty("--n", items.length);
    wrap.innerHTML = items.map(function (i) {
      return '<div class="pf-stat"><div class="num">' + esc(i.n) + '</div><div class="lbl">' + esc(i.l) + '</div></div>';
    }).join("");
  }

  /* ---------- collections ---------- */
  function renderCollections(ps) {
    var wrap = $("storiesWrap"); if (!wrap) return;
    wrap.innerHTML = "";
    ps.forEach(function (p, i) {
      var count = (p.images && p.images.length) || 1;
      var couple = p.couple && p.couple !== p.title && !/collection$/i.test(p.couple) ? p.couple : "";
      var when = p.date || (p.year ? String(p.year) : "");
      var a = document.createElement("article");
      a.className = "story";
      a.innerHTML =
        '<div class="story-media">' +
          '<button type="button" class="story-main" data-open="' + esc(p.id) + '" data-start="0" aria-label="Open the ' + esc(p.title) + ' gallery">' +
            '<img src="' + esc(pick(p, 0)) + '" alt="' + esc(p.title) + '" loading="lazy" decoding="async"/>' +
            '<span class="m-num">' + pad(i + 1) + '</span>' +
          '</button>' +
          '<button type="button" class="story-detail" data-open="' + esc(p.id) + '" data-start="1" aria-label="Open more from ' + esc(p.title) + '" tabindex="-1">' +
            '<img src="' + esc(pick(p, 1)) + '" alt="" loading="lazy" decoding="async"/>' +
          '</button>' +
        '</div>' +
        '<div class="story-text">' +
          '<div class="st-meta"><span class="st-idx">' + pad(i + 1) + '</span><span>' + esc(p.category) + '</span><span>·</span><span>' + count + (count === 1 ? ' photograph' : ' photographs') + '</span>' + (when ? '<span>·</span><span>' + esc(when) + '</span>' : '') + '</div>' +
          '<h2>' + esc(p.title) + '</h2>' +
          (couple ? '<div class="st-couple">' + esc(couple) + '</div>' : '') +
          (p.description ? '<p>' + esc(p.description) + '</p>' : '') +
          (p.location ? '<span class="st-loc">' + esc(p.location) + '</span>' : '') +
          '<div class="story-actions">' +
            '<button type="button" class="story-view" data-open="' + esc(p.id) + '" data-start="0">View collection</button>' +
            '<button type="button" class="story-link" data-filter="' + esc(p.category) + '">See in gallery</button>' +
          '</div>' +
        '</div>';
      wrap.appendChild(a);
    });
    wrap.addEventListener("click", function (e) {
      var o = e.target.closest("[data-open]");
      if (o) { openProject(o.getAttribute("data-open"), parseInt(o.getAttribute("data-start") || "0", 10)); return; }
      var f = e.target.closest("[data-filter]");
      if (f) {
        setActiveChip(f.getAttribute("data-filter"));
        applyFilter(f.getAttribute("data-filter"));
        var g = $("gallery"); if (g) g.scrollIntoView({ behavior: S.reduced ? "auto" : "smooth", block: "start" });
      }
    });
    if (S.observeReveals) S.observeReveals(wrap);
  }

  function openProject(id, start) {
    var p = projects.filter(function (x) { return x.id === id; })[0];
    if (!p) return;
    var imgs = p.image_items && p.image_items.length ? p.image_items.map(function (i) { return { src: i.url, thumb: i.url, alt: i.alt || p.title }; })
      : (p.images || [p.image]).map(function (u) { return { src: u, thumb: u, alt: p.title }; });
    openViewer(imgs, Math.min(start || 0, imgs.length - 1), p.title, p.category);
  }

  function openViewer(items, index, title, sub) {
    if (!window.StudioLightbox) return;
    window.StudioLightbox.open({ title: title, subtitle: sub, items: items, index: index });
  }

  /* ---------- filters ---------- */
  function renderFilters() {
    var box = $("filters"); if (!box) return;
    var cats = [];
    projects.forEach(function (p) { if (cats.indexOf(p.category) < 0) cats.push(p.category); });
    var counts = {};
    photos.forEach(function (p) { counts[p.cat] = (counts[p.cat] || 0) + 1; });
    var all = ["All"].concat(cats);
    box.innerHTML = all.map(function (c, i) {
      var n = c === "All" ? photos.length : (counts[c] || 0);
      return '<button type="button" class="filter-chip' + (i === 0 ? " active" : "") + '" data-cat="' + esc(c) + '" aria-pressed="' + (i === 0) + '">' + esc(c) + ' <span class="n">' + n + '</span></button>';
    }).join("");
    if (all.length < 3) box.closest(".pf-filterbar").hidden = true;   // a single category needs no filter
    box.addEventListener("click", function (e) {
      var chip = e.target.closest(".filter-chip"); if (!chip) return;
      var cat = chip.getAttribute("data-cat");
      setActiveChip(cat); applyFilter(cat);
    });
  }

  function setActiveChip(cat) {
    document.querySelectorAll("#filters .filter-chip").forEach(function (c) {
      var on = c.getAttribute("data-cat") === cat;
      c.classList.toggle("active", on); c.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function applyFilter(cat) {
    filter = cat;
    if (cat === "All") {
      var order = [], groups = {};
      photos.forEach(function (p) { if (!groups[p.cat]) { groups[p.cat] = []; order.push(p.cat); } groups[p.cat].push(p); });
      list = interleave(order.map(function (c) { return groups[c]; }));
    } else {
      list = photos.filter(function (p) { return p.cat === cat; });
    }
    var grid = $("archiveGrid"); if (grid) grid.innerHTML = "";
    shown = 0;
    showMore();
  }

  /* ---------- masonry grid ---------- */
  function showMore() {
    var grid = $("archiveGrid"); if (!grid) return;
    var from = shown, to = Math.min(list.length, shown + BATCH);
    var frag = document.createDocumentFragment();
    for (var i = from; i < to; i++) frag.appendChild(tile(list[i], i));
    grid.appendChild(frag);
    shown = to;
    layoutAll();
    observeTiles(grid);
    var more = $("pfMore");
    if (more) {
      more.hidden = list.length <= BATCH;
      var cnt = $("pfShown"); if (cnt) cnt.textContent = "Showing " + shown + " of " + list.length;
      var btn = $("pfMoreBtn"); if (btn) { btn.hidden = shown >= list.length; if (!btn.__bound) { btn.__bound = true; btn.addEventListener("click", showMore); } }
    }
  }

  function tile(ph, i) {
    var li = document.createElement("div");
    li.className = "pf-item";
    li.setAttribute("data-card", "");
    li.innerHTML =
      '<button type="button" class="pf-tile" data-i="' + i + '" aria-label="View photograph ' + (i + 1) + ' — ' + esc(ph.cat) + '">' +
        '<img src="' + esc(ph.src) + '" alt="' + esc(ph.alt) + '" loading="' + (i < 12 ? "eager" : "lazy") + '" decoding="async"/>' +
        '<span class="pf-cap"><span class="c">' + esc(ph.cat) + '</span><span class="i">' + pad(i + 1) + '</span></span>' +
      '</button>';
    var img = li.querySelector("img");
    img.addEventListener("load", function () { setSpan(li); });
    li.querySelector(".pf-tile").addEventListener("click", function () {
      var items = list.map(function (p) { return { src: p.src, thumb: p.src, alt: p.alt }; });
      openViewer(items, i, filter === "All" ? "Portfolio" : filter + " Photography", filter === "All" ? "360 Studios" : "360 Studios · Portfolio");
    });
    return li;
  }

  function metrics() {
    var grid = $("archiveGrid"); if (!grid) return null;
    var cs = getComputedStyle(grid);
    var cols = cs.gridTemplateColumns.split(" ").length || 1;
    var gap = parseFloat(cs.columnGap) || 16;
    return { colW: (grid.clientWidth - gap * (cols - 1)) / cols, gap: gap };
  }

  function setSpan(item, m) {
    m = m || metrics(); if (!m) return;
    var img = item.querySelector("img");
    var ar = img && img.naturalWidth ? img.naturalHeight / img.naturalWidth : 1.25;   // sensible placeholder until the photo loads
    ar = Math.max(0.58, Math.min(1.8, ar));
    item.style.gridRowEnd = "span " + Math.ceil((m.colW * ar + m.gap) / ROW);
  }

  function layoutAll() {
    var m = metrics(); if (!m) return;
    document.querySelectorAll("#archiveGrid .pf-item").forEach(function (it) { setSpan(it, m); });
  }

  var io;
  function observeTiles(grid) {
    if (!("IntersectionObserver" in window)) { grid.querySelectorAll(".pf-item").forEach(function (n) { n.classList.add("in"); }); return; }
    if (!io) io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { threshold: 0.08, rootMargin: "0px 0px -4% 0px" });
    grid.querySelectorAll(".pf-item:not(.in)").forEach(function (n) { io.observe(n); });
  }
})();
