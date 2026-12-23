"""Tujuh akun Cloudinary dalam satu kelas. Slot a-c untuk foto, d-g untuk video."""
import hashlib
import hmac
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import requests

from ..config import env
from ..errors import AppError

URUTAN = {"foto": ("a", "b", "c"), "video": ("d", "e", "f", "g")}
TIPE = {"foto": "image", "video": "video"}


@dataclass(frozen=True)
class Slot:
    huruf: str
    cloud: str
    kunci: str
    rahasia: str

    @property
    def siap(self):
        return bool(self.cloud and self.kunci and self.rahasia)


class CloudinaryPool:
    FOLDER = "fyypass"

    def __init__(self):
        self.basis = env("CLOUDINARY_API_BASE", "https://api.cloudinary.com") or "https://api.cloudinary.com"
        self.slot = {}
        for huruf in "abcdefg":
            awalan = f"CLOUDINARY_{huruf.upper()}_"
            self.slot[huruf] = Slot(huruf, env(awalan + "CLOUD_NAME"), env(awalan + "API_KEY"), env(awalan + "API_SECRET"))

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
            raise AppError(f"Slot {jenis} belum diatur. Isi kunci Cloudinary di Environment Variables Vercel.",
                           503, "slot_belum_diatur")
        raise AppError(f"Semua slot {jenis} penuh atau error.", 503, "slot_habis")

    # ---- tanda tangan

    def _tanda(self, slot, param):
        teks = "&".join(f"{k}={param[k]}" for k in sorted(param) if param[k] not in ("", None))
        return hashlib.sha1((teks + slot.rahasia).encode()).hexdigest()

    def tanda_tangan_upload(self, slot, jenis):
        param = {"folder": self.FOLDER, "timestamp": int(time.time())}
        return {"slot": slot.huruf, "url": f"{self.basis}/v1_1/{slot.cloud}/{TIPE[jenis]}/upload",
                "param": {**param, "api_key": slot.kunci, "signature": self._tanda(slot, param)}}

    def sah(self, huruf, public_id, versi, tanda):
        """Pastikan metadata yang dikirim browser benar-benar jawaban dari Cloudinary slot itu."""
        slot = self.slot.get(huruf)
        return bool(slot and slot.siap and hmac.compare_digest(
            self._tanda(slot, {"public_id": public_id, "version": versi}), str(tanda)))

    # ---- hapus & status

    def hapus(self, huruf, public_id, jenis):
        slot = self.slot.get(huruf)
        if not slot or not slot.siap:
            raise AppError(f"Kunci Cloudinary slot {str(huruf).upper()} belum diatur, jadi berkas tidak bisa dihapus.", 503, "slot_belum_diatur")
        param = {"public_id": public_id, "timestamp": int(time.time()), "invalidate": "true"}
        try:
            r = requests.post(f"{self.basis}/v1_1/{slot.cloud}/{TIPE[jenis]}/destroy", timeout=15,
                              data={**param, "api_key": slot.kunci, "signature": self._tanda(slot, param)})
            hasil = r.json().get("result") if r.ok else None
        except (requests.RequestException, ValueError):
            hasil = None
        if hasil not in ("ok", "not found"):
            raise AppError(f"Cloudinary slot {huruf.upper()} menolak penghapusan. Berkas belum dihapus.", 502, "cloudinary_gagal")

    def _cek(self, slot):
        info = {"slot": slot.huruf, "jenis": "foto" if slot.huruf in URUTAN["foto"] else "video", "cloud": slot.cloud}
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
