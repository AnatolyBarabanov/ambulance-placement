/*
 * main.js — App start-up: theme, tabs, and choosing online (server) or offline (sample data) mode.
 */
(function (root) {
  const APO = root.APO;

  // The chosen theme is remembered in the browser (if storage is allowed).
  function loadTheme() {
    try { return localStorage.getItem('apo-theme') || 'light'; } catch (_) { return 'light'; }
  }
  function saveTheme(theme) {
    try { localStorage.setItem('apo-theme', theme); } catch (_) { /* storage not available */ }
  }

  function setupTabs() {
    const tabs = document.querySelectorAll('.tab');
    tabs.forEach((tab) =>
      tab.addEventListener('click', () => {
        tabs.forEach((t) => t.classList.toggle('active', t === tab));
        document.querySelectorAll('.page').forEach((p) => p.classList.toggle('active', p.id === 'page-' + tab.dataset.tab));
      })
    );
  }

  async function start() {
    let theme = loadTheme();
    document.documentElement.dataset.theme = theme;
    document.getElementById('themeToggle').addEventListener('click', () => {
      theme = theme === 'dark' ? 'light' : 'dark';
      document.documentElement.dataset.theme = theme;
      saveTheme(theme);
      APO.dashboard.setTheme(theme);
    });
    setupTabs();

    const engine = await APO.createEngine();
    const badge = document.getElementById('modeBadge');
    if (engine.mode === 'online') {
      badge.textContent = 'Connected to server';
      badge.className = 'mode-badge online';
      badge.title = 'Results come from the server at ' + APO.config.API_BASE;
    } else {
      badge.textContent = 'Sample data (no server)';
      badge.className = 'mode-badge offline';
      badge.title = 'The server is not running, so everything runs in the browser on a generated sample county.';
    }
    await APO.dashboard.init(engine, theme);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})(window);
