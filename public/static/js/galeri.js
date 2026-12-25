import { $, Galat, api, coba, cocok, h, ikon, kirim, kolom, kosong, menu, modal, muat, pilih, salin, tanggal, toast, tombol, tombolIkon, ukuran, yakin } from './inti.js';
import './kerangka.js';
import { kompres } from './kompres.js';
import { besar, durasi, mini, ubin, unduhan } from './media.js';

let data = [], jenis = new URLSearchParams(location.search).get('jenis') || 'semua', album = '';
const wadah = $('#galeri'), pribadi = 'pribadi' in wadah.dataset, saring = $('#saring');
const semuaAlbum = () => [...new Set(data.map((m) => m.album).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'id'));
const tersaring = () => data.filter((m) => (jenis === 'semua' || m.jenis === jenis) && (!album || m.album === album) && cocok(saring.value, m.nama, m.tag.join(' '), m.album));

function gambar() {
  $('#jenis').replaceChildren(...[['semua', 'Semua'], ['foto', 'Foto'], ['video', 'Video']].map(([v, t]) => h('button', { type: 'button', 'aria-pressed': String(v === jenis), onclick: () => { jenis = v; gambar(); } }, t)));
  const daftarAlbum = semuaAlbum();
  if (album && !daftarAlbum.includes(album)) album = '';
  $('#album').replaceChildren(...(daftarAlbum.length ? [pilih({ 'aria-label': 'Album', onchange: (e) => { album = e.target.value; gambar(); } }, [['', 'Semua album'], ...daftarAlbum.map((a) => [a, a])], album)] : []));
  const tampil = tersaring();
  if (!tampil.length) return wadah.replaceChildren(h('div', { class: 'panel' }, data.length ? kosong(null, 'Tidak ada yang cocok', 'Ubah saringan untuk melihat media lain.')
    : pribadi ? kosong('🔒', 'Belum ada media pribadi', 'Unggah langsung ke sini, atau buka media di galeri biasa lalu pilih Pindahkan ke pribadi.', tombol('Unggah foto atau video', () => bukaUnggah(), { kelas: 'utama', gambar: 'arrow-up-from-bracket' }))
    : kosong('📷', 'Galeri masih kosong', 'Foto disimpan di slot A sampai C, video di slot D sampai G.', tombol('Unggah foto atau video', () => bukaUnggah(), { kelas: 'utama', gambar: 'arrow-up-from-bracket' }))));
  const kelompok = new Map();
  for (const m of tampil) {
    const b = new Date(m.dibuat).toLocaleDateString('id-ID', { month: 'long', year: 'numeric', timeZone: 'Asia/Jakarta' });
    if (!kelompok.has(b)) kelompok.set(b, []);
    kelompok.get(b).push(m);
  }
  wadah.replaceChildren(...[...kelompok].flatMap(([b, isi]) => [h('h2', { class: 'bulan' }, b), h('div', { class: 'kisi' }, isi.map((m) => ubin(m, () => lihat(m))))]));
}

// ---------------------------------------------------------------- unggah
/** Kirim langsung ke Cloudinary. Video di atas 95 MB dipotong 20 MB per bagian sesuai aturan Cloudinary. */
function keCloudinary(berkas, t, maju) {
  const potong = berkas.size > 95e6 ? 20 * 1024 * 1024 : berkas.size, id = crypto.randomUUID();
  const bagian = (awal) => new Promise((ya, tidak) => {
    const akhir = Math.min(awal + potong, berkas.size), f = new FormData(), x = new XMLHttpRequest();
    for (const [k, v] of Object.entries(t.param)) f.append(k, v);
    f.append('file', awal === 0 && akhir === berkas.size ? berkas : berkas.slice(awal, akhir), berkas.name);
    x.open('POST', t.url);
    if (potong !== berkas.size) { x.setRequestHeader('X-Unique-Upload-Id', id); x.setRequestHeader('Content-Range', `bytes ${awal}-${akhir - 1}/${berkas.size}`); }
    x.upload.onprogress = (e) => maju((awal + Math.min(e.loaded, akhir - awal)) / berkas.size);
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch { /* bukan JSON */ } x.status >= 200 && x.status < 300 ? ya(j) : tidak(new Error(j.error?.message || `kode ${x.status}`)); };
    x.onerror = () => tidak(new Error('koneksi terputus'));
    x.send(f);
  });
  return (async () => { let j; for (let a = 0; a < berkas.size; a += potong) j = await bagian(a); return j; })();
}

async function unggahSatu(berkas, isian, lapor) {
  // HEIC/HEIF tidak punya tipe MIME di kebanyakan browser, jadi cek nama berkas juga
  const namaB = (berkas.name || '').toLowerCase();
  const jenisB = berkas.type.startsWith('video/') || /\.(mp4|mov|webm|avi|mkv)$/.test(namaB) ? 'video'
    : berkas.type.startsWith('image/') || /\.(jpe?g|png|webp|gif|avif|heic|heif|bmp)$/.test(namaB) ? 'foto' : null;
  if (!jenisB) throw new Galat('Hanya foto dan video yang bisa diunggah.');
  if (!berkas.size) throw new Galat('Berkas kosong.');
  const gagal = [], siap = new Map();  // hasil kompres dipakai lagi bila slot berikutnya punya batas yang sama
  let hasil, t, sebab = '', dikirim = berkas, ket = '';
  while (!hasil) {
    try { t = await kirim('/api/media/tanda-tangan', { jenis: jenisB, gagal, pribadi }); }
    catch (e) { if (e.kode === 'slot_habis' && sebab) e.message += ` Jawaban terakhir: ${sebab}.`; throw e; }
    const slot = t.slot.toUpperCase();
    lapor(`Slot ${slot}`, 0);
    if (t.batas) {
      const kunciBatas = `${t.batas.byte}/${t.batas.piksel}`;
      if (!siap.has(kunciBatas)) siap.set(kunciBatas, await kompres(berkas, t.batas, () => lapor('Mengompres foto', 0)));
      ({ berkas: dikirim, ket } = siap.get(kunciBatas));
    }
    try { hasil = await keCloudinary(dikirim, t, (p) => lapor(`Slot ${slot}, ${Math.round(p * 100)}%`, p)); }
    catch (e) { gagal.push(t.slot); sebab = e.message; lapor(`Slot ${slot} gagal, mencoba slot berikutnya`, 0); }
  }
  const meta = { slot: t.slot, jenis: jenisB, public_id: hasil.public_id, version: hasil.version, signature: hasil.signature, url: hasil.url, secure_url: hasil.secure_url,
    nama: dikirim.name.slice(0, 200), ukuran: hasil.bytes || dikirim.size, lebar: hasil.width, tinggi: hasil.height, durasi: hasil.duration, format: hasil.format, ...isian };
  lapor(`Slot ${t.slot.toUpperCase()}, menyimpan data`, 1);
  for (let coba_ = 0; ; coba_++) {
    try { return { m: await kirim('/api/media', meta), ringkas: ket && `, ${ket}` }; }
    catch (e) { if (e.kode !== 'jaringan' || coba_ > 2) throw e; await new Promise((r) => setTimeout(r, 1500)); }
  }
}

let sibuk = false, terkunci = pribadi;
function bukaUnggah(awal = []) {
  const masukan = h('input', { type: 'file', accept: 'image/*,video/*', multiple: true, class: 'sr', onchange: () => { tambah(masukan.files); masukan.value = ''; } });
  const alb = h('input', { class: 'isian', value: album, placeholder: 'Tanpa album', list: 'saran-album', maxlength: 60 }), tag = h('input', { class: 'isian', placeholder: 'Pisahkan dengan koma' });
  const daftar = h('ul', { class: 'antre' });
  const lepas = h('label', { class: 'lepas', ondragover: (e) => { e.preventDefault(); lepas.classList.add('jatuh'); }, ondragleave: () => lepas.classList.remove('jatuh'), ondrop: (e) => { e.preventDefault(); lepas.classList.remove('jatuh'); tambah(e.dataTransfer.files); } },
    ikon('arrow-up-from-bracket'), h('b', {}, 'Pilih foto atau video'), h('span', { class: 'redup kecil' }, 'Boleh lebih dari satu, atau seret ke sini. Foto yang terlalu besar dikompres otomatis.'), masukan);
  const antrean = [];
  async function jalankan() {
    if (sibuk) return; sibuk = true;
    let sukses = 0; const galat = [];
    while (antrean.length) {
      const { berkas, el, ket, bar, isian } = antrean.shift();
      try {
        const { m, ringkas } = await unggahSatu(berkas, isian, (teks, p) => { ket.textContent = teks; bar.style.width = `${p * 100}%`; dipakai(); });
        ket.textContent = `Tersimpan di slot ${m.slot.toUpperCase()}${ringkas}`; bar.style.width = '100%'; sukses++; if (!terkunci) { data.unshift(m); gambar(); }
      } catch (e) { el.classList.add('gagal'); ket.textContent = 'Gagal'; galat.push(e.message); if (!(e instanceof Galat)) console.error(e); }
    }
    sibuk = false;
    if (galat.length) toast(galat.length > 1 ? `${galat.length} berkas gagal. ${galat[0]}` : galat[0], 'galat');
    else if (sukses) toast(sukses > 1 ? `${sukses} berkas tersimpan.` : 'Berkas tersimpan.');
  }
  function tambah(berkas2) {
    for (const berkas of berkas2) {
      const ket = h('small', {}, 'Menunggu'), bar = h('i'), el = h('li', {}, h('span', { class: 'potong' }, berkas.name), ket, h('div', { class: 'bar' }, bar));
      daftar.append(el); antrean.push({ berkas, el, ket, bar, isian: { album: alb.value, tag: tag.value } });
    }
    jalankan();
  }
  const m = modal({ judul: pribadi ? 'Unggah ke galeri pribadi' : 'Unggah ke galeri', isi: h('div', { class: 'formulir' }, h('div', { class: 'dua' }, kolom('Album', alb), kolom('Tag', tag)), h('datalist', { id: 'saran-album' }, semuaAlbum().map((a) => h('option', { value: a }))), lepas, daftar) });
  m.el.addEventListener('cancel', (e) => { if (sibuk) { e.preventDefault(); toast('Tunggu sampai unggahan selesai.', 'galat'); } });
  m.el.querySelector('liquid-glass button').addEventListener('click', () => { if (sibuk) toast('Unggahan tetap berjalan. Jangan tutup halaman ini.'); });
  if (awal.length) tambah(awal);
}
$('#unggah').addEventListener('click', () => bukaUnggah());
const utama = $('main');
const adaBerkas = (e) => !terkunci && e.dataTransfer?.types.includes('Files') && !$('dialog[open]');
utama.addEventListener('dragover', (e) => { if (adaBerkas(e)) { e.preventDefault(); wadah.classList.add('jatuh'); } });
utama.addEventListener('dragleave', () => wadah.classList.remove('jatuh'));
utama.addEventListener('drop', (e) => { if (adaBerkas(e)) { e.preventDefault(); wadah.classList.remove('jatuh'); bukaUnggah(e.dataTransfer.files); } });

// ---------------------------------------------------------------- penampil
function lihat(m) {
  const kepala = h('header'), panggung = h('div', { class: 'panggung' }), kaki = h('footer');
  const d = h('dialog', { class: 'penampil', 'aria-label': 'Penampil media' }, kepala, panggung, kaki);
  const geser = (n) => { const isi = tersaring(), i = isi.indexOf(m) + n; if (isi[i]) { m = isi[i]; tampilkan(); } };
  const lepaskan = (pesan) => { data = data.filter((x) => x !== m); d.close(); gambar(); toast(pesan); };
  async function buang() {
    if (!await yakin(`Hapus ${m.nama}?`, `Berkas dihapus dari Cloudinary slot ${m.slot.toUpperCase()} dan dari galeri. Tidak bisa dikembalikan.`)) return;
    if (await cobaPribadi(() => api(`/api/media/${m.id}`, { metode: 'DELETE' }))) lepaskan('Media dihapus.');
  }
  async function pindahkan() {
    if (!await (pribadi ? yakin('Kembalikan ke galeri?', 'Media muncul lagi di galeri, dashboard, dan pencarian. Siapa pun yang punya tautannya bisa membukanya.', { ya: 'Kembalikan', gaya: 'utama' })
      : yakin('Pindahkan ke galeri pribadi?', 'Media hilang dari galeri, dashboard, dan pencarian. Tautan yang pernah kamu bagikan tidak berlaku lagi.', { ya: 'Pindahkan', gaya: 'utama' }))) return;
    if (await cobaPribadi(() => kirim(`/api/media/${m.id}/pribadi`, { pribadi: !pribadi }))) lepaskan(pribadi ? 'Dikembalikan ke galeri.' : 'Dipindahkan ke galeri pribadi.');
  }
  function tampilkan() {
    const isi = tersaring(), i = isi.indexOf(m);
    history.replaceState(null, '', `#${m.id}`);
    kepala.replaceChildren(h('div', {}, h('b', { class: 'potong', style: 'display:block' }, m.nama), m.album && h('span', { class: 'kecil', style: 'opacity:.75' }, m.album)),
      h('a', { class: 'ikon', href: unduhan(m), 'aria-label': 'Unduh', title: 'Unduh' }, ikon('download')),
      tombolIkon('ellipsis', 'Tindakan lain', (e) => menu(e.currentTarget, [
        { gambar: 'pen', teks: 'Ubah', aksi: () => ubah(m, tampilkan) },
        ...(pribadi ? [] : [{ gambar: 'link', teks: 'Salin tautan', aksi: () => salin(m.secure_url, 'Tautan disalin.') }]),
        { gambar: pribadi ? 'lock-open' : 'lock', teks: pribadi ? 'Kembalikan ke galeri' : 'Pindahkan ke pribadi', aksi: pindahkan }, '-',
        { gambar: 'trash', teks: 'Hapus', bahaya: true, aksi: buang }])), tombolIkon('xmark', 'Tutup', () => d.close()));
    panggung.replaceChildren(m.jenis === 'video' ? h('video', { src: besar(m), ontimeupdate: dipakai, controls: true, playsinline: true, poster: mini(m, 800), autoplay: true }) : h('img', { src: besar(m), alt: m.nama }),
      i > 0 && tombolIkon('chevron-left', 'Sebelumnya', () => geser(-1), 'lalu') || '', i < isi.length - 1 && tombolIkon('chevron-right', 'Berikutnya', () => geser(1), 'lanjut') || '');
    kaki.replaceChildren(...[tanggal(m.dibuat), `Slot ${m.slot.toUpperCase()}`, ukuran(m.ukuran), m.lebar && `${m.lebar} × ${m.tinggi}`, m.durasi && durasi(m.durasi), m.tag.map((t) => `#${t}`).join(' ')].filter(Boolean).map((t) => h('span', {}, t)));
  }
  d.addEventListener('keydown', (e) => { if (e.target.closest('video')) return; if (e.key === 'ArrowLeft') geser(-1); if (e.key === 'ArrowRight') geser(1); });
  let x0; panggung.addEventListener('touchstart', (e) => { x0 = e.touches[0].clientX; }, { passive: true });
  panggung.addEventListener('touchend', (e) => { const dx = e.changedTouches[0].clientX - x0; if (Math.abs(dx) > 60) geser(dx < 0 ? 1 : -1); });
  d.addEventListener('close', () => { d.remove(); history.replaceState(null, '', location.pathname + location.search); });
  document.body.append(d); tampilkan(); d.showModal();
}
function ubah(m, selesai) {
  const nama = h('input', { class: 'isian', value: m.nama, maxlength: 200 }), alb = h('input', { class: 'isian', value: m.album, maxlength: 60 }), tag = h('input', { class: 'isian', value: m.tag.join(', ') });
  modal({ judul: 'Ubah media', lebar: 440, isi: h('div', { class: 'formulir' }, kolom('Nama', nama), kolom('Album', alb), kolom('Tag', tag, 'Pisahkan dengan koma.')),
    simpan: () => jaga(async () => { const r = await kirim(`/api/media/${m.id}`, { nama: nama.value, album: alb.value, tag: tag.value }, 'PUT'); Object.assign(m, { nama: r.nama, album: r.album, tag: r.tag }); gambar(); selesai(); }) });
}
saring.addEventListener('input', gambar);

// ---------------------------------------------------------------- kunci galeri pribadi
const BATAS_DIAM = 5 * 60e3;  // sama dengan BATAS_IDLE_PRIBADI di server
let terakhir = 0, perpanjangan = 0, denyut;
/** Catat bahwa galeri pribadi masih dipakai, dan perpanjang sesi di server paling sering sekali semenit. */
function dipakai() {
  if (terkunci || !pribadi) return;
  const kini = Date.now();
  if (kini - terakhir > BATAS_DIAM) return kunci();
  terakhir = kini;
  if (kini - perpanjangan > 60e3) { perpanjangan = kini; denyut = jaga(() => kirim('/api/pribadi/perpanjang')).catch(() => {}); }
}
/** Bila server menyatakan galeri pribadi sudah terkunci, halaman ikut terkunci. */
async function jaga(aksi) {
  try { return await aksi(); }
  catch (e) { if (e.kode === 'butuh_pribadi' && pribadi) { kunci(); e.kode = 'batal'; } throw e; }
}
const cobaPribadi = (aksi) => coba(() => jaga(aksi));
function tampilkanAlat(ya) { for (const el of [$('.alat'), $('#unggah'), $('#kunci')]) el.hidden = !ya; }
function kunci() {
  // Tunggu perpanjangan yang masih di jalan supaya cookie-nya tidak menimpa kunci.
  if (!terkunci) Promise.resolve(denyut).then(() => kirim('/api/pribadi/kunci')).catch(() => {});
  terkunci = true; data = []; album = ''; saring.value = '';
  for (const d of document.querySelectorAll('dialog[open]')) d.close();
  tampilkanAlat(false);
  const isian = h('input', { class: 'isian', type: 'password', autocomplete: 'current-password', 'aria-label': 'Password login', placeholder: 'Password login', required: true });
  const tb = h('button', { class: 'tb utama' }, 'Buka');
  wadah.replaceChildren(h('div', { class: 'panel' }, kosong('🔒', 'Galeri pribadi terkunci', 'Terkunci lagi sendiri setelah 5 menit tidak dipakai.',
    h('form', { class: 'buka-pribadi', onsubmit: async (e) => {
      e.preventDefault();
      if (await coba(() => kirim('/api/pribadi/buka', { password: isian.value }), tb)) muatMedia(); else isian.select();
    } }, isian, tb))));
  if (matchMedia('(hover: hover)').matches) isian.focus({ preventScroll: true });
}
async function muatMedia() {
  await muat(wadah, async () => {
    try { return await api(pribadi ? '/api/media?pribadi=1' : '/api/media'); }
    catch (e) { if (e.kode === 'butuh_pribadi') return null; throw e; }
  }, (d) => {
    if (!d) return kunci();
    if (pribadi) { terkunci = false; terakhir = perpanjangan = Date.now(); tampilkanAlat(true); }
    data = d; gambar();
    const m = data.find((x) => x.id === location.hash.slice(1)); if (m) lihat(m);
  });
}
if (pribadi) {
  $('#kunci').addEventListener('click', kunci);
  for (const n of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchmove']) addEventListener(n, dipakai, { passive: true, capture: true });
  // Unggahan yang masih berjalan tidak diputus; galeri terkunci setelah selesai.
  const periksa = () => { if (!terkunci && !sibuk && Date.now() - terakhir > BATAS_DIAM) kunci(); };
  setInterval(periksa, 10e3);
  document.addEventListener('visibilitychange', periksa);
  addEventListener('pageshow', (e) => { if (e.persisted) location.reload(); });
}
muatMedia();
