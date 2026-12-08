(function () {
  'use strict';

  const STORAGE_KEY = 'kl_theme';
  const LIGHT_META = '#FFFDF3';
  const DARK_META = '#14161f';
  const mediaDark = window.matchMedia('(prefers-color-scheme: dark)');

  function getSavedPref() {
    try {
      const v = localStorage.getItem(STORAGE_KEY);
      if (v === 'light' || v === 'dark' || v === 'system') return v;
    } catch (e) {}
    return 'system';
  }

  function resolveTheme(pref) {
    if (pref === 'light' || pref === 'dark') return pref;
    return mediaDark.matches ? 'dark' : 'light';
  }

  function writeCookie(pref) {
    const base = 'kl_theme=';
    if (pref === 'light' || pref === 'dark') {
      document.cookie = base + pref + '; path=/; max-age=31536000; SameSite=Lax';
    } else {
      document.cookie = base + '; path=/; max-age=0; SameSite=Lax';
    }
  }

  function syncUI(pref) {
    const effective = resolveTheme(pref);
    const root = document.documentElement;

    if (pref === 'light' || pref === 'dark') {
      root.setAttribute('data-theme', pref);
    } else {
      root.removeAttribute('data-theme');
    }

    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute('content', effective === 'dark' ? DARK_META : LIGHT_META);
    }

    document.querySelectorAll('.kl-theme-btn').forEach(function (btn) {
      btn.setAttribute('aria-pressed', effective === 'dark' ? 'true' : 'false');
    });

    document.querySelectorAll('[data-kl-theme-choice]').forEach(function (btn) {
      btn.setAttribute('aria-pressed', btn.getAttribute('data-kl-theme-choice') === pref ? 'true' : 'false');
    });
  }

  function setPreference(pref) {
    try {
      if (pref === 'system') {
        localStorage.removeItem(STORAGE_KEY);
      } else {
        localStorage.setItem(STORAGE_KEY, pref);
      }
    } catch (e) {}
    writeCookie(pref);
    syncUI(pref);
  }

  // Top-bar quick toggle (switches between light and dark)
  document.addEventListener('click', function (e) {
    const toggleBtn = e.target.closest('.kl-theme-btn');
    if (toggleBtn) {
      const next = resolveTheme(getSavedPref()) === 'dark' ? 'light' : 'dark';
      setPreference(next);
      return;
    }
    const choiceBtn = e.target.closest('[data-kl-theme-choice]');
    if (choiceBtn) {
      setPreference(choiceBtn.getAttribute('data-kl-theme-choice'));
    }
  });

  // React if OS theme changes while set to System
  if (mediaDark.addEventListener) {
    mediaDark.addEventListener('change', function () {
      if (getSavedPref() === 'system') syncUI('system');
    });
  }

  // Trigger Leaflet resize when any offcanvas or modal finishes opening
  document.addEventListener('shown.bs.offcanvas', function () {
    window.dispatchEvent(new Event('resize'));
  });
  document.addEventListener('shown.bs.modal', function () {
    window.dispatchEvent(new Event('resize'));
  });

  // Sync mobile chat viewport when virtual keyboard opens
  if (document.body.classList.contains('kl-chat-page') && window.visualViewport) {
    window.visualViewport.addEventListener('resize', function () {
      document.body.style.height = window.visualViewport.height + 'px';
      const scroller = document.getElementById('kl-chat-scroll');
      if (scroller) scroller.scrollTop = scroller.scrollHeight;
    });
  }

  // Initialize ARIA states on load
  syncUI(getSavedPref());
})();