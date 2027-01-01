#!/bin/bash
# Paket K: agac (ana is) / dal (is) / yaprak (adim) duzeni, is_agaci.sh (K-067)  (TenetBrain paket K)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/is_agaci.sh" ] || { echo "is_agaci.sh yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
unset KAPI_ANA_DAL KAPI_ANA_DAL_PROJE AKTIF_TESTLER

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
var() { [ -e "$1" ] && echo var || echo yok; }

R="$CALISMA/paket-K-$(date +%s)-$$/proje"; mkdir -p "$R"; cd "$R" || exit 1
A="$R-agaclar"
cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$BETIK/is_agaci.sh" .; chmod +x ./*.sh
git init -q -b main; git config user.email t@t; git config user.name t
mkdir -p tests src
cat > tests/run.sh <<'T'
#!/bin/bash
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || rc=1; done; exit $rc
T
echo 'test "$(bash src/m.sh)" = 42' > tests/M01.sh; echo 'echo 42' > src/m.sh; printf 'M01\n' > aktif-moduller.txt
cat > manifest.json <<'J'
{"limits":{"max_load_1m":999},"commands":{"unit_test":"bash tests/run.sh","integration_test":"true"},
 "required_commands":["unit_test"],"required_integration_commands":["unit_test","integration_test"],
 "protected_paths":["tests/","manifest.json","kapi.sh","entegrasyon.sh","durum_yaz.sh","is_agaci.sh","aktif-moduller.txt"],
 "modules":{"M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/"],"test_file":"tests/M01.sh","hidden_test_file":""}}}
J
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
git add -A; git commit -qm taban
MAIN0="$(git rev-parse main)"

echo "----- Agac (ana is)"
G="$(./is_agaci.sh agac ac V11 2>/dev/null | tail -1)"
sonuc "K01 agac: govde klasoru ve agac/V11 dali ana daldan" "$A/V11/govde:agac/V11:$MAIN0" "$G:$(git -C "$G" symbolic-ref --short HEAD 2>/dev/null):$(git rev-parse agac/V11 2>/dev/null)"
./is_agaci.sh agac ac V11 >/dev/null 2>&1; sonuc "K02 ayni agac ikinci kez" "2" "$?"
./is_agaci.sh dal ac YOK M01 >/dev/null 2>&1; sonuc "K03 agaci olmayan dal" "2" "$?"

echo "----- Dal (is) ve yapraklar"
D="$(./is_agaci.sh dal ac V11 M01 2>/dev/null | tail -1)"
sonuc "K04 dal: klasor <kok>-agaclar/<ANA>/<IS>, dal govdeden" "$A/V11/M01:dal/V11/M01:evet" "$D:$(git -C "$D" symbolic-ref --short HEAD 2>/dev/null):$( [ "$(git -C "$D" rev-parse HEAD)" = "$(git rev-parse agac/V11)" ] && echo evet || echo hayir)"
./is_agaci.sh dal ac V11 M01 >/dev/null 2>&1; sonuc "K05 ayni is icin ikinci dal klasoru" "2" "$?"
./is_agaci.sh dal ac V11 'M01;x' >/dev/null 2>&1; sonuc "K06 gecersiz IS" "2" "$?"
./is_agaci.sh dal ac V11 govde >/dev/null 2>&1; sonuc "K07 ayrilmis ad (govde)" "2" "$?"
( cd "$D" && echo 'echo 42 # yaprak 1' > src/m.sh && git commit -qam "yaprak: birinci" && echo 'echo 42 # yaprak 2' > src/m.sh && git commit -qam "yaprak: ikinci" )
S="$(git -C "$D" rev-parse HEAD)"
sonuc "K08 iki yaprak dalda iki commit" "2" "$(git -C "$D" rev-list --count agac/V11..HEAD)"
export KAPI_ANA_DAL=agac/V11
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "K09 dal teslimi govdeye gore kapidan gecer" "0:YESIL" "$?:$(son)"
./is_agaci.sh dal kapat V11 M01 >/dev/null 2>&1; sonuc "K10 BAGLANDI olmadan dal kapatilmaz" "2" "$?"
DN="$(./is_agaci.sh denetim ac V11 M01 "$S" 2>/dev/null | tail -1)"
sonuc "K11 denetim klasoru teslim SHA'sinda ayrik" "$A/V11/DENETIM-M01:$S:ayrik" "$DN:$(git -C "$DN" rev-parse HEAD 2>/dev/null):$(git -C "$DN" symbolic-ref -q HEAD >/dev/null && echo dalda || echo ayrik)"
./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "K12 entegrasyon dali govdeye baglar" "0:BAGLANDI" "$?:$(son)"
sonuc "K13 govde teslimi iceriyor, govde klasoru guncel ve temiz, main ayni" "evet:evet:$MAIN0" "$(git merge-base --is-ancestor "$S" agac/V11 && echo evet || echo hayir):$( [ "$(git -C "$G" rev-parse HEAD)" = "$(git rev-parse agac/V11)" ] && [ -z "$(git -C "$G" status --porcelain)" ] && echo evet || echo hayir):$(git rev-parse main)"
unset KAPI_ANA_DAL
./is_agaci.sh agac bitir V11 --onay >/dev/null 2>&1; sonuc "K14 acik dal varken agac bitmez" "2" "$?"
echo kirli > "$D/src/yeni.sh"
./is_agaci.sh dal kapat V11 M01 >/dev/null 2>&1; sonuc "K15 kirli dal klasoru kapatilmaz" "2:var" "$?:$(var "$D")"
rm "$D/src/yeni.sh"
./is_agaci.sh dal kapat V11 M01 >/dev/null 2>&1; RC=$?
sonuc "K16 BAGLANDI sonrasi dal kapanir, git dali korunur" "0:yok:var" "$RC:$(var "$D"):$(git rev-parse --verify -q refs/heads/dal/V11/M01 >/dev/null && echo var || echo yok)"
./is_agaci.sh denetim kapat V11 M01 >/dev/null 2>&1; sonuc "K17 denetim klasoru kapanir" "0:yok" "$?:$(var "$DN")"
SZ="$(./is_agaci.sh dal ac V11 SOZ-02 2>/dev/null | tail -1)"
sonuc "K18 sozlesme dilimi de bir dal" "dal/V11/SOZ-02" "$(git -C "$SZ" symbolic-ref --short HEAD 2>/dev/null)"
./is_agaci.sh dal kapat V11 SOZ-02 --zorla >/dev/null 2>&1; sonuc "K19 --zorla ile BAGLANDI olmayan dal kapanir" "0" "$?"

echo "----- Agacin bitmesi"
./is_agaci.sh agac bitir V11 >/dev/null 2>&1; sonuc "K20 onaysiz agac bitmez" "2" "$?"
./is_agaci.sh agac bitir V11 --onay >/dev/null 2>&1; RC=$?
sonuc "K21 onayla agac biter: main govdeye ilerler, govde klasoru kalkar" "0:evet:yok:temiz" "$RC:$( [ "$(git rev-parse main)" = "$(git rev-parse agac/V11)" ] && echo evet || echo hayir):$(var "$G"):$( [ -z "$(git status --porcelain --untracked-files=no)" ] && echo temiz || echo kirli)"
G2="$(./is_agaci.sh agac ac V12 2>/dev/null | tail -1)"
echo 'not' > not.txt; git add not.txt; git commit -qm "main ilerledi"
./is_agaci.sh agac bitir V12 --onay >/dev/null 2>&1; sonuc "K22 ana dal ilerlediyse agac bitmez" "2:var" "$?:$(var "$G2")"
sonuc "K23 liste agac yapisini gosterir" "V12/govde" "$(./is_agaci.sh liste | awk '{print $1}')"

echo "----- Yalniz agacta tanimli modul (ana dal bildirilmeden kayit)"
modul_ekle() { ( cd "$1" && python3 - <<'PY'
import json
m = json.load(open("manifest.json")); m["modules"]["M50"] = dict(m["modules"]["M01"], contract_version="S-v2.0")
json.dump(m, open("manifest.json", "w"))
PY
git commit -qam "M50 sozlesmesi" ); }
modul_ekle "$G2"
./durum_yaz.sh TALIMAT M50 GOREV - S-v2.0 - - "k24" >/dev/null 2>&1; sonuc "K24 modul tek agacta: KAPI_ANA_DAL olmadan kayit yazilir" "0:GOREV" "$?:$(son)"
./durum_yaz.sh TALIMAT M99 GOREV - S-v2.0 - - "k25" >/dev/null 2>&1; sonuc "K25 hicbir yerde olmayan modul reddedilir" "2" "$?"
G3="$(./is_agaci.sh agac ac V13 2>/dev/null | tail -1)"; modul_ekle "$G3"
./durum_yaz.sh TALIMAT M50 GOREV - S-v2.0 - - "k26" >/dev/null 2>&1; sonuc "K26 modul iki agacta: belirsiz, RED" "2" "$?"
KAPI_ANA_DAL=agac/V13 ./durum_yaz.sh TALIMAT M50 GOREV - S-v2.0 - - "k27" >/dev/null 2>&1; sonuc "K27 ana dal bildirilince yazilir" "0" "$?"

echo "-----"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
