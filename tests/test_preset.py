"""Preset jurnal: akun yang dipilih benar untuk semua template dan untuk bagan akun yang sudah diubah."""
import pytest

from app.services import akuntansi as ak
from app.services.preset import AKHIR, PRESET, preset_untuk

DAGANG_SAJA = {"beli-persediaan", "ongkos-angkut", "retur-jual", "persediaan-utang"}


def bagan(jenis, **ubah):
    """Bagan akun template; ubah={"6101": {"nama": "x"}} atau {"6101": None} untuk menghapus."""
    return [{**a, "_id": "id" + a["kode"], **(ubah.get(a["kode"]) or {})} for a in ak.template_akun(jenis) if ubah.get(a["kode"], 1) is not None]


def ambil(akun):
    return {p["id"]: p for p in preset_untuk(akun)}


@pytest.mark.parametrize("jenis", ["jasa", "dagang"])
def test_semua_preset_seimbang_dan_neraca_tetap_cocok(jenis):
    akun, hasil = bagan(jenis), []
    preset = ambil(akun)
    assert {p[0] for p in PRESET} - set(preset) == (DAGANG_SAJA if jenis == "jasa" else set())
    for i, p in enumerate(preset.values()):
        d = p["debit"]["akun_id"] or p["debit"]["pilihan"][0]
        baris = [{"akun_id": d, "debit": 1000 + i}, {"akun_id": p["kredit"]["akun_id"], "kredit": 1000 + i}]
        if p["hpp"]:
            baris += [{"akun_id": p["hpp"][0], "debit": 7}, {"akun_id": p["hpp"][1], "kredit": 7}]
        bersih, galat = ak.periksa_baris(baris, {a["_id"] for a in akun})
        assert not galat and d != p["kredit"]["akun_id"], p["id"]
        assert p["jenis"] == ("penyesuaian" if p["grup"] == AKHIR else "umum")
        hasil.append({"tanggal": "2026-01-10", "nomor": f"{i:03d}", "keterangan": p["nama"], "jenis": p["jenis"], "baris": bersih})
    buku = ak.Buku({"nama": "x"}, akun, hasil)
    assert buku.neraca("2026-01-31")["seimbang"] and buku.neraca_saldo("2026-01-31")["seimbang"]


def test_arah_debit_kredit():
    """Uang masuk selalu mendebit kas, uang keluar selalu mengkredit kas, penyesuaian tidak menyentuh kas."""
    kas = {"id1101", "id1102"}
    for p in preset_untuk(bagan("dagang")):
        d, k = p["debit"]["akun_id"] in kas, p["kredit"]["akun_id"] in kas
        assert (d, k) == {"Uang masuk": (True, False), "Uang keluar": (False, True), "Pindah uang": (True, True)}.get(p["grup"], (False, False)), p["id"]


def test_bagan_akun_yang_diubah():
    p = ambil(bagan("jasa", **{"6101": {"nama": "Honor Kru"}, "6103": {"kode": "6999"}, "6102": None, "3101": {"kode": "3900", "nama": "Modal Fyy"}}))
    assert p["bayar-gaji"]["debit"]["akun_id"] == "id6101"      # nama diganti, kode tetap
    assert p["bayar-listrik"]["debit"]["akun_id"] == "id6103"   # kode diganti, nama tetap
    assert p["setor-modal"]["kredit"]["akun_id"] == "id3101"    # dikenali dari perannya
    assert "bayar-sewa" not in p and "bayar-beban" in p         # akunnya dihapus
    # Kode yang dipakai ulang untuk kelompok lain tidak boleh salah masuk.
    assert "bayar-gaji" not in ambil(bagan("jasa", **{"6101": {"nama": "Piutang Karyawan", "kelompok": "aset", "sub": "lancar"}}))


def test_kas_tunggal_dan_kas_tambahan():
    satu = ambil(bagan("jasa", **{"1102": None}))
    assert "pindah-kas" not in satu and satu["terima-pinjaman"]["debit"] == {"akun_id": "id1101", "pilihan": ["id1101"], "kumpulan": "kas"}
    dompet = {"_id": "idD", "kode": "1109", "nama": "Dompet Digital", "kelompok": "aset", "sub": "lancar", "normal": "debit", "kas": True, "peran": ""}
    assert "idD" in ambil([*bagan("jasa"), dompet])["bayar-gaji"]["kredit"]["pilihan"]


def test_penjualan_dagang_bisa_mencatat_harga_pokok():
    p = ambil(bagan("dagang"))
    assert p["pendapatan-tunai"]["hpp"] == ["id5101", "id1104"] and p["bayar-gaji"]["hpp"] is None
