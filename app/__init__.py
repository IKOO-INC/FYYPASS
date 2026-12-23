import secrets
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from flask import Flask
from flask.json.provider import DefaultJSONProvider

from . import errors
from .config import di_vercel, env


class Penyedia(DefaultJSONProvider):
    ensure_ascii = False

    @staticmethod
    def default(o):
        if isinstance(o, ObjectId):
            return str(o)
        if isinstance(o, datetime):
            return (o if o.tzinfo else o.replace(tzinfo=timezone.utc)).isoformat()
        return DefaultJSONProvider.default(o)


def create_app():
    app = Flask(__name__, static_folder="../public/static", static_url_path="/static")
    app.json = Penyedia(app)
    rahasia = env("SECRET_KEY")
    app.config.update(
        SECRET_KEY=rahasia or secrets.token_hex(32),
        SESSION_COOKIE_NAME="fyypass",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=di_vercel(),
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        MAX_CONTENT_LENGTH=4_400_000,
        TEMPLATES_AUTO_RELOAD=not di_vercel(),
    )
    app.jinja_env.trim_blocks = app.jinja_env.lstrip_blocks = True

    if di_vercel() and not rahasia:
        @app.before_request
        def _tanpa_kunci():
            raise errors.AppError("SECRET_KEY belum diatur di Environment Variables Vercel.", 503, "secret_belum_diatur")

    errors.daftarkan(app)
    from . import auth
    from .routes import bookmark, catatan, dashboard, developer, galeri, kalender, keuangan, project, sandi
    auth.pasang(app)
    for modul in (auth, dashboard, kalender, project, sandi, catatan, bookmark, galeri, keuangan, developer):
        app.register_blueprint(modul.bp)
    return app
