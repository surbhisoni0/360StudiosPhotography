(function () {
  'use strict';

  /* ---------- Mobile menu ---------- */
  var toggle = document.getElementById('menuToggle');
  var menu = document.getElementById('mobileMenu');
  if (toggle && menu) {
    toggle.addEventListener('click', function () {
      var open = menu.classList.toggle('open');
      toggle.classList.toggle('open', open);
      toggle.setAttribute('aria-expanded', String(open));
      document.body.classList.toggle('menu-open', open);
    });
  }

  /* ---------- Scroll progress ---------- */
  var bar = document.getElementById('scrollProgress');
  if (bar) {
    var onScroll = function () {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      bar.style.width = (max > 0 ? (h.scrollTop / max) * 100 : 0) + '%';
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  /* ---------- Reveal on scroll ---------- */
  var reveals = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add('in', 'visible'); io.unobserve(e.target); }
      });
    }, { threshold: 0.12 });
    reveals.forEach(function (el) { io.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add('in', 'visible'); });
  }

  /* ---------- Enquiry form ---------- */
  var form = document.getElementById('planForm');
  if (!form) return;
  var status = document.getElementById('formStatus');
  var btn = form.querySelector('.btn-submit');
  var btnText = btn.textContent;

  var dateInput = form.elements.event_date;
  if (dateInput) dateInput.min = new Date().toISOString().split('T')[0];

  function say(msg, kind) {
    status.textContent = msg;
    status.className = 'form-status ' + (kind || '');
  }
  function clearErrors() {
    form.querySelectorAll('.invalid').forEach(function (el) { el.classList.remove('invalid'); });
    form.querySelectorAll('.err').forEach(function (el) { el.remove(); });
  }
  function flag(input, msg) {
    input.classList.add('invalid');
    var s = document.createElement('span');
    s.className = 'err';
    s.textContent = msg;
    input.parentNode.appendChild(s);
  }

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    clearErrors();
    say('');

    // honeypot: pretend success for bots
    if (form.elements.website && form.elements.website.value) { say('Thank you!', 'ok'); return; }

    var name = form.elements.name, email = form.elements.email;
    var bad = null;
    if (!name.value.trim()) { flag(name, 'Please enter your name.'); bad = bad || name; }
    if (!/^\S+@\S+\.\S+$/.test(email.value.trim())) { flag(email, 'Please enter a valid email address.'); bad = bad || email; }
    if (bad) { bad.focus(); say('Please fix the highlighted fields.', 'bad'); return; }

    var data = {};
    new FormData(form).forEach(function (v, k) { if (k !== 'website') data[k] = String(v).trim(); });

    btn.disabled = true;
    btn.textContent = 'Sending…';

    fetch(form.getAttribute('data-endpoint'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(data)
    })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); })
      .then(function () {
        form.reset();
        say('Thank you! Your enquiry has been received. We will be in touch soon.', 'ok');
      })
      .catch(function () {
        say('Something went wrong. Please try again, or message us on WhatsApp.', 'bad');
      })
      .finally(function () {
        btn.disabled = false;
        btn.textContent = btnText;
      });
  });
})();