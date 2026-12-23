"""Mengubah `tabel` laporan menjadi CSV atau PDF."""
import csv
import io
from pathlib import Path

from fpdf import FPDF

from .akuntansi import hari_ini, tanggal_panjang

ASET = Path(__file__).resolve().parent.parent / "assets"


def _aman(teks):
    """Cegah isi sel dibaca sebagai rumus oleh Excel."""
    teks = "" if teks is None else str(teks)
    return "'" + teks if teks[:1] in ("=", "+", "-", "@", "\t") else teks


def csv_dari(tabel):
    berkas = io.StringIO()
    tulis = csv.writer(berkas, delimiter=";")
    for t in (tabel["usaha"], tabel["judul"], tabel["periode"]):
        tulis.writerow([_aman(t)])
    tulis.writerow([])
    tulis.writerow([f"{k['grup']} - {k['label']}" if k.get("grup") else k["label"] for k in tabel["kolom"]])
    for b in tabel["baris"]:
        tulis.writerow([("" if s is None else s) if isinstance(s, int) else _aman(s) for s in b["sel"]])
    return ("\ufeff" + berkas.getvalue()).encode("utf-8")


def _uang(n, rp):
    if n is None:
        return ""
    teks = ("Rp " if rp else "") + f"{abs(n):,}".replace(",", ".")
    return f"({teks})" if n < 0 else teks


class _Halaman(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Jakarta", size=8)
        self.set_text_color(110)
        self.cell(0, 6, f"Dicetak {tanggal_panjang(hari_ini())}")
        self.set_x(-40)
        self.cell(30, 6, f"Halaman {self.page_no()} dari {{nb}}", align="R")


def pdf_dari(tabel):
    kolom = tabel["kolom"]
    lebar_total = 277 if len(kolom) > 6 else 190
    pdf = _Halaman("L" if len(kolom) > 6 else "P", "mm", "A4")
    pdf.set_margins(10, 12)
    pdf.set_auto_page_break(True, 16)
    pdf.add_font("Jakarta", "", ASET / "Jakarta-Regular.ttf")
    pdf.add_font("Jakarta", "B", ASET / "Jakarta-Bold.ttf")
    glif = set(pdf.fonts["jakarta"].cmap)
    bersih = lambda t: "".join(c if ord(c) in glif else "" for c in str(t or "")).strip()  # noqa: E731
    pdf.add_page()
    pdf.set_font("Jakarta", "B", 10)
    pdf.cell(0, 6, bersih(tabel["usaha"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Jakarta", "B", 15)
    pdf.multi_cell(0, 8, bersih(tabel["judul"]), new_x="LMARGIN", new_y="NEXT", align="L")
    pdf.set_font("Jakarta", "", 9)
    pdf.set_text_color(90)
    pdf.cell(0, 6, tabel["periode"], new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_text_color(20)

    ukuran = 6.8 if len(kolom) > 6 else 8.5
    if len(kolom) == 2:
        lebar = [130, 60]
    elif len(kolom) == 4:
        lebar = [22, 88, 40, 40]
    elif len(kolom) == 6:
        lebar = [21, 27, 52, 30, 30, 30]
    else:
        lebar = [13, 54] + [21] * 10
    assert sum(lebar) == lebar_total
    rata = ["R" if k["jenis"] != "teks" else "L" for k in kolom]

    def kepala():
        pdf.set_font("Jakarta", "B", ukuran)
        pdf.set_fill_color(231, 240, 236)
        if any(k.get("grup") for k in kolom):
            pdf.cell(sum(lebar[:2]), 6, "", fill=True)
            for i in range(2, len(kolom), 2):
                pdf.cell(lebar[i] * 2, 6, kolom[i]["grup"], fill=True, align="C")
            pdf.ln()
        for k, w, r in zip(kolom, lebar, rata):
            pdf.cell(w, 6, k["label"], fill=True, align=r)
        pdf.ln()

    kepala()
    for b in tabel["baris"]:
        tebal = b["gaya"] in ("judul", "total", "grand", "sub")
        pdf.set_font("Jakarta", "B" if tebal else "", ukuran)
        teks = [_uang(s, k["jenis"] == "uang") if k["jenis"] != "teks" else bersih(s) for s, k in zip(b["sel"], kolom)]
        if b["gaya"] == "rinci":
            teks[0] = "    " + teks[0]
        baris_teks = [pdf.multi_cell(w - 1, 4.6, t, dry_run=True, output="LINES") if k["jenis"] == "teks" else [t]
                      for t, w, k in zip(teks, lebar, kolom)]
        tinggi = max(4.6 * max(len(x) for x in baris_teks) + 1.4, 6)
        if pdf.get_y() + tinggi > pdf.page_break_trigger:
            pdf.add_page()
            kepala()
            pdf.set_font("Jakarta", "B" if tebal else "", ukuran)
        x, y = pdf.l_margin, pdf.get_y()
        if b["gaya"] in ("total", "grand"):
            pdf.set_draw_color(20 if b["gaya"] == "grand" else 170)
            pdf.line(x, y, x + lebar_total, y)
        for isi, w, r in zip(baris_teks, lebar, rata):
            for i, garis in enumerate(isi):
                pdf.set_xy(x, y + 0.7 + i * 4.6)
                pdf.cell(w, 4.6, garis, align=r)
            x += w
        pdf.set_xy(pdf.l_margin, y + tinggi)
    for c in tabel.get("catatan") or []:
        pdf.ln(2)
        pdf.set_font("Jakarta", "", 8)
        pdf.set_text_color(90)
        pdf.multi_cell(0, 4.5, bersih(c), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
