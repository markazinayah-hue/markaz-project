/* ArtikelVideo.gs - ambil video artikel harian dari R2 lalu masukkan ke Jadwal Publisher 2.
   Berkas baru yang berdiri sendiri; Kode.gs dan VideoHadis.gs tidak diubah. Salinan yang dipasang di proyek Apps Script Publisher 2.
   Jeda cek NYALA (bawaan): baris ditulis DITAHAN, tayang hanya setelah videoArtikelSetujui().
   Jeda cek MATI: baris ditulis MENUNGGU, masih bisa dibatalkan di dasbor sebelum jam tayang. */
var VA = { KEY: 'video/artikel/antre.json', JAM: '19:00',
  KANAL: ['IG-FEED', 'IG-STORY', 'FB-FEED', 'FB-STORY', 'TG-MI', 'YT'] };   // TikTok sengaja tidak ikut: khusus video hadis

function videoArtikelAmbil() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(15000)) return 'sedang sibuk, coba lagi';
  try {
    var r = fetchUlang_(r2Get_(VA.KEY, 300), { muteHttpExceptions: true });
    if (r.getResponseCode() !== 200) return console.log('antre.json artikel belum ada (' + r.getResponseCode() + ')');
    var daftar = JSON.parse(r.getContentText('UTF-8'));
    var hariIni = Utilities.formatDate(new Date(), P2.TZ, 'yyyy-MM-dd');
    var sh = jadwal_(), km = kanalMap_(), ada = {}, baris = [];
    readAll_(sh, JCOLS).forEach(function (x) { ada[x.id] = true; });
    var jeda = prop_('MI_P2_ARTIKEL_JEDA') !== 'MATI';
    daftar.forEach(function (d) {
      var media = String(d.video);
      if (d.siap_terbit !== true || d.tanggal < hariIni || !/^video\/artikel\/[\w.-]+\.mp4$/.test(media) || !r2Has_(media)) return;
      var due = Math.max(Date.parse(d.tanggal + 'T' + VA.JAM + ':00+03:00'), Date.now() + 10 * 60000);
      var was = Utilities.formatDate(new Date(due), P2.TZ, 'yyyy-MM-dd HH:mm');
      var grup = md5Uuid_('va|' + d.id);
      VA.KANAL.forEach(function (kode) {
        var kn = km[kode], id = md5Uuid_('va|' + d.id + '|' + kode);
        if (ada[id] || !kn || String(kn.aktif).toUpperCase() !== 'YA') return;
        try { cekMedia_(kn, media); capCek_(kn, d.caption); } catch (e) { console.log(e.message); return; }
        baris.push([id, grup, new Date(due).toISOString(), was, kode, d.judul || '', d.caption || '', media,
          jeda ? 'DITAHAN' : 'MENUNGGU', 'VideoArtikel' + (jeda ? ' (menunggu disetujui) tonton: ' + r2Get_(media, 604800) : ''), now_(), '0', '']);
      });
    });
    if (baris.length) appendRows_(sh, baris, JCOLS.length);
    console.log(baris.length + ' baris video artikel');
  } finally { lock.releaseLock(); }
}

/* Tim sudah menonton videonya: lepas semua video artikel yang belum lewat jam tayang. */
function videoArtikelSetujui() {
  var sh = jadwal_(), n = 0;
  readAll_(sh, JCOLS).forEach(function (r) {
    if (r.status === 'DITAHAN' && String(r.media_key).indexOf('video/artikel/') === 0 && Date.parse(r.jadwal_utc) > Date.now()) {
      setRow_(sh, r._row, JCOLS, { status: 'MENUNGGU', hasil: 'VideoArtikel disetujui', diperbarui: now_() }); n++;
    }
  });
  console.log(n + ' baris disetujui');
}
function videoArtikelJedaNyala() { PropertiesService.getScriptProperties().setProperty('MI_P2_ARTIKEL_JEDA', 'NYALA'); }
function videoArtikelJedaMati() { PropertiesService.getScriptProperties().setProperty('MI_P2_ARTIKEL_JEDA', 'MATI'); }
function videoArtikelPasang() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'videoArtikelAmbil') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('videoArtikelAmbil').timeBased().everyHours(1).create();
}
