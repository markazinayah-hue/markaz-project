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


def dari_maktabah(tgl, riwayat, konteks, lewati):
    """Groq memilih dari seluruh Maktabah (Bukhari dan Muslim, kitab bertema umum) lalu menunjuk matannya."""
    pernah, calon = {r["ref"] for r in riwayat} | set(lewati), []
    for kol, boleh in hadis.KITAB.items():
        for k, _, h in hadis.semua(kol):
            ar, idn, ref = h.get("ar") or "", h.get("id") or "", f"{kol}:{h['n']}"
            if int(float(k)) in boleh and ref not in pernah and "bersabda" in idn and bersanad(ar) and len(ar.split()) <= 90 and len(idn.split()) <= 120 and utuh(idn):
                calon.append({"ref": ref, "ar": ar, "id": idn})
    random.Random(str(tgl)).shuffle(calon)
    for c in groq.pilih(calon[:12], konteks):
        m = groq.matan(c)
        if m:
            return {"ref": c["ref"], **m}
        print("Dilewati, matan tidak lolos uji:", c["ref"])


def pilih(tgl, ref=None, lewati=()):
    kolam = json.loads((SINI / "kolam.json").read_text(encoding="utf-8"))
    if ref:
        ada = [k for k in kolam if k["ref"] == ref]
        if ada:
            return ada[0], "diminta"
        if not re.fullmatch(r"(bukhari|muslim):[\d.]+", ref):
            raise SystemExit("ref harus seperti bukhari:6021")
        return {"ref": ref, "judul": "Hadis Hari Ini"}, "diminta"
    f = SINI / "riwayat.json"
    riwayat = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    bln, hr = bulan_hijriah(tgl)
    musim = "ramadan" if bln == 9 or (bln == 8 and hr >= 20) else "syawal" if bln == 10 else None
    boleh = [k for k in kolam if k.get("musim") in (None, musim) and k["ref"] not in lewati]
    # paling lama tidak dipakai lebih dulu; yang belum pernah dipakai paling depan
    pakai = {r["ref"]: i for i, r in enumerate(riwayat)}
    boleh.sort(key=lambda k: pakai.get(k["ref"], -1))
    khusus = [k for k in boleh if musim and k.get("musim") == musim and k["ref"] not in {r["ref"] for r in riwayat[-30:]}]
    if khusus:
        return khusus[0], "musim"
    if groq.ada():
        hari = "Senin Selasa Rabu Kamis Jumat Sabtu Ahad".split()[tgl.weekday()]
        try:
            k = dari_maktabah(tgl, riwayat, f"Hari {hari}. Jangan mengulang tema terakhir: " + "; ".join(r["judul"] for r in riwayat[-7:]), lewati)
            if k:
                return k, "groq"
        except Exception as e:
            print("Groq dilewati:", type(e).__name__, str(e)[:200])
    return boleh[0], "bergiliran"


def catat(tgl, k):
    f = SINI / "riwayat.json"
    r = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    r = [x for x in r if x["tanggal"] != str(tgl)] + [{"tanggal": str(tgl), "ref": k["ref"], "judul": k["judul"]}]
    f.write_text("[\n" + ",\n".join(" " + json.dumps(x, ensure_ascii=False) for x in r[-400:]) + "\n]\n", encoding="utf-8")
