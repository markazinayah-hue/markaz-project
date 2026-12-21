# Poster Jadi Video Diam Tanpa Musik (TikTok) — Markaz Inayah

Foto yang dikirim ke TikTok lewat API ditempeli musik rekomendasi otomatis,
dan mematikan `auto_add_music` membuat foto tidak terbit. Karena itu poster
terjadwal untuk TikTok diubah dulu menjadi **video diam minimal 15 detik
tanpa musik**, dan TikTok hanya menerima video, tidak pernah foto.
Video yang diupload manual tidak dijadwalkan lewat jalur ini.

## Alur

1. **Publisher** (Google Apps Script) memicu render: `repository_dispatch`
   event_type `poster-video` dengan `client_payload {id, images:[URL poster]}`.
2. **GitHub Actions** menjalankan `poster_video.py`: poster jadi video
   1080×1920, 30 fps, H.264, trek audio **sunyi** (tanpa musik), minimal
   15 detik. Latar poster yang sama diburamkan dan digelapkan, poster utuh
   di tengah tanpa memotong teks.
3. Hasil disimpan di **Cloudflare R2**: `video/poster/<id>.json` lebih dulu,
   lalu `video/poster/<id>.mp4` terakhir sebagai tanda selesai.
4. **Publisher** menunggu URL publik `video/poster/<id>.mp4` sampai ada,
   batas 30 menit.
5. Video dikirim ke TikTok sebagai video lewat **Zernio**, caption dan jadwal
   sama seperti sebelumnya. Kanal lain tidak diubah.

## Aturan mutlak

- Tanpa musik apa pun; trek audio bawaan sunyi.
- Foto tidak pernah dikirim ke TikTok. Ada pengaman di sisi publisher.
- Render gagal atau video belum jadi dalam 30 menit: TikTok **ditahan**,
  tidak dikirim sebagai foto.
- Respons HTTP 207 dari API pihak ketiga dicatat **GAGAL** beserta pesan
  galatnya, bukan terkirim.
- Status "terkirim/diterima" dari perantara bukan bukti tayang; verifikasi
  di profil publik beserta label suaranya.
- Template video baru menyusul; untuk sekarang poster tampil utuh di atas
  latar buramnya sendiri.

## Persiapan

1. Repo GitHub ini (boleh privat) dengan GitHub Actions aktif.
2. Bucket Cloudflare R2 + token API R2 (Object Read & Write), dan URL publik
   bucket (domain `r2.dev`) supaya video bisa diambil API TikTok.
3. GitHub Secrets di repo: `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
   `R2_ENDPOINT`, `R2_ACCOUNT_ID`, `R2_BUCKET`. Nilai secret jangan pernah
   ditampilkan di log/chat.
4. Token GitHub untuk memicu `repository_dispatch` dari publisher, disimpan
   di Script Properties publisher (`GITHUB_TOKEN`, `GITHUB_REPO`,
   `R2_PUBLIC_BASE_URL`), jangan di kode/chat. Cuplikan siap tempel ada di
   `publisher/VideoOtomatis.gs`.

Tidak ada yang wajib diunduh ke komputer sendiri: render berjalan di GitHub
Actions (FFmpeg + Python + Pillow dipasang di dalam workflow), tanpa After
Effects atau alat berbayar.

## Uji

- Uji satu poster lewat `workflow_dispatch` (input `job` berisi JSON),
  periksa video di R2: 1080×1920, minimal 15 detik, trek audio sunyi.
- Uji satu kiriman TikTok, verifikasi tayang di profil beserta label
  suaranya, bukan hanya status antrean.
- Uji lokal: `POSTER_VIDEO_ALLOW_LOCAL=1 python3 poster_video.py job.json video.mp4`
  (path berkas lokal hanya diterima dengan env itu; produksi hanya https
  dari host Google/R2 yang diizinkan).
