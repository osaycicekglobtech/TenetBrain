#!/bin/bash
# Paket M: seviyeye gore kapi ve entegrasyon (required_commands_yaprak, K-069)  (TenetBrain paket M)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/is_agaci.sh" ] || { echo "betikler yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
unset KAPI_ANA_DAL KAPI_ANA_DAL_PROJE AKTIF_TESTLER

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
kanit() { ls -t kanit/"$1"-kapi-* | head -1; }

# $1 ad; EK: manifest uzerine yazilacak JSON
kur() {
  R="$CALISMA/paket-M-$1-$(date +%s)-$$/proje"; mkdir -p "$R"; cd "$R" || exit 1
  cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$BETIK/is_agaci.sh" .; chmod +x ./*.sh
  git init -q -b main; git config user.email t@t; git config user.name t
  mkdir -p tests src
  printf '#!/bin/bash\nif [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi\nrc=0; for f in $L; do bash "$f" || rc=1; done; exit $rc\n' > tests/run.sh
  echo 'test "$(bash src/a.sh)" = 42' > tests/M01.sh; echo 'echo 42' > src/a.sh; : > aktif-moduller.txt
  EK="$EK" /usr/bin/python3 - > manifest.json <<'PY'
import json, os
m = {"limits": {"max_load_1m": 999},
     "commands": {"build": "false", "lint": "true", "typecheck": "true", "unit_test": "bash tests/run.sh", "integration_test": "false"},
     "required_commands": ["build", "lint", "typecheck", "unit_test"],
     "required_integration_commands": ["unit_test", "integration_test"],
     "protected_paths": ["tests/", "manifest.json", "kapi.sh", "entegrasyon.sh", "durum_yaz.sh", "is_agaci.sh", "aktif-moduller.txt"],
     "modules": {"M01": {"risk": "normal", "contract_version": "S-v1.0", "depends_on": [], "allowed_files": ["src/"], "test_file": "tests/M01.sh", "hidden_test_file": ""}}}
m.update(json.loads(os.environ["EK"]))
print(json.dumps(m, indent=1))
PY
  printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
  git add -A; git commit -qm taban
  ./is_agaci.sh agac ac V >/dev/null 2>&1; ./is_agaci.sh dal ac V M01 >/dev/null 2>&1
  Y="$(./is_agaci.sh yaprak ac V M01 a 2>/dev/null | tail -1)"
}
teslim() { ( cd "$Y" && printf '%s\n' "$1" > src/a.sh && git commit -qam yaprak ); S="$(git -C "$Y" rev-parse HEAD)"; }
# build ve integration_test "false": tam seviyede kosarlarsa teslim duser

echo "----- Yaprak seviyesi tanimli"
EK='{"required_commands_yaprak":["lint"],"required_integration_commands_yaprak":["unit_test"]}' kur seviye
teslim 'echo 42 # a'
KAPI_ANA_DAL=dal/V/M01 ./kapi.sh M01.a "$S" >/dev/null 2>&1; sonuc "M01 yaprakta build kosmaz (tam seviyede duserdi), YESIL" "0:YESIL" "$?:$(son)"
sonuc "M02 kanitta seviye ve NOT_RUN satiri" "evet:evet" "$(grep -qx 'Seviye: yaprak' "$(kanit M01.a)" && echo evet || echo hayir):$(grep -q -- '--- build: NOT_RUN (yaprak seviyesi' "$(kanit M01.a)" && echo evet || echo hayir)"
./durum_yaz.sh DENETIM M01.a ATLANDI "$S" S-v1.0 >/dev/null 2>&1
KAPI_ANA_DAL=dal/V/M01 ./entegrasyon.sh M01.a "$S" >/dev/null 2>&1; sonuc "M03 yaprak entegrasyonunda integration_test kosmaz, BAGLANDI" "0:BAGLANDI" "$?:$(son)"
SD="$(git rev-parse dal/V/M01)"
KAPI_ANA_DAL=agac/V ./kapi.sh M01 "$SD" >/dev/null 2>&1; sonuc "M04 dal teslimi tam seviyede: build kosar ve duser" "1:KIRMIZI" "$?:$(son)"
Y2="$(./is_agaci.sh yaprak ac V M01 b 2>/dev/null | tail -1)"; ( cd "$Y2" && echo 'echo 41' > src/a.sh && git commit -qam y ); S2="$(git -C "$Y2" rev-parse HEAD)"
KAPI_ANA_DAL=dal/V/M01 ./kapi.sh M01.b "$S2" >/dev/null 2>&1; sonuc "M05 yaprakta modul testi her zaman kosar (yanlis cikti KIRMIZI)" "1:KIRMIZI" "$?:$(son)"

echo "----- Alan yok: eski davranis"
EK='{}' kur eski
teslim 'echo 42 # a'
KAPI_ANA_DAL=dal/V/M01 ./kapi.sh M01.a "$S" >/dev/null 2>&1; sonuc "M06 alan yoksa yaprakta da tam kontrol (build duser)" "1:KIRMIZI" "$?:$(son)"

echo "----- Gecersiz alan ve kural kaymasi"
EK='{"required_commands_yaprak":"lint"}' kur gecersiz
teslim 'echo 42 # a'
KAPI_ANA_DAL=dal/V/M01 ./kapi.sh M01.a "$S" >/dev/null 2>&1; sonuc "M07 required_commands_yaprak liste degilse HATA" "2:HATA" "$?:$(son)"
EK='{"required_commands_yaprak":["lint"],"required_integration_commands_yaprak":["unit_test"]}' kur kayma
teslim 'echo 42 # a'
KAPI_ANA_DAL=dal/V/M01 ./kapi.sh M01.a "$S" >/dev/null 2>&1
./durum_yaz.sh DENETIM M01.a ATLANDI "$S" S-v1.0 >/dev/null 2>&1
D="$R-agaclar/V/M01"
( cd "$D" && /usr/bin/python3 -c 'import json;m=json.load(open("manifest.json"));m["required_commands_yaprak"]=["lint","build"];json.dump(m,open("manifest.json","w"),indent=1)' && git commit -qam kural )
KAPI_ANA_DAL=dal/V/M01 ./entegrasyon.sh M01.a "$S" >/dev/null 2>&1; sonuc "M08 YESIL sonrasi required_commands_yaprak degisti (K-061)" "2:HATA" "$?:$(son)"

echo "-----"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
