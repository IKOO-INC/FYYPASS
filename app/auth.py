"""Login, sesi, pembatas percobaan, dan penjaga semua route."""
import hashlib
import hmac
import time
from datetime import timedelta, timezone

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash

from .config import BATAS_IDLE_PRIBADI, BATAS_IDLE_VAULT, LAMA_KUNCI_LOGIN, MAKS_GAGAL_LOGIN, MASA_DEVELOPER, PERCOBAAN_LOGIN, di_vercel, env
from .errors import AppError, minta_json
from .services.db import manager
from .util import isi, kini, teks

bp = Blueprint("auth", __name__)
TERBUKA = {"auth.halaman_login", "auth.masuk", "static"}
_memori = {}  # pembatas cadangan selama MONGO_URI belum diisi


# ---------------------------------------------------------------- password

def _sidik(teks_):
    return hashlib.sha256(teks_.encode()).hexdigest()[:16]


def hash_berlaku(jenis):
    """jenis: 'app' atau 'dev'. Password yang diganti dari aplikasi menang,
    kecuali hash di environment diubah lagi sesudahnya (jalan pemulihan bila lupa)."""
    dari_env = env("APP_PASSWORD_HASH" if jenis == "app" else "DEV_PASSWORD_HASH")
    simpan = manager.kontrol().get(f"password_{jenis}") or {}
    if simpan.get("env") == _sidik(dari_env):
        return simpan["hash"]
    if not dari_env:
        raise AppError(f"{'APP' if jenis == 'app' else 'DEV'}_PASSWORD_HASH belum diatur di Environment Variables.", 503, "password_belum_diatur")
    return dari_env


def ganti_password(jenis, baru):
    dari_env = env("APP_PASSWORD_HASH" if jenis == "app" else "DEV_PASSWORD_HASH")
    manager.ubah_kontrol(**{f"password_{jenis}": {"hash": generate_password_hash(baru), "env": _sidik(dari_env), "diubah": kini()}})


# ---------------------------------------------------------------- pembatas percobaan

def _alamat():
    if di_vercel():
        return request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "?"
    return request.remote_addr or "?"


def _pesan_kunci(sampai):
    detik = max(1, int((sampai - kini()).total_seconds()))
    raise AppError(f"Terlalu banyak percobaan. Coba lagi {-(-detik // 60)} menit lagi.", 429, "terkunci", tunggu=detik)


def cek_password(jenis, sandi, cakupan):
    """Percobaan dihitung sebelum hash diperiksa, jadi permintaan paralel tidak bisa melewati batas."""
    kunci = f"{cakupan}:{_alamat()}"
    hash_ = hash_berlaku(jenis)
    habis = kini() + timedelta(seconds=LAMA_KUNCI_LOGIN)
    if manager.terpasang:
        koleksi = manager.utama()[PERCOBAAN_LOGIN]
        koleksi.delete_one({"_id": kunci, "kedaluwarsa": {"$lte": kini()}})
        dok = koleksi.find_one_and_update({"_id": kunci}, {"$inc": {"jumlah": 1}, "$setOnInsert": {"kedaluwarsa": habis}},
                                          upsert=True, return_document=ReturnDocument.AFTER)
        bersihkan = lambda: koleksi.delete_one({"_id": kunci})  # noqa: E731
    else:
        dok = _memori.get(kunci)
        if not dok or dok["kedaluwarsa"] <= kini():
            dok = _memori[kunci] = {"jumlah": 0, "kedaluwarsa": habis}
        dok["jumlah"] += 1
        bersihkan = lambda: _memori.pop(kunci, None)  # noqa: E731
    sampai = dok["kedaluwarsa"]
    sampai = sampai if sampai.tzinfo else sampai.replace(tzinfo=timezone.utc)
    if dok["jumlah"] > MAKS_GAGAL_LOGIN:
        _pesan_kunci(sampai)
    if check_password_hash(hash_, sandi):
        bersihkan()
        return
    sisa = MAKS_GAGAL_LOGIN - dok["jumlah"]
    if not sisa:
        _pesan_kunci(sampai)
    raise AppError(f"Password salah. Sisa {sisa} percobaan.", 401, "password_salah")


# ---------------------------------------------------------------- penjaga

def wajib_developer():
    if time.time() - session.get("dev", 0) > MASA_DEVELOPER:
        raise AppError("Sesi developer berakhir. Masuk lagi dengan password developer.", 401, "butuh_developer")


def wajib_vault_terbuka():
    if session.get("vault_kunci"):
        raise AppError("Masukkan password lagi untuk melihat sandi.", 401, "butuh_password")


def wajib_pribadi():
    """Galeri pribadi selalu butuh password sendiri dan tertutup lagi setelah beberapa menit tidak dipakai."""
    if time.time() - session.get("pribadi", 0) > BATAS_IDLE_PRIBADI:
        session.pop("pribadi", None)
        raise AppError("Masukkan password untuk membuka galeri pribadi.", 401, "butuh_pribadi")
    session["pribadi"] = int(time.time())


def _keluar():
    session.clear()
    if minta_json():
        raise AppError("Sesi berakhir. Silakan masuk lagi.", 401, "butuh_login")
    return redirect(url_for("auth.halaman_login"))


def pasang(app):
    @app.before_request
    def jaga():
        # Header khusus hanya bisa dikirim dari halaman kita sendiri (tanpa CORS), jadi ini menutup CSRF.
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("X-FYY") != "1":
            raise AppError("Permintaan ditolak.", 403, "csrf")
        if request.endpoint in TERBUKA:
            return None
        if not session.get("masuk"):
            return _keluar()
        try:
            sah = hmac.compare_digest(session.get("v", ""), _sidik(hash_berlaku("app")))
        except (AppError, PyMongoError):
            if minta_json():
                raise
            sah = True  # kerangka halaman tetap tampil dan menjelaskan masalah databasenya
        if not sah:
            return _keluar()
        sekarang = int(time.time())
        if sekarang - session.get("aktif", 0) > BATAS_IDLE_VAULT:
            session["vault_kunci"] = True
        if sekarang - session.get("aktif", 0) > 20:
            session["aktif"] = sekarang
        return None

    @app.after_request
    def kepala(r):
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "same-origin"
        r.headers["X-Robots-Tag"] = "noindex, nofollow"
        if request.endpoint != "static":
            r.headers["Cache-Control"] = "no-store"
        api = env("CLOUDINARY_API_BASE", "https://api.cloudinary.com") or "https://api.cloudinary.com"
        csp = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; object-src 'none'; "
               "worker-src 'self'; img-src 'self' data: blob: https://res.cloudinary.com; media-src 'self' blob: https://res.cloudinary.com; "
               f"connect-src 'self' {api}; base-uri 'none'; form-action 'self'")
        if di_vercel():
            csp += "; frame-ancestors 'none'"
            r.headers["Strict-Transport-Security"] = "max-age=31536000"
        r.headers["Content-Security-Policy"] = csp
        return r


# ---------------------------------------------------------------- route

@bp.get("/login")
def halaman_login():
    if session.get("masuk"):
        return redirect(url_for("dashboard.beranda"))
    return render_template("login.html")


@bp.post("/api/masuk")
def masuk():
    data = isi()
    nama, sandi = teks(data, "username", maks=100), teks(data, "password", maks=200, rapikan=False)
    if not nama or not sandi:
        raise AppError("Isi username dan password dulu.")
    benar = hmac.compare_digest(nama.lower().encode(), env("APP_USERNAME").lower().encode())
    try:
        # Username salah tetap melewati pemeriksaan yang sama supaya tidak bisa ditebak dari waktu respons.
        cek_password("app", sandi if benar else "\0" + sandi, "login")
    except AppError as e:
        if e.kode == "password_salah":
            e.pesan = e.pesan.replace("Password salah", "Username atau password salah")
        raise
    session.clear()
    session.permanent = True
    session.update(masuk=True, v=_sidik(hash_berlaku("app")), aktif=int(time.time()), lemah=len(sandi) < 8)
    return jsonify(ok=True, tujuan=url_for("dashboard.beranda"))


@bp.post("/api/keluar")
def keluar():
    session.clear()
    return jsonify(ok=True)


@bp.post("/api/buka-kunci")
def buka_kunci():
    cek_password("app", teks(isi(), "password", maks=200, rapikan=False), "login")
    session["vault_kunci"] = False
    session["aktif"] = int(time.time())
    return jsonify(ok=True)


@bp.post("/api/pribadi/buka")
def buka_pribadi():
    cek_password("app", teks(isi(), "password", maks=200, rapikan=False), "login")
    session["pribadi"] = int(time.time())
    return jsonify(ok=True)


@bp.post("/api/pribadi/perpanjang")
def perpanjang_pribadi():
    wajib_pribadi()
    return jsonify(ok=True)


@bp.post("/api/pribadi/kunci")
def kunci_pribadi():
    session.pop("pribadi", None)
    return jsonify(ok=True)


@bp.post("/api/password")
def ubah_password():
    data = isi()
    jenis = "dev" if data.get("jenis") == "dev" else "app"
    baru = teks(data, "baru", "Password baru", maks=200, wajib=True, rapikan=False)
    if len(baru) < 8:
        raise AppError("Password baru minimal 8 karakter.")
    cek_password(jenis, teks(data, "lama", maks=200, rapikan=False), "login" if jenis == "app" else "developer")
    ganti_password(jenis, baru)
    if jenis == "app":
        session.update(v=_sidik(hash_berlaku("app")), lemah=False)
    return jsonify(ok=True)
