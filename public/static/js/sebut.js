// Isian teks dengan "@" untuk merujuk media galeri dan catatan, plus penampilnya.
import { api, h, ikon, tombol, tunda } from './inti.js';
import { mini } from './media.js';

const aman = (t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
/** Pola semua "@label", yang terpanjang lebih dulu supaya "@Logo baru" tidak terbaca "@Logo". */
const pola = (rujukan) => rujukan.length ? new RegExp(`@(${rujukan.map((r) => r.label).sort((a, b) => b.length - a.length).map(aman).join('|')})`, 'g') : null;
const GAMBAR = (r) => r.jenis === 'catatan' ? 'note-sticky' : r.keadaan === 'pribadi' ? 'lock' : r.media?.jenis === 'video' ? 'video' : 'image';

export function alamat(r) {
  return r.keadaan === 'hilang' ? null : r.jenis === 'catatan' ? `/catatan#${r.id}` : r.keadaan === 'pribadi' ? `/galeri?pribadi=1#${r.id}` : `/galeri#${r.id}`;
}
/** Teks rincian menjadi simpul: "@label" jadi tautan ke asetnya. */
export function tampilkan(teks, rujukan) {
  const p = pola(rujukan), hasil = []; let akhir = 0;
  for (const m of p ? teks.matchAll(p) : []) {
    const r = rujukan.find((x) => x.label === m[1]), url = alamat(r);
    hasil.push(teks.slice(akhir, m.index), url ? h('a', { class: 'sebut', href: url }, ikon(GAMBAR(r)), r.label) : h('span', { class: 'sebut hilang', title: 'Sudah dihapus' }, r.label));
    akhir = m.index + m[0].length;
  }
  return [...hasil, teks.slice(akhir)].filter((x) => x !== '');
}

export function isianSebut({ nilai = '', rujukan = [], ...atribut }) {
  const dipakai = rujukan.map(({ jenis, id, label }) => ({ jenis, id, label }));
  const isi = h('textarea', { class: 'isian', rows: 5, value: nilai, maxlength: 20000, 'aria-autocomplete': 'list', 'aria-controls': 'saran-sebut', ...atribut });
  const daftar = h('div', { class: 'saran-sebut', id: 'saran-sebut', role: 'listbox', 'aria-label': 'Aset dan catatan', hidden: true });
  let saran = [], pilih = 0, urut = 0;
  const tutup = () => { urut++; daftar.hidden = true; saran = []; };
  /** Kata setelah "@" di sebelah kiri kursor, atau null bila kursor tidak sedang menyebut. */
  const kata = () => {
    const kiri = isi.value.slice(0, isi.selectionStart), m = /(?:^|[\s(])@([^\n@]{0,40})$/.exec(kiri);
    return m && !m[1].startsWith(' ') && !dipakai.some((r) => m[1].startsWith(r.label)) ? m[1] : null;
  };
  const tandai = (n) => { pilih = (n + saran.length) % saran.length; [...daftar.querySelectorAll('button')].forEach((b, i) => { b.setAttribute('aria-selected', String(i === pilih)); if (i === pilih) b.scrollIntoView({ block: 'nearest' }); }); };
  function sisip(s) {
    const q = kata(); if (q === null) return tutup();
    let label = s.nama, n = 2;
    while (dipakai.some((r) => r.label === label && r.id !== s.id)) label = `${s.nama.slice(0, 74)} (${n++})`;
    if (!dipakai.some((r) => r.label === label)) dipakai.push({ jenis: s.jenis, id: s.id, label });
    isi.setRangeText(`@${label} `, isi.selectionStart - q.length - 1, isi.selectionStart, 'end');
    tutup(); isi.focus();
  }
  const cari = tunda(async () => {
    const q = kata(), ini = ++urut;
    if (q === null) return tutup();
    let hasil; try { hasil = await api(`/api/rujukan?q=${encodeURIComponent(q.trim())}`); } catch { return tutup(); }
    if (ini !== urut) return;
    saran = hasil;
    if (!saran.length && q.includes(' ')) return tutup();
    daftar.hidden = false;
    daftar.replaceChildren(...(saran.length ? saran.map((s) => h('button', { type: 'button', role: 'option', tabindex: '-1', onmousedown: (e) => e.preventDefault(), onclick: () => sisip(s) },
      s.media ? h('img', { src: mini(s.media), alt: '', loading: 'lazy' }) : h('span', { class: 'lambang' }, ikon('note-sticky')), h('span', { class: 'potong' }, h('b', {}, s.nama)), h('small', { class: 'redup potong' }, s.ket || (s.media ? (s.media.jenis === 'video' ? 'Video' : 'Foto') : 'Catatan')))) : [h('p', { class: 'redup kecil' }, 'Tidak ada media atau catatan yang cocok.')]));
    if (saran.length) tandai(0);
    daftar.scrollIntoView({ block: 'nearest' });
  }, 140);
  isi.addEventListener('input', cari);
  isi.addEventListener('click', cari);
  isi.addEventListener('blur', () => setTimeout(() => { if (document.activeElement !== isi) tutup(); }, 150));
  isi.addEventListener('keydown', (e) => {
    if (daftar.hidden) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); return tutup(); }
    if (!saran.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); tandai(pilih + (e.key === 'ArrowDown' ? 1 : -1)); }
    if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); sisip(saran[pilih]); }
  });
  const tb = tombol('Sebut aset atau catatan', () => {
    isi.focus();
    const a = isi.selectionStart; isi.setRangeText(a && !/\s/.test(isi.value[a - 1]) ? ' @' : '@', a, isi.selectionEnd, 'end'); cari();
  }, { kelas: 'polos', gambar: 'at' });
  return { el: h('div', { class: 'isian-sebut' }, isi, daftar, tb), baca: () => { const p = pola(dipakai), ada = new Set(p ? [...isi.value.matchAll(p)].map((m) => m[1]) : []); return { rincian: isi.value, rujukan: dipakai.filter((r) => ada.has(r.label)) }; } };
}
