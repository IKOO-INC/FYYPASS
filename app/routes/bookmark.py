from urllib.parse import urlsplit

from flask import Blueprint, jsonify, render_template

from ..errors import AppError
from ..services.db import db, oid
from ..util import daftar_tag, isi, kini, publik, teks

bp = Blueprint("bookmark", __name__)


@bp.get("/bookmark")
def halaman():
    return render_template("bookmark.html")


def _alamat(data):
    """Hanya http dan https: skema lain seperti javascript: tidak boleh jadi tautan yang bisa diklik."""
    url = teks(data, "url", "Alamat link", 4000, wajib=True)
    if "://" not in url:
        url = "https://" + url
    try:
        u = urlsplit(url)
        sah = u.scheme.lower() in ("http", "https") and u.hostname and not any(c.isspace() for c in url)
        u.port  # noqa: B018 - memeriksa port
    except ValueError:
        sah = False
    if not sah:
        raise AppError("Alamat link belum benar. Contoh: https://contoh.com")
    return url, u.hostname.removeprefix("www.")


def _baca(data):
    url, host = _alamat(data)
    return {"url": url, "host": host, "judul": teks(data, "judul", "Judul", 200) or host, "kategori": teks(data, "kategori", "Kategori", 60),
            "keterangan": teks(data, "keterangan", "Keterangan", 1000), "tag": daftar_tag(data), "penting": data.get("penting") is True, "diubah": kini()}


@bp.get("/api/bookmark")
def daftar():
    return jsonify([publik(b) for b in db()["bookmarks"].find().sort([("penting", -1), ("dibuat", -1)])])


@bp.post("/api/bookmark")
def tambah():
    dok = {**_baca(isi()), "dibuat": kini()}
    db()["bookmarks"].insert_one(dok)
    return jsonify(publik(dok)), 201


@bp.put("/api/bookmark/<id_>")
def ubah(id_):
    data = isi()
    dok = {"penting": data["penting"] is True} if set(data) == {"penting"} else _baca(data)
    if not db()["bookmarks"].update_one({"_id": oid(id_)}, {"$set": dok}).matched_count:
        raise AppError("Bookmark tidak ditemukan.", 404, "tidak_ada")
    return jsonify(ok=True, **{k: v for k, v in dok.items() if k != "diubah"})


@bp.delete("/api/bookmark/<id_>")
def hapus(id_):
    db()["bookmarks"].delete_one({"_id": oid(id_)})
    return jsonify(ok=True)
