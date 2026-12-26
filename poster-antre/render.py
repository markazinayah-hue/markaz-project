#!/usr/bin/env python3
"""Ubah poster di R2 (daftar antre.json) menjadi video diam tanpa suara.

Sumber  : media/<id>.jpg|png  (poster yang sudah ada di R2)
Hasil   : video/poster/<id>.mp4  (1080x1920, 15 detik, trek audio sunyi)
Aman diulang: hasil yang sudah ada dilewati. Perlu env R2_BUCKET, R2_ENDPOINT
dan kredensial AWS_* (dari GitHub Secrets).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import poster_video  # noqa: E402

POLA = re.compile(r"media/([0-9a-f-]{36})\.(jpg|jpeg|png)")


def aws(*args, check=True):
    cmd = ["aws"] + list(args) + ["--endpoint-url", os.environ["R2_ENDPOINT"]]
    return subprocess.run(cmd, check=check, capture_output=True)


def main():
    os.environ["POSTER_VIDEO_ALLOW_LOCAL"] = "1"
    bucket = os.environ["R2_BUCKET"]
    with open(os.path.join(HERE, "antre.json"), encoding="utf-8") as fh:
        daftar = json.load(fh)
    jadi = lewat = gagal = 0
    for key in daftar:
        cocok = POLA.fullmatch(str(key))
        if not cocok:
            print("ditolak (bukan poster):", key)
            gagal += 1
            continue
        ident, ext = cocok.groups()
        hasil = "video/poster/%s.mp4" % ident
        if aws("s3api", "head-object", "--bucket", bucket, "--key", hasil,
               check=False).returncode == 0:
            lewat += 1
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:
                asal = os.path.join(tmp, "poster." + ext)
                video = os.path.join(tmp, "video.mp4")
                aws("s3", "cp", "s3://%s/%s" % (bucket, key), asal)
                poster_video.render({"id": ident, "images": [asal]}, video)
                aws("s3", "cp", video, "s3://%s/%s" % (bucket, hasil),
                    "--content-type", "video/mp4")
            jadi += 1
            print("jadi:", hasil)
        except Exception as exc:  # satu poster gagal tidak menghentikan lainnya
            gagal += 1
            print("GAGAL:", key, type(exc).__name__)
    print("RINGKASAN total=%d jadi=%d sudah_ada=%d gagal=%d"
          % (len(daftar), jadi, lewat, gagal))
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
