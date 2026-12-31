#!/usr/bin/env python3
"""Pilih satu artikel terbaru yang belum pernah dibuatkan video, buat videonya, siapkan antre.json.
    python3 jalan.py antre_lama.json keluar/ [--coba]   (--coba hanya memilih, tidak merender)"""
import datetime, html, json, re, sys, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

SINI = Path(__file__).parent
RIWAYAT = SINI / "riwayat.json"
VIDEO_HADIS = SINI.parent / "video-hadis" / "riwayat.json"
# 1228 lemah, 1230 palsu, 1232 belum ditemukan sumbernya: tidak boleh jadi video.
# 1227 kisah hadis: sudah diwakili video hadis, supaya tidak dobel.
LEWATI = {1228, 1230, 1232, 1227}
API = "https://markazinayah.com/wp-json/wp/v2/posts?per_page=30&_fields=id,date,title,link,categories,content"


def rujukan(teks):
    return {(k.lower(), n) for k, n in re.findall(r"(Bukhari|Muslim)\s*,?\s*(?:no\.?\s*|:)(\d+)", teks, re.I)}


def pilih(artikel, sudah, hadis):
    pakai = set()
    for h in hadis:
        k, n = h["ref"].split(":")
        pakai.add((k, n.split(".")[0]))
    for a in artikel:
        if a["id"] in sudah or LEWATI & set(a["categories"]):
            continue
        dalil = re.findall(r'class="mi-source"[^>]*>(.*?)</p>', a["content"]["rendered"], re.S)
        if dalil and rujukan(dalil[0]) & pakai:   # hadis utamanya sudah jadi video hadis
            continue
        return a


def baca(f, kosong):
    try:
        return json.loads(Path(f).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return kosong


def main():
    lama, keluar = sys.argv[1], Path(sys.argv[2])
    sudah = baca(RIWAYAT, [])
    req = urllib.request.Request(API, headers={"User-Agent": "video-artikel"})
    artikel = json.load(urllib.request.urlopen(req, timeout=60))
    a = pilih(artikel, {x["id"] for x in sudah}, baca(VIDEO_HADIS, []))
    if not a:
        return print("Tidak ada artikel baru yang cocok.")
    judul = html.unescape(a["title"]["rendered"])
    print("Dipilih:", a["id"], judul)
    if "--coba" in sys.argv:
        return
    import buat
    info = buat.buat(a["id"], keluar)
    nama = f"artikel-{a['id']}"
    (keluar / "video.mp4").rename(keluar / f"{nama}.mp4")
    sumber = list(dict.fromkeys(x["sumber"] for x in info["adegan"] if x["sumber"]))
    caption = "\n\n".join(filter(None, [judul, "Rujukan: " + "; ".join(sumber) if sumber else "", info.get("kredit", "") and info["kredit"] + " (quran.com)", "Selengkapnya: " + a["link"]]))
    hari = str(datetime.datetime.now(ZoneInfo("Asia/Riyadh")).date())
    antre = [x for x in baca(lama, []) if x["tanggal"] >= hari and x["tanggal"] != hari]
    antre.append({"id": nama, "tanggal": hari, "judul": judul, "caption": caption,
                  "video": f"video/artikel/{nama}.mp4", "siap_terbit": True})
    (keluar / "antre.json").write_text(json.dumps(antre, ensure_ascii=False, indent=1), encoding="utf-8")
    sudah.append({"id": a["id"], "tanggal": hari, "judul": judul})
    RIWAYAT.write_text(json.dumps(sudah, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
