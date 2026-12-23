from urllib.parse import urlparse

from flask import Blueprint, current_app, jsonify, render_template
from pymongo.errors import DuplicateKeyError, PyMongoError

from ..errors import AppError
from ..services.cloudinary_pool import URUTAN, CloudinaryPool
from ..services.db import db, oid
from ..util import daftar_tag, isi, kini, publik, teks

bp = Blueprint("galeri", __name__)


@bp.get("/galeri")
def halaman():
    return render_template("galeri.html")


@bp.get("/api/media")
def daftar():
    return jsonify([publik(d) for d in db()["media"].find().sort("dibuat", -1)])


@bp.post("/api/media/tanda-tangan")
def tanda_tangan():
    data = isi()
    db()  # jangan unggah bila metadata tidak akan bisa disimpan
    pool = CloudinaryPool()
    gagal = [str(s) for s in data.get("gagal") or []]
    slot = pool.slot_berikutnya(data.get("jenis"), gagal)
    return jsonify(pool.tanda_tangan_upload(slot, data["jenis"]))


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
    angka = lambda k: int(data.get(k) or 0)  # noqa: E731
    dok = {"slot": slot, "jenis": jenis, "public_id": public_id, "url": teks(data, "url", maks=2000), "secure_url": aman,
           "nama": teks(data, "nama", "Nama", 200) or "Tanpa nama", "ukuran": angka("ukuran"), "lebar": angka("lebar"),
           "tinggi": angka("tinggi"), "durasi": float(data.get("durasi") or 0), "format": teks(data, "format", maks=20),
           "album": teks(data, "album", "Album", 60), "tag": daftar_tag(data), "dibuat": kini()}
    try:
        db()["media"].insert_one(dok)
    except DuplicateKeyError:  # kiriman ulang karena koneksi putus
        dok = db()["media"].find_one({"slot": slot, "public_id": public_id})
    except PyMongoError:
        try:
            pool.hapus(slot, public_id, jenis)  # jangan tinggalkan berkas yatim
        except AppError:
            current_app.logger.error("Berkas yatim di slot %s: %s", slot, public_id)
        raise
    return jsonify(publik(dok)), 201


@bp.put("/api/media/<id_>")
def ubah(id_):
    data = isi()
    nilai = {"nama": teks(data, "nama", "Nama", 200, wajib=True), "album": teks(data, "album", "Album", 60), "tag": daftar_tag(data)}
    if not db()["media"].update_one({"_id": oid(id_)}, {"$set": nilai}).matched_count:
        raise AppError("Media tidak ditemukan.", 404, "tidak_ada")
    return jsonify(ok=True, **nilai)


@bp.delete("/api/media/<id_>")
def hapus(id_):
    dok = db()["media"].find_one({"_id": oid(id_)})
    if not dok:
        raise AppError("Media tidak ditemukan.", 404, "tidak_ada")
    CloudinaryPool().hapus(dok["slot"], dok["public_id"], dok["jenis"])
    db()["media"].delete_one({"_id": dok["_id"]})
    return jsonify(ok=True)
