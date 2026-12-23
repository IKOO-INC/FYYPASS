import { $, api, h, hariIni, ikon, kosong, muat, relatif, rupiah, rupiahRingkas, tombol } from './inti.js';
import { formUsaha } from './kerangka.js';
import { ubin } from './media.js';
import { kapan } from './tanggal.js';

const BULAN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];
const jam = Number(new Intl.DateTimeFormat('en-GB', { hour: '2-digit', hourCycle: 'h23', timeZone: 'Asia/Jakarta' }).format(new Date()));
const salam = jam < 11 ? 'Selamat pagi' : jam < 15 ? 'Selamat siang' : jam < 18 ? 'Selamat sore' : 'Selamat malam';
const hari = new Date(hariIni() + 'T12:00:00+07:00').toLocaleDateString('id-ID', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'Asia/Jakarta' });

function grafik(bulan) {
  const S = 'http://www.w3.org/2000/svg', svg = document.createElementNS(S, 'svg'), T = 168, W = innerWidth < 720 ? 360 : 640, L = W / 6, B = W === 640 ? 34 : 20, X = (L - 2 * B - 4) / 2;
  svg.setAttribute('viewBox', `0 0 ${W} 216`); svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', bulan.map((b) => `${b.bulan}: pendapatan ${rupiah(b.pendapatan)}, beban ${rupiah(b.beban)}`).join('; '));
  const maks = Math.max(1, ...bulan.flatMap((b) => [b.pendapatan, b.beban]));
  const buat = (tag, a, teks) => { const e = document.createElementNS(S, tag); for (const k in a) e.setAttribute(k, a[k]); if (teks) e.textContent = teks; svg.append(e); };
  buat('line', { x1: 0, x2: W, y1: T + 16, y2: T + 16, stroke: '#dbe2de' });
  bulan.forEach((b, i) => {
    const x = i * L + X;
    [['p', b.pendapatan, 0], ['b', b.beban, B + 4]].forEach(([kelas, n, geser]) => {
      const t = n > 0 ? Math.max(3, n / maks * (T - 12)) : 0;
      if (t) { buat('rect', { class: kelas, x: x + geser, y: T + 16 - t, width: B, height: t, rx: 4 }); }
    });
    const atas = Math.max(b.pendapatan, b.beban, 0);
    if (atas) buat('text', { x: x + B + 2, y: T + 8 - atas / maks * (T - 12), 'text-anchor': 'middle' }, rupiahRingkas(atas));
    buat('text', { x: x + B + 2, y: 208, 'text-anchor': 'middle' }, BULAN[Number(b.bulan.slice(5)) - 1]);
  });
  return svg;
}

function gambar(d) {
  const k = d.keuangan, ini = k?.bulan.at(-1);
  const laba = h('div', { class: 'laba', glass: true }, k
    ? [h('span', {}, `${k.laba_bulan_ini < 0 ? 'Rugi' : 'Laba'} bulan ini, ${d.usaha.nama}`), h('strong', { class: 'besar' }, rupiah(k.laba_bulan_ini)),
      h('dl', {}, h('div', {}, h('dt', {}, 'Pendapatan'), h('dd', {}, rupiah(ini.pendapatan))), h('div', {}, h('dt', {}, 'Beban'), h('dd', {}, rupiah(ini.beban))))]
    : [h('strong', {}, 'Mulai catat keuangan usahamu'), h('p', {}, 'Tambahkan usaha pertama, misalnya fyyMotion. Bagan akunnya langsung disiapkan.'), tombol('Tambah usaha', () => formUsaha(), { gambar: 'plus' })]);
  const hitung = (n, label, url) => h('a', { href: url }, h('b', { class: 'angka' }, n.toLocaleString('id-ID')), label);
  $('#isi').append(
    h('liquid-glass', { class: 'utama-kartu', backdrop: '/static/img/terasering.jpg', dim: '0.25' },
      h('div', { class: 'sapa' }, h('strong', {}, salam), h('p', {}, k ? `${hari}. Kas dan bank ${rupiah(k.kas)}.` : `${hari}.`)), laba),
    h('nav', { class: 'hitung', 'aria-label': 'Ringkasan isi' }, hitung(d.sandi, 'sandi', '/sandi'), hitung(d.catatan, 'catatan', '/catatan'), hitung(d.foto, 'foto', '/galeri?jenis=foto'), hitung(d.video, 'video', '/galeri?jenis=video')),
    h('div', { class: 'dua-lajur' },
      h('section', { class: 'panel' }, h('header', {}, h('h2', {}, 'Enam bulan terakhir'), h('div', { class: 'tanda' }, h('span', {}, h('i'), 'Pendapatan'), h('span', {}, h('i'), 'Beban'))),
        k?.bulan.some((b) => b.pendapatan || b.beban) ? h('div', { class: 'grafik' }, grafik(k.bulan))
          : kosong('📈', 'Belum ada pendapatan atau beban', 'Grafik terisi setelah kamu mencatat jurnal.', h('a', { class: 'tb', href: '/keuangan/jurnal' }, 'Catat jurnal'))),
      h('section', { class: 'panel' }, h('header', {}, h('h2', {}, 'Catatan terakhir'), h('a', { href: '/catatan' }, 'Lihat semua')),
        d.catatan_baru.length ? h('div', { class: 'ringkas' }, d.catatan_baru.map((c) => h('a', { href: `/catatan#${c.id}` },
          h('div', {}, h('b', { class: 'potong' }, c.judul || 'Tanpa judul'), h('span', { class: 'redup kecil', style: 'white-space:nowrap' }, relatif(c.diubah))),
          c.cuplikan && h('p', { class: 'potong redup kecil' }, c.cuplikan))))
          : kosong('📝', 'Belum ada catatan', null, h('a', { class: 'tb', href: '/catatan#baru' }, 'Tulis catatan')))),
    h('div', { class: 'dua-lajur' },
      h('section', { class: 'panel' }, h('header', {}, h('h2', {}, 'Tujuh hari ke depan'), h('a', { href: '/kalender' }, 'Buka kalender')),
        d.agenda.length ? h('div', { class: 'ringkas agenda' }, d.agenda.map((a) => h('a', { href: a.jenis === 'task' ? `/project#${a.id}` : `/kalender?tanggal=${a.asal}#${a.id}` },
          h('span', { class: `kapan kecil ${a.terlambat ? 'telat' : 'redup'}` }, a.terlambat ? 'Terlambat' : kapan(a.tanggal)), a.jenis === 'task' ? h('span', { class: 'tanda-task' }, ikon('list-check')) : h('span', { class: `titik w-${a.warna}` }),
          h('b', { class: 'potong' }, a.judul), h('span', { class: 'redup kecil potong' }, a.jam?.replace(':', '.') || a.ket || ''))))
          : kosong('📅', 'Belum ada jadwal minggu ini', null, h('a', { class: 'tb', href: '/kalender#baru' }, 'Tambah acara'))),
      h('section', { class: 'panel' }, h('header', {}, h('h2', {}, 'Link penting'), h('a', { href: '/bookmark' }, 'Lihat semua')),
        d.link_penting.length ? h('div', { class: 'ringkas' }, d.link_penting.map((b) => h('a', { href: b.url, target: '_blank', rel: 'noopener noreferrer' }, h('div', {}, h('b', { class: 'potong' }, b.judul), b.judul !== b.host && h('span', { class: 'redup kecil potong' }, b.host)))))
          : kosong('📌', 'Belum ada link penting', 'Tandai bookmark dengan bintang supaya muncul di sini.', h('a', { class: 'tb', href: '/bookmark' }, 'Buka bookmark')))),
    h('section', { class: 'panel' }, h('header', {}, h('h2', {}, 'Media terbaru'), h('a', { href: '/galeri' }, 'Buka galeri')),
      d.media_baru.length ? h('div', { class: 'strip' }, d.media_baru.map((m) => ubin(m, () => { location.href = `/galeri#${m.id}`; })))
        : kosong('📷', 'Galeri masih kosong', null, h('a', { class: 'tb', href: '/galeri' }, 'Unggah foto atau video'))));
}
muat($('#isi'), () => api('/api/ringkasan'), gambar, 10);
