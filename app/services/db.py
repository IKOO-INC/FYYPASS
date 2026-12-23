"""Koneksi MongoDB: utama dari env, tambahan dari koleksi db_connections."""
import hashlib
import re
import time

from bson import ObjectId
from bson.errors import InvalidId
from flask import g
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import PyMongoError

from ..config import AWALAN_RESTORE, KONTROL, PERCOBAAN_LOGIN, env
from ..errors import AppError
from .vault import Vault

UTAMA = "utama"

INDEKS = {
    "vault": [([("kategori", ASCENDING), ("judul", ASCENDING)], {})],
    "notes": [([("arsip", ASCENDING), ("pin", DESCENDING), ("diubah", DESCENDING)], {})],
    "media": [([("dibuat", DESCENDING)], {}), ([("slot", ASCENDING), ("public_id", ASCENDING)], {"unique": True})],
    "accounts": [([("usaha_id", ASCENDING), ("kode", ASCENDING)], {"unique": True})],
    "journals": [([("usaha_id", ASCENDING), ("tanggal", ASCENDING)], {}),
                 ([("usaha_id", ASCENDING), ("nomor", ASCENDING)], {"unique": True}),
                 ([("baris.akun_id", ASCENDING)], {})],
    "events": [([("mulai", ASCENDING)], {})],
    "bookmarks": [([("penting", DESCENDING), ("dibuat", DESCENDING)], {})],
    "tasks": [([("tenggat", ASCENDING)], {})],
}


class DbManager:
    """Menyimpan MongoClient di level modul supaya dipakai ulang antar invocation."""

    def __init__(self, pabrik=MongoClient):
        self.pabrik = pabrik
        self._klien = {}
        self._gagal = {}      # koneksi mati: jangan menunggu timeout berulang kali
        self._terindeks = set()

    # ---- klien

    def klien(self, uri):
        sidik = hashlib.sha256(uri.encode()).hexdigest()
        if sidik not in self._klien:
            try:
                self._klien[sidik] = self.pabrik(
                    uri, serverSelectionTimeoutMS=4000, connectTimeoutMS=4000, socketTimeoutMS=25000,
                    maxPoolSize=5, minPoolSize=0, maxIdleTimeMS=60000, retryWrites=True, tz_aware=True, appname="fyypass")
            except (PyMongoError, ValueError) as e:
                raise AppError("Alamat database tidak bisa dibaca. Periksa kembali URI-nya.", 503, "db_uri_salah") from e
        return self._klien[sidik]

    @staticmethod
    def periksa_uri(uri):
        if not re.match(r"^mongodb(\+srv)?://[^\s]+$", uri or ""):
            raise AppError("URI harus diawali mongodb:// atau mongodb+srv://")
        return uri

    # ---- database

    @property
    def terpasang(self):
        return bool(env("MONGO_URI"))

    def utama(self):
        if not self.terpasang:
            raise AppError("Database belum dihubungkan. Isi MONGO_URI di Environment Variables Vercel, lalu deploy ulang.",
                           503, "db_belum_diatur")
        return self._siapkan(env("MONGO_URI"), env("MONGO_DB_NAME", "fyypass") or "fyypass")

    def _siapkan(self, uri, nama):
        kunci = hashlib.sha256(f"{uri}|{nama}".encode()).hexdigest()
        if time.time() - self._gagal.get(kunci, 0) < 8:
            raise AppError("Database tidak merespons. Periksa MONGO_URI dan Network Access di MongoDB Atlas, lalu coba lagi.",
                           503, "db_gagal")
        db = self.klien(uri)[nama]
        if kunci not in self._terindeks:
            try:
                self.pasang_indeks(db)
            except PyMongoError:
                self._gagal[kunci] = time.time()
                raise
            self._terindeks.add(kunci)
        return db

    @staticmethod
    def pasang_indeks(db):
        for koleksi, daftar in INDEKS.items():
            for kunci, opsi in daftar:
                db[koleksi].create_index(kunci, **opsi)
        db[PERCOBAAN_LOGIN].create_index("kedaluwarsa", expireAfterSeconds=0)

    def catatan_koneksi(self, id_):
        try:
            dok = self.utama()["db_connections"].find_one({"_id": ObjectId(str(id_))})
        except InvalidId:
            dok = None
        if not dok:
            raise AppError("Koneksi database tidak ditemukan.", 404, "tidak_ada")
        return dok

    def ambil(self, id_):
        if id_ in (None, "", UTAMA):
            return self.utama()
        dok = self.catatan_koneksi(id_)
        return self._siapkan(Vault.dari_env().buka(dok["uri"], f"db:{dok['_id']}"), dok["nama_db"])

    # ---- dokumen kontrol (password yang diganti dari app, database aktif)

    def kontrol(self):
        """Dibaca sekali per request. {} bila MONGO_URI memang belum diisi."""
        if "kontrol" not in g:
            g.kontrol = (self.utama()[KONTROL].find_one({"_id": "kontrol"}) or {}) if self.terpasang else {}
        return g.kontrol

    def ubah_kontrol(self, **nilai):
        self.utama()[KONTROL].update_one({"_id": "kontrol"}, {"$set": nilai}, upsert=True)
        g.pop("kontrol", None)

    def id_aktif(self):
        return self.kontrol().get("db_aktif") or UTAMA

    def aktif(self):
        if "db_aktif" not in g:
            g.db_aktif = self.ambil(self.id_aktif())
        return g.db_aktif

    # ---- util

    @staticmethod
    def koleksi_publik(db):
        tersembunyi = (KONTROL, PERCOBAAN_LOGIN, "system.", AWALAN_RESTORE)
        return sorted(n for n in db.list_collection_names() if not n.startswith(tersembunyi))


manager = DbManager()


def db():
    """Database aktif untuk request ini."""
    return manager.aktif()


def oid(nilai, pesan="Data tidak ditemukan."):
    try:
        return ObjectId(str(nilai))
    except InvalidId:
        raise AppError(pesan, 404, "tidak_ada") from None
