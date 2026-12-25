import { $, api, coba, cocok, h, hariIni, ikon, kirim, kolom, kosong, menu, modal, muat, pilih, toast, tombol, tombolIkon, yakin } from './inti.js';
import { usaha } from './kerangka.js';
import { mini } from './media.js';
import { alamat, isianSebut, tampilkan } from './sebut.js';
import { geser, kapan, pendek } from './tanggal.js';

const STATUS = { belum: 'Belum mulai', jalan: 'Dikerjakan', selesai: 'Selesai' };
const akar = $('#project'), saring = $('#saring');
let data = [], selesai = false, project = '', dari = '', daftarUsaha = [], usahaAktif = '';
const unik = (k) => [...new Set(data.map((t) => t[k]).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'id'));

async function setel(t, status) {
  const r = await coba(() => kirim(`/api/project/${t.id}`, { status }, 'PUT'));
  if (r) { Object.assign(t, r); gambar(); toast(status === 'selesai' ? 'Task selesai.' : `Status: ${STATUS[status].toLowerCase()}.`); }
}
function baris(t) {
  const beres = t.status === 'selesai', telat = !beres && t.tenggat && t.tenggat < hariIni();
  const lain = tombolIkon('ellipsis', `Menu ${t.nama}`, () => menu(lain, [
    ...Object.entries(STATUS).map(([k, n]) => ({ gambar: { belum: 'clock', jalan: 'play', selesai: 'circle-check' }[k], teks: n, pilih: t.status === k, aksi: () => t.status !== k && setel(t, k) })), '-',
    { gambar: 'pen', teks: 'Ubah', aksi: () => formulir(t) },
    { gambar: 'trash', teks: 'Hapus', bahaya: true, aksi: async () => { if (await yakin(`Hapus ${t.nama}?`, 'Aset dan catatan yang dirujuk tidak ikut terhapus.') && await coba(() => api(`/api/project/${t.id}`, { metode: 'DELETE' }))) { data = data.filter((x) => x !== t); gambar(); toast('Task dihapus.'); } } }]));
  const gambarMedia = t.rujukan.filter((r) => r.media);
  const waktu = t.mulai && t.tenggat && t.mulai !== t.tenggat ? `${pendek(t.mulai)} sampai ${pendek(t.tenggat)}` : t.tenggat ? kapan(t.tenggat) : t.mulai ? `Mulai ${pendek(t.mulai)}` : '';
  return h('article', { class: `task ${beres ? 'beres' : ''}`, id: t.id },
    h('button', { type: 'button', class: 'cek', 'aria-label': beres ? `Buka lagi ${t.nama}` : `Tandai selesai ${t.nama}`, 'aria-pressed': String(beres), onclick: () => setel(t, beres ? 'belum' : 'selesai') }, beres && ikon('check')),
    h('div', { class: 'isi-task' }, h('b', { class: 'nama-task' }, t.nama),
      h('div', { class: 'meta kecil' }, t.dari && h('span', {}, ikon('user'), t.dari), t.project && h('span', {}, ikon('folder'), t.project), t.usaha && h('span', {}, ikon('building'), t.usaha), waktu && h('span', { class: telat ? 'telat' : '' }, ikon('calendar-days'), waktu), t.status === 'jalan' && h('span', { class: 'lencana baik' }, 'Dikerjakan')),
      t.rincian && h('p', { class: 'rincian' }, tampilkan(t.rincian, t.rujukan)),
      gambarMedia.length > 0 && h('div', { class: 'aset' }, gambarMedia.map((r) => h('a', { href: alamat(r), title: r.media.nama, 'aria-label': `Buka ${r.media.nama}` }, h('img', { src: mini(r.media), alt: '', loading: 'lazy' }), r.media.jenis === 'video' && ikon('play'))))), lain);
}
function gambar() {
  $('#keadaan').replaceChildren(...[[false, 'Aktif'], [true, 'Selesai']].map(([v, n]) => h('button', { type: 'button', 'aria-pressed': String(v === selesai), onclick: () => { selesai = v; gambar(); } }, n)));
  const [p, d] = [unik('project'), unik('dari')];
  if (!p.includes(project)) project = ''; if (!d.includes(dari)) dari = '';
  $('#penyaring').replaceChildren(...[pilih({ 'aria-label': 'Usaha', onchange: (e) => { usahaAktif = e.target.value; gambar(); } }, [['', 'Semua usaha'], ...daftarUsaha.map((x) => [x.id, x.nama])], usahaAktif),
    p.length && pilih({ 'aria-label': 'Project', onchange: (e) => { project = e.target.value; gambar(); } }, [['', 'Semua project'], ...p.map((x) => [x, x])], project),
    d.length && pilih({ 'aria-label': 'Dari siapa', onchange: (e) => { dari = e.target.value; gambar(); } }, [['', 'Dari siapa saja'], ...d.map((x) => [x, x])], dari)].filter(Boolean));
  const tampil = data.filter((t) => (t.status === 'selesai') === selesai && (!usahaAktif || t.usaha_id === usahaAktif) && (!project || t.project === project) && (!dari || t.dari === dari) && cocok(saring.value, t.nama, t.dari, t.project, t.rincian));
  if (!tampil.length) return akar.replaceChildren(h('section', { class: 'panel' }, !data.length ? kosong('🎬', 'Belum ada task', 'Catat pekerjaan, siapa yang memintanya, dan tenggatnya. Ketik @ di rincian untuk merujuk foto, video, atau catatan.', tombol('Tambah task', () => formulir(), { kelas: 'utama', gambar: 'plus' }))
    : saring.value || project || dari || usahaAktif ? kosong(null, 'Tidak ada yang cocok', 'Ubah saringan untuk melihat task lain.') : selesai ? kosong(null, 'Belum ada task yang selesai') : kosong('✅', 'Semua task sudah selesai', null, tombol('Tambah task', () => formulir(), { gambar: 'plus' }))));
  const kini = hariIni(), pekan = geser(kini, 7), urutan = (a, b) => (a.tenggat || '9').localeCompare(b.tenggat || '9') || a.nama.localeCompare(b.nama, 'id');
  const bagian = selesai ? [['', tampil.sort((a, b) => new Date(b.diubah) - new Date(a.diubah))]] : [
    ['Terlambat', tampil.filter((t) => t.tenggat && t.tenggat < kini)], ['Hari ini', tampil.filter((t) => t.tenggat === kini)], ['Tujuh hari ke depan', tampil.filter((t) => t.tenggat > kini && t.tenggat <= pekan)],
    ['Nanti', tampil.filter((t) => t.tenggat > pekan)], ['Tanpa tenggat', tampil.filter((t) => !t.tenggat)]].map(([n, isi]) => [n, isi.sort(urutan)]);
  akar.replaceChildren(...bagian.filter(([, isi]) => isi.length).flatMap(([n, isi]) => [n && h('h2', { class: `judul-bagian ${n === 'Terlambat' ? 'telat' : ''}` }, `${n} `, h('span', { class: 'redup' }, isi.length)), h('section', { class: 'panel' }, isi.map(baris))].filter(Boolean)));
}
function formulir(t) {
  const f = (nama, lain) => h('input', { class: 'isian', value: t?.[nama] || '', ...lain }), saran = (id, k) => h('datalist', { id }, unik(k).map((x) => h('option', { value: x })));
  const nama = f('nama', { maxlength: 200, placeholder: 'Edit video iklan 30 detik', autofocus: true }), siapa = f('dari', { maxlength: 100, placeholder: 'Nama klien atau tim', list: 'saran-dari' }), proj = f('project', { maxlength: 100, placeholder: 'Tanpa project', list: 'saran-project' });
  const mulai = f('mulai', { type: 'date' }), tenggat = f('tenggat', { type: 'date' }), status = pilih({}, Object.entries(STATUS), t?.status || 'belum');
  const rinci = isianSebut({ nilai: t?.rincian, rujukan: t?.rujukan, placeholder: 'Ketik @ untuk merujuk foto, video, atau catatan', 'aria-label': 'Rincian' });
  const pilihUsaha = pilih({ 'aria-label': 'Usaha' }, [['', 'Tanpa usaha'], ...daftarUsaha.map((x) => [x.id, x.nama])], t?.usaha_id || usahaAktif);
  if (!t) { proj.value = project; siapa.value = dari; }
  modal({
    judul: t ? 'Ubah task' : 'Tambah task', lebar: 600, isi: h('div', { class: 'formulir' }, kolom('Nama task', nama), h('div', { class: 'dua' }, kolom('Dari siapa', siapa), kolom('Project', proj)), saran('saran-dari', 'dari'), saran('saran-project', 'project'),
      h('div', { class: 'tiga sama' }, kolom('Status', status), kolom('Mulai', mulai), kolom('Tenggat', tenggat)), kolom('Usaha', pilihUsaha), h('div', { class: 'kolom' }, h('span', {}, 'Rincian'), rinci.el)),
    simpan: async () => {
      const r = await kirim(t ? `/api/project/${t.id}` : '/api/project', { nama: nama.value, dari: siapa.value, project: proj.value, status: status.value, mulai: mulai.value, tenggat: tenggat.value, usaha_id: pilihUsaha.value, ...rinci.baca() }, t ? 'PUT' : 'POST');
      if (t) Object.assign(t, r); else data.unshift(r);
      gambar(); toast(t ? 'Task diperbarui.' : 'Task ditambahkan.');
    },
  });
}
function sorot() {
  const t = data.find((x) => x.id === location.hash.slice(1)); if (!t) return;
  if ((t.status === 'selesai') !== selesai) { selesai = !selesai; gambar(); }
  const el = document.getElementById(t.id); if (!el) return;
  el.classList.add('sorot'); el.scrollIntoView({ block: 'center' }); setTimeout(() => el.classList.remove('sorot'), 2500);
}
$('#tambah').addEventListener('click', () => formulir());
saring.addEventListener('input', gambar);
addEventListener('hashchange', sorot);
Promise.all([api('/api/project'), usaha]).then(([d, u]) => {
  data = d; daftarUsaha = u.daftar; usahaAktif = u.aktif; gambar(); sorot();
});
