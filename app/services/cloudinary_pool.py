"""Tujuh akun Cloudinary dalam satu kelas. Slot a-c untuk foto, d-g untuk video."""
import base64
import hashlib
import hmac
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import quote

import requests

from ..config import env
from ..errors import AppError

URUTAN = {"foto": ("a", "b", "c"), "video": ("d", "e", "f", "g")}
TIPE = {"foto": "image", "video": "video"}
# Berkas pribadi disimpan sebagai "authenticated": hanya terbuka lewat alamat bertanda tangan dari server.
HAK = {False: "upload", True: "authenticated"}
# Batas foto paket gratis, dipakai bila Cloudinary tidak bisa ditanya. Paket lain batasnya lebih longgar.
BATAS_FOTO = {"byte": 10 * 1024 * 1024, "piksel": 25_000_000}
_batas = {}  # (basis, cloud) -> (berlaku sampai, batas); diingat selama instance hidup


@dataclass(frozen=True)
class Slot:
    huruf: str
    cloud: str
    kunci: str
    rahasia: str

    @property
    def siap(self):
        return bool(self.cloud and self.kunci and self.rahasia)


def baca_slot():
    """Baca CLAUDINARY_DB: {"a": {"cloud_name", "api_key", "api_secret"}, ..., "g": ...}. Kembalikan (slot, pesan salah).

    Slot atau isian yang belum ada boleh "" atau tidak ditulis. Isi env tidak pernah ikut di pesan salah.
    """
    data, salah = {}, ""
    teks = env("CLAUDINARY_DB")
    if teks:
        try:
            data = json.loads(teks)
        except ValueError as e:
            data, salah = {}, f"CLAUDINARY_DB bukan JSON yang sah (baris {getattr(e, 'lineno', 1)}, kolom {getattr(e, 'colno', 1)})."
        if not isinstance(data, dict):
            data, salah = {}, "CLAUDINARY_DB harus berupa objek JSON dengan kunci a sampai g."
    data = {str(k).strip().lower(): v for k, v in data.items()}
    hasil = {}
    for huruf in "abcdefg":
        isi = data.get(huruf)
        isi = isi if isinstance(isi, dict) else {}
        hasil[huruf] = Slot(huruf, *(str(isi.get(k) or "").strip() for k in ("cloud_name", "api_key", "api_secret")))
    return hasil, salah


class CloudinaryPool:
    FOLDER = "fyypass"

    def __init__(self):
        self.basis = env("CLOUDINARY_API_BASE", "https://api.cloudinary.com") or "https://api.cloudinary.com"
        self.slot, self.salah = baca_slot()

    # ---- pemilihan slot

    def urutan_slot(self, jenis):
        if jenis not in URUTAN:
            raise AppError("Jenis media harus foto atau video.")
        return [self.slot[h] for h in URUTAN[jenis]]

    def slot_berikutnya(self, jenis, gagal=()):
        """Slot pertama sesuai urutan yang belum gagal di percobaan ini. Slot tanpa kunci dianggap error."""
        for slot in self.urutan_slot(jenis):
            if slot.huruf not in gagal and slot.siap:
                return slot
        if not any(s.siap for s in self.urutan_slot(jenis)):
            raise AppError(self.salah or f"Slot {jenis} belum diatur. Isi CLAUDINARY_DB di Environment Variables Vercel.",
                           503, "slot_belum_diatur")
        raise AppError(f"Semua slot {jenis} penuh atau error.", 503, "slot_habis")

    # ---- tanda tangan

    def _tanda(self, slot, param):
        teks = "&".join(f"{k}={param[k]}" for k in sorted(param) if param[k] not in ("", None))
        return hashlib.sha1((teks + slot.rahasia).encode()).hexdigest()

    def tanda_tangan_upload(self, slot, jenis, pribadi=False):
        param = {"folder": self.FOLDER, "timestamp": int(time.time()), **({"type": HAK[True]} if pribadi else {})}
        return {"slot": slot.huruf, "url": f"{self.basis}/v1_1/{slot.cloud}/{TIPE[jenis]}/upload",
                "param": {**param, "api_key": slot.kunci, "signature": self._tanda(slot, param)}}

    def batas_foto(self, slot):
        """Ukuran berkas dan jumlah piksel terbesar yang diterima akun ini, langsung dari Cloudinary."""
        kunci = (self.basis, slot.cloud)
        sampai, batas = _batas.get(kunci, (0, None))
        if time.time() < sampai:
            return batas
        try:
            r = requests.get(f"{self.basis}/v1_1/{slot.cloud}/usage", auth=(slot.kunci, slot.rahasia), timeout=4)
            info = r.json()["media_limits"]
            batas, umur = {"byte": int(info["image_max_size_bytes"]), "piksel": int(info["image_max_px"])}, 3600
            if min(batas.values()) <= 0:
                raise ValueError
        except (requests.RequestException, ValueError, KeyError, TypeError):
            batas, umur = BATAS_FOTO, 300
        _batas[kunci] = (time.time() + umur, batas)
        return batas

    def sah(self, huruf, public_id, versi, tanda):
        """Pastikan metadata yang dikirim browser benar-benar jawaban dari Cloudinary slot itu."""
        slot = self.slot.get(huruf)
        return bool(slot and slot.siap and hmac.compare_digest(
            self._tanda(slot, {"public_id": public_id, "version": versi}), str(tanda)))

    # ---- alamat berkas pribadi

    def _alamat(self, slot, dok, ubahan, format_):
        """Alamat bertanda tangan. Tanda berlaku untuk satu ubahan saja, jadi alamat gambar kecil tidak membuka berkas aslinya."""
        sumber = f"{quote(dok['public_id'], safe='/')}.{format_}"
        isi = f"{ubahan}/{sumber}" if ubahan else sumber
        tanda = base64.urlsafe_b64encode(hashlib.sha1((isi + slot.rahasia).encode()).digest())[:8].decode()
        return "/".join(x for x in (f"https://res.cloudinary.com/{slot.cloud}/{TIPE[dok['jenis']]}/{HAK[True]}/s--{tanda}--",
                                    ubahan, f"v{dok.get('versi') or 1}", sumber) if x)

    def tautan(self, dok):
        """Semua alamat yang dibutuhkan halaman galeri untuk satu media pribadi. Kosong bila kunci slotnya tidak ada."""
        slot = self.slot.get(dok["slot"])
        if not slot or not slot.siap:
            return {}
        asli = dok.get("format") or ("jpg" if dok["jenis"] == "foto" else "mp4")
        if dok["jenis"] == "video":
            ubahan = {"mini": ("so_0,c_fill,w_400,h_400,q_auto,f_auto", "jpg"), "poster": ("so_0,c_fill,w_800,h_800,q_auto,f_auto", "jpg"), "besar": ("", asli)}
        else:
            ubahan = {"mini": ("c_fill,g_auto,w_400,h_400,q_auto,f_auto", asli), "besar": ("c_limit,w_2400,h_2400,q_auto,f_auto", asli)}
        return {k: self._alamat(slot, dok, *v) for k, v in {**ubahan, "unduh": ("fl_attachment", asli)}.items()}

    # ---- hapus, pindah & status

    def _perintah(self, huruf, jenis, aksi, param, untuk):
        """Panggil Upload API. Kembalikan (jawaban JSON atau {}, kode HTTP atau 0)."""
        slot = self.slot.get(huruf)
        if not slot or not slot.siap:
            raise AppError(self.salah or f"Kunci Cloudinary slot {str(huruf).upper()} belum diatur, jadi berkas tidak bisa {untuk}.", 503, "slot_belum_diatur")
        param = {**param, "timestamp": int(time.time()), "invalidate": "true"}
        try:
            r = requests.post(f"{self.basis}/v1_1/{slot.cloud}/{TIPE[jenis]}/{aksi}", timeout=15,
                              data={**param, "api_key": slot.kunci, "signature": self._tanda(slot, param)})
            return r.json(), r.status_code
        except (requests.RequestException, ValueError):
            return {}, 0

    def pindah(self, dok, pribadi):
        """Ubah hak akses berkas yang sudah ada. Alamat lamanya langsung tidak berlaku lagi."""
        pid = dok["public_id"]
        hasil, kode = self._perintah(dok["slot"], dok["jenis"], "rename", {
            "from_public_id": pid, "to_public_id": pid, "type": HAK[not pribadi], "to_type": HAK[pribadi]}, "dipindahkan")
        if kode != 200 or hasil.get("public_id") != pid or not hasil.get("secure_url"):
            raise AppError(f"Cloudinary slot {dok['slot'].upper()} menolak pemindahan. Berkas tetap di tempat semula.", 502, "cloudinary_gagal")
        return hasil

    def hapus(self, huruf, public_id, jenis, pribadi=False):
        hasil, kode = self._perintah(huruf, jenis, "destroy", {"public_id": public_id, "type": HAK[bool(pribadi)]}, "dihapus")
        if kode != 200 or hasil.get("result") not in ("ok", "not found"):
            raise AppError(f"Cloudinary slot {huruf.upper()} menolak penghapusan. Berkas belum dihapus.", 502, "cloudinary_gagal")

    def _cek(self, slot):
        info = {"slot": slot.huruf, "jenis": "foto" if slot.huruf in URUTAN["foto"] else "video", "cloud": slot.cloud}
        if self.salah:
            return {**info, "status": "error", "pesan": self.salah}
        if not slot.siap:
            return {**info, "status": "kosong", "pesan": "Belum diatur"}
        try:
            r = requests.get(f"{self.basis}/v1_1/{slot.cloud}/usage", auth=(slot.kunci, slot.rahasia), timeout=8)
        except requests.RequestException:
            return {**info, "status": "error", "pesan": "Tidak bisa dihubungi"}
        if not r.ok:
            pesan = "Kunci API ditolak" if r.status_code in (401, 403) else f"Cloudinary menjawab {r.status_code}"
            return {**info, "status": "error", "pesan": pesan}
        try:
            kredit = r.json().get("credits") or {}
        except ValueError:
            kredit = {}
        persen = kredit.get("used_percent")
        if persen is not None and persen >= 100:
            return {**info, "status": "error", "pesan": "Kuota habis", "terpakai": persen}
        return {**info, "status": "aktif", "pesan": "Aktif", "terpakai": persen}

    def status(self):
        with ThreadPoolExecutor(7) as kolam:
            return list(kolam.map(self._cek, self.slot.values()))
