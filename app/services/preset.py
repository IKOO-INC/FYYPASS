"""Preset jurnal: jenis transaksi siap pakai. Pengguna mengisi satu nominal, akun debit dan kredit ditentukan di sini."""
from .akuntansi import TEMPLATE

# Sisi jurnal: kode akun template, atau salah satu kumpulan akun di KUMPULAN dengan kode bawaan sesudah titik dua.
KUMPULAN = {
    "kas": lambda a: a["kas"],
    "pendapatan": lambda a: a["kelompok"] == "pendapatan" and a["sub"] == "usaha" and a["normal"] == "kredit",
    "beban": lambda a: a["kelompok"] == "beban" and a["sub"] != "pokok",
}
MASUK, KELUAR, NANTI, PINDAH, AKHIR = "Uang masuk", "Uang keluar", "Belum dibayar", "Pindah uang", "Penyesuaian akhir bulan"

# id, grup, nama, debit, kredit
PRESET = [
    ("pendapatan-tunai", MASUK, "Terima pendapatan", "kas:1101", "pendapatan:4101"),
    ("terima-piutang", MASUK, "Pelanggan bayar piutang", "kas:1101", "1103"),
    ("terima-dp", MASUK, "Terima uang muka pelanggan", "kas:1101", "2103"),
    ("pendapatan-lain", MASUK, "Terima pendapatan lain-lain", "kas:1101", "4201"),
    ("setor-modal", MASUK, "Setor modal pemilik", "kas:1101", "3101"),
    ("terima-pinjaman", MASUK, "Terima pinjaman bank", "kas:1102", "2201"),

    ("bayar-gaji", KELUAR, "Bayar gaji", "6101", "kas:1101"),
    ("bayar-listrik", KELUAR, "Bayar listrik dan internet", "6103", "kas:1101"),
    ("bayar-sewa", KELUAR, "Bayar sewa bulan ini", "6102", "kas:1101"),
    ("bayar-transportasi", KELUAR, "Bayar transportasi", "6107", "kas:1101"),
    ("bayar-pemasaran", KELUAR, "Bayar iklan dan pemasaran", "6106", "kas:1101"),
    ("bayar-langganan", KELUAR, "Bayar langganan aplikasi", "6108", "kas:1101"),
    ("bayar-admin-bank", KELUAR, "Biaya administrasi bank", "6109", "kas:1102"),
    ("bayar-pajak", KELUAR, "Bayar pajak", "6110", "kas:1101"),
    ("bayar-beban", KELUAR, "Bayar beban lain", "beban:", "kas:1101"),
    ("beli-persediaan", KELUAR, "Beli barang dagang", "1104", "kas:1101"),
    ("ongkos-angkut", KELUAR, "Bayar ongkos angkut pembelian", "5102", "kas:1101"),
    ("retur-jual", KELUAR, "Kembalikan uang retur pelanggan", "4102", "kas:1101"),
    ("beli-perlengkapan", KELUAR, "Beli perlengkapan", "1105", "kas:1101"),
    ("beli-peralatan", KELUAR, "Beli peralatan", "1201", "kas:1101"),
    ("beli-kendaraan", KELUAR, "Beli kendaraan", "1203", "kas:1101"),
    ("sewa-dimuka", KELUAR, "Bayar sewa di muka", "1106", "kas:1101"),
    ("bayar-utang", KELUAR, "Bayar utang usaha", "2101", "kas:1101"),
    ("bayar-utang-gaji", KELUAR, "Bayar utang gaji", "2102", "kas:1101"),
    ("bayar-utang-pajak", KELUAR, "Bayar utang pajak", "2104", "kas:1101"),
    ("bayar-pinjaman", KELUAR, "Bayar pokok pinjaman bank", "2201", "kas:1102"),
    ("prive", KELUAR, "Ambil uang untuk pribadi", "3102", "kas:1101"),

    ("pendapatan-piutang", NANTI, "Pendapatan belum dibayar pelanggan", "1103", "pendapatan:4101"),
    ("beban-utang", NANTI, "Tagihan beban belum dibayar", "beban:", "2101"),
    ("persediaan-utang", NANTI, "Beli barang dagang, bayar nanti", "1104", "2101"),
    ("perlengkapan-utang", NANTI, "Beli perlengkapan, bayar nanti", "1105", "2101"),
    ("peralatan-utang", NANTI, "Beli peralatan, bayar nanti", "1201", "2101"),

    ("pindah-kas", PINDAH, "Pindah uang antar kas dan bank", "kas:1102", "kas:1101"),

    ("perlengkapan-terpakai", AKHIR, "Perlengkapan terpakai", "6104", "1105"),
    ("sewa-terpakai", AKHIR, "Sewa di muka terpakai", "6102", "1106"),
    ("susut-peralatan", AKHIR, "Penyusutan peralatan", "6105", "1202"),
    ("susut-kendaraan", AKHIR, "Penyusutan kendaraan", "6105", "1204"),
    ("gaji-terutang", AKHIR, "Gaji belum dibayar", "6101", "2102"),
    ("pajak-terutang", AKHIR, "Pajak belum dibayar", "6110", "2104"),
    ("dp-selesai", AKHIR, "Uang muka pelanggan jadi pendapatan", "2103", "pendapatan:4101"),
]
HPP = ("5101", "1104")
PAKAI_HPP = ("pendapatan-tunai", "pendapatan-piutang")

ACUAN = {}
for _daftar in TEMPLATE.values():
    for _kode, _nama, _kelompok, _sub, _normal, _kas, _peran in _daftar:
        _a = ACUAN.setdefault(_kode, {"nama": set(), "kelompok": _kelompok, "normal": _normal, "peran": _peran})
        _a["nama"].add(_nama.casefold())


def _cari(kode, akun):
    """Akun usaha yang setara dengan akun template: lewat peran, lalu nama, lalu kode. Kelompok dan saldo normal harus cocok."""
    acuan = ACUAN.get(kode)
    if not acuan:
        return None
    setara = [a for a in akun if a["kelompok"] == acuan["kelompok"] and a["normal"] == acuan["normal"]]
    if acuan["peran"]:
        return next((a for a in setara if a.get("peran") == acuan["peran"]), None)
    return next((a for a in setara if a["nama"].strip().casefold() in acuan["nama"]), None) or next((a for a in setara if a["kode"] == kode), None)


def _sisi(aturan, akun):
    """Kembalikan {akun_id, pilihan} atau None bila usaha ini tidak punya akunnya."""
    kumpulan, ada, kode = aturan.partition(":")
    bawaan = _cari(kode if ada else kumpulan, akun)
    if not ada:
        return bawaan and {"akun_id": str(bawaan["_id"]), "pilihan": [str(bawaan["_id"])]}
    pilihan = [a for a in akun if KUMPULAN[kumpulan](a)]
    if not pilihan:
        return None
    if bawaan not in pilihan:
        # "beban:" sengaja tanpa bawaan supaya jenis bebannya dipilih sendiri.
        bawaan = pilihan[0] if kode or len(pilihan) == 1 else None
    return {"akun_id": str(bawaan["_id"]) if bawaan else "", "pilihan": [str(a["_id"]) for a in pilihan], "kumpulan": kumpulan}


def preset_untuk(akun):
    """Preset yang bisa dipakai usaha ini. Preset yang akunnya tidak ada tidak ditampilkan."""
    hpp = [_cari(k, akun) for k in HPP]
    hasil = []
    for id_, grup, nama, debit, kredit in PRESET:
        d, k = _sisi(debit, akun), _sisi(kredit, akun)
        if not d or not k:
            continue
        if d.get("kumpulan") == k.get("kumpulan") == "kas":
            if len(d["pilihan"]) < 2:
                continue
            if d["akun_id"] == k["akun_id"]:
                d["akun_id"] = next(i for i in d["pilihan"] if i != k["akun_id"])
        hasil.append({"id": id_, "grup": grup, "nama": nama, "jenis": "penyesuaian" if grup == AKHIR else "umum", "debit": d, "kredit": k,
                      "hpp": [str(a["_id"]) for a in hpp] if id_ in PAKAI_HPP and all(hpp) else None})
    return hasil
