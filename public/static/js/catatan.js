import { $, api, coba, cocok, h, ikon, kerangka, kirim, kosong, muat, pilihEmoji, relatif, toast, tombol, tombolIkon, yakin } from './inti.js';
import './kerangka.js';

const akar = $('#catatan');
let data = [], arsip = false, folder = null, aktif = null;
const saring = h('input', { class: 'isian', type: 'search', placeholder: 'Cari catatan', 'aria-label': 'Cari catatan', oninput: () => gambarDaftar() });
const rak = h('nav', { class: 'rak', 'aria-label': 'Folder' }), ul = h('ul'), kertas = h('section', { class: 'penyunting' });
akar.append(rak, h('div', { class: 'daftar-catatan' }, h('div', { class: 'alat' }, h('div', { class: 'saring' }, ikon('magnifying-glass'), saring), h('button', { type: 'button', class: 'tb utama', 'aria-label': 'Catatan baru', title: 'Catatan baru', onclick: () => baru() }, ikon('plus'))), ul), kertas);

// ---------------------------------------------------------------- simpan otomatis
let antre = {}, jam, berjalan = null, statusEl;
const status = (t) => { if (statusEl) statusEl.textContent = t; };
function ubah(nilai) {
  Object.assign(aktif, nilai); Object.assign(antre, nilai);
  status('Belum disimpan…'); clearTimeout(jam); jam = setTimeout(simpan, 700);
}
/** Kiriman berurutan: tidak ada dua simpan untuk catatan yang sama berjalan bersamaan. */
async function simpan() {
  clearTimeout(jam);
  if (berjalan) await berjalan;
  if (!aktif || !Object.keys(antre).length) return true;
  const c = aktif, isi = antre; antre = {}; status('Menyimpan…');
  berjalan = (async () => {
    try {
      const r = await kirim(`/api/catatan/${c.id}`, isi, 'PUT');
      if (r.diubah) c.diubah = r.diubah;
      if (c === aktif && !Object.keys(antre).length) status('Tersimpan');
      return true;
    } catch (e) {
      if (c === aktif) { antre = { ...isi, ...antre }; status('Gagal menyimpan'); clearTimeout(jam); jam = setTimeout(simpan, 5000); }
      toast(e.message, 'galat'); return false;
    }
  })();
  const ok = await berjalan; berjalan = null; gambarRak(); gambarDaftar(); return ok;
}
addEventListener('pagehide', () => { if (aktif && Object.keys(antre).length) fetch(`/api/catatan/${aktif.id}`, { method: 'PUT', keepalive: true, headers: { 'X-FYY': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(antre) }); });
addEventListener('beforeunload', (e) => { if (Object.keys(antre).length) e.preventDefault(); });

// ---------------------------------------------------------------- tampilan
function gambarRak() {
  const hitung = {};
  data.forEach((c) => { if (c.folder) hitung[c.folder] = (hitung[c.folder] || 0) + 1; });
  const butir = (gambar, teks, jumlah, tekan, aksi) => h('button', { type: 'button', 'aria-pressed': String(tekan), onclick: aksi }, ikon(gambar), h('span', { class: 'potong' }, teks), h('span', {}, jumlah));
  rak.replaceChildren(butir('note-sticky', 'Semua', arsip ? '' : data.length, !arsip && !folder, () => pindah(false, null)), butir('box-archive', 'Arsip', arsip ? data.length : '', arsip && !folder, () => pindah(true, null)));
  const nama = Object.keys(hitung).sort((a, b) => a.localeCompare(b, 'id'));
  if (nama.length) rak.append(h('h3', {}, 'Folder'), ...nama.map((n) => butir('folder', n, hitung[n], folder === n, () => { folder = n; gambarRak(); gambarDaftar(); })));
}
async function pindah(a, f) {
  if (!await simpan()) return;
  folder = f;
  if (a !== arsip) { arsip = a; tutup(); return ambil(); }
  gambarRak(); gambarDaftar();
}
function gambarDaftar() {
  const tampil = data.filter((c) => (!folder || c.folder === folder) && cocok(saring.value, c.judul, c.isi, c.tag.join(' '), c.folder))
    .sort((a, b) => b.pin - a.pin || new Date(b.diubah) - new Date(a.diubah));
  ul.replaceChildren(...(tampil.length ? tampil.map((c) => h('li', {}, h('button', { type: 'button', 'aria-current': String(c === aktif), onclick: () => buka(c) },
    h('div', { class: 'judul' }, h('span', { class: 'potong' }, c.judul || 'Tanpa judul'), c.pin && ikon('thumbtack')),
    h('div', { class: 'cuplikan' }, c.isi.slice(0, 160) || 'Belum ada isi'),
    h('div', { class: 'meta' }, h('span', {}, relatif(c.diubah)), c.tag.length > 0 && h('span', { class: 'potong' }, c.tag.map((t) => `#${t}`).join(' ')))))) : [
    saring.value ? kosong(null, 'Tidak ketemu', 'Coba kata lain.') : arsip ? kosong('📦', 'Arsip kosong') : kosong('📝', 'Belum ada catatan', null, tombol('Tulis catatan', () => baru()))]));
}
function tutup() { aktif = null; antre = {}; akar.classList.remove('menyunting'); gambarKosong(); }
function gambarKosong() { kertas.replaceChildren(h('div', { style: 'margin:auto' }, kosong('✍️', 'Pilih catatan', 'Atau buat yang baru. Setiap perubahan tersimpan otomatis.'))); }

async function buka(c) {
  if (c === aktif) return akar.classList.add('menyunting');
  if (!await simpan()) return;
  aktif = c; antre = {}; akar.classList.add('menyunting');
  history.replaceState(null, '', `#${c.id}`);
  const isi = h('textarea', { value: c.isi, placeholder: 'Tulis di sini…', 'aria-label': 'Isi catatan', oninput: () => ubah({ isi: isi.value }) });
  const judul = h('input', { class: 'judul-catatan', value: c.judul, placeholder: 'Judul', maxlength: 200, 'aria-label': 'Judul', oninput: () => ubah({ judul: judul.value }), onkeydown: (e) => { if (e.key === 'Enter') { e.preventDefault(); isi.focus(); } } });
  const saran = h('datalist', { id: 'saran-folder' }, [...new Set(data.map((x) => x.folder).filter(Boolean))].map((f) => h('option', { value: f })));
  const fold = h('input', { class: 'isian', value: c.folder, placeholder: 'Folder', maxlength: 60, list: 'saran-folder', 'aria-label': 'Folder', onchange: () => ubah({ folder: fold.value.trim() }) });
  const tag = h('input', { class: 'isian', value: c.tag.join(', '), placeholder: 'Tag, pisahkan koma', 'aria-label': 'Tag', onchange: () => ubah({ tag: [...new Set(tag.value.split(',').map((t) => t.trim().replace(/^#/, '')).filter(Boolean))] }) });
  const pin = tombolIkon('thumbtack', 'Sematkan', () => { ubah({ pin: !c.pin }); pin.classList.toggle('nyala', c.pin); }, c.pin ? 'nyala' : '');
  const emo = tombolIkon('face-smile', 'Sisipkan emoji', () => pilihEmoji(emo, (e) => { isi.setRangeText(e, isi.selectionStart, isi.selectionEnd, 'end'); isi.focus(); ubah({ isi: isi.value }); }));
  statusEl = h('span', { class: 'status', role: 'status' }, `Diubah ${relatif(c.diubah)}`);
  kertas.replaceChildren(h('div', { class: 'bilah' }, tombolIkon('arrow-left', 'Kembali ke daftar', async () => { if (await simpan()) { tutup(); gambarDaftar(); history.replaceState(null, '', '/catatan'); } }, 'kembali'), statusEl, emo, pin,
    tombolIkon(c.arsip ? 'box-open' : 'box-archive', c.arsip ? 'Kembalikan dari arsip' : 'Arsipkan', () => coba(async () => {
      if (!await simpan()) return; await kirim(`/api/catatan/${c.id}`, { arsip: !c.arsip }, 'PUT'); buang(c); toast(c.arsip ? 'Dikembalikan ke catatan.' : 'Dipindahkan ke arsip.');
    })), tombolIkon('trash', 'Hapus', async () => { if (await yakin('Hapus catatan ini?', 'Catatan akan hilang permanen. Kalau masih ragu, arsipkan saja.') && await coba(() => api(`/api/catatan/${c.id}`, { metode: 'DELETE' }))) { buang(c); toast('Catatan dihapus.'); } })),
  h('div', { class: 'kertas' }, judul, h('div', { class: 'label' }, h('span', { class: 'relatif' }, ikon('folder'), fold), h('span', { class: 'relatif' }, ikon('tag'), tag), saran), isi));
  gambarDaftar();
  if (!c.judul && !c.isi) judul.focus();
}
function buang(c) { data = data.filter((x) => x !== c); if (aktif === c) tutup(); gambarRak(); gambarDaftar(); }
async function baru() {
  if (!await simpan()) return;
  await coba(async () => {
    if (arsip) { arsip = false; folder = null; data = await api('/api/catatan'); }
    saring.value = '';
    const c = await kirim('/api/catatan', { folder: folder || '' });
    data.unshift(c); gambarRak(); await buka(c);
  });
}
const ambil = () => { ul.replaceChildren(kerangka(6)); return muat(ul, () => api(`/api/catatan${arsip ? '?arsip=1' : ''}`), async (d) => { data = d; gambarRak(); gambarDaftar(); await dariAlamat(); }); };
async function dariAlamat() {
  const id = location.hash.slice(1);
  if (id === 'baru') { history.replaceState(null, '', '/catatan'); return baru(); }
  let c = data.find((x) => x.id === id);
  if (!c && id && !arsip) {  // mungkin sudah diarsipkan
    const lain = await api('/api/catatan?arsip=1').catch(() => []);
    c = lain.find((x) => x.id === id);
    if (c && await simpan()) { arsip = true; folder = null; data = lain; gambarRak(); gambarDaftar(); }
  }
  if (c) await buka(c);
}
addEventListener('hashchange', dariAlamat);
gambarKosong(); gambarRak(); ambil();
