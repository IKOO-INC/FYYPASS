// Pekerja: menerjemahkan HEIC (foto iPhone) menjadi piksel RGBA.
// Browser kebanyakan tidak bisa membuka HEIC, jadi dekodenya dilakukan di sini
// supaya alur utama tidak terhenti. Piksel yang dikirim sudah diperkecil bila
// melebihi batas piksel slot tujuan.
import { decodeHeic, isHeic } from '/static/vendor/heic/ts-heic.js';

/** Rata-rata kotak: memperkecil RGBA dengan quality yang baik dan tanpa memerlukan kanvas. */
function perkecil(src, sw, sh, dw, dh) {
  const out = new Uint8ClampedArray(dw * dh * 4);
  for (let y = 0; y < dh; y++) {
    const y0 = Math.floor((y * sh) / dh), y1 = Math.max(y0 + 1, Math.floor(((y + 1) * sh) / dh));
    for (let x = 0; x < dw; x++) {
      const x0 = Math.floor((x * sw) / dw), x1 = Math.max(x0 + 1, Math.floor(((x + 1) * sw) / dw));
      let r = 0, g = 0, b = 0, a = 0, n = 0;
      for (let j = y0; j < y1; j++) {
        for (let i = x0; i < x1; i++) {
          const o = (j * sw + i) * 4;
          r += src[o]; g += src[o + 1]; b += src[o + 2]; a += src[o + 3]; n++;
        }
      }
      const o2 = (y * dw + x) * 4;
      out[o2] = r / n; out[o2 + 1] = g / n; out[o2 + 2] = b / n; out[o2 + 3] = a / n;
    }
  }
  return out;
}

self.onmessage = (e) => {
  const { id, buffer, pikselMaks } = e.data;
  try {
    const buf = new Uint8Array(buffer);
    if (!isHeic(buf)) {
      self.postMessage({ id, ok: false, sebab: 'Berkas bukan HEIC.' });
      return;
    }
    const img = decodeHeic(buf);
    let { width, height, data } = img;
    const lebarAwal = width, tinggiAwal = height;
    let piksel = new Uint8ClampedArray(data.buffer, data.byteOffset, data.byteLength);
    if (pikselMaks && width * height > pikselMaks) {
      const skala = Math.sqrt(pikselMaks / (width * height));
      const dw = Math.max(1, Math.round(width * skala)), dh = Math.max(1, Math.round(height * skala));
      piksel = perkecil(data, width, height, dw, dh);
      width = dw; height = dh;
    }
    self.postMessage({ id, ok: true, lebar: width, tinggi: height, lebarAwal, tinggiAwal, piksel }, [piksel.buffer]);
  } catch (err) {
    self.postMessage({ id, ok: false, sebab: String((err && err.message) || err) });
  }
};
