import { $, api, coba, h, hariIni, ikon, kirim, kolom, kosong, menu, modal, pilih, toast, tombol, tombolIkon, yakin } from './inti.js';
import './kerangka.js';
import { geser, hariKe, lengkap, pendek, selisih, tulis } from './tanggal.js';

const WARNA = { pinus: 'Hijau', laut: 'Biru', bata: 'Merah', kunyit: 'Kuning', plum: 'Ungu', batu: 'Abu-abu' };
const ULANG = { '': 'Tidak berulang', harian: 'Setiap hari', mingguan: 'Setiap minggu', bulanan: 'Setiap bulan', tahunan: 'Setiap tahun' };
const LAJUR = 3;
const akar = $('#kalender'), tanya = new URLSearchParams(location.search);
const hari = /^\d{4}-\d{2}-\d{2}$/.test(tanya.get('tanggal')) ? tanya.get('tanggal') : hariIni();
let bulan = hari.slice(0, 7), dipilih = hari, mode = 'bulan', butir = [], urut = 0;

const awalBulan = () => `${bulan}-01`;
const akhirBulan = () => geser(geser(awalBulan(), 31).slice(0, 7) + '-01', -1);
const rentang = () => { const a = geser(awalBulan(), -hariKe(awalBulan())), z = akhirBulan(); return [a, geser(z, 6 - hariKe(z))]; };
const pada = (t) => butir.filter((b) => b.mulai <= t && b.selesai >= t);
const jam = (e) => e.jam_mulai ? e.jam_mulai.replace(':', '.') + (e.jam_selesai ? `–${e.jam_selesai.replace(':', '.')}` : '') : '';

// ---------------------------------------------------------------- tampilan
function barisButir(b) {
  const e = b.acara;
  return e ? h('button', { type: 'button', class: `butir w-${e.warna}`, onclick: () => rincian(b) }, h('b', {}, e.judul),
    h('span', { class: 'redup kecil' }, [jam(e) || 'Sepanjang hari', b.mulai !== b.selesai && `${pendek(b.mulai)} sampai ${pendek(b.selesai)}`, e.tempat].filter(Boolean).join(', '), e.ulang && [' ', ikon('repeat')]))
    : h('a', { class: `butir tugas ${b.tugas.status === 'selesai' ? 'beres' : ''}`, href: `/project#${b.tugas.id}` }, h('b', {}, b.tugas.nama), h('span', { class: 'redup kecil' }, ikon('list-check'), ` Tenggat task${b.tugas.project ? `, ${b.tugas.project}` : ''}`));
}
function daftarHari() {
  const isi = pada(dipilih);
  return h('aside', { class: 'panel hari-pilihan' }, h('header', {}, h('h2', {}, lengkap(dipilih)), tombolIkon('plus', 'Tambah acara di tanggal ini', () => formulir())),
    isi.length ? h('div', { class: 'daftar-butir' }, isi.map(barisButir)) : h('p', { class: 'redup hampa' }, 'Tidak ada acara.'));
}
/** Satu minggu: acara yang lebih dari sehari jadi pita, dan setiap acara mendapat lajur yang tidak bertabrakan. */
function minggu(awal) {
  const tgl = Array.from({ length: 7 }, (_, i) => geser(awal, i)), isi = [], lajur = [], sisa = Array(7).fill(0);
  const mingguIni = butir.filter((b) => b.mulai <= tgl[6] && b.selesai >= awal)
    .sort((a, b) => a.mulai.localeCompare(b.mulai) || selisih(b.mulai, b.selesai) - selisih(a.mulai, a.selesai) || a.jam.localeCompare(b.jam));
  for (const b of mingguIni) {
    const a = Math.max(0, selisih(awal, b.mulai)), z = Math.min(6, selisih(awal, b.selesai));
    let n = 0; while (lajur[n]?.slice(a, z + 1).some(Boolean)) n++;
    (lajur[n] ??= Array(7).fill(false)).fill(true, a, z + 1);
    if (n >= LAJUR) { for (let i = a; i <= z; i++) sisa[i]++; continue; }
    const e = b.acara, pita = e && (!e.jam_mulai || b.mulai !== b.selesai), beres = b.tugas?.status === 'selesai';
    isi.push(h(e ? 'button' : 'a', { type: e && 'button', href: e ? null : `/project#${b.tugas.id}`, class: `acara ${e ? `w-${e.warna}` : 'tugas'} ${pita ? 'pita' : ''} ${beres ? 'beres' : ''} ${b.mulai < awal ? 'sambung' : ''} ${b.selesai > tgl[6] ? 'lanjut' : ''}`, style: `grid-column:${a + 1}/${z + 2};grid-row:${n + 2}`,
      title: e ? `${e.judul}${jam(e) ? `, ${jam(e)}` : ''}` : `Tenggat: ${b.tugas.nama}`, onclick: e && (() => rincian(b)) }, !e && ikon('list-check'), e?.jam_mulai && b.mulai === b.selesai && h('small', {}, e.jam_mulai.replace(':', '.')), h('span', { class: 'potong' }, e ? e.judul : b.tugas.nama)));
  }
  return h('div', { class: 'minggu' }, tgl.map((t, i) => {
    const ada = pada(t);
    return h('button', { type: 'button', class: `sel ${t.slice(0, 7) !== bulan ? 'luar' : ''} ${t === hariIni() ? 'kini' : ''} ${i === 0 ? 'ahad' : ''}`, style: `grid-column:${i + 1}`, 'aria-pressed': String(t === dipilih),
      'aria-label': `${lengkap(t)}, ${ada.length ? `${ada.length} acara` : 'kosong'}`, onclick: () => pilihHari(t), ondblclick: () => formulir() }, h('span', { class: 'angka-hari' }, Number(t.slice(8))),
    h('span', { class: 'titik-titik' }, ada.slice(0, 3).map((b) => h('i', { class: b.acara ? `w-${b.acara.warna}` : 'tugas' }))));
  }), isi, sisa.map((n, i) => n > 0 && h('button', { type: 'button', class: 'sisa', style: `grid-column:${i + 1}`, onclick: () => { pilihHari(tgl[i]); $('.hari-pilihan')?.scrollIntoView({ block: 'nearest' }); } }, `+${n} lagi`)));
}
function pilihHari(t) {
  dipilih = t;
  if (t.slice(0, 7) !== bulan) { bulan = t.slice(0, 7); return ambil(); }
  gambar();
}
function gambar() {
  $('#bulan').textContent = tulis(awalBulan(), { month: 'long', year: 'numeric' });
  $('#mode').replaceChildren(...[['bulan', 'Bulan'], ['agenda', 'Agenda']].map(([v, t]) => h('button', { type: 'button', 'aria-pressed': String(v === mode), onclick: () => { mode = v; gambar(); } }, t)));
  if (mode === 'agenda') {
    const tgl = Array.from({ length: Number(akhirBulan().slice(8)) }, (_, i) => geser(awalBulan(), i)).filter((t) => pada(t).length);
    return akar.replaceChildren(h('section', { class: 'panel' }, tgl.length ? tgl.map((t) => h('div', { class: `hari-agenda ${t === hariIni() ? 'kini' : ''}` }, h('h3', {}, h('b', {}, Number(t.slice(8))), tulis(t, { weekday: 'long' })), h('div', { class: 'daftar-butir' }, pada(t).map(barisButir))))
      : kosong('📅', 'Bulan ini masih kosong', 'Tandai tanggal penting, rapat, atau hari syuting.', tombol('Tambah acara', () => formulir(), { kelas: 'utama', gambar: 'plus' }))));
  }
  const [a, z] = rentang();
  akar.replaceChildren(h('div', { class: 'kalender' }, h('section', { class: 'panel kisi-bulan' }, h('div', { class: 'nama-hari' }, ['Min', 'Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab'].map((n, i) => h('span', { class: i ? '' : 'ahad' }, n))),
    Array.from({ length: (selisih(a, z) + 1) / 7 }, (_, i) => minggu(geser(a, i * 7)))), daftarHari()));
}
async function ambil() {
  const [dari, sampai] = rentang(), ini = ++urut;
  butir = []; gambar();
  const d = await coba(() => api(`/api/kalender?dari=${dari}&sampai=${sampai}`));
  if (!d || ini !== urut) return;
  butir = [...d.acara.map((e) => ({ acara: e, mulai: e.tanggal, selesai: e.akhir, jam: e.jam_mulai })), ...d.tugas.map((t) => ({ tugas: t, mulai: t.tenggat, selesai: t.tenggat, jam: '~' }))];
  gambar();
}
const pindah = (n) => { bulan = (n > 0 ? geser(akhirBulan(), 1) : geser(awalBulan(), -1)).slice(0, 7); dipilih = bulan === hariIni().slice(0, 7) ? hariIni() : awalBulan(); ambil(); };

// ---------------------------------------------------------------- rincian & formulir
function rincian(b) {
  const e = b.acara, satuHari = b.mulai === b.selesai;
  const hapus = async (tanggal) => {
    if (!await yakin(tanggal ? `Hapus ${e.judul} di ${pendek(tanggal)}?` : `Hapus ${e.judul}?`, tanggal ? 'Ulangan di tanggal lain tetap ada.' : e.ulang ? 'Semua ulangannya ikut terhapus.' : 'Acara ini akan hilang permanen.')) return;
    if (await coba(() => api(`/api/kalender/${e.id}${tanggal ? `?tanggal=${tanggal}` : ''}`, { metode: 'DELETE' }))) { m.tutup(); toast('Acara dihapus.'); ambil(); }
  };
  const tbHapus = tombol('Hapus', () => e.ulang ? menu(tbHapus, [{ gambar: 'calendar-days', teks: `Hanya ${pendek(b.mulai)}`, aksi: () => hapus(b.mulai) }, { gambar: 'trash', teks: 'Semua ulangan', bahaya: true, aksi: () => hapus() }]) : hapus(), { gambar: 'trash' });
  const baris = (gambar, teks) => teks && h('p', {}, ikon(gambar), h('span', {}, teks));
  const m = modal({ judul: e.judul, lebar: 460, isi: [h('div', { class: `rincian-acara w-${e.warna}` },
    baris('clock', `${lengkap(b.mulai)}${satuHari ? (jam(e) ? `, ${jam(e)}` : '') : `${e.jam_mulai ? ` ${e.jam_mulai.replace(':', '.')}` : ''} sampai ${lengkap(b.selesai)}${e.jam_selesai ? ` ${e.jam_selesai.replace(':', '.')}` : ''}`}`),
    baris('repeat', e.ulang && `${ULANG[e.ulang]}${e.sampai_ulang ? ` sampai ${pendek(e.sampai_ulang)}` : ''}`), baris('location-dot', e.tempat), baris('align-left', e.keterangan)),
  h('div', { class: 'aksi-acara' }, tbHapus, tombol('Ubah', () => { m.tutup(); formulir(e); }, { kelas: 'utama', gambar: 'pen' }))] });
}
function formulir(e) {
  const f = (a) => h('input', { class: 'isian', ...a });
  const judul = f({ value: e?.judul || '', maxlength: 200, placeholder: 'Rapat dengan klien', autofocus: true });
  const mulai = f({ type: 'date', value: e?.mulai || dipilih }), selesai = f({ type: 'date', value: e?.selesai || dipilih });
  const jamMulai = f({ type: 'time', value: e?.jam_mulai || '09:00' }), jamSelesai = f({ type: 'time', value: e ? e.jam_selesai : '10:00' });
  const penuh = h('input', { type: 'checkbox', checked: !e?.jam_mulai }), kJam = [kolom('Jam mulai', jamMulai), kolom('Jam selesai', jamSelesai)];
  let warna = e?.warna || 'pinus', lama = mulai.value;
  const palet = h('div', { class: 'palet', role: 'group', 'aria-label': 'Warna' });
  const gambarPalet = () => palet.replaceChildren(...Object.entries(WARNA).map(([k, n]) => h('button', { type: 'button', class: `w-${k}`, 'aria-label': n, title: n, 'aria-pressed': String(k === warna), onclick: () => { warna = k; gambarPalet(); } }, k === warna && ikon('check'))));
  gambarPalet();
  const ulang = pilih({}, Object.entries(ULANG), e?.ulang || ''), sampai = f({ type: 'date', value: e?.sampai_ulang || '' }), kSampai = kolom('Berulang sampai', sampai, 'Kosongkan kalau tanpa batas.');
  const tempat = f({ value: e?.tempat || '', maxlength: 300 }), ket = h('textarea', { class: 'isian', rows: 3, value: e?.keterangan || '', maxlength: 5000 });
  const atur = () => { kJam.forEach((k) => { k.hidden = penuh.checked; }); kSampai.hidden = !ulang.value; };
  penuh.addEventListener('change', atur); ulang.addEventListener('change', atur); atur();
  // Lama acara dipertahankan saat tanggal mulainya digeser.
  mulai.addEventListener('change', () => { if (mulai.value && selesai.value && lama) selesai.value = geser(mulai.value, Math.max(0, selisih(lama, selesai.value))); lama = mulai.value || lama; });
  modal({
    judul: e ? 'Ubah acara' : 'Tambah acara', isi: h('div', { class: 'formulir' }, e?.ulang && h('p', { class: 'redup kecil' }, 'Perubahan berlaku untuk semua ulangannya.'), kolom('Judul', judul), palet,
      h('div', { class: 'dua rapat' }, kolom('Mulai', mulai), kolom('Selesai', selesai), kJam), h('label', { class: 'centang' }, penuh, 'Sepanjang hari'),
      h('div', { class: 'dua' }, kolom('Ulangi', ulang), kSampai), kolom('Tempat', tempat), kolom('Keterangan', ket)),
    simpan: async () => {
      const isi = { judul: judul.value, mulai: mulai.value, selesai: selesai.value, jam_mulai: penuh.checked ? '' : jamMulai.value, jam_selesai: penuh.checked ? '' : jamSelesai.value, warna, ulang: ulang.value, sampai_ulang: sampai.value, tempat: tempat.value, keterangan: ket.value };
      await kirim(e ? `/api/kalender/${e.id}` : '/api/kalender', isi, e ? 'PUT' : 'POST');
      if (!e?.ulang) { dipilih = isi.mulai; bulan = dipilih.slice(0, 7); }
      toast(e ? 'Acara diperbarui.' : 'Acara ditambahkan.'); ambil();
    },
  });
}

$('#tambah').addEventListener('click', () => formulir());
$('#kini').addEventListener('click', () => { dipilih = hariIni(); bulan = dipilih.slice(0, 7); ambil(); });
$('#mundur').addEventListener('click', () => pindah(-1));
$('#maju').addEventListener('click', () => pindah(1));
async function dariAlamat() {
  const id = location.hash.slice(1);
  if (id) history.replaceState(null, '', '/kalender');
  if (id === 'baru') return formulir();
  const b = id && butir.find((x) => x.acara?.id === id && x.mulai <= dipilih && x.selesai >= dipilih);
  if (b) rincian(b);
}
ambil().then(dariAlamat);
