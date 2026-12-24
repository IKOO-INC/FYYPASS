from urllib.parse import urlparse

from flask import Blueprint, current_app, jsonify, render_template, request
from pymongo.errors import DuplicateKeyError, PyMongoError

from ..auth import wajib_pribadi
from ..errors import AppError
from ..services.cloudinary_pool import HAK, URUTAN, CloudinaryPool
from ..services.db import db, oid
from ..util import daftar_tag, isi, kini, publik, teks

bp = Blueprint("galeri", __name__)
PUBLIK = {"pribadi": {"$ne": True}}  # dokumen lama tidak punya kolom ini


def _keluar(dok, pool=None):
    """Media siap kirim. Alamat media pribadi dibuat saat diminta dan tidak pernah disimpan di database."""
    hasil = {**publik(dok, "versi"), "pribadi": bool(dok.get("pribadi"))}
    if hasil["pribadi"]:
        hasil["tautan"] = (pool or CloudinaryPool()).tautan(dok)
    return hasil


def _ambil(id_):
    dok = db()["media"].find_one({"_id": oid(id_)})
    if not dok:
        raise AppError("Media tidak ditemukan.", 404, "tidak_ada")
    if dok.get("pribadi"):
        wajib_pribadi()
    return dok


@bp.get("/galeri")
def halaman():
    return render_template("galeri.html", pribadi=request.args.get("pribadi") == "1")


@bp.get("/api/media")
def daftar():
    pribadi = request.args.get("pribadi") == "1"
    if pribadi:
        wajib_pribadi()
    pool = CloudinaryPool()
    return jsonify([_keluar(d, pool) for d in db()["media"].find({"pribadi": True} if pribadi else PUBLIK).sort("dibuat", -1)])


@bp.post("/api/media/tanda-tangan")
def tanda_tangan():
    data = isi()
    db()  # jangan unggah bila metadata tidak akan bisa disimpan
    pool = CloudinaryPool()
    gagal = [str(s) for s in data.get("gagal") or []]
    slot = pool.slot_berikutnya(data.get("jenis"), gagal)
    tanda = pool.tanda_tangan_upload(slot, data["jenis"], data.get("pribadi") is True)
    return jsonify({**tanda, "batas": pool.batas_foto(slot) if data["jenis"] == "foto" else None})


@bp.post("/api/media")
def simpan():
    data = isi()
    pool = CloudinaryPool()
    slot, jenis, public_id = teks(data, "slot"), teks(data, "jenis"), teks(data, "public_id", maks=400, wajib=True)
    if jenis not in URUTAN or slot not in URUTAN[jenis]:
        raise AppError("Slot dan jenis media tidak cocok.")
    if not pool.sah(slot, public_id, data.get("version"), data.get("signature")):
        raise AppError("Data unggahan tidak sah.", 400, "tanda_salah")
    aman = teks(data, "secure_url", maks=2000, wajib=True)
    if urlparse(aman).scheme != "https" or urlparse(aman).hostname != "res.cloudinary.com":
        raise AppError("Alamat berkas tidak sah.", 400, "tanda_salah")
    # Hak akses dibaca dari alamat jawaban Cloudinary, bukan dari pengakuan browser.
    pribadi = f"/{HAK[True]}/" in urlparse(aman).path
    angka = lambda k: int(data.get(k) or 0)  # noqa: E731
    dok = {"slot": slot, "jenis": jenis, "public_id": public_id, "versi": angka("version"), "pribadi": pribadi,
           "url": "" if pribadi else teks(data, "url", maks=2000), "secure_url": "" if pribadi else aman,
           "nama": teks(data, "nama", "Nama", 200) or "Tanpa nama", "ukuran": angka("ukuran"), "lebar": angka("lebar"),
           "tinggi": angka("tinggi"), "durasi": float(data.get("durasi") or 0), "format": teks(data, "format", maks=20),
           "album": teks(data, "album", "Album", 60), "tag": daftar_tag(data), "dibuat": kini()}
    try:
        db()["media"].insert_one(dok)
    except DuplicateKeyError:  # kiriman ulang karena koneksi putus
        dok = db()["media"].find_one({"slot": slot, "public_id": public_id})
    except PyMongoError:
        try:
            pool.hapus(slot, public_id, jenis, pribadi)  # jangan tinggalkan berkas yatim
        except AppError:
            current_app.logger.error("Berkas yatim di slot %s: %s", slot, public_id)
        raise
    return jsonify(_keluar(dok, pool)), 201


@bp.put("/api/media/<id_>")
def ubah(id_):
    data = isi()
    nilai = {"nama": teks(data, "nama", "Nama", 200, wajib=True), "album": teks(data, "album", "Album", 60), "tag": daftar_tag(data)}
    db()["media"].update_one({"_id": _ambil(id_)["_id"]}, {"$set": nilai})
    return jsonify(ok=True, **nilai)


@bp.post("/api/media/<id_>/pribadi")
def pindah(id_):
    """Pindahkan media ke galeri pribadi atau kembalikan ke galeri biasa, termasuk hak akses berkasnya di Cloudinary."""
    pribadi, dok = isi().get("pribadi") is True, _ambil(id_)
    if bool(dok.get("pribadi")) != pribadi:
        pool = CloudinaryPool()
        hasil = pool.pindah(dok, pribadi)
        nilai = {"pribadi": pribadi, "versi": int(hasil.get("version") or 0), "url": "" if pribadi else str(hasil.get("url") or ""),
                 "secure_url": "" if pribadi else str(hasil["secure_url"])}
        try:
            db()["media"].update_one({"_id": dok["_id"]}, {"$set": nilai})
        except PyMongoError:
            try:
                pool.pindah(dok, not pribadi)
            except AppError:
                current_app.logger.error("Hak akses berkas di slot %s tidak cocok dengan database: %s", dok["slot"], dok["public_id"])
            raise
    return jsonify(ok=True)


@bp.delete("/api/media/<id_>")
def hapus(id_):
    dok = _ambil(id_)
    CloudinaryPool().hapus(dok["slot"], dok["public_id"], dok["jenis"], dok.get("pribadi"))
    db()["media"].delete_one({"_id": dok["_id"]})
    return jsonify(ok=True)
