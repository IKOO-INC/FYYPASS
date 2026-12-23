// Dijalankan sebelum halaman digambar: splash hanya muncul sekali per sesi browser.
try {
  if (!sessionStorage.getItem('splash')) {
    sessionStorage.setItem('splash', '1');
    document.documentElement.classList.add('splash');
    setTimeout(() => document.documentElement.classList.remove('splash'), 1600);
  }
} catch { /* penyimpanan diblokir: lewati splash */ }
