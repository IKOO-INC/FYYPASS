"""HEIC: pengonversi foto iPhone di browser (pekerja + pustaka vendor)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_vendor_ts_heic_ada_dan_dipasang(app):
    """Pustaka dekoder HEIC vendor harus disajikan sebagai modul ES."""
    s = app.test_client().get("/static/vendor/heic/ts-heic.js")
    assert s.status_code == 200
    isi = s.get_data(as_text=True)
    assert "decodeHeic" in isi and "isHeic" in isi
    # modul ES yang bisa diimpor oleh pekerja: tidak boleh bergantung node
    for kata in ("require(", "node:", "Buffer.from", "process.exit"):
        assert kata not in isi, kata


def test_vendor_lisensi_ada(app):
    s = app.test_client().get("/static/vendor/heic/LICENSE.md")
    assert s.status_code == 200
    assert "MIT" in s.get_data(as_text=True)


def test_pekerja_heic_ada_dan_mengimpor_vendor(app):
    s = app.test_client().get("/static/js/heic-kerja.js")
    assert s.status_code == 200
    isi = s.get_data(as_text=True)
    assert "/static/vendor/heic/ts-heic.js" in isi
    assert "decodeHeic" in isi and "isHeic" in isi
    assert "onmessage" in isi


def test_kompres_mengenali_heic(app):
    s = app.test_client().get("/static/js/kompres.js")
    assert s.status_code == 200
    isi = s.get_data(as_text=True)
    assert "heic-kerja.js" in isi
    assert "HEIC jadi JPG" in isi
    assert "bukaHeic" in isi


def test_csp_mengizinkan_pekerja(app):
    """CSP harus mengizinkan worker sendiri supaya dekoder HEIC bisa jalan."""
    s = app.test_client().get("/login")
    hdr = {k.lower(): v for k, v in s.headers.items()}
    csp = hdr.get("content-security-policy", "")
    assert "worker-src" in csp and "'self'" in csp


def test_fisik_fixture_heic_ada():
    """Fisik foto iPhone dipakai uji ujung dan dekoder vendor."""
    for nama in ("iphone-small.heic", "iphone-grid.heic"):
        f = ROOT / "tests" / "heic" / nama
        assert f.exists() and f.stat().st_size > 0
    # HEIC memakai magic bytes 'ftyp' di posisi 4
    untuk = ROOT / "tests" / "heic" / "iphone-small.heic"
    assert untuk.read_bytes()[4:8] == b"ftyp"
