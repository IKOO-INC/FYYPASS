"""Enkripsi AES-256-GCM untuk sandi dan URI database tambahan."""
import base64
import binascii
import hashlib
import hmac
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ..config import env
from ..errors import AppError


class Vault:
    """Teks tersimpan sebagai `v1:<base64(nonce + ciphertext + tag)>`.

    `konteks` diikat sebagai data terautentikasi, jadi ciphertext milik satu dokumen
    tidak bisa dipindah ke dokumen lain.
    """

    VERSI = "v1:"

    def __init__(self, kunci):
        self._kunci = kunci
        self._aes = AESGCM(kunci)

    @classmethod
    def dari_env(cls):
        mentah = env("VAULT_KEY")
        if not mentah:
            raise AppError("VAULT_KEY belum diatur di Environment Variables.", 503, "vault_belum_diatur")
        return cls(cls._baca_kunci(mentah))

    @staticmethod
    def _baca_kunci(mentah):
        for baca in (bytes.fromhex, lambda s: base64.b64decode(s.replace("-", "+").replace("_", "/") + "=" * (-len(s) % 4), validate=True)):
            try:
                kunci = baca(mentah)
            except (ValueError, binascii.Error):
                continue
            if len(kunci) == 32:
                return kunci
        raise AppError("VAULT_KEY harus 32 byte dalam format base64 atau hex.", 503, "vault_salah")

    @property
    def sidik(self):
        """Penanda kunci (bukan kuncinya) untuk mendeteksi VAULT_KEY yang berbeda saat restore."""
        return hmac.new(self._kunci, b"fyypass-sidik", hashlib.sha256).hexdigest()[:12]

    def kunci(self, teks, konteks):
        nonce = os.urandom(12)
        isi = self._aes.encrypt(nonce, teks.encode(), str(konteks).encode())
        return self.VERSI + base64.b64encode(nonce + isi).decode()

    def buka(self, tersimpan, konteks):
        try:
            if not tersimpan.startswith(self.VERSI):
                raise ValueError
            data = base64.b64decode(tersimpan[len(self.VERSI):], validate=True)
            return self._aes.decrypt(data[:12], data[12:], str(konteks).encode()).decode()
        except (InvalidTag, ValueError, AttributeError, binascii.Error):
            raise AppError("Sandi tidak bisa dibuka. VAULT_KEY berbeda dari yang dipakai saat menyimpan.",
                           409, "vault_kunci_beda") from None
