#!/usr/bin/env python3
"""Poster jadi video diam tanpa musik untuk TikTok (Markaz Inayah).

Pakai:
    python3 poster_video.py job.json video.mp4

job.json:
    {"id": "JOB-123", "images": ["https://..."], "audio": "https://...",
     "duration": 15}

- audio opsional dan secara bawaan TIDAK diisi: trek audio SUNYI (anullsrc),
  tanpa musik atau suara apa pun. Aturan mutlak: tanpa musik.
- duration opsional: bawaan 15 detik untuk 1 gambar, minimum 15 detik
  (nilai di bawah 15 dinaikkan ke 15). Lebih dari 1 gambar (maksimal 10)
  tampil bergantian dengan peralihan fade 0,5 detik, total 15-30 detik.
- Keluaran 1080x1920, 30 fps, H.264 yuv420p, +faststart, AAC 44,1 kHz.
- Latar: poster yang sama memenuhi 1080x1920, Gaussian blur 40, digelapkan
  0,45. Depan: poster utuh di tengah tanpa memotong teks, muat 1080x1920.

Keamanan unduhan: hanya https dari drive.google.com,
drive.usercontent.google.com, docs.google.com, *.googleusercontent.com,
dan *.r2.dev, termasuk sesudah pengalihan (redirect). Maksimal 20 MB per
berkas, timeout 60 detik.

Uji lokal saja: path berkas lokal / file:// hanya diterima bila environment
POSTER_VIDEO_ALLOW_LOCAL=1. Bawaan mati, agar produksi tetap ketat.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

from PIL import Image, ImageEnhance, ImageFilter

WIDTH, HEIGHT, FPS = 1080, 1920, 30
MIN_DURATION = 15.0
MAX_DURATION = 30.0
FADE = 0.5
MAX_IMAGES = 10
MAX_BYTES = 20 * 1024 * 1024
TIMEOUT = 60

ALLOWED_HOSTS = {"drive.google.com", "drive.usercontent.google.com",
                 "docs.google.com"}
ALLOWED_SUFFIXES = (".googleusercontent.com", ".r2.dev")


def host_allowed(host):
    host = (host or "").lower()
    return host in ALLOWED_HOSTS or host.endswith(ALLOWED_SUFFIXES)


class CheckedRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Tolak pengalihan ke host di luar daftar izin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme != "https" or not host_allowed(parsed.hostname):
            raise ValueError("Pengalihan ke host tidak diizinkan: %s" % newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def allow_local():
    return os.environ.get("POSTER_VIDEO_ALLOW_LOCAL") == "1"


def fetch(source, dest):
    """Unduh/salin satu berkas sumber ke dest dengan pemeriksaan keamanan."""
    parsed = urllib.parse.urlparse(source)
    if parsed.scheme in ("", "file"):
        if not allow_local():
            raise ValueError(
                "Berkas lokal hanya untuk uji (POSTER_VIDEO_ALLOW_LOCAL=1): %s"
                % source)
        path = urllib.parse.unquote(parsed.path) if parsed.scheme == "file" \
            else source
        with open(path, "rb") as fh:
            data = fh.read(MAX_BYTES + 1)
    elif parsed.scheme == "https":
        if not host_allowed(parsed.hostname):
            raise ValueError("Host tidak diizinkan: %s" % parsed.hostname)
        opener = urllib.request.build_opener(CheckedRedirectHandler)
        req = urllib.request.Request(
            source, headers={"User-Agent": "poster-video-markaz/1.0"})
        with opener.open(req, timeout=TIMEOUT) as resp:
            final = urllib.parse.urlparse(resp.geturl())
            if final.scheme != "https" or not host_allowed(final.hostname):
                raise ValueError("URL akhir tidak diizinkan: %s" % resp.geturl())
            data = resp.read(MAX_BYTES + 1)
    else:
        raise ValueError("Skema URL tidak diizinkan: %s" % source)
    if len(data) > MAX_BYTES:
        raise ValueError("Berkas melebihi 20 MB: %s" % source)
    if not data:
        raise ValueError("Berkas kosong: %s" % source)
    with open(dest, "wb") as fh:
        fh.write(data)


def compose_frame(image_path, out_path):
    """Satu frame 1080x1920: latar blur gelap + poster utuh di tengah."""
    with Image.open(image_path) as raw:
        img = raw.convert("RGB")

    # Latar: poster memenuhi layar (crop tengah), blur 40, gelap 0,45.
    scale = max(WIDTH / img.width, HEIGHT / img.height)
    bg = img.resize((round(img.width * scale), round(img.height * scale)),
                    Image.LANCZOS)
    left = (bg.width - WIDTH) // 2
    top = (bg.height - HEIGHT) // 2
    bg = bg.crop((left, top, left + WIDTH, top + HEIGHT))
    bg = bg.filter(ImageFilter.GaussianBlur(40))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)

    # Depan: poster utuh, diskalakan muat layar, tanpa memotong teks.
    fg = img.copy()
    fg.thumbnail((WIDTH, HEIGHT), Image.LANCZOS)
    bg.paste(fg, ((WIDTH - fg.width) // 2, (HEIGHT - fg.height) // 2))
    bg.save(out_path, "PNG")


def plan_duration(job, count):
    """Total durasi detik: minimum 15, multi gambar maksimum 30."""
    requested = job.get("duration")
    if requested is not None:
        total = float(requested)
    elif count == 1:
        total = MIN_DURATION
    else:
        # Sekitar 5 detik per gambar, dibatasi 15-30 detik.
        total = min(MAX_DURATION, max(MIN_DURATION, 5.0 * count))
    total = max(MIN_DURATION, total)
    if count > 1:
        total = min(MAX_DURATION, total)
    return total


def render(job, out_path):
    job_id = str(job.get("id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", job_id):
        raise ValueError("id tidak valid: %r" % job_id)
    images = job.get("images") or []
    if not images:
        raise ValueError("images tidak boleh kosong")
    if len(images) > MAX_IMAGES:
        raise ValueError("images maksimal %d" % MAX_IMAGES)
    audio_source = job.get("audio") or None
    total = plan_duration(job, len(images))

    with tempfile.TemporaryDirectory(prefix="poster-video-") as tmp:
        frames = []
        for i, src in enumerate(images):
            raw_path = os.path.join(tmp, "src-%d" % i)
            fetch(str(src), raw_path)
            frame_path = os.path.join(tmp, "frame-%d.png" % i)
            compose_frame(raw_path, frame_path)
            frames.append(frame_path)

        audio_path = None
        if audio_source:
            audio_path = os.path.join(tmp, "audio-src")
            fetch(str(audio_source), audio_path)

        cmd = ["ffmpeg", "-y", "-v", "error"]
        if len(frames) == 1:
            cmd += ["-loop", "1", "-t", "%.3f" % total, "-i", frames[0]]
            video_filter = "[0:v]fps=%d,format=yuv420p[v]" % FPS
        else:
            # Tiap gambar tampil (total + fade*(n-1))/n detik, xfade 0,5 detik.
            seg = (total + FADE * (len(frames) - 1)) / len(frames)
            for frame in frames:
                cmd += ["-loop", "1", "-t", "%.3f" % seg, "-i", frame]
            parts, prev = [], "0:v"
            for i in range(1, len(frames)):
                offset = i * (seg - FADE)
                label = "x%d" % i
                parts.append(
                    "[%s][%d:v]xfade=transition=fade:duration=%.3f:"
                    "offset=%.3f[%s]" % (prev, i, FADE, offset, label))
                prev = label
            parts.append("[%s]fps=%d,format=yuv420p[v]" % (prev, FPS))
            video_filter = ";".join(parts)

        audio_index = len(frames)
        if audio_path:
            cmd += ["-i", audio_path]
            audio_filter = (
                "[%d:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,"
                "afade=t=in:st=0:d=0.5,afade=t=out:st=%.3f:d=1,"
                "aresample=44100[a]"
                % (audio_index, total, max(0.0, total - 1.0)))
        else:
            # Trek SUNYI: tanpa musik, tanpa suara apa pun.
            cmd += ["-f", "lavfi", "-t", "%.3f" % total,
                    "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
            audio_filter = "[%d:a]aresample=44100[a]" % audio_index

        cmd += [
            "-filter_complex", video_filter + ";" + audio_filter,
            "-map", "[v]", "-map", "[a]",
            "-t", "%.3f" % total,
            "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-crf", "18", "-preset", "medium",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            out_path,
        ]
        subprocess.run(cmd, check=True)

    return {
        "id": job_id,
        "jumlah_gambar": len(images),
        "durasi": round(total, 3),
        "lebar": WIDTH,
        "tinggi": HEIGHT,
        "suara": "berkas" if audio_source else "sunyi",
    }


def main(argv):
    if len(argv) != 3:
        print("Pakai: python3 poster_video.py job.json video.mp4",
              file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        job = json.load(fh)
    result = render(job, argv[2])
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
