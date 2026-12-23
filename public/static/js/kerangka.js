// Bilah atas: pemilih usaha, pencarian, profil. Diimpor oleh setiap halaman setelah login.
import { $, $$, api, coba, cocok, gambarEmoji, h, ikon, kirim, kolom, menu, modal, pilih, pilihEmoji, toast, tunda, yakin } from './inti.js';

// ---------------------------------------------------------------- usaha
export const usaha = api('/api/usaha');
const tbUsaha = $('#pilih-usaha');

export function formUsaha(lama) {
  let emoji = lama?.emoji || '🎬';
  const nama = h('input', { class: 'isian', value: lama?.nama || '', placeholder: 'fyyMotion', maxlength: 80 });
  const jenis = pilih({}, [['jasa', 'Jasa'], ['dagang', 'Dagang'], ['kosong', 'Mulai dari bagan akun kosong']], 'jasa');
  const tbEmoji = h('button', { type: 'button', class: 'tb', 'aria-label': 'Pilih ikon', onclick: () => pilihEmoji(tbEmoji, (e) => { emoji = e; tbEmoji.replaceChildren(gambarEmoji(e)); }) }, emoji);
  modal({
    judul: lama ? 'Ubah usaha' : 'Tambah usaha', lebar: 440, teksSimpan: lama ? 'Simpan' : 'Tambah usaha',
    isi: h('div', { class: 'formulir' }, h('div', { class: 'kolom' }, h('span', {}, 'Nama usaha'), h('div', { class: 'gabung' }, tbEmoji, nama)),
      !lama && kolom('Jenis usaha', jenis, 'Menentukan bagan akun awal. Semua akun tetap bisa diubah nanti.')),
    simpan: async () => {
      if (lama) await kirim(`/api/usaha/${lama.id}`, { nama: nama.value, emoji }, 'PUT');
      else await kirim('/api/usaha', { nama: nama.value, emoji, jenis: jenis.value });
      muatUlang();
    },
  });
}
const muatUlang = () => { location.href = location.pathname; };

async function hapusUsaha(u) {
  const isian = h('input', { class: 'isian', 'aria-label': 'Nama usaha', autocomplete: 'off' });
  if (await yakin(`Hapus ${u.nama}?`, `Semua akun dan jurnal ${u.nama} ikut terhapus dan tidak bisa dikembalikan. Ketik nama usahanya untuk melanjutkan.`, { ya: 'Hapus usaha', isi: h('div', { style: 'margin-top:16px' }, isian) }))
    if (await coba(() => kirim(`/api/usaha/${u.id}`, { nama: isian.value }, 'DELETE'))) muatUlang();
}

usaha.then(({ daftar, aktif }) => {
  const u = daftar.find((x) => x.id === aktif);
  tbUsaha.replaceChildren(...(u ? [gambarEmoji(u.emoji), h('span', { class: 'potong' }, u.nama), ikon('chevron-down')] : [ikon('plus'), h('span', {}, 'Tambah usaha')]));
  tbUsaha.addEventListener('click', () => {
    if (!u) return formUsaha();
    menu(tbUsaha, [
      ...daftar.map((x) => ({ emoji: x.emoji, teks: x.nama, pilih: x.id === aktif, aksi: () => coba(async () => { await kirim(`/api/usaha/${x.id}/pilih`); muatUlang(); }) })),
      '-', { gambar: 'plus', teks: 'Tambah usaha', aksi: () => formUsaha() },
      { gambar: 'pen', teks: `Ubah ${u.nama}`, aksi: () => formUsaha(u) },
      { gambar: 'trash', teks: `Hapus ${u.nama}`, bahaya: true, aksi: () => hapusUsaha(u) }]);
  });
}).catch(() => { tbUsaha.replaceChildren(ikon('triangle-exclamation'), h('span', {}, 'Database belum terhubung')); tbUsaha.onclick = () => location.reload(); });

// ---------------------------------------------------------------- pencarian
const IKON = { sandi: 'key', catatan: 'note-sticky', media: 'image', jurnal: 'receipt', acara: 'calendar-days', task: 'list-check', bookmark: 'bookmark' };
const HALAMAN = [['/', 'Dashboard', 'house'], ['/kalender', 'Kalender', 'calendar-days'], ['/project', 'Jadwal project', 'list-check'], ['/catatan', 'Catatan', 'note-sticky'], ['/bookmark', 'Bookmark', 'bookmark'], ['/sandi', 'Sandi', 'key'], ['/galeri', 'Galeri', 'images'], ['/keuangan/jurnal', 'Jurnal umum', 'receipt'], ['/keuangan/laporan', 'Laporan keuangan', 'chart-line'], ['/developer', 'Developer', 'terminal']];
function bukaCari() {
  if ($('dialog[open]')) return;
  const hasil = h('div', { class: 'hasil' }), isian = h('input', { placeholder: 'Cari catatan, task, acara, link, sandi…', 'aria-label': 'Cari', enterkeyhint: 'search' });
  const baris = (url, judul, ket, i) => h('a', { href: url }, ikon(i), h('div', {}, h('div', { class: 'potong' }, judul), ket && h('div', { class: 'potong redup kecil' }, ket)));
  const halaman = (q) => HALAMAN.filter(([, n]) => cocok(q, n)).map(([u, n, i]) => baris(u, n, '', i));
  let urut = 0;
  const cari = tunda(async () => {
    const q = isian.value.trim(), ini = ++urut;
    if (q.length < 2) return;
    try {
      const data = await api(`/api/cari?q=${encodeURIComponent(q)}`);
      if (ini !== urut) return;
      const semua = [...halaman(q), ...data.map((x) => baris(x.url, x.judul, x.ket, IKON[x.jenis]))];
      hasil.replaceChildren(...(semua.length ? semua : [h('p', { class: 'redup' }, `Tidak ada yang cocok dengan “${q}”.`)]));
    } catch (e) { if (ini === urut) hasil.replaceChildren(h('p', { class: 'redup' }, e.message)); }
  }, 220);
  isian.addEventListener('input', () => { if (isian.value.trim().length < 2) { urut++; hasil.replaceChildren(...halaman(isian.value.trim())); } cari(); });
  const d = h('dialog', { class: 'modal temu', 'aria-label': 'Pencarian' }, h('div', { class: 'baris-cari' }, ikon('magnifying-glass'), isian), hasil);
  d.addEventListener('close', () => d.remove());
  d.addEventListener('click', (e) => { if (e.target === d || e.target.closest('a')) d.close(); });
  d.addEventListener('keydown', (e) => {
    const tautan = [...hasil.querySelectorAll('a')], i = tautan.indexOf(document.activeElement);
    if (e.key === 'ArrowDown') { e.preventDefault(); tautan[Math.min(i + 1, tautan.length - 1)]?.focus(); }
    if (e.key === 'ArrowUp') { e.preventDefault(); (i > 0 ? tautan[i - 1] : isian).focus(); }
    if (e.key === 'Enter' && document.activeElement === isian) tautan[0]?.click();
  });
  hasil.append(...halaman(''));
  document.body.append(d); d.showModal(); isian.focus();
}
$('#cari').addEventListener('click', bukaCari);
document.addEventListener('keydown', (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); bukaCari(); } });

// ---------------------------------------------------------------- profil
export function gantiPassword(jenis = 'app') {
  const isian = (auto) => h('input', { class: 'isian', type: 'password', autocomplete: auto });
  const lama = isian('current-password'), baru = isian('new-password'), ulang = isian('new-password');
  modal({
    judul: jenis === 'app' ? 'Ganti password login' : 'Ganti password developer', lebar: 420, teksSimpan: 'Ganti password',
    isi: h('div', { class: 'formulir' }, kolom('Password sekarang', lama), kolom('Password baru', baru, 'Minimal 8 karakter.'), kolom('Ulangi password baru', ulang)),
    simpan: async () => {
      if (baru.value !== ulang.value) { toast('Password baru dan ulangannya belum sama.', 'galat'); return false; }
      await kirim('/api/password', { jenis, lama: lama.value, baru: baru.value });
      if (jenis === 'app') $('#pita-lemah')?.remove();
      toast('Password diganti.');
    },
  });
}
$('#pita-lemah button')?.addEventListener('click', () => gantiPassword());
$('#profil').addEventListener('click', (e) => menu(e.currentTarget, [
  { gambar: 'lock', teks: 'Ganti password login', aksi: () => gantiPassword() },
  { gambar: 'terminal', teks: 'Developer', aksi: () => { location.href = '/developer'; } },
  '-', { gambar: 'arrow-right-from-bracket', teks: 'Keluar', aksi: () => coba(async () => { await kirim('/api/keluar'); location.href = '/login'; }) }]));

// Di HP, menu yang tidak muat di bilah bawah dikumpulkan di tombol Lainnya.
$('#lainnya').addEventListener('click', (e) => {
  const ada = new Set($$('.bawah a').map((a) => a.pathname));
  menu(e.currentTarget, $$('.sisi nav a').filter((a) => !ada.has(a.pathname)).map((a) => ({ gambar: $('i', a).className.match(/fa-(?!solid)([\w-]+)/)[1], teks: a.textContent.trim(), pilih: a.hasAttribute('aria-current'), aksi: () => { location.href = a.href; } })));
});

const atas = $('.atas');
addEventListener('scroll', () => atas.classList.toggle('tergulir', scrollY > 4), { passive: true });

