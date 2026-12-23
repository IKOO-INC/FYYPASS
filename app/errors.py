"""Kesalahan yang sampai ke pengguna, selalu dengan pesan yang bisa ditindaklanjuti."""
from flask import jsonify, render_template, request
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    def __init__(self, pesan, status=400, kode="tidak_valid", **tambahan):
        super().__init__(pesan)
        self.pesan, self.status, self.kode, self.tambahan = pesan, status, kode, tambahan


def minta_json():
    return "/api/" in request.path


def _jawab(pesan, status, kode, **tambahan):
    if minta_json():
        return jsonify(error=pesan, kode=kode, **tambahan), status
    return render_template("galat.html", pesan=pesan, status=status), status


def daftarkan(app):
    @app.errorhandler(AppError)
    def _app(e):
        return _jawab(e.pesan, e.status, e.kode, **e.tambahan)

    @app.errorhandler(PyMongoError)
    def _mongo(e):
        app.logger.error("MongoDB: %s", type(e).__name__)
        return _jawab("Database tidak merespons. Periksa MONGO_URI dan Network Access di MongoDB Atlas, lalu coba lagi.",
                      503, "db_gagal")

    @app.errorhandler(HTTPException)
    def _http(e):
        pesan = {404: "Halaman atau data tidak ditemukan.", 405: "Metode tidak diizinkan.",
                 413: "Data terlalu besar untuk dikirim sekaligus."}.get(e.code, "Permintaan tidak bisa diproses.")
        return _jawab(pesan, e.code, "http_%s" % e.code)

    @app.errorhandler(Exception)
    def _lain(e):
        app.logger.exception("Kesalahan tak terduga")
        return _jawab("Terjadi kesalahan di server. Coba lagi sebentar.", 500, "server")
