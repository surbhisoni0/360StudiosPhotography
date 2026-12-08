/* ===== 360 Studios — Vanilla JS ===== */
(function () {
  "use strict";

  /* ---------- Local 360 Studios photo collection ---------- */
  const IMAGES = [
    "/images/client-photos/wedding/wedding-01.jpg",
    "/images/client-photos/wedding/wedding-02.jpg",
    "/images/client-photos/wedding/wedding-03.jpg",
    "/images/client-photos/wedding/wedding-04.jpg",
    "/images/client-photos/wedding/wedding-05.jpg",
    "/images/client-photos/wedding/wedding-06.jpg",
    "/images/client-photos/wedding/wedding-07.jpg",
    "/images/client-photos/wedding/wedding-08.jpg",
    "/images/client-photos/wedding/wedding-09.jpg",
    "/images/client-photos/wedding/wedding-10.jpg",
    "/images/client-photos/wedding/wedding-11.jpg",
    "/images/client-photos/wedding/wedding-12.jpg",
    "/images/client-photos/wedding/wedding-13.jpg",
    "/images/client-photos/wedding/wedding-14.jpg",
    "/images/client-photos/wedding/wedding-15.jpg",
    "/images/client-photos/wedding/wedding-16.jpg",
    "/images/client-photos/wedding/wedding-17.jpg",
    "/images/client-photos/wedding/wedding-18.jpg",
    "/images/client-photos/wedding/wedding-19.jpg",
    "/images/client-photos/wedding/wedding-20.jpg",
    "/images/client-photos/wedding/wedding-21.jpg",
    "/images/client-photos/wedding/wedding-22.jpg",
    "/images/client-photos/wedding/wedding-23.jpg",
    "/images/client-photos/wedding/wedding-24.jpg"
  ];

  /* ---------- Broken-image safety net ---------- */
  document.addEventListener("error", (e) => {
    const t = e.target;
    if (t && t.tagName === "IMG" && !t.dataset.failed) {
      t.dataset.failed = "1";
      t.classList.add("img-failed");
    }
  }, true);

  /* ---------- Services marquee ---------- */
  const SERVICES = [
    "Wedding Photography", "Film Shoot", "Videography", "Personal Portraits",
    "Corporate Photography", "Event Photography", "Commercial Photography", "Portrait Photography",
  ];
  const mTrack = document.getElementById("marqueeTrack");
  if (mTrack) {
    let html = "";
    for (let r = 0; r < 2; r++) {
      html += `<span class="marquee-item">${SERVICES.join(
        '</span><span class="marquee-item">'
      )}</span>`;
    }
    mTrack.innerHTML = html;
  }

  /* ---------- Horizontal gallery ---------- */
  const hTrack = document.getElementById("hTrack");
  if (hTrack) {
    let html = "";
    IMAGES.forEach((src, i) => {
      html += `<div class="hframe"><img src="${src}" alt="Frame ${i + 1}" loading="lazy"/><span class="hnum">${String(
        i + 1
      ).padStart(2, "0")}</span></div>`;
    });
    hTrack.innerHTML = html;
  }

  /* ---------- Process steps ---------- */
  const STEPS = [
    { e: "Step 01 · Understanding Your Story", t: "Pre-Wedding Consultation", d: "Every love story is unique, and we take the time to understand yours deeply. Through detailed consultations, we learn about your journey, your aesthetics, and your vision for the perfect day. This intimate understanding forms the foundation of our storytelling approach.", img: IMAGES[13] },
    { e: "Step 02 · Setting the Stage", t: "The Preparation", d: "The golden hours before the ceremony hold some of the most poignant moments. The nervous excitement, the tearful joy, the meticulous details — we capture it all with sensitivity and artistry, ensuring no precious moment slips away unnoticed.", img: IMAGES[2] },
    { e: "Step 03 · Sacred Moments", t: "The Ceremony", d: "The ceremony is the heart of every wedding, and we approach it with reverence and precision. Using a blend of photojournalistic and fine art techniques, we document every ritual, every exchange, and every emotion that makes your ceremony uniquely yours.", img: IMAGES[7] },
    { e: "Step 04 · Artistry in Motion", t: "Creative Portraits", d: "This is where our editorial vision truly shines. During the portrait session, we transform the couple and their surroundings into a living work of art. Every pose is guided by emotion, every frame is composed with the precision of a Renaissance painting.", img: IMAGES[11] },
    { e: "Step 05 · Refining the Vision", t: "Post-Production Mastery", d: "Our work continues long after the last dance. Each photograph undergoes meticulous color grading, retouching, and curation to ensure the final collection tells your story with cinematic beauty. We deliver not just photos, but treasured heirlooms.", img: IMAGES[19] },
  ];
  const pList = document.getElementById("processList");
  if (pList) {
    pList.className = "timeline";
    pList.innerHTML = '<div class="tl-spine" aria-hidden="true"><span class="tl-spine-fill"></span></div>' + STEPS.map(
      (s, i) => {
        const left = i % 2 === 0; // steps 1,3,5: image left / text right — steps 2,4: text left / image right
        const imgBlock =
          '<div class="tl-media">' +
            '<span class="tl-ghost">0' + (i + 1) + '</span>' +
            '<div class="tl-img"><img src="' + s.img + '" alt="' + s.t + '" loading="lazy"/></div>' +
          '</div>';
        const textBlock =
          '<div class="tl-text">' +
            '<span class="tl-eyebrow">' + s.e + '</span>' +
            '<h3 class="tl-title">' + s.t + '</h3>' +
            '<p>' + s.d + '</p>' +
            '<span class="tl-what">What we do</span>' +
          '</div>';
        return '<article class="tl-step reveal' + (left ? '' : ' tl-rev') + '">' +
          '<span class="tl-node" aria-hidden="true"></span>' +
          (left ? imgBlock + textBlock : textBlock + imgBlock) +
        '</article>';
      }
    ).join("");
  }

  /* ---------- Vision featured projects ---------- */
  const PROJECTS = [
    { idx: "Project 01", name: "Uttam & Vaishnavi", loc: "Udaipur, Rajasthan", img: IMAGES[23] },
    { idx: "Project 02", name: "Arun & Priyanka", loc: "Udaipur, Rajasthan", img: IMAGES[8] },
    { idx: "Project 03", name: "Tanya & Kartik", loc: "Mumbai, Maharashtra", img: IMAGES[5] },
  ];
  const vProj = document.getElementById("visionProjects");
  if (vProj) {
    vProj.innerHTML = PROJECTS.map(
      (p) => `
      <div class="vproj reveal">
        <img src="${p.img}" alt="${p.name}" loading="lazy"/>
        <div class="vproj-info">
          <span class="vp-idx">${p.idx}</span>
          <h3>${p.name}</h3>
          <span class="vp-loc">${p.loc}</span>
        </div>
      </div>`
    ).join("");
  }

  /* ---------- Testimonials ---------- */
  const TESTI = [
    { q: "360 Studios didn't just take photos; they captured the very soul of our celebration. Every image feels like a piece of art.", n: "Aditi & Rohan", l: "Udaipur, Rajasthan" },
    { q: "The team has an incredible ability to be everywhere at once without being intrusive. The candid moments they caught are our absolute favorites.", n: "Sneha & Vikram", l: "Goa, India" },
    { q: "Looking through our album is like reliving the day all over again. The emotions, the colors, the joy — it's all there perfectly.", n: "Priya & Amit", l: "Mumbai, Maharashtra" },
  ];
  const ttGrid = document.getElementById("ttGrid");
  if (ttGrid) {
    ttGrid.innerHTML = TESTI.map(
      (t, i) => `
      <div class="tcard reveal reveal-d${i}">
        <span class="quote-mark">&ldquo;</span>
        <p>${t.q}</p>
        <h4>${t.n}</h4>
        <span class="tloc">${t.l}</span>
      </div>`
    ).join("");
  }

  /* ---------- Albums ---------- */
  const ALBUMS = [
    { t: "Ethereal Rajasthan", n: "Ravi & Sushma", l: "Bhopal, MP", c: 412, img: IMAGES[10] },
    { t: "Coastal Romance", n: "Rahil & Yashasvi", l: "Alibaug, Maharashtra", c: 567, img: IMAGES[12] },
    { t: "Heritage Soul", n: "Harsh & Angira", l: "Ahmedabad, Gujarat", c: 389, img: IMAGES[16] },
    { t: "Royal Whimsy", n: "Amita & Ayush", l: "Indore, MP", c: 624, img: IMAGES[18] },
    { t: "Eternal Union", n: "Adarsh & Pooja", l: "Kolkata, India", c: 512, img: IMAGES[20] },
    { t: "Vintage Vows", n: "Ankit & Liena", l: "Delhi, India", c: 489, img: IMAGES[0] },
    { t: "Sunkissed Love", n: "Pranjal & Shini", l: "Goa, India", c: 721, img: IMAGES[14] },
  ];
  const aTrack = document.getElementById("albumsTrack");
  if (aTrack) {
    aTrack.innerHTML = ALBUMS.map(
      (a) => `
      <div class="acard">
        <div class="acard-img">
          <img src="${a.img}" alt="${a.t}" loading="lazy"/>
          <span class="acount">${a.c}</span>
          <span class="aview">View Album →</span>
        </div>
        <h3>${a.t}</h3>
        <span class="anames">${a.n}</span>
        <span class="aloc">${a.l}</span>
      </div>`
    ).join("");
    const albumsCount = document.getElementById("albumsCount");
    aTrack.addEventListener("scroll", () => {
      const per = aTrack.scrollLeft / (aTrack.scrollWidth - aTrack.clientWidth || 1);
      const idx = Math.min(ALBUMS.length, Math.max(1, Math.round(per * (ALBUMS.length - 1)) + 1));
      if (albumsCount) albumsCount.textContent = String(idx).padStart(2, "0") + " / 0" + ALBUMS.length;
    });
  }

  /* ---------- Portfolio grid ---------- */
  const PF = [
    { m: "2024 · Destination", t: "Uttam & Vaishnavi", img: IMAGES[23] },
    { m: "2024 · Traditional", t: "Tej & Preet", img: IMAGES[9] },
    { m: "2024 · Intimate", t: "Tanya & Kartik", img: IMAGES[2] },
  ];
  const pfGrid = document.getElementById("pfolioGrid");
  if (pfGrid) {
    pfGrid.innerHTML = PF.map(
      (p, i) => `
      <div class="pf reveal reveal-d${i}">
        <div class="pf-img"><img src="${p.img}" alt="${p.t}" loading="lazy"/></div>
        <div class="pf-meta">${p.m}</div>
        <h3>${p.t}</h3>
      </div>`
    ).join("");
  }

  /* ---------- Journal ---------- */
  const JN = [
    { cat: "Inspiration", date: "Feb 10, 2026", t: "The Art of Slow Living", img: IMAGES[7] },
    { cat: "Real Weddings", date: "Jan 28, 2026", t: "A Minimalist Union in Kerala", img: IMAGES[3] },
    { cat: "Behind the Scenes", date: "Jan 15, 2026", t: "Capturing Raw Emotion", img: IMAGES[15] },
  ];
  const jGrid = document.getElementById("journalGrid");
  if (jGrid) {
    jGrid.innerHTML = JN.map(
      (j, i) => `
      <article class="jcard reveal reveal-d${i}">
        <div class="jcard-img"><img src="${j.img}" alt="${j.t}" loading="lazy"/></div>
        <div class="jmeta"><span class="jcat">${j.cat}</span><span>${j.date}</span></div>
        <h3>${j.t}</h3>
      </article>`
    ).join("");
  }

  /* ---------- Year ---------- */
  const y = document.getElementById("year");
  if (y) y.textContent = new Date().getFullYear();

  /* ========================================================= */
  /* ==================== INTERACTIONS ======================= */
  /* ========================================================= */
  let inited = false;
  window.addEventListener("DOMContentLoaded", init);
  if (document.readyState !== "loading") init();

  function init() {
    if (inited) return;
    inited = true;

    /* Loader */
    const loader = document.getElementById("loader");
    window.addEventListener("load", () => setTimeout(() => loader && loader.classList.add("hidden"), 900));
    setTimeout(() => loader && loader.classList.add("hidden"), 2600);

    /* Header + progress + hero-dark */
    const header = document.getElementById("siteHeader");
    const progress = document.getElementById("scrollProgress");
    const hero = document.getElementById("hero");
    const onScroll = () => {
      const sy = window.scrollY;
      if (header) header.classList.toggle("scrolled", sy > 60);
      const h = document.documentElement.scrollHeight - window.innerHeight;
      if (progress) progress.style.width = (sy / (h || 1)) * 100 + "%";
      const heroH = hero ? hero.offsetHeight - 90 : 600;
      document.body.classList.toggle("hero-dark", sy < heroH);
      document.body.classList.toggle("past-hero", sy >= heroH);
      updateHGallery();
      // hero parallax
      const hbg = document.querySelector(".hero-bg");
      if (hbg && sy < window.innerHeight) hbg.style.transform = `translate3d(0, ${sy * 0.25}px, 0)`;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    document.body.classList.add("hero-dark");
    onScroll();

    /* Timeline: trim spine to first/last marker + scroll-driven fill */
    const tl = document.getElementById("processList");
    function syncTimeline() {
      if (!tl) return;
      const steps = tl.querySelectorAll(".tl-step");
      if (!steps.length) return;
      const mobile = window.innerWidth <= 860;
      const first = steps[0], last = steps[steps.length - 1];
      const nodeY = (st) => {
        const n = st.querySelector(".tl-node");
        return n.offsetTop + n.offsetHeight / 2;
      };
      const top = nodeY(first) + first.offsetTop;
      const bottom = tl.clientHeight - (nodeY(last) + last.offsetTop);
      tl.style.setProperty("--spine-top", top + "px");
      tl.style.setProperty("--spine-bottom", Math.max(0, bottom) + "px");
      // fill = distance from first marker to viewport centre line
      const rect = tl.getBoundingClientRect();
      const mid = window.innerHeight * 0.5;
      const spineH = tl.clientHeight - top - Math.max(0, bottom);
      const filled = Math.max(0, Math.min(spineH, mid - (rect.top + top)));
      const fill = tl.querySelector(".tl-spine-fill");
      if (fill) fill.style.height = filled + "px";
      void mobile;
    }
    window.syncTimeline = syncTimeline;
    syncTimeline();
    window.addEventListener("scroll", syncTimeline, { passive: true });
    window.addEventListener("resize", () => { syncTimeline(); updateHGallery(); });
    window.addEventListener("load", syncTimeline);
    if (tl && "ResizeObserver" in window) new ResizeObserver(syncTimeline).observe(tl);

    /* Mobile menu */
    const toggle = document.getElementById("menuToggle");
    const mobile = document.getElementById("mobileMenu");
    if (toggle && mobile) {
      const setMenu = (open) => {
        toggle.classList.toggle("open", open);
        mobile.classList.toggle("open", open);
        document.body.classList.toggle("menu-open", open);
        document.body.style.overflow = open ? "hidden" : "";
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
      };
      toggle.setAttribute("aria-expanded", "false");
      toggle.addEventListener("click", () => setMenu(!mobile.classList.contains("open")));
      mobile.querySelectorAll("a").forEach((a) => a.addEventListener("click", () => setMenu(false)));
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") setMenu(false); });
      window.addEventListener("resize", () => { if (window.innerWidth > 1080) setMenu(false); });
    }

    /* Horizontal gallery scroll-driven translate */
    window.updateHGallery = updateHGallery;
    function updateHGallery() {
      if (window.innerWidth <= 900) return;
      const sec = document.getElementById("gallery");
      const track = document.getElementById("hTrack");
      if (!sec || !track) return;
      const rect = sec.getBoundingClientRect();
      const total = sec.offsetHeight - window.innerHeight;
      let p = -rect.top / (total || 1);
      p = Math.max(0, Math.min(1, p));
      const max = track.scrollWidth - window.innerWidth + 40;
      track.style.transform = `translateX(${-p * Math.max(0, max)}px)`;
    }

    /* Reveal on scroll */
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add("in");
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.14 }
    );
    document.querySelectorAll(".reveal").forEach((el) => io.observe(el));

    /* Custom cursor */
    const cur = document.getElementById("cursor");
    const dot = document.getElementById("cursorDot");
    if (cur && dot && window.matchMedia("(min-width:901px)").matches) {
      let cx = 0, cy = 0, tx = 0, ty = 0;
      window.addEventListener("mousemove", (e) => {
        tx = e.clientX; ty = e.clientY;
        dot.style.left = tx + "px"; dot.style.top = ty + "px";
      });
      (function loop() {
        cx += (tx - cx) * 0.16; cy += (ty - cy) * 0.16;
        cur.style.left = cx + "px"; cur.style.top = cy + "px";
        requestAnimationFrame(loop);
      })();
      document.querySelectorAll("a,button,.hframe,.acard,.pf,.jcard,.vproj").forEach((el) => {
        el.addEventListener("mouseenter", () => cur.classList.add("hover"));
        el.addEventListener("mouseleave", () => cur.classList.remove("hover"));
      });
    }
  }
})();


/* ================= Forms + Dynamic data ================= */
(function () {
  "use strict";
  var API = window.STUDIO_API_BASE || "/api";

  function toast(msg, isErr) {
    var wrap = document.getElementById("toastWrap");
    if (!wrap) { alert(msg); return; }
    var t = document.createElement("div");
    t.className = "toast" + (isErr ? " err" : "");
    t.innerHTML = '<div class="tt">' + (isErr ? "Something went wrong" : "360 Studios") + '</div><div class="tm">' + msg + '</div>';
    wrap.appendChild(t);
    requestAnimationFrame(function () { t.classList.add("show"); });
    setTimeout(function () {
      t.classList.remove("show");
      setTimeout(function () { t.remove(); }, 500);
    }, 4200);
  }

  function ready(fn) { if (document.readyState !== "loading") fn(); else document.addEventListener("DOMContentLoaded", fn); }

  ready(function () {
    /* Tabs */
    var tabs = document.querySelectorAll(".ftab");
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        tabs.forEach(function (t) { t.classList.remove("active"); });
        tab.classList.add("active");
        var which = tab.getAttribute("data-tab");
        document.querySelectorAll(".cform").forEach(function (f) { f.classList.remove("active"); });
        var target = document.getElementById(which + "Form");
        if (target) target.classList.add("active");
      });
    });

    function serialize(form) {
      var data = {};
      new FormData(form).forEach(function (v, k) { data[k] = v; });
      return data;
    }

    async function submitForm(form, endpoint) {
      var data = serialize(form);
      if (!data.name && endpoint !== "/newsletter") { toast("Please enter your name.", true); return; }
      if (!data.email) { toast("Please enter your email.", true); return; }
      var btn = form.querySelector("button[type=submit]");
      var label = btn ? btn.textContent : "";
      if (btn) { btn.disabled = true; btn.textContent = "Sending..."; }
      try {
        var res = await fetch(API + endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        });
        var out = await res.json();
        if (res.ok && out.ok) { toast(out.message || "Thank you!"); form.reset(); }
        else { toast((out && out.detail && out.detail[0] && out.detail[0].msg) || "Please check your details.", true); }
      } catch (e) {
        toast("Network error. Please try again.", true);
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = label; }
      }
    }

    var enq = document.getElementById("enquiryForm");
    if (enq) enq.addEventListener("submit", function (e) { e.preventDefault(); submitForm(enq, "/contact"); });
    var bk = document.getElementById("bookingForm");
    if (bk) bk.addEventListener("submit", function (e) { e.preventDefault(); submitForm(bk, "/booking"); });
    var nl = document.getElementById("newsletterForm");
    if (nl) nl.addEventListener("submit", function (e) { e.preventDefault(); submitForm(nl, "/newsletter"); });
  });
})();
