/* ===== 360 Studios — consent-gated analytics =====
   Providers are configured on the server (GA4_MEASUREMENT_ID and/or PLAUSIBLE_DOMAIN in backend/.env).
   If neither is set: no banner, no scripts, no tracking. Nothing loads or fires before the visitor accepts. */
(function () {
  "use strict";
  var S = (window.S = window.S || {});
  var KEY = "studio_consent_v1";
  var cfg = null, loaded = false;
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function store(v) { try { localStorage.setItem(KEY, v); } catch (e) { /* private mode: choice lasts this page only */ } }
  function addScript(src, attrs) {
    var s = document.createElement("script"); s.async = true; s.src = src;
    Object.keys(attrs || {}).forEach(function (k) { s.setAttribute(k, attrs[k]); });
    document.head.appendChild(s);
  }
  function load() {
    if (loaded || !cfg) return;
    loaded = true;
    if (cfg.ga4) {
      window.dataLayer = window.dataLayer || [];
      window.gtag = function () { window.dataLayer.push(arguments); };
      window.gtag("js", new Date());
      window.gtag("config", cfg.ga4, { anonymize_ip: true });
      addScript("https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(cfg.ga4));
    }
    if (cfg.plausible_domain) {
      window.plausible = window.plausible || function () { (window.plausible.q = window.plausible.q || []).push(arguments); };
      addScript(cfg.plausible_src, { "data-domain": cfg.plausible_domain, defer: "" });
    }
    S.analytics = { send: function (name, params) {
      if (window.gtag && cfg.ga4) window.gtag("event", name, params || {});
      if (window.plausible && cfg.plausible_domain) window.plausible(name, { props: params || {} });
    } };
  }
  function banner() {
    if (document.getElementById("consent")) return;
    var b = document.createElement("div");
    b.id = "consent"; b.className = "consent"; b.setAttribute("role", "dialog");
    b.setAttribute("aria-label", "Analytics consent");
    b.innerHTML = '<p>We\'d like to use privacy-conscious analytics to understand which pages and enquiries are helpful. ' +
      'Nothing is loaded unless you accept. <a href="privacy.html">Privacy notice</a></p>' +
      '<div class="consent-actions"><button type="button" class="c-decline">Decline</button><button type="button" class="c-accept">Accept</button></div>';
    document.body.appendChild(b);
    requestAnimationFrame(function () { b.classList.add("show"); });
    function close(choice) {
      store(choice); b.classList.remove("show");
      setTimeout(function () { b.remove(); }, 400);
      if (choice === "granted") load(); else S.analytics = null;
    }
    b.querySelector(".c-accept").addEventListener("click", function () { close("granted"); });
    b.querySelector(".c-decline").addEventListener("click", function () { close("denied"); });
  }
  S.ready(function () {
    if (document.body.hasAttribute("data-no-analytics")) return; // private client gallery pages
    S.site().then(function (site) {
      var a = site && site.analytics;
      if (!a || (!a.ga4 && !a.plausible_domain)) return; // nothing configured => nothing to consent to
      cfg = a;
      var c = stored();
      if (c === "granted") load(); else if (c !== "denied") banner();
      document.querySelectorAll("[data-cookie-settings]").forEach(function (el) {
        el.hidden = false;
        el.addEventListener("click", function (e) { e.preventDefault(); banner(); });
      });
    });
  });
})();
