// Hitung tanggal kalender sebagai teks YYYY-MM-DD, bebas dari zona waktu browser.
import { hariIni } from './inti.js';

const titik = (t) => new Date(`${t}T00:00:00Z`);
export const geser = (t, n) => new Date(titik(t).getTime() + n * 864e5).toISOString().slice(0, 10);
export const selisih = (a, b) => Math.round((titik(b) - titik(a)) / 864e5);
export const hariKe = (t) => titik(t).getUTCDay();  // 0 = Minggu
export const tulis = (t, bentuk) => titik(t).toLocaleDateString('id-ID', { timeZone: 'UTC', ...bentuk });
export const lengkap = (t) => tulis(t, { weekday: 'long', day: 'numeric', month: 'long', ...(t.slice(0, 4) !== hariIni().slice(0, 4) && { year: 'numeric' }) });
export const pendek = (t) => tulis(t, { day: 'numeric', month: 'short', ...(t.slice(0, 4) !== hariIni().slice(0, 4) && { year: 'numeric' }) });
/** Hari ini, Besok, Kemarin, atau tanggal singkat. */
export function kapan(t) {
  const n = selisih(hariIni(), t);
  return n === 0 ? 'Hari ini' : n === 1 ? 'Besok' : n === -1 ? 'Kemarin' : n > 1 && n < 7 ? tulis(t, { weekday: 'short', day: 'numeric', month: 'short' }) : pendek(t);
}
