# TenetBrain iş yürütme: ayrıntı (v4, 09.12.2026)

Açılışta okunmaz; `TENETBRAIN-IS.md`'deki "Ayrıntı nerede" tablosundan gerekince `grep` ile açılır. Çalışan kodun esası `betikler/` klasörüdür. Eski kartlar (v3.11): `git show v3.11:CEKIRDEK.md`, `git show v3.11:roller/TALIMAT.md`.

## 1. Kurulum ve sözleşme dilimi (K-054)
- Dilimli sözleşme: her seferinde yalnız sıradaki 3-5 modülün manifest tanımı, boş arayüz ve imzaları, kabul testleri hazırlanır. `SOZ-<DILIM>` kimliğiyle kapıdan, DENETİM UYGUN'dan ve `entegrasyon.sh`'tan geçer. Gizli testler depoya değil `KAPI_GIZLI_KOK` klasörüne yazılır. Sözleşme dilimi kapıya sürüm argümanı olmadan verilir: `./kapi.sh SOZ-<DILIM> <tam_SHA>` (üçüncü argüman HATA döner, tur saymaz).
- Mevcut projeye geçişte `aktif-moduller.txt`'ye yalnız ağaçta geçen bir testi (karakterizasyon testi) olan modüller yazılır. Aktif modüllerin testleri her entegrasyonda koşar; testi olmayan ya da bilerek kırmızı bırakılan modül aktif başlamaz, teslim bağlanınca entegrasyon onu kendisi ekler.
- MİMAR imzayı, sözleşmeyi ve test planını kısa yazar; kabul testleri ve gizli testler koddur, Codex'e yazdırılır.

## 2. Sözleşme sürümü, ONAY_DUSTU, ESCALATE ve BLOCK
- Bir modülün sözleşmesi değişince `contract_version` artar; `depends_on` zincirinde ona doğrudan ya da dolaylı bağlı her modül için: `./durum_yaz.sh TALIMAT <IS_ID> ONAY_DUSTU - <yeni_surum> - - "<neden>"`. `ONAY_DUSTU` modülün ve ona bağlı modüllerin onayını düşürür.
- Aktif modülde sözleşme değişikliği sırası: (1) MİMAR yeni testleri ve `contract_version` artışını bir `SOZ-` diliminde yazar, aynı dilimde modülü `aktif-moduller.txt`'den çıkarır (yeni testler eski koda karşı kırmızıdır); (2) dilim kapı, denetim ve entegrasyondan geçer; (3) dal yalnız `allowed_files`'ı değiştirir; (4) teslim bağlanınca entegrasyon modülü listeye geri ekler. İş emrine "testleri dal ekler" yazılmaz; testler korunan yoldadır.
- ESCALATE olan iş o sözleşme sürümünde ne kapıdan ne entegrasyondan geçer; dala geri verilmez. TALİMAT işi böler, kapsamı daraltır ya da sözleşmeyi düzeltip sürümü artırır.
- `BLOCK` ve `BLOCK_TEST`'te imza ya da test incelenir; `BLOCK_TEST` anlaşmazlığının son hakemi DENETİM'dir.
- Aynı dilimdeki modüller bağımlılık sırasıyla bağlanır; SIRA_BEKLE alan teslim, bağımlılığı bağlandıktan sonra yeniden denenir. Ağır iş kuyruğu `max_parallel_heavy_jobs` sınırında tutulur.

## 3. HATA, env_error_patterns, clean_env (K-064, K-065)
- HATA dalın hatası değildir: ortam ya da manifest düzeltilir, iş aynı turda yeniden kapıya verilir.
- Kapı ortam kaynaklı bir hatayla düşerse (simülatör açılmadı, araç asılı kaldı) ikinci tura girmeden kapı dışında teşhis edilir: aynı ağaçta test elle koşulur, ortam toparlanana kadar beklenir.
- Bu hataların çıktı desenleri manifest'te `env_error_patterns` listesine yazılır; eşleşen başarısız komut KIRMIZI ya da RET değil HATA sayılır, tur saymaz. Eşleşme tabanda doğrulanır: aynı komut teslim olmadan ortak tabanda (entegrasyonda ana dalda) bir kez daha koşar; desen orada tekrar etmezse hata teslimdendir (v3.8.5). Desen, teste yazdırılabilecek kadar genel olmamalı.
- Kabuktan sızıp test kapsamını değiştirebilecek proje değişkenleri manifest'te `clean_env` listesine yazılır; kapı ve entegrasyon komutları bu değişkenler temizlenmiş ortamda koşar.
- Entegrasyon "kapı kuralları değişti" HATA'sı verirse kapı güncel kurallarla yeniden koşar; denetim kararı da yeni YEŞİL'den sonra yeniden yazılır.
- Kurallar ana dalın `manifest.json`'ından okunur; kapı ana dalı başta bir kez sabitler ve kanıta o kimliği yazar (K-062). Ana dal `KAPI_ANA_DAL` ile seçilir (varsayılan `main`); kapı ve entegrasyon aynı değerle koşar (K-063).

## 4. Çıkış kodları, sayaçlar, kayıt alanları
| Kod | `kapi.sh` | `entegrasyon.sh` | `durum_yaz.sh` |
|---|---|---|---|
| 0 | YESIL | BAGLANDI | Yazıldı |
| 1 | KIRMIZI / ESCALATE | RET / CAKISMA | |
| 2 | HATA | HATA | Reddedildi |
| 3 | BEKLEME | BEKLE (başka entegrasyon ya da SIRA_BEKLE) | |

- Hata sayacı: KIRMIZI (kapı) ve RET (denetim); aynı sözleşme sürümünde ikincisinde ESCALATE.
- HATA (ortam, yapılandırma, kural kayması), BEKLEME (yük) ve SIRA_BEKLE (bağımlılık sırası) tur saymaz, onayı düşürmez.
- YEŞİL'den sonra gelen KIRMIZI, ESCALATE, BLOCK/BLOCK_TEST ya da son DENETİM kararının RET olması eski onayı geçersiz kılar.
- Denetim tur sayısı (K-077): hafif işte 1, ağır işte (ödeme, güvenlik, yetki, veri göçü, kritik modül) 2; ikinci turdan sonra kalan bulgu RET ya da ESCALATE ile TALİMAT'a yazılır.
- Kayıt alanları (K-076): `IS_ID` manifest modül adıdır (`MODUL`; SOZ dilimi `SOZ-*`), dal adı değildir. ISCI ve DENETIM satırında `SOZLESME_V` kapı satırıyla aynıdır (modülde `contract_version`, SOZ'da `-`). Denetim kararı `UYGUN` (ya da RET, ATLANDI, ESCALATE) yazılır; `YESIL` yalnız kapının değeridir. `durum_yaz.sh` bilinmeyen IS_ID'yi ve uyuşmayan SOZLESME_V'yi açık hatayla reddeder. Kapıda `kanit/**` varsayılan izinlidir; modüller arası ortak dosyalar (ör. `.xcodeproj`) manifest üst düzey `shared_files` ile izinlenir, korunan yollar yine önceliklidir. `test_ozet` satırı `gecen=0` diyorsa kapı KIRMIZI'dır. SOZ kipinde entegrasyon aktif modül listesini birleşim ağacının manifest'inden okur.
- Rol adı `ISCI`, `durum_yaz.sh` sözleşmesinde dalın teslim satırının adıdır (betik değişmedi): dal sohbeti `BITTI`yi `ISCI` rolüyle yazar.
- Dal ya da Codex kendi ağacında commit atamazsa (`.git/worktrees/<ad>/index.lock` yazılamıyor) commit'i dal sohbeti atar: `git -C <dal_agaci> add -A` ve `git -C <dal_agaci> commit`; ardından `./durum_yaz.sh ISCI <IS_ID> BITTI <tam_SHA> <surum>`.

## 5. Güvenlik ve güven modeli
- Güven modeli: betikler kodun doğruluğuna dair kanıtı güçlendirir; onayın yetkili kişiden geldiğini kanıtlamaz. `durum_yaz.sh`'a verilen rol adı bir beyandır; aynı işletim sistemi kullanıcısı altında roller arasında güvenlik izolasyonu yoktur.
- K-070 yardımcı sözleşmesi: yardımcı (Codex, Gemini) kabuk komutu koşturmaz, yalnız iş klasöründeki dosyaları yazar. Test, doğrulama, temizlik, git ve commit Claude'dadır. Her yazma çağrısında `cwd` iş klasörünün tam yoludur (ev dizini, `/Volumes/ORNEK-DISK` ve proje kökü kabul edilmez); istem güvenlik ekini taşır, `HOME=` geçmez. İşletim sistemi katmanı: Codex `workspace-write`, Gemini `accept-edits` (ölçüm `testler/kanca/kum-sonda.sh`, `testler/kanca/sunucu-sina.py`).
- K-071 ev dizini ve silme: `HOME` hiçbir betikte, testte, istemde yeniden atanmaz. Geçici klasör ayrı adlı değişkende tutulur, silmeden önce öneki doğrulanır (`case "$GECICI" in "$PROJE_TMP"/*) /bin/rm -rf -- "$GECICI";; *) exit 1;; esac`), `set -u` zorunludur. Kapı, teslimin eklediği satırlarda HOME atamasını ve ev dizinini hedefleyen silmeyi KIRMIZI sayar; değişken hedefli özyinelemeli silmeyi kanıta UYARI yazar, denetim bakar. Kalıcı silmede mümkünse `trash`. `~/.claude/bin/rm` koruma katmanı ev dizinini, sistem ve proje köklerini, hukuk arşivini silmeyi reddeder.
- K-072 oturum kaydına güvenme: TALİMAT ve dal sohbeti durum dosyasını her bölüm kapanışında ve en geç 60 dakikada bir günceller. Yeni iş vermeden önce `testler/kanca/kayit-saglik.py` ile kayıt sağlığına bakılır; kaydı geride kalan oturuma yeni iş verilmez.
- Kurtarma: `belgeler/KURTARMA-YONERGESI.md`.
