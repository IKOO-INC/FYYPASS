// Dijalankan sebelum halaman digambar: splash hanya muncul sekali per sesi browser.
try {
  if (!sessionStorage.getItem('splash')) {
    sessionStorage.setItem('splash', '1');
    document.documentElement.classList.add('splash');
    setTimeout(() => document.documentElement.classList.remove('splash'), 1600);
  }
} catch { /* penyimpanan diblokir: lewati splash */ }

// Tanpa GPU, WebGL dihitung CPU dan tiap modal atau toast membekukan halaman beberapa detik.
// Tolak konteks seperti itu supaya liquid glass beralih ke kaca CSS bawaannya.
{
  const asli = HTMLCanvasElement.prototype.getContext;
  let lunak;
  // Diperiksa di kanvas terpisah: kanvas yang konteksnya sudah dilepas tampil sebagai gambar rusak.
  const tanpaGpu = () => {
    const gl = asli.call(document.createElement('canvas'), 'webgl', { failIfMajorPerformanceCaveat: true });
    if (!gl) return true;
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    const nama = gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(nama);
  };
  HTMLCanvasElement.prototype.getContext = function (jenis, ...sisa) {
    if (String(jenis).startsWith('webgl') && (lunak ??= tanpaGpu())) return null;
    return asli.call(this, jenis, ...sisa);
  };
}
