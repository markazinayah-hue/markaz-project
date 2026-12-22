"""Ambil matan hadis Nabi dari data Maktabah Hadis (repo maktabah-hadis-pembaca).
Teks Arab dan terjemah SELALU disalin apa adanya dari data; skrip hanya memotong sanad."""
import json, os, re, sys, time, urllib.request
from pathlib import Path

ASAL = os.environ.get("DATA_HADIS", "https://raw.githubusercontent.com/markazinayah-hue/maktabah-hadis-pembaca/main/data")
NAMA = {"bukhari": "al-Bukhari", "muslim": "Muslim"}
# Kitab yang temanya aman dibaca lepas dari konteks (fikih rinci, perang, dan hukuman tidak dipakai)
KITAB = {"bukhari": {2, 3, 66, 78, 80, 81, 97},
         "muslim": {1, 38, 45, 47, 48, 49, 50, 55}}


def muat(jalur):
    if not ASAL.startswith("http"):
        return json.loads((Path(ASAL) / jalur).read_text(encoding="utf-8"))
    for coba in range(3):
        try:
            with urllib.request.urlopen(f"{ASAL}/{jalur}", timeout=60) as r:
                return json.load(r)
        except Exception:
            if coba == 2:
                raise
            time.sleep(3)


def polos(t):
    return re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u0640]", "", t)


def kutip(t):
    """Isi kutipan bila teks memuat tepat satu kutipan utuh; selain itu None."""
    t = re.sub(r"[“”«»]", '"', t)
    p = t.split('"')
    return (p[0], p[1].strip(), p[2]) if len(p) == 3 else None


def petik(h):
    """Satu entri data -> {ar, id} matan sabda Nabi, atau None bila tidak bersih."""
    a, i = kutip(h.get("ar") or ""), kutip(h.get("id") or "")
    if not a or not i:
        return None
    if len(re.findall(r"\w+", a[2])) or len(re.findall(r"\w+", i[2])):
        return None  # ada tambahan sesudah matan
    if not re.search(r"(النبي|رسول الله).{0,60}$", polos(a[0]).replace("\n", " ")):
        return None
    if not re.search(r"(Rasulullah|Nabi|beliau)[^.\"]{0,60}bersabda[,:]?\s*$", i[0]):
        return None
    return rapikan(a[1], i[1])


def rapikan(ar, idn):
    ar = re.sub(r"\s+([،.؟!:؛])", r"\1", re.sub(r"\s+", " ", ar)).strip(" .،")
    idn = re.sub(r"\s*\[\^?\d+\]|[¹²³⁴-⁹⁰]+|<[^>]+>", "", re.sub(r"\s+", " ", idn)).strip()
    if re.search(r"[\[\]<>{}*]|\.\.\.|…", ar + idn):
        return None
    return {"ar": ar, "id": idn}


def semua(koleksi, kitab=None):
    d = muat("daftar.json")[koleksi]
    judul = {str(x[0]): x[2] for x in d}
    g = 0
    while True:
        try:
            isi = muat(f"{koleksi}/g{g}.json")
        except Exception:
            break
        for k, daftar in isi.items():
            if kitab and int(float(k)) not in kitab:
                continue
            for h in daftar:
                yield k, judul.get(k, ""), h
        g += 1


if __name__ == "__main__":
    for kol in KITAB:
        for k, jd, h in semua(kol):
            if int(float(k)) not in KITAB[kol]:
                continue
            m = petik(h)
            if m and 3 <= len(m["ar"].split()) <= 26 and len(m["id"].split()) <= 42:
                print(f"{kol}:{h['n']}\t{jd}\t{m['ar']}\t{m['id']}")
