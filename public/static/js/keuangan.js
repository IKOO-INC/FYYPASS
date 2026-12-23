import { $, Galat, api, coba, cocok, h, hariIni, ikon, isianUang, kirim, kolom, kosong, menu, modal, muat, nilaiUang, pilih, rupiah, tanggal, toast, tombol, tombolIkon, tunda, yakin } from './inti.js';
import { formUsaha, usaha } from './kerangka.js';

const akar = $('#keuangan'), tab = akar.dataset.tab, aksi = $('#aksi'), tanya = new URLSearchParams(location.search);
const JENIS = { umum: 'Umum', penyesuaian: 'Penyesuaian', penutup: 'Penutup' };
const KELOMPOK = {
  aset: ['Aset', 'debit', { lancar: 'Aset Lancar', tetap: 'Aset Tetap' }], kewajiban: ['Kewajiban', 'kredit', { pendek: 'Kewajiban Jangka Pendek', panjang: 'Kewajiban Jangka Panjang' }],
  modal: ['Modal', 'kredit', { ekuitas: 'Ekuitas' }], pendapatan: ['Pendapatan', 'kredit', { usaha: 'Pendapatan Usaha', lain: 'Pendapatan Lain-lain' }],
  beban: ['Beban', 'debit', { pokok: 'Beban Pokok', operasional: 'Beban Operasional', lain: 'Beban Lain-lain' }],
};
const PERAN = { '': 'Tidak ada', modal: 'Modal pemilik', prive: 'Prive', ikhtisar: 'Ikhtisar laba rugi' };
let u, akar_api, akun = [], preset = [];
const isi = h('div');

// ---------------------------------------------------------------- periode
const akhirBulan = (t, b) => new Date(Date.UTC(t, b, 0)).toISOString().slice(0, 10);
const dua = (n) => String(n).padStart(2, '0');
function rentang(nama) {
  const [t, b] = hariIni().split('-').map(Number);
  if (nama === 'bulan') return [`${t}-${dua(b)}-01`, akhirBulan(t, b)];
  if (nama === 'lalu') { const [tt, bb] = b === 1 ? [t - 1, 12] : [t, b - 1]; return [`${tt}-${dua(bb)}-01`, akhirBulan(tt, bb)]; }
  if (nama === 'tahun') return [`${t}-01-01`, `${t}-12-31`];
  if (nama === 'tahun-lalu') return [`${t - 1}-01-01`, `${t - 1}-12-31`];
  return ['', ''];
}
let periode;
try { periode = JSON.parse(sessionStorage.periode); } catch { periode = { nama: tab === 'jurnal' ? 'semua' : 'tahun' }; }
if (periode.nama !== 'pilih') [periode.dari, periode.sampai] = rentang(periode.nama);
function pilihPeriode(ubah) {
  const dari = h('input', { type: 'date', class: 'isian', value: periode.dari, 'aria-label': 'Dari tanggal' }), sampai = h('input', { type: 'date', class: 'isian', value: periode.sampai, 'aria-label': 'Sampai tanggal' });
  const simpan = () => { sessionStorage.periode = JSON.stringify(periode); ubah(); };
  const sel = pilih({ 'aria-label': 'Periode' }, [['bulan', 'Bulan ini'], ['lalu', 'Bulan lalu'], ['tahun', 'Tahun ini'], ['tahun-lalu', 'Tahun lalu'], ['semua', 'Semua waktu'], ['pilih', 'Pilih tanggal']], periode.nama);
  const atur = () => { dari.hidden = sampai.hidden = periode.nama !== 'pilih'; };
  sel.addEventListener('change', () => {
    periode.nama = sel.value;
    if (sel.value !== 'pilih') { [periode.dari, periode.sampai] = rentang(sel.value); dari.value = periode.dari; sampai.value = periode.sampai; }
    atur(); simpan();
  });
  const manual = tunda(() => { periode.dari = dari.value; periode.sampai = sampai.value; simpan(); }, 400);
  dari.addEventListener('change', manual); sampai.addEventListener('change', manual); atur();
  return h('div', { class: 'periode' }, sel, dari, sampai);
}
const query = (lain = {}) => new URLSearchParams(Object.entries({ dari: periode.dari, sampai: periode.sampai, ...lain }).filter(([, v]) => v)).toString();

// ---------------------------------------------------------------- tabel laporan
function tabel(t, penuh, mutasi) {
  const adaGrup = t.kolom.some((k) => k.grup), uang = (n) => rupiah(n, !penuh), kepala = h('thead');
  if (adaGrup) {
    const tr = h('tr');
    for (let i = 0; i < t.kolom.length;) { let n = 1; while (t.kolom[i].grup && t.kolom[i + n]?.grup === t.kolom[i].grup) n++; tr.append(h('th', { colspan: n, class: t.kolom[i].grup ? 'grup' : '' }, t.kolom[i].grup || '')); i += n; }
    kepala.append(tr);
  }
  if (t.kolom.some((k) => k.label)) kepala.append(h('tr', {}, t.kolom.map((k) => h('th', { class: k.jenis !== 'teks' ? 'uang' : '', scope: 'col' }, k.label))));
  return h('div', { class: 'bungkus', tabindex: '0' }, h('table', { class: penuh ? 'lajur' : mutasi ? 'mutasi' : '' }, kepala, h('tbody', {}, t.baris.map((b) => h('tr', { class: b.gaya || null }, b.sel.map((s, i) => {
    const adaUang = t.kolom[i].jenis !== 'teks';
    return h('td', { class: adaUang ? `uang ${typeof s === 'number' && s < 0 ? 'minus' : ''}` : '' }, adaUang && typeof s === 'number' ? uang(s) : s ?? '');
  }))))));
}
let urut = 0;
/** Muat satu laporan ke `isi`, lengkap dengan tombol cetak dan ekspor. */
function laporan(nama, lain = {}) {
  const q = query(lain), ini = ++urut;
  aksi.replaceChildren(tombol('Cetak', () => window.print(), { gambar: 'print' }), ekspor('PDF', 'file-pdf', `${akar_api}/ekspor/${nama}.pdf?${q}`), ekspor('CSV', 'file-csv', `${akar_api}/ekspor/${nama}.csv?${q}`));
  return muat(isi, () => api(`${akar_api}/laporan/${nama}?${q}`), (t) => {
    if (ini !== urut) return;
    const lebar = nama === 'kertas-kerja', luas = lebar || t.kolom.length > 4;
    const ada = t.baris.some((b) => b.sel.some((s) => typeof s === 'number' && s));
    isi.append(h('section', { class: `panel laporan ${luas ? 'lebar' : ''}` }, h('header', {}, h('p', { class: 'redup kecil' }, t.usaha), h('h2', {}, t.judul), h('p', { class: 'redup' }, t.periode)),
      ada ? tabel(t, lebar, luas && !lebar) : kosong(null, 'Belum ada angka di periode ini', 'Catat jurnal dulu, atau pilih periode lain.'),
      ada && (t.seimbang != null || t.catatan?.length) && h('footer', {}, t.seimbang != null && h('span', { class: `lencana ${t.seimbang ? 'baik' : 'buruk'}` }, ikon(t.seimbang ? 'check' : 'triangle-exclamation'), t.seimbang ? 'Seimbang' : 'Belum seimbang'), h('span', {}, (t.catatan || []).join(' ')))));
  });
}
const ekspor = (teks, gambar, url) => h('a', { class: 'tb', href: url, onclick: (e) => { e.preventDefault(); unduh(url, e.currentTarget); } }, ikon(gambar), teks);
async function unduh(url, tb) {
  await coba(async () => {
    const r = await fetch(url);
    if (!r.ok) throw new Galat((await r.json().catch(() => ({}))).error || 'Ekspor gagal. Coba lagi.');
    const nama = /filename="([^"]+)"/.exec(r.headers.get('Content-Disposition'))?.[1] || 'laporan', a = h('a', { href: URL.createObjectURL(await r.blob()), download: nama });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }, tb);
}
const segmen = (daftar, nilai, ubah) => { const el = h('div', { class: 'pilihan', style: 'flex:none' }); const g = () => el.replaceChildren(...daftar.map(([v, t]) => h('button', { type: 'button', 'aria-pressed': String(v === nilai), onclick: () => { nilai = v; g(); ubah(v); } }, t))); g(); return h('div', { class: 'gulir' }, el); };
const pilihAkun = (atribut, nilai, kosongkan) => h('select', { class: 'isian', ...atribut }, kosongkan && h('option', { value: '' }, 'Pilih akun'),
  Object.entries(KELOMPOK).map(([k, [n]]) => { const a = akun.filter((x) => x.kelompok === k); return a.length > 0 && h('optgroup', { label: n }, a.map((x) => h('option', { value: x.id, selected: x.id === nilai }, `${x.kode} ${x.nama}`))); }));

// ---------------------------------------------------------------- jurnal
function halamanJurnal() {
  let data = [], jenis = '', sasaran = location.hash.slice(1);
  if (sasaran) periode = { nama: 'semua', dari: '', sampai: '' };
  const cari = h('input', { class: 'isian', type: 'search', placeholder: 'Saring keterangan atau no. bukti', 'aria-label': 'Saring jurnal', oninput: () => gambar() });
  const wadah = h('section', { class: 'panel' }), nama = (id) => { const a = akun.find((x) => x.id === id); return a ? `${a.kode} ${a.nama}` : 'Akun tidak ditemukan'; };
  aksi.replaceChildren(tombol('Tutup buku', () => tutupBuku(ambil), { gambar: 'lock' }), tombol('Catat jurnal', () => pilihPreset(ambil), { kelas: 'utama', gambar: 'plus' }));
  akar.replaceChildren(h('div', { class: 'alat' }, h('div', { class: 'saring' }, ikon('magnifying-glass'), cari), pilih({ 'aria-label': 'Jenis jurnal', onchange: (e) => { jenis = e.target.value; ambil(); } }, [['', 'Semua jenis'], ...Object.entries(JENIS)], ''), pilihPeriode(() => ambil())), wadah);
  function gambar() {
    const tampil = data.filter((j) => cocok(cari.value, j.keterangan, j.nomor));
    if (!tampil.length) return wadah.replaceChildren(data.length || jenis || periode.dari ? kosong(null, 'Tidak ada jurnal yang cocok', 'Ubah saringan atau periodenya.') : kosong('🧾', 'Belum ada jurnal', `Catat transaksi pertama ${u.nama}, misalnya setoran modal ke kas.`, tombol('Catat jurnal', () => pilihPreset(ambil), { kelas: 'utama', gambar: 'plus' })));
    wadah.replaceChildren(...tampil.map((j) => {
      const lain = tombolIkon('ellipsis', `Menu ${j.nomor}`, () => menu(lain, [
        { gambar: 'pen', teks: 'Ubah', aksi: () => formJurnal(j, ambil) }, { gambar: 'copy', teks: 'Duplikat', aksi: () => formJurnal({ ...j, id: null, nomor: '', tanggal: hariIni() }, ambil) }, '-',
        { gambar: 'trash', teks: 'Hapus', bahaya: true, aksi: async () => { if (await yakin(`Hapus ${j.nomor}?`, 'Laporan akan langsung berubah tanpa jurnal ini.') && await coba(() => api(`${akar_api}/jurnal/${j.id}`, { metode: 'DELETE' }))) { toast('Jurnal dihapus.'); ambil(); } } }]));
      return h('article', { class: `jurnal ${j.id === sasaran ? 'sorot' : ''}`, id: j.id }, h('header', {}, h('div', { class: 'nama' }, h('b', {}, j.keterangan), h('div', { class: 'redup kecil meta' }, `${tanggal(j.tanggal)}, ${j.nomor}`, j.jenis !== 'umum' && h('span', { class: 'lencana' }, JENIS[j.jenis]))), lain),
        h('div', { class: 'entri' }, j.baris.flatMap((b) => [h('span', { class: b.kredit ? 'kr' : '' }, nama(b.akun_id)), h('span', { class: `uang ${b.debit ? '' : 'nol'}` }, b.debit ? rupiah(b.debit) : ''), h('span', { class: `uang ${b.kredit ? '' : 'nol'}` }, b.kredit ? rupiah(b.kredit) : ''), h('span', { class: 'nol' })])));
    }));
  }
  const ambil = () => muat(wadah, () => api(`${akar_api}/jurnal?${query({ jenis })}`), (d) => { data = d; gambar(); if (sasaran) { document.getElementById(sasaran)?.scrollIntoView({ block: 'center' }); setTimeout(() => $('.jurnal.sorot')?.classList.remove('sorot'), 2500); sasaran = ''; } });
  addEventListener('hashchange', () => { sasaran = location.hash.slice(1); ambil(); });
  ambil();
}

/** Langkah pertama mencatat: pilih jenis transaksinya. Akun debit dan kredit sudah ditentukan preset. */
function pilihPreset(selesai) {
  if (!preset.length) return formJurnal(null, selesai);
  const tetikus = matchMedia('(hover: hover)').matches;  // di layar sentuh, jangan langsung memunculkan papan ketik
  const cari = h('input', { class: 'isian', type: 'search', placeholder: 'Cari jenis transaksi', 'aria-label': 'Cari jenis transaksi', autocomplete: 'off', autofocus: tetikus });
  const hasil = h('div', { class: 'preset' });
  const buka = (aksi) => { m.tutup(); aksi(); };
  const gambar = () => {
    const kelompok = new Map();
    for (const p of preset) if (cocok(cari.value, p.nama, p.grup)) kelompok.set(p.grup, [...(kelompok.get(p.grup) || []), p]);
    hasil.replaceChildren(...[...kelompok].map(([g, isi_]) => h('section', {}, h('h3', {}, g), h('div', { class: 'daftar' }, isi_.map((p) => h('button', { type: 'button', onclick: () => buka(() => formPreset(p, selesai)) }, p.nama))))));
    if (!kelompok.size) hasil.append(h('p', { class: 'redup' }, 'Tidak ada jenis transaksi yang cocok. Pakai jurnal manual untuk menentukan akunnya sendiri.'));
  };
  cari.addEventListener('input', gambar);
  cari.addEventListener('keydown', (e) => { if (e.key === 'Enter' && cari.value.trim()) { e.preventDefault(); hasil.querySelector('button')?.click(); } });
  gambar();
  const m = modal({ judul: 'Catat jurnal', lebar: 680, isi: [h('div', { class: 'alat cari-preset', tabindex: '-1', autofocus: !tetikus }, h('div', { class: 'saring' }, ikon('magnifying-glass'), cari), tombol('Jurnal manual', () => buka(() => formJurnal(null, selesai)), { gambar: 'pen' })), hasil] });
}

/** Satu nominal, debit dan kredit terisi sendiri. */
function formPreset(p, selesai) {
  const LABEL = { kas: ['Masuk ke', 'Dibayar dari'], beban: ['Jenis beban', 'Jenis beban'], pendapatan: ['Jenis pendapatan', 'Jenis pendapatan'] };
  if (p.id === 'pindah-kas') LABEL.kas = ['Ke', 'Dari'];
  const nama = (id) => { const a = akun.find((x) => x.id === id); return a ? `${a.kode} ${a.nama}` : ''; };
  const nominal = isianUang({ autofocus: true, required: true }), hpp = p.hpp && isianUang({ placeholder: 'Boleh dikosongkan' });
  const tgl = h('input', { type: 'date', class: 'isian', value: hariIni() }), ket = h('input', { class: 'isian', value: p.nama, maxlength: 300 });
  nominal.classList.add('nominal');
  const akunnya = [p.debit, p.kredit].map((s, i) => {
    if (s.pilihan.length < 2) return { id: () => s.akun_id };
    const el = pilih({}, [...(s.akun_id ? [] : [['', 'Pilih dulu']]), ...s.pilihan.map((id) => [id, akun.find((a) => a.id === id)?.nama || ''])], s.akun_id);
    el.addEventListener('change', () => pratinjau());
    return { id: () => el.value, el: kolom(LABEL[s.kumpulan][i], el) };
  });
  const lihat = h('div', { class: 'hasil-jurnal', 'aria-live': 'polite' });
  const baris = () => {
    const n = nilaiUang(nominal), m = hpp ? nilaiUang(hpp) : 0, [d, k] = akunnya.map((a) => a.id());
    return [{ akun_id: d, debit: n, kredit: 0 }, { akun_id: k, debit: 0, kredit: n }, ...(m ? [{ akun_id: p.hpp[0], debit: m, kredit: 0 }, { akun_id: p.hpp[1], debit: 0, kredit: m }] : [])];
  };
  const pratinjau = () => lihat.replaceChildren(h('p', { class: 'redup kecil' }, 'Tercatat otomatis'),
    ...baris().map((b, i) => h('div', {}, h('span', { class: 'redup' }, i % 2 ? 'Kredit' : 'Debit'), h('b', {}, nama(b.akun_id) || 'Belum dipilih'), h('span', { class: 'uang' }, rupiah(b.debit || b.kredit)))));
  nominal.addEventListener('input', pratinjau); hpp?.addEventListener('input', pratinjau); pratinjau();
  const pilihan = akunnya.map((a) => a.el).filter(Boolean);
  if (p.id === 'pindah-kas') pilihan.reverse();
  const m = modal({
    judul: p.nama, lebar: 560, kiri: tombol('Ganti jenis', () => { m.tutup(); pilihPreset(selesai); }, { kelas: 'polos', gambar: 'arrow-left' }), batal: null,
    isi: h('div', { class: 'formulir' }, kolom('Nominal', nominal), pilihan.length > 1 ? h('div', { class: 'dua' }, pilihan) : pilihan,
      hpp && kolom('Harga modal barang yang terjual', hpp, 'Isi kalau stok barang ikut berkurang.'),
      h('div', { class: 'dua' }, kolom('Tanggal', tgl), kolom('Keterangan', ket)), lihat),
    simpan: async () => {
      const b = baris();
      if (!b[0].debit) { nominal.focus(); throw new Galat('Isi nominalnya dulu.'); }
      if (!b[0].akun_id || !b[1].akun_id) throw new Galat('Pilih jenis bebannya dulu.');
      if (b[0].akun_id === b[1].akun_id) throw new Galat('Asal dan tujuan uang tidak boleh sama.');
      await kirim(`${akar_api}/jurnal`, { tanggal: tgl.value, nomor: '', jenis: p.jenis, keterangan: ket.value.trim() || p.nama, baris: b });
      toast('Jurnal dicatat.'); selesai();
    },
  });
}

function formJurnal(j, selesai) {
  if (!akun.length) return toast('Bagan akun masih kosong. Tambahkan akun dulu.', 'galat');
  const tgl = h('input', { type: 'date', class: 'isian', value: j?.tanggal || hariIni() }), nomor = h('input', { class: 'isian', value: j?.nomor || '', placeholder: 'Otomatis', maxlength: 40 });
  const jenis = pilih({}, Object.entries(JENIS), j?.jenis || 'umum'), ket = h('input', { class: 'isian', value: j?.keterangan || '', placeholder: 'Terima pembayaran proyek video', maxlength: 300 });
  const wadah = h('div'), imbang = h('div', { class: 'imbang', 'aria-live': 'polite' }), baris = [];
  const hitung = () => {
    const d = baris.reduce((n, b) => n + nilaiUang(b.debit), 0), k = baris.reduce((n, b) => n + nilaiUang(b.kredit), 0), pas = d === k && d > 0;
    imbang.replaceChildren(h('span', {}, h('span', { class: 'redup' }, 'Debit '), h('b', {}, rupiah(d))), h('span', {}, h('span', { class: 'redup' }, 'Kredit '), h('b', {}, rupiah(k))),
      h('span', { class: `lencana ${pas ? 'baik' : d || k ? 'buruk' : ''}` }, pas ? [ikon('check'), 'Seimbang'] : d || k ? `Selisih ${rupiah(Math.abs(d - k))}` : 'Belum diisi'));
  };
  // Jurnal dua baris: cukup isi satu nilai, sisi lawannya mengikuti.
  const cermin = (x, sisi, lawan) => {
    if (nilaiUang(x[sisi])) x[lawan].value = '';
    if (baris.length === 2) { const y = baris.find((b) => b !== x); y[lawan].value = x[sisi].value; y[sisi].value = ''; }
    hitung();
  };
  function tambah(b = {}) {
    const x = { akun: pilihAkun({ 'aria-label': 'Akun' }, b.akun_id, true), debit: isianUang({ 'aria-label': 'Debit', placeholder: 'Debit' }, b.debit), kredit: isianUang({ 'aria-label': 'Kredit', placeholder: 'Kredit' }, b.kredit) };
    x.debit.addEventListener('input', () => cermin(x, 'debit', 'kredit')); x.kredit.addEventListener('input', () => cermin(x, 'kredit', 'debit'));
    x.el = h('div', { class: 'baris-jurnal' }, x.akun, x.debit, x.kredit, tombolIkon('xmark', 'Hapus baris', () => { if (baris.length <= 2) return toast('Jurnal butuh minimal dua baris.', 'galat'); baris.splice(baris.indexOf(x), 1); x.el.remove(); hitung(); }));
    baris.push(x); wadah.append(x.el);
  }
  (j?.baris || [{}, {}]).forEach(tambah); hitung();
  modal({
    judul: j?.id ? `Ubah ${j.nomor}` : 'Catat jurnal', lebar: 760,
    isi: h('div', { class: 'formulir' }, h('div', { class: 'tiga' }, kolom('Tanggal', tgl), kolom('No. bukti', nomor), kolom('Jenis', jenis)), kolom('Keterangan', ket),
      h('div', {}, h('div', { class: 'baris-jurnal kepala-baris' }, h('span', {}, 'Akun'), h('span', {}, 'Debit'), h('span', {}, 'Kredit')), wadah, tombol('Tambah baris', () => { tambah(); baris.at(-1).akun.focus(); }, { kelas: 'polos', gambar: 'plus' })), imbang),
    simpan: async () => {
      const kiriman = { tanggal: tgl.value, nomor: nomor.value, jenis: jenis.value, keterangan: ket.value, baris: baris.filter((b) => b.akun.value || nilaiUang(b.debit) || nilaiUang(b.kredit)).map((b) => ({ akun_id: b.akun.value, debit: nilaiUang(b.debit), kredit: nilaiUang(b.kredit) })) };
      await kirim(`${akar_api}/jurnal${j?.id ? `/${j.id}` : ''}`, kiriman, j?.id ? 'PUT' : 'POST');
      toast(j?.id ? 'Jurnal diperbarui.' : 'Jurnal dicatat.'); selesai();
    },
  });
}

function tutupBuku(selesai) {
  const tgl = h('input', { type: 'date', class: 'isian', value: rentang('lalu')[1] }), lihat = h('div');
  const pratinjau = async () => {
    lihat.replaceChildren(h('p', { class: 'redup' }, 'Menghitung…'));
    try {
      const r = await api(`${akar_api}/penutup?sampai=${tgl.value}`);
      lihat.replaceChildren(h('p', { class: 'kecil redup', style: 'margin-bottom:8px' }, `${r.length} jurnal penutup akan dibuat:`), h('ul', { style: 'display:grid;gap:8px' }, r.map((x) => h('li', { style: 'display:flex;justify-content:space-between;gap:16px' }, x.keterangan, h('b', { class: 'angka', style: 'white-space:nowrap' }, rupiah(x.baris.reduce((n, b) => n + b.debit, 0)))))));
    } catch (e) { lihat.replaceChildren(h('p', {}, e.message)); }
  };
  tgl.addEventListener('change', pratinjau);
  modal({ judul: 'Tutup buku', lebar: 480, teksSimpan: 'Buat jurnal penutup', isi: h('div', { class: 'formulir' }, h('p', { class: 'redup' }, 'Saldo pendapatan, beban, dan prive dipindahkan ke modal. Laporan laba rugi tetap bisa dibuka.'), kolom('Tutup sampai tanggal', tgl), lihat),
    simpan: async () => { const r = await kirim(`${akar_api}/penutup`, { sampai: tgl.value }); toast(`${r.jumlah} jurnal penutup dibuat.`); selesai(); } });
  pratinjau();
}

// ---------------------------------------------------------------- bagan akun
function halamanAkun() {
  aksi.replaceChildren(tombol('Tambah akun', () => formAkun(), { kelas: 'utama', gambar: 'plus' }));
  const gambar = () => {
    if (!akun.length) return akar.replaceChildren(h('section', { class: 'panel' }, kosong('📒', 'Bagan akun masih kosong', 'Tambahkan akun kas, pendapatan, dan beban untuk mulai mencatat.', tombol('Tambah akun', () => formAkun(), { kelas: 'utama', gambar: 'plus' }))));
    akar.replaceChildren(h('section', { class: 'panel kelompok-akun' }, Object.entries(KELOMPOK).flatMap(([k, [n]]) => { const a = akun.filter((x) => x.kelompok === k); return a.length ? [h('h2', {}, n), ...a.map(baris)] : []; })));
  };
  const baris = (a) => {
    const lain = tombolIkon('ellipsis', `Menu ${a.nama}`, () => menu(lain, [{ gambar: 'pen', teks: 'Ubah', aksi: () => formAkun(a) }, { gambar: 'book-open', teks: 'Lihat buku besar', aksi: () => { location.href = `/keuangan/buku-besar?akun=${a.id}`; } }, ...(a.terpakai ? [] : ['-', { gambar: 'trash', teks: 'Hapus', bahaya: true, aksi: async () => { if (await yakin(`Hapus ${a.nama}?`, 'Akun ini belum dipakai di jurnal mana pun.') && await coba(() => api(`${akar_api}/akun/${a.id}`, { metode: 'DELETE' }))) { toast('Akun dihapus.'); segarkan(); } } }])]));
    const ciri = [a.kas && 'Kas', a.peran && a.peran !== 'prive' && PERAN[a.peran], a.normal !== KELOMPOK[a.kelompok][1] && `Saldo normal ${a.normal}`].filter(Boolean);
    return h('div', { class: 'baris-akun' }, h('span', { class: 'angka redup' }, a.kode), h('span', { class: 'potong', style: 'font-weight:550' }, a.nama), h('span', { class: 'ciri' }, ciri.map((c) => h('span', { class: 'lencana' }, c))), lain);
  };
  const segarkan = () => coba(async () => { akun = await api(`${akar_api}/akun`); gambar(); });
  function formAkun(a) {
    const kode = h('input', { class: 'isian', value: a?.kode || '', maxlength: 20, placeholder: '6111' }), nama = h('input', { class: 'isian', value: a?.nama || '', maxlength: 100, placeholder: 'Beban Sewa Kamera' });
    const sub = h('select', { class: 'isian' }, Object.entries(KELOMPOK).map(([k, [n, , s]]) => h('optgroup', { label: n }, Object.entries(s).map(([i, t]) => h('option', { value: `${k}:${i}`, selected: a ? a.kelompok === k && a.sub === i : k === 'beban' && i === 'operasional' }, t)))));
    const normal = pilih({}, [['debit', 'Debit'], ['kredit', 'Kredit']], a?.normal || 'debit'), peran = pilih({}, Object.entries(PERAN), a?.peran || ''), kas = h('input', { type: 'checkbox', checked: a?.kas });
    const kKas = h('label', { class: 'centang' }, kas, h('span', {}, 'Akun kas atau bank, ikut dihitung di arus kas')), kPeran = kolom('Peran khusus', peran, 'Dipakai untuk tutup buku dan laporan perubahan modal.');
    const atur = () => { const k = sub.value.split(':')[0]; kKas.hidden = k !== 'aset'; kPeran.hidden = k !== 'modal'; return k; };
    sub.addEventListener('change', () => { normal.value = KELOMPOK[atur()][1]; }); atur();
    modal({ judul: a ? 'Ubah akun' : 'Tambah akun', lebar: 480, isi: h('div', { class: 'formulir' }, h('div', { class: 'dua', style: 'grid-template-columns:104px 1fr' }, kolom('Kode', kode), kolom('Nama akun', nama)), h('div', { class: 'dua' }, kolom('Kelompok', sub), kolom('Saldo normal', normal)), kKas, kPeran),
      simpan: async () => { const [kelompok, s] = sub.value.split(':'); await kirim(`${akar_api}/akun${a ? `/${a.id}` : ''}`, { kode: kode.value, nama: nama.value, kelompok, sub: s, normal: normal.value, kas: kas.checked, peran: kelompok === 'modal' ? peran.value : '' }, a ? 'PUT' : 'POST'); toast(a ? 'Akun diperbarui.' : 'Akun ditambahkan.'); segarkan(); } });
  }
  gambar();
}

// ---------------------------------------------------------------- halaman laporan
function halamanBukuBesar() {
  if (!akun.length) return akar.replaceChildren(h('section', { class: 'panel' }, kosong(null, 'Bagan akun masih kosong', 'Tambahkan akun dulu.', h('a', { class: 'tb', href: '/keuangan/akun' }, 'Buka bagan akun'))));
  let id = akun.some((a) => a.id === tanya.get('akun')) ? tanya.get('akun') : akun[0].id;
  const jalan = () => laporan('buku-besar', { akun: id });
  akar.replaceChildren(h('div', { class: 'alat' }, pilihAkun({ 'aria-label': 'Akun', style: 'max-width:320px', onchange: (e) => { id = e.target.value; history.replaceState(null, '', `?akun=${id}`); jalan(); } }, id), pilihPeriode(jalan)), isi); jalan();
}
function halamanNeracaSaldo() {
  let tahap = 'disesuaikan'; const jalan = () => laporan('neraca-saldo', { tahap });
  akar.replaceChildren(h('div', { class: 'alat' }, segmen([['sebelum', 'Sebelum penyesuaian'], ['disesuaikan', 'Disesuaikan'], ['semua', 'Setelah penutup']], tahap, (v) => { tahap = v; jalan(); }), pilihPeriode(jalan)), isi); jalan();
}
function halamanKertas() { const jalan = () => laporan('kertas-kerja'); akar.replaceChildren(h('div', { class: 'alat' }, pilihPeriode(jalan)), isi); jalan(); }
function halamanLaporan() {
  const L = [['laba-rugi', 'Laba Rugi'], ['perubahan-modal', 'Perubahan Modal'], ['neraca', 'Neraca'], ['arus-kas', 'Arus Kas']];
  let nama = L.some(([v]) => v === tanya.get('buka')) ? tanya.get('buka') : 'laba-rugi'; const jalan = () => laporan(nama);
  akar.replaceChildren(h('div', { class: 'alat' }, segmen(L, nama, (v) => { nama = v; history.replaceState(null, '', `?buka=${v}`); jalan(); }), pilihPeriode(jalan)), isi); jalan();
}

muat(akar, async () => {
  const s = await usaha, minta = tanya.get('usaha');
  if (minta && minta !== s.aktif && s.daftar.some((x) => x.id === minta)) { await kirim(`/api/usaha/${minta}/pilih`); history.replaceState(null, '', location.pathname + location.hash); location.reload(); return new Promise(() => {}); }
  u = s.daftar.find((x) => x.id === s.aktif);
  if (u) { akar_api = `/api/usaha/${u.id}`; [akun, preset] = await Promise.all([api(`${akar_api}/akun`), tab === 'jurnal' ? api(`${akar_api}/preset`) : []]); }
}, () => {
  if (!u) return akar.append(h('section', { class: 'panel' }, kosong('💼', 'Belum ada usaha', 'Setiap usaha punya bagan akun, jurnal, dan laporan sendiri. Mulai dari fyyMotion, tambah yang lain kapan saja.', tombol('Tambah usaha', () => formUsaha(), { kelas: 'utama', gambar: 'plus' }))));
  return { jurnal: halamanJurnal, 'buku-besar': halamanBukuBesar, 'neraca-saldo': halamanNeracaSaldo, 'kertas-kerja': halamanKertas, laporan: halamanLaporan, akun: halamanAkun }[tab]();
});
$('.tab [aria-current]')?.scrollIntoView({ inline: 'center', block: 'nearest' });
