"""Kalender, bookmark, dan jadwal project."""
import pytest

from app.services.kalender import kejadian
from test_api import kode, unggah


def acara(mulai, selesai=None, ulang="", **lain):
    return {"mulai": mulai, "selesai": selesai or mulai, "ulang": ulang, **lain}


@pytest.mark.parametrize("isi, dari, sampai, hasil", [
    (acara("2026-12-23"), "2026-12-01", "2026-12-31", ["2026-12-23"]),
    (acara("2026-11-29", "2026-12-02"), "2026-12-01", "2026-12-31", ["2026-11-29"]),            # menyeberang awal bulan
    (acara("2026-12-01", ulang="harian"), "2026-12-30", "2027-01-02", ["2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02"]),
    (acara("2026-01-05", ulang="mingguan"), "2026-12-01", "2026-12-31", ["2026-12-07", "2026-12-14", "2026-12-21", "2026-12-28"]),
    (acara("2026-01-05", "2026-01-07", "mingguan"), "2026-12-09", "2026-12-10", ["2026-12-07"]),
    (acara("2026-01-31", ulang="bulanan"), "2026-02-01", "2026-05-31", ["2026-03-31", "2026-05-31"]),  # bulan tanpa tanggal 31 dilewati
    (acara("2024-02-29", ulang="tahunan"), "2025-01-01", "2028-12-31", ["2028-02-29"]),
    (acara("2000-06-01", ulang="bulanan"), "2026-12-01", "2026-12-31", ["2026-12-01"]),
    (acara("1990-12-25", ulang="tahunan"), "2026-12-01", "2027-12-31", ["2026-12-25", "2027-12-25"]),
    (acara("2026-12-01", ulang="mingguan", sampai_ulang="2026-12-15", kecuali=["2026-12-08"]), "2026-12-01", "2026-12-31", ["2026-12-01", "2026-12-15"]),
    (acara("2027-01-01", ulang="harian"), "2026-12-01", "2026-12-31", []),
])
def test_kejadian(isi, dari, sampai, hasil):
    assert [m for m, _ in kejadian(isi, dari, sampai)] == hasil


def test_kalender(k, lingkungan):
    rapat = {"judul": "Rapat klien", "mulai": "2026-12-23", "jam_mulai": "10:00", "jam_selesai": "11:30", "warna": "laut", "tempat": "Kafe"}
    r = k.post("/api/kalender", rapat)
    assert r.status_code == 201 and lingkungan.utama()["events"].count_documents({}) == 1
    u = k.post("/api/kalender", {"judul": "Gajian", "mulai": "2026-01-25", "ulang": "bulanan"}).json["id"]
    ambil = lambda: [(a["judul"], a["tanggal"]) for a in k.get("/api/kalender?dari=2026-12-01&sampai=2027-01-31").json["acara"]]  # noqa: E731
    assert ambil() == [("Rapat klien", "2026-12-23"), ("Gajian", "2026-12-25"), ("Gajian", "2027-01-25")]
    assert k.delete(f"/api/kalender/{u}?tanggal=2026-12-25").status_code == 200
    assert ambil() == [("Rapat klien", "2026-12-23"), ("Gajian", "2027-01-25")]
    k.put(f"/api/kalender/{u}", {"judul": "Gajian tim", "mulai": "2026-01-25", "ulang": "bulanan"})
    assert ambil()[1] == ("Gajian tim", "2027-01-25")  # tanggal yang dihapus tetap terhapus
    k.delete(f"/api/kalender/{u}")
    assert len(ambil()) == 1
    assert [x["url"] for x in k.get("/api/cari?q=rapat").json] == [f"/kalender?tanggal=2026-12-23#{r.json['id']}"]


@pytest.mark.parametrize("ubah", [{"judul": ""}, {"mulai": ""}, {"mulai": "2026-02-30"}, {"selesai": "2026-12-01"}, {"jam_mulai": "25:00"}, {"warna": "x"}, {"ulang": "x"},
                                  {"jam_mulai": "10:00", "jam_selesai": "09:00"}, {"ulang": "harian", "selesai": "2026-12-24"}, {"ulang": "harian", "sampai_ulang": "2026-12-01"}])
def test_acara_salah_ditolak(k, ubah):
    assert k.post("/api/kalender", {"judul": "x", "mulai": "2026-12-23", **ubah}).status_code == 400


def test_rentang_kalender_dibatasi(k):
    assert k.get("/api/kalender?dari=2020-01-01&sampai=2026-01-01").status_code == 400
    assert k.get("/api/kalender").status_code == 400


def test_bookmark(k):
    a = k.post("/api/bookmark", {"url": "www.contoh.com/a?b=1", "kategori": "Klien", "tag": "x, y"}).json
    assert (a["url"], a["judul"], a["host"], a["tag"]) == ("https://www.contoh.com/a?b=1", "contoh.com", "contoh.com", ["x", "y"])
    b = k.post("/api/bookmark", {"url": "http://localhost:3000", "judul": "Lokal", "penting": True}).json
    assert [x["id"] for x in k.get("/api/bookmark").json] == [b["id"], a["id"]]
    k.put(f"/api/bookmark/{a['id']}", {"penting": True})
    assert [x["judul"] for x in k.get("/api/ringkasan").json["link_penting"]] == ["Lokal", "contoh.com"]
    k.put(f"/api/bookmark/{a['id']}", {"url": a["url"], "judul": "Portal"})
    k.delete(f"/api/bookmark/{b['id']}")
    assert [(x["judul"], x["penting"]) for x in k.get("/api/bookmark").json] == [("Portal", False)]


@pytest.mark.parametrize("url", ["", "javascript:alert(1)", "javascript://x%0aalert(1)", "data:text/html,x", "ftp://a.com", "https://", "https://a b.com", "http://a:99999999"])
def test_bookmark_alamat_berbahaya_ditolak(k, url):
    assert k.post("/api/bookmark", {"url": url}).status_code == 400


def test_task_dengan_rujukan(k, awan, lingkungan):
    from conftest import PASSWORD
    foto = unggah(k, "foto")[1].json
    rahasia = unggah(k, "foto", pribadi=True)[1].json
    note = k.post("/api/catatan", {"judul": "Brief  klien", "isi": "warna hijau"}).json
    saran = k.get("/api/rujukan").json
    assert [(s["jenis"], s["id"]) for s in saran] == [("media", foto["id"]), ("catatan", note["id"])]  # media pribadi tidak disarankan
    assert rahasia["id"] not in str(k.get("/api/rujukan?q=jpg").json)
    assert [s["nama"] for s in k.get("/api/rujukan?q=brief").json] == ["Brief klien"]

    isi = {"nama": "Edit video", "dari": "Pak Budi", "project": "Iklan", "tenggat": "2026-12-28", "rincian": "Pakai @Logo dan lihat @Brief klien ya",
           "rujukan": [{"jenis": "media", "id": foto["id"], "label": "Logo"}, {"jenis": "catatan", "id": note["id"], "label": "Brief klien"},
                       {"jenis": "media", "id": foto["id"], "label": "sudah dihapus dari teks"}]}
    t = k.post("/api/project", isi).json
    assert [(r["label"], r["keadaan"]) for r in t["rujukan"]] == [("Logo", "ada"), ("Brief klien", "ada")]
    assert t["rujukan"][0]["media"]["secure_url"] == foto["secure_url"]
    assert k.get("/api/kalender?dari=2026-12-01&sampai=2026-12-31").json["tugas"] == [
        {"id": t["id"], "nama": "Edit video", "project": "Iklan", "status": "belum", "tenggat": "2026-12-28"}]

    # Media yang dipindah ke galeri pribadi tidak boleh bocor lewat task; catatan yang dihapus ditandai hilang.
    k.post(f"/api/media/{foto['id']}/pribadi", {"pribadi": True})
    k.post("/api/pribadi/buka", {"password": PASSWORD})
    k.delete(f"/api/catatan/{note['id']}")
    a, b = k.get("/api/project").json[0]["rujukan"]
    assert (a["keadaan"], b["keadaan"]) == ("pribadi", "hilang") and "media" not in a and "cloudinary" not in str(a)

    assert k.put(f"/api/project/{t['id']}", {"status": "selesai"}).json["rincian"] == isi["rincian"]
    assert kode(k.put(f"/api/project/{'a' * 24}", {"status": "jalan"})) == (404, "tidak_ada")
    assert k.get("/api/cari?q=budi").json[0]["url"] == f"/project#{t['id']}"
    k.delete(f"/api/project/{t['id']}")
    assert k.get("/api/project").json == []


@pytest.mark.parametrize("ubah", [{"nama": " "}, {"status": "x"}, {"mulai": "2026-12-05", "tenggat": "2026-12-01"}, {"rujukan": [{"jenis": "vault", "id": "a" * 24, "label": "x"}]}])
def test_task_salah_ditolak(k, ubah):
    assert k.post("/api/project", {"nama": "x", **ubah}).status_code == 400


def test_task_tergantung_usaha(k, lingkungan):
    a = k.post("/api/usaha", {"nama": "Usaha A", "jenis": "jasa"}).json
    b = k.post("/api/usaha", {"nama": "Usaha B", "jenis": "jasa"}).json
    k.post(f"/api/usaha/{a['id']}/pilih")
    t1 = k.post("/api/project", {"nama": "Task A", "tenggat": "2026-12-28"}).json
    assert t1["usaha_id"] == a["id"] and t1["usaha"] == "Usaha A"
    # Task di usaha A tidak muncul di daftar usaha B.
    k.post(f"/api/usaha/{b['id']}/pilih")
    assert k.get("/api/project").json == []
    assert [x["judul"] for x in k.get("/api/cari?q=task").json] == []
    # Task yang secara eksplisit ditempatkan di usaha A tetap tercatat sebagai milik A.
    t2 = k.post("/api/project", {"nama": "Task B", "usaha_id": a["id"]}).json
    assert t2["usaha"] == "Usaha A"
    assert k.get("/api/project").json == []
    # Kembali ke usaha A, task milik A muncul.
    k.post(f"/api/usaha/{a['id']}/pilih")
    assert {x["nama"] for x in k.get("/api/project").json} == {"Task A", "Task B"}
    assert {x["judul"] for x in k.get("/api/cari?q=task").json} == {"Task A", "Task B"}
    # Task lama yang belum punya usaha tetap muncul di semua usaha.
    lingkungan.utama()["tasks"].insert_one({"nama": "Task lama", "tenggat": "2026-12-30", "dibuat": "2026-12-01", "rujukan": []})
    k.post(f"/api/usaha/{b['id']}/pilih")
    assert {x["nama"] for x in k.get("/api/project").json} == {"Task lama"}


def test_catatan_baru_folder_umum(k):
    c = k.post("/api/catatan", {"judul": "Catatan baru"}).json
    assert c["folder"] == "Umum"
    assert k.post("/api/catatan", {"judul": "Di folder lain", "folder": "Klien"}).json["folder"] == "Klien"


def test_agenda_dashboard(k, monkeypatch):
    from app.routes import dashboard
    monkeypatch.setattr(dashboard, "hari_ini", lambda: "2026-12-23")
    for isi in ({"judul": "Lewat", "mulai": "2026-12-22"}, {"judul": "Syuting", "mulai": "2026-12-22", "selesai": "2026-12-24", "jam_mulai": "08:00"},
                {"judul": "Rapat", "mulai": "2026-12-25", "jam_mulai": "09:00"}, {"judul": "Jauh", "mulai": "2026-12-30"}):
        assert k.post("/api/kalender", isi).status_code == 201
    for isi in ({"nama": "Telat", "tenggat": "2026-12-01"}, {"nama": "Beres", "tenggat": "2026-12-23", "status": "selesai"}, {"nama": "Tanpa tenggat"}, {"nama": "Dekat", "tenggat": "2026-12-25"}):
        k.post("/api/project", isi)
    a = k.get("/api/ringkasan").json["agenda"]
    assert [(x["judul"], x["tanggal"]) for x in a] == [("Telat", "2026-12-01"), ("Syuting", "2026-12-23"), ("Dekat", "2026-12-25"), ("Rapat", "2026-12-25")]
    assert a[0]["terlambat"] and not a[2]["terlambat"]


def test_koleksi_baru_ikut_backup(dev):
    dev.post("/api/kalender", {"judul": "x", "mulai": "2026-12-23"})
    dev.post("/api/bookmark", {"url": "a.com"})
    dev.post("/api/project", {"nama": "x"})
    jumlah = {c["nama"]: c["jumlah"] for c in dev.get("/developer/api/db/utama/koleksi").json["koleksi"]}
    assert (jumlah["events"], jumlah["bookmarks"], jumlah["tasks"]) == (1, 1, 1)
