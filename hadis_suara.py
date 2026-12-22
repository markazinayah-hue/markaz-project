#!/usr/bin/env python3
"""Groq memilih hadis dari markazinayah.com, Google Gemini membacakannya.
Hasil mp3 + json diunggah ke R2. Kunci hanya dari environment (GitHub Secrets)."""
import base64, html, json, os, re, sys, urllib.request, wave
from datetime import datetime, timezone

def req(url, data=None, headers=None, timeout=120):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
        headers={"Content-Type": "application/json", "User-Agent": "MarkazHadisSuara/1.0", **(headers or {})})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.load(resp)

def strip(t):
    t = re.sub(r"<[^>]+>", " ", t or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()

# 1. Ambil kandidat artikel hadis dari web Markaz
posts = req("https://markazinayah.com/wp-json/wp/v2/posts?search=hadis&per_page=20&_fields=id,link,title,excerpt,content")
cands = [{"id": p["id"], "judul": strip(p["title"]["rendered"]), "link": p["link"],
          "cuplikan": strip(p["excerpt"]["rendered"])[:300]} for p in posts]
if not cands:
    sys.exit("Tidak ada kandidat hadis")

# 2. Groq memilih satu dan menyusun teks bacaan hanya dari isi artikel
isi = {p["id"]: strip(p["content"]["rendered"])[:6000] for p in posts}
prompt = ("Pilih SATU artikel hadis paling cocok dibacakan hari ini dari daftar ini. "
  "Lalu susun teks bacaan HANYA dari isi artikel terpilih: kutipan Arab hadis persis seperti di artikel, "
  "terjemahannya, dan sumbernya. Jangan mengarang hadis, jangan menambah di luar artikel. "
  "Balas JSON saja: {\"id\":..., \"judul\":..., \"teks_bacaan\":...}\n\nDAFTAR:\n"
  + json.dumps(cands, ensure_ascii=False) + "\n\nISI ARTIKEL:\n" + json.dumps(isi, ensure_ascii=False))
g = req("https://api.groq.com/openai/v1/chat/completions",
    {"model": "openai/gpt-oss-120b", "temperature": 0.2,
     "messages": [{"role": "user", "content": prompt}]},
    {"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"})
teks = g["choices"][0]["message"]["content"]
pilih = json.loads(re.search(r"\{.*\}", teks, re.S).group())
print("Terpilih:", pilih["judul"])

# 3. Google Gemini membacakan
tts = req("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent",
    {"contents": [{"parts": [{"text": "Bacakan dengan tenang dan jelas: " + pilih["teks_bacaan"]}]}],
     "generationConfig": {"responseModalities": ["AUDIO"],
       "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}}}},
    {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
pcm = base64.b64decode(tts["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
with wave.open("hadis.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
os.system("ffmpeg -y -loglevel error -i hadis.wav -codec:a libmp3lame -q:a 4 hadis.mp3")

# 4. Unggah ke R2
import boto3
s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"],
    aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
key = f"hadis-suara/{stamp}.mp3"
s3.upload_file("hadis.mp3", os.environ["R2_BUCKET"], key, ExtraArgs={"ContentType": "audio/mpeg"})
hasil = {"judul": pilih["judul"], "id": pilih["id"], "teks": pilih["teks_bacaan"],
         "mp3_key": key, "waktu_utc": stamp}
s3.put_object(Bucket=os.environ["R2_BUCKET"], Key="hadis-suara/terbaru.json",
    Body=json.dumps(hasil, ensure_ascii=False).encode(), ContentType="application/json")
print(json.dumps(hasil, ensure_ascii=False))
