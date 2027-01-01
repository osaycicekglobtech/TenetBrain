#!/bin/bash
# v2.8 yeni ozellik testleri (K-054 bagimlilik/test dosyasi, K-057 zorunlu komut, K-058 kilit altinda onay)  (TenetBrain paket B)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
R="$CALISMA/paket-B-$(date +%s)-$$"; mkdir -p "$R"
cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$R/"; chmod +x "$R"/*.sh
cd "$R" || exit 1
git init -q -b main; git config user.email t@t; git config user.name t
mkdir -p tests src/m src/x
cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || { echo "FAIL $f"; rc=1; }; done; exit $rc
T
# Test sirasinda baska bir surecin ONAY_DUSTU yazmasini taklit eder (kilitsiz yazar)
cat > tests/onay_dusur.sh <<'T'
#!/bin/bash
D="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/durum.tsv"
printf '%s\tTALIMAT\tM01\tONAY_DUSTU\t-\t-\tS-v1.1\t-\t-\t-\ttest sirasinda\n' "$(date)" >> "$D"
T
echo 'echo stres-ok; exit 0' > tests/stres_ok.sh; echo 'echo stres-kirmizi; exit 1' > tests/stres_kirmizi.sh
cat > manifest.json <<'J'
{"limits":{"max_load_1m":999},
 "commands":{"build":"true","lint":"true","typecheck":"true","unit_test":"bash tests/run.sh","integration_test":"true","stress_test":"bash tests/stres_ok.sh"},
 "required_commands":["build","lint","typecheck","unit_test","stress_test"],
 "required_integration_commands":["unit_test","integration_test","stress_test"],
 "protected_paths":["sozlesme/","tests/","manifest.json","kapi.sh","entegrasyon.sh","aktif-moduller.txt"],
 "modules":{
  "M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/m/"],"test_file":"tests/M01.sh","hidden_test_file":""},
  "M03":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/x/"],"test_file":"tests/M03.sh","hidden_test_file":""},
  "M05":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/v/"],"test_file":"tests/M05.sh","hidden_test_file":""},
  "M08":{"risk":"normal","contract_version":"S-v1.0","depends_on":["M05"],"allowed_files":["src/p/"],"test_file":"tests/M08.sh","hidden_test_file":""}}}
J
echo 'test "$(bash src/m/f.sh)" = 42' > tests/M01.sh; echo 'test -f src/x/k' > tests/M03.sh
echo 'test -f src/v/i' > tests/M05.sh; echo 'test -f src/p/q' > tests/M08.sh
echo 'echo 42' > src/m/f.sh; echo keep > src/x/k; printf 'M01\nM03\n' > aktif-moduller.txt
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
git add -A; git commit -qm taban

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-60s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
yeni() { : > durum.tsv; git checkout -q main; git checkout -qb "$1"; }
kapi() { ./kapi.sh "$2" "$3" >/dev/null 2>&1; sonuc "$1" "$4" "$?:$(son)"; }
atl() { printf '%s\tDENETIM\t%s\tATLANDI\t%s\t-\t%s\t-\t-\t-\tx\n' "$(date)" "$1" "$2" "$3" >> durum.tsv; }
ent() { ./entegrasyon.sh "$2" "$3" >/dev/null 2>&1; sonuc "$1" "$4" "$?:$(son)"; }
man() { git checkout -q main; KAYIT=$(git rev-parse main); sed -i '' "$1" manifest.json; git commit -qam man; }
geri() { git checkout -q main; git reset -q --hard "$KAYIT"; }
teslim() { yeni "$1"; printf 'echo 42\n# r%s\n' "$RANDOM" > src/m/f.sh; git commit -qam x; T=$(git rev-parse HEAD); git checkout -q main; }

echo "===== K-057 zorunlu ek komut (stress_test)"
teslim a1; kapi "Z01 kapi: stress_test tanimli ve gecer" M01 "$T" "0:YESIL"
sonuc "Z02 kapi kanitinda stress_test gercekten kostu" "1" "$(grep -c 'stres-ok' "$(ls -t kanit/M01-kapi-* | head -1)")"
man 's/"stress_test":"bash tests\/stres_ok.sh"/"stress_test":"bash tests\/stres_kirmizi.sh"/'; teslim a2
kapi "Z03 kapi: stress_test kirmizi" M01 "$T" "1:KIRMIZI"; geri
man 's/,"stress_test":"bash tests\/stres_ok.sh"//'; teslim a3
kapi "Z04 kapi: stress_test zorunlu ama tanimsiz" M01 "$T" "2:HATA"; geri
teslim a4; ./kapi.sh M01 "$T" >/dev/null 2>&1; atl M01 "$T" S-v1.0; ent "Z05 entegrasyon: stress_test gecer" M01 "$T" "0:BAGLANDI"
sonuc "Z06 entegrasyon kanitinda stress_test kostu" "1" "$(grep -c 'stres-ok' "$(ls -t kanit/M01-entegrasyon-* | head -1)")"
teslim a5; ./kapi.sh M01 "$T" >/dev/null 2>&1; atl M01 "$T" S-v1.0
man 's/"stress_test":"bash tests\/stres_ok.sh"/"stress_test":"bash tests\/stres_kirmizi.sh"/'
ent "Z07 entegrasyon: kapi sonrasi zorunlu stress_test komutu degisti" M01 "$T" "2:HATA"; geri
teslim a6; ./kapi.sh M01 "$T" >/dev/null 2>&1; atl M01 "$T" S-v1.0
man 's/"required_integration_commands":\["unit_test","integration_test","stress_test"\]/"required_integration_commands":["unit_test","integration_test","yuk_testi"]/'
ent "Z08 entegrasyon: zorunlu yuk_testi tanimsiz" M01 "$T" "2:HATA"; geri

echo "===== K-058 test sirasinda ONAY_DUSTU"
man 's/"integration_test":"true"/"integration_test":"bash tests\/onay_dusur.sh"/'
teslim b1; ./kapi.sh M01 "$T" >/dev/null 2>&1; atl M01 "$T" S-v1.0; M0=$(git rev-parse main)
ent "O01 birlesik test sirasinda ONAY_DUSTU yazildi" M01 "$T" "1:RET"
sonuc "O02 main degismedi" "$M0" "$(git rev-parse main)"
sonuc "O03 durum kilidi birakildi" "yok" "$([ -d .durum.lock ] && echo KALDI || echo yok)"
geri

echo "===== K-054 bagimlilik ve aktif test dosyasi"
yeni c1; mkdir -p src/p; echo q > src/p/q; git add -A; git commit -qm x; T=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M08 "$T" >/dev/null 2>&1; KD=$(son); atl M08 "$T" S-v1.0
ent "D01 M08 baglanir ama bagimlisi M05 aktif degil (kapi $KD)" M08 "$T" "3:SIRA_BEKLE"
yeni c2; git rm -q tests/M03.sh; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main
./kapi.sh SOZ-D9 "$S" >/dev/null 2>&1; KD=$(son); F="kanit/den-$RANDOM.md"; printf 'Teslim_SHA: %s\nKARAR: UYGUN\n' "$S" > "$F"
printf '%s\tDENETIM\tSOZ-D9\tUYGUN\t%s\t-\t-\t1/2\t%s\t%s\tx\n' "$(date)" "$S" "$F" "$(shasum -a 256 "$F" | awk '{print $1}')" >> durum.tsv
ent "D02 sozlesme dilimi aktif M03'un test dosyasini sildi (kapi $KD)" SOZ-D9 "$S" "2:HATA"
yeni c3; mkdir -p src/v; echo i > src/v/i; git add -A; git commit -qm x; T=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M05 "$T" >/dev/null 2>&1; atl M05 "$T" S-v1.0; ent "D03 M05 baglanir" M05 "$T" "0:BAGLANDI"
: > durum.tsv; git checkout -q c1; git rebase -q main >/dev/null 2>&1; T=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M08 "$T" >/dev/null 2>&1; atl M08 "$T" S-v1.0; ent "D04 M08 artik baglanir (M05 aktif)" M08 "$T" "0:BAGLANDI"
echo "-----"
echo "worktree satiri: $(git worktree list | wc -l | tr -d ' ') ; kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
echo "TEST BITTI: $R"
