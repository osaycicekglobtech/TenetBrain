# TenetBrain çalışma kartı (v4, 09.12.2026)
Ortak kurallar `~/TenetBrain/TENETBRAIN.md`'de; bu kart yalnız iş yürütmedir ve TALİMAT'ın tek açılış dosyasıdır. Ayrıntı: `~/TenetBrain/paket/belgeler/AYRINTI-v4.md`.

## Düzen: ağaç ve dal (yaprak yok)
- TALİMAT = ağaç (sohbet, Opus 5.5 orta): kullanıcıyla tek konuşan. Plan, sözleşme, iş emri; dal ve denetim sohbetlerini açar; BÜTÜN entegrasyonları kendisi koşar. Kod yazmaz.
- DAL = iş sohbeti (Opus 5.5 orta; başlık `<PROJE> · DAL · <IS>`): TALİMAT `start_session` ile açar. İşi kendisi yürütür; gerekince Opus alt ajanı ya da Codex çalıştırır. Kartı `roller/DAL.md`.
- Alt ajan: dal açar, kullanıcı isterse TALİMAT da; varsayılan `opus`, `medium`; kullanıcı ne derse o.
- Yardımcılar: kod Codex `gpt-6.1-sol` high, görsel `gpt-6-astra`, içerik `gpt-6-luna`, araştırma Gemini.

## Akış (her dal)
1. TALİMAT: `./is_agaci.sh dal ac <ANA> <IS>`; iş emri `yonetim/is-emri/<IS>.md` (amaç, `allowed_files`, kabul testi, yasaklar, klasör tam yolu); dal sohbetini kullanıcı turunda açar.
2. Dal: işi parçalar; parçaları kendisi, Opus alt ajanı ya da `codex_calistir` (cwd = dal klasörü) ile yaptırır → commit → `durum_yaz.sh ISCI <IS> BITTI <SHA> <surum>` → `KAPI_ANA_DAL=agac/<ANA> ./kapi.sh <IS> <SHA>` → `codex_incele` (`gpt-6.1-sol` high) → `durum_yaz.sh DENETIM <IS> UYGUN <SHA> <surum> 1 <kanit-karti>` (kritik değilse `ATLANDI`; kayıtsız entegrasyon RET).
3. Kritik dal (ödeme, güvenlik, yetki, veri göçü): dal ayrıca Opus denetim alt ajanı açar (`roller/DENETIM.md`), en çok 2 tur; DENETIM kararı UYGUN olmalı.
4. Dal TALİMAT'a en çok 5 satır bildirir (ayrıntı `yonetim/dal-<IS>.md`); TALİMAT: `KAPI_ANA_DAL=agac/<ANA> ./entegrasyon.sh <IS> <SHA> > yonetim/ent-<IS>.log 2>&1; tail -1`.
5. Dalga sonunda TALİMAT ayrı bir denetim sohbeti açar (Opus 5.5 orta, `roller/DENETIM.md`), birleşimi tek kez denetler; ağaç ana dala yalnız kullanıcı onayıyla (`agac bitir <ANA> --onay`).
KIRMIZI ya da RET: dal bir kez daha; aynı sürümde ikincide ESCALATE, iş TALİMAT'a döner (böl ya da sürüm artır).

## Değişmezler
- `main`'e yalnız `entegrasyon.sh`; `durum.tsv`'ye yalnız betikler yazar; kapı ve entegrasyon betikleri elle değişmez.
- Koşulmayan kontrole PASS yazılmaz (NOT_RUN/PARTIAL + gerekçe). HATA, BEKLEME, SIRA_BEKLE tur saymaz.
- Para, canlı yayın, dış hesap, imza, sertifika: kullanıcı kapısı, yalnız TALİMAT açar.
- Model ve efor yazmak zorunlu değil; yazılmazsa aracın varsayılanı.
- Dal sohbeti sayısını MİMAR belirler; eş zamanlı dal sayısı ağır iş kuralına bağlı (`AGIR-IS-SIRASI.md`, 1 dk yük 40/60).

## Bağlam ve sessizlik
- TALİMAT ve dal 200 mesajda ya da bağlam %60'ta (hangisi önce) devir notu yazar, ardılını açar; ardıl kendini sabitler. 1-2 TALİMAT yedeği hazır durur.
- Durum `.tenetbrain/DURUM.md` (en çok 3.000 karakter) her dal kapanışında ve en geç 60 dk'da bir güncellenir.
- Sohbete yalnız bitiş, hata, karar: ≤5 satır. Betik çıktısı dosyaya, bağlama `tail -3`.
- Alt ajan iş emri ≤1,5 KB, rapor ≤1 KB; ayrıntı makbuza.

## Ayrıntı nerede
AYRINTI-v4: §2 sözleşme sürümü, ONAY_DUSTU, ESCALATE/BLOCK; §3 HATA, env_error_patterns, clean_env; §4 çıkış kodları, sayaçlar, kayıt alanları (K-076); §5 güvenlik (K-070/071/072), kurtarma (KURTARMA-YONERGESI.md).
