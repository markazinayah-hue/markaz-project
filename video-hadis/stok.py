#!/usr/bin/env python3
"""Stok video hadis: tiap hari membuat sampai 2 video untuk tanggal tayang kosong berikutnya.
Berhenti bila stok mencapai 20, mulai lagi bila stok tinggal 5. Video yang gagal dibuang (tidak diunggah)."""
import datetime, json, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo

SINI = Path(__file__).parent
PENUH, ISI_LAGI, PER_HARI = 20, 5, 2


def baca(nama, bawaan):
    f = SINI / nama
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else bawaan


def terpakai():
    return {datetime.date.fromisoformat(r["tanggal"]) for r in baca("riwayat.json", [])}


def main(ref="", kini=None):
    kini = kini or datetime.datetime.now(ZoneInfo("Asia/Riyadh"))
    hari = kini.date()
    stok = lambda: sum(t > hari for t in terpakai())
    isi = baca("stok.json", {"isi": True})["isi"]
    if stok() >= PENUH:
        isi = False
    elif stok() <= ISI_LAGI:
        isi = True
    jadi, jumlah = 0, 1 if ref else (PER_HARI if isi else 0)
    for _ in range(jumlah):
        if not ref and stok() >= PENUH:
            break
        # hari ini hanya diisi bila masih sebelum jam tayang (16.00)
        t = hari if kini.hour < 15 else hari + datetime.timedelta(1)
        while t in terpakai():
            t += datetime.timedelta(1)
        perintah = [sys.executable, str(SINI / "buat.py"), "--tanggal", str(t), "--catat"] + (["--ref", ref] if ref else [])
        if subprocess.run(perintah).returncode == 0:
            jadi += 1
        else:
            print("Gagal untuk", t, "- dicoba dengan video berikutnya")
    if stok() >= PENUH:
        isi = False
    (SINI / "stok.json").write_text(json.dumps({"isi": isi, "stok": stok()}) + "\n", encoding="utf-8")
    print(f"Dibuat {jadi} video. Stok: {stok()} hari ke depan. {'Masih mengisi.' if isi else 'Penuh, menunggu tinggal ' + str(ISI_LAGI) + '.'}")
    if jumlah and not jadi:
        sys.exit("Tidak ada video yang lolos hari ini")


if __name__ == "__main__":
    main(sys.argv[1].strip() if len(sys.argv) > 1 else "")
