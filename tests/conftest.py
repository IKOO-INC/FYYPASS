import os
import sys
import uuid
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cloudinary_palsu import Palsu  # noqa: E402

URI_ASLI = os.environ.get("TEST_MONGO_URI")  # diisi di CI: MongoDB sungguhan
PASSWORD, PASSWORD_DEV = "sandi-uji-1", "sandi-dev-1"


class Klien:
    """Pembungkus test client yang selalu menyertakan header aplikasi."""

    def __init__(self, app):
        self.c = app.test_client()

    def __getattr__(self, metode):
        def panggil(url, json=None, **k):
            return getattr(self.c, metode)(url, headers={"X-FYY": "1"}, **({"json": json} if json is not None else {}), **k)
        return panggil

    def masuk(self, sandi=PASSWORD):
        return self.post("/api/masuk", {"username": "fyy", "password": sandi})


@pytest.fixture
def lingkungan(monkeypatch):
    from app.services import db as modul
    nama = "uji_" + uuid.uuid4().hex[:10]
    for k, v in {"MONGO_URI": URI_ASLI or "mongodb://tiruan", "MONGO_DB_NAME": nama, "SECRET_KEY": "x" * 32, "VAULT_KEY": "ab" * 32,
                 "APP_USERNAME": "fyy", "APP_PASSWORD_HASH": generate_password_hash(PASSWORD),
                 "DEV_PASSWORD_HASH": generate_password_hash(PASSWORD_DEV)}.items():
        monkeypatch.setenv(k, v)
    modul.manager.__init__()
    if not URI_ASLI:
        from mongo_tiruan import pabrik
        modul.manager.pabrik = pabrik
    yield modul.manager
    if URI_ASLI:
        for n in modul.manager.klien(URI_ASLI).list_database_names():
            if n.startswith(nama):
                modul.manager.klien(URI_ASLI).drop_database(n)


@pytest.fixture
def awan(monkeypatch):
    p = Palsu()
    for k, v in p.env().items():
        monkeypatch.setenv(k, v)
    yield p
    p.server.shutdown()


@pytest.fixture
def app(lingkungan):
    from app import create_app
    return create_app()


@pytest.fixture
def anon(app):
    return Klien(app)


@pytest.fixture
def k(anon):
    assert anon.masuk().status_code == 200
    return anon


@pytest.fixture
def dev(k):
    assert k.post("/developer/api/masuk", {"password": PASSWORD_DEV}).status_code == 200
    return k


def pytest_runtest_logreport(report):
    """Di GitHub Actions, tampilkan uji yang gagal sebagai anotasi."""
    if report.failed and os.environ.get("GITHUB_ACTIONS"):
        ringkas = str(report.longrepr)[-1800:].replace("%", "%25").replace("\r", "").replace("\n", "%0A")
        print(f"\n::error title={report.nodeid}::{ringkas}", file=sys.__stdout__, flush=True)
