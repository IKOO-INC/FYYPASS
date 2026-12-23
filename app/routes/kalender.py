import re
from datetime import date

from flask import Blueprint, jsonify, render_template, request

from ..errors import AppError
from ..services.db import db, oid
from ..services.kalender import ULANG, acara_dalam
from ..util import isi, kini, publik, tanggal, teks

bp = Blueprint("kalender", __name__)
WARNA = ("pinus", "laut", "bata", "kunyit", "plum", "batu")


@bp.get("/kalender")
def halaman():
    return render_template("kalender.html")


def _jam(data, kunci):
    jam = teks(data, kunci)
    if jam and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", jam):
        raise AppError("Jam belum benar.")
    return jam


def _baca(data):
    mulai = tanggal(data.get("mulai"), True, "Tanggal mulai")
    selesai = tanggal(data.get("selesai"), label="Tanggal selesai") or mulai
    jam_mulai, jam_selesai = _jam(data, "jam_mulai"), _jam(data, "jam_selesai")
    if not jam_mulai:
        jam_selesai = ""
    if selesai < mulai or (selesai == mulai and jam_selesai and jam_selesai < jam_mulai):
        raise AppError("Waktu selesai harus setelah waktu mulai.")
    ulang, sampai = teks(data, "ulang"), tanggal(data.get("sampai_ulang"), label="Batas ulang") or ""
    if ulang not in ULANG:
        raise AppError("Pilihan ulang tidak dikenal.")
    panjang = (date.fromisoformat(selesai) - date.fromisoformat(mulai)).days + 1
    if panjang > 366:
        raise AppError("Satu acara paling lama 366 hari.")
    if ulang and panjang > ULANG[ulang]:
        raise AppError(f"Acara {ulang} paling lama {ULANG[ulang]} hari supaya ulangannya tidak bertabrakan.")
    if ulang and sampai and sampai < mulai:
        raise AppError("Batas ulang harus setelah tanggal mulai.")
    warna = teks(data, "warna") or WARNA[0]
    if warna not in WARNA:
        raise AppError("Warna tidak dikenal.")
    return {"judul": teks(data, "judul", "Judul", 200, wajib=True), "mulai": mulai, "selesai": selesai, "jam_mulai": jam_mulai, "jam_selesai": jam_selesai,
            "warna": warna, "tempat": teks(data, "tempat", "Tempat", 300), "keterangan": teks(data, "keterangan", "Keterangan", 5000),
            "ulang": ulang, "sampai_ulang": sampai if ulang else "", "diubah": kini()}


@bp.get("/api/kalender")
def daftar():
    dari, sampai = tanggal(request.args.get("dari"), True), tanggal(request.args.get("sampai"), True)
    if not 0 <= (date.fromisoformat(sampai) - date.fromisoformat(dari)).days <= 400:
        raise AppError("Rentang tanggal terlalu panjang.")
    acara = [{**publik(e, "kecuali"), "tanggal": m, "akhir": s} for e, m, s in acara_dalam(db()["events"], dari, sampai)]
    tugas = [{k: v for k, v in publik(t).items() if k in ("id", "nama", "project", "status", "tenggat")}
             for t in db()["tasks"].find({"tenggat": {"$gte": dari, "$lte": sampai}}).sort([("tenggat", 1), ("nama", 1)])]
    return jsonify(acara=acara, tugas=tugas)


@bp.post("/api/kalender")
def tambah():
    dok = {**_baca(isi()), "kecuali": [], "dibuat": kini()}
    db()["events"].insert_one(dok)
    return jsonify(publik(dok)), 201


def _ambil(id_):
    dok = db()["events"].find_one({"_id": oid(id_)})
    if not dok:
        raise AppError("Acara tidak ditemukan.", 404, "tidak_ada")
    return dok


@bp.put("/api/kalender/<id_>")
def ubah(id_):
    lama, dok = _ambil(id_), _baca(isi())
    if (lama["mulai"], lama["ulang"]) != (dok["mulai"], dok["ulang"]):
        dok["kecuali"] = []  # tanggal ulangannya sudah bergeser
    db()["events"].update_one({"_id": lama["_id"]}, {"$set": dok})
    return jsonify(ok=True)


@bp.delete("/api/kalender/<id_>")
def hapus(id_):
    """Hapus acara, atau satu tanggal saja dari acara berulang (?tanggal=)."""
    satu = tanggal(request.args.get("tanggal"))
    if satu and _ambil(id_)["ulang"]:
        db()["events"].update_one({"_id": oid(id_)}, {"$addToSet": {"kecuali": satu}})
    else:
        db()["events"].delete_one({"_id": oid(id_)})
    return jsonify(ok=True)
