#!/usr/bin/env python3
"""Buat video Reels dari satu artikel memakai laman Pembuat Video yang sudah tayang.
    python3 buat.py <id-artikel> <folder-keluar>
Video dirender peramban di server (GitHub Actions), bukan di HP. Tanpa token AI, tanpa musik."""
import base64, json, os, subprocess, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

LAMAN = "https://markazinayah.com/pembuat-video/"


def buat(nomor, keluar, tiruan=None, peramban=None):
    keluar = Path(keluar); keluar.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        opsi = dict(executable_path=peramban[0], args=peramban[1]) if peramban else dict(channel="chrome")
        b = p.chromium.launch(**opsi)
        pg = b.new_page(viewport={"width": 420, "height": 900})
        galat = []
        pg.on("pageerror", lambda e: galat.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and galat.append(m.text))
        if tiruan:
            tiruan(pg)
        pg.goto(f"{LAMAN}#artikel-{int(nomor)}", wait_until="load", timeout=120000)
        pg.wait_for_function("() => document.getElementById('vr-ckabar').textContent.startsWith('Terpilih')", timeout=120000)
        # kalimat pengantar yang menggantung ("... bersabda:") tidak ikut jadi adegan
        pg.evaluate("() => { const r = window.__reels, s = r.st; s.adegan = s.adegan.filter(a => !(a.j === 'teks' && /:\\s*$/.test(a.teks || ''))); s.mode = 'ai'; s.qari = 'husary'; s.mutu = 720; r.segar(); }")
        def klik():
            pg.evaluate("() => { document.getElementById('vr-vkabar').textContent = ''; document.getElementById('vr-buat').click(); }")
            pg.wait_for_function("() => window.__hasil || /belum|dihentikan/i.test(document.getElementById('vr-vkabar').textContent)", timeout=1500000, polling=2000)

        klik()
        # ayat dibaca qari; bila rekamannya tidak bisa diunduh, ayat tampil saja (tidak dibacakan suara mesin)
        if pg.evaluate("() => !window.__hasil && document.getElementById('vr-vkabar').textContent.startsWith('Bacaan ayat')"):
            pg.evaluate("() => { const r = window.__reels; r.st.qari = 'tanpa'; r.segar(); }")
            klik()
        if not pg.evaluate("() => !!window.__hasil"):
            sys.exit("Gagal: " + pg.evaluate("() => document.getElementById('vr-vkabar').textContent") + " | " + " ; ".join(galat[-5:]))
        data = pg.evaluate("""() => new Promise(y => { const r = new FileReader(); r.onload = () => y(r.result.split(',')[1]); r.readAsDataURL(window.__hasil); })""")
        info = pg.evaluate("""() => { const s = window.__reels.S(), st = window.__reels.st; return {
            total: s.total, adegan: s.adegan.map((a, i) => ({ mulai: s.mulai[i], jenis: a.j, teks: a.teks || '', ar: a.ar || '', sumber: a.src || '' })),
            suara: st.tokoh, qari: st.qari, kredit: s.kreditQ || '', mode: st.mode, kabar: document.getElementById('vr-vkabar').textContent }; }""")
        (keluar / "mentah.mp4").write_bytes(base64.b64decode(data))
        (keluar / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
        b.close()
    # seragamkan ke H.264 + AAC supaya diterima semua kanal
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(keluar / "mentah.mp4"), "-c:v", "libx264", "-preset", "medium", "-crf", "23",
                    "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(keluar / "video.mp4")], check=True)
    (keluar / "mentah.mp4").unlink()
    return info


if __name__ == "__main__":
    print(json.dumps(buat(sys.argv[1], sys.argv[2]), ensure_ascii=False)[:600])
