from datetime import date, datetime, timezone

from flask import request

from .errors import AppError


def kini():
    return datetime.now(timezone.utc)


def isi():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppError("Data yang dikirim tidak terbaca.")
    return data


def teks(data, kunci, label=None, maks=200, wajib=False, rapikan=True):
    nilai = data.get(kunci)
    nilai = "" if nilai is None else str(nilai)
    if rapikan:
        nilai = nilai.strip()
    if wajib and not nilai:
        raise AppError(f"{label or kunci} wajib diisi.")
    if len(nilai) > maks:
        raise AppError(f"{label or kunci} terlalu panjang (maksimal {maks} karakter).")
    return nilai


def tanggal(nilai, wajib=False, label="Tanggal"):
    if not nilai and not wajib:
        return None
    try:
        return date.fromisoformat(str(nilai)).isoformat()
    except ValueError:
        raise AppError(f"{label} belum benar.") from None


def daftar_tag(data, kunci="tag"):
    nilai = data.get(kunci) or []
    if isinstance(nilai, str):
        nilai = nilai.split(",")
    bersih = []
    for t in nilai:
        t = str(t).strip().lstrip("#")[:40]
        if t and t not in bersih:
            bersih.append(t)
    return bersih[:20]


def publik(dok, *buang):
    """Dokumen Mongo menjadi dict siap JSON dengan `id`."""
    hasil = {k: v for k, v in dok.items() if k != "_id" and k not in buang}
    hasil["id"] = str(dok["_id"])
    return hasil
