#!/usr/bin/env python3
"""Gabungkan hasil baru ke antre.json (daftar video siap tayang yang dibaca Publisher).
    python3 antre.py antre_lama.json keluar/ antre.json"""
import datetime, json, sys
from pathlib import Path
from zoneinfo import ZoneInfo

lama, keluar, tujuan = map(Path, sys.argv[1:4])
try:
    daftar = {d["id"]: d for d in json.loads(lama.read_text(encoding="utf-8"))}
except (OSError, ValueError):
    daftar = {}
for f in sorted(keluar.glob("hadis-*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    if d["siap_terbit"]:                      # bacaan yang belum diperiksa tidak diteruskan
        daftar = {i: x for i, x in daftar.items() if x["tanggal"] != d["tanggal"]}   # pengganti
        daftar[d["id"]] = d
hari = str(datetime.datetime.now(ZoneInfo("Asia/Riyadh")).date())
hasil = sorted((d for d in daftar.values() if d["tanggal"] >= hari), key=lambda d: d["tanggal"])
tujuan.write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
print("Antrean:", ", ".join(d["tanggal"] for d in hasil) or "kosong")
