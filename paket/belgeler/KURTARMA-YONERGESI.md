# Ev dizini ya da proje klasörü silinirse: kurtarma yönergesi

Kaynak: bir yardımcı aracın ev dizinini sildiği gerçek bir olaydan çıkan dersler.

## 1. İlk dakika: zararı durdur
1. Silme süren süreci bul ve durdur: `ps -ax -o pid,ppid,command | grep -E '/bin/rm|rm -rf'`, sonra `kill <pid>`.
2. Bütün Claude oturumlarına GÜVENLİ BEKLEME yaz: yeni adım yok, yardımcı çağrısı yok, kapı yok.
3. Diske yazmayı en aza indir. Özellikle Time Machine diskine ve silinen birime yeni dosya yazma.
4. Time Machine'in otomatik yedeğini **hemen kapat**: `tmutil disable` (sudo). Aksi hâlde sıradaki yedek silinmiş hâli kaydeder. Eski yedekler silinmez, ama en iyi anlık görüntüyü korumak için.

## 2. Hangi yedek
1. `tmutil listbackups` ve `tmutil latestbackup` ile yedekleri listele.
2. Silme anını kanıtla: `log show --start "<tarih saat>" --predicate 'process == "tccd"' | grep /bin/rm`. Silmeden önce biten en son yedeği seç.
3. Yedeğin içinde kritik yolların varlığını doğrula: `.claude/CLAUDE.md`, `.claude/hooks`, `Projects/disk-bakim`, `Desktop`.

## 3. Geri yükleme
1. **ACL'siz kopyala:** `ditto --noacl "<yedek>/Users/<kullanici>/<klasor>" "$EV_HEDEF/<klasor>"`. Düz `ditto` yedekteki ACL'yi de taşır ve klasör yazılamaz hâle gelir.
2. **Var olanın üzerine yazma:** Library gibi silmeden sonra yeniden oluşmuş klasörlerde yalnız eksik dosyaları doldur (rsync `--ignore-existing` ya da dosya dosya varlık kontrolü).
3. **Seyrek dosyalar:** Disk imajları (`.colima`, sanal makine diskleri) düz kopyalamada tam boyuta şişer. `dd if=<kaynak> of=<hedef> bs=1m conv=sparse` ile yeniden yaz.
4. **Kısayolları izleme:** Google Drive ve benzeri kısayolları kopyalama aracı izlerse bulut içeriği yerel klasöre çekilir. Kısayolu atla, sonra uygulamadan yeniden kur.
5. Sıra: önce `~/.claude` (kurallar, kancalar, bellek), sonra `~/Projects/disk-bakim` (ortak kilitler), sonra Desktop ve diğerleri, en son Library.

## 4. Claude Code'a özgü
1. Silme sırasında açık olan Claude Code süreçleri, ikilileri diskten silindiği için macOS izinlerini (Tam Disk Erişimi, Otomasyon) kaybeder. Uygulamayı tamamen kapatıp yeniden aç; izinleri Sistem Ayarları'ndan yeniden ver.
2. `~/.claude.json` silmeden sonra sıfırdan oluşur. Yedektekini olduğu gibi üzerine yazma: önce ikisini karşılaştır, yedekteki proje ve oturum kayıtlarını yeni dosyaya birleştir. Bu dosya kimlik bilgisi taşıyabilir; kopyasını depoya ya da paylaşılan klasöre koyma.
3. Oturum dökümleri (`~/.claude/projects/*/*.jsonl`) silmeden sonra yeniden başlar. Silme öncesi tam sürümü ayrı klasöre al, sonra `dokum-birlestir.py` ile yerinde birleştir (önce eski satırlar, sonra yeniler; yinelenen kayıt yok).
4. MCP sunucuları ve kancalar geri yüklenince yalnız yeni açılan oturumlarda geçerli olur; açık oturumlar eski kodu taşır.
5. Anahtar zinciri silindiyse yardımcıların oturumu kapanır (Cursor, Gemini). Yeniden giriş kullanıcıdadır.

## 5. Doğrulama
1. Her üst klasör için yedekteki her dosya canlıda var mı: `dogrula.sh` (ad eşleşmesi).
2. Adları NFC'ye normalize ederek karşılaştır; Türkçe karakterli adlar yazım biçimi yüzünden farklı görünebilir.
3. Boyutu farklı dosyaları listele; silmeden sonra değişmiş olması gerekenleri (oturum dökümleri, veritabanları) ayır.
4. Sonuçları olay klasörüne `dogrulama-ozet.tsv` olarak yaz.

## 6. Kapanış
1. `tmutil enable` ile Time Machine'i yeniden aç ve hemen bir yedek al.
2. Olay raporunu yaz: ne oldu, kesin neden ve kanıtı, katkıda bulunan etkenler, kurtarma, önleme.
3. Önleme kararlarını TenetBrain'e (`~/TenetBrain/TENETBRAIN.md`, `TENETBRAIN-IS.md`) ve CLAUDE.md'ye işle; kancaları sınama betiğiyle (`testler/kanca/kanca-sina.py`) sına.
