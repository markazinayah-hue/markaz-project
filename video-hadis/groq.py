"""Groq: memilih hadis, menandai batas matan (tanpa sanad), meninjau, dan menyimak bacaan.
Prinsip: AI hanya MENUNJUK. Teks yang tampil selalu dipotong dari data Maktabah, tidak pernah dari jawaban AI."""
import difflib, json, os, re, time
import requests

URL = "https://api.groq.com/openai/v1/"
MODEL = os.environ.get("GROQ_MODEL") or "openai/gpt-oss-120b"
ada = lambda: bool(os.environ.get("GROQ_API_KEY"))


def kirim(jalur, **k):
    for coba in range(4):
        r = requests.post(URL + jalur, headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]}, timeout=90, **k)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(65, float(r.headers.get("retry-after") or 20) + 1))
            continue
        break
    if not r.ok:
        raise RuntimeError(f"Groq HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def tanya(perintah, isi, skema):
    j = kirim("chat/completions", json={"model": MODEL, "temperature": 0.2, "messages": [
        {"role": "system", "content": perintah}, {"role": "user", "content": isi}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "jawaban", "strict": True, "schema": {
            "type": "object", "properties": skema, "required": list(skema), "additionalProperties": False}}}})
    return json.loads(j["choices"][0]["message"]["content"])


def huruf(t):
    """[(huruf dasar, posisi di teks asli)], tanpa harakat dan tanda baca, agar pencocokan tahan beda ejaan."""
    ganti = str.maketrans("أإآٱىةؤئ", "اااايهوي")
    return [(c.translate(ganti).lower(), i) for i, c in enumerate(t) if re.match(r"[\u0621-\u063a\u0641-\u064a\u0671A-Za-z0-9]", c)]


def potong(asli, tunjuk):
    """Cari bagian yang ditunjuk AI di teks asli; kembalikan (sebelum, potongan ASLI, sesudah) atau None."""
    a, b = huruf(asli), "".join(c for c, _ in huruf(tunjuk))
    s = "".join(c for c, _ in a)
    if len(b) < 6 or s.count(b) != 1:
        return None
    i = s.index(b); awal, akhir = a[i][1], a[i + len(b) - 1][1] + 1
    while akhir < len(asli) and re.match(r"[\u0610-\u061a\u064b-\u065f\u0670)'’]", asli[akhir]):
        akhir += 1
    while akhir < len(asli) and asli[akhir] in ".?!؟":
        akhir += 1
    while awal and asli[awal - 1] in "('‘":
        awal -= 1
    return asli[:awal], asli[awal:akhir], asli[akhir:]


AR = {"type": "string"}
def pilih(calon, konteks):
    daftar = "\n".join(f"{i}. {re.sub(r'\s+', ' ', c['id'])[:600]}" for i, c in enumerate(calon))
    j = tanya("Anda membantu editor video dakwah. Pilih HANYA hadis tentang keutamaan amal, adab, akhlak, zikir, doa, atau nasihat umum; jangan hadis hukum fikih, larangan atau kewajiban ibadah, atau masalah yang diperselisihkan ulama. Pilih lima hadis terbaik, terbaik lebih dulu, untuk video 30 sampai 40 detik bagi masyarakat umum. "
              "Syarat: sabda Nabi yang utuh, tidak terlalu panjang (matan paling banyak sekitar 20 kata Arab), langsung bisa diamalkan atau direnungkan, dan maknanya tidak mudah disalahpahami tanpa penjelasan. "
              "Hindari: hukuman, perang, fitnah akhir zaman, hukum fikih rinci, perselisihan, urusan suami istri, hadis yang terpotong, dan sabda yang baru dipahami bila diketahui pertanyaan atau kisahnya.",
              f"{konteks}\n\n{daftar}", {"nomor": {"type": "array", "items": {"type": "integer"}}})
    return [calon[n] for n in dict.fromkeys(j["nomor"]) if 0 <= n < len(calon)][:5]


def matan(h):
    """Batas matan ditunjuk Groq lalu diuji skrip. Hasil {ar, id, judul} atau None."""
    j = tanya("Dari hadis berikut, salin HANYA sabda Nabi ﷺ secara utuh, tanpa sanad, tanpa 'Rasulullah bersabda', dan tanpa ucapan perawi sesudahnya. "
              "Salin persis, jangan mengubah, meringkas, atau memotong di tengah. ar = matan Arab, id = terjemah matan yang sama. "
              "judul = judul Indonesia 2 sampai 5 kata, jujur sesuai isi, tanpa umpan klik.",
              f"ARAB:\n{h['ar']}\n\nTERJEMAH:\n{h['id']}", {"ar": AR, "id": AR, "judul": AR})
    a, i = potong(h["ar"], j["ar"]), potong(h["id"], j["id"])
    if not a or not i:
        return None
    from hadis import polos, rapikan
    dep = polos(a[0])
    if not re.search(r"(النبي|رسول الله)", dep) or not re.search(r"(قال|يقول|فقال)\W*$", dep):
        return None                                   # matan harus tepat sesudah "beliau bersabda"
    if not re.search(r"bersabda[,:]?\s*[\"“'‘]?\s*$", i[0]):
        return None
    if re.search(r"\w", a[2]) or re.search(r"\w", i[2]):
        return None                                   # hadis harus berakhir di sabda itu: tanpa sambungan, dialog, atau tambahan perawi
    if re.search(r"(سئل|سأل|ساله|جاء رجل|رجلا|قالوا|قيل)", dep) or re.search(r"(?i)bertanya|ditanya|seorang (laki|lelaki|pria|wanita|perempuan)", i[0]):
        return None                                   # sabda yang menjawab pertanyaan atau peristiwa butuh konteks
    if re.search(r"(حدثنا|اخبرنا|أخبرنا|حدثني)", polos(a[1])):
        return None
    m = rapikan(a[1], i[1])
    judul = re.sub(r"[\"“”*.]", "", j["judul"]).strip()
    if not m or not 2 <= len(judul.split()) <= 6 or not 3 <= len(m["ar"].split()) <= 20 or len(m["id"].split()) > 35:
        return None
    t = tanya("Anda pemeriksa akhir yang ketat. layak = true hanya bila SEMUA benar: (1) teks Arab adalah sabda yang utuh, bukan potongan kalimat; "
              "(2) terjemah sepadan dengan teks Arabnya; (3) judul jujur sesuai isi; (4) pantas dibaca umum tanpa penjelasan tambahan; (5) maknanya sempurna berdiri sendiri: tidak bergantung pada pertanyaan, peristiwa, kalimat sebelum atau sesudahnya yang ada di hadis lengkap, dan tidak merujuk 'itu' atau 'mereka' yang tidak jelas. Bila ragu, layak = false. hukum_fikih = true bila sabda ini memuat hukum (halal, haram, makruh, wajib, sah atau batal, tata cara ibadah, larangan atau syarat ibadah) atau menyentuh masalah yang diperselisihkan ulama; hanya keutamaan, adab, akhlak, zikir, doa, dan nasihat umum yang hukum_fikih = false.",
              f"Judul: {judul}\nArab: {m['ar']}\nTerjemah: {m['id']}\nHadis lengkap: {h['ar']}", {"alasan": AR, "layak": {"type": "boolean"}, "hukum_fikih": {"type": "boolean"}})
    if not t["layak"] or t.get("hukum_fikih", True):
        print("Ditolak peninjau:", judul, "|", t["alasan"][:160])
        return None
    return {**m, "judul": judul}


def simak(berkas, bhs):
    """Transkripsi suara dengan waktu per kata: [(kata, mulai, selesai)]."""
    with open(berkas, "rb") as f:
        j = kirim("audio/transcriptions", files={"file": ("a.wav", f.read())}, data={"model": "whisper-large-v3", "language": bhs,
                  "response_format": "verbose_json", "temperature": "0", "timestamp_granularities[]": "word"})
    return [(w["word"], float(w["start"]), float(w["end"])) for w in j.get("words") or []]


def cocokkan(teks_kata, dengar):
    """Bandingkan bacaan dengan teks. Hasil: (kemiripan 0-1, kata terlemah 0-1, waktu mulai tiap kata)."""
    asal = [(c, i) for i, w in enumerate(teks_kata) for c, _ in huruf(w)]
    bunyi = []
    for w, a, b in dengar:
        hs = huruf(w)
        bunyi += [(c, a + (b - a) * n / max(1, len(hs))) for n, (c, _) in enumerate(hs)]
    A, B = "".join(c for c, _ in asal), "".join(c for c, _ in bunyi)
    if not A or not B:
        return 0.0, 0.0, []
    sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
    kena, mulai = [0] * len(teks_kata), [None] * len(teks_kata)
    for x, y, n in sm.get_matching_blocks():
        for k in range(n):
            i = asal[x + k][1]; kena[i] += 1
            if mulai[i] is None: mulai[i] = bunyi[y + k][1]
    lemah = min(k / max(1, len(huruf(w))) for k, w in zip(kena, teks_kata) if huruf(w))
    # kata tanpa waktu diisi di antara tetangganya
    t = 0.0
    for i, v in enumerate(mulai):
        if v is None or v < t:
            nanti = next((m for m in mulai[i + 1:] if m is not None and m >= t), t + .3)
            mulai[i] = v = t + (nanti - t) / 2 if i else 0.0
        t = v
    return sm.ratio(), lemah, mulai
