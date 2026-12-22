"""Pembaca hadis. Urutan:
1. rekaman/<koleksi>-<nomor>.mp3 bila ada (rekaman ustaz, dipakai apa adanya)
2. Google Gemini TTS (GEMINI_API_KEY)
3. edge-tts (Hamed/Ardi) bila Google gagal
Bacaan Arab disimak ulang oleh Whisper di Groq dan dibandingkan dengan teks. Bila tidak cocok dibaca ulang;
bila tetap tidak cocok, video hari itu ditahan."""
import asyncio, base64, hashlib, os, re, subprocess, time
from pathlib import Path
import numpy as np
import requests
import groq

SR, JEDA, SINI = 48000, 0.35, Path(__file__).parent
EDGE = {"ar": "ar-SA-HamedNeural", "id": "id-ID-ArdiNeural"}
MODEL = os.environ.get("GEMINI_TTS_MODEL") or "gemini-3.8-flash-tts"
PEMBACA = os.environ.get("GEMINI_VOICE") or "Charon"
GAYA = {"ar": "calm, dignified male reciter; clear Modern Standard Arabic with every vowel mark pronounced exactly as written; measured pace; no melody",
        "id": "calm, warm and dignified Indonesian narrator; natural, measured pace"}
MIRIP, KATA = 0.95, 0.81     # ambang kecocokan seluruh teks dan kata terlemah


class Ditahan(Exception):
    pass


def pcm(berkas):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(berkas), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       check=True, capture_output=True).stdout
    x = np.frombuffer(r, dtype=np.float32)
    keras = np.flatnonzero(np.abs(x) > 0.006)
    if not len(keras):
        raise RuntimeError("suara kosong")
    return x[max(0, keras[0] - int(.03 * SR)):keras[-1] + int(.08 * SR)].copy()


def simpan(x, f):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-ar", "16000" if f.suffix == ".wav" else str(SR), str(f)],
                   input=x.astype(np.float32).tobytes(), check=True)


def bagi(kata, lama):
    b = [len(re.sub(r"[\u064b-\u065f\u0670\W]", "", w)) + 1.2 + (2.5 if w[-1] in "،,.؛;:" else 0) for w in kata]
    return [float(v) for v in np.concatenate([[0], np.cumsum(b)[:-1]]) / sum(b) * lama]


def google(teks, bhs, f):
    for coba in range(3):
        r = requests.post("https://generativelanguage.googleapis.com/v1beta/interactions", timeout=120,
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json={"model": MODEL, "input": [{"type": "user_input", "content": [{"type": "text", "text": teks,
                  "annotations": [{"type": "speech_metadata", "style": GAYA[bhs]}]}]}],
                  "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": PEMBACA}]}})
        if r.ok:
            a = [c for s in r.json().get("steps", []) if s.get("type") == "model_output" for c in s.get("content", []) if c.get("type") == "audio"]
            if a:
                f.write_bytes(base64.b64decode(a[-1]["data"]))
                return
        if r.status_code in (400, 401, 403, 404):
            break
        time.sleep(20 * (coba + 1))
    raise RuntimeError(f"Google TTS HTTP {r.status_code}: {r.text[:200]}")


def edge(teks, bhs, f):
    import edge_tts
    asyncio.run(edge_tts.Communicate(teks, EDGE[bhs], rate="-5%", pitch="-4Hz").save(str(f)))


MESIN = {"google": google, "edge-tts": edge}


def ucap(p, mesin, tmp, rekaman):
    """-> (suara, waktu kata, sumber, kemiripan)"""
    kata = p.get("tampil", [])
    if p["nama"] == "ar" and rekaman.exists():
        x = pcm(rekaman); w = bagi(kata, len(x) / SR)
        if groq.ada():
            simpan(x, tmp / "r.wav"); m, _, wk = groq.cocokkan(kata, groq.simak(tmp / "r.wav", "ar")); w = wk if m > .8 else w
        return x, w, "rekaman", 1.0
    if not kata:                                      # kalimat tetap: dibuat sekali lalu disimpan di repo
        c = SINI / "suara_tetap" / (hashlib.sha1(f"{mesin}|{PEMBACA}|{p['teks']}".encode()).hexdigest()[:12] + ".mp3")
        if not c.exists():
            c.parent.mkdir(exist_ok=True); MESIN[mesin](p["teks"], p["bhs"], tmp / "s.bin"); simpan(pcm(tmp / "s.bin"), c)
        return pcm(c), [], mesin, None
    for coba in range(3):
        MESIN[mesin](p["teks"], p["bhs"], tmp / "s.bin")
        x = pcm(tmp / "s.bin")
        if not groq.ada():
            return x, bagi(kata, len(x) / SR), mesin, None
        simpan(x, tmp / "s.wav")
        m, lemah, w = groq.cocokkan(kata, groq.simak(tmp / "s.wav", p["bhs"]))
        print(f"  {p['nama']} oleh {mesin}: cocok {m:.0%}, kata terlemah {lemah:.0%}")
        if p["bhs"] != "ar":
            return x, (w if m > .8 else bagi(kata, len(x) / SR)), mesin, m
        if m >= MIRIP and lemah >= KATA:
            return x, w, mesin, m
    raise RuntimeError(f"bacaan Arab {mesin} tidak cocok dengan teks setelah 3 kali")


def baca(bagian, tmp, rekaman):
    """Satu video memakai satu mesin suara. -> (gelombang, info, sumber per bagian, kemiripan Arab)"""
    galat = []
    for mesin in (["google"] if os.environ.get("GEMINI_API_KEY") else []) + ["edge-tts"]:
        try:
            hasil = [ucap(p, mesin, tmp, rekaman) for p in bagian]
            break
        except Exception as e:
            galat.append(f"{mesin}: {type(e).__name__}: {str(e)[:200]}"); print("Gagal,", galat[-1])
    else:
        raise Ditahan("tidak ada bacaan yang lolos pemeriksaan")
    potongan, info, dari, t, cocok = [], [], {}, 0.0, None
    for p, (x, w, sumber, m) in zip(bagian, hasil):
        x = np.clip(x * min(6.0, 0.085 / max(1e-4, float(np.sqrt(np.mean(x ** 2))))), -.89, .89)
        lama, jeda = len(x) / SR, p.get("jeda", JEDA)
        info.append({"nama": p["nama"], "a": t, "b": t + lama, "kata": [t + v for v in w]})
        dari[p["nama"]] = sumber
        if p["nama"] == "ar": cocok = m
        potongan += [x, np.zeros(int(jeda * SR), np.float32)]; t += lama + jeda
    return np.concatenate(potongan), info, dari, cocok
