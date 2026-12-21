/**
 * VideoOtomatis.gs — cuplikan Apps Script siap tempel untuk publisher
 * Markaz Inayah: poster -> video diam tanpa musik lewat GitHub Actions,
 * hasil di Cloudflare R2, lalu dikirim ke TikTok sebagai VIDEO lewat Zernio.
 *
 * ATURAN MUTLAK
 * - Tanpa musik apa pun. Foto TIDAK PERNAH dikirim ke TikTok, karena TikTok
 *   menempelkan musik rekomendasi otomatis ke postingan foto lewat API,
 *   dan mematikan auto_add_music membuat foto tidak terbit.
 * - Durasi video minimal 15 detik (diatur di poster_video.py).
 * - Render gagal / video belum jadi dalam 30 menit: TikTok DITAHAN,
 *   tidak dikirim sebagai foto.
 * - Respons HTTP 207 dari API pihak ketiga dicatat GAGAL beserta pesan
 *   galatnya, bukan terkirim.
 * - Video yang diupload manual tidak dijadwalkan lewat jalur ini;
 *   jalur ini hanya untuk jadwal otomatis.
 *
 * SCRIPT PROPERTIES yang harus diisi (Project Settings > Script Properties),
 * jangan hardcode secret di kode/chat:
 *   GITHUB_TOKEN          token GitHub untuk repository_dispatch
 *   GITHUB_REPO           "pemilik/nama-repo" repo poster-video ini
 *   R2_PUBLIC_BASE_URL    URL publik bucket, mis. https://pub-xxxx.r2.dev
 *
 * BAGIAN YANG HARUS DISESUAIKAN dengan kode publisher yang ada
 * (kode publisher tidak ada di repo ini, jadi nama-nama di bawah ini contoh):
 *   1. kirimKeZernio_()          -> ganti dengan fungsi kirim Zernio yang ada
 *   2. catatHasilAntrean_()      -> ganti dengan pencatat status antrean yang ada
 *   3. Titik panggilnya          -> di worker, khusus kanal TikTok yang
 *      medianya foto/poster: panggil kirimPosterKeTikTokSebagaiVideo_()
 *      menggantikan pengiriman foto. Kanal lain tidak diubah.
 */

var VIDEO_TIKTOK_MIN_DETIK = 15;
var VIDEO_TIKTOK_TUNGGU_MAKS_MS = 30 * 60 * 1000; // 30 menit
var VIDEO_TIKTOK_CEK_INTERVAL_MS = 20 * 1000;    // cek tiap 20 detik

/** Pengaman: media foto tidak pernah terkirim ke target TikTok. */
function pastikanBukanFotoUntukTikTok_(kanal, mediaUrl) {
  if (String(kanal).toUpperCase() !== 'TIKTOK') return;
  var url = String(mediaUrl || '').toLowerCase().split('?')[0];
  if (/\.(jpg|jpeg|png|webp|gif)$/.test(url)) {
    throw new Error('DITAHAN: media foto tidak boleh dikirim ke TikTok: ' + mediaUrl);
  }
}

/**
 * Picu render di GitHub Actions (repository_dispatch event_type poster-video).
 * jobId hanya [A-Za-z0-9_-]{1,80}; imageUrls URL poster (https, host yang
 * diizinkan poster_video.py). Audio TIDAK diisi: video sunyi tanpa musik.
 */
function picuRenderPosterVideo_(jobId, imageUrls) {
  if (!/^[A-Za-z0-9_-]{1,80}$/.test(jobId)) {
    throw new Error('jobId tidak valid: ' + jobId);
  }
  if (!imageUrls || !imageUrls.length) {
    throw new Error('imageUrls tidak boleh kosong');
  }
  var props = PropertiesService.getScriptProperties();
  var token = props.getProperty('GITHUB_TOKEN');
  var repo = props.getProperty('GITHUB_REPO');
  if (!token || !repo) {
    throw new Error('Script Properties GITHUB_TOKEN / GITHUB_REPO belum diisi');
  }
  var resp = UrlFetchApp.fetch(
    'https://api.github.com/repos/' + repo + '/dispatches', {
      method: 'post',
      contentType: 'application/json',
      headers: {
        Authorization: 'Bearer ' + token,
        Accept: 'application/vnd.github+json'
      },
      payload: JSON.stringify({
        event_type: 'poster-video',
        client_payload: {
          id: jobId,
          images: imageUrls,
          duration: VIDEO_TIKTOK_MIN_DETIK
          // audio sengaja tidak diisi -> trek sunyi, tanpa musik
        }
      }),
      muteHttpExceptions: true
    });
  var code = resp.getResponseCode();
  if (code !== 204) {
    throw new Error('repository_dispatch gagal HTTP ' + code + ': ' +
      resp.getContentText().slice(0, 500));
  }
}

/** URL publik video hasil render di R2. */
function urlVideoPosterR2_(jobId) {
  var base = PropertiesService.getScriptProperties()
    .getProperty('R2_PUBLIC_BASE_URL');
  if (!base) throw new Error('Script Property R2_PUBLIC_BASE_URL belum diisi');
  return base.replace(/\/+$/, '') + '/video/poster/' + jobId + '.mp4';
}

/**
 * Tunggu video/poster/<id>.mp4 ada di R2 (mp4 diunggah terakhir oleh
 * workflow, jadi keberadaannya tanda render selesai). Batas 30 menit.
 * Mengembalikan URL video, atau null bila belum jadi (TikTok ditahan).
 */
function tungguVideoPoster_(jobId) {
  var url = urlVideoPosterR2_(jobId);
  var batas = Date.now() + VIDEO_TIKTOK_TUNGGU_MAKS_MS;
  while (Date.now() < batas) {
    var resp = UrlFetchApp.fetch(url, {
      method: 'head',
      muteHttpExceptions: true
    });
    if (resp.getResponseCode() === 200) return url;
    Utilities.sleep(VIDEO_TIKTOK_CEK_INTERVAL_MS);
  }
  return null;
}

/**
 * Jalur utama kanal TikTok untuk poster terjadwal:
 * render dulu, tunggu video, kirim sebagai VIDEO. Tidak ada jalan foto.
 *
 * SESUAIKAN: kirimKeZernio_ dan catatHasilAntrean_ dengan fungsi publisher
 * yang sudah ada; caption/jadwal mengikuti baris antrean yang sama.
 */
function kirimPosterKeTikTokSebagaiVideo_(baris, imageUrls) {
  var jobId = 'tiktok-' + baris.id; // SESUAIKAN: id unik per baris antrean
  try {
    picuRenderPosterVideo_(jobId, imageUrls);
    var videoUrl = tungguVideoPoster_(jobId);
    if (!videoUrl) {
      catatHasilAntrean_(baris, 'DITAHAN',
        'Video belum jadi dalam 30 menit; TikTok ditahan, tidak dikirim sebagai foto.');
      return;
    }
    pastikanBukanFotoUntukTikTok_('TIKTOK', videoUrl);
    var hasil = kirimKeZernio_(baris, videoUrl); // SESUAIKAN
    if (hasil && hasil.httpCode === 207) {
      // HTTP 207 = sebagian gagal: catat GAGAL, bukan terkirim.
      catatHasilAntrean_(baris, 'GAGAL',
        'HTTP 207 dari API pihak ketiga: ' + (hasil.pesan || ''));
      return;
    }
    catatHasilAntrean_(baris, 'DI-BUFFER', 'Video sunyi: ' + videoUrl);
  } catch (e) {
    catatHasilAntrean_(baris, 'GAGAL', String(e && e.message || e));
  }
}
