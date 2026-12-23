"""Alat developer: backup, restore, koneksi database, dan status sistem."""
import re
import secrets
import time

from bson import ObjectId, json_util
from flask import Blueprint, Response, jsonify, render_template, request, session
from pymongo import ReplaceOne
from pymongo.errors import BulkWriteError, PyMongoError

from ..auth import cek_password, wajib_developer
from ..config import AWALAN_RESTORE, KOLEKSI_APP, MASA_DEVELOPER
from ..errors import AppError
from ..services.cloudinary_pool import CloudinaryPool
from ..services.db import UTAMA, manager, oid
from ..services.vault import Vault
from ..util import isi, kini, teks

bp = Blueprint("developer", __name__)
OPSI = json_util.CANONICAL_JSON_OPTIONS
MAKS_HALAMAN = 2_500_000  # batas respons Vercel sekitar 4,5 MB
NAMA_KOLEKSI = re.compile(r"^[A-Za-z][A-Za-z0-9_\-]{0,59}$")


@bp.before_request
def jaga():
    if request.endpoint not in ("developer.halaman", "developer.masuk"):
        wajib_developer()


@bp.get("/developer")
def halaman():
    terbuka = time.time() - session.get("dev", 0) <= MASA_DEVELOPER
    return render_template("developer.html", terbuka=terbuka)


@bp.post("/developer/api/masuk")
def masuk():
    cek_password("dev", teks(isi(), "password", maks=200, rapikan=False), "developer")
    session["dev"] = int(time.time())
    return jsonify(ok=True)


@bp.post("/developer/api/keluar")
def keluar():
    session.pop("dev", None)
    return jsonify(ok=True)


# ---------------------------------------------------------------- koneksi

def _ping(id_, nama, nama_db):
    mulai = time.perf_counter()
    try:
        db = manager.ambil(id_)
        db.client.admin.command("ping")
        return {"id": id_, "nama": nama, "nama_db": db.name, "status": "aktif", "ms": round((time.perf_counter() - mulai) * 1000)}
    except (AppError, PyMongoError) as e:
        return {"id": id_, "nama": nama, "nama_db": nama_db, "status": "error",
                "pesan": e.pesan if isinstance(e, AppError) else "Tidak merespons"}


@bp.get("/developer/api/db")
def daftar_db():
    aktif = manager.id_aktif()
    hasil = [_ping(UTAMA, "Utama (MONGO_URI)", "")]
    for d in manager.utama()["db_connections"].find().sort("dibuat", 1):
        hasil.append(_ping(str(d["_id"]), d["nama"], d["nama_db"]))
    return jsonify([{**h, "aktif": h["id"] == aktif} for h in hasil])


def _baca_koneksi(data):
    nama = teks(data, "nama", "Nama koneksi", 60, wajib=True)
    nama_db = teks(data, "nama_db", "Nama database", 60) or "fyypass"
    if not re.match(r"^[A-Za-z0-9_\-]+$", nama_db):
        raise AppError("Nama database hanya boleh huruf, angka, garis bawah, dan strip.")
    return nama, manager.periksa_uri(teks(data, "uri", "URI", 1000, wajib=True)), nama_db


def _tes(uri):
    mulai = time.perf_counter()
    try:
        manager.klien(uri).admin.command("ping")
    except PyMongoError:
        raise AppError("Database tidak bisa dihubungi. Periksa URI, password, dan Network Access.", 502, "db_gagal") from None
    return round((time.perf_counter() - mulai) * 1000)


@bp.post("/developer/api/db/tes")
def tes_db():
    return jsonify(ok=True, ms=_tes(_baca_koneksi({"nama": "tes", **isi()})[1]))


@bp.post("/developer/api/db")
def tambah_db():
    nama, uri, nama_db = _baca_koneksi(isi())
    _tes(uri)
    id_ = ObjectId()
    manager.utama()["db_connections"].insert_one(
        {"_id": id_, "nama": nama, "nama_db": nama_db, "uri": Vault.dari_env().kunci(uri, f"db:{id_}"), "dibuat": kini()})
    return jsonify(id=str(id_)), 201


@bp.post("/developer/api/db/<id_>/aktifkan")
def aktifkan(id_):
    manager.ambil(id_).client.admin.command("ping")
    manager.ubah_kontrol(db_aktif=None if id_ == UTAMA else str(oid(id_)))
    session.pop("usaha", None)
    return jsonify(ok=True)


@bp.delete("/developer/api/db/<id_>")
def hapus_db(id_):
    if manager.id_aktif() == id_:
        raise AppError("Database ini sedang aktif. Pindah ke database lain dulu.", 409, "db_aktif")
    manager.utama()["db_connections"].delete_one({"_id": oid(id_)})
    return jsonify(ok=True)


@bp.get("/developer/api/status")
def status():
    try:
        vault = {"status": "aktif", "sidik": Vault.dari_env().sidik}
    except AppError as e:
        vault = {"status": "error", "pesan": e.pesan}
    return jsonify(cloudinary=CloudinaryPool().status(), vault=vault)


# ---------------------------------------------------------------- backup
# Dibaca per halaman lalu dirangkai jadi satu berkas di browser, supaya tidak menabrak batas respons Vercel.

@bp.get("/developer/api/db/<id_>/koleksi")
def koleksi(id_):
    db = manager.ambil(id_)
    nama = sorted(set(manager.koleksi_publik(db)) | set(KOLEKSI_APP))
    return jsonify(nama_db=db.name, koleksi=[{"nama": n, "jumlah": db[n].count_documents({})} for n in nama], sidik=Vault.dari_env().sidik)


@bp.get("/developer/api/db/<id_>/backup/<nama>")
def backup(id_, nama):
    _periksa_nama(nama)
    try:
        lewati = max(0, int(request.args.get("lewati", 0)))
    except ValueError:
        raise AppError("Halaman backup tidak sah.") from None
    potong, ukuran, habis = [], 0, True
    for dok in manager.ambil(id_)[nama].find().sort("_id", 1).skip(lewati).batch_size(200):
        teks_ = json_util.dumps(dok, json_options=OPSI, ensure_ascii=False)
        besar = len(teks_.encode())
        if potong and ukuran + besar > MAKS_HALAMAN:
            habis = False
            break
        potong.append(teks_)
        ukuran += besar
    kepala = f'{{"jumlah":{len(potong)},"habis":{"true" if habis else "false"},"dokumen":['
    return Response(kepala + ",".join(potong) + "]}", mimetype="application/json")


# ---------------------------------------------------------------- restore
# Semua dokumen ditampung dulu di koleksi sementara. Data asli baru disentuh saat `terapkan`.

def _periksa_nama(nama):
    if not NAMA_KOLEKSI.match(str(nama)) or str(nama).startswith("system"):
        raise AppError(f"Nama koleksi tidak sah: {str(nama)[:60]}")
    return nama


def _sementara(token, nama):
    if not re.match(r"^[0-9a-f]{12}$", str(token)):
        raise AppError("Sesi restore tidak sah.")
    return f"{AWALAN_RESTORE}{token}_{_periksa_nama(nama)}"


def _bersihkan(db):
    for n in db.list_collection_names():
        if n.startswith(AWALAN_RESTORE):
            db.drop_collection(n)


@bp.post("/developer/api/db/<id_>/restore/mulai")
def restore_mulai(id_):
    _bersihkan(manager.ambil(id_))
    return jsonify(token=secrets.token_hex(6))


@bp.post("/developer/api/db/<id_>/restore/kirim")
def restore_kirim(id_):
    data = isi()
    try:
        # `dokumen` berupa teks Extended JSON; get_json tidak boleh mengubah isinya.
        dokumen = json_util.loads(data.get("dokumen") or "[]", json_options=OPSI)
    except Exception:
        raise AppError("Isi berkas backup rusak atau bukan format FYYPASS.") from None
    if not isinstance(dokumen, list) or not all(isinstance(d, dict) and "_id" in d for d in dokumen):
        raise AppError("Isi berkas backup rusak atau bukan format FYYPASS.")
    tujuan = manager.ambil(id_)[_sementara(data.get("token"), data.get("koleksi"))]
    if dokumen:
        tujuan.bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in dokumen], ordered=False)
    return jsonify(ok=True, jumlah=len(dokumen))


@bp.post("/developer/api/db/<id_>/restore/terapkan")
def restore_terapkan(id_):
    data, db = isi(), manager.ambil(id_)
    nama, mode = _periksa_nama(data.get("koleksi")), data.get("mode")
    sementara = _sementara(data.get("token"), nama)
    if mode not in ("gabung", "timpa"):
        raise AppError("Pilih mode gabung atau timpa.")
    jumlah = db[sementara].count_documents({})
    if jumlah != data.get("jumlah"):
        raise AppError(f"Dokumen {nama} yang terkirim belum lengkap ({jumlah} dari {data.get('jumlah')}). Data asli belum diubah.", 409, "belum_lengkap")
    bentrok = 0
    if mode == "timpa":
        if jumlah:
            db[sementara].rename(nama, dropTarget=True)
        else:
            db[nama].delete_many({})
    else:
        paket = []
        for d in db[sementara].find():
            paket.append(ReplaceOne({"_id": d["_id"]}, d, upsert=True))
            if len(paket) == 500:
                bentrok += _tulis(db[nama], paket)
                paket = []
        bentrok += _tulis(db[nama], paket) if paket else 0
        db.drop_collection(sementara)
    return jsonify(ok=True, jumlah=jumlah - bentrok, bentrok=bentrok)


def _tulis(koleksi_, paket):
    try:
        koleksi_.bulk_write(paket, ordered=False)
        return 0
    except BulkWriteError as e:
        galat = e.details.get("writeErrors", [])
        if any(g.get("code") != 11000 for g in galat):
            raise
        return len(galat)


@bp.post("/developer/api/db/<id_>/restore/selesai")
def restore_selesai(id_):
    db = manager.ambil(id_)
    _bersihkan(db)
    manager.pasang_indeks(db)
    contoh, terbaca = db["vault"].find_one(), True
    if contoh:
        try:
            Vault.dari_env().buka(contoh["sandi"], f"vault:{contoh['_id']}")
        except AppError:
            terbaca = False
    return jsonify(ok=True, vault_terbaca=terbaca)
