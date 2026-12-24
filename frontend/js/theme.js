/* ==========================================================================
   Researko — Theme Manager (Light / Dark Mode with System Preference & Persistence)
   ========================================================================== */

(function () {
  'use strict';

  const STORAGE_KEY = 'researko_theme';
  const root = document.documentElement;

  function getPreferredTheme() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === 'light' || saved === 'dark') {
        return saved;
      }
    } catch (_) {}
    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
      return 'light';
    }
    return 'dark';
  }

  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    root.style.colorScheme = theme;

    const buttons = document.querySelectorAll('.theme-toggle');
    buttons.forEach((btn) => {
      const isLight = theme === 'light';
      btn.setAttribute('aria-pressed', String(isLight));
      btn.setAttribute('aria-label', isLight ? 'Switch to dark mode' : 'Switch to light mode');
      btn.setAttribute('title', isLight ? 'Switch to dark mode' : 'Switch to light mode');
      const sunIcon = btn.querySelector('.icon-sun');
      const moonIcon = btn.querySelector('.icon-moon');
      if (sunIcon) sunIcon.classList.toggle('hidden', !isLight);
      if (moonIcon) moonIcon.classList.toggle('hidden', isLight);
      const labelEl = btn.querySelector('.theme-label');
      if (labelEl) labelEl.textContent = isLight ? 'Light' : 'Dark';
    });
  }

  // Apply immediately in <head> before paint to prevent theme flash
  const initialTheme = getPreferredTheme();
  root.setAttribute('data-theme', initialTheme);
  root.style.colorScheme = initialTheme;

  document.addEventListener('DOMContentLoaded', () => {
    applyTheme(root.getAttribute('data-theme') || getPreferredTheme());

    document.querySelectorAll('.theme-toggle').forEach((btn) => {
      btn.addEventListener('click', () => {
        const current = root.getAttribute('data-theme') === 'light' ? 'light' : 'dark';
        const next = current === 'light' ? 'dark' : 'light';
        try {
          localStorage.setItem(STORAGE_KEY, next);
        } catch (_) {}
        applyTheme(next);
      });
    });

    if (window.matchMedia) {
      const mq = window.matchMedia('(prefers-color-scheme: light)');
      mq.addEventListener('change', (e) => {
        try {
          if (localStorage.getItem(STORAGE_KEY)) return;
        } catch (_) {}
        applyTheme(e.matches ? 'light' : 'dark');
      });
    }
  });
})();
