import { $, Galat, api, coba, h, hariIni, kirim, kolom, modal, muat, tanggal, toast, tombol, tombolIkon, ukuran, yakin } from './inti.js';
import { gantiPassword } from './kerangka.js';

const akar = $('#developer'), API = '/developer/api';
const NAMA = { vault: 'Sandi', notes: 'Catatan', media: 'Media', businesses: 'Usaha', accounts: 'Akun', journals: 'Jurnal', events: 'Kalender', bookmarks: 'Bookmark', tasks: 'Jadwal project', db_connections: 'Koneksi database', settings: 'Pengaturan' };
const nama = (k) => NAMA[k] || k, ribu = (n) => n.toLocaleString('id-ID');
let db = [];

// ---------------------------------------------------------------- pintu masuk
function pintu() {
  const pw = h('input', { class: 'isian', type: 'password', autocomplete: 'current-password', autofocus: true }), tb = h('button', { class: 'tb utama' }, 'Buka');
  akar.replaceChildren(h('form', { class: 'panel gerbang-dev formulir', onsubmit: (e) => { e.preventDefault(); coba(async () => { await kirim(`${API}/masuk`, { password: pw.value }); location.reload(); }, tb); } },
    h('div', {}, h('h2', { style: 'font-size:20px' }, 'Masuk sebagai developer'), h('p', { class: 'redup' }, 'Halaman ini bisa menimpa seluruh data, jadi butuh password terpisah.')), kolom('Password developer', pw), tb));
  pw.focus();
}

// ---------------------------------------------------------------- backup
const kemajuan = (judul) => { const bar = h('i'), ket = h('p', { class: 'redup kecil', role: 'status' }, 'Menyiapkan…'); const m = modal({ judul, lebar: 440, isi: h('div', { class: 'formulir' }, h('div', { class: 'maju' }, bar), ket) }); m.el.addEventListener('cancel', (e) => e.preventDefault()); m.el.querySelector('liquid-glass button').hidden = true; return { tutup: m.tutup, lapor: (teks, p) => { ket.textContent = teks; bar.style.width = `${Math.round(p * 100)}%`; } }; };

async function backup(d) {
  const m = kemajuan(`Backup ${d.nama}`);
  await coba(async () => {
    const info = await api(`${API}/db/${d.id}/koleksi`), total = info.koleksi.reduce((n, k) => n + k.jumlah, 0) || 1;
    const bagian = [`{"format":"fyypass-backup","versi":1,"dibuat":${JSON.stringify(new Date().toISOString())},"database":${JSON.stringify(info.nama_db)},"sidik_vault":${JSON.stringify(info.sidik)},"koleksi":{`];
    let selesai = 0;
    for (const [i, k] of info.koleksi.entries()) {
      bagian.push(`${i ? ',' : ''}${JSON.stringify(k.nama)}:[`);
      for (let lewati = 0, habis = false; !habis;) {
        m.lapor(`${nama(k.nama)}, ${ribu(lewati)} dari ${ribu(k.jumlah)} dokumen`, selesai / total);
        const r = await api(`${API}/db/${d.id}/backup/${encodeURIComponent(k.nama)}?lewati=${lewati}`);
        if (r.jumlah) bagian.push((lewati ? ',' : '') + JSON.stringify(r.dokumen).slice(1, -1));
        lewati += r.jumlah; selesai += r.jumlah; habis = r.habis;
      }
      bagian.push(']');
    }
    bagian.push('}}');
    const b = new Blob(bagian, { type: 'application/json' }), a = h('a', { href: URL.createObjectURL(b), download: `fyypass-${info.nama_db}-${hariIni()}.json` });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    toast(`Backup selesai: ${ribu(selesai)} dokumen, ${ukuran(b.size)}.`);
  });
  m.tutup();
}

// ---------------------------------------------------------------- restore
async function bacaBerkas(f) {
  let j; try { j = JSON.parse(await f.text()); } catch { throw new Galat('Berkas ini bukan JSON yang sah.'); }
  if (j?.format !== 'fyypass-backup' || !j.koleksi || !Object.values(j.koleksi).every(Array.isArray)) throw new Galat('Berkas ini bukan backup FYYPASS.');
  return j;
}
function restore() {
  const masukan = h('input', { type: 'file', accept: '.json,application/json', class: 'sr', onchange: () => coba(async () => { const f = masukan.files[0]; masukan.value = ''; if (f) await periksa(f, await bacaBerkas(f)); }) });
  document.body.append(masukan); masukan.click(); setTimeout(() => masukan.remove(), 300000);
}
async function periksa(f, j) {
  const layak = db.filter((d) => d.status === 'aktif');
  if (!layak.length) throw new Galat('Tidak ada database yang bisa dihubungi.');
  let info, mode = 'gabung';
  const tujuan = h('select', { class: 'isian', onchange: () => lihat() }, layak.map((d) => h('option', { value: d.id, selected: d.aktif }, `${d.nama}, ${d.nama_db}`)));
  const pratinjau = h('div'), ketik = h('input', { class: 'isian', autocomplete: 'off', autocapitalize: 'characters' }), kKetik = kolom('Ketik TIMPA untuk melanjutkan', ketik);
  const radio = (v, judul, ket) => h('label', { class: 'centang' }, h('input', { type: 'radio', name: 'mode', value: v, checked: v === mode, onchange: () => { mode = v; gambar(); } }), h('span', {}, h('b', {}, judul), h('div', { class: 'redup kecil' }, ket)));
  function gambar() {
    kKetik.hidden = mode !== 'timpa';
    if (!info) return;
    const ada = Object.fromEntries(info.koleksi.map((k) => [k.nama, k.jumlah]));
    pratinjau.replaceChildren(h('div', { class: 'bungkus panel' }, h('table', { class: 'hitung-koleksi' }, h('thead', {}, h('tr', {}, h('th', {}, 'Koleksi'), h('th', { class: 'uang' }, 'Di berkas'), h('th', { class: 'uang' }, 'Sekarang'), h('th', { class: 'uang' }, 'Hasil'))),
      h('tbody', {}, Object.entries(j.koleksi).map(([k, v]) => h('tr', {}, h('td', {}, nama(k)), h('td', { class: 'uang' }, ribu(v.length)), h('td', { class: 'uang' }, ribu(ada[k] || 0)), h('td', { class: 'uang' }, mode === 'timpa' ? ribu(v.length) : v.length && ada[k] ? `${ribu(Math.max(v.length, ada[k]))} sampai ${ribu(v.length + ada[k])}` : ribu(v.length + (ada[k] || 0)))))))),
    j.sidik_vault === info.sidik ? '' : h('p', { class: 'kecil', style: 'margin-top:12px;color:var(--bahaya)' }, 'Backup ini dibuat dengan VAULT_KEY yang berbeda. Sandi di dalamnya tidak akan bisa dibuka di sini.'));
  }
  const lihat = () => { info = null; return muat(pratinjau, () => api(`${API}/db/${tujuan.value}/koleksi`), (i) => { info = i; gambar(); }, 3); };
  modal({
    judul: 'Restore dari backup', lebar: 600, teksSimpan: 'Restore',
    isi: h('div', { class: 'formulir' }, h('p', { class: 'redup' }, `${f.name}, dibuat ${tanggal(j.dibuat)} dari database ${j.database}.`), kolom('Database tujuan', tujuan), pratinjau,
      radio('gabung', 'Gabung', 'Tambahkan isi backup. Dokumen dengan ID yang sama diganti versi backup.'), radio('timpa', 'Timpa', 'Isi koleksi di database tujuan diganti seluruhnya dengan isi backup.'), kKetik),
    simpan: async () => {
      if (!info) throw new Galat('Tunggu pratinjau selesai dimuat.');
      if (mode === 'timpa' && ketik.value.trim() !== 'TIMPA') throw new Galat('Ketik TIMPA dengan huruf besar untuk melanjutkan.');
      const d = layak.find((x) => x.id === tujuan.value);
      if (!await yakin(mode === 'timpa' ? `Timpa ${d.nama}?` : `Gabungkan ke ${d.nama}?`, mode === 'timpa' ? 'Data yang ada sekarang di koleksi tersebut akan hilang. Sebaiknya backup dulu.' : 'Dokumen dengan ID yang sama akan diganti versi backup.', { ya: 'Ya, restore', gaya: mode === 'timpa' ? 'bahaya' : 'utama' })) return false;
      await jalankan(d, j, mode);
    },
  });
  lihat();
}
/** Semua koleksi dikirim dan dihitung dulu ke tempat sementara, baru diterapkan satu per satu. */
async function jalankan(d, j, mode) {
  const m = kemajuan(`Restore ke ${d.nama}`), url = `${API}/db/${d.id}/restore`, isi = Object.entries(j.koleksi), total = isi.reduce((n, [, v]) => n + v.length, 0) || 1, BATAS = 3e6, enc = new TextEncoder();
  try {
    const { token } = await kirim(`${url}/mulai`); let n = 0, bentrok = 0;
    for (const [k, dok] of isi) {
      let paket = [], besar = 0;
      const kirimPaket = async () => { if (!paket.length) return; await kirim(`${url}/kirim`, { token, koleksi: k, dokumen: `[${paket.join(',')}]` }); n += paket.length; paket = []; besar = 0; m.lapor(`Mengirim ${nama(k)}`, n / total * 0.8); };
      for (const x of dok) { const t = JSON.stringify(x), b = enc.encode(JSON.stringify(t)).length; if (besar + b > BATAS || paket.length >= 1000) await kirimPaket(); paket.push(t); besar += b; }
      await kirimPaket();
    }
    for (const [i, [k, dok]] of isi.entries()) { m.lapor(`Menerapkan ${nama(k)}`, 0.8 + i / isi.length * 0.2); bentrok += (await kirim(`${url}/terapkan`, { token, koleksi: k, mode, jumlah: dok.length })).bentrok; }
    const r = await kirim(`${url}/selesai`);
    toast(!r.vault_terbaca ? 'Restore selesai, tetapi sandi tidak bisa dibuka karena VAULT_KEY berbeda.' : bentrok ? `Restore selesai. ${bentrok} dokumen dilewati karena bentrok dengan data yang ada.` : `Restore selesai: ${ribu(total)} dokumen.`, r.vault_terbaca && !bentrok ? 'sukses' : 'galat');
  } finally { m.tutup(); }
}

// ---------------------------------------------------------------- koneksi
function tambahDb(selesai) {
  const n = h('input', { class: 'isian', maxlength: 60, placeholder: 'Cadangan Singapura' }), uri = h('input', { class: 'isian', type: 'password', autocomplete: 'off', placeholder: 'mongodb+srv://…' }), nd = h('input', { class: 'isian', placeholder: 'fyypass', maxlength: 60 });
  const isi = () => ({ nama: n.value || 'tes', uri: uri.value, nama_db: nd.value });
  const tes = tombol('Tes koneksi', () => coba(async () => { const r = await kirim(`${API}/db/tes`, isi()); toast(`Terhubung dalam ${r.ms} ms.`); }, tes));
  modal({ judul: 'Tambah database', lebar: 480, kiri: tes, batal: null, teksSimpan: 'Simpan koneksi', isi: h('div', { class: 'formulir' }, kolom('Nama', n), kolom('URI MongoDB', uri, 'Dienkripsi dengan VAULT_KEY sebelum disimpan.'), kolom('Nama database', nd)),
    simpan: async () => { await kirim(`${API}/db`, { ...isi(), nama: n.value }); toast('Database ditambahkan.'); selesai(); } });
}
function barisDb(d, segarkan) {
  const lain = d.id !== 'utama' && !d.aktif && tombolIkon('trash', `Hapus ${d.nama}`, async () => { if (await yakin(`Hapus koneksi ${d.nama}?`, 'Hanya koneksinya yang dihapus. Isi database itu tetap ada.') && await coba(() => api(`${API}/db/${d.id}`, { metode: 'DELETE' }))) { toast('Koneksi dihapus.'); segarkan(); } });
  return h('div', { class: 'baris-db' }, h('div', { class: 'nama' }, h('b', {}, d.nama), h('div', { class: 'redup kecil potong' }, d.status === 'aktif' ? `${d.nama_db}, ${d.ms} ms` : d.pesan)),
    d.aktif && h('span', { class: 'lencana' }, 'Dipakai'), h('span', { class: `lencana ${d.status === 'aktif' ? 'baik' : 'buruk'}` }, d.status === 'aktif' ? 'Terhubung' : 'Error'),
    h('div', { class: 'aksi' }, d.status === 'aktif' && tombol('Backup', () => backup(d), { kelas: 'polos', gambar: 'download' }),
      !d.aktif && d.status === 'aktif' && tombol('Pakai', async () => { if (await yakin(`Pakai ${d.nama}?`, 'Semua halaman akan membaca dan menulis ke database ini.', { ya: 'Pakai database', gaya: 'utama' }) && await coba(() => kirim(`${API}/db/${d.id}/aktifkan`))) location.reload(); }, { kelas: 'polos', gambar: 'plug' }), lain));
}

// ---------------------------------------------------------------- halaman
function halaman() {
  const wDb = h('section', { class: 'panel' }), wSlot = h('section', { class: 'panel' });
  $('#aksi').append(tombol('Ganti password', () => gantiPassword('dev')), tombol('Keluar', () => coba(async () => { await kirim(`${API}/keluar`); location.reload(); })));
  const muatDb = () => muat(wDb, () => api(`${API}/db`), (d) => { db = d; wDb.append(...d.map((x) => barisDb(x, muatDb))); }, 3);
  const muatSlot = () => muat(wSlot, () => api(`${API}/status`), (s) => {
    const L = { aktif: ['baik', 'Aktif'], error: ['buruk', 'Error'], belum: ['', 'Belum diatur'] };
    wSlot.append(h('ul', { class: 'slot' }, s.cloudinary.map((c) => { const [k, t] = L[c.status] || L.belum; return h('li', {}, h('b', {}, c.slot.toUpperCase()), h('span', { class: `lencana ${k}` }, t), h('div', { class: 'redup kecil', style: 'overflow-wrap:anywhere;min-width:0' }, `${'abc'.includes(c.slot) ? 'Foto' : 'Video'}${c.terpakai != null ? `, terpakai ${c.terpakai.toLocaleString('id-ID')}%` : c.pesan && c.status === 'error' ? `, ${c.pesan}` : ''}`)); })),
      s.vault.status === 'aktif' ? '' : h('p', { style: 'padding:12px 24px 16px;color:var(--bahaya)' }, s.vault.pesan));
  }, 3);
  akar.replaceChildren(
    h('div', { class: 'bagian' }, h('h2', {}, 'Database'), h('p', {}, 'Database utama diambil dari MONGO_URI. Tambahkan yang lain untuk cadangan atau pemindahan data.'), wDb,
      h('div', { style: 'display:flex;gap:8px;margin-top:16px;flex-wrap:wrap' }, tombol('Restore dari berkas', restore, { gambar: 'upload' }), tombol('Tambah database', () => tambahDb(muatDb), { gambar: 'plus' }))),
    h('div', { class: 'bagian' }, h('h2', {}, 'Cloudinary'), h('p', {}, 'Unggahan mengikuti urutan slot. Slot berikutnya hanya dipakai kalau slot sebelumnya gagal.'), wSlot, h('div', { style: 'margin-top:16px' }, tombol('Periksa ulang', () => { muatDb(); muatSlot(); }, { gambar: 'rotate-right' }))));
  muatDb(); muatSlot();
}
akar.dataset.terbuka === '1' ? halaman() : pintu();
