(function () {
  'use strict';

  // 1. Mobile navigation menu toggle
  const menuBtn = document.getElementById('lp-menu-btn');
  const drawer = document.getElementById('lp-mobile-drawer');
  if (menuBtn && drawer) {
    menuBtn.addEventListener('click', function () {
      const open = drawer.hidden;
      drawer.hidden = !open;
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    drawer.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () {
        drawer.hidden = true;
        menuBtn.setAttribute('aria-expanded', 'false');
      });
    });
  }

  // 2. Password Show/Hide toggle inside login input
  const pwBtn = document.getElementById('lp-pw-toggle');
  const pwInput = document.getElementById('id_password');
  if (pwBtn && pwInput) {
    pwBtn.addEventListener('click', function () {
      const showing = pwInput.type === 'text';
      pwInput.type = showing ? 'password' : 'text';
      pwBtn.textContent = showing ? 'Show' : 'Hide';
      pwBtn.setAttribute('aria-pressed', showing ? 'false' : 'true');
      pwBtn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
    });
  }

  // 3. "Log in" buttons scroll to the login card and focus Username
  document.querySelectorAll('[data-lp-focus-login]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      const card = document.getElementById('login');
      const userInput = document.getElementById('id_username');
      if (card) {
        e.preventDefault();
        card.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center' });
        if (userInput) setTimeout(function () { userInput.focus({ preventScroll: true }); }, 250);
      }
    });
  });
})();