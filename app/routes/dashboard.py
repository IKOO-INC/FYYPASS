import re

from bson import ObjectId
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

from ..services.akuntansi import hari_ini
from ..services.db import db
from ..util import publik
from .galeri import PUBLIK
from .keuangan import buku_usaha, daftar_usaha

bp = Blueprint("dashboard", __name__)


@bp.get("/")
def beranda():
    return render_template("beranda.html")


@bp.get("/favicon.ico")
def favicon():
    return redirect(url_for("static", filename="img/logo.svg"))


@bp.get("/api/ringkasan")
def ringkasan():
    d = db()
    usaha = daftar_usaha()
    pilih = next((u for u in usaha if u["id"] == session.get("usaha")), usaha[0] if usaha else None)
    hasil = {"sandi": d["vault"].count_documents({}), "catatan": d["notes"].count_documents({"arsip": False}),
             "foto": d["media"].count_documents({"jenis": "foto", **PUBLIK}), "video": d["media"].count_documents({"jenis": "video", **PUBLIK}),
             "catatan_baru": [{**publik(n, "isi"), "cuplikan": n.get("isi", "")[:160]}
                              for n in d["notes"].find({"arsip": False}).sort("diubah", -1).limit(4)],
             "media_baru": [publik(m) for m in d["media"].find(PUBLIK).sort("dibuat", -1).limit(6)],
             "usaha": pilih, "keuangan": None}
    if pilih:
        buku = buku_usaha(ObjectId(pilih["id"]))
        awal = hari_ini()[:8] + "01"
        hasil["keuangan"] = {**buku.ringkasan(), "laba_bulan_ini": buku.laba(awal, hari_ini())}
    return jsonify(hasil)


@bp.get("/api/cari")
def cari():
    q = request.args.get("q", "").strip()[:80]
    if len(q) < 2:
        return jsonify([])
    pola, d = {"$regex": re.escape(q), "$options": "i"}, db()
    atau = lambda *kolom: {"$or": [{k: pola} for k in kolom]}  # noqa: E731
    nama_usaha = {ObjectId(u["id"]): u["nama"] for u in daftar_usaha()}
    hasil = [{"jenis": "sandi", "judul": x["judul"], "ket": x.get("username") or x["kategori"], "url": f"/sandi#{x['_id']}"}
             for x in d["vault"].find(atau("judul", "username", "host"), {"sandi": 0}).limit(5)]
    hasil += [{"jenis": "catatan", "judul": x["judul"] or "Tanpa judul", "ket": x["folder"] or x["isi"][:60], "url": f"/catatan#{x['_id']}"}
              for x in d["notes"].find({"arsip": False, **atau("judul", "isi", "tag")}).limit(5)]
    hasil += [{"jenis": "media", "judul": x["nama"], "ket": x["album"] or x["jenis"].capitalize(), "url": f"/galeri#{x['_id']}"}
              for x in d["media"].find({**PUBLIK, **atau("nama", "album", "tag")}).limit(5)]
    hasil += [{"jenis": "jurnal", "judul": x["keterangan"], "ket": f"{x['nomor']}, {nama_usaha.get(x['usaha_id'], '')}",
               "url": f"/keuangan/jurnal?usaha={x['usaha_id']}#{x['_id']}"}
              for x in d["journals"].find(atau("keterangan", "nomor")).sort("tanggal", -1).limit(5)]
    return jsonify(hasil)
