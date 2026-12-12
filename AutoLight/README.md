# AutoLight
Klavye, mouse, kulaklık ve fan gibi RGB aygıtlarını otomatik algılayan hafif ışık kontrol uygulaması (Windows).

**Kurulum:** Releases sayfasından `AutoLight-Setup.exe` indirip çalıştırın.

**Özellikler:** otomatik aygıt tanıma · destek maskesi · sanal klavye (Tam/TKL/%60 otomatik algılama, canlı senkron) ·
tuş/bölge/çoklu tuş renkleri · AFK modu (varsayılan 20 sn, yön/renk/hız) · hızlı panel (Ctrl+Alt+L) ·
Windows ile başlat (kayıt defteri) · çökmeyen yapı (otomatik yeniden bağlanma, bozuk ayar onarımı, günlük).

**Dosyalar:** `AutoLight.py` arayüz+motor · `kblayout.py` klavye düzeni · `winint.py` Windows/kayıt defteri · `safety.py` hata yönetimi.

**Derleme:** `vendor\OpenRGB` içine OpenRGB'yi açın, sonra `./build.ps1` → `Output\AutoLight-Setup.exe`.
GitHub'da `v1.1.0` gibi etiket basınca `.github/workflows/release.yml` kurulumu otomatik üretip Release'e ekler
(Repo → Settings → Variables → `OPENRGB_URL`).

**Sorun giderme:** günlük `%APPDATA%\AutoLight\autolight.log`. Anakart/RAM aygıtları için yönetici izni gerekebilir.
