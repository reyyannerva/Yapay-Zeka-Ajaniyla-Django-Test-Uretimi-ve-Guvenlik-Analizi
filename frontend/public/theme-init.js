// İlk boyamadan önce temayı uygular (yanlış tema flaşını önler). Mantık theme-context.tsx ile aynıdır.
// H8-02 / #59: index.html'de satır içi betik olarak duruyordu; dağıtımdaki CSP (script-src 'self') satır içi
// betikleri engellediği için aynı kökenden ayrı dosya olarak yüklenir ('unsafe-inline' gerekmez).
(function () {
  var theme = 'light';
  try {
    var stored = localStorage.getItem('theme');
    if (stored === 'light' || stored === 'dark') {
      theme = stored;
    } else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      theme = 'dark';
    }
  } catch (e) {
    /* localStorage erişilemez: açık tema */
  }
  document.documentElement.setAttribute('data-theme', theme);
})();
