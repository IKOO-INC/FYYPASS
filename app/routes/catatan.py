from flask import Blueprint, jsonify, render_template, request

from ..errors import AppError
from ..services.db import db, oid
from ..util import daftar_tag, isi, kini, publik, teks

bp = Blueprint("catatan", __name__)


@bp.get("/catatan")
def halaman():
    return render_template("catatan.html")


def _baca(data):
    dok = {}
    if "judul" in data:
        dok["judul"] = teks(data, "judul", "Judul", 200)
    if "isi" in data:
        dok["isi"] = teks(data, "isi", "Isi catatan", 500_000, rapikan=False)
    if "folder" in data:
        dok["folder"] = teks(data, "folder", "Folder", 60)
    if "tag" in data:
        dok["tag"] = daftar_tag(data)
    for k in ("pin", "arsip"):
        if k in data:
            dok[k] = bool(data[k])
    if {"judul", "isi"} & dok.keys():
        dok["diubah"] = kini()
    return dok


@bp.get("/api/catatan")
def daftar():
    arsip = request.args.get("arsip") == "1"
    kolom = {"judul": 1, "folder": 1, "tag": 1, "pin": 1, "arsip": 1, "diubah": 1, "isi": 1}
    hasil = []
    for d in db()["notes"].find({"arsip": arsip}, kolom).sort([("pin", -1), ("diubah", -1)]):
        hasil.append(publik(d))
    return jsonify(hasil)


@bp.post("/api/catatan")
def tambah():
    waktu = kini()
    dok = {"judul": "", "isi": "", "folder": "", "tag": [], "pin": False, "arsip": False, "dibuat": waktu, **_baca(isi()), "diubah": waktu}
    dok["folder"] = dok.get("folder") or "Umum"  # catatan baru masuk folder Umum
    db()["notes"].insert_one(dok)
    return jsonify(publik(dok)), 201


@bp.put("/api/catatan/<id_>")
def ubah(id_):
    dok = _baca(isi())
    if not dok or not db()["notes"].update_one({"_id": oid(id_)}, {"$set": dok}).matched_count:
        raise AppError("Catatan tidak ditemukan.", 404, "tidak_ada")
    return jsonify(ok=True, diubah=dok.get("diubah"))


@bp.delete("/api/catatan/<id_>")
def hapus(id_):
    db()["notes"].delete_one({"_id": oid(id_)})
    return jsonify(ok=True)
