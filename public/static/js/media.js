import { h, ikon } from './inti.js';

/** Alamat gambar kecil dari Cloudinary (untuk video: bingkai pertama). */
export function mini(m, sisi = 400) {
  const t = `c_fill,g_auto,w_${sisi},h_${sisi},q_auto,f_auto`;
  return m.jenis === 'video' ? m.secure_url.replace('/upload/', `/upload/so_0,${t.replace('g_auto,', '')}/`).replace(/\.\w+$/, '.jpg') : m.secure_url.replace('/upload/', `/upload/${t}/`);
}
export const durasi = (d) => `${Math.floor(d / 60)}:${String(Math.round(d % 60)).padStart(2, '0')}`;
export const ubin = (m, onclick) => h('button', { type: 'button', class: 'ubin', onclick, 'aria-label': `Buka ${m.nama}` },
  h('img', { src: mini(m), alt: '', loading: 'lazy', decoding: 'async' }),
  m.jenis === 'video' && h('span', { class: 'durasi' }, ikon('play'), m.durasi ? ` ${durasi(m.durasi)}` : ''),
  h('span', { class: 'nama potong' }, m.jenis === 'video' ? '' : m.nama));
