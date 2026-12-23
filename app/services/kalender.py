"""Hitung kejadian acara kalender. Fungsi murni: tanggal teks YYYY-MM-DD, jam teks HH:MM, semuanya waktu Jakarta."""
from calendar import monthrange
from datetime import date, timedelta

# Panjang maksimal satu acara (hari) supaya ulangannya tidak saling menindih.
ULANG = {"": None, "harian": 1, "mingguan": 7, "bulanan": 28, "tahunan": 365}


def _mulai_ke(awal, ulang, n):
    """Tanggal mulai ulangan ke-n, atau None bila bulan itu tidak punya tanggalnya (31, atau 29 Februari)."""
    if ulang in ("harian", "mingguan"):
        return awal + timedelta(days=n * ULANG[ulang])
    bulan = awal.month - 1 + n * (12 if ulang == "tahunan" else 1)
    tahun, bulan = awal.year + bulan // 12, bulan % 12 + 1
    if tahun > 9999 or awal.day > monthrange(tahun, bulan)[1]:
        return None
    return date(tahun, bulan, awal.day)


def kejadian(acara, dari, sampai):
    """Pasangan (mulai, selesai) setiap kejadian yang menyentuh rentang dari..sampai."""
    awal, akhir = date.fromisoformat(acara["mulai"]), date.fromisoformat(acara["selesai"])
    d, s, panjang, ulang = date.fromisoformat(dari), date.fromisoformat(sampai), akhir - awal, acara.get("ulang") or ""
    if not ulang:
        return [(acara["mulai"], acara["selesai"])] if awal <= s and akhir >= d else []
    if acara.get("sampai_ulang"):
        s = min(s, date.fromisoformat(acara["sampai_ulang"]))
    kecuali, hasil = set(acara.get("kecuali") or []), []
    # Lompat ke dekat awal rentang; satu langkah mundur sebagai jaga-jaga.
    jarak = (d - panjang - awal).days
    n = max(0, jarak // {"harian": 1, "mingguan": 7, "bulanan": 31, "tahunan": 366}[ulang] - 1)
    while True:
        m = _mulai_ke(awal, ulang, n)
        n += 1
        if m is None:
            if n > 120_000:
                return hasil
            continue
        if m > s:
            return hasil
        if m + panjang >= d and m.isoformat() not in kecuali:
            hasil.append((m.isoformat(), (m + panjang).isoformat()))


def acara_dalam(koleksi, dari, sampai):
    """Semua kejadian dari koleksi `events` dalam rentang, urut tanggal lalu jam. Acara sepanjang hari lebih dulu."""
    saring = {"mulai": {"$lte": sampai}, "$or": [{"ulang": "", "selesai": {"$gte": dari}}, {"ulang": {"$ne": ""}}]}
    hasil = [(e, m, s) for e in koleksi.find(saring) for m, s in kejadian(e, dari, sampai)]
    return sorted(hasil, key=lambda x: (x[1], x[0]["jam_mulai"], x[0]["judul"].lower()))
