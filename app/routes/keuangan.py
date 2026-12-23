import re
from datetime import date

from bson import ObjectId
from flask import Blueprint, Response, jsonify, render_template, request, session
from pymongo.errors import DuplicateKeyError

from ..errors import AppError
from ..services import akuntansi as ak
from ..services.db import db, oid
from ..services.ekspor import csv_dari, pdf_dari
from ..services.preset import preset_untuk
from ..util import isi, kini, publik, teks

bp = Blueprint("keuangan", __name__)
TAB = {"jurnal": "Jurnal Umum", "buku-besar": "Buku Besar", "neraca-saldo": "Neraca Saldo", "kertas-kerja": "Kertas Kerja",
       "laporan": "Laporan", "akun": "Bagan Akun"}


@bp.get("/keuangan")
@bp.get("/keuangan/<tab>")
def halaman(tab="jurnal"):
    if tab not in TAB:
        raise AppError("Halaman tidak ditemukan.", 404, "tidak_ada")
    return render_template("keuangan.html", tab=tab, daftar_tab=TAB)


# ---------------------------------------------------------------- usaha

def daftar_usaha():
    return [publik(u) for u in db()["businesses"].find().sort("dibuat", 1)]


def _usaha(id_):
    usaha = db()["businesses"].find_one({"_id": oid(id_)})
    if not usaha:
        raise AppError("Usaha tidak ditemukan.", 404, "tidak_ada")
    return usaha


def _baca_usaha(data):
    jenis = teks(data, "jenis") or "jasa"
    if jenis not in ak.TEMPLATE:
        raise AppError("Jenis usaha tidak dikenal.")
    return {"nama": teks(data, "nama", "Nama usaha", 80, wajib=True), "emoji": teks(data, "emoji", maks=30) or "💼", "jenis": jenis}


@bp.get("/api/usaha")
def semua_usaha():
    usaha = daftar_usaha()
    ada = {u["id"] for u in usaha}
    if session.get("usaha") not in ada:
        session["usaha"] = usaha[0]["id"] if usaha else None
    return jsonify(daftar=usaha, aktif=session.get("usaha"))


@bp.post("/api/usaha")
def tambah_usaha():
    dok = {**_baca_usaha(isi()), "dibuat": kini()}
    db()["businesses"].insert_one(dok)
    akun = [{**a, "usaha_id": dok["_id"]} for a in ak.template_akun(dok["jenis"])]
    if akun:
        db()["accounts"].insert_many(akun)
    session["usaha"] = str(dok["_id"])
    return jsonify(publik(dok)), 201


@bp.post("/api/usaha/<id_>/pilih")
def pilih_usaha(id_):
    session["usaha"] = str(_usaha(id_)["_id"])
    return jsonify(ok=True)


@bp.put("/api/usaha/<id_>")
def ubah_usaha(id_):
    data = _baca_usaha(isi())
    data.pop("jenis")  # jenis hanya menentukan template awal
    db()["businesses"].update_one({"_id": _usaha(id_)["_id"]}, {"$set": data})
    return jsonify(ok=True)


@bp.delete("/api/usaha/<id_>")
def hapus_usaha(id_):
    usaha = _usaha(id_)
    if teks(isi(), "nama") != usaha["nama"]:
        raise AppError("Nama usaha yang diketik belum sama.")
    d = db()
    d["journals"].delete_many({"usaha_id": usaha["_id"]})
    d["accounts"].delete_many({"usaha_id": usaha["_id"]})
    d["businesses"].delete_one({"_id": usaha["_id"]})
    return jsonify(ok=True)


# ---------------------------------------------------------------- bagan akun

def _akun(usaha_id):
    return list(db()["accounts"].find({"usaha_id": usaha_id}).sort("kode", 1))


def _baca_akun(data, usaha_id, id_=None):
    kode = teks(data, "kode", "Kode akun", 20, wajib=True)
    if not re.match(r"^[0-9A-Za-z.\-]+$", kode):
        raise AppError("Kode akun hanya boleh berisi angka, huruf, titik, dan strip.")
    kelompok, sub, peran = teks(data, "kelompok"), teks(data, "sub"), teks(data, "peran")
    if kelompok not in ak.KELOMPOK or sub not in ak.KELOMPOK[kelompok][2]:
        raise AppError("Pilih kelompok akun yang tersedia.")
    if peran and (peran not in ak.PERAN or kelompok != "modal"):
        raise AppError("Peran khusus hanya untuk akun kelompok Modal.")
    normal = teks(data, "normal")
    if normal not in ("debit", "kredit"):
        raise AppError("Saldo normal harus debit atau kredit.")
    if peran and db()["accounts"].find_one({"usaha_id": usaha_id, "peran": peran, "_id": {"$ne": id_}}):
        raise AppError(f"Peran {ak.PERAN[peran]} sudah dipakai akun lain.")
    return {"kode": kode, "nama": teks(data, "nama", "Nama akun", 100, wajib=True), "kelompok": kelompok, "sub": sub,
            "normal": normal, "kas": bool(data.get("kas")) and kelompok == "aset", "peran": peran}


@bp.get("/api/usaha/<id_>/akun")
def daftar_akun(id_):
    usaha = _usaha(id_)
    terpakai = {str(i) for i in db()["journals"].distinct("baris.akun_id", {"usaha_id": usaha["_id"]})}
    return jsonify([{**publik(a), "terpakai": str(a["_id"]) in terpakai} for a in _akun(usaha["_id"])])


@bp.post("/api/usaha/<id_>/akun")
def tambah_akun(id_):
    usaha = _usaha(id_)
    dok = {**_baca_akun(isi(), usaha["_id"]), "usaha_id": usaha["_id"]}
    try:
        db()["accounts"].insert_one(dok)
    except DuplicateKeyError:
        raise AppError(f"Kode {dok['kode']} sudah dipakai akun lain.", 409, "kode_ganda") from None
    return jsonify(publik(dok)), 201


@bp.put("/api/usaha/<id_>/akun/<akun_id>")
def ubah_akun(id_, akun_id):
    usaha, akun_id = _usaha(id_), oid(akun_id)
    dok = _baca_akun(isi(), usaha["_id"], akun_id)
    try:
        cocok = db()["accounts"].update_one({"_id": akun_id, "usaha_id": usaha["_id"]}, {"$set": dok}).matched_count
    except DuplicateKeyError:
        raise AppError(f"Kode {dok['kode']} sudah dipakai akun lain.", 409, "kode_ganda") from None
    if not cocok:
        raise AppError("Akun tidak ditemukan.", 404, "tidak_ada")
    return jsonify(ok=True)


@bp.delete("/api/usaha/<id_>/akun/<akun_id>")
def hapus_akun(id_, akun_id):
    usaha, akun_id = _usaha(id_), oid(akun_id)
    if db()["journals"].find_one({"usaha_id": usaha["_id"], "baris.akun_id": akun_id}):
        raise AppError("Akun sudah dipakai di jurnal, jadi tidak bisa dihapus.", 409, "akun_terpakai")
    db()["accounts"].delete_one({"_id": akun_id, "usaha_id": usaha["_id"]})
    return jsonify(ok=True)


# ---------------------------------------------------------------- jurnal

def _tanggal(nilai, wajib=False, label="Tanggal"):
    if not nilai and not wajib:
        return None
    try:
        return date.fromisoformat(str(nilai)).isoformat()
    except ValueError:
        raise AppError(f"{label} belum benar.") from None


def _baca_jurnal(data, usaha_id):
    jenis = teks(data, "jenis") or "umum"
    if jenis not in ak.JENIS_JURNAL:
        raise AppError("Jenis jurnal tidak dikenal.")
    sah = {str(a["_id"]) for a in _akun(usaha_id)}
    baris, galat = ak.periksa_baris(data.get("baris") if isinstance(data.get("baris"), list) else [], sah)
    if galat:
        raise AppError(galat, 422, "jurnal_tidak_seimbang" if "seimbang" in galat else "jurnal_tidak_valid")
    return {"tanggal": _tanggal(data.get("tanggal"), True), "nomor": teks(data, "nomor", "No. bukti", 40),
            "keterangan": teks(data, "keterangan", "Keterangan", 300, wajib=True), "jenis": jenis,
            "baris": [{**b, "akun_id": ObjectId(b["akun_id"])} for b in baris], "diubah": kini()}


def _nomor_baru(usaha_id, jenis, tanggal):
    awalan = f"{ak.JENIS_JURNAL[jenis][1]}-{tanggal[:4]}{tanggal[5:7]}-"
    nomor = [int(m.group(1)) for j in db()["journals"].find({"usaha_id": usaha_id, "nomor": {"$regex": "^" + awalan}}, {"nomor": 1})
             if (m := re.match(re.escape(awalan) + r"(\d+)$", j["nomor"]))]
    return f"{awalan}{max(nomor, default=0) + 1:03d}"


def _simpan_jurnal(dok):
    otomatis = not dok["nomor"]
    for _ in range(5):
        if otomatis:
            dok["nomor"] = _nomor_baru(dok["usaha_id"], dok["jenis"], dok["tanggal"])
        try:
            db()["journals"].insert_one(dok)
            return dok
        except DuplicateKeyError:
            dok.pop("_id", None)
            if not otomatis:
                break
    raise AppError(f"No. bukti {dok['nomor']} sudah dipakai.", 409, "nomor_ganda")


def _jurnal_publik(j):
    return {**publik(j, "usaha_id"), "baris": [{**b, "akun_id": str(b["akun_id"])} for b in j["baris"]]}


@bp.get("/api/usaha/<id_>/jurnal")
def daftar_jurnal(id_):
    saring = {"usaha_id": _usaha(id_)["_id"]}
    dari, sampai = _tanggal(request.args.get("dari")), _tanggal(request.args.get("sampai"))
    if dari or sampai:
        saring["tanggal"] = {**({"$gte": dari} if dari else {}), **({"$lte": sampai} if sampai else {})}
    if request.args.get("jenis") in ak.JENIS_JURNAL:
        saring["jenis"] = request.args["jenis"]
    return jsonify([_jurnal_publik(j) for j in db()["journals"].find(saring).sort([("tanggal", -1), ("nomor", -1)])])


@bp.get("/api/usaha/<id_>/preset")
def daftar_preset(id_):
    return jsonify(preset_untuk(_akun(_usaha(id_)["_id"])))


@bp.post("/api/usaha/<id_>/jurnal")
def tambah_jurnal(id_):
    usaha = _usaha(id_)
    dok = {**_baca_jurnal(isi(), usaha["_id"]), "usaha_id": usaha["_id"], "dibuat": kini()}
    return jsonify(_jurnal_publik(_simpan_jurnal(dok))), 201


@bp.put("/api/usaha/<id_>/jurnal/<jurnal_id>")
def ubah_jurnal(id_, jurnal_id):
    usaha = _usaha(id_)
    dok = _baca_jurnal(isi(), usaha["_id"])
    if not dok["nomor"]:
        raise AppError("No. bukti wajib diisi.")
    try:
        cocok = db()["journals"].update_one({"_id": oid(jurnal_id), "usaha_id": usaha["_id"]}, {"$set": dok}).matched_count
    except DuplicateKeyError:
        raise AppError(f"No. bukti {dok['nomor']} sudah dipakai.", 409, "nomor_ganda") from None
    if not cocok:
        raise AppError("Jurnal tidak ditemukan.", 404, "tidak_ada")
    return jsonify(ok=True)


@bp.delete("/api/usaha/<id_>/jurnal/<jurnal_id>")
def hapus_jurnal(id_, jurnal_id):
    db()["journals"].delete_one({"_id": oid(jurnal_id), "usaha_id": _usaha(id_)["_id"]})
    return jsonify(ok=True)


@bp.route("/api/usaha/<id_>/penutup", methods=["GET", "POST"])
def penutup(id_):
    """GET = pratinjau, POST = simpan jurnal penutup."""
    usaha = _usaha(id_)
    sampai = _tanggal((isi() if request.method == "POST" else request.args).get("sampai"), True, "Tanggal tutup buku")
    try:
        rancangan = buku_usaha(usaha["_id"], usaha).rancang_penutup(sampai)
    except ValueError as e:
        raise AppError(str(e)) from None
    if not rancangan:
        raise AppError("Tidak ada saldo pendapatan, beban, atau prive yang perlu ditutup sampai tanggal itu.")
    if request.method == "GET":
        return jsonify(rancangan)
    for r in rancangan:
        _simpan_jurnal({"usaha_id": usaha["_id"], "tanggal": sampai, "nomor": "", "jenis": "penutup", "keterangan": r["keterangan"],
                        "baris": [{**b, "akun_id": ObjectId(b["akun_id"])} for b in r["baris"]], "dibuat": kini(), "diubah": kini()})
    return jsonify(ok=True, jumlah=len(rancangan)), 201


# ---------------------------------------------------------------- laporan

def buku_usaha(usaha_id, usaha=None):
    d = db()
    usaha = usaha or d["businesses"].find_one({"_id": usaha_id})
    kolom = {"tanggal": 1, "nomor": 1, "keterangan": 1, "jenis": 1, "baris": 1}
    return ak.Buku(usaha, _akun(usaha_id), d["journals"].find({"usaha_id": usaha_id}, kolom))


def _laporan(usaha, nama):
    a = request.args
    dari, sampai = _tanggal(a.get("dari"), label="Tanggal awal"), _tanggal(a.get("sampai"), label="Tanggal akhir")
    if dari and sampai and dari > sampai:
        raise AppError("Tanggal awal harus sebelum tanggal akhir.")
    buku = buku_usaha(usaha["_id"], usaha)
    if nama == "buku-besar":
        if a.get("akun") not in buku.peta:
            raise AppError("Pilih akun dulu.")
        return buku.buku_besar(a["akun"], dari, sampai)
    pilihan = {
        "neraca-saldo": lambda: buku.neraca_saldo(sampai, a.get("tahap", "semua"), dari),
        "kertas-kerja": lambda: buku.neraca_lajur(dari, sampai),
        "laba-rugi": lambda: buku.laba_rugi(dari, sampai),
        "perubahan-modal": lambda: buku.perubahan_modal(dari, sampai),
        "neraca": lambda: buku.neraca(sampai),
        "arus-kas": lambda: buku.arus_kas(dari, sampai),
    }
    if nama not in pilihan:
        raise AppError("Laporan tidak ditemukan.", 404, "tidak_ada")
    return pilihan[nama]()


@bp.get("/api/usaha/<id_>/laporan/<nama>")
def laporan(id_, nama):
    return jsonify(_laporan(_usaha(id_), nama))


@bp.get("/api/usaha/<id_>/ekspor/<nama>.<bentuk>")
def ekspor(id_, nama, bentuk):
    usaha = _usaha(id_)
    if bentuk not in ("csv", "pdf"):
        raise AppError("Format ekspor tidak didukung.", 404, "tidak_ada")
    tabel = _laporan(usaha, nama)
    data, tipe = (csv_dari(tabel), "text/csv") if bentuk == "csv" else (pdf_dari(tabel), "application/pdf")
    berkas = re.sub(r"[^a-z0-9]+", "-", f"{usaha['nama']} {nama} {request.args.get('sampai') or ak.hari_ini()}".lower()).strip("-")
    return Response(data, mimetype=tipe, headers={"Content-Disposition": f'attachment; filename="{berkas}.{bentuk}"'})
