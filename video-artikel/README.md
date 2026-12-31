# Video artikel otomatis

Setiap hari pukul 06.00 (Riyadh): pilih satu artikel terbaru di markazinayah.com, buat video 9:16 dengan mesin laman /pembuat-video/ di peramban server, kirim ke R2 (`video/artikel/antre.json`), lalu Publisher 2 memasukkannya ke Jadwal pukul 19.00.

- Dilewati: kisah lemah, palsu, belum ditemukan sumbernya, kisah hadis, dan artikel yang hadisnya sudah jadi video hadis.
- TikTok tidak ikut (khusus video hadis).
- Jeda cek menyala: baris ditulis DITAHAN. Tonton lewat tautan di kolom hasil, lalu jalankan `videoArtikelSetujui` (atau ubah status jadi MENUNGGU) sebelum 19.00.
- Publisher: `publisher/ArtikelVideo.gs`, jalankan `videoArtikelPasang` sekali.
