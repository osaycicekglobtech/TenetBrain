#!/bin/bash
# Paket O: v3.10.1 Kasa kusurlari (SOZ manifest, kayit alanlari, kapsam, gecen=0)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
unset KAPI_ANA_DAL AKTIF_TESTLER

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
kanit() { ls -t kanit/M01-kapi-* | head -1; }
dy() { ./durum_yaz.sh "$@" >/dev/null 2>&1; echo "$?"; }
kos() { ./kapi.sh M01 "$S" >/dev/null 2>&1; echo "$?:$(son)"; }

# $1 ad, $2 unit_test komutu, $3 shared_files JSON dizisi
depo() {
  R="$CALISMA/paket-O-$1-$(date +%s)-$$"; mkdir -p "$R"
  cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
  cd "$R" || exit 1
  git init -q -b main; git config user.email t@t; git config user.name t
  mkdir -p tests src kanit
  cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || { echo "FAIL $f"; rc=1; }; done; exit $rc
T
  UNIT_CMD="${2:-bash tests/run.sh}"; SHARED_JSON="${3:-[]}"
  /usr/bin/python3 - "$UNIT_CMD" "$SHARED_JSON" > manifest.json <<'PY'
import json, sys
print(json.dumps({
 "limits": {"max_load_1m": 999},
 "commands": {"build": "true", "lint": "true", "typecheck": "true",
              "unit_test": sys.argv[1], "integration_test": "true"},
 "required_commands": ["build", "lint", "typecheck", "unit_test"],
 "required_integration_commands": ["unit_test", "integration_test"],
 "shared_files": json.loads(sys.argv[2]),
 "protected_paths": ["tests/", "manifest.json", "kapi.sh", "entegrasyon.sh", "durum_yaz.sh", "aktif-moduller.txt"],
 "modules": {"M01": {"risk": "normal", "contract_version": "S-v1.0", "depends_on": [],
             "allowed_files": ["src/"], "test_file": "tests/M01.sh", "hidden_test_file": ""}}}, indent=1))
PY
  echo 'test "$(bash src/m.sh)" = 42' > tests/M01.sh
  echo 'echo 42' > src/m.sh; printf 'M01\n' > aktif-moduller.txt
  printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
  git add -A; git commit -qm taban
}

# $1 dal, $2 dosya, $3 icerik
teslim() {
  : > durum.tsv; git checkout -q -b "$1" main; printf '%s\n' "$3" > "$2"
  git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main
}

proje_teslim() {
  : > durum.tsv; git checkout -q -b o06 main; echo 'echo 42 # o06' > src/m.sh
  mkdir -p proj/App.xcodeproj; echo degisti > proj/App.xcodeproj/project.pbxproj
  git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main
}

echo "----- O01 SOZ diliminde birlesim manifesti"
depo soz-manifest
git checkout -q -b soz main
/usr/bin/python3 - <<'PY'
import json
m = json.load(open("manifest.json"))
m["modules"]["M02"] = {"risk": "normal", "contract_version": "S-v1.0", "depends_on": [],
                       "allowed_files": ["src/n/"], "test_file": "tests/M02.sh", "hidden_test_file": ""}
json.dump(m, open("manifest.json", "w"), indent=1)
PY
echo true > tests/M02.sh; printf 'M01\nM02\n' > aktif-moduller.txt
git add -A; git commit -qm soz; S=$(git rev-parse HEAD); git checkout -q main
./kapi.sh SOZ-xxx "$S" >/dev/null 2>&1
sonuc "O01a SOZ yeni modulu ve aktif listeyi ekler, kapi" "0:YESIL" "$?:$(son)"
printf 'KART\nTeslim_SHA: %s\nKARAR: UYGUN\n' "$S" > kanit/soz-kart.md
sonuc "O01b SOZ denetimi SOZ_V '-' ile" "0" "$(dy DENETIM SOZ-xxx UYGUN "$S" - 1/2 kanit/soz-kart.md)"
./entegrasyon.sh SOZ-xxx "$S" >/dev/null 2>&1
sonuc "O01c entegrasyon birlesim manifestindeki M02 ile" "0:BAGLANDI" "$?:$(son)"

echo "----- O02-O04 durum_yaz alanlari"
depo bilinmeyen-id; S=$(git rev-parse HEAD)
sonuc "O02 ISCI dal adini IS_ID olarak kullanamaz" "2" "$(dy ISCI is/M01-ozellik BITTI "$S" S-v1.0)"

depo sozlesme-alanlari; S=$(git rev-parse HEAD)
sonuc "O03a ISCI M01 yanlis SOZ_V" "2" "$(dy ISCI M01 BITTI "$S" S-v9.9)"
sonuc "O03b ISCI M01 manifest SOZ_V" "0" "$(dy ISCI M01 BITTI "$S" S-v1.0)"
sonuc "O03c SOZ kimligi icin manifest SOZ_V reddedilir" "2" "$(dy ISCI SOZ-a BITTI "$S" S-v1.0)"
sonuc "O03d SOZ kimligi icin '-' kabul edilir" "0" "$(dy ISCI SOZ-a BITTI "$S" -)"

depo kapi-surumu
teslim o04 src/m.sh 'echo 42 # o04'; ./kapi.sh M01 "$S" >/dev/null 2>&1
sonuc "O04 DENETIM son KAPI satirindan farkli SOZ_V" "2" "$(dy DENETIM M01 ATLANDI "$S" S-v2.0)"

echo "----- O05-O06 kapsam"
depo kanit-izni
: > durum.tsv; git checkout -q -b o05 main; echo 'echo 42 # o05' > src/m.sh
echo not > kanit/not.txt; git add src/m.sh; git add -f kanit/not.txt
git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main
sonuc "O05 izlenen kanit/not.txt ve src degisikligi" "0:YESIL" "$(kos)"

depo shared-yok
proje_teslim
sonuc "O06a shared_files yokken proje dosyasi KIRMIZI" "1:KIRMIZI" "$(kos)"
sonuc "O06b kapsam mesaji shared_files yonlendirmesi icerir" "evet" "$(grep -q 'shared_files' "$(kanit)" && echo evet || echo hayir)"
depo shared-var "bash tests/run.sh" '["proj/App.xcodeproj/"]'
proje_teslim
sonuc "O06c shared_files oneki proje dosyasina izin verir" "0:YESIL" "$(kos)"

echo "----- O07-O08 test sayimi"
depo gecen-sifir "printf 'test_ozet: gecen=0 kalan=0\\n'"
teslim o07 src/m.sh 'echo 42 # o07'
sonuc "O07a unit_test basarili ama gecen=0" "1:KIRMIZI" "$(kos)"
sonuc "O07b kanit gecen=0 nedenini icerir" "evet" "$(grep -q 'gecen=0' "$(kanit)" && echo evet || echo hayir)"
depo gecen-bir "printf 'test_ozet: gecen=1 kalan=0\\n'"
teslim o08 src/m.sh 'echo 42 # o08'
sonuc "O08 unit_test basarili ve gecen=1" "0:YESIL" "$(kos)"

echo "----- O09 kisisel ev yolu taramasi"
EV_ONEK="/Us""ers/"
EV_SAYI=0
for b in kapi.sh entegrasyon.sh durum_yaz.sh; do
  n="$(grep -c "$EV_ONEK" "$BETIK/$b" || true)"; EV_SAYI=$((EV_SAYI + n))
done
sonuc "O09a betiklerde literal kisisel ev yolu oneki yok" "0" "$EV_SAYI"
depo ev-silme
teslim o09 src/m.sh "rm -rf \"${EV_ONEK}ornek\""
sonuc "O09b eklenen kisisel ev dizini silme satiri KIRMIZI" "1:KIRMIZI" "$(kos)"

echo "-----"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
