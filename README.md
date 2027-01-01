# TenetBrain

Birden çok yapay zekâ kodlama aracını (Claude Code, Codex, Antigravity, Gemini) aynı kurallarla, aynı iş kaydıyla ve ölçülü token harcamasıyla çalıştıran yerel bir düzen. Sunucu yok, bağımlılık yok: Python 3.9 standart kütüphanesi ve bash.

> Durum: erken sürüm. macOS üzerinde tek kişinin günlük kullanımından çıkarıldı; Linux ve Windows denenmedi.

## Ne yapar

| Parça | İş |
|---|---|
| `TENETBRAIN.md`, `kurallar/`, `bilgi/` | Kural kartı tek yerde durur; `tenetbrain.py esitle` her aracın kendi dosyasına üretir |
| `araclar/kanca_ara.py`, `ara.py` | Soruya uyan kuralı açılışta değil, gerektiğinde getirir |
| `araclar/sureklilik.py` | Oturum bitince makbuz yazar; başka araçta `devral` ile iş sürer |
| `araclar/sayac.py` | Token kullanımını proje ve role göre ölçer, bütçe uyarısı verir |
| `araclar/panel.py` | Görev, oturum ve kullanım için tek sayfalık yerel panel |
| `araclar/yakala.py`, `gorev.py`, `iz.py` | Kaynak saklama, görev ve açık konu kaydı |
| `kancalar/` | Claude Code `PreToolUse` kancaları (bkz. [GUVENLIK.md](GUVENLIK.md)) |
| `paket/` | Projeye kurulan iş yürütme düzeni: dal başına ağaç, model kullanmayan kapı, kanıtlı entegrasyon |

## Kurulum

Depoyu `~/TenetBrain` olarak klonlayın; yollar buna göre yazılıdır (`TENETBRAIN_KOK` ile değişir).

```bash
/usr/bin/python3 ~/TenetBrain/araclar/tenetbrain.py esitle --kuru
```

```bash
/usr/bin/python3 ~/TenetBrain/araclar/tenetbrain.py esitle
```

`esitle`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md` ve `~/.gemini/config/GEMINI.md` dosyalarına yazar. Önce mevcut dosyalarınızı yedekleyin ve kuru koşunun çıktısını okuyun.

Kancalar ayrı ve isteğe bağlıdır:

1. `tenetbrain.py kanca kur`, `kancalar/` içindekileri `~/.claude/hooks/` altına kopyalar; `settings.json` dosyanıza dokunmaz.
2. `adaptorler/claude-kanca*.json` içindeki parçaları `~/.claude/settings.json` dosyasına elle ekleyin.

Projeye kurulum (`--uygula` olmadan yalnız planı gösterir):

```bash
~/TenetBrain/paket/kur.sh <proje_koku>
```

## Ayarlar

| Değişken | Varsayılan | Ne |
|---|---|---|
| `TENETBRAIN_KOK` | `~/TenetBrain` | Veri ve kural kökü |
| `TENETBRAIN_PROJELER` | `~/Projects` | Kancanın proje saydığı klasör |
| `TENETBRAIN_HUKUK_KOK` | örnek yol | Hiçbir araca açılmayacak özel arşiv |
| `TENETBRAIN_GITHUB_ORG` | `ornek-hesap` | `kur.sh --github` için hesap; kendinizinkini verin |
| `TENETBRAIN_YEDEK_KOK` | bulut klasöründe `TENETBRAIN-YEDEKLERI` | `tenetbrain.py yedekle` hedefi |

Özel arşiv süzgeci hukuk bürosu kullanımından gelir: hukuk içerikli metin kayda, panele ve makbuza girmez. Başka bir alan için `araclar/tenetbrain_ortak.py` içindeki `HUKUK_DESENLERI` ve `HUKUK_ICERIK_DESENLERI` listelerini değiştirin.

## Sınamalar

```bash
bash testler/hepsini-kos.sh
```

```bash
bash paket/testler/hepsini-kos.sh
```

## Sınırlar

- Kancalar yanlışlıkları yakalar; kötü niyetli bir sürece karşı güvenlik sınırı değildir.
- Belgelerde geçen Codex ve Gemini yardımcı sunucusu (`codex_calistir`, `codex_incele`, `gemini_calistir`) bu depoda yoktur.
- Kod içi açıklamalar ve çıktılar Türkçedir.

## Teşekkür

Bazı işlevlerin fikri AvenoxBeyin projesinden geldi; buradaki karşılıkları ayrıca yazıldı.

## Lisans

Copyright 2026-2027 TenetBrain katkıcıları. [Apache License 2.0](LICENSE) ile yayımlanır.
