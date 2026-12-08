/* ===== 360 Studios — shared UI (loaded on every page) ===== */
(function () {
  "use strict";
  var S = (window.S = window.S || {});
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var finePointer = window.matchMedia && window.matchMedia("(min-width:901px) and (hover:hover) and (pointer:fine)").matches;
  S.reduced = reduced;
  document.documentElement.classList.add("js");
  // Signals that the intro is over (drives hero line reveals). Hard fallback so content can never stay hidden.
  function loaded() { document.body && document.body.classList.add("is-loaded"); }
  window.addEventListener("load", function () { setTimeout(loaded, reduced ? 0 : 250); });
  setTimeout(loaded, 3000);

  /* ---------- helpers ---------- */
  S.esc = function (s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };
  S.api = window.studioApi = function (path) { return (window.STUDIO_API_BASE || "/api") + path; };
  S.get = function (path) {
    return fetch(S.api(path), { headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
  };
  var cache = {};
  S.once = function (k, fn) { return cache[k] || (cache[k] = fn()); };
  S.site = function () { return S.once("site", function () { return S.get("/site").catch(function () { return null; }); }); };
  S.projects = function () { return S.once("projects", function () { return S.get("/projects"); }); };
  S.slugify = function (t) { return String(t).toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""); };
  S.pad = function (n) { return String(n).padStart(2, "0"); };
  S.ready = function (fn) { if (document.readyState !== "loading") fn(); else document.addEventListener("DOMContentLoaded", fn); };
  S.imgUrl = function (u, w) {
    if (!u) return u;
    if (/images\.unsplash\.com|images\.pexels\.com/.test(u)) return u.replace(/([?&]w=)\d+/, "$1" + w);
    if (u.indexOf("/media/portfolio/") === 0 && w <= 900) return u.replace("/media/portfolio/", "/media/portfolio/thumb/");
    return u;
  };
  S.track = function (name, params) { if (S.analytics) S.analytics.send(name, params || {}); };

  S.toast = window.sToast = function (msg, isErr) {
    var wrap = document.getElementById("toastWrap");
    if (!wrap) { wrap = document.createElement("div"); wrap.className = "toast-wrap"; wrap.id = "toastWrap"; document.body.appendChild(wrap); }
    wrap.setAttribute("role", "status"); wrap.setAttribute("aria-live", "polite");
    var t = document.createElement("div");
    t.className = "toast" + (isErr ? " err" : "");
    t.innerHTML = '<div class="tt">' + (isErr ? "Something went wrong" : "360 Studios") + '</div><div class="tm">' + S.esc(msg) + "</div>";
    wrap.appendChild(t);
    requestAnimationFrame(function () { t.classList.add("show"); });
    setTimeout(function () { t.classList.remove("show"); setTimeout(function () { t.remove(); }, 500); }, isErr ? 6000 : 4800);
  };

  /* A broken photo must never leave a hole: hide the image, and drop its card if it has one. */
  document.addEventListener("error", function (e) {
    var t = e.target;
    if (t && t.tagName === "IMG" && !t.getAttribute("data-failed")) {
      t.setAttribute("data-failed", "1");
      t.classList.add("img-failed");
      var card = t.closest("[data-card]");
      if (card) card.hidden = true;
    }
  }, true);

  S.ready(function () {
    var html = document.documentElement;
    var y = document.getElementById("year");
    if (y) y.textContent = new Date().getFullYear();
    var main = document.getElementById("main");
    if (main && !main.hasAttribute("tabindex")) main.setAttribute("tabindex", "-1");

    /* ---------- header + progress ---------- */
    var header = document.getElementById("siteHeader");
    var progress = document.getElementById("scrollProgress");
    function onScroll() {
      var sy = window.scrollY;
      if (header) header.classList.toggle("scrolled", sy > 40);
      if (progress) {
        var h = document.documentElement.scrollHeight - window.innerHeight;
        progress.style.width = (sy / (h || 1)) * 100 + "%";
      }
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    /* ---------- mobile menu (focus managed) ---------- */
    var toggle = document.getElementById("menuToggle");
    var mobile = document.getElementById("mobileMenu");
    if (toggle && mobile) {
      toggle.setAttribute("aria-controls", "mobileMenu");
      toggle.setAttribute("aria-expanded", "false");
      toggle.setAttribute("aria-label", "Open menu");
      mobile.setAttribute("aria-hidden", "true");
      var setMenu = function (open) {
        toggle.classList.toggle("open", open);
        mobile.classList.toggle("open", open);
        document.body.classList.toggle("menu-open", open);
        document.body.style.overflow = open ? "hidden" : "";
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
        toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
        mobile.setAttribute("aria-hidden", open ? "false" : "true");
        if (open) { var first = mobile.querySelector("a"); if (first) setTimeout(function () { first.focus(); }, 60); }
      };
      toggle.addEventListener("click", function () { setMenu(!mobile.classList.contains("open")); });
      mobile.querySelectorAll("a").forEach(function (a) { a.addEventListener("click", function () { setMenu(false); }); });
      document.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && mobile.classList.contains("open")) { setMenu(false); toggle.focus(); }
      });
      window.addEventListener("resize", function () { if (window.innerWidth > 1080) setMenu(false); });
    }

    /* ---------- desktop dropdown (keyboard + touch) ---------- */
    document.querySelectorAll(".nav-dd").forEach(function (dd) {
      var btn = dd.querySelector(".nav-dd-btn");
      if (!btn) return;
      btn.setAttribute("type", "button");
      btn.setAttribute("aria-haspopup", "true");
      btn.setAttribute("aria-expanded", "false");
      function set(open) { dd.classList.toggle("open", open); btn.setAttribute("aria-expanded", open ? "true" : "false"); }
      btn.addEventListener("click", function () { set(!dd.classList.contains("open")); });
      dd.addEventListener("keydown", function (e) { if (e.key === "Escape") { set(false); btn.focus(); } });
      document.addEventListener("click", function (e) { if (!dd.contains(e.target)) set(false); });
    });

    /* ---------- custom cursor (fine pointers only; native cursor is never hidden unless this runs) ---------- */
    var cur = document.getElementById("cursor");
    var dot = document.getElementById("cursorDot");
    var HOVER = "a,button,.hframe,.acard,.acard2,.pf,.jcard,.vproj,.story-main,.story-detail,.lb-thumbs button,.fp-img,.exp-item,.gcell,.pcard,.opt";
    if (cur && dot && finePointer && !reduced) {
      html.classList.add("has-cursor");
      var cx = 0, cy = 0, tx = 0, ty = 0, moved = false;
      window.addEventListener("mousemove", function (e) {
        tx = e.clientX; ty = e.clientY; dot.style.left = tx + "px"; dot.style.top = ty + "px";
        if (!moved) { cx = tx; cy = ty; moved = true; }
      });
      (function loop() { cx += (tx - cx) * 0.16; cy += (ty - cy) * 0.16; cur.style.left = cx + "px"; cur.style.top = cy + "px"; requestAnimationFrame(loop); })();
      document.addEventListener("mouseover", function (e) {
        var el = e.target.closest ? e.target.closest(HOVER) : null;
        cur.classList.toggle("hover", !!el);
        var lab = e.target.closest ? e.target.closest("[data-cursor]") : null;
        cur.classList.toggle("label", !!lab);
        cur.setAttribute("data-label", lab ? lab.getAttribute("data-cursor") : "");
      });
    }
    window.attachCursorHovers = function () {}; // hover is delegated now; kept for older callers

    /* ---------- reveals ---------- */
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    var IMG_BOXES = ".pf-img,.vproj,.acard-img,.jcard-img,.tl-img,.jc-img,.fp-img,.story-main,.story-detail";
    var TITLES = ".serif-h2,.ph-title,.ct-title,.pf-hero-title,.jr-title,.ab-name-big,.pl-title";
    S.observeReveals = window.observeReveals = function (root) {
      root = root || document;
      if (!reduced) {
        root.querySelectorAll(IMG_BOXES).forEach(function (b) { b.classList.add("img-reveal"); });
        root.querySelectorAll(TITLES).forEach(function (t) { t.classList.add("reveal-title"); });
      }
      root.querySelectorAll(".reveal:not(.in),.img-reveal:not(.in),.reveal-title:not(.in)").forEach(function (el) { io.observe(el); });
    };
    S.observeReveals();

    /* ---------- parallax ---------- */
    var pxEls = [];
    S.initParallax = function (root) {
      (root || document).querySelectorAll("[data-parallax]").forEach(function (el) { if (pxEls.indexOf(el) < 0) pxEls.push(el); });
    };
    [[".meet-imgs .mi-b", 0.09], [".pf-hero-title", 0.06], [".ct-title", 0.05], [".jr-title", 0.05]].forEach(function (p) {
      var el = document.querySelector(p[0]); if (el) el.setAttribute("data-parallax", p[1]);
    });
    S.initParallax();
    var ticking = false;
    function parallax() {
      ticking = false;
      var vh = window.innerHeight;
      pxEls.forEach(function (el) {
        var r = el.parentElement.getBoundingClientRect();
        if (r.bottom < -200 || r.top > vh + 200) return;
        var off = (r.top + r.height / 2 - vh / 2) * -parseFloat(el.getAttribute("data-parallax"));
        el.style.transform = "translate3d(0," + off.toFixed(1) + "px,0)";
      });
    }
    if (!reduced && window.innerWidth > 700) {
      window.addEventListener("scroll", function () { if (!ticking) { ticking = true; requestAnimationFrame(parallax); } }, { passive: true });
      window.addEventListener("resize", parallax);
      parallax();
    }

    /* ---------- magnetic buttons ---------- */
    if (finePointer && !reduced) {
      document.querySelectorAll(".btn-book,.btn-outline,.btn-submit,.mm-book").forEach(function (b) {
        b.addEventListener("mousemove", function (e) {
          var r = b.getBoundingClientRect();
          b.style.transform = "translate(" + ((e.clientX - r.left - r.width / 2) * 0.16).toFixed(1) + "px," + ((e.clientY - r.top - r.height / 2) * 0.22).toFixed(1) + "px)";
        });
        b.addEventListener("mouseleave", function () { b.style.transform = ""; });
      });
    }

    /* ---------- page transitions ---------- */
    if (!reduced) {
      var veil = document.createElement("div");
      veil.className = "page-veil";
      veil.setAttribute("aria-hidden", "true");
      document.body.appendChild(veil);
      document.addEventListener("click", function (e) {
        if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        var a = e.target.closest && e.target.closest("a[href]");
        if (!a || a.target === "_blank" || a.hasAttribute("download")) return;
        var u; try { u = new URL(a.href, location.href); } catch (_) { return; }
        if (u.origin !== location.origin || /\.(jpe?g|png|webp|zip|pdf)$/i.test(u.pathname) || u.pathname.indexOf("/api/") === 0) return;
        if (u.pathname === location.pathname && u.search === location.search) return; // same page / hash jump
        e.preventDefault();
        document.body.classList.add("leaving");
        setTimeout(function () { location.href = u.href; }, 340);
      });
      window.addEventListener("pageshow", function (e) { if (e.persisted) document.body.classList.remove("leaving"); });
    }

    /* ---------- site config: socials + WhatsApp tracking ---------- */
    S.site().then(function (cfg) {
      var social = (cfg && cfg.social) || {};
      document.querySelectorAll("[data-social]").forEach(function (a) {
        var url = social[a.getAttribute("data-social")];
        if (url) { a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.hidden = false; } else { a.hidden = true; }
      });
      // never leave an empty "social" shell behind when nothing is configured
      document.querySelectorAll(".s-links,.social-rail").forEach(function (box) {
        var any = box.querySelector("a:not([hidden])");
        var host = box.classList.contains("social-rail") ? box : box.closest("section");
        if (host) host.hidden = !any;
      });
      document.querySelectorAll("[data-social-col]").forEach(function (c) { c.hidden = !c.querySelector("a:not([hidden])"); });
    });
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest('a[href^="https://wa.me/"]');
      if (a) S.track("whatsapp_click", { location: a.getAttribute("data-wa") || "link" });
    });

    S.bindForms();
  });

  /* ======================= forms ======================= */
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  function fieldOf(input) { return input.closest(".field") || input.parentElement; }
  function showErr(input, msg) {
    var f = fieldOf(input);
    var e = f.querySelector(".field-err");
    if (!e) { e = document.createElement("div"); e.className = "field-err"; e.id = "err-" + (input.id || Math.random().toString(36).slice(2)); f.appendChild(e); }
    e.textContent = msg;
    input.setAttribute("aria-invalid", "true");
    input.setAttribute("aria-describedby", e.id);
  }
  function clearErr(input) {
    var e = fieldOf(input).querySelector(".field-err");
    if (e) e.remove();
    input.removeAttribute("aria-invalid"); input.removeAttribute("aria-describedby");
  }
  S.showErr = showErr; S.clearErr = clearErr;

  var uid = 0;
  S.labelFields = function (scope) {
    scope.querySelectorAll(".field").forEach(function (f) {
      var lab = f.querySelector(":scope > label"), inp = f.querySelector("input,select,textarea");
      if (lab && inp && !lab.htmlFor) { if (!inp.id) inp.id = "f" + ++uid + "-" + (inp.name || "x"); lab.htmlFor = inp.id; }
    });
  };

  S.bindForms = function () {
    S.labelFields(document);
    document.querySelectorAll("form[data-endpoint]").forEach(function (form) {
      if (form.__bound) return; form.__bound = true;
      form.setAttribute("novalidate", "");
      var hp = document.createElement("div");
      hp.className = "hp"; hp.setAttribute("aria-hidden", "true");
      hp.innerHTML = '<label>Leave this empty<input type="text" name="website" tabindex="-1" autocomplete="off"></label>';
      form.appendChild(hp);
      form.addEventListener("input", function (e) { if (e.target.matches("input,textarea,select")) clearErr(e.target); });
      form.addEventListener("submit", function (e) { e.preventDefault(); submit(form); });
    });
  };

  function validate(form, ep) {
    var bad = null;
    function need(name, test, msg) {
      var i = form.elements[name];
      if (!i) return;
      if (!test((i.value || "").trim())) { showErr(i, msg); bad = bad || i; }
    }
    if (ep !== "/newsletter") need("name", function (v) { return v.length > 0; }, "Please enter your name.");
    need("email", function (v) { return EMAIL.test(v); }, "Please enter a valid email address.");
    if (form.elements.message && form.elements.message.required) need("message", function (v) { return v.length > 0; }, "Please add a short message.");
    var ed = form.elements.event_date;
    if (ed && ed.value && ed.value < new Date().toISOString().slice(0, 10)) { showErr(ed, "The event date can't be in the past."); bad = bad || ed; }
    if (bad) bad.focus();
    return !bad;
  }

  function submit(form) {
    var ep = form.getAttribute("data-endpoint");
    form.querySelectorAll(".field-err").forEach(function (e) { e.remove(); });
    if (!validate(form, ep)) return;
    var data = {};
    new FormData(form).forEach(function (v, k) { data[k] = v; });
    if (ep === "/booking") data.source = "form";
    var btn = form.querySelector("button[type=submit]");
    var label = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "Sending…"; }
    fetch(S.api(ep), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (o) { return { ok: r.ok, o: o }; }); })
      .then(function (res) {
        if (res.ok && res.o.ok) {
          S.track(ep === "/booking" ? "booking_request" : ep === "/newsletter" ? "newsletter_signup" : "generate_lead", { form: ep.slice(1) });
          if (ep === "/booking" && res.o.ref) return success(form, res.o);
          S.toast(res.o.message || "Thank you!"); form.reset();
        } else {
          var first = ((res.o && res.o.detail) || [])[0] || {};
          var inp = first.field && form.elements[first.field];
          if (inp) { showErr(inp, first.msg); inp.focus(); }
          S.toast(first.msg || "Please check your details and try again.", true);
        }
      })
      .catch(function () { S.toast("We couldn't reach the studio's server. Please check your connection and try again, or WhatsApp us.", true); })
      .finally(function () { if (btn) { btn.disabled = false; btn.textContent = label; } });
  }

  function success(form, out) {
    var box = document.createElement("div");
    box.className = "form-success"; box.setAttribute("role", "status"); box.tabIndex = -1;
    box.innerHTML = '<span class="fs-tick" aria-hidden="true">&#10003;</span><h3>Request received</h3><p>' + S.esc(out.message) + "</p>" +
      '<div class="fs-ref">Reference <b>' + S.esc(out.ref) + "</b></div>" +
      '<div class="fs-actions"><a class="btn-submit wa" data-wa="booking-confirmation" target="_blank" rel="noopener" href="' + S.esc(out.whatsapp_url) +
      '">Send these details on WhatsApp</a><button type="button" class="fs-again">Send another request</button></div>';
    form.hidden = true;
    form.parentNode.insertBefore(box, form.nextSibling);
    form.reset();
    box.focus();
    box.querySelector(".fs-again").addEventListener("click", function () { box.remove(); form.hidden = false; });
  }
})();
