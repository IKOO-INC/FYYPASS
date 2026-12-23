// Fondasi bersama: DOM, emoji Apple, API, modal, menu, toast, format.

// ---------------------------------------------------------------- emoji
let POLA;
try { POLA = new RegExp('\\p{RGI_Emoji}', 'gv'); } catch {
  POLA = /(?:\p{RI}\p{RI}|[#*0-9]\uFE0F?\u20E3|(?:\p{Emoji_Presentation}|\p{Extended_Pictographic}\uFE0F)\p{EMod}?(?:\u200D\p{Extended_Pictographic}\uFE0F?\p{EMod}?)*)/gu;
}
export function gambarEmoji(e) {
  const kode = [...e].map((c) => c.codePointAt(0).toString(16).padStart(4, '0')).filter((c) => c !== 'fe0f').join('-');
  const img = new Image();
  img.className = 'emoji'; img.alt = e; img.draggable = false; img.decoding = 'async';
  img.onerror = () => img.replaceWith(e);
  img.src = `/static/emoji/${kode}.png`;
  return img;
}
/** Teks biasa menjadi node teks + gambar emoji Apple. Selalu aman dari HTML. */
export function simpul(teks) {
  teks = String(teks);
  const hasil = []; let akhir = 0;
  for (const m of teks.matchAll(POLA)) {
    if (m.index > akhir) hasil.push(teks.slice(akhir, m.index));
    hasil.push(gambarEmoji(m[0])); akhir = m.index + m[0].length;
  }
  if (akhir < teks.length) hasil.push(teks.slice(akhir));
  return hasil;
}

// ---------------------------------------------------------------- DOM
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MENTAH = new Set(['textarea', 'option', 'title']);
export function h(tag, atribut = {}, ...anak) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(atribut || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'value' || k === 'checked' || k === 'selected') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const a of anak.flat(Infinity)) {
    if (a == null || a === false) continue;
    if (a instanceof Node) el.append(a); else if (MENTAH.has(tag)) el.append(String(a)); else el.append(...simpul(a));
  }
  if (tag === 'textarea' && atribut?.value != null) el.value = atribut.value;
  return el;
}
export const ikon = (nama) => h('i', { class: `fa-solid fa-${nama}`, 'aria-hidden': 'true' });
export const tombol = (teks, onclick, { kelas = '', gambar, ...lain } = {}) =>
  h('button', { type: 'button', class: `tb ${kelas}`, onclick, ...lain }, gambar && ikon(gambar), teks);
export const tombolIkon = (gambar, label, onclick, kelas = '') =>
  h('button', { type: 'button', class: `ikon ${kelas}`, 'aria-label': label, title: label, onclick }, ikon(gambar));
export const kolom = (label, isian, bantuan) => h('label', { class: 'kolom' }, h('span', {}, label), isian, bantuan && h('small', {}, bantuan));
export const pilih = (atribut, pilihan, nilai) => h('select', { class: 'isian', ...atribut },
  pilihan.map(([v, t]) => h('option', { value: v, selected: v === nilai }, t)));

// ---------------------------------------------------------------- format
const ZONA = 'Asia/Jakarta';
export const angka = (n) => Math.abs(n).toLocaleString('id-ID').replace(/,/g, '.');
export const rupiah = (n, rp = true) => { const t = (rp ? 'Rp\u00a0' : '') + angka(n); return n < 0 ? `(${t})` : t; };
export const rupiahRingkas = (n) => {
  const a = Math.abs(n), [b, s] = a >= 1e9 ? [1e9, ' M'] : a >= 1e6 ? [1e6, ' jt'] : a >= 1e3 ? [1e3, ' rb'] : [1, ''];
  return `${n < 0 ? '-' : ''}${(a / b).toLocaleString('id-ID', { maximumFractionDigits: 1 })}${s}`;
};
export const tanggal = (t) => new Date(t.length === 10 ? t + 'T00:00:00+07:00' : t).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric', timeZone: ZONA });
export const hariIni = () => new Intl.DateTimeFormat('en-CA', { timeZone: ZONA }).format(new Date());
export function relatif(t) {
  const m = Math.round((Date.now() - new Date(t)) / 60000);
  if (m < 1) return 'baru saja';
  if (m < 60) return `${m} menit lalu`;
  if (m < 1440) return `${Math.floor(m / 60)} jam lalu`;
  return m < 10080 ? `${Math.floor(m / 1440)} hari lalu` : tanggal(t);
}
export const ukuran = (b) => b >= 1048576 ? `${(b / 1048576).toLocaleString('id-ID', { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(b / 1024))} KB`;
/** Isian rupiah: tampil 1.250.000, dibaca lewat nilaiUang(). */
export function isianUang(atribut = {}, nilai = 0) {
  const el = h('input', { class: 'isian angka', inputmode: 'numeric', autocomplete: 'off', placeholder: '0', ...atribut, value: nilai ? angka(nilai) : '' });
  el.addEventListener('input', () => {
    const kanan = el.value.slice(el.selectionEnd).replace(/\D/g, '').length;
    const digit = el.value.replace(/\D/g, '').replace(/^0+/, '').slice(0, 15);
    el.value = digit.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    let p = el.value.length;
    for (let sisa = kanan; sisa > 0 && p > 0; p--) if (/\d/.test(el.value[p - 1])) sisa--;
    el.setSelectionRange(p, p);
  });
  return el;
}
export const nilaiUang = (el) => Number(el.value.replace(/\D/g, '') || 0);

// ---------------------------------------------------------------- toast
let wadahToast, jamToast;
export function toast(pesan, jenis = 'sukses') {
  wadahToast?.remove();
  clearTimeout(jamToast);
  wadahToast = h('div', { class: 'toast', popover: 'manual', role: jenis === 'galat' ? 'alert' : 'status', onclick: () => wadahToast.remove() },
    h('liquid-glass', { class: jenis, backdrop: '/static/img/terasering-pita.jpg', dim: '0.55' },
      h('span', { glass: true }, ikon(jenis === 'galat' ? 'exclamation' : 'check')), h('p', {}, pesan)));
  document.body.append(wadahToast);
  wadahToast.showPopover?.();
  jamToast = setTimeout(() => wadahToast.remove(), jenis === 'galat' ? 7000 : 3200);
}

// ---------------------------------------------------------------- API
export class Galat extends Error {
  constructor(pesan, kode, status, data) { super(pesan); Object.assign(this, { kode, status, data }); }
}
export async function api(url, { metode = 'GET', isi, ...lain } = {}) {
  let r;
  try {
    r = await fetch(url, { method: metode, headers: { 'X-FYY': '1', ...(isi !== undefined && { 'Content-Type': 'application/json' }) },
      body: isi === undefined ? undefined : JSON.stringify(isi), ...lain });
  } catch { throw new Galat('Tidak ada koneksi ke server. Periksa internetmu lalu coba lagi.', 'jaringan', 0); }
  const data = await r.json().catch(() => null);
  if (r.ok) return data;
  const kode = data?.kode;
  if (kode === 'butuh_login') { location.href = '/login'; return new Promise(() => {}); }
  if (kode === 'butuh_developer' && location.pathname === '/developer') { location.reload(); return new Promise(() => {}); }
  if (kode === 'butuh_password' && await mintaPassword()) return api(url, { metode, isi, ...lain });
  throw new Galat(data?.error || `Server menjawab dengan kode ${r.status}. Coba lagi.`, kode, r.status, data);
}
export const kirim = (url, isi = {}, metode = 'POST') => api(url, { metode, isi });
/** Jalankan aksi: tombol jadi memuat, galat tampil sebagai toast. Kembalikan false bila gagal. */
export async function coba(aksi, tb) {
  if (tb) { tb.classList.add('memuat'); tb.disabled = true; }
  try { const hasil = await aksi(); return hasil === undefined ? true : hasil; }
  catch (e) { if (e.kode !== 'batal') toast(e.message, 'galat'); if (!(e instanceof Galat)) console.error(e); return false; }
  finally { if (tb) { tb.classList.remove('memuat'); tb.disabled = false; } }
}
export const kerangka = (n = 6) => h('div', { class: 'kerangka', 'aria-busy': 'true' }, Array.from({ length: n }, () => h('i')));
export const kosong = (emoji, judul, teks, aksi) => h('div', { class: 'kosong' }, emoji && gambarEmoji(emoji), h('h2', {}, judul), teks && h('p', {}, teks), aksi);
/** Isi wadah dari server dengan skeleton dan keadaan gagal yang bisa dicoba lagi. */
export async function muat(wadah, ambil, gambar, n) {
  wadah.replaceChildren(kerangka(n));
  try { const data = await ambil(); wadah.replaceChildren(); await gambar(data); }
  catch (e) {
    if (!(e instanceof Galat)) console.error(e);
    wadah.replaceChildren(kosong(null, 'Data belum bisa dimuat', e.message, tombol('Coba lagi', () => muat(wadah, ambil, gambar, n), { gambar: 'rotate-right' })));
  }
}

// ---------------------------------------------------------------- modal & menu
/** Modal dengan pita liquid glass. `simpan` boleh async; modal menutup bila hasilnya bukan false. */
export function modal({ judul, isi, simpan, teksSimpan = 'Simpan', gayaSimpan = 'utama', lebar, kiri, saatTutup, batal = 'Batal' }) {
  const tutup = () => { d.close(); };
  const tbSimpan = simpan && h('button', { class: `tb ${gayaSimpan}` }, teksSimpan);
  const badan = h(simpan ? 'form' : 'div', { class: 'modal-badan', novalidate: simpan ? true : null, style: 'display:contents',
    onsubmit: async (e) => { e.preventDefault(); if (tbSimpan.disabled) return; const hasil = await coba(simpan, tbSimpan); if (hasil !== false) tutup(); } },
  h('div', { class: 'isi' }, isi),
  simpan && h('footer', {}, kiri && h('span', { class: 'kiri' }, kiri), batal && tombol(batal, tutup), tbSimpan));
  const d = h('dialog', { class: 'modal', 'aria-label': judul, style: lebar ? `--lebar:${lebar}px` : null },
    h('liquid-glass', { backdrop: '/static/img/terasering-pita.jpg', dim: '0.35' }, h('h2', { class: 'potong' }, judul),
      h('button', { type: 'button', glass: true, 'aria-label': 'Tutup', onclick: tutup }, ikon('xmark'))), badan);
  d.addEventListener('close', () => { d.remove(); saatTutup?.(); });
  document.body.append(d);
  d.showModal();
  (d.querySelector('[autofocus]') || d.querySelector('.isi input, .isi select, .isi textarea'))?.focus();
  return { tutup, el: d };
}
export const yakin = (judul, teks, { ya = 'Hapus', gaya = 'bahaya', isi } = {}) => new Promise((selesai) => {
  let hasil = false;
  modal({ judul, isi: [h('p', {}, teks), isi], teksSimpan: ya, gayaSimpan: gaya, lebar: 440, simpan: () => { hasil = true; }, saatTutup: () => selesai(hasil) });
});
let menungguPassword;
function mintaPassword() {
  menungguPassword ??= new Promise((selesai) => {
    let buka = false;
    const isian = h('input', { class: 'isian', type: 'password', autocomplete: 'current-password', autofocus: true });
    modal({ judul: 'Buka kunci sandi', lebar: 400, teksSimpan: 'Buka', isi: h('div', { class: 'formulir' },
      h('p', { class: 'redup' }, 'Kamu sempat tidak aktif beberapa menit. Masukkan password login untuk melihat sandi.'), kolom('Password', isian)),
    simpan: async () => { await kirim('/api/buka-kunci', { password: isian.value }); buka = true; },
    saatTutup: () => { menungguPassword = null; selesai(buka); } });
  });
  return menungguPassword.then((b) => { if (!b) throw new Galat('Dibatalkan', 'batal'); return b; });
}
export function menu(jangkar, isi) {
  const m = h('div', { class: 'menu', popover: 'auto', role: 'menu' });
  const tutup = () => m.hidePopover();
  m.append(...(typeof isi === 'function' ? [isi(tutup)] : isi.map((x) => x === '-' ? h('hr') : h('button', { type: 'button', role: 'menuitem', class: x.bahaya ? 'bahaya' : '', onclick: () => { tutup(); x.aksi(); } },
    x.gambar && ikon(x.gambar), x.emoji && gambarEmoji(x.emoji), h('span', { class: 'potong' }, x.teks), x.pilih && ikon('check')))));
  m.addEventListener('toggle', (e) => { if (e.newState === 'closed') m.remove(); });
  (jangkar.closest('dialog') || document.body).append(m);
  m.showPopover();
  const j = jangkar.getBoundingClientRect(), k = m.getBoundingClientRect();
  m.style.left = `${Math.max(8, Math.min(j.left, document.documentElement.offsetWidth - k.width - 8))}px`;
  m.style.top = `${j.bottom + k.height + 8 > innerHeight && j.top > k.height ? j.top - k.height - 6 : Math.min(j.bottom + 6, innerHeight - k.height - 8)}px`;
  m.querySelector('button')?.focus({ preventScroll: true });
}
const EMOJI = [...new Intl.Segmenter('id', { granularity: 'grapheme' }).segment('😀😂🥹😍😎🤔😴😭😤🤯🙏👍👏💪👀✌️❤️🔥✨⭐️🎉🎯💡📌📎📝📅⏰✅❌⚠️❓💼💰💸🧾📈📉🏦💳🛒🏪📦🚚🎬🎥🎨🎧🎤📷🖥️📱💻🔑🔒🌱🌿🍵☕️🍜🏠🕌✈️🚗🌙☀️🌧️🇮🇩')].map((s) => s.segment);
export const pilihEmoji = (jangkar, pakai) => menu(jangkar, (tutup) => h('div', { class: 'emojis' },
  EMOJI.map((e) => h('button', { type: 'button', 'aria-label': e, onclick: () => { tutup(); pakai(e); } }, gambarEmoji(e)))));

export async function salin(teks, pesan = 'Disalin') {
  try { await navigator.clipboard.writeText(teks); }
  catch {
    const t = h('textarea', { value: teks, style: 'position:fixed;opacity:0' });
    ($('dialog[open]') || document.body).append(t); t.select(); const ok = document.execCommand('copy'); t.remove();
    if (!ok) return toast('Browser menolak akses papan klip.', 'galat');
  }
  toast(pesan);
}
export const tunda = (fn, ms) => { let j; return (...a) => { clearTimeout(j); j = setTimeout(() => fn(...a), ms); }; };
export const cocok = (q, ...teks) => q.toLowerCase().split(/\s+/).every((k) => teks.some((t) => String(t ?? '').toLowerCase().includes(k)));
