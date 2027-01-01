#!/bin/bash
# Paket L: uc seviyeli kontrol (yaprak -> dal -> govde -> main), yaprak kimligi <MODUL>.<YAPRAK> (K-068)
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
son_id() { tail -1 durum.tsv | cut -f3; }
var() { [ -e "$1" ] && echo var || echo yok; }

R="$CALISMA/paket-L-$(date +%s)-$$/proje"; mkdir -p "$R"; cd "$R" || exit 1
A="$R-agaclar"
cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$BETIK/is_agaci.sh" .; chmod +x ./*.sh
git init -q -b main; git config user.email t@t; git config user.name t
mkdir -p tests src/m1 src/m2
cat > tests/run.sh <<'T'
#!/bin/bash
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || rc=1; done; exit $rc
T
echo 'test "$(bash src/m1/a.sh)" = 42' > tests/M01.sh
echo 'test "$(bash src/m2/a.sh)" = 7' > tests/M02.sh
echo 'echo 42' > src/m1/a.sh; echo 'echo 7' > src/m2/a.sh; : > aktif-moduller.txt
cat > manifest.json <<'J'
{"limits":{"max_load_1m":999},"commands":{"unit_test":"bash tests/run.sh","integration_test":"true"},
 "required_commands":["unit_test"],"required_integration_commands":["unit_test","integration_test"],
 "protected_paths":["tests/","manifest.json","kapi.sh","entegrasyon.sh","durum_yaz.sh","is_agaci.sh","aktif-moduller.txt"],
 "modules":{
  "M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/m1/"],"test_file":"tests/M01.sh","hidden_test_file":""},
  "M02":{"risk":"kritik","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/m2/"],"test_file":"tests/M02.sh","hidden_test_file":""}}}
J
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
git add -A; git commit -qm taban
MAIN0="$(git rev-parse main)"
yaprak_teslim() { # $1 klasor, $2 dosya, $3 icerik
  ( cd "$1" && printf '%s\n' "$3" > "$2" && git add -A && git commit -qm "yaprak" ); S="$(git -C "$1" rev-parse HEAD)"; }

./is_agaci.sh agac ac V >/dev/null 2>&1
DM1="$(./is_agaci.sh dal ac V M01 2>/dev/null | tail -1)"

echo "----- Yaprak acma"
YA="$(./is_agaci.sh yaprak ac V M01 a 2>/dev/null | tail -1)"
sonuc "L01 yaprak klasoru <ANA>/<IS>.<Y>, dal yaprak/V/M01/a, dalin ucundan" "$A/V/M01.a:yaprak/V/M01/a:evet" "$YA:$(git -C "$YA" symbolic-ref --short HEAD 2>/dev/null):$( [ "$(git -C "$YA" rev-parse HEAD)" = "$(git rev-parse dal/V/M01)" ] && echo evet || echo hayir)"
./is_agaci.sh yaprak ac V M01 a.b >/dev/null 2>&1; R1=$?
./is_agaci.sh dal ac V M0.1 >/dev/null 2>&1; R2=$?
./is_agaci.sh yaprak ac V YOK a >/dev/null 2>&1; R3=$?
sonuc "L02 noktali yaprak ve is adi, dali olmayan yaprak reddedilir" "2:2:2" "$R1:$R2:$R3"

echo "----- Yapraktan dala (KAPI_ANA_DAL=dal/V/M01)"
export KAPI_ANA_DAL=dal/V/M01
yaprak_teslim "$YA" src/m1/a.sh 'echo 42 # a'; SA="$S"
./kapi.sh M01.a "$SA" >/dev/null 2>&1; sonuc "L03 yaprak kapidan gecer, kayit yaprak kimligiyle" "0:YESIL:M01.a" "$?:$(son):$(son_id)"
./kapi.sh 'M01.a.b' "$SA" >/dev/null 2>&1; sonuc "L04 cift noktali kimlik kapida reddedilir" "2" "$?"
./durum_yaz.sh DENETIM M01.a ATLANDI "$SA" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01.a "$SA" >/dev/null 2>&1; sonuc "L05 dal entegrasyonu yapragi dala baglar" "0:BAGLANDI" "$?:$(son)"
sonuc "L06 dal yapragi iceriyor, dal klasoru guncel, aktif liste degismedi" "evet:evet:bos" "$(git merge-base --is-ancestor "$SA" dal/V/M01 && echo evet || echo hayir):$( [ "$(git -C "$DM1" rev-parse HEAD)" = "$(git rev-parse dal/V/M01)" ] && echo evet || echo hayir):$( [ -s "$DM1/aktif-moduller.txt" ] && echo dolu || echo bos)"
sonuc "L07 entegrasyon yapragin modul testini kostu" "evet" "$(grep -q 'Yaprak testi birlesik testlere eklendi: tests/M01.sh' "$(ls -t kanit/M01.a-entegrasyon-* | head -1)" && echo evet || echo hayir)"

YB="$(./is_agaci.sh yaprak ac V M01 b 2>/dev/null | tail -1)"
yaprak_teslim "$YB" src/m1/a.sh 'echo 41'
./kapi.sh M01.b "$S" >/dev/null 2>&1; R1="$?:$(son)"
yaprak_teslim "$YB" src/m1/a.sh 'echo 40'
./kapi.sh M01.b "$S" >/dev/null 2>&1; R2="$?:$(son)"
sonuc "L08 yaprakta iki hata: KIRMIZI sonra ESCALATE" "1:KIRMIZI|1:ESCALATE" "$R1|$R2"
./durum_yaz.sh DENETIM M01.b ATLANDI "$S" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01.b "$S" >/dev/null 2>&1; sonuc "L09 ESCALATE olan yaprak baglanamaz" "1:RET" "$?:$(son)"
YC="$(./is_agaci.sh yaprak ac V M01 c 2>/dev/null | tail -1)"
yaprak_teslim "$YC" src/m1/c.sh 'echo c'; SC="$S"
./kapi.sh M01.c "$SC" >/dev/null 2>&1; R1="$?:$(son)"
./durum_yaz.sh DENETIM M01.c ATLANDI "$SC" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01.c "$SC" >/dev/null 2>&1
sonuc "L10 baska yapragin ESCALATE'i bu yapragi engellemez" "0:YESIL|0:BAGLANDI" "$R1|$?:$(son)"

echo "----- Kritik modul yapragi"
export KAPI_ANA_DAL=dal/V/M02
unset KAPI_ANA_DAL; DM2="$(./is_agaci.sh dal ac V M02 2>/dev/null | tail -1)"; YK="$(./is_agaci.sh yaprak ac V M02 k 2>/dev/null | tail -1)"
export KAPI_ANA_DAL=dal/V/M02
yaprak_teslim "$YK" src/m2/a.sh 'echo 7 # k'; SK="$S"
./kapi.sh M02.k "$SK" >/dev/null 2>&1
./durum_yaz.sh DENETIM M02.k ATLANDI "$SK" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M02.k "$SK" >/dev/null 2>&1; sonuc "L11 kritik modul yapragi denetimsiz (ATLANDI) baglanamaz" "1:RET" "$?:$(son)"
unset KAPI_ANA_DAL

echo "----- Kapanislar"
./is_agaci.sh dal kapat V M01 --zorla >/dev/null 2>&1; sonuc "L12 acik yapragi olan dal kapanmaz (--zorla ile de)" "2" "$?"
./is_agaci.sh yaprak kapat V M01 b >/dev/null 2>&1; R1=$?
./is_agaci.sh yaprak kapat V M01 b --zorla >/dev/null 2>&1; R2=$?
./is_agaci.sh yaprak kapat V M01 a >/dev/null 2>&1; R3=$?
./is_agaci.sh yaprak kapat V M01 c >/dev/null 2>&1; R4=$?
sonuc "L13 bagli olmayan yaprak kapanmaz, --zorla ve bagli yapraklar kapanir" "2:0:0:0" "$R1:$R2:$R3:$R4"
./is_agaci.sh yaprak kapat V M02 k --zorla >/dev/null 2>&1

echo "----- Daldan govdeye (KAPI_ANA_DAL=agac/V)"
export KAPI_ANA_DAL=agac/V
SD="$(git rev-parse dal/V/M01)"
./kapi.sh M01 "$SD" >/dev/null 2>&1; sonuc "L14 dal teslimi govdeye gore kapidan gecer (aktif liste dokunulmamis)" "0:YESIL:M01" "$?:$(son):$(son_id)"
./durum_yaz.sh DENETIM M01 ATLANDI "$SD" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$SD" >/dev/null 2>&1; sonuc "L15 gövde entegrasyonu dali govdeye baglar" "0:BAGLANDI" "$?:$(son)"
sonuc "L16 govdede aktif liste modulu (yapragi degil) icerir" "M01" "$(git show agac/V:aktif-moduller.txt | tr '\n' ' ' | sed 's/ $//')"
unset KAPI_ANA_DAL
./is_agaci.sh dal kapat V M01 >/dev/null 2>&1; R1=$?
./is_agaci.sh dal kapat V M02 --zorla >/dev/null 2>&1
sonuc "L17 butun yapraklar kapaninca dal kapanir" "0:yok" "$R1:$(var "$DM1")"

echo "----- Govdeden main'e"
./is_agaci.sh agac bitir V --onay >/dev/null 2>&1; RC=$?
sonuc "L18 onayla agac biter, main teslimleri icerir" "0:evet:evet" "$RC:$(git merge-base --is-ancestor "$SA" main && echo evet || echo hayir):$(git merge-base --is-ancestor "$SC" main && echo evet || echo hayir)"
sonuc "L19 ESCALATE olan yaprak main'e girmedi" "hayir" "$(git merge-base --is-ancestor "$(git rev-parse yaprak/V/M01/b)" main && echo evet || echo hayir)"

echo "-----"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
