# FYYPASS

Ruang kerja pribadi: sandi terenkripsi, kalender, jadwal project, catatan, bookmark, galeri, dan pembukuan beberapa usaha. Flask di Vercel, data di MongoDB Atlas, media di Cloudinary.

## Environment variables

| Nama | Isi |
| --- | --- |
| `MONGO_URI` | Connection string MongoDB Atlas. Network Access harus mengizinkan `0.0.0.0/0` karena alamat IP Vercel berubah-ubah. |
| `MONGO_DB_NAME` | Nama database, bawaan `fyypass` |
| `SECRET_KEY` | Teks acak minimal 32 karakter untuk cookie sesi |
| `VAULT_KEY` | Kunci AES 32 byte (hex atau base64). **Simpan salinannya.** Kalau hilang, semua sandi tidak bisa dibuka lagi, termasuk dari backup. |
| `APP_USERNAME` | Username login |
| `APP_PASSWORD_HASH` | Hash werkzeug password login |
| `DEV_PASSWORD_HASH` | Hash werkzeug password halaman Developer |
| `CLAUDINARY_DB` | Tujuh akun Cloudinary dalam satu JSON, lihat di bawah |

Isi `CLAUDINARY_DB`: slot `a`, `b`, `c` untuk foto dan `d`, `e`, `f`, `g` untuk video. Slot yang belum ada cukup diisi `""`; slot itu dilewati.

```json
{
  "a": {"cloud_name": "", "api_key": "", "api_secret": ""},
  "b": "",
  "c": "",
  "d": {"cloud_name": "", "api_key": "", "api_secret": ""},
  "e": "",
  "f": "",
  "g": ""
}
```

Deploy ulang setelah mengubah nilai. Contoh daftar lengkap ada di `.env.example`.

Membuat hash password dan kunci:

```bash
python -c "from werkzeug.security import generate_password_hash as h; print(h(input('Password: ')))"
python -c "import secrets; print(secrets.token_hex(32))"
```

Lupa password? Ganti hash-nya di Vercel lalu deploy ulang. Hash baru mengalahkan password yang pernah diganti dari aplikasi.

## Unggah media

Browser meminta tanda tangan ke server, lalu mengirim berkas langsung ke Cloudinary. Kalau satu slot gagal, slot berikutnya dicoba berurutan: A, B, C untuk foto dan D, E, F, G untuk video. Kunci API secret tidak pernah sampai ke browser.

Foto yang melewati batas slot (paket gratis: 10 MB atau 25 megapiksel) dikompres dulu di browser. Batasnya dibaca dari Cloudinary per akun. Mutunya dicari yang tertinggi dan masih muat; dimensi baru dikecilkan bila piksel melewati batas atau mutu 75 pun belum muat. Foto di bawah batas dikirim apa adanya. Foto yang dikompres kehilangan EXIF (tanggal dan lokasi). Gambar animasi dan video tidak dikompres.

## Galeri pribadi

Buka lewat Galeri lalu **Pribadi**. Selalu meminta password login, dan terkunci lagi setelah 5 menit tidak dipakai. Isinya tidak muncul di galeri biasa, dashboard, maupun pencarian.

Berkasnya disimpan di Cloudinary dengan tipe `authenticated`, jadi hanya terbuka lewat alamat bertanda tangan yang dibuat server setelah galeri dibuka. Alamat itu tidak punya masa berlaku: siapa pun yang menerima salinannya tetap bisa membuka berkas tersebut. Memindahkan media masuk atau keluar mengubah tipe berkasnya, sehingga alamat lama tidak berlaku lagi.

## Preset jurnal

**Catat jurnal** menampilkan daftar jenis transaksi. Cukup isi satu nominal; akun debit dan kredit ditentukan preset di `app/services/preset.py`. Akun dicocokkan dengan bagan akun tiap usaha lewat peran, nama, lalu kode, dan preset yang akunnya tidak ada tidak ditampilkan. Transaksi dengan lebih dari dua akun dicatat lewat **Jurnal manual**.

## Kalender, project, dan bookmark

Semuanya tersimpan di MongoDB (koleksi `events`, `tasks`, `bookmarks`) dan ikut dalam backup di halaman Developer.

- **Kalender**: acara sepanjang hari atau berjam, beberapa hari, enam warna, dan berulang (harian sampai tahunan). Satu tanggal dari acara berulang bisa dihapus tanpa menghapus sisanya. Acara bulanan tanggal 31 dilewati di bulan yang tidak punya tanggal itu. Belum ada notifikasi dan belum tersambung ke Google Calendar.
- **Jadwal Project**: nama task, dari siapa, project, status, mulai, tenggat, dan rincian. Tenggat ikut tampil di kalender. Ketik `@` di rincian untuk merujuk media galeri atau catatan; media pribadi tidak muncul di saran.
- **Bookmark**: link `http` dan `https` dengan kategori dan tag. Link berbintang tampil di dashboard.

## Struktur

```
api/index.py        entrypoint Vercel
app/routes/         satu blueprint per fitur
app/services/       CloudinaryPool, Vault, DbManager, akuntansi, kalender, ekspor
app/templates/      halaman Jinja
public/static/      CSS, JS, font, ikon, emoji
tests/              pytest
scripts/            pembuat aset (font emoji, gambar emoji)
```

## Uji

```bash
pip install -r requirements-dev.txt
pytest -q tests
```

Tanpa `TEST_MONGO_URI` uji memakai mongomock. GitHub Actions menjalankannya dengan MongoDB 7.

## Lisensi pihak ketiga

- Efek kaca: [liquid-glass](https://github.com/MuhammadaliMS/liquid-glass), MIT
- Ikon: Font Awesome Free. Font: Plus Jakarta Sans, OFL
- Gambar emoji milik Apple (lewat `emoji-datasource-apple`) dan tidak dilisensikan untuk penggunaan komersial. Repo dan aplikasi ini untuk pemakaian pribadi.
