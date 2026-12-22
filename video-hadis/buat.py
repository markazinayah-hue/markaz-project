#!/usr/bin/env python3
"""Video hadis harian 9:16 Markaz Inayah: sampul, satu halaman hadis yang dibacakan, penutup.
    python3 buat.py                       hadis hari ini (dipilih Groq bila ada GROQ_API_KEY; bila tidak, bergiliran)
    python3 buat.py --ref bukhari:6021    hadis tertentu
Hasil di folder keluar/: <id>.mp4, <id>.png (sampul), <id>.json (caption untuk Publisher)."""
import argparse, datetime, json, re, subprocess, sys, tempfile
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import hadis, pilih, suara

SINI, SR, FPS = Path(__file__).parent, 48000, 30


def cari(ref):
    kol, no = ref.split(":")
    for _, _, h in hadis.semua(kol):
        if str(h["n"]) == no:
            m = hadis.petik(h)
            if not m:
                sys.exit(f"{ref}: matan tidak bisa dipisahkan dengan bersih, dilewati")
            return m, f"HR. {hadis.NAMA[kol]} no. {no.split('.')[0]}"
    sys.exit(f"{ref} tidak ada di data Maktabah Hadis")


def ucapan(t):
    """Salinan untuk dibaca saja; teks di layar tidak berubah."""
    t = re.sub(r"\s*\(([^)]*)\)", r", \1,", t)
    for a, b in (("ﷺ", "shallallahu 'alaihi wasallam"), ("—", ","), ("'", ""), (",,", ","), (",.", "."), (", ,", ",")):
        t = t.replace(a, b)
    return t


def efek(n, s1, s2, q):
    """Efek suara halus di pergantian dan tombol; tidak ada apa pun saat hadis dibacakan. Tanpa musik."""
    from scipy.signal import butter, sosfilt
    x, r = np.zeros(n, np.float32), np.random.default_rng(3)
    def pasang(y, t):
        i = int(t * SR); x[i:i + len(y)] += y[:max(0, n - i)].astype(np.float32)
    def desir():
        t = np.arange(int(.8 * SR)) / SR / .8
        y = sosfilt(butter(2, [250, 3200], "band", fs=SR, output="sos"), r.standard_normal(len(t)))
        return y * np.sin(np.pi * t ** .7) ** 2 * .16
    def letup():
        t = np.arange(int(.12 * SR)) / SR
        return np.sin(2 * np.pi * np.cumsum(320 + 3300 * np.minimum(t, .08)) / SR) * np.exp(-38 * t) * .10
    for t in (s1, s2, q - .1): pasang(desir(), t)
    for t in (s2 + .7, s2 + .82, s2 + .94, s2 + 1.15, s2 + 1.45, s2 + 1.75, q + .4): pasang(letup(), t)
    return x


def rekam(html, total, sampul, keluar):
    from playwright.sync_api import sync_playwright
    n = round(total * FPS)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
        "-vf", "scale=in_range=pc:in_color_matrix=bt601:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(keluar)], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--allow-file-access-from-files"])
        g = b.new_page(viewport={"width": 1080, "height": 1920})
        g.on("pageerror", lambda e: print("Galat halaman:", e, file=sys.stderr))
        g.goto(html.as_uri() + "?r"); g.wait_for_function("window.SIAP===true", timeout=20000)
        if g.evaluate("document.getElementById('isi').scrollHeight>1400"):
            sys.exit("Teks tidak muat di satu halaman")
        g.screenshot(path=str(sampul))
        for i in range(n):
            g.evaluate(f"new Promise(r=>{{seek({i / FPS});requestAnimationFrame(()=>r())}})")
            ff.stdin.write(g.screenshot(type="jpeg", quality=95))
        b.close()
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg gagal")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ref", default=""); a.add_argument("--tanggal", default=""); a.add_argument("--keluar", default=str(SINI / "keluar"))
    a.add_argument("--catat", action="store_true", help="tulis riwayat.json")
    a.add_argument("--judul", default=""); a.add_argument("--revisi", default="")
    a = a.parse_args()
    tgl = datetime.date.fromisoformat(a.tanggal) if a.tanggal else datetime.datetime.now(ZoneInfo("Asia/Riyadh")).date()
    lewati = set()
    for _ in range(3):                                # bila bacaannya tidak lolos, coba hadis lain
        lama = next((r for r in pilih.riwayat_baca() if r["tanggal"] == str(tgl) and r["ref"] == a.ref and r.get("ar")), None) if a.judul else None
        k, cara = (dict(lama), "perbaikan") if lama else pilih.pilih(tgl, a.ref.strip() or None, lewati)
        if a.judul:
            if "ar" not in k and not any(x["ref"] == k["ref"] for x in pilih.kolam()):
                sys.exit(k["ref"] + ": teks lama tidak tersimpan, pakai {\"ganti\": true}")
            k = {**k, "judul": a.judul}
        try:
            return susun(a, tgl, k, cara)
        except suara.Ditahan as e:
            print(k["ref"], "ditahan:", e); lewati.add(k["ref"])
            if a.ref.strip(): break
    sys.exit("Video hari ini DITAHAN: tidak ada bacaan yang lolos pemeriksaan")


def susun(a, tgl, k, cara):
    kol, no = k["ref"].split(":")
    if "ar" in k:
        m, sumber = k, f"HR. {hadis.NAMA[kol]} no. {no.split('.')[0]}"
    else:
        m, sumber = cari(k["ref"])
    print(f"{k['ref']} | {k['judul']} | cara: {cara}")
    ar = [w for w in m["ar"].split()]
    ar_kata = []                                      # tanda baca lepas menempel ke kata sebelumnya
    for w in ar:
        if ar_kata and not re.search(r"[\u0621-\u064a]", w): ar_kata[-1] += " " + w
        else: ar_kata.append(w)
    tr = ("“" + m["id"] + "”").split()
    riwayat = sumber.replace("HR.", "Hadis riwayat").split(" no.")[0]
    s1 = 2.0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        x, info, dari, cocok = suara.baca([
            {"nama": "buka", "bhs": "id", "teks": "Rasulullah shallallahu 'alaihi wasallam bersabda:", "jeda": .4},
            {"nama": "ar", "bhs": "ar", "teks": m["ar"], "tampil": ar_kata, "jeda": .55},
            {"nama": "tr", "bhs": "id", "teks": ucapan(m["id"]), "tampil": tr, "jeda": .35},
            {"nama": "src", "bhs": "id", "teks": riwayat + ".", "jeda": .5},
            {"nama": "bagi", "bhs": "id", "teks": "Bagikan faedah ini.", "jeda": .9},
            {"nama": "ikut", "bhs": "id", "teks": "Dan ikuti media sosial Markaz Inayah.", "jeda": 0}],
            tmp, SINI / "rekaman" / (k["ref"].replace(":", "-") + ".mp3"))
        i = {v["nama"]: v for v in info}
        g1 = s1 + .7                                  # narasi mulai sesudah halaman terbuka
        s2 = g1 + i["src"]["b"] + .35
        # penutup dijadwalkan dari s2, ucapannya digeser mengikuti gambar
        g2 = s2 + .45 - i["bagi"]["a"]
        q = max(s2 + 2.6, g2 + i["bagi"]["b"] + .35)
        g3 = q + .3 - i["ikut"]["a"]
        total = max(q + 3.2, g3 + i["ikut"]["b"] + .7)
        n = int(total * SR)
        s = efek(n, s1, s2, q)
        for nama, g in (("buka", g1), ("ar", g1), ("tr", g1), ("src", g1), ("bagi", g2), ("ikut", g3)):
            p = x[int(i[nama]["a"] * SR):int(i[nama]["b"] * SR)]; j = int((g + i[nama]["a"]) * SR); s[j:j + len(p)] += p[:n - j]
        s = np.clip(s, -.95, .95)
        (tmp / "s.f32").write_bytes(s.tobytes())
        data = {"judul": k["judul"], "ar": ar_kata, "tr": tr, "sumber": sumber, "s1": s1, "s2": s2, "q": q, "total": total,
                "w": {"ar": [g1 + v for v in i["ar"]["kata"]], "tr": [g1 + v for v in i["tr"]["kata"]]},
                "ikon": json.loads((SINI / "aset/ikon.json").read_text())}
        html = SINI / ".kerja.html"
        html.write_text((SINI / "templat.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
        out = Path(a.keluar); out.mkdir(parents=True, exist_ok=True)
        idv = f"hadis-{tgl}-" + re.sub(r"\W", "-", k["ref"]) + (f"-r{a.revisi}" if a.revisi else "")
        rekam(html, total, out / f"{idv}.png", tmp / "v.mp4"); html.unlink()
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp / "v.mp4"), "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", str(tmp / "s.f32"),
            "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", str(SR), "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-shortest", "-movflags", "+faststart", str(out / f"{idv}.mp4")], check=True)
    cap = (f"{k['judul']}\n\nRasulullah ﷺ bersabda:\n{m['ar']}\n\n“{m['id']}”\n({sumber})\n\n"
           "Bagikan faedah ini, dan ikuti @markazinayah.\nBaca hadis lainnya: https://markazinayah.com/maktabah-hadis/")
    hasil = {"id": idv, "tanggal": str(tgl), "ref": k["ref"], "judul": k["judul"], "ar": m["ar"], "terjemah": m["id"], "sumber": sumber,
             "caption": cap, "video": f"video/hadis/{idv}.mp4", "sampul": f"video/hadis/{idv}.png", "durasi": round(total, 1), "pembaca": dari, "pemilih": cara,
             "kecocokan_bacaan": cocok and round(cocok, 3), "siap_terbit": cocok is not None}
    (out / f"{idv}.json").write_text(json.dumps(hasil, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.catat: pilih.catat(tgl, {**k, "ar": m["ar"], "id": m["id"], "sumber": sumber})
    print(f"Selesai: {idv}.mp4, {total:.1f} detik, pembaca Arab: {dari['ar']}")


if __name__ == "__main__":
    main()
