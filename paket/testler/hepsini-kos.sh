#!/bin/bash
# hepsini-kos.sh: TenetBrain is yurutme paketinin regresyon kumesinin tamamini kosar ve surum bilgili rapor yazar.
# Kullanim: testler/hepsini-kos.sh            (depo kokunden ya da herhangi bir yerden)
# Cikis: 0 hepsi gecti, 1 en az bir senaryo kaldi ya da belge uyumu bozuk, 2 ortam/kurulum hatasi
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
KOK="$(cd "$SP/.." && pwd)"
[ -n "$KOK" ] && [ -f "$KOK/betikler/kapi.sh" ] || { echo "HATA: paket koku bulunamadi"; exit 2; }
for arac in git python3 shasum awk sed; do command -v "$arac" >/dev/null || { echo "HATA: $arac yok"; exit 2; }; done

ZAMAN="$(date '+%Y%m%d-%H%M%S')"
RDIR="$KOK/testler/raporlar/$ZAMAN"
export SC_BETIK="$KOK/betikler"
export SC_CALISMA="$KOK/.calisma/kosu-$ZAMAN"
export TENETBRAIN_PY=yok TENETBRAIN_SABLON="$KOK/sablonlar/yok" TENETBRAIN_ISTISNA=yok  # gercek ~/TenetBrain ve kanca listesine dokunulmaz
mkdir -p "$RDIR" "$SC_CALISMA"
RAPOR="$RDIR/RAPOR.md"

if git -C "$KOK" rev-parse --verify HEAD >/dev/null 2>&1; then
  KAYNAK="$(git -C "$KOK" rev-parse HEAD)"
  [ -z "$(git -C "$KOK" status --porcelain -- betikler testler)" ] || KAYNAK="$KAYNAK (betikler/ ya da testler/ commit'lenmemis degisiklik iceriyor)"
else
  KAYNAK="commit yok (depo henuz commit'lenmedi)"
fi

{
  echo "# TenetBrain paketi regresyon raporu"
  echo
  echo "- Paket surumu: $(cat "$KOK/SURUM" 2>/dev/null || echo bilinmiyor)"
  echo "- Kaynak: $KAYNAK"
  echo "- Zaman: $(date '+%d.%m.%Y %H:%M:%S')"
  echo "- Komut: testler/hepsini-kos.sh"
  echo "- Ortam: $(uname -sr) · $(bash --version | head -1) · $(git --version) · $(python3 --version 2>&1)"
  echo "- Calisma alani: .calisma/kosu-$ZAMAN"
  echo
  echo "## Betik kimlikleri"
  echo
  for b in kapi.sh entegrasyon.sh durum_yaz.sh is_agaci.sh; do
    echo "- \`$b\`: $(shasum -a 256 "$KOK/betikler/$b" | awk '{print $1}')"
  done
  echo
  echo "## Sonuclar"
  echo
  echo "| Paket | Kapsam | Gecti | Kaldi | Sure (sn) |"
  echo "|---|---|---|---|---|"
} > "$RAPOR"

TGEC=0; TKAL=0; HATALI=0
kapsam() { case "$1" in
  A) echo "Temel davranis";; B) echo "Zorunlu komutlar, baglama kilidi, bagimlilik sirasi";;
  C) echo "durum_yaz.sh";; D) echo "Onay gecerliligi ve kurtarma";;
  E) echo "Kural kaymasi";; F) echo "Sabit kural kimligi ve kapi betigi";;
  G) echo "ASCII disi yollar ve ana dal parametresi";;
  H) echo "Ortam temizligi, AWS deseni, BAGLANDI notu";;
  I) echo "Ortam hatasi desenleri, TEST_SAYISI, sir taramasi";;
  J) echo "Kurulum betigi kur.sh";;
  K) echo "Agac, dal, yaprak duzeni (is_agaci.sh)";;
  L) echo "Uc seviyeli kontrol, yaprak kimligi";;
  M) echo "Seviyeye gore kapi";;
  N) echo "Ev dizini guvenligi taramasi (K-071)";;
  O) echo "v3.10.1 Kasa kusurlari (SOZ manifest, kayit alanlari, kapsam, gecen=0)";;
  P) echo "F8 kurulum: kuru kip, AGENTS.md, .gitignore, hukuk/istisna reddi, gh, profiller, ad temizligi";; esac; }

for p in A B C D E F G H I J K L M N O P; do
  BAS=$(date +%s)
  bash "$SP/paket-$p.sh" > "$RDIR/paket-$p.txt" 2>&1
  SURE=$(( $(date +%s) - BAS ))
  SATIR="$(grep -E '^TOPLAM: [0-9]+ gecti, [0-9]+ kaldi' "$RDIR/paket-$p.txt" | tail -1)"
  if [ -z "$SATIR" ]; then
    echo "| $p | $(kapsam $p) | ? | ? | $SURE |" >> "$RAPOR"; HATALI=1
    echo "paket $p: TOPLAM satiri yok (ham cikti: $RDIR/paket-$p.txt)"
    continue
  fi
  G=$(echo "$SATIR" | sed -E 's/^TOPLAM: ([0-9]+) gecti, ([0-9]+) kaldi.*/\1/')
  K=$(echo "$SATIR" | sed -E 's/^TOPLAM: ([0-9]+) gecti, ([0-9]+) kaldi.*/\2/')
  TGEC=$((TGEC + G)); TKAL=$((TKAL + K))
  echo "| $p | $(kapsam $p) | $G | $K | $SURE |" >> "$RAPOR"
  echo "paket $p: $G gecti, $K kaldi (${SURE} sn)"
done

{
  echo "| **Toplam** | | **$TGEC** | **$TKAL** | |"
  echo
  if [ "$TKAL" -gt 0 ]; then
    echo "## Kalan senaryolar"
    echo
    echo '```text'
    grep -h 'KALDI' "$RDIR"/paket-*.txt
    echo '```'
    echo
  fi
  echo "## Belge uyumu"
  echo
} >> "$RAPOR"

# Belgedeki betik kopyalari betikler/ ile birebir ayni mi?
BELGE="$(ls "$KOK"/belgeler/PAKET-BELGESI-v*.md 2>/dev/null | sort -V | tail -1)"
if [ -n "$BELGE" ]; then
  cikar() { awk -v h="$1" 'index($0,h)==1{f=1;next} f&&/^```bash$/{g=1;next} g&&/^```$/{exit} g' "$BELGE"; }
  for b in kapi.sh entegrasyon.sh durum_yaz.sh is_agaci.sh; do
    case $b in kapi.sh) n=6;; entegrasyon.sh) n=7;; durum_yaz.sh) n=8;; is_agaci.sh) n=8.1;; esac
    if cikar "## $n. \`$b\`" | diff -q - "$KOK/betikler/$b" >/dev/null; then
      echo "- $(basename "$BELGE") icindeki \`$b\`: birebir ayni" >> "$RAPOR"
    else
      echo "- $(basename "$BELGE") icindeki \`$b\`: **FARKLI** (betikler/ esastir; belge guncellenmeli)" >> "$RAPOR"; HATALI=1
    fi
  done
else
  echo "- Belge bulunamadi: NOT_RUN" >> "$RAPOR"
fi

cat >> "$RAPOR" <<'N'

## Bu kumenin kapsamadiklari (NOT_RUN)

- Gercek proje derlemesi ve gercek paket kurulumu (`npm` vb.)
- Gercek sir tarayicisi (gitleaks); testlerde kontrollu komutlarla temsil edilir
- Testler surerken `main`'in ilerlemesi (entegrasyon tarafi)
- Kapi ve entegrasyonda 30 sn kilit zaman asimi (yalniz `durum_yaz.sh` 1 sn ile denenir)
- Yuk esiginde BEKLEME sonrasi yeniden deneme akisi
- Linux ve hedef platformlar
- Bu sonuclar sentetik depolardadir; istatistiksel guvenilirlik orani ya da uretim kabulu degildir
N

echo
echo "TOPLAM: $TGEC gecti, $TKAL kaldi"
echo "Rapor: $RAPOR"
[ "$TKAL" -eq 0 ] && [ "$HATALI" -eq 0 ] && exit 0
exit 1
