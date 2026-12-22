# Video hadis harian

Setiap hari pukul 05.17 (Riyadh): pilih hadis, ambil teks dan terjemah dari `maktabah-hadis-pembaca`, bacakan, buat video 9:16, kirim ke R2, lalu Publisher mengambilnya.

- **Pilihan hadis (Groq)**: secret `GROQ_API_KEY`. Groq memilih dari Bukhari dan Muslim di Maktabah, menunjuk batas matan (tanpa sanad), memberi judul, dan meninjau. Skrip mencari tunjukan itu di data; yang tampil selalu teks data, bukan tulisan AI. Bila tidak cocok atau sabdanya terpotong, ditolak. Cadangan: `kolam.json`, bergiliran.
- **Pembaca (Google)**: secret `GEMINI_API_KEY` dari Google AI Studio. Suara bawaan Charon; ganti lewat variabel `GEMINI_VOICE`. Cadangan: edge-tts.
- **Pemeriksaan bacaan**: Whisper (Groq) menyimak bacaan Arab dan membandingkannya dengan teks. Tidak cocok = dibaca ulang; tetap tidak cocok = video ditahan. Kesalahan harakat belum tentu tertangkap, jadi tetap dengarkan sesekali.
- **Rekaman ustaz**: `rekaman/bukhari-6021.mp3` selalu didahulukan.
- **Coba manual**: tab Actions > Video hadis harian > Run workflow; hasil ada di Artifacts.
- **Publisher**: tempel `publisher/VideoHadis.gs`, sambungkan `masukkanAntreanVideoHadis_`, pasang pemicu tiap jam. Secret R2 sama dengan poster-video.
