# {{PROJE}}: proje kuralları (TenetBrain)
Önce `~/TenetBrain/TENETBRAIN.md` ve `.tenetbrain/DURUM.md` oku; iş yürütme kartı `tenetbrain/TENETBRAIN-IS.md`.

profil: {{PROFIL}}
Ek kapı: {{PROFIL_KAPI}}
Gerekince açılacak bağlayıcılar: yok (gerekirse buraya yazın, örnek Vercel, Railway, Canva, Adobe; oturumda + menüsünden açılır, iş bitince kapatılır)

## Proje kuralları
- Ana dal `{{ANA_DAL}}`; kök klasör ana dalda kalır, iş dal ağacında yapılır.
- Kapı ve entegrasyon betikle: `./kapi.sh`, `./entegrasyon.sh`; sonuç `durum.tsv`.
- Komutlar `manifest.json`'da; zorunlu komut boş kalmaz, tahmin yazılmaz.
- Commit ya da dal sonunda `.tenetbrain/DURUM.md` güncellenir, `.tenetbrain/makbuz/` altına makbuz yazılır.
- Gizli anahtar ve `.env*`, `*.pem`, `*.key` depoya girmez; hukuk dosyası bu projeye girmez.
- Projeye özgü kuralı buraya ekleyin (dosya en çok 1,5 KB).
