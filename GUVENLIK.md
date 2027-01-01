# Kancalar: neyi okur, neyi engeller, neyi yazar

Claude Code kancaları araç çağrısından önce kendi kullanıcınızın yetkisiyle çalışır. Kurmadan önce kodu okuyun; her dosya tek başına okunabilecek kadar kısadır. Hiçbiri ağa çıkmaz.

| Kanca | Okur | Engeller | Yazar |
|---|---|---|---|
| `bash-denetim.py` | Bash komutu, çalışma klasörü; gerektiğinde `git` çıktısı | zsh'ta düşen kalıplar (tırnaksız joker gibi), `HOME` ataması, ev dizinini hedefleyen silme | Ret satırını hata kuyruğuna |
| `yardimci-guvenlik.py` | Codex ya da Gemini'ye giden istem | `HOME` ataması, ev dizinini silen komut, güvenlik maddesi taşımayan yazma işi | Ret satırını hata kuyruğuna |
| `tenetbrain-denetim.py` | Dosya yazma, sohbet açma ve yardımcı çağrıları; `~/.codex/models_cache.json` | TenetBrain kurulmamış projede ürün kodu yazmayı, tanınmayan model ya da efor adını, başlıkta model adını | Ret satırını hata kuyruğuna |
| `alt-ajan-denetim.py` | Alt ajan çağrısının klasörü ve oturum kimliği, kullanım önbelleği | Varsayılanda hiçbir şeyi; bütçe kipi `ret` yapılırsa bütçesi dolan projeyi | Bütçe uyarısı |
| `araclar/kanca_ara.py` | Kullanıcı istemi, `kurallar/`, `bilgi/` | Hiçbir şeyi | Arama önbelleği |
| `araclar/kanca_sureklilik.py` | Oturum dökümü, `.tenetbrain/`, git durumu | Hiçbir şeyi | Projede `.tenetbrain/makbuz/`, oturum sayacı |
| `araclar/kanca_tutum.py` | Okunacak dosyanın boyutu | Sınırı aşan tam dosya okumasını | Sayaç |

## Bilmeniz gerekenler

- **Kayıtlar yereldir.** Hata kuyruğu `acik-kaynak/hata-kuyrugu.tsv`, yedekler `yedekler/` altındadır; ikisi de `.gitignore` içindedir.
- **Makbuzlar proje klasörüne yazılır.** Sır maskelemesi desen tabanlıdır, her sırrı yakalayacağı garanti edilmez. `.tenetbrain/makbuz/` şablondaki `.gitignore` ile dışarıda kalır; kendi projenizde doğrulayın.
- **Ağ kullanan iki yer var, ikisi de kanca değil.** `yakala.py` yalnız verdiğiniz bağlantıyı indirir; panel sayfası açılınca yazı tipini Google Fonts'tan ister.
- **Kancalar hata durumunda geçer.** Beklenmeyen girdi işi kilitlemez; bu yüzden tek savunma katmanı olarak kullanılmamalıdır.
- **Betik dosyası yoksa iş durur.** `settings.json` bir kancaya işaret ediyor ama dosya silinmişse Python çıkış 2 verir ve Claude Code aracı engeller. Kancayı kaldırırken önce `settings.json` satırını silin.
- **Kopya ile kaynak ayrışabilir.** `tenetbrain.py kanca fark` canlı kopyayı depoyla karşılaştırır, `tenetbrain.py doktor` farkı bulgu sayar.

## Kapatma

`~/.claude/settings.json` içindeki ilgili `hooks` satırını silin. Yalnız proje kurulumu zorlamasını kapatmak için `~/.claude/hooks/tenetbrain-DURAKLAT` adlı boş bir dosya yeterlidir.
