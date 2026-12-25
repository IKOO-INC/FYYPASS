import re

from flask import Blueprint, jsonify, render_template, request, session

from ..errors import AppError
from ..services.db import db, oid
from ..util import isi, kini, publik, tanggal, teks
from .galeri import PUBLIK

bp = Blueprint("project", __name__)
STATUS = ("belum", "jalan", "selesai")
MAKS_LABEL = 80


def usaha_aktif():
    return session.get("usaha") or ""


def _tugas_usaha(usaha_id):
    """Task milik usaha itu. Task lama yang belum punya usaha tetap tampil di semua usaha."""
    if not usaha_id:
        return {}
    return {"$or": [{"usaha_id": usaha_id}, {"usaha_id": {"$exists": False}}]}


@bp.get("/project")
def halaman():
    return render_template("project.html")


# ---------------------------------------------------------------- rujukan @

def _label(nilai):
    return " ".join(str(nilai or "").split())[:MAKS_LABEL].strip()


def _nama_catatan(n):
    return _label(n.get("judul")) or _label(n.get("isi", "")[:MAKS_LABEL]) or "Tanpa judul"


def _media(m):
    return {"jenis": m["jenis"], "nama": m["nama"], "secure_url": m["secure_url"], "pribadi": False}


@bp.get("/api/rujukan")
def rujukan():
    """Saran untuk "@": media galeri biasa dan catatan yang belum diarsipkan. Tanpa kata kunci, yang terbaru."""
    q = request.args.get("q", "").strip()[:80]
    pola = {"$regex": re.escape(q), "$options": "i"}
    cari = lambda *kolom: {"$or": [{k: pola} for k in kolom]} if q else {}  # noqa: E731
    media = db()["media"].find({**PUBLIK, **cari("nama", "album", "tag")}).sort("dibuat", -1).limit(6)
    catatan = db()["notes"].find({"arsip": False, **cari("judul", "isi", "tag")}).sort("diubah", -1).limit(6)
    return jsonify([{"jenis": "media", "id": str(m["_id"]), "nama": _label(m["nama"]), "ket": m["album"], "media": _media(m)} for m in media]
                   + [{"jenis": "catatan", "id": str(n["_id"]), "nama": _nama_catatan(n), "ket": n["folder"]} for n in catatan])


def _baca_rujukan(data, rincian):
    """Simpan hanya rujukan yang "@label"-nya masih tertulis di rincian."""
    hasil, label_terpakai = [], set()
    for r in data.get("rujukan") if isinstance(data.get("rujukan"), list) else []:
        if not isinstance(r, dict) or r.get("jenis") not in ("media", "catatan"):
            raise AppError("Rujukan tidak dikenal.")
        label = _label(r.get("label"))
        if label and label not in label_terpakai and f"@{label}" in rincian:
            label_terpakai.add(label)
            hasil.append({"jenis": r["jenis"], "id": oid(r.get("id")), "label": label})
    if len(hasil) > 50:
        raise AppError("Maksimal 50 rujukan dalam satu task.")
    return hasil


def _lengkapi(tugas):
    """Isi keadaan terbaru tiap rujukan. Media yang sudah pindah ke galeri pribadi tidak membawa alamat berkasnya."""
    id_ = {j: list({r["id"] for t in tugas for r in t.get("rujukan", []) if r["jenis"] == j}) for j in ("media", "catatan")}
    media = {m["_id"]: m for m in db()["media"].find({"_id": {"$in": id_["media"]}})} if id_["media"] else {}
    catatan = {n["_id"]: n for n in db()["notes"].find({"_id": {"$in": id_["catatan"]}}, {"judul": 1, "arsip": 1})} if id_["catatan"] else {}
    nama_usaha = {str(u["_id"]): u["nama"] for u in db()["businesses"].find()}

    def satu(r):
        dok = (media if r["jenis"] == "media" else catatan).get(r["id"])
        if not dok:
            return {**r, "keadaan": "hilang"}
        if r["jenis"] == "catatan":
            return {**r, "keadaan": "ada"}
        return {**r, "keadaan": "pribadi"} if dok.get("pribadi") else {**r, "keadaan": "ada", "media": _media(dok)}

    return [{**publik(t), "usaha": nama_usaha.get(t.get("usaha_id")) or "", "rujukan": [satu(r) for r in t.get("rujukan", [])]} for t in tugas]


# ---------------------------------------------------------------- task

def _baca(data):
    status = teks(data, "status") or STATUS[0]
    if status not in STATUS:
        raise AppError("Status tidak dikenal.")
    mulai, tenggat = tanggal(data.get("mulai"), label="Tanggal mulai") or "", tanggal(data.get("tenggat"), label="Tenggat") or ""
    if mulai and tenggat and tenggat < mulai:
        raise AppError("Tenggat harus setelah tanggal mulai.")
    rincian = teks(data, "rincian", "Rincian", 20_000)
    usaha_id = teks(data, "usaha_id", maks=60)
    if usaha_id and not db()["businesses"].find_one({"_id": oid(usaha_id)}):
        raise AppError("Usaha tidak dikenal.")
    return {"nama": teks(data, "nama", "Nama task", 200, wajib=True), "dari": teks(data, "dari", "Dari siapa", 100), "project": teks(data, "project", "Project", 100),
            "status": status, "mulai": mulai, "tenggat": tenggat, "rincian": rincian, "rujukan": _baca_rujukan(data, rincian),
            "usaha_id": usaha_id, "diubah": kini()}


@bp.get("/api/project")
def daftar():
    return jsonify(_lengkapi(list(db()["tasks"].find(_tugas_usaha(usaha_aktif())).sort("dibuat", -1))))


@bp.post("/api/project")
def tambah():
    dok = _baca(isi())
    dok["usaha_id"] = dok.get("usaha_id") or usaha_aktif()
    dok["dibuat"] = kini()
    db()["tasks"].insert_one(dok)
    return jsonify(_lengkapi([dok])[0]), 201


@bp.put("/api/project/<id_>")
def ubah(id_):
    data, id_ = isi(), oid(id_)
    if set(data) == {"status"}:
        if data["status"] not in STATUS:
            raise AppError("Status tidak dikenal.")
        dok = {"status": data["status"], "diubah": kini()}
    else:
        dok = _baca(data)
        if not dok.get("usaha_id"):
            dok["usaha_id"] = db()["tasks"].find_one({"_id": id_}, {"usaha_id": 1}).get("usaha_id") or usaha_aktif()
    if not db()["tasks"].update_one({"_id": id_}, {"$set": dok}).matched_count:
        raise AppError("Task tidak ditemukan.", 404, "tidak_ada")
    return jsonify(_lengkapi([db()["tasks"].find_one({"_id": id_})])[0])


@bp.delete("/api/project/<id_>")
def hapus(id_):
    db()["tasks"].delete_one({"_id": oid(id_)})
    return jsonify(ok=True)
