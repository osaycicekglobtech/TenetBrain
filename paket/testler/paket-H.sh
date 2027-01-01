#!/bin/bash
# Paket H: ortam temizligi (clean_env, K-064), daraltilmis AWS sir deseni, ana dal adli BAGLANDI notu
# (PILOT pilot dersleri 2, 7, 12; TenetBrain paket H)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
unset KAPI_ANA_DAL AKTIF_TESTLER PILOT_X DIGER_X

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
son_not() { tail -1 durum.tsv | cut -f11; }
kanit() { ls -t kanit/M01-kapi-* | head -1; }

# $1 ad, $2 build komutu, $3 integration_test komutu, $4 clean_env JSON dizisi, $5 ana dal
depo() {
  R="$CALISMA/paket-H-$1-$(date +%s)-$$"; mkdir -p "$R"
  cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
  cd "$R" || exit 1
  git init -q -b main; git config user.email t@t; git config user.name t
  mkdir -p tests src
  cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || { echo "FAIL $f"; rc=1; }; done; exit $rc
T
  /usr/bin/python3 - "$2" "$3" "$4" > manifest.json <<'PY'
import json, sys
print(json.dumps({
 "limits": {"max_load_1m": 999},
 "commands": {"build": sys.argv[1], "lint": "true", "typecheck": "true",
              "unit_test": "bash tests/run.sh", "integration_test": sys.argv[2]},
 "required_commands": ["build", "lint", "typecheck", "unit_test"],
 "required_integration_commands": ["unit_test", "integration_test"],
 "clean_env": json.loads(sys.argv[3]),
 "protected_paths": ["tests/", "manifest.json", "kapi.sh", "entegrasyon.sh", "durum_yaz.sh", "aktif-moduller.txt"],
 "modules": {"M01": {"risk": "normal", "contract_version": "S-v1.0", "depends_on": [],
             "allowed_files": ["src/"], "test_file": "tests/M01.sh", "hidden_test_file": ""}}}, indent=1))
PY
  echo 'test "$(bash src/m.sh)" = 42' > tests/M01.sh
  echo 'echo 42' > src/m.sh; printf 'M01\n' > aktif-moduller.txt
  printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
  git add -A; git commit -qm taban
  if [ "$5" != "main" ]; then git branch "$5"; fi
}
# $1 dal, $2 taban dal, $3 dosya, $4 icerik
teslim() { git checkout -q -b "$1" "$2"; printf '%s\n' "$4" > "$3"; git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main; }
onayla() { ./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1; }

echo "===== Dal basina test portu"
depo port 'test "$TENETBRAIN_PORT" -ge 20000 && test "$TENETBRAIN_PORT" -lt 40000' 'true' '[]' main
teslim p1 main src/m.sh 'echo 42 # p1'
( unset TENETBRAIN_PORT; ./kapi.sh M01 "$S" >/dev/null 2>&1 ); sonuc "H00 kapi TENETBRAIN_PORT verir (20000-39999)" "0:YESIL" "$?:$(son)"
( TENETBRAIN_PORT=4311 ./kapi.sh M01 "$S" >/dev/null 2>&1 ); sonuc "H00b disaridan verilen port korunur" "1:KIRMIZI" "$?:$(son)"

echo "===== Kabuktan sizan degiskenler (K-064)"
depo env 'test -z "${AKTIF_TESTLER:-}" && test -z "${PILOT_X:-}" && test -z "${DIGER_X:-}"' \
  'test -z "${PILOT_X:-}" && test -n "${AKTIF_TESTLER:-}"' '["PILOT_X","AKTIF_TESTLER"]' main
teslim e1 main src/m.sh 'echo 42 # e1'
AKTIF_TESTLER="tests/pasif.sh" ./kapi.sh M01 "$S" >/dev/null 2>&1
sonuc "H01 kabukta AKTIF_TESTLER varken kapi (entegrasyon degiskeni)" "0:YESIL" "$?:$(son)"
: > durum.tsv; PILOT_X=1 ./kapi.sh M01 "$S" >/dev/null 2>&1
sonuc "H02 clean_env'deki proje degiskeni kabukta varken kapi" "0:YESIL" "$?:$(son)"
sonuc "H03 kanitta Temizlenen_ortam satiri" "evet" "$(grep -q '^Temizlenen_ortam: .*PILOT_X' "$(kanit)" && echo evet || echo hayir)"
: > durum.tsv; DIGER_X=1 ./kapi.sh M01 "$S" >/dev/null 2>&1
sonuc "H04 kontrol: listede olmayan degisken sizar" "1:KIRMIZI" "$?:$(son)"
: > durum.tsv; ./kapi.sh M01 "$S" >/dev/null 2>&1; onayla
PILOT_X=1 ./entegrasyon.sh M01 "$S" >/dev/null 2>&1
sonuc "H05 entegrasyon: clean_env temizlenir, AKTIF_TESTLER verilir" "0:BAGLANDI" "$?:$(son)"
sonuc "H06 BAGLANDI notu ana dal adini tasir (main)" "Yeni main" "$(son_not | cut -d: -f1)"

echo "===== Gecersiz clean_env"
for c in 'PATH:["PATH"]' 'KAPI_:["KAPI_GIZLI_KOK"]' 'ad:["A-B"]' 'tip:"PILOT_X"'; do
  depo "g-${c%%:*}" true true "${c#*:}" main
  teslim g main src/m.sh 'echo 42 # g'
  ./kapi.sh M01 "$S" >/dev/null 2>&1
  sonuc "H07 gecersiz clean_env (${c%%:*}), kapi" "2:HATA" "$?:$(son)"
done

echo "===== clean_env kural kaymasi ve ana dal notu"
depo kay true true '["PILOT_X"]' pilot
export KAPI_ANA_DAL=pilot
teslim k1 pilot src/m.sh 'echo 42 # k1'
./kapi.sh M01 "$S" >/dev/null 2>&1; onayla
K=$(git rev-parse pilot); git checkout -q pilot
/usr/bin/python3 -c 'import json;m=json.load(open("manifest.json"));m["clean_env"]=[];json.dump(m,open("manifest.json","w"),indent=1)'
git commit -qam kural; git checkout -q main
./entegrasyon.sh M01 "$S" >/dev/null 2>&1
sonuc "H08 YESIL sonrasi clean_env degisti (K-061)" "2:HATA" "$?:$(son)"
git branch -f pilot "$K"
: > durum.tsv; ./kapi.sh M01 "$S" >/dev/null 2>&1; onayla
./entegrasyon.sh M01 "$S" >/dev/null 2>&1
sonuc "H09 pilot dalina baglama" "0:BAGLANDI" "$?:$(son)"
sonuc "H10 BAGLANDI notu ana dal adini tasir (pilot)" "Yeni pilot" "$(son_not | cut -d: -f1)"
unset KAPI_ANA_DAL

echo "===== AWS sir deseni"
depo aws true true '[]' main
teslim a1 main src/m.sh 'echo 42 # aws_secret_access_key = os.environ["AWS_SECRET"]'
./kapi.sh M01 "$S" >/dev/null 2>&1
sonuc "H11 yalniz ad gecen satir (deger yok)" "0:YESIL" "$?:$(son)"
: > durum.tsv; teslim a2 main src/m.sh 'echo 42 # aws_secret_access_key=abcdEFGHijklMNOPqrstUVWXyz0123456789ABCD'
./kapi.sh M01 "$S" >/dev/null 2>&1
sonuc "H12 40 karakterlik deger atanmis satir" "1:KIRMIZI" "$?:$(son)"
: > durum.tsv; teslim a3 main src/m.sh "echo 42 # aws_secret_access_key: 'abcdEFGHijklMNOPqrstUVWXyz0123456789ABCD'"
./kapi.sh M01 "$S" >/dev/null 2>&1
sonuc "H13 tirnakli 40 karakterlik deger" "1:KIRMIZI" "$?:$(son)"

echo "-----"
echo "kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ') ; worktree: $(git worktree list | wc -l | tr -d ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
