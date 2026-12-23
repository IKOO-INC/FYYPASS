"""Angka acuan dihitung tangan, bukan disalin dari keluaran program."""
from itertools import count

import pytest

from app.services import akuntansi as ak

URUT = count(1)
AKUN = [{**a, "_id": a["kode"]} for a in ak.template_akun("dagang")]


def j(tanggal, jenis="umum", **baris):
    """j('2026-01-01', d1101=5, k3101=5)"""
    return {"tanggal": tanggal, "nomor": f"{next(URUT):04d}", "keterangan": "uji", "jenis": jenis,
            "baris": [{"akun_id": k[1:], "debit": v if k[0] == "d" else 0, "kredit": v if k[0] == "k" else 0} for k, v in baris.items()]}


JAN = [
    j("2026-01-02", d1101=50_000_000, k3101=50_000_000),                 # setoran modal
    j("2026-01-03", d1201=12_000_000, k1101=8_000_000, k2101=4_000_000),  # beli peralatan sebagian utang
    j("2026-01-05", d1104=10_000_000, k1101=10_000_000),                 # beli persediaan
    j("2026-01-10", d1101=9_000_000, d1103=6_000_000, k4101=15_000_000),  # jual, sebagian piutang
    j("2026-01-10", d5101=7_000_000, k1104=7_000_000),                   # HPP
    j("2026-01-25", d6101=2_500_000, k1101=2_500_000),                   # gaji
    j("2026-01-28", d3102=1_000_000, k1101=1_000_000),                   # prive
    j("2026-01-31", "penyesuaian", d6105=200_000, k1202=200_000),        # penyusutan
]
# Laba Jan = 15.000.000 - 7.000.000 - 2.500.000 - 200.000 = 5.300.000
# Kas Jan  = 50 - 8 - 10 + 9 - 2,5 - 1 = 37,5 juta


def nilai(tabel, label):
    return next(b["sel"][-1] for b in tabel["baris"] if label in b["sel"])


@pytest.fixture
def buku():
    return ak.Buku({"nama": "fyyMotion"}, AKUN, JAN)


def test_laba_rugi(buku):
    t = buku.laba_rugi("2026-01-01", "2026-01-31")
    assert t["nilai"] == 5_300_000
    assert nilai(t, "Laba kotor") == 8_000_000


def test_neraca_dan_modal_sama(buku):
    n = buku.neraca("2026-01-31")
    # Aset = kas 37,5 + piutang 6 + persediaan 3 + peralatan 12 - akumulasi 0,2 = 58,3 juta
    assert n["nilai"] == 58_300_000 and n["seimbang"]
    m = buku.perubahan_modal("2026-01-01", "2026-01-31")
    assert m["nilai"] == nilai(n, "Total Ekuitas") == 54_300_000  # 50 + 5,3 - 1


def test_neraca_saldo(buku):
    sebelum = buku.neraca_saldo("2026-01-31", "sebelum", "2026-01-01")
    assert sebelum["baris"][-1]["sel"][2:] == [69_000_000, 69_000_000]  # 50 modal + 4 utang + 15 penjualan
    sesudah = buku.neraca_saldo("2026-01-31")
    assert sesudah["baris"][-1]["sel"][2:] == [69_200_000, 69_200_000]


def test_kertas_kerja(buku):
    t = buku.neraca_lajur("2026-01-01", "2026-01-31")
    assert t["seimbang"]
    jumlah = next(b["sel"] for b in t["baris"] if b["sel"][1] == "Jumlah")
    assert jumlah[2:6] == [69_000_000, 69_000_000, 200_000, 200_000]
    laba = next(b["sel"] for b in t["baris"] if b["sel"][1] == "Laba bersih")
    assert laba[8] == laba[11] == 5_300_000


def test_arus_kas(buku):
    t = buku.arus_kas("2026-01-01", "2026-01-31")
    assert t["nilai"] == 37_500_000 and t["seimbang"]
    assert nilai(t, "Kas bersih Aktivitas Investasi") == -8_000_000
    assert nilai(t, "Kas bersih Aktivitas Pendanaan") == 49_000_000
    assert nilai(t, "Kas bersih Aktivitas Operasi") == -3_500_000


def test_buku_besar_saldo_berjalan(buku):
    t = buku.buku_besar("1101", "2026-01-05", "2026-01-31")
    assert [b["sel"][-1] for b in t["baris"]] == [42_000_000, 32_000_000, 41_000_000, 38_500_000, 37_500_000, 37_500_000]


def test_penutup_lalu_periode_berikutnya(buku):
    tutup = [{"tanggal": "2026-01-31", "nomor": f"JT{i}", "jenis": "penutup", **r} for i, r in enumerate(buku.rancang_penutup("2026-01-31"))]
    assert len(tutup) == 4
    for r in tutup:
        assert sum(b["debit"] for b in r["baris"]) == sum(b["kredit"] for b in r["baris"])
    feb = [j("2026-02-05", d1101=4_000_000, k4101=4_000_000)]
    b = ak.Buku({"nama": "x"}, AKUN, JAN + tutup + feb)
    assert b.laba_rugi("2026-01-01", "2026-01-31")["nilai"] == 5_300_000  # penutup tidak menghapus laporan
    neto = b.neto(b.pilih(None, "2026-01-31"))
    assert neto["3101"] == -54_300_000 and not neto["3103"] and not neto["3102"] and not neto["4101"]
    m = b.perubahan_modal("2026-02-01", "2026-02-28")
    assert nilai(m, "Modal awal") == 54_300_000 and m["nilai"] == 58_300_000
    assert not any("penutup" in r["sel"][0] for r in m["baris"])
    assert b.neraca("2026-02-28")["seimbang"]
    with pytest.raises(StopIteration):
        nilai(b.neraca("2026-01-31"), "Laba berjalan (belum ditutup)")
    assert b.rancang_penutup("2026-01-31") == []


def test_kertas_kerja_tanpa_tutup_buku():
    b = ak.Buku({"nama": "x"}, AKUN, JAN + [j("2026-02-05", d1101=4_000_000, k4101=4_000_000)])
    t = b.neraca_lajur("2026-02-01", "2026-02-28")
    laba = next(r["sel"] for r in t["baris"] if r["sel"][1] == "Laba bersih")
    assert t["seimbang"] and laba[8] == 4_000_000  # laba Januari tidak bocor ke kolom laba rugi


def test_rugi():
    b = ak.Buku({"nama": "x"}, AKUN, [j("2026-01-02", d1101=5, k3101=5), j("2026-01-03", d6101=3, k1101=3)])
    t = b.neraca_lajur("2026-01-01", "2026-01-31")
    assert t["seimbang"] and next(r["sel"] for r in t["baris"] if r["sel"][1] == "Rugi bersih")[9] == 3
    assert b.neraca("2026-01-31")["seimbang"]


@pytest.mark.parametrize("baris,potongan", [
    ([{"akun_id": "1", "debit": 100}, {"akun_id": "2", "kredit": 90}], "belum seimbang"),
    ([{"akun_id": "1", "debit": 100, "kredit": 100}, {"akun_id": "2", "kredit": 0}], "salah satu"),
    ([{"akun_id": "9", "debit": 100}, {"akun_id": "2", "kredit": 100}], "pilih akun"),
    ([{"akun_id": "1", "debit": -5}, {"akun_id": "2", "kredit": -5}], "negatif"),
    ([{"akun_id": "1", "debit": 1.5}, {"akun_id": "2", "kredit": 1.5}], "bulat"),
    ([], "dua baris"),
])
def test_validasi_jurnal(baris, potongan):
    assert potongan in ak.periksa_baris(baris, {"1", "2"})[1]


def test_format_rupiah():
    assert ak.rupiah(1250000) == "Rp\u00a01.250.000" and ak.rupiah(-5000) == "(Rp\u00a05.000)"
