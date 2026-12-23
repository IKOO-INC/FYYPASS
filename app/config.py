"""Semua konfigurasi dibaca dari environment variable."""
import os

# Koleksi internal yang tidak pernah ikut backup/restore.
KONTROL = "_fyypass_kontrol"
PERCOBAAN_LOGIN = "_fyypass_percobaan"
AWALAN_RESTORE = "_restore_"

KOLEKSI_APP = ["vault", "notes", "media", "businesses", "accounts", "journals", "events", "bookmarks", "tasks", "db_connections"]

BATAS_IDLE_VAULT = 5 * 60        # detik tanpa aktivitas sebelum sandi minta password ulang
BATAS_IDLE_PRIBADI = 5 * 60      # detik galeri pribadi tetap terbuka sejak terakhir dipakai
MASA_DEVELOPER = 30 * 60         # detik sesi developer
MAKS_GAGAL_LOGIN = 5
LAMA_KUNCI_LOGIN = 15 * 60


def env(nama, bawaan=""):
    return os.environ.get(nama, bawaan).strip()


def di_vercel():
    return bool(env("VERCEL"))
