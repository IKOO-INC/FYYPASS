import json
import time

import pytest
from bson import json_util

from conftest import PASSWORD, PASSWORD_DEV, Klien


# ---------------------------------------------------------------- masuk & penjaga

def test_semua_route_dilindungi(app):
    c = app.test_client()
    for r in app.url_map.iter_rules():
        if r.endpoint in ("static", "auth.halaman_login", "auth.masuk"):
            continue
        url = r.rule
        for a in r.arguments:
            url = url.replace(f"<{a}>", "a" * 24)
        for m in r.methods - {"HEAD", "OPTIONS"}:
            s = c.open(url, method=m, headers={"X-FYY": "1"}, json={}).status_code
            assert s in (302, 401), (m, url, s)


def test_masuk_dan_cookie(anon):
    r = anon.masuk()
    assert r.status_code == 200
    kue = r.headers["Set-Cookie"]
    assert "HttpOnly" in kue and "SameSite=Lax" in kue
    assert anon.get("/").status_code == 200


def test_cookie_secure_di_vercel(lingkungan, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    from app import create_app
    assert "Secure" in Klien(create_app()).masuk().headers["Set-Cookie"]


def test_pembatas_percobaan(anon):
    kode = [anon.masuk("salah").status_code for _ in range(6)]
    assert kode == [401, 401, 401, 401, 429, 429]
    r = anon.masuk()  # password benar pun ditolak selama terkunci
    assert r.status_code == 429 and "menit" in r.json["error"]


def test_csrf(k):
    assert k.c.post("/api/catatan", json={}).status_code == 403


def test_ganti_password_memutus_sesi_lain(app, k):
    lain = Klien(app)
    lain.masuk()
    assert k.post("/api/password", {"lama": PASSWORD, "baru": "pendek"}).status_code == 400
    assert k.post("/api/password", {"lama": PASSWORD, "baru": "password-baru-9"}).status_code == 200
    assert k.get("/api/catatan").status_code == 200
    assert lain.get("/api/catatan").status_code == 401
    assert Klien(app).masuk().status_code == 401
    assert Klien(app).masuk("password-baru-9").status_code == 200


# ---------------------------------------------------------------- sandi

ENTRI = {"judul": "Atlas", "kategori": "Database", "username": "root", "sandi": "rahasia#1", "host": "cluster0", "catatan": ""}


def test_sandi_terenkripsi(k, lingkungan):
    id_ = k.post("/api/sandi", ENTRI).json["id"]
    mentah = lingkungan.utama()["vault"].find_one()
    assert mentah["sandi"].startswith("v1:") and "rahasia#1" not in str(mentah)
    assert "sandi" not in k.get("/api/sandi").json[0]
    assert k.post(f"/api/sandi/{id_}/buka").json["sandi"] == "rahasia#1"
    k.put(f"/api/sandi/{id_}", {**ENTRI, "judul": "Atlas 2", "sandi": ""})
    assert k.post(f"/api/sandi/{id_}/buka").json["sandi"] == "rahasia#1"


def test_sandi_minta_password_setelah_idle(k):
    id_ = k.post("/api/sandi", ENTRI).json["id"]
    with k.c.session_transaction() as s:
        s["aktif"] = int(time.time()) - 600
    k.get("/api/sandi")  # memuat halaman lagi tidak boleh membuka kunci
    r = k.post(f"/api/sandi/{id_}/buka")
    assert r.status_code == 401 and r.json["kode"] == "butuh_password"
    assert k.post("/api/buka-kunci", {"password": "x"}).status_code == 401
    assert k.post("/api/buka-kunci", {"password": PASSWORD}).status_code == 200
    assert k.post(f"/api/sandi/{id_}/buka").status_code == 200


def test_kunci_vault_berbeda(k, monkeypatch):
    id_ = k.post("/api/sandi", ENTRI).json["id"]
    monkeypatch.setenv("VAULT_KEY", "cd" * 32)
    assert k.post(f"/api/sandi/{id_}/buka").json["kode"] == "vault_kunci_beda"


# ---------------------------------------------------------------- catatan

def test_catatan(k):
    id_ = k.post("/api/catatan", {"judul": "Ide"}).json["id"]
    k.put(f"/api/catatan/{id_}", {"isi": "halo 😀", "tag": ["kerja", "kerja"], "folder": "Studio", "pin": True})
    n = k.get("/api/catatan").json[0]
    assert (n["isi"], n["tag"], n["pin"], n["folder"]) == ("halo 😀", ["kerja"], True, "Studio")
    k.put(f"/api/catatan/{id_}", {"arsip": True})
    assert k.get("/api/catatan").json == [] and len(k.get("/api/catatan?arsip=1").json) == 1
    assert k.get("/api/cari?q=(").status_code == 200


# ---------------------------------------------------------------- galeri

def unggah(k, jenis, pribadi=False):
    """Meniru browser: minta tanda tangan, unggah, minta slot berikutnya bila gagal."""
    import requests
    gagal, dicoba = [], []
    while True:
        r = k.post("/api/media/tanda-tangan", {"jenis": jenis, "gagal": gagal, "pribadi": pribadi})
        if r.status_code != 200:
            return dicoba, r
        t = r.json
        dicoba.append(t["slot"])
        u = requests.post(t["url"], data=t["param"], files={"file": ("x.bin", b"123")})
        if u.ok:
            return dicoba, k.post("/api/media", {**u.json(), "slot": t["slot"], "jenis": jenis, "nama": "x", "ukuran": 3})
        gagal.append(t["slot"])


@pytest.mark.parametrize("jenis,rusak,dicoba", [
    ("foto", "", "a"), ("foto", "a", "ab"), ("foto", "ab", "abc"),
    ("video", "", "d"), ("video", "d", "de"), ("video", "def", "defg")])
def test_urutan_slot(k, awan, jenis, rusak, dicoba):
    awan.rusak = set(rusak)
    urut, r = unggah(k, jenis)
    assert "".join(urut) == dicoba and r.status_code == 201
    m = k.get("/api/media").json[0]
    assert m["slot"] == dicoba[-1] and m["jenis"] == jenis and m["secure_url"].startswith("https://res.cloudinary.com/")


@pytest.mark.parametrize("jenis", ["foto", "video"])
def test_semua_slot_gagal(k, awan, jenis):
    awan.rusak = set("abcdefg")
    urut, r = unggah(k, jenis)
    assert "".join(urut) == {"foto": "abc", "video": "defg"}[jenis]
    assert r.json["error"] == f"Semua slot {jenis} penuh atau error." and k.get("/api/media").json == []


def test_batas_foto_dari_cloudinary(k, awan):
    minta = lambda jenis, gagal=(): k.post("/api/media/tanda-tangan", {"jenis": jenis, "gagal": list(gagal)}).json["batas"]  # noqa: E731
    awan.batas = {"image_max_size_bytes": 20971520, "image_max_px": 50000000}
    assert minta("foto") == {"byte": 20971520, "piksel": 50000000}
    awan.rusak = {"a", "b"}
    assert minta("foto")["byte"] == 20971520  # masih diingat
    assert minta("foto", ["a"]) == {"byte": 10485760, "piksel": 25000000}  # tidak bisa ditanya: batas paket gratis
    awan.batas = {}
    assert minta("foto", ["a", "b"])["byte"] == 10485760
    assert minta("video") is None


@pytest.mark.parametrize("kosong", ["", {}, None, {"cloud_name": "awan-a", "api_key": "", "api_secret": ""}])
def test_slot_tanpa_kunci_dilewati(k, awan, monkeypatch, kosong):
    monkeypatch.setenv("CLAUDINARY_DB", awan.env(a=kosong)["CLAUDINARY_DB"])
    assert "".join(unggah(k, "foto")[0]) == "b"


@pytest.mark.parametrize("isi, pesan", [("", "belum diatur"), ('{"a": ""}', "belum diatur"),
                                        ('{"a": {"api_secret": "RAHASIA"}', "bukan JSON"), ('["RAHASIA"]', "objek JSON")])
def test_claudinary_db_kosong_atau_salah(dev, awan, monkeypatch, isi, pesan):
    monkeypatch.setenv("CLAUDINARY_DB", isi)
    r = unggah(dev, "foto")[1]
    assert r.status_code == 503 and pesan in r.json["error"] and "RAHASIA" not in r.text
    r = dev.get("/developer/api/status")
    assert r.status_code == 200 and len(r.json["cloudinary"]) == 7 and "RAHASIA" not in r.text


def test_claudinary_db_huruf_besar_dan_kunci_angka(monkeypatch):
    from app.services.cloudinary_pool import baca_slot
    monkeypatch.setenv("CLAUDINARY_DB", '{"D": {"cloud_name": " awan ", "api_key": 123456, "api_secret": "x"}}')
    slot, salah = baca_slot()
    assert not salah and slot["d"].siap and (slot["d"].cloud, slot["d"].kunci) == ("awan", "123456")


def test_hapus_di_slot_yang_benar(k, awan):
    awan.rusak = {"a"}
    id_ = unggah(k, "foto")[1].json["id"]
    awan.rusak = {"b"}
    assert k.delete(f"/api/media/{id_}").status_code == 502 and len(k.get("/api/media").json) == 1
    awan.rusak = set()
    assert k.delete(f"/api/media/{id_}").status_code == 200
    assert k.get("/api/media").json == [] and awan.berkas == {} and awan.log[-1] == ("b", "destroy")


def kode(r):
    return r.status_code, r.json.get("kode")


def test_galeri_pribadi_terkunci_dan_tidak_bocor(k, awan, lingkungan):
    from conftest import PASSWORD
    biasa = unggah(k, "foto")[1].json["id"]
    m = unggah(k, "video", pribadi=True)[1].json
    assert m["pribadi"] and m["secure_url"] == "" and "/video/authenticated/s--" in m["tautan"]["besar"]
    assert awan.berkas[("d", m["public_id"])] == ("video", "authenticated")
    dok = lingkungan.utama()["media"].find_one({"pribadi": True})
    assert dok["url"] == dok["secure_url"] == "" and "tautan" not in dok

    # Terkunci: tidak muncul di mana pun dan tidak bisa disentuh.
    assert [x["id"] for x in k.get("/api/media").json] == [biasa]
    r = k.get("/api/ringkasan").json
    assert (r["foto"], r["video"], len(r["media_baru"])) == (1, 0, 1)
    assert [x["url"] for x in k.get("/api/cari?q=foto").json + k.get("/api/cari?q=xx").json if m["id"] in x["url"]] == []
    for r in (k.get("/api/media?pribadi=1"), k.put(f"/api/media/{m['id']}", {"nama": "y"}), k.delete(f"/api/media/{m['id']}"),
              k.post(f"/api/media/{m['id']}/pribadi", {"pribadi": False})):
        assert kode(r) == (401, "butuh_pribadi")

    assert kode(k.post("/api/pribadi/buka", {"password": "salah"})) == (401, "password_salah")
    assert k.post("/api/pribadi/buka", {"password": PASSWORD}).status_code == 200
    assert [x["id"] for x in k.get("/api/media?pribadi=1").json] == [m["id"]]
    assert k.post("/api/pribadi/kunci").status_code == 200
    assert kode(k.get("/api/media?pribadi=1")) == (401, "butuh_pribadi")

    # Tertutup sendiri setelah lama tidak dipakai.
    k.post("/api/pribadi/buka", {"password": PASSWORD})
    with k.c.session_transaction() as s:
        s["pribadi"] -= 301
    assert kode(k.get("/api/media?pribadi=1")) == (401, "butuh_pribadi")


def test_pindah_pribadi_mengubah_hak_akses_berkas(k, awan):
    from conftest import PASSWORD
    awan.rusak = {"a"}
    m = unggah(k, "foto")[1].json
    awan.rusak = {"b"}
    assert k.post(f"/api/media/{m['id']}/pribadi", {"pribadi": True}).status_code == 502
    assert len(k.get("/api/media").json) == 1  # gagal di Cloudinary: tidak ada yang berubah
    awan.rusak = set()
    assert k.post(f"/api/media/{m['id']}/pribadi", {"pribadi": True}).status_code == 200
    assert awan.berkas[("b", m["public_id"])] == ("image", "authenticated") and k.get("/api/media").json == []
    k.post("/api/pribadi/buka", {"password": PASSWORD})
    p = k.get("/api/media?pribadi=1").json[0]
    assert p["secure_url"] == "" and "/awan-b/image/authenticated/s--" in p["tautan"]["mini"]
    assert k.post(f"/api/media/{m['id']}/pribadi", {"pribadi": False}).status_code == 200
    assert awan.berkas[("b", m["public_id"])] == ("image", "upload")
    assert "/image/upload/" in k.get("/api/media").json[0]["secure_url"] and k.get("/api/media?pribadi=1").json == []
    k.post(f"/api/media/{m['id']}/pribadi", {"pribadi": True})
    assert k.delete(f"/api/media/{m['id']}").status_code == 200 and awan.berkas == {}


def test_alamat_pribadi_sama_dengan_sdk_resmi(monkeypatch, awan):
    """Nilai pembanding dari cloudinary_url() SDK Python resmi."""
    from app.services.cloudinary_pool import CloudinaryPool
    t = CloudinaryPool().tautan({"slot": "a", "jenis": "foto", "public_id": "fyypass/foto liburan", "format": "jpg", "versi": 1700000001})
    assert t["unduh"] == "https://res.cloudinary.com/awan-a/image/authenticated/s--AEq4_Bq8--/fl_attachment/v1700000001/fyypass/foto%20liburan.jpg"


def test_metadata_palsu_ditolak(k, awan):
    r = k.post("/api/media", {"slot": "a", "jenis": "foto", "public_id": "x", "version": 1, "signature": "0" * 40, "secure_url": "https://res.cloudinary.com/x"})
    assert r.status_code == 400


# ---------------------------------------------------------------- keuangan

@pytest.fixture
def usaha(k):
    u = k.post("/api/usaha", {"nama": "fyyMotion", "jenis": "jasa", "emoji": "🎬"}).json["id"]
    akun = {a["kode"]: a["id"] for a in k.get(f"/api/usaha/{u}/akun").json}
    return u, akun


def jurnal(akun, d, kr, n, **lain):
    return {"tanggal": "2026-12-05", "keterangan": "uji", "jenis": "umum",
            "baris": [{"akun_id": akun[d], "debit": n}, {"akun_id": akun[kr], "kredit": n}], **lain}


def test_jurnal_tidak_seimbang_ditolak(k, usaha):
    u, akun = usaha
    data = jurnal(akun, "1101", "3101", 100)
    data["baris"][1]["kredit"] = 90
    r = k.post(f"/api/usaha/{u}/jurnal", data)
    assert r.status_code == 422 and "selisih Rp\u00a010" in r.json["error"]
    assert k.get(f"/api/usaha/{u}/jurnal").json == []


def test_alur_keuangan(k, usaha):
    u, akun = usaha
    assert k.post(f"/api/usaha/{u}/jurnal", jurnal(akun, "1101", "3101", 1000)).json["nomor"] == "JU-202612-001"
    assert k.post(f"/api/usaha/{u}/jurnal", jurnal(akun, "1102", "4101", 400)).json["nomor"] == "JU-202612-002"
    assert k.post(f"/api/usaha/{u}/jurnal", jurnal(akun, "1102", "4101", 1, nomor="JU-202612-002")).status_code == 409
    q = "dari=2026-12-01&sampai=2026-12-31"
    assert k.get(f"/api/usaha/{u}/laporan/laba-rugi?{q}").json["nilai"] == 400
    assert k.get(f"/api/usaha/{u}/laporan/neraca?{q}").json["seimbang"]
    for nama in ("buku-besar", "neraca-saldo", "kertas-kerja", "laba-rugi", "perubahan-modal", "neraca", "arus-kas"):
        url = f"/api/usaha/{u}/ekspor/{nama}"
        assert k.get(f"{url}.pdf?{q}&akun={akun['1101']}").data[:5] == b"%PDF-"
        assert k.get(f"{url}.csv?{q}&akun={akun['1101']}").data[:3] == b"\xef\xbb\xbf"
    assert k.delete(f"/api/usaha/{u}/akun/{akun['1101']}").status_code == 409
    assert len(k.get(f"/api/usaha/{u}/penutup?sampai=2026-12-31").json) == 2
    assert k.post(f"/api/usaha/{u}/penutup", {"sampai": "2026-12-31"}).json["jumlah"] == 2
    assert k.post(f"/api/usaha/{u}/penutup", {"sampai": "2026-12-31"}).status_code == 400
    r = k.get("/api/ringkasan").json
    assert r["usaha"]["nama"] == "fyyMotion" and r["keuangan"]["kas"] == 1400


def test_preset_dari_bagan_akun_usaha(k, usaha):
    u, akun = usaha
    ambil = lambda x: {p["id"]: p for p in k.get(f"/api/usaha/{x}/preset").json}
    p = ambil(u)
    assert p["bayar-gaji"]["debit"]["pilihan"] == [akun["6101"]] and p["bayar-gaji"]["kredit"]["akun_id"] == akun["1101"]
    assert set(p["bayar-gaji"]["kredit"]["pilihan"]) == {akun["1101"], akun["1102"]}
    assert "beli-persediaan" not in p and p["pendapatan-tunai"]["hpp"] is None  # usaha jasa tidak punya persediaan
    r = k.post(f"/api/usaha/{u}/jurnal", {"tanggal": "2026-12-05", "keterangan": "Bayar gaji", "jenis": p["bayar-gaji"]["jenis"], "baris": [
        {"akun_id": p["bayar-gaji"]["debit"]["akun_id"], "debit": 500}, {"akun_id": p["bayar-gaji"]["kredit"]["akun_id"], "kredit": 500}]})
    assert r.status_code == 201
    kosong = k.post("/api/usaha", {"nama": "Kosong", "jenis": "kosong"}).json["id"]
    assert ambil(kosong) == {}


def test_data_terpisah_per_usaha(k, usaha):
    u, akun = usaha
    k.post(f"/api/usaha/{u}/jurnal", jurnal(akun, "1101", "4101", 1000))
    lain = k.post("/api/usaha", {"nama": "Toko", "jenis": "dagang"}).json["id"]
    assert k.get(f"/api/usaha/{lain}/jurnal").json == []
    assert k.get(f"/api/usaha/{lain}/laporan/laba-rugi").json["nilai"] == 0
    assert k.post(f"/api/usaha/{lain}/jurnal", jurnal(akun, "1101", "4101", 5)).status_code == 422  # akun milik usaha lain
    assert k.delete(f"/api/usaha/{lain}", {"nama": "salah"}).status_code == 400
    assert k.delete(f"/api/usaha/{lain}", {"nama": "Toko"}).status_code == 200
    assert len(k.get(f"/api/usaha/{u}/jurnal").json) == 1


# ---------------------------------------------------------------- developer

def test_developer_perlu_login_tambahan(k):
    assert k.get("/developer/api/db").json["kode"] == "butuh_developer"
    assert k.post("/developer/api/masuk", {"password": PASSWORD}).status_code == 401


def ambil_backup(dev, id_):
    info = dev.get(f"/developer/api/db/{id_}/koleksi").json
    return {c["nama"]: json.loads(dev.get(f"/developer/api/db/{id_}/backup/{c['nama']}").data)["dokumen"] for c in info["koleksi"]}


def pulihkan(dev, id_, isi, mode):
    token = dev.post(f"/developer/api/db/{id_}/restore/mulai").json["token"]
    for nama, dok in isi.items():
        for i in range(0, len(dok), 2):
            assert dev.post(f"/developer/api/db/{id_}/restore/kirim", {"token": token, "koleksi": nama, "dokumen": json.dumps(dok[i:i + 2])}).status_code == 200
    hasil = {n: dev.post(f"/developer/api/db/{id_}/restore/terapkan", {"token": token, "koleksi": n, "mode": mode, "jumlah": len(d)}).json for n, d in isi.items()}
    return hasil, dev.post(f"/developer/api/db/{id_}/restore/selesai", {}).json


@pytest.fixture
def db_kedua(dev, lingkungan):
    from conftest import URI_ASLI
    r = dev.post("/developer/api/db", {"nama": "Server baru", "uri": URI_ASLI or "mongodb://kedua", "nama_db": lingkungan.utama().name + "_b"})
    assert r.status_code == 201
    return r.json["id"]


def isi_semua(db):
    return {n: sorted((json_util.dumps(d, json_options=json_util.CANONICAL_JSON_OPTIONS, sort_keys=True) for d in db[n].find()))
            for n in ("vault", "notes", "businesses", "accounts", "journals")}


def test_backup_lalu_pindah_server(dev, usaha, lingkungan, db_kedua):
    u, akun = usaha
    dev.post("/api/sandi", ENTRI)
    dev.post("/api/catatan", {"judul": "emoji 👨‍👩‍👧", "isi": "baris\nbaru"})
    dev.post(f"/api/usaha/{u}/jurnal", jurnal(akun, "1101", "3101", 9_000_000_000))
    mentah = lingkungan.utama()["db_connections"].find_one()
    assert mentah["uri"].startswith("v1:")
    berkas = ambil_backup(dev, "utama")
    assert not any(n.startswith("_") for n in berkas)
    _, akhir = pulihkan(dev, db_kedua, berkas, "timpa")
    assert akhir["vault_terbaca"]
    tujuan = lingkungan.ambil(db_kedua)
    assert isi_semua(tujuan) == isi_semua(lingkungan.utama())
    assert not [n for n in tujuan.list_collection_names() if n.startswith("_restore_")]
    # pakai database tujuan sebagai database aktif
    assert dev.post(f"/developer/api/db/{db_kedua}/aktifkan").status_code == 200
    assert dev.post(f"/api/sandi/{dev.get('/api/sandi').json[0]['id']}/buka").json["sandi"] == "rahasia#1"
    dev.post("/api/catatan", {"judul": "hanya di server baru"})
    assert lingkungan.utama()["notes"].count_documents({}) == 1 and tujuan["notes"].count_documents({}) == 2
    assert dev.delete(f"/developer/api/db/{db_kedua}").status_code == 409


def test_mode_gabung_dan_timpa(dev, lingkungan):
    a = dev.post("/api/catatan", {"judul": "A"}).json["id"]
    berkas = {"notes": ambil_backup(dev, "utama")["notes"]}
    dev.put(f"/api/catatan/{a}", {"judul": "A diubah"})
    dev.post("/api/catatan", {"judul": "B"})
    pulihkan(dev, "utama", berkas, "gabung")
    assert sorted(n["judul"] for n in dev.get("/api/catatan").json) == ["A", "B"]
    pulihkan(dev, "utama", berkas, "timpa")
    assert [n["judul"] for n in dev.get("/api/catatan").json] == ["A"]
    assert len(lingkungan.utama()["notes"].index_information()) == 2  # indeks dipasang lagi


def test_restore_tidak_lengkap_tidak_menyentuh_data(dev):
    dev.post("/api/catatan", {"judul": "asli"})
    token = dev.post("/developer/api/db/utama/restore/mulai").json["token"]
    r = dev.post("/developer/api/db/utama/restore/terapkan", {"token": token, "koleksi": "notes", "mode": "timpa", "jumlah": 5})
    assert r.status_code == 409 and len(dev.get("/api/catatan").json) == 1
    assert dev.post("/developer/api/db/utama/restore/kirim", {"token": token, "koleksi": "_fyypass_kontrol", "dokumen": "[]"}).status_code == 400


def test_status_slot(dev, awan, monkeypatch):
    awan.rusak = {"b"}
    monkeypatch.setenv("CLAUDINARY_DB", awan.env(g="")["CLAUDINARY_DB"])
    s = {x["slot"]: x["status"] for x in dev.get("/developer/api/status").json["cloudinary"]}
    assert s == {"a": "aktif", "b": "error", "c": "aktif", "d": "aktif", "e": "aktif", "f": "aktif", "g": "kosong"}


# ---------------------------------------------------------------- belum dikonfigurasi

def test_tanpa_mongo_tetap_bisa_masuk(anon, monkeypatch):
    monkeypatch.setenv("MONGO_URI", "")
    assert anon.masuk().status_code == 200
    r = anon.get("/api/sandi")
    assert r.status_code == 503 and "MONGO_URI" in r.json["error"]
