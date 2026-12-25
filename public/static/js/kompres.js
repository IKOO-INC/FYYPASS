// Foto yang melewati batas Cloudinary dikecilkan di browser, secukupnya saja: mutu tertinggi yang masih muat.
// HEIC (foto iPhone) tidak bisa dibuka browser kebanyakan, jadi diterjemahkan di pekerja menjadi JPG.
import { Galat, ukuran } from './inti.js';

const MUTU_MIN = 75;  // di bawah ini mengecilkan dimensi lebih baik daripada menurunkan mutu lagi
const EKOR = { 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/png': 'png' };
const NAMA_HEIC = /\.(heic|heif)$/i;
const jenisHeic = (b) => /^image\/(heic|heif)$/.test(b.type) || NAMA_HEIC.test(b.name || '');

function buka(berkas) {
  return new Promise((ya, tidak) => {
    const g = new Image(), url = URL.createObjectURL(berkas), tutup = () => URL.revokeObjectURL(url);
    g.onload = () => ya({ g, tutup }); g.onerror = () => { tutup(); tidak(new Error('format tidak dikenali browser')); };
    g.src = url;
  });
}

/** Pekerja HEIC: dibuat sekali, dipakai berulang. Mengirim piksel RGBA yang sudah sesuai batas piksel. */
let pekerja = null;
function buatPekerja() {
  if (!pekerja) pekerja = new Worker('/static/js/heic-kerja.js', { type: 'module' });
  return pekerja;
}
async function bukaHeic(berkas, batas) {
  const buffer = await berkas.arrayBuffer();
  const id = Math.random().toString(36).slice(2);
  const hasil = await new Promise((ya, tidak) => {
    const orang = (e) => {
      const data = e.data || {};
      if (data.id !== id) return;
      buatPekerja().removeEventListener('message', orang);
      data.ok ? ya(data) : tidak(new Error(data.sebab || 'HEIC tidak bisa dibaca.'));
    };
    buatPekerja().addEventListener('message', orang);
    try { buatPekerja().postMessage({ id, buffer, pikselMaks: batas.piksel }, [buffer]); }
    catch (e) { tidak(e); }
  });
  const { lebar, tinggi, piksel, lebarAwal, tinggiAwal } = hasil;
  const k = Object.assign(document.createElement('canvas'), { width: lebar, height: tinggi, naturalWidth: lebar, naturalHeight: tinggi });
  k.getContext('2d').putImageData(new ImageData(piksel, lebar, tinggi), 0, 0);
  return { g: k, tutup: () => { k.width = k.height = 0; }, lebarAwal, tinggiAwal };
}

/** GIF, WebP animasi, dan APNG hanya tersisa satu gambar bila digambar ulang di kanvas. */
async function animasi(berkas) {
  if (berkas.type === 'image/gif') return true;
  if (!['image/webp', 'image/png'].includes(berkas.type)) return false;
  const awal = new Uint8Array(await berkas.slice(0, 65536).arrayBuffer());
  return berkas.type === 'image/webp' ? String.fromCharCode(...awal.slice(12, 16)) === 'VP8X' && (awal[20] & 2) !== 0
    : new TextDecoder('latin1').decode(awal).split('IDAT')[0].includes('acTL');
}

/** Kanvas berisi gambar, atau null bila ukurannya melebihi kemampuan perangkat (iPhone lama membatasi sekitar 16 megapiksel). */
function lukis(g, lebar, tinggi) {
  try {
    const k = kanvas(lebar, tinggi), c = k.getContext('2d');
    c.fillRect(lebar - 1, tinggi - 1, 1, 1);
    if (!c.getImageData(lebar - 1, tinggi - 1, 1, 1).data[3]) return null;
    c.clearRect(0, 0, lebar, tinggi);
    c.imageSmoothingQuality = 'high';
    c.drawImage(g, 0, 0, lebar, tinggi);
    return k;
  } catch { return null; }
}
const kanvas = (lebar, tinggi) => Object.assign(document.createElement('canvas'), { width: lebar, height: tinggi });

function adaBening(k) {
  const c = k.getContext('2d');
  for (let y = 0; y < k.height; y += 256) {
    const d = c.getImageData(0, y, k.width, Math.min(256, k.height - y)).data;
    for (let i = 3; i < d.length; i += 4) if (d[i] < 255) return true;
  }
  return false;
}

/** Blob dengan mutu 1-100, atau null bila browser tidak bisa menulis format itu. */
const tulis = (k, jenis, mutu) => new Promise((ya) => k.toBlob((b) => ya(b?.type === jenis ? b : null), jenis, mutu / 100));

/** Coba satu ukuran kanvas. Kembalikan { blob } yang muat, atau { susut } bila dimensinya harus dikecilkan. */
async function paskan(k, jenis, maks) {
  const susut = (b) => ({ susut: Math.max(0.4, Math.sqrt(maks / b.size) * 0.97) });
  const penuh = await tulis(k, jenis, 100);
  if (!penuh) {  // Safari tidak bisa menulis WebP; PNG tidak punya pilihan mutu
    const b = await tulis(k, 'image/png', 100);
    return !b ? { susut: 0.8 } : b.size <= maks ? { blob: b } : susut(b);
  }
  if (penuh.size <= maks) return { blob: penuh };
  let blob = await tulis(k, jenis, MUTU_MIN), muat = MUTU_MIN, lewat = 100;
  if (blob.size > maks) return susut(blob);
  while (lewat - muat > 1) {
    const mutu = (muat + lewat) >> 1, b = await tulis(k, jenis, mutu);
    if (b.size <= maks) { muat = mutu; blob = b; } else lewat = mutu;
  }
  return { blob };
}

const mp = (n) => `${(n / 1e6).toLocaleString('id-ID', { maximumFractionDigits: 0 })} MP`;

/**
 * Kembalikan { berkas, ket }: berkas apa adanya bila masih di bawah batas, atau berkas baru yang pas di bawahnya.
 * ket menjelaskan perubahannya, kosong bila berkas tidak diubah.
 * batas = { byte, piksel } milik slot tujuan; mulai() dipanggil hanya bila kompres memang diperlukan.
 */
export async function kompres(berkas, batas, mulai) {
  const terlaluBerat = berkas.size > batas.byte;
  const utuh = { berkas, ket: '' };
  if (berkas.type === 'image/svg+xml') return utuh;

  // HEIC selalu dikonversi ke format yang bisa dibaca browser dan Cloudinary.
  let sumber, dariHeic = false, tutupSumber = () => {};
  if (jenisHeic(berkas)) {
    mulai();
    try { sumber = await bukaHeic(berkas, batas); }
    catch { throw new Galat(`${berkas.name} berformat HEIC dan tidak bisa dibaca di perangkat ini. Coba dari komputer, atau ubah dulu ke JPG.`); }
    dariHeic = true;
    tutupSumber = sumber.tutup;
  } else {
    let buah;
    try { buah = await buka(berkas); }
    catch {
      if (!terlaluBerat) return utuh;  // misalnya HEIC di Chrome: Cloudinary tetap bisa membacanya
      throw new Galat(`${berkas.name} berukuran ${ukuran(berkas.size)}, melewati batas ${ukuran(batas.byte)}, dan browser ini tidak bisa mengompres formatnya. Ubah dulu ke JPG.`);
    }
    sumber = buah; tutupSumber = buah.tutup;
  }

  let k;
  try {
    const { g, lebarAwal: wAwal, tinggiAwal: hAwal } = sumber, piksel = g.naturalWidth * g.naturalHeight;
    if (!dariHeic && !terlaluBerat && piksel <= batas.piksel) return utuh;
    if (!dariHeic && await animasi(berkas)) {
      if (!terlaluBerat) return utuh;
      throw new Galat(`${berkas.name} berukuran ${ukuran(berkas.size)}, melewati batas ${ukuran(batas.byte)}. Gambar animasi tidak dikompres otomatis karena gerakannya akan hilang.`);
    }
    if (!dariHeic) mulai();
    let skala = Math.min(1, Math.sqrt(batas.piksel / piksel)), bening;
    while (piksel * skala * skala > 10000) {
      k = lukis(g, Math.max(1, Math.floor(g.naturalWidth * skala)), Math.max(1, Math.floor(g.naturalHeight * skala)));
      if (!k) { skala *= 0.8; continue; }
      bening ??= berkas.type !== 'image/jpeg' && adaBening(k);
      let hasil;
      // PNG yang lewat sedikit sering muat sebagai WebP mutu penuh, tanpa perlu jadi JPG.
      if (berkas.type === 'image/png' && !bening && berkas.size * skala * skala < batas.byte * 1.6) {
        const b = await tulis(k, 'image/webp', 100);
        if (b && b.size <= batas.byte) hasil = { blob: b };
      }
      hasil ??= await paskan(k, bening ? 'image/webp' : 'image/jpeg', batas.byte);
      const akhir = k.width * k.height;
      k.width = k.height = 0;  // lepaskan memori sekarang, penting di HP
      if (hasil.blob) {
        const b = hasil.blob, nama = b.type === berkas.type ? berkas.name : `${berkas.name.replace(/\.[^.]+$/, '')}.${EKOR[b.type]}`;
        const awalPiksel = dariHeic ? wAwal * hAwal : piksel;
        return { berkas: new File([b], nama, { type: b.type }), ket: [dariHeic && 'HEIC jadi JPG', terlaluBerat && `${ukuran(berkas.size)} jadi ${ukuran(b.size)}`, akhir < awalPiksel && `${mp(awalPiksel)} jadi ${mp(akhir)}`].filter(Boolean).join(', ') };
      }
      skala *= hasil.susut;
    }
    throw new Galat(`${berkas.name} terlalu besar untuk dikompres di perangkat ini. Coba dari komputer.`);
  } finally { tutupSumber(); if (k) k.width = k.height = 0; }
}
