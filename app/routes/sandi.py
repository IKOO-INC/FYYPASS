from bson import ObjectId
from flask import Blueprint, jsonify, render_template

from ..auth import wajib_vault_terbuka
from ..errors import AppError
from ..services.db import db, oid
from ..services.vault import Vault
from ..util import isi, kini, publik, teks

bp = Blueprint("sandi", __name__)
KATEGORI = ["Database", "Hosting", "Akun", "Lainnya"]


@bp.get("/sandi")
def halaman():
    return render_template("sandi.html", kategori=KATEGORI)


def _baca(data):
    kategori = teks(data, "kategori")
    if kategori not in KATEGORI:
        raise AppError("Pilih kategori yang tersedia.")
    return {"judul": teks(data, "judul", "Judul", 120, wajib=True), "kategori": kategori,
            "username": teks(data, "username", "Username", 300), "host": teks(data, "host", "Host atau URL", 1000),
            "catatan": teks(data, "catatan", "Catatan", 5000), "diubah": kini()}


@bp.get("/api/sandi")
def daftar():
    return jsonify([publik(d, "sandi") for d in db()["vault"].find({}, {"sandi": 0}).sort("diubah", -1)])


@bp.post("/api/sandi")
def tambah():
    data = isi()
    dok = _baca(data)
    sandi = teks(data, "sandi", "Sandi", 5000, wajib=True, rapikan=False)
    dok["_id"] = ObjectId()
    dok["sandi"] = Vault.dari_env().kunci(sandi, f"vault:{dok['_id']}")
    dok["dibuat"] = dok["diubah"]
    db()["vault"].insert_one(dok)
    return jsonify(publik(dok, "sandi")), 201


@bp.put("/api/sandi/<id_>")
def ubah(id_):
    data, id_ = isi(), oid(id_)
    dok = _baca(data)
    sandi = teks(data, "sandi", "Sandi", 5000, rapikan=False)
    if sandi:  # kosong berarti sandi lama dipertahankan
        dok["sandi"] = Vault.dari_env().kunci(sandi, f"vault:{id_}")
    if not db()["vault"].update_one({"_id": id_}, {"$set": dok}).matched_count:
        raise AppError("Sandi tidak ditemukan.", 404, "tidak_ada")
    return jsonify(publik({**dok, "_id": id_}, "sandi"))


@bp.delete("/api/sandi/<id_>")
def hapus(id_):
    db()["vault"].delete_one({"_id": oid(id_)})
    return jsonify(ok=True)


@bp.post("/api/sandi/<id_>/buka")
def buka(id_):
    wajib_vault_terbuka()
    dok = db()["vault"].find_one({"_id": oid(id_)}, {"sandi": 1})
    if not dok:
        raise AppError("Sandi tidak ditemukan.", 404, "tidak_ada")
    return jsonify(sandi=Vault.dari_env().buka(dok["sandi"], f"vault:{dok['_id']}"))
