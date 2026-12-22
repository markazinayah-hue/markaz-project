#!/usr/bin/env python3
"""Jalankan permintaan di perbaikan.json lalu kosongkan berkasnya.
  {"tanggal": "2026-12-25", "judul": "Judul Baru"}  -> hadis sama, judul diganti, video dibuat ulang
  {"tanggal": "2026-12-25", "ganti": true}          -> hadis diganti dengan hadis lain"""
import datetime, json, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo

SINI = Path(__file__).parent


def baca(nama):
    f = SINI / nama
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def tulis(nama, data):
    (SINI / nama).write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")


def main(kini=None):
    kini = kini or datetime.datetime.now(ZoneInfo("Asia/Riyadh"))
    sisa, gagal = [], 0
    for p in baca("perbaikan.json"):
        tgl, judul = str(p.get("tanggal", "")), " ".join(str(p.get("judul", "")).split())
        lama = next((r for r in baca("riwayat.json") if r["tanggal"] == tgl), None)
        belum_tayang = tgl > str(kini.date()) or (tgl == str(kini.date()) and kini.hour < 15)
        if not lama or not belum_tayang or not (p.get("ganti") is True or 2 <= len(judul.split()) <= 6):
            print("Permintaan diabaikan (tanggal sudah tayang, tidak ada, atau isian salah):", p)
            continue
        perintah = [sys.executable, str(SINI / "buat.py"), "--tanggal", tgl, "--catat", "--revisi", kini.strftime("%d%H%M")]
        if p.get("ganti") is True:
            tulis("ditolak.json", sorted(set(baca("ditolak.json")) | {lama["ref"]}))
        else:
            perintah += ["--ref", lama["ref"], "--judul", judul]
        if subprocess.run(perintah).returncode:
            sisa.append(p); gagal += 1
    tulis("perbaikan.json", sisa)
    if gagal:
        print(f"{gagal} perbaikan belum berhasil, tetap tersimpan di perbaikan.json")


if __name__ == "__main__":
    main()
