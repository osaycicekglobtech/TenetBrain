#!/bin/bash
# Paket I: ortam hatasi desenleri (env_error_patterns, K-065), TEST_SAYISI kaydi, sir taramasinin tek kosusu
# (PILOT pilotunun son dersleri: K-016 ve PILOT kapi.sh yerel duzeltmeleri; TenetBrain paket I)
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
son_tur() { tail -1 durum.tsv | cut -f8; }
kanit() { ls -t kanit/M01-kapi-* | head -1; }

# $1 ad; EK ortam degiskeni: manifest uzerine yazilacak JSON nesnesi
depo() {
  R="$CALISMA/paket-I-$1-$(date +%s)-$$"; mkdir -p "$R"
  cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
  cd "$R" || exit 1
  git init -q -b main; git config user.email t@t; git config user.name t
  mkdir -p tests src
  cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; n=0; k=0
for f in $L; do n=$((n + 1)); bash "$f" || { echo "FAIL $f"; rc=1; k=$((k + 1)); }; done
[ -f src/ozet ] && echo "test_ozet: gecen=$((n - k)) kalan=$k atlanan=0 kaynak=log"
exit $rc
T
  EK="${EK:-{\}}" /usr/bin/python3 - > manifest.json <<'PY'
import json, os
m = {
 "limits": {"max_load_1m": 999},
 "commands": {"build": "true", "lint": "true", "typecheck": "true",
              "unit_test": "bash tests/run.sh", "integration_test": "true"},
 "required_commands": ["build", "lint", "typecheck", "unit_test"],
 "required_integration_commands": ["unit_test", "integration_test"],
 "env_error_patterns": ["failed preflight checks", "Failed to (install|launch) the test runner"],
 "protected_paths": ["tests/", "manifest.json", "kapi.sh", "entegrasyon.sh", "durum_yaz.sh", "aktif-moduller.txt"],
 "modules": {"M01": {"risk": "normal", "contract_version": "S-v1.0", "depends_on": [],
             "allowed_files": ["src/"], "test_file": "tests/M01.sh", "hidden_test_file": ""}}}
for k, v in json.loads(os.environ["EK"]).items():
    if k == "commands": m["commands"].update(v)
    else: m[k] = v
print(json.dumps(m, indent=1))
PY
  echo 'test "$(bash src/m.sh)" = 42' > tests/M01.sh
  echo 'echo 42' > src/m.sh; printf 'M01\n' > aktif-moduller.txt
  printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
  git add -A; git commit -qm taban
}
# $1 dal, $2 dosya, $3 icerik (src/ altinda birden cok dosya: "dosya=icerik;dosya=icerik")
teslim() { git checkout -q -b "$1" main; printf '%s\n' "$3" > "$2"; git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main; }
onayla() { ./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1; }

echo "----- Ortam hatasi desenleri (K-065)"
BOZUK="$CALISMA/ortam-bozuk-$$"; touch "$BOZUK"
EK="{\"commands\":{\"unit_test\":\"test ! -f $BOZUK || { echo 'Application failed preflight checks' >&2; exit 1; }; bash tests/run.sh\"}}" depo ortam
teslim o1 src/m.sh 'echo 42 # o1'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I01 gercek ortam hatasi (depo disi), kapi" "2:HATA" "$?:$(son)"
sonuc "I01b ortam dogrulamasi tabanda kostu ve eslesti" "evet" "$(grep -q '^ortam_dogrulama: desen tabanda da eslesti' "$(kanit)" && echo evet || echo hayir)"
rm -f "$BOZUK"
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I02 ortam duzelince ayni teslim tur 1 sayilir" "0:YESIL:1/2" "$?:$(son):$(son_tur)"
: > durum.tsv; teslim o4 src/m.sh 'echo "Application failed preflight checks" >&2; exit 1'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I02b isci deseni kendi kodunda basar, kapi (PILOT2)" "1:KIRMIZI" "$?:$(son)"
EK='{"commands":{"build":"test ! -f src/hata || { cat src/hata; exit 1; }"}}' depo ortam-build
teslim o5 src/hata 'error MSB4036: Application failed preflight checks'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I02c isci derleme ciktisina desen yazar (csproj Error)" "1:KIRMIZI" "$?:$(son)"
sonuc "I02d tur saydi" "1/2" "$(son_tur)"
: > durum.tsv; teslim o2 src/m.sh 'echo 41'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I03 kontrol: desene uymayan test hatasi" "1:KIRMIZI" "$?:$(son)"

EK='{"commands":{"integration_test":"test -f src/ent_ok || { echo \"Failed to launch the test runner\"; exit 1; }"}}' depo ent
teslim e1 src/m.sh 'echo 42 # e1'
./kapi.sh M01 "$S" >/dev/null 2>&1; onayla
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "I04 desene uyan birlesik hata, entegrasyon" "2:HATA" "$?:$(son)"
EK='{"commands":{"integration_test":"test -f src/ent_ok"}}' depo ent2
teslim e2 src/m.sh 'echo 42 # e2'
./kapi.sh M01 "$S" >/dev/null 2>&1; onayla
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "I05 kontrol: desene uymayan birlesik hata" "1:RET" "$?:$(son)"
EK='{"commands":{"integration_test":"test ! -f src/ent_hata || { cat src/ent_hata; exit 1; }"}}' depo ent3
teslim e3 src/ent_hata 'Failed to launch the test runner'
./kapi.sh M01 "$S" >/dev/null 2>&1; onayla
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "I05b isci birlesik ciktiya desen yazar, entegrasyon" "1:RET" "$?:$(son)"

echo "----- Gecersiz env_error_patterns"
for c in 'regex:["((((((x"]' 'kisa:["ab"]' 'tip:"failed preflight"'; do
  EK="{\"env_error_patterns\": ${c#*:}}" depo "g-${c%%:*}"
  teslim g src/m.sh 'echo 42 # g'
  ./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I06 gecersiz desen (${c%%:*}), kapi" "2:HATA" "$?:$(son)"
done

echo "----- Kural kaymasi"
EK='{}' depo kay
teslim k1 src/m.sh 'echo 42 # k1'
./kapi.sh M01 "$S" >/dev/null 2>&1; onayla
/usr/bin/python3 -c 'import json;m=json.load(open("manifest.json"));m["env_error_patterns"]=["herhangi bir sey"];json.dump(m,open("manifest.json","w"),indent=1)'
git commit -qam kural
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "I07 YESIL sonrasi env_error_patterns degisti (K-061)" "2:HATA" "$?:$(son)"

echo "----- TEST_SAYISI kaydi"
EK='{}' depo sayi
git checkout -q -b t1 main; echo 'echo 42 # t1' > src/m.sh; touch src/ozet; git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I08 test_ozet satiri kanita TEST_SAYISI olarak yazilir" "TEST_SAYISI: gecen=1 kalan=0" "$(grep '^TEST_SAYISI' "$(kanit)" | tail -1)"
: > durum.tsv; teslim t2 src/m.sh 'echo 42 # t2'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I09 test_ozet yoksa NOT_RUN" "evet" "$(grep -q '^TEST_SAYISI: NOT_RUN' "$(kanit)" && echo evet || echo hayir)"

echo "----- Sir taramasi zorunlu listede"
SAY="$CALISMA/sayac-$$.txt"; : > "$SAY"
EK="{\"commands\":{\"secret_scan\":\"echo s >> $SAY\"},\"required_commands\":[\"build\",\"lint\",\"typecheck\",\"unit_test\",\"secret_scan\"],\"required_integration_commands\":[\"unit_test\",\"integration_test\",\"secret_scan\"]}" depo sir
teslim s1 src/m.sh 'echo 42 # s1'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I10 zorunlu secret_scan, kapi" "0:YESIL" "$?:$(son)"
sonuc "I11 kapida secret_scan bir kez kostu" "1" "$(wc -l < "$SAY" | tr -d ' ')"
: > "$SAY"; onayla
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "I12 zorunlu secret_scan, entegrasyon" "0:BAGLANDI" "$?:$(son)"
sonuc "I13 entegrasyonda secret_scan bir kez kostu" "1" "$(wc -l < "$SAY" | tr -d ' ')"
EK='{"commands":{"secret_scan":"exit 2"},"required_commands":["build","lint","typecheck","unit_test","secret_scan"]}' depo sir2
teslim s2 src/m.sh 'echo 42 # s2'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I14 zorunlu secret_scan calismadi (kod 2)" "2:HATA" "$?:$(son)"
EK='{"required_commands":["build","lint","typecheck","unit_test","secret_scan"]}' depo sir3
teslim s3 src/m.sh 'echo 42 # s3'
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "I15 zorunlu secret_scan manifestte tanimsiz" "2:HATA" "$?:$(son)"

echo "-----"
echo "kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ') ; worktree: $(git worktree list | wc -l | tr -d ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
