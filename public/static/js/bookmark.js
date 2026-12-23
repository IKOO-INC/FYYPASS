import { $, api, coba, cocok, h, kirim, kolom, kosong, menu, modal, muat, salin, toast, tombol, tombolIkon, yakin } from './inti.js';
import './kerangka.js';

const akar = $('#bookmark'), saring = $('#saring');
let data = [], kategori = '';

function baris(b) {
  const lain = tombolIkon('ellipsis', `Menu ${b.judul}`, () => menu(lain, [
    { gambar: 'copy', teks: 'Salin link', aksi: () => salin(b.url, 'Link disalin.') }, { gambar: 'pen', teks: 'Ubah', aksi: () => formulir(b) }, '-',
    { gambar: 'trash', teks: 'Hapus', bahaya: true, aksi: async () => { if (await yakin(`Hapus ${b.judul}?`, 'Link ini akan hilang dari daftar.') && await coba(() => api(`/api/bookmark/${b.id}`, { metode: 'DELETE' }))) { data = data.filter((x) => x !== b); gambar(); toast('Bookmark dihapus.'); } } }]));
  return h('div', { class: 'baris-link', id: b.id },
    h('a', { href: b.url, target: '_blank', rel: 'noopener noreferrer' }, h('span', { class: 'lambang', 'aria-hidden': 'true' }, b.host[0].toUpperCase()),
      h('span', { class: 'isi-link' }, h('b', { class: 'potong' }, b.judul), h('span', { class: 'potong kecil redup' }, b.url.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')),
        b.keterangan && h('span', { class: 'kecil' }, b.keterangan), b.tag.length > 0 && h('span', { class: 'kecil redup' }, b.tag.map((t) => `#${t}`).join(' ')))),
    h('div', { class: 'aksi-link' }, tombolIkon('star', b.penting ? 'Hapus tanda penting' : 'Tandai penting', () => coba(async () => { await kirim(`/api/bookmark/${b.id}`, { penting: !b.penting }, 'PUT'); b.penting = !b.penting; gambar(); }), b.penting ? 'nyala' : ''), lain));
}
function gambar() {
  const semua = [...new Set(data.map((b) => b.kategori).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'id'));
  if (kategori && !semua.includes(kategori)) kategori = '';
  $('#kategori').hidden = !semua.length;
  $('#kategori').replaceChildren(...['', ...semua].map((k) => h('button', { type: 'button', 'aria-pressed': String(k === kategori), onclick: () => { kategori = k; gambar(); } }, k || 'Semua')));
  const tampil = data.filter((b) => (!kategori || b.kategori === kategori) && cocok(saring.value, b.judul, b.url, b.keterangan, b.kategori, b.tag.join(' ')));
  if (!tampil.length) return akar.replaceChildren(h('section', { class: 'panel' }, data.length ? kosong(null, 'Tidak ada yang cocok', 'Coba kata lain atau pilih kategori Semua.')
    : kosong('🔖', 'Belum ada bookmark', 'Simpan link yang sering dibuka, lalu beri bintang untuk yang penting.', tombol('Tambah link', () => formulir(), { kelas: 'utama', gambar: 'plus' }))));
  const penting = tampil.filter((b) => b.penting), lain = tampil.filter((b) => !b.penting);
  const bagian = (judul, isi) => isi.length > 0 && [judul && h('h2', { class: 'judul-bagian' }, judul), h('section', { class: 'panel' }, isi.map(baris))];
  akar.replaceChildren(...[bagian('Penting', penting), bagian(penting.length ? 'Lainnya' : null, lain)].flat().filter(Boolean));
}
function formulir(b) {
  const f = (nama, lain) => h('input', { class: 'isian', value: b?.[nama] || '', ...lain });
  const url = f('url', { inputmode: 'url', autocapitalize: 'none', spellcheck: 'false', placeholder: 'https://…' }), judul = f('judul', { maxlength: 200, placeholder: 'Kosongkan untuk memakai nama situs' });
  const kat = f('kategori', { maxlength: 60, list: 'saran-kategori', placeholder: 'Klien, alat, referensi' }), tag = h('input', { class: 'isian', value: b?.tag.join(', ') || '', placeholder: 'Pisahkan dengan koma' });
  const ket = h('textarea', { class: 'isian', rows: 2, value: b?.keterangan || '', maxlength: 1000 }), penting = h('input', { type: 'checkbox', checked: b?.penting || false });
  if (!b && kategori) kat.value = kategori;
  modal({
    judul: b ? 'Ubah link' : 'Tambah link', isi: h('div', { class: 'formulir' }, kolom('Alamat link', url), kolom('Judul', judul), h('div', { class: 'dua' }, kolom('Kategori', kat), kolom('Tag', tag)),
      h('datalist', { id: 'saran-kategori' }, [...new Set(data.map((x) => x.kategori).filter(Boolean))].map((k) => h('option', { value: k }))), kolom('Keterangan', ket), h('label', { class: 'centang' }, penting, 'Link penting, tampilkan juga di dashboard')),
    simpan: async () => {
      const r = await kirim(b ? `/api/bookmark/${b.id}` : '/api/bookmark', { url: url.value, judul: judul.value, kategori: kat.value, tag: tag.value, keterangan: ket.value, penting: penting.checked }, b ? 'PUT' : 'POST');
      if (b) Object.assign(b, r); else data.unshift(r);
      gambar(); toast(b ? 'Link diperbarui.' : 'Link disimpan.');
    },
  });
}
function sorot() { const el = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); if (el) { el.classList.add('sorot'); el.scrollIntoView({ block: 'center' }); setTimeout(() => el.classList.remove('sorot'), 2500); } }
$('#tambah').addEventListener('click', () => formulir());
saring.addEventListener('input', gambar);
addEventListener('hashchange', sorot);
muat(akar, () => api('/api/bookmark'), (d) => { data = d; gambar(); sorot(); });
