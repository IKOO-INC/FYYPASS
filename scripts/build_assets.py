"""Menyiapkan aset pihak ketiga ke public/static. Dijalankan sekali saat pengembangan, bukan saat deploy.

Pakai: python scripts/build_assets.py <folder berisi hasil `npm pack` yang sudah diekstrak>
Butuh: pillow, fonttools, brotli
"""
import io, json, shutil, sys
from pathlib import Path
from PIL import Image
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.sbixGlyph import Glyph as SbixGlyph
from fontTools.ttLib.tables.sbixStrike import Strike
from fontTools.varLib import instancer

PAKET = Path(sys.argv[1])
AKAR = Path(__file__).resolve().parent.parent
STATIC = AKAR / "public" / "static"


def paket(awalan):
    return next(PAKET.glob(awalan + "*"))


def kecilkan(gambar, warna):
    keluaran = io.BytesIO()
    gambar.quantize(warna, method=Image.Quantize.FASTOCTREE).save(keluaran, "PNG", optimize=True)
    return keluaran.getvalue()


def emoji():
    sumber = paket("emoji-datasource-apple")
    data = json.loads((sumber / "emoji.json").read_text())
    tujuan = STATIC / "emoji"
    tujuan.mkdir(parents=True, exist_ok=True)
    daftar = []  # (urutan codepoint lengkap, nama berkas)
    for e in data:
        for v in [e, *e.get("skin_variations", {}).values()]:
            if v.get("has_img_apple"):
                daftar.append((v["unified"], v["image"]))
    font_png = {}
    for unified, berkas in daftar:
        kunci = "-".join(c for c in unified.lower().split("-") if c != "fe0f")
        im = Image.open(sumber / "img/apple/64" / berkas).convert("RGBA")
        (tujuan / f"{kunci}.png").write_bytes(kecilkan(im, 160))
        font_png[kunci] = (unified.lower().split("-"), kecilkan(im.resize((40, 40), Image.LANCZOS), 64))
    font_emoji(font_png)
    print("emoji:", len(daftar))


def font_emoji(gambar):
    """Font sbix kecil supaya emoji di <input>/<textarea> (yang tidak bisa memuat <img>) tetap gaya Apple."""
    nama, cmap, baris = [".notdef"], {}, []
    tunggal = set()
    for unified, _ in gambar.values():
        tunggal.update(unified)
    for cp in sorted(tunggal | {"200d", "fe0f"}, key=lambda c: int(c, 16)):
        nama.append("u" + cp)
        cmap[int(cp, 16)] = "u" + cp
    for kunci, (unified, _) in gambar.items():
        tanpa = [c for c in unified if c != "fe0f"]
        if len(tanpa) == 1:
            continue
        g = "e" + kunci.replace("-", "_")
        nama.append(g)
        for urut in {tuple(unified), tuple(tanpa)}:
            baris.append((urut, g))
    baris.sort(key=lambda b: -len(b[0]))
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(nama)
    fb.setupCharacterMap(cmap)
    pena = TTGlyphPen(None)  # tabel glyf tanpa satu pun kontur ditolak browser
    for i, titik in enumerate([(0, 0), (0, 10), (10, 10), (10, 0)]):
        (pena.lineTo if i else pena.moveTo)(titik)
    pena.closePath()
    fb.setupGlyf({n: pena.glyph() if n == ".notdef" else TTGlyphPen(None).glyph() for n in nama})
    kosong = {".notdef", "u200d", "ufe0f"}
    fb.setupHorizontalMetrics({n: (0 if n in kosong else 1250, 0) for n in nama})
    fb.setupHorizontalHeader(ascent=950, descent=-250)
    fb.setupNameTable({"familyName": "FYY Emoji", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=950, sTypoDescender=-250, usWinAscent=950, usWinDescent=250)
    fb.setupPost()
    fitur = "feature ccmp {\n" + "\n".join(
        f"sub {' '.join('u' + c for c in urut)} by {g};" for urut, g in baris) + "\n} ccmp;"
    addOpenTypeFeaturesFromString(fb.font, fitur)
    sbix = newTable("sbix")
    sbix.version, sbix.flags, sbix.numStrikes = 1, 1, 1
    strike = Strike(ppem=32, resolution=72)
    peta = {("u" + k if "-" not in k else "e" + k.replace("-", "_")): png for k, (_, png) in gambar.items()}
    for n in nama:
        strike.glyphs[n] = (SbixGlyph(glyphName=n, graphicType="png ", imageData=peta[n], originOffsetX=0, originOffsetY=-6)
                            if n in peta else SbixGlyph(glyphName=n))
    sbix.strikes = {32: strike}
    fb.font["sbix"] = sbix
    fb.font.flavor = "woff2"
    fb.save(STATIC / "fonts" / "fyy-emoji.woff2")


def font_teks():
    sumber = paket("fontsource-variable-plus-jakarta-sans") / "files"
    for potong in ("latin", "latin-ext"):
        shutil.copy(sumber / f"plus-jakarta-sans-{potong}-wght-normal.woff2", STATIC / "fonts" / f"jakarta-{potong}.woff2")
    # Versi statis untuk ekspor PDF.
    for nama, berat in (("Regular", 450), ("Bold", 700)):
        f = TTFont(sumber / "plus-jakarta-sans-latin-wght-normal.woff2")
        f = instancer.instantiateVariableFont(f, {"wght": berat})
        f.flavor = None
        f.save(AKAR / "app" / "assets" / f"Jakarta-{nama}.ttf")


def fontawesome():
    sumber = paket("fortawesome-fontawesome-free")
    tujuan = STATIC / "vendor" / "fontawesome"
    (tujuan / "css").mkdir(parents=True, exist_ok=True)
    (tujuan / "webfonts").mkdir(exist_ok=True)
    for n in ("fontawesome.min.css", "solid.min.css"):
        shutil.copy(sumber / "css" / n, tujuan / "css" / n)
    shutil.copy(sumber / "webfonts" / "fa-solid-900.woff2", tujuan / "webfonts")
    shutil.copy(sumber / "LICENSE.txt", tujuan)


if __name__ == "__main__":
    (STATIC / "fonts").mkdir(parents=True, exist_ok=True)
    fontawesome()
    font_teks()
    emoji()
