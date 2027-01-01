#!/bin/bash
# v2.9 durum_yaz.sh testleri ve entegrasyonla birlikte calisma  (TenetBrain paket C)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
R="$CALISMA/paket-C-$(date +%s)-$$"; mkdir -p "$R"
cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
cd "$R" || exit 1
git init -q -b main; git config user.email t@t; git config user.name t
mkdir -p tests src/m src/x kanit
cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || { echo "FAIL $f"; rc=1; }; done; exit $rc
T
cat > tests/onay_dusur_kilitli.sh <<'T'
#!/bin/bash
K="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
"$K/durum_yaz.sh" TALIMAT M01 ONAY_DUSTU - S-v1.1 - - "test sirasinda, kilitli" >/dev/null
T
cat > manifest.json <<'J'
{"limits":{"max_load_1m":999},
 "commands":{"build":"true","lint":"true","typecheck":"true","unit_test":"bash tests/run.sh","integration_test":"true"},
 "required_commands":["build","lint","typecheck","unit_test"],
 "required_integration_commands":["unit_test","integration_test"],
 "protected_paths":["sozlesme/","tests/","manifest.json","kapi.sh","entegrasyon.sh","durum_yaz.sh","aktif-moduller.txt"],
 "modules":{
  "M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/m/"],"test_file":"tests/M01.sh","hidden_test_file":""},
  "M03":{"risk":"kritik","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/x/"],"test_file":"tests/M03.sh","hidden_test_file":""}}}
J
echo 'test "$(bash src/m/f.sh)" = 42' > tests/M01.sh; echo 'test -f src/x/k' > tests/M03.sh
echo 'echo 42' > src/m/f.sh; echo keep > src/x/k; printf 'M01\nM03\n' > aktif-moduller.txt
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
git add -A; git commit -qm taban

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-62s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
dy() { ./durum_yaz.sh "$@" >/dev/null 2>&1; echo "$?"; }
yeni() { : > durum.tsv; git checkout -q main; git checkout -qb "$1"; }

yeni a1; echo yeni > src/x/k; git commit -qam x; T=$(git rev-parse HEAD); git checkout -q main
printf 'KART\nTeslim_SHA: %s\nKARAR: UYGUN\n' "$T" > kanit/k-ok.md
printf 'KART\nTeslim_SHA: %s\nKARAR: RET\n' "$T" > kanit/k-ret.md
printf 'KART\nTeslim_SHA: 0000000000000000000000000000000000000000\nKARAR: UYGUN\n' > kanit/k-baska.md

echo "===== durum_yaz.sh dogrulamalari"
sonuc "Y01 ISCI BITTI, tam SHA" "0" "$(dy ISCI M03 BITTI "$T" S-v1.0)"
sonuc "Y02 ISCI UYGUN yazmaya calisiyor" "2" "$(dy ISCI M03 UYGUN "$T" S-v1.0 1/2 kanit/k-ok.md)"
sonuc "Y03 DENETIM YESIL yazmaya calisiyor (yalniz kapi)" "2" "$(dy DENETIM M03 YESIL "$T" S-v1.0)"
sonuc "Y04 TALIMAT BAGLANDI yazmaya calisiyor (yalniz entegrasyon)" "2" "$(dy TALIMAT M03 BAGLANDI "$T" S-v1.0)"
sonuc "Y05 BITTI kisa SHA ile" "2" "$(dy ISCI M03 BITTI "${T:0:12}" S-v1.0)"
sonuc "Y06 BITTI depoda olmayan SHA ile" "2" "$(dy ISCI M03 BITTI 1111111111111111111111111111111111111111 S-v1.0)"
sonuc "Y07 DENETIM UYGUN, kanit yok" "2" "$(dy DENETIM M03 UYGUN "$T" S-v1.0 1/2 -)"
sonuc "Y08 DENETIM UYGUN, kart baska SHA'ya ait" "2" "$(dy DENETIM M03 UYGUN "$T" S-v1.0 1/2 kanit/k-baska.md)"
sonuc "Y09 DENETIM UYGUN, kartta KARAR: RET" "2" "$(dy DENETIM M03 UYGUN "$T" S-v1.0 1/2 kanit/k-ret.md)"
sonuc "Y10 NOT alaninda sekme" "2" "$(dy ISCI M03 BITTI "$T" S-v1.0 - - "a$(printf '\t')b")"
sonuc "Y11 TALIMAT ONAY_DUSTU, SHA '-'" "0" "$(dy TALIMAT M03 ONAY_DUSTU - S-v1.1)"
mkdir .durum.lock; sonuc "Y12 kilit baskasindayken (1 sn bekleme)" "2" "$(DURUM_KILIT_SN=1 dy ISCI M03 BITTI "$T" S-v1.0)"; rmdir .durum.lock

echo "===== durum_yaz.sh + entegrasyon"
: > durum.tsv; ./kapi.sh M03 "$T" >/dev/null 2>&1
sonuc "Y13 DENETIM UYGUN, gecerli kart" "0" "$(dy DENETIM M03 UYGUN "$T" S-v1.0 1/2 kanit/k-ok.md "3 tarama")"
./entegrasyon.sh M03 "$T" >/dev/null 2>&1; sonuc "Y14 durum_yaz ile yazilan UYGUN uzerinden baglama" "0:BAGLANDI" "$?:$(son)"
git checkout -q main; KAYIT=$(git rev-parse main); sed -i '' 's/"integration_test":"true"/"integration_test":"bash tests\/onay_dusur_kilitli.sh"/' manifest.json; git commit -qam man
yeni b1; echo 'echo 42 ' > src/m/f.sh; git commit -qam x; T=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$T" >/dev/null 2>&1; dy DENETIM M01 ATLANDI "$T" S-v1.0 >/dev/null; M0=$(git rev-parse main)
./entegrasyon.sh M01 "$T" >/dev/null 2>&1; sonuc "Y15 test sirasinda durum_yaz ile ONAY_DUSTU" "1:RET" "$?:$(son)"
sonuc "Y16 main degismedi" "$M0" "$(git rev-parse main)"
git checkout -q main; git reset -q --hard "$KAYIT"
echo "-----"
echo "kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
