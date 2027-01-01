# Genel kurallar (araçtan bağımsız; açılışta yüklenmez, `ara` kancası ve grep getirir)
> Biçim: tek satır, emir kipi, sonda [k:N · GG.AA] (N: kaç kez doğrulandı, tarih: son kanıt). Aşağıdakiler örnektir.

## Kurallar

- Tarih yazmadan günü `date +%d.%m.%Y` ile doğrula. [k:1 · 01.01]
- Jokeri tırnakla (`--include="*.ts"`) ya da `find` kullan; `?` içeren URL'yi tırnakla. [k:1 · 01.01]
- Yol kurmadan taban değişkeni doğrula (`[ -n "$KOK" ] || exit 1`). [k:1 · 01.01]
