"""Mesin akuntansi: fungsi murni di atas daftar akun dan jurnal, tanpa menyentuh database.

Semua nilai uang adalah bilangan bulat rupiah. Tanggal berupa teks YYYY-MM-DD.
Setiap laporan mengembalikan `tabel` yang sama bentuknya untuk layar, CSV, dan PDF.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7))

KELOMPOK = {
    "aset": ("Aset", "debit", {"lancar": "Aset Lancar", "tetap": "Aset Tetap"}),
    "kewajiban": ("Kewajiban", "kredit", {"pendek": "Kewajiban Jangka Pendek", "panjang": "Kewajiban Jangka Panjang"}),
    "modal": ("Modal", "kredit", {"ekuitas": "Ekuitas"}),
    "pendapatan": ("Pendapatan", "kredit", {"usaha": "Pendapatan Usaha", "lain": "Pendapatan Lain-lain"}),
    "beban": ("Beban", "debit", {"pokok": "Beban Pokok", "operasional": "Beban Operasional", "lain": "Beban Lain-lain"}),
}
NOMINAL = ("pendapatan", "beban")
JENIS_JURNAL = {"umum": ("Umum", "JU"), "penyesuaian": ("Penyesuaian", "JP"), "penutup": ("Penutup", "JT")}
PERAN = {"": "Biasa", "modal": "Modal pemilik", "prive": "Prive", "ikhtisar": "Ikhtisar laba rugi"}

# kode, nama, kelompok, sub, saldo normal, kas?, peran
_DASAR = [
    ("1101", "Kas", "aset", "lancar", "debit", True, ""),
    ("1102", "Bank", "aset", "lancar", "debit", True, ""),
    ("1103", "Piutang Usaha", "aset", "lancar", "debit", False, ""),
    ("1105", "Perlengkapan", "aset", "lancar", "debit", False, ""),
    ("1106", "Sewa Dibayar di Muka", "aset", "lancar", "debit", False, ""),
    ("1201", "Peralatan", "aset", "tetap", "debit", False, ""),
    ("1202", "Akumulasi Penyusutan Peralatan", "aset", "tetap", "kredit", False, ""),
    ("1203", "Kendaraan", "aset", "tetap", "debit", False, ""),
    ("1204", "Akumulasi Penyusutan Kendaraan", "aset", "tetap", "kredit", False, ""),
    ("2101", "Utang Usaha", "kewajiban", "pendek", "kredit", False, ""),
    ("2102", "Utang Gaji", "kewajiban", "pendek", "kredit", False, ""),
    ("2103", "Pendapatan Diterima di Muka", "kewajiban", "pendek", "kredit", False, ""),
    ("2104", "Utang Pajak", "kewajiban", "pendek", "kredit", False, ""),
    ("2201", "Utang Bank", "kewajiban", "panjang", "kredit", False, ""),
    ("3101", "Modal Pemilik", "modal", "ekuitas", "kredit", False, "modal"),
    ("3102", "Prive", "modal", "ekuitas", "debit", False, "prive"),
    ("3103", "Ikhtisar Laba Rugi", "modal", "ekuitas", "kredit", False, "ikhtisar"),
    ("4201", "Pendapatan Lain-lain", "pendapatan", "lain", "kredit", False, ""),
    ("6101", "Beban Gaji", "beban", "operasional", "debit", False, ""),
    ("6102", "Beban Sewa", "beban", "operasional", "debit", False, ""),
    ("6103", "Beban Listrik dan Internet", "beban", "operasional", "debit", False, ""),
    ("6104", "Beban Perlengkapan", "beban", "operasional", "debit", False, ""),
    ("6105", "Beban Penyusutan", "beban", "operasional", "debit", False, ""),
    ("6106", "Beban Pemasaran", "beban", "operasional", "debit", False, ""),
    ("6107", "Beban Transportasi", "beban", "operasional", "debit", False, ""),
    ("6108", "Beban Langganan Aplikasi", "beban", "operasional", "debit", False, ""),
    ("6109", "Beban Administrasi Bank", "beban", "lain", "debit", False, ""),
    ("6110", "Beban Pajak", "beban", "lain", "debit", False, ""),
]
_JASA = [("4101", "Pendapatan Jasa", "pendapatan", "usaha", "kredit", False, "")]
_DAGANG = [
    ("1104", "Persediaan Barang Dagang", "aset", "lancar", "debit", False, ""),
    ("4101", "Penjualan", "pendapatan", "usaha", "kredit", False, ""),
    ("4102", "Retur dan Potongan Penjualan", "pendapatan", "usaha", "debit", False, ""),
    ("5101", "Harga Pokok Penjualan", "beban", "pokok", "debit", False, ""),
    ("5102", "Beban Angkut Pembelian", "beban", "pokok", "debit", False, ""),
]
TEMPLATE = {"jasa": _DASAR + _JASA, "dagang": _DASAR + _DAGANG, "kosong": []}


def template_akun(jenis):
    kunci = ("kode", "nama", "kelompok", "sub", "normal", "kas", "peran")
    return [dict(zip(kunci, b)) for b in sorted(TEMPLATE[jenis])]


def hari_ini():
    return datetime.now(WIB).date().isoformat()


def sehari_sebelum(tanggal):
    return (date.fromisoformat(tanggal) - timedelta(days=1)).isoformat()


# ---------------------------------------------------------------- validasi jurnal

def periksa_baris(baris, akun_sah):
    """Kembalikan (baris bersih, pesan galat)."""
    bersih = []
    for i, b in enumerate(baris or [], 1):
        try:
            debit, kredit = _bulat(b.get("debit")), _bulat(b.get("kredit"))
        except (ValueError, TypeError, AttributeError):
            return None, f"Baris {i}: nilai harus berupa angka rupiah bulat."
        akun = str(b.get("akun_id") or "")
        if not akun and not debit and not kredit:
            continue
        if akun not in akun_sah:
            return None, f"Baris {i}: pilih akun dulu."
        if debit < 0 or kredit < 0:
            return None, f"Baris {i}: nilai tidak boleh negatif."
        if bool(debit) == bool(kredit):
            return None, f"Baris {i}: isi salah satu, debit atau kredit."
        if max(debit, kredit) > 10 ** 15:
            return None, f"Baris {i}: nilai terlalu besar."
        bersih.append({"akun_id": akun, "debit": debit, "kredit": kredit})
    if len(bersih) < 2:
        return None, "Jurnal butuh minimal dua baris."
    d, k = sum(b["debit"] for b in bersih), sum(b["kredit"] for b in bersih)
    if d != k:
        return None, f"Jurnal belum seimbang. Debit {rupiah(d)}, kredit {rupiah(k)}, selisih {rupiah(abs(d - k))}."
    return bersih, None


def _bulat(nilai):
    if nilai in (None, ""):
        return 0
    if isinstance(nilai, bool) or (isinstance(nilai, float) and not nilai.is_integer()):
        raise ValueError
    return int(nilai)


def rupiah(n):
    teks = "Rp\u00a0" + f"{abs(n):,}".replace(",", ".")
    return f"({teks})" if n < 0 else teks


# ---------------------------------------------------------------- buku

class Buku:
    """Kumpulan akun + jurnal satu usaha, sumber semua laporan."""

    def __init__(self, usaha, akun, jurnal):
        self.usaha = usaha
        self.jurnal = sorted(jurnal, key=lambda j: (j["tanggal"], j["nomor"]))
        akun = list(akun)
        # Restore mode gabung bisa menyisakan baris jurnal tanpa akun; tampilkan, jangan disembunyikan.
        hilang = {str(b["akun_id"]) for j in self.jurnal for b in j["baris"]} - {str(a["_id"]) for a in akun}
        akun += [{"_id": i, "kode": "?", "nama": "Akun tidak ditemukan", "kelompok": "aset", "sub": "lancar",
                  "normal": "debit", "kas": False, "peran": ""} for i in sorted(hilang)]
        self.akun = sorted(akun, key=lambda a: a["kode"])
        self.peta = {str(a["_id"]): a for a in self.akun}

    # ---- dasar

    def pilih(self, dari=None, sampai=None, jenis=None, kecuali=()):
        for j in self.jurnal:
            if (dari and j["tanggal"] < dari) or (sampai and j["tanggal"] > sampai):
                continue
            if (jenis and j["jenis"] != jenis) or j["jenis"] in kecuali:
                continue
            yield j

    @staticmethod
    def mutasi(jurnal):
        """{akun_id: [total debit, total kredit]}"""
        hasil = defaultdict(lambda: [0, 0])
        for j in jurnal:
            for b in j["baris"]:
                hasil[str(b["akun_id"])][0] += b["debit"]
                hasil[str(b["akun_id"])][1] += b["kredit"]
        return hasil

    def neto(self, jurnal):
        """{akun_id: debit - kredit}"""
        return {k: d - c for k, (d, c) in self.mutasi(jurnal).items()}

    def milik(self, kelompok, sub=None):
        return [a for a in self.akun if a["kelompok"] == kelompok and (sub is None or a["sub"] == sub)]

    def _jumlah(self, neto, kelompok):
        return sum(neto.get(str(a["_id"]), 0) for a in self.akun if a["kelompok"] in kelompok)

    def laba(self, dari=None, sampai=None):
        neto = self.neto(self.pilih(dari, sampai, kecuali=("penutup",)))
        return -self._jumlah(neto, NOMINAL)

    def _tabel(self, judul, periode, kolom, baris, **lain):
        return {"judul": judul, "usaha": self.usaha["nama"], "periode": periode, "kolom": kolom, "baris": baris, **lain}

    # ---- buku besar

    def buku_besar(self, akun_id, dari=None, sampai=None):
        akun = self.peta[akun_id]
        tanda = 1 if akun["normal"] == "debit" else -1
        saldo = tanda * self.neto(self.pilih(None, sehari_sebelum(dari))).get(akun_id, 0) if dari else 0
        baris = [_b(["", "", "Saldo awal", None, None, saldo], "sub")] if dari else []
        td = tk = 0
        for j in self.pilih(dari, sampai):
            for b in j["baris"]:
                if str(b["akun_id"]) != akun_id:
                    continue
                saldo += tanda * (b["debit"] - b["kredit"])
                td, tk = td + b["debit"], tk + b["kredit"]
                baris.append(_b([tanggal_pendek(j["tanggal"]), j["nomor"], j["keterangan"], b["debit"] or None, b["kredit"] or None, saldo]))
        baris.append(_b(["", "", "Saldo akhir", td, tk, saldo], "grand"))
        return self._tabel(f"Buku Besar: {akun['kode']} {akun['nama']}", periode(dari, sampai), [
            _k("Tanggal"), _k("No. bukti"), _k("Keterangan"), _k("Debit", "uang"), _k("Kredit", "uang"), _k("Saldo", "uang")],
            baris, catatan=[f"Saldo normal {akun['normal']}."])

    # ---- neraca saldo

    def neraca_saldo(self, sampai=None, tahap="semua", dari=None):
        kecuali = {"sebelum": ("penyesuaian", "penutup"), "disesuaikan": ("penutup",)}.get(tahap, ())
        # Penyesuaian/penutup periode lama tetap dihitung; yang disaring hanya milik periode berjalan.
        neto = self.neto(j for j in self.pilih(None, sampai)
                         if j["jenis"] not in kecuali or (dari and j["tanggal"] < dari))
        baris, td, tk = [], 0, 0
        for a in self.akun:
            n = neto.get(str(a["_id"]), 0)
            if n:
                d, k = max(n, 0), max(-n, 0)
                td, tk = td + d, tk + k
                baris.append(_b([a["kode"], a["nama"], d or None, k or None]))
        baris.append(_b(["", "Total", td, tk], "grand"))
        judul = {"sebelum": "Neraca Saldo Sebelum Penyesuaian", "disesuaikan": "Neraca Saldo Disesuaikan"}.get(tahap, "Neraca Saldo")
        return self._tabel(judul, per(sampai), [_k("Kode"), _k("Akun"), _k("Debit", "uang"), _k("Kredit", "uang")],
                           baris, seimbang=td == tk)

    # ---- kertas kerja

    def neraca_lajur(self, dari=None, sampai=None):
        akhir = list(self.pilih(None, sampai))
        lalu = self.neto(j for j in akhir if dari and j["tanggal"] < dari)
        kini = [j for j in akhir if not dari or j["tanggal"] >= dari]
        pokok = self.neto(j for j in kini if j["jenis"] == "umum")
        sesuai = self.mutasi(j for j in kini if j["jenis"] == "penyesuaian")
        total = [0] * 10
        baris = []

        def tambah(kode, nama, ns, adj, nominal):
            nsd = ns + adj[0] - adj[1]
            pasang = [ns, None, nsd, nsd if nominal else 0, 0 if nominal else nsd]
            sel = []
            for i, n in enumerate(pasang):
                d, k = adj if i == 1 else (max(n, 0), max(-n, 0))
                total[i * 2] += d
                total[i * 2 + 1] += k
                sel += [d or None, k or None]
            if any(sel):
                baris.append(_b([kode, nama, *sel]))

        laba_lalu = self._jumlah(lalu, NOMINAL)
        for a in self.akun:
            id_, nominal = str(a["_id"]), a["kelompok"] in NOMINAL
            tambah(a["kode"], a["nama"], pokok.get(id_, 0) + (0 if nominal else lalu.get(id_, 0)), tuple(sesuai.get(id_, (0, 0))), nominal)
        if laba_lalu:
            tambah("", "Laba periode lalu (belum ditutup)", laba_lalu, (0, 0), False)
        baris.append(_b(["", "Jumlah", *total], "total"))
        laba = total[7] - total[6]
        naik, turun = max(laba, 0), max(-laba, 0)
        selisih = [None] * 6 + [naik or None, turun or None, turun or None, naik or None]
        baris.append(_b(["", "Laba bersih" if laba >= 0 else "Rugi bersih", *selisih]))
        akhirnya = total[:6] + [total[6] + naik, total[7] + turun, total[8] + turun, total[9] + naik]
        baris.append(_b(["", "Total", *akhirnya], "grand"))
        kolom = [_k("Kode"), _k("Akun")]
        for g_ in ("Neraca saldo", "Penyesuaian", "NS disesuaikan", "Laba rugi", "Neraca"):
            kolom += [_k("Debit", "angka", g_), _k("Kredit", "angka", g_)]
        return self._tabel("Kertas Kerja (Neraca Lajur)", periode(dari, sampai), kolom, baris,
                           catatan=["Nilai dalam rupiah. Jurnal penutup periode ini tidak disertakan."],
                           seimbang=all(akhirnya[i] == akhirnya[i + 1] for i in range(0, 10, 2)))

    # ---- laporan keuangan

    def _bagian(self, baris, judul, akun, neto, tanda):
        """Tambah satu bagian laporan; kembalikan totalnya."""
        isi = [(a, tanda * neto.get(str(a["_id"]), 0)) for a in akun]
        isi = [(a, n) for a, n in isi if n]
        total = sum(n for _, n in isi)
        if isi:
            baris.append(_b([judul, None], "judul"))
            baris += [_b([a["nama"], n], "rinci") for a, n in isi]
            baris.append(_b([f"Total {judul}", total], "total"))
        return total

    def laba_rugi(self, dari=None, sampai=None):
        neto = self.neto(self.pilih(dari, sampai, kecuali=("penutup",)))
        baris = []
        usaha = self._bagian(baris, "Pendapatan Usaha", self.milik("pendapatan", "usaha"), neto, -1)
        pokok = self._bagian(baris, "Beban Pokok", self.milik("beban", "pokok"), neto, 1)
        if pokok:
            baris.append(_b(["Laba kotor", usaha - pokok], "sub"))
        ops = self._bagian(baris, "Beban Operasional", self.milik("beban", "operasional"), neto, 1)
        baris.append(_b(["Laba usaha", usaha - pokok - ops], "sub"))
        lain = self._bagian(baris, "Pendapatan Lain-lain", self.milik("pendapatan", "lain"), neto, -1)
        beban_lain = self._bagian(baris, "Beban Lain-lain", self.milik("beban", "lain"), neto, 1)
        laba = usaha - pokok - ops + lain - beban_lain
        baris.append(_b(["Laba bersih" if laba >= 0 else "Rugi bersih", laba], "grand"))
        return self._tabel("Laporan Laba Rugi", periode(dari, sampai), _dua(), baris, nilai=laba)

    def perubahan_modal(self, dari=None, sampai=None):
        ekuitas = ("modal", *NOMINAL)
        awal = -self._jumlah(self.neto(self.pilih(None, sehari_sebelum(dari))), ekuitas) if dari else 0
        neto = self.neto(self.pilih(dari, sampai, kecuali=("penutup",)))
        akhir = -self._jumlah(self.neto(self.pilih(None, sampai)), ekuitas)
        laba = -self._jumlah(neto, NOMINAL)
        prive = sum(neto.get(str(a["_id"]), 0) for a in self.milik("modal") if a["peran"] == "prive")
        baris = [_b(["Modal awal", awal], "sub")]
        for a in self.milik("modal"):
            n = -neto.get(str(a["_id"]), 0)
            if n and a["peran"] != "prive":
                baris.append(_b([f"Setoran / perubahan {a['nama']}", n], "rinci"))
        setor = sum(b["sel"][1] for b in baris[1:])
        baris.append(_b(["Laba bersih" if laba >= 0 else "Rugi bersih", laba], "rinci"))
        baris.append(_b(["Prive", -prive], "rinci"))
        sisa = akhir - (awal + setor + laba - prive)
        if sisa:
            baris.append(_b(["Pengaruh jurnal penutup di luar modal", sisa], "rinci"))
        baris.append(_b(["Kenaikan modal" if akhir >= awal else "Penurunan modal", akhir - awal], "total"))
        baris.append(_b(["Modal akhir", akhir], "grand"))
        return self._tabel("Laporan Perubahan Modal", periode(dari, sampai), _dua(), baris, nilai=akhir)

    def neraca(self, sampai=None):
        neto = self.neto(self.pilih(None, sampai))
        baris = []
        aset = sum(self._bagian(baris, KELOMPOK["aset"][2][s], self.milik("aset", s), neto, 1) for s in ("lancar", "tetap"))
        baris.append(_b(["Total Aset", aset], "grand"))
        utang = sum(self._bagian(baris, KELOMPOK["kewajiban"][2][s], self.milik("kewajiban", s), neto, -1) for s in ("pendek", "panjang"))
        baris.append(_b(["Ekuitas", None], "judul"))
        ekuitas = 0
        for a in self.milik("modal"):
            n = -neto.get(str(a["_id"]), 0)
            ekuitas += n
            if n:
                baris.append(_b([a["nama"], n], "rinci"))
        berjalan = -self._jumlah(neto, NOMINAL)
        if berjalan:
            baris.append(_b(["Laba berjalan (belum ditutup)" if berjalan > 0 else "Rugi berjalan (belum ditutup)", berjalan], "rinci"))
        ekuitas += berjalan
        baris.append(_b(["Total Ekuitas", ekuitas], "total"))
        baris.append(_b(["Total Kewajiban dan Ekuitas", utang + ekuitas], "grand"))
        return self._tabel("Neraca (Posisi Keuangan)", per(sampai), _dua(), baris, seimbang=aset == utang + ekuitas, nilai=aset)

    def _aktivitas(self, akun):
        if akun["kelompok"] == "aset" and akun["sub"] == "tetap":
            return "investasi"
        if akun["kelompok"] == "modal" or (akun["kelompok"] == "kewajiban" and akun["sub"] == "panjang"):
            return "pendanaan"
        return "operasi"

    def arus_kas(self, dari=None, sampai=None):
        """Metode langsung: perubahan kas tiap jurnal dibagi ke akun lawannya secara proporsional."""
        kas = {id_ for id_, a in self.peta.items() if a.get("kas")}
        saldo_kas = lambda jurnal: sum(n for id_, n in self.neto(jurnal).items() if id_ in kas)  # noqa: E731
        awal = saldo_kas(self.pilih(None, sehari_sebelum(dari))) if dari else 0
        arus = {"operasi": defaultdict(int), "investasi": defaultdict(int), "pendanaan": defaultdict(int)}
        for j in self.pilih(dari, sampai):
            bersih = sum(b["debit"] - b["kredit"] for b in j["baris"] if str(b["akun_id"]) in kas)
            if not bersih:
                continue
            sisi = "kredit" if bersih > 0 else "debit"
            lawan = [(str(b["akun_id"]), b[sisi]) for b in j["baris"] if str(b["akun_id"]) not in kas and b[sisi]]
            sisa, sisa_bobot = bersih, sum(n for _, n in lawan)
            for id_, n in lawan:
                bagian = sisa * n // sisa_bobot
                sisa, sisa_bobot = sisa - bagian, sisa_bobot - n
                arus[self._aktivitas(self.peta[id_])][id_] += bagian
        baris, naik = [], 0
        for kunci, judul in (("operasi", "Aktivitas Operasi"), ("investasi", "Aktivitas Investasi"), ("pendanaan", "Aktivitas Pendanaan")):
            isi = [(self.peta[i], n) for i, n in arus[kunci].items() if n]
            if not isi:
                continue
            total = sum(n for _, n in isi)
            naik += total
            baris.append(_b([judul, None], "judul"))
            for a, n in sorted(isi, key=lambda x: x[0]["kode"]):
                baris.append(_b([("Penerimaan dari " if n > 0 else "Pembayaran untuk ") + a["nama"], n], "rinci"))
            baris.append(_b([f"Kas bersih {judul}", total], "total"))
        akhir = saldo_kas(self.pilih(None, sampai))
        baris += [_b(["Kenaikan kas bersih" if naik >= 0 else "Penurunan kas bersih", naik], "sub"),
                  _b(["Kas awal periode", awal], "sub"), _b(["Kas akhir periode", akhir], "grand")]
        catatan = [] if kas else ["Belum ada akun yang ditandai sebagai kas. Tandai di Bagan Akun."]
        return self._tabel("Laporan Arus Kas", periode(dari, sampai), _dua(), baris, catatan=catatan,
                           seimbang=awal + naik == akhir, nilai=akhir)

    # ---- penutup & ringkasan

    def rancang_penutup(self, sampai):
        """Empat jurnal penutup baku untuk saldo nominal yang masih terbuka per tanggal `sampai`."""
        peran = {a["peran"]: str(a["_id"]) for a in self.akun if a.get("peran")}
        kurang = [PERAN[p] for p in ("modal", "ikhtisar") if p not in peran]
        if kurang:
            raise ValueError("Tentukan dulu akun dengan peran: " + ", ".join(kurang) + " di Bagan Akun.")
        neto = self.neto(self.pilih(None, sampai))
        rancangan = []

        def tutup(akun, lawan, keterangan):
            baris = []
            for id_ in akun:
                n = neto.get(id_, 0)
                if n:
                    baris.append({"akun_id": id_, "debit": max(-n, 0), "kredit": max(n, 0)})
            selisih = sum(b["debit"] - b["kredit"] for b in baris)
            if baris and selisih:
                baris.append({"akun_id": lawan, "debit": max(-selisih, 0), "kredit": max(selisih, 0)})
            if baris:
                rancangan.append({"keterangan": keterangan, "baris": baris})
                neto[lawan] = neto.get(lawan, 0) - selisih
            for id_ in akun:
                neto[id_] = 0

        tutup([str(a["_id"]) for a in self.milik("pendapatan")], peran["ikhtisar"], "Menutup akun pendapatan")
        tutup([str(a["_id"]) for a in self.milik("beban")], peran["ikhtisar"], "Menutup akun beban")
        tutup([peran["ikhtisar"]], peran["modal"], "Menutup ikhtisar laba rugi ke modal")
        if "prive" in peran:
            tutup([peran["prive"]], peran["modal"], "Menutup prive ke modal")
        return rancangan

    def ringkasan(self, bulan=6):
        kini = date.fromisoformat(hari_ini())
        daftar = []
        for i in range(bulan - 1, -1, -1):
            urut = kini.year * 12 + kini.month - 1 - i
            daftar.append(f"{urut // 12}-{urut % 12 + 1:02d}")
        hasil = {b: {"bulan": b, "pendapatan": 0, "beban": 0} for b in daftar}
        for j in self.pilih(daftar[0] + "-01", None, kecuali=("penutup",)):
            wadah = hasil.get(j["tanggal"][:7])
            if not wadah:
                continue
            for b in j["baris"]:
                kel = self.peta[str(b["akun_id"])]["kelompok"]
                if kel == "pendapatan":
                    wadah["pendapatan"] += b["kredit"] - b["debit"]
                elif kel == "beban":
                    wadah["beban"] += b["debit"] - b["kredit"]
        kas = sum(n for i, n in self.neto(self.pilih(None, kini.isoformat())).items() if self.peta[i].get("kas"))
        return {"bulan": list(hasil.values()), "kas": kas, "jumlah_jurnal": len(self.jurnal)}


# ---------------------------------------------------------------- bentuk tabel

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


def _b(sel, gaya=""):
    return {"sel": sel, "gaya": gaya}


def _k(label, jenis="teks", grup=None):
    return {"label": label, "jenis": jenis, "grup": grup}


def _dua():
    return [_k("Keterangan"), _k("Jumlah", "uang")]


def tanggal_panjang(t):
    d = date.fromisoformat(t)
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def tanggal_pendek(t):
    d = date.fromisoformat(t)
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def periode(dari, sampai):
    if dari and sampai:
        return f"Periode {tanggal_panjang(dari)} sampai {tanggal_panjang(sampai)}"
    if sampai:
        return f"Sampai {tanggal_panjang(sampai)}"
    return f"Sejak {tanggal_panjang(dari)}" if dari else "Semua periode"


def per(sampai):
    return f"Per {tanggal_panjang(sampai or hari_ini())}"
