import { $, api, coba, cocok, h, ikon, kirim, kolom, kosong, menu, modal, muat, pilih, relatif, salin, tanggal, toast, tombol, tombolIkon, yakin } from './inti.js';
import './kerangka.js';

const KATEGORI = JSON.parse($('#data-kategori').textContent);
const GAMBAR = { Database: 'database', Hosting: 'server', Akun: 'user', Lainnya: 'key' };
const TITIK = '••••••••';
let data = [], kategori = 'Semua';
const wadah = $('#daftar'), saring = $('#saring');

const buka = async (s) => (await kirim(`/api/sandi/${s.id}/buka`)).sandi;

function baris(s) {
  const kode = h('code', { class: 'tersembunyi potong' }, TITIK);
  let jam;
  const sembunyikan = () => { clearTimeout(jam); kode.textContent = TITIK; kode.className = 'tersembunyi potong'; mata.replaceChildren(ikon('eye')); mata.ariaLabel = 'Tampilkan sandi'; };
  const mata = tombolIkon('eye', 'Tampilkan sandi', () => kode.classList.contains('tampil') ? sembunyikan() : coba(async () => {
    kode.textContent = await buka(s); kode.className = 'tampil'; mata.replaceChildren(ikon('eye-slash')); mata.ariaLabel = 'Sembunyikan sandi';
    jam = setTimeout(sembunyikan, 30000);
  }));
  const host = s.host && (/^https?:\/\//.test(s.host) ? h('a', { href: s.host, target: '_blank', rel: 'noopener noreferrer', class: 'potong kecil', style: 'display:block' }, s.host.replace(/^https?:\/\//, '')) : h('div', { class: 'potong kecil redup', title: s.host }, s.host));
  const lain = tombolIkon('ellipsis', `Menu ${s.judul}`, () => menu(lain, [
    { gambar: 'pen', teks: 'Ubah', aksi: () => formulir(s) },
    s.host && { gambar: 'copy', teks: 'Salin host', aksi: () => salin(s.host, 'Host disalin.') },
    s.catatan && { gambar: 'align-left', teks: 'Lihat catatan', aksi: () => modal({ judul: s.judul, isi: h('p', { style: 'white-space:pre-wrap;overflow-wrap:anywhere' }, s.catatan) }) },
    '-', { gambar: 'trash', teks: 'Hapus', bahaya: true, aksi: () => hapus(s) }].filter(Boolean)), 'menu-baris');
  return h('div', { class: 'baris-sandi', id: s.id },
    h('span', { class: 'lambang', title: s.kategori }, ikon(GAMBAR[s.kategori])),
    h('div', { style: 'min-width:0' }, h('b', { class: 'potong', style: 'display:block' }, s.judul), host || h('div', { class: 'kecil redup' }, s.kategori)),
    h('div', { class: `salinan ${s.username ? '' : 'hampa'}` }, s.username && [h('span', { class: 'potong', title: s.username }, s.username), tombolIkon('copy', 'Salin username', () => salin(s.username, 'Username disalin.'))]),
    h('div', { class: 'salinan' }, kode, h('span', { style: 'display:flex' }, mata, tombolIkon('copy', 'Salin sandi', () => coba(async () => salin(await buka(s), 'Sandi disalin.'))))),
    h('span', { class: 'diubah kecil redup', title: `Diubah ${tanggal(s.diubah)}` }, relatif(s.diubah)), lain);
}

function gambar() {
  $('#kategori').replaceChildren(...['Semua', ...KATEGORI].map((k) => h('button', { type: 'button', 'aria-pressed': String(k === kategori), onclick: () => { kategori = k; gambar(); } }, k)));
  const tampil = data.filter((s) => (kategori === 'Semua' || s.kategori === kategori) && cocok(saring.value, s.judul, s.username, s.host));
  wadah.replaceChildren(...(tampil.length ? tampil.map(baris) : [data.length
    ? kosong(null, 'Tidak ada yang cocok', 'Coba kata lain atau pilih kategori Semua.')
    : kosong('🔑', 'Belum ada sandi', 'Simpan sandi database, hosting, atau akun lain. Sandinya dienkripsi sebelum masuk ke database.', tombol('Tambah sandi', () => formulir(), { kelas: 'utama', gambar: 'plus' }))]));
}

function acak() {
  const huruf = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#%*-_+=', batas = 256 - 256 % huruf.length;
  let hasil = '';
  while (hasil.length < 20) for (const b of crypto.getRandomValues(new Uint8Array(32))) if (b < batas && hasil.length < 20) hasil += huruf[b % huruf.length];
  return hasil;
}

function formulir(s) {
  const f = (nama, lain) => h('input', { class: 'isian', value: s?.[nama] || '', autocomplete: 'off', ...lain });
  const judul = f('judul', { maxlength: 120, placeholder: 'Atlas produksi' }), username = f('username'), host = f('host', { placeholder: 'https://… atau alamat server' });
  const kat = pilih({}, KATEGORI.map((k) => [k, k]), s?.kategori || (kategori === 'Semua' ? 'Database' : kategori));
  const sandi = h('input', { class: 'isian', type: 'password', autocomplete: 'new-password', placeholder: s ? 'Kosongkan jika tidak diganti' : '' });
  const mata = tombolIkon('eye', 'Tampilkan', () => { sandi.type = sandi.type === 'password' ? 'text' : 'password'; });
  const catatan = h('textarea', { class: 'isian', rows: 3, value: s?.catatan || '' });
  modal({
    judul: s ? 'Ubah sandi' : 'Tambah sandi', isi: h('div', { class: 'formulir' },
      h('div', { class: 'dua' }, kolom('Judul', judul), kolom('Kategori', kat)), kolom('Username', username),
      h('div', { class: 'kolom' }, h('span', {}, 'Sandi'), h('div', { class: 'gabung' }, sandi, mata, tombol('Acak', () => { sandi.value = acak(); sandi.type = 'text'; }, { gambar: 'dice' }))),
      kolom('Host atau URL', host), kolom('Catatan', catatan, 'Catatan tidak dienkripsi. Jangan tulis sandi di sini.')),
    simpan: async () => {
      const isi = { judul: judul.value, kategori: kat.value, username: username.value, sandi: sandi.value, host: host.value, catatan: catatan.value };
      const hasil = await kirim(s ? `/api/sandi/${s.id}` : '/api/sandi', isi, s ? 'PUT' : 'POST');
      data = [hasil, ...data.filter((x) => x.id !== hasil.id)]; gambar(); toast(s ? 'Perubahan disimpan.' : 'Sandi disimpan terenkripsi.');
    },
  });
}
async function hapus(s) {
  if (!await yakin(`Hapus ${s.judul}?`, 'Sandi ini akan hilang permanen.')) return;
  if (await coba(() => api(`/api/sandi/${s.id}`, { metode: 'DELETE' }))) { data = data.filter((x) => x !== s); gambar(); toast('Sandi dihapus.'); }
}
function sorot() { const el = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); if (el) { el.classList.add('sorot'); el.scrollIntoView({ block: 'center' }); setTimeout(() => el.classList.remove('sorot'), 2500); } }

$('#tambah').addEventListener('click', () => formulir());
saring.addEventListener('input', gambar);
addEventListener('hashchange', sorot);
muat(wadah, () => api('/api/sandi'), (d) => { data = d; gambar(); sorot(); });
