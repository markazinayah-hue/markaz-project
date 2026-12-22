"""Pilih hadis hari ini. Dengan GROQ_API_KEY: Groq memilih dari Maktabah Hadis dan menunjuk matannya (groq.py).
Bila tidak ada kunci, Groq gagal, atau tidak ada yang lolos uji: bergiliran dari kolam.json (sudah disaring)."""
import json, random, re
from pathlib import Path
import groq, hadis

SINI = Path(__file__).parent


def bulan_hijriah(tgl):
    try:
        from hijridate import Gregorian
        h = Gregorian(tgl.year, tgl.month, tgl.day).to_hijri()
        return h.month, h.day
    except Exception:
        return 0, 0


def bersanad(ar):
    """Hanya riwayat yang sanadnya disebut dari awal; mu'allaq (mis. di Shahih al-Bukhari) dilewati."""
    awal = " ".join(re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u0640]", "", ar).split()[:6])
    return bool(re.search("حدثن|[أا]خبرن|[أا]نب[أا]ن", awal))


def utuh(idn):
    """Saringan awal: terjemah berakhir pada kutipan sabda dan bukan jawaban atas pertanyaan."""
    return bool(re.search(r"[\"'”’»]\W*$", idn)) and not re.search(r"(?i)bertanya|ditanya", idn)


# Tema Ramadan: tambah kitab puasa, tarawih, dan Lailatul Qadar; hanya yang menyebut hal Ramadan
KITAB_RAMADAN = {"bukhari": {2, 3, 30, 31, 32, 66, 78, 80, 81, 97}, "muslim": {1, 6, 13, 14, 38, 45, 47, 48, 49, 50, 55}}
KATA_RAMADAN = re.compile(r"(?i)rama[dz]h?an|lailatul ?qadar|malam (al-)?qadar|sahur|berbuka|orang yang (ber)?puasa|rayy?an")


def musim_tanggal(tgl):
    """Ramadan diangkat sejak 20 Rajab (1448 H: sekitar awal Januari 2027) sampai akhir Ramadan."""
    bln, hr = bulan_hijriah(tgl)
    if bln in (8, 9) or (bln == 7 and hr >= 20):
        return "ramadan"
    return "syawal" if bln == 10 else None


def dari_maktabah(tgl, riwayat, konteks, lewati, ramadan=False):
    """Groq memilih dari seluruh Maktabah (Bukhari dan Muslim, kitab bertema umum) lalu menunjuk matannya."""
    pernah, calon = {r["ref"] for r in riwayat} | set(lewati), []
    for kol, boleh in (KITAB_RAMADAN if ramadan else hadis.KITAB).items():
        for k, _, h in hadis.semua(kol, boleh):
            ar, idn, ref = h.get("ar") or "", h.get("id") or "", f"{kol}:{h['n']}"
            if int(float(k)) in boleh and ref not in pernah and "bersabda" in idn and bersanad(ar) and len(ar.split()) <= 90 and len(idn.split()) <= 120 and utuh(idn) and (not ramadan or KATA_RAMADAN.search(idn)):
                calon.append({"ref": ref, "ar": ar, "id": idn})
    random.Random(str(tgl)).shuffle(calon)
    for c in groq.pilih(calon[:12], konteks):
        m = groq.matan(c)
        if m:
            return {"ref": c["ref"], **m}
        print("Dilewati, matan tidak lolos uji:", c["ref"])


def kolam():
    return json.loads((SINI / "kolam.json").read_text(encoding="utf-8"))


def riwayat_baca():
    f = SINI / "riwayat.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def pilih(tgl, ref=None, lewati=()):
    d = SINI / "ditolak.json"                  # hadis yang pernah diganti peninjau tidak dipakai lagi
    lewati = set(lewati) | set(json.loads(d.read_text(encoding="utf-8")) if d.exists() and not ref else [])
    kolam_ = kolam()
    if ref:
        ada = [k for k in kolam_ if k["ref"] == ref]
        if ada:
            return ada[0], "diminta"
        if not re.fullmatch(r"(bukhari|muslim):[\d.]+", ref):
            raise SystemExit("ref harus seperti bukhari:6021")
        return {"ref": ref, "judul": "Hadis Hari Ini"}, "diminta"
    f = SINI / "riwayat.json"
    riwayat = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    musim = musim_tanggal(tgl)
    boleh = [k for k in kolam_ if k.get("musim") in (None, musim) and k["ref"] not in lewati]
    # paling lama tidak dipakai lebih dulu; yang belum pernah dipakai paling depan
    pakai = {r["ref"]: i for i, r in enumerate(riwayat)}
    boleh.sort(key=lambda k: pakai.get(k["ref"], -1))
    khusus = [k for k in boleh if musim and k.get("musim") == musim and k["ref"] not in {r["ref"] for r in riwayat[-30:]}]
    if groq.ada():
        hari = "Senin Selasa Rabu Kamis Jumat Sabtu Ahad".split()[tgl.weekday()]
        dasar = f"Hari {hari}. Jangan mengulang tema terakhir: " + "; ".join(r["judul"] for r in riwayat[-7:])
        # musim Ramadan: cari hadis Ramadan dulu; bila habis atau tidak lolos, hadis keutamaan umum
        for ramadan in ([True, False] if musim == "ramadan" and not khusus else [False] if not khusus else []):
            try:
                tema = " Utamakan keutamaan Ramadan, puasa, sahur, berbuka, tarawih, atau Lailatul Qadar." if ramadan else ""
                k = dari_maktabah(tgl, riwayat, dasar + "." + tema, lewati, ramadan)
                if k:
                    return k, "groq"
            except Exception as e:
                print("Groq dilewati:", type(e).__name__, str(e)[:200])
    if khusus:
        return khusus[0], "musim"
    return boleh[0], "bergiliran"


def catat(tgl, k):
    f = SINI / "riwayat.json"
    r = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    r = [x for x in r if x["tanggal"] != str(tgl)] + [{"tanggal": str(tgl), **{x: k[x] for x in ("ref", "judul", "ar", "id", "sumber") if x in k}}]
    f.write_text("[\n" + ",\n".join(" " + json.dumps(x, ensure_ascii=False) for x in r[-400:]) + "\n]\n", encoding="utf-8")
