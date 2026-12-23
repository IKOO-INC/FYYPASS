"""Server Cloudinary tiruan yang benar-benar memeriksa tanda tangan, untuk uji alur unggah dan fallback."""
import hashlib
import json
import re
import threading
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs


class Palsu:
    def __init__(self, port=0):
        self.rusak, self.berkas, self.log = set(), {}, []
        luar = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def jawab(self, kode, isi):
                data = json.dumps(isi).encode()
                self.send_response(kode)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "*")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_OPTIONS(self):
                self.jawab(200, {})

            def do_GET(self):
                slot = self.path.split("/")[2][-1]
                if slot in luar.rusak:
                    return self.jawab(401, {"error": {"message": "unknown api_key"}})
                self.jawab(200, {"credits": {"used_percent": 12.5}})

            def do_POST(self):
                badan = self.rfile.read(int(self.headers["Content-Length"]))
                _, _, cloud, tipe, aksi = self.path.split("/")
                slot = cloud[-1]
                if aksi == "upload":
                    pesan = BytesParser(policy=default).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + badan)
                    param, ukuran = {}, 0
                    for bagian in pesan.iter_parts():
                        nama = re.search(r'name="([^"]+)"', bagian["Content-Disposition"]).group(1)
                        if nama == "file":
                            ukuran = len(bagian.get_payload(decode=True))
                        else:
                            param[nama] = bagian.get_payload(decode=True).decode()
                else:
                    param = {k: v[0] for k, v in parse_qs(badan.decode()).items()}
                luar.log.append((slot, aksi))
                if slot in luar.rusak:
                    return self.jawab(420, {"error": {"message": "kuota habis"}})
                tanda = param.pop("signature")
                param.pop("api_key")
                if luar.tanda(slot, param) != tanda:
                    return self.jawab(401, {"error": {"message": "Invalid Signature"}})
                if aksi == "destroy":
                    ada = luar.berkas.pop((slot, param["public_id"]), None)
                    return self.jawab(200, {"result": "ok" if ada else "not found"})
                pid, versi = f"fyypass/uji{len(luar.log)}", 1700000000 + len(luar.log)
                luar.berkas[(slot, pid)] = tipe
                fmt = "jpg" if tipe == "image" else "mp4"
                url = f"res.cloudinary.com/{cloud}/{tipe}/upload/v{versi}/{pid}.{fmt}"
                self.jawab(200, {"public_id": pid, "version": versi, "signature": luar.tanda(slot, {"public_id": pid, "version": versi}),
                                 "url": "http://" + url, "secure_url": "https://" + url, "bytes": ukuran, "format": fmt, "width": 800, "height": 600})

        self.server = ThreadingHTTPServer(("0.0.0.0", port), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    @staticmethod
    def tanda(slot, param):
        teks = "&".join(f"{k}={param[k]}" for k in sorted(param))
        return hashlib.sha1((teks + "rahasia-" + slot).encode()).hexdigest()

    def env(self):
        hasil = {"CLOUDINARY_API_BASE": self.url}
        for s in "abcdefg":
            hasil |= {f"CLOUDINARY_{s.upper()}_CLOUD_NAME": f"awan-{s}", f"CLOUDINARY_{s.upper()}_API_KEY": f"kunci-{s}",
                      f"CLOUDINARY_{s.upper()}_API_SECRET": f"rahasia-{s}"}
        return hasil
