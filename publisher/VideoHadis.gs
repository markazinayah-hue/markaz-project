/**
 * VideoHadis.gs: ambil video hadis harian dari R2 lalu masukkan ke antrean Publisher.
 * Video dibuat GitHub Actions (.github/workflows/video-hadis.yml) sekitar 05.17 waktu Riyadh.
 *
 * Script Property: R2_PUBLIC_BASE_URL (sama dengan VideoOtomatis.gs)
 * Pemicu waktu: ambilVideoHadis, tiap jam. Aman dijalankan berulang: satu video masuk sekali saja.
 *
 * SESUAIKAN: masukkanAntreanVideoHadis_() dengan fungsi antrean Publisher yang sudah ada.
 */
function ambilVideoHadis() {
  var kunci = LockService.getScriptLock();
  if (!kunci.tryLock(5000)) return;
  try {
    var props = PropertiesService.getScriptProperties();
    var base = (props.getProperty('R2_PUBLIC_BASE_URL') || '').replace(/\/+$/, '');
    if (!base) throw new Error('Script Property R2_PUBLIC_BASE_URL belum diisi');
    var r = UrlFetchApp.fetch(base + '/video/hadis/terbaru.json?t=' + Date.now(), { muteHttpExceptions: true });
    if (r.getResponseCode() !== 200) { console.log('Belum ada video hadis: HTTP ' + r.getResponseCode()); return; }
    var v = JSON.parse(r.getContentText('UTF-8'));
    if (props.getProperty('VIDEO_HADIS_TERAKHIR') === v.id) return; // sudah masuk antrean
    masukkanAntreanVideoHadis_({
      id: v.id,
      jenis: 'VIDEO_HADIS',
      judul: v.judul,
      caption: v.caption,
      videoUrl: base + '/' + v.video,
      sampulUrl: base + '/' + v.sampul
    });
    props.setProperty('VIDEO_HADIS_TERAKHIR', v.id); // dicatat hanya bila antrean berhasil
  } finally {
    kunci.releaseLock();
  }
}

function masukkanAntreanVideoHadis_(item) {
  throw new Error('SESUAIKAN: sambungkan ke fungsi antrean Publisher. Video: ' + item.videoUrl);
}
