/* ===== 360 Studios — full-screen gallery viewer (home, portfolio and client galleries) =====
   StudioLightbox.open({ title, subtitle, items:[{src, thumb, alt}], index, shareUrl:(i)=>string,
     onChange:(i)=>void, onClose:()=>void, related:[{title, thumb, onSelect}],
     actions:[{id,label,html,href?:(i)=>string,onClick?:(i,btn)=>void,update?:(i,btn)=>void}] }) */
(function () {
  "use strict";
  var S = window.S || {};
  var root, st, opener, wheelLock = 0;
  var Z = { s: 1, x: 0, y: 0 };
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function esc(s) { return (S.esc || String)(s); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  function build() {
    root = el("div", "lb");
    root.setAttribute("role", "dialog"); root.setAttribute("aria-modal", "true"); root.setAttribute("aria-label", "Photo gallery");
    root.innerHTML =
      '<div class="lb-top"><div class="lb-head"><div class="lb-title"></div><div class="lb-sub"></div></div>' +
      '<div class="lb-tools" role="toolbar" aria-label="Gallery tools"><span class="lb-actions"></span>' +
      '<button type="button" class="lb-btn" data-a="zoomout" aria-label="Zoom out">&minus;</button>' +
      '<button type="button" class="lb-btn" data-a="zoomin" aria-label="Zoom in">+</button>' +
      '<button type="button" class="lb-btn" data-a="share" aria-label="Share link to this photo">Share</button>' +
      '<button type="button" class="lb-btn" data-a="full" aria-label="Toggle full screen">Full screen</button>' +
      '<button type="button" class="lb-btn lb-x" data-a="close" aria-label="Close gallery">&#10005;</button></div></div>' +
      '<button type="button" class="lb-nav lb-prev" data-a="prev" aria-label="Previous photo">&#8592;</button>' +
      '<div class="lb-stage" tabindex="-1"><img class="lb-img" alt="" draggable="false"><div class="lb-spin" aria-hidden="true"></div></div>' +
      '<button type="button" class="lb-nav lb-next" data-a="next" aria-label="Next photo">&#8594;</button>' +
      '<div class="lb-bottom"><div class="lb-related" hidden></div><div class="lb-thumbs"></div><div class="lb-count" aria-live="polite"></div></div>' +
      '<div class="lb-hint" aria-hidden="true">Arrow keys to browse &middot; + / &minus; to zoom &middot; Esc to close</div>';
    document.body.appendChild(root);
    root.addEventListener("click", function (e) {
      var b = e.target.closest("[data-a]");
      if (!b) return;
      var a = b.getAttribute("data-a");
      if (a === "close") close(); else if (a === "prev") step(-1); else if (a === "next") step(1);
      else if (a === "zoomin") zoom(1.5); else if (a === "zoomout") zoom(1 / 1.5);
      else if (a === "share") share(); else if (a === "full") fullscreen();
    });
    var stage = root.querySelector(".lb-stage"), img = root.querySelector(".lb-img");
    stage.addEventListener("click", function (e) { if (e.target === stage && Z.s === 1) close(); });
    img.addEventListener("dblclick", function (e) { toggleZoom(e); });
    stage.addEventListener("wheel", function (e) {
      e.preventDefault();
      var now = Date.now(); if (now - wheelLock < 30) return; wheelLock = now;
      zoom(e.deltaY < 0 ? 1.25 : 0.8, e.clientX, e.clientY);
    }, { passive: false });
    pointers(stage, img);
    document.addEventListener("keydown", onKey);
    document.addEventListener("fullscreenchange", function () { var b = root.querySelector('[data-a="full"]'); if (b) b.classList.toggle("on", !!document.fullscreenElement); });
    if (!document.documentElement.requestFullscreen) root.querySelector('[data-a="full"]').hidden = true;
  }

  function pointers(stage, img) {
    var pts = {}, start = null, pinch = null;
    stage.addEventListener("pointerdown", function (e) {
      if (e.target.closest("button")) return;
      stage.setPointerCapture(e.pointerId);
      pts[e.pointerId] = { x: e.clientX, y: e.clientY };
      var ids = Object.keys(pts);
      if (ids.length === 2) { var a = pts[ids[0]], b = pts[ids[1]]; pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), s: Z.s }; start = null; }
      else start = { x: e.clientX, y: e.clientY, zx: Z.x, zy: Z.y };
      img.classList.add("drag");
    });
    stage.addEventListener("pointermove", function (e) {
      if (!pts[e.pointerId]) return;
      pts[e.pointerId] = { x: e.clientX, y: e.clientY };
      var ids = Object.keys(pts);
      if (ids.length === 2 && pinch) {
        var a = pts[ids[0]], b = pts[ids[1]];
        Z.s = clamp(pinch.s * Math.hypot(a.x - b.x, a.y - b.y) / pinch.d, 1, 5); apply(); return;
      }
      if (!start) return;
      var dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (Z.s > 1) { Z.x = start.zx + dx; Z.y = start.zy + dy; apply(); }
      else { img.style.transform = "translate(" + dx * 0.6 + "px," + Math.max(0, dy) * 0.6 + "px)"; img.style.opacity = String(1 - Math.min(0.5, Math.abs(dx) / 600)); }
    });
    function end(e) {
      if (!pts[e.pointerId]) return;
      delete pts[e.pointerId];
      if (Object.keys(pts).length) return;
      img.classList.remove("drag"); pinch = null;
      if (start && Z.s === 1) {
        var dx = e.clientX - start.x, dy = e.clientY - start.y;
        img.style.opacity = ""; start = null;
        if (dy > 110 && Math.abs(dy) > Math.abs(dx)) return close();
        apply();
        if (Math.abs(dx) > 55 && Math.abs(dx) > Math.abs(dy)) return step(dx < 0 ? 1 : -1);
      }
      if (Z.s > 1) clampPan();
      start = null;
    }
    stage.addEventListener("pointerup", end); stage.addEventListener("pointercancel", end);
  }

  function apply() {
    var img = root.querySelector(".lb-img");
    img.style.transform = Z.s === 1 && !Z.x && !Z.y ? "" : "translate(" + Z.x + "px," + Z.y + "px) scale(" + Z.s + ")";
    root.classList.toggle("zoomed", Z.s > 1);
  }
  function clampPan() {
    var img = root.querySelector(".lb-img"), sg = root.querySelector(".lb-stage");
    var mx = Math.max(0, (img.clientWidth * Z.s - sg.clientWidth) / 2), my = Math.max(0, (img.clientHeight * Z.s - sg.clientHeight) / 2);
    Z.x = clamp(Z.x, -mx, mx); Z.y = clamp(Z.y, -my, my); apply();
  }
  function zoom(f, cx, cy) {
    var old = Z.s; Z.s = clamp(Z.s * f, 1, 5);
    if (Z.s === 1) { Z.x = Z.y = 0; }
    else if (cx != null) { var r = root.querySelector(".lb-stage").getBoundingClientRect(); Z.x -= (cx - (r.left + r.width / 2)) * (Z.s / old - 1); Z.y -= (cy - (r.top + r.height / 2)) * (Z.s / old - 1); }
    apply(); if (Z.s > 1) clampPan();
  }
  function toggleZoom(e) { if (Z.s > 1) { Z = { s: 1, x: 0, y: 0 }; apply(); } else zoom(2.5, e.clientX, e.clientY); }

  function onKey(e) {
    if (!root || !root.classList.contains("open")) return;
    var k = e.key;
    if (k === "Escape") { if (!document.fullscreenElement) close(); }
    else if (k === "ArrowRight") step(1); else if (k === "ArrowLeft") step(-1);
    else if (k === "Home") go(0); else if (k === "End") go(st.items.length - 1);
    else if (k === "+" || k === "=") zoom(1.5); else if (k === "-" || k === "_") zoom(1 / 1.5);
    else if (k === "0") { Z = { s: 1, x: 0, y: 0 }; apply(); }
    else if (k === "Tab") trap(e); else return;
    if (k !== "Tab") e.preventDefault();
  }
  function trap(e) {
    var f = Array.prototype.filter.call(root.querySelectorAll("button:not([hidden]),a[href]"), function (n) { return n.offsetParent !== null; });
    if (!f.length) return;
    var first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { last.focus(); e.preventDefault(); }
    else if (!e.shiftKey && document.activeElement === last) { first.focus(); e.preventDefault(); }
  }
  function step(d) { if (st && st.items.length > 1) go((st.i + d + st.items.length) % st.items.length); }

  function go(i) {
    if (!st || !st.items.length) return;
    st.i = i; Z = { s: 1, x: 0, y: 0 };
    var it = st.items[i], img = root.querySelector(".lb-img");
    root.classList.add("loading");
    img.classList.remove("show"); img.style.transform = ""; img.style.opacity = "";
    var pre = new Image();
    pre.onload = function () {
      if (!st || st.items[st.i] !== it) return;
      img.src = it.src; img.alt = it.alt || ""; root.classList.remove("loading");
      requestAnimationFrame(function () { img.classList.add("show"); });
      var nx = st.items[(i + 1) % st.items.length]; if (nx && nx !== it) new Image().src = nx.src;
    };
    pre.onerror = function () { // broken photo: drop it silently instead of showing a hole
      if (!st) return;
      var k = st.items.indexOf(it); if (k < 0) return;
      st.items.splice(k, 1);
      if (!st.items.length) { close(); if (S.toast) S.toast("Those photos couldn't be loaded right now.", true); return; }
      renderThumbs(); go(Math.min(k, st.items.length - 1));
    };
    pre.src = it.src;
    root.querySelector(".lb-count").textContent = S.pad(i + 1) + " / " + S.pad(st.items.length);
    root.querySelectorAll(".lb-thumbs button").forEach(function (b, n) {
      b.classList.toggle("active", n === i);
      if (n === i) { b.setAttribute("aria-current", "true"); b.scrollIntoView({ block: "nearest", inline: "center" }); } else b.removeAttribute("aria-current");
    });
    var single = st.items.length < 2;
    root.querySelector(".lb-prev").hidden = root.querySelector(".lb-next").hidden = single;
    st.actions.forEach(function (a) {
      var b = root.querySelector('[data-act="' + a.id + '"]');
      if (b && a.update) a.update(i, b, it);
      if (b && a.href) b.href = a.href(i, it);
    });
    if (st.onChange) st.onChange(i, it);
  }

  function renderThumbs() {
    var box = root.querySelector(".lb-thumbs");
    box.hidden = st.items.length < 2;
    box.innerHTML = "";
    st.items.forEach(function (it, n) {
      var b = el("button", "", '<img alt="" src="' + esc(it.thumb || it.src) + '" loading="lazy">');
      b.type = "button"; b.setAttribute("aria-label", "Photo " + (n + 1));
      b.addEventListener("click", function () { go(st.items.indexOf(it)); });
      b.querySelector("img").addEventListener("error", function () { b.hidden = true; });
      box.appendChild(b);
    });
  }

  function share() {
    var url = st.shareUrl ? st.shareUrl(st.i) : location.href;
    if (navigator.share) navigator.share({ title: st.title || document.title, url: url }).catch(function () {});
    else if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(function () { S.toast && S.toast("Link copied to clipboard."); }, function () { window.prompt("Copy this link:", url); });
    else window.prompt("Copy this link:", url);
    if (S.track) S.track("gallery_share", {});
  }
  function fullscreen() {
    if (document.fullscreenElement) document.exitFullscreen(); else if (root.requestFullscreen) root.requestFullscreen().catch(function () {});
  }

  function open(o) {
    if (!root) build();
    var items = (o.items || []).filter(function (x) { return x && x.src; });
    if (!items.length) return;
    st = { items: items.slice(), i: 0, title: o.title, shareUrl: o.shareUrl, onChange: o.onChange, onClose: o.onClose, actions: o.actions || [] };
    if (!document.body.classList.contains("lb-open")) opener = document.activeElement;
    root.querySelector(".lb-title").textContent = o.title || "";
    root.querySelector(".lb-sub").textContent = o.subtitle || "";
    root.querySelector('[data-a="share"]').hidden = !o.shareUrl;
    var acts = root.querySelector(".lb-actions"); acts.innerHTML = "";
    st.actions.forEach(function (a) {
      var b = el(a.href ? "a" : "button", "lb-btn", a.html || esc(a.label));
      if (!a.href) b.type = "button"; else b.setAttribute("download", "");
      b.setAttribute("data-act", a.id); b.setAttribute("aria-label", a.label);
      if (a.onClick) b.addEventListener("click", function (e) { e.preventDefault(); a.onClick(st.i, b, st.items[st.i]); });
      acts.appendChild(b);
    });
    var rel = root.querySelector(".lb-related");
    rel.innerHTML = ""; rel.hidden = !(o.related && o.related.length);
    if (!rel.hidden) {
      rel.appendChild(el("span", "lb-rel-h", "More stories"));
      o.related.slice(0, 4).forEach(function (r) {
        var b = el("button", "lb-rel", '<img alt="" src="' + esc(r.thumb) + '"><span>' + esc(r.title) + "</span>");
        b.type = "button"; b.addEventListener("click", function () { r.onSelect(); });
        b.querySelector("img").addEventListener("error", function () { b.hidden = true; });
        rel.appendChild(b);
      });
    }
    renderThumbs();
    document.body.classList.add("lb-open"); document.body.style.overflow = "hidden";
    root.classList.add("open");
    document.querySelectorAll("body > *:not(.lb):not(script)").forEach(function (n) { n.setAttribute("inert", ""); });
    go(clamp(o.index || 0, 0, items.length - 1));
    setTimeout(function () { var x = root.querySelector(".lb-x"); if (x) x.focus(); }, 50);
    if (S.track) S.track("gallery_open", {});
  }

  function close() {
    if (!root || !root.classList.contains("open")) return;
    if (document.fullscreenElement) document.exitFullscreen();
    root.classList.remove("open"); document.body.classList.remove("lb-open"); document.body.style.overflow = "";
    document.querySelectorAll("body > [inert]").forEach(function (n) { n.removeAttribute("inert"); });
    var cb = st && st.onClose; st = null;
    if (opener && opener.focus && document.contains(opener)) opener.focus();
    if (cb) cb();
  }

  window.StudioLightbox = { open: open, close: close, isOpen: function () { return !!(root && root.classList.contains("open")); } };
})();
