#!/bin/bash
# Paket E: K-061 kapi kurallarinin YESIL'den sonra degismesi  (TenetBrain paket E)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
R="$CALISMA/paket-E-$(date +%s)-$$"; mkdir -p "$R"
cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
cd "$R" || exit 1
git init -q -b main; git config user.email t@t; git config user.name t
mkdir -p tests src/m
cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || { echo "FAIL $f"; rc=1; }; done; exit $rc
T
cat > manifest.json <<'J'
{"limits":{"max_load_1m":999},
 "commands":{"build":"true","lint":"true","typecheck":"true","unit_test":"bash tests/run.sh","integration_test":"true"},
 "required_commands":["build","lint","typecheck","unit_test"],
 "required_integration_commands":["unit_test","integration_test"],
 "protected_paths":["sozlesme/","tests/","manifest.json","kapi.sh","entegrasyon.sh","durum_yaz.sh","aktif-moduller.txt"],
 "modules":{
  "M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/m/"],"test_file":"tests/M01.sh","hidden_test_file":""}}}
J
echo 'test "$(bash src/m/f.sh)" = 42' > tests/M01.sh; echo 'echo 42' > src/m/f.sh; printf 'M01\n' > aktif-moduller.txt
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
git add -A; git commit -qm taban

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-64s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
ent() { ./entegrasyon.sh M01 "$2" >/dev/null 2>&1; sonuc "$1" "$3" "$?:$(son)"; }
hazir() { # dal adi -> S: teslim, kapi YESIL, ATLANDI; sonra main'e kural degisikligi (sed ifadesi)
  : > durum.tsv; git checkout -q main; git checkout -qb "$1"; printf 'echo 42\n# %s\n' "$RANDOM" > src/m/f.sh; git commit -qam x; S=$(git rev-parse HEAD); git checkout -q main
  ./kapi.sh M01 "$S" >/dev/null 2>&1; ./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
  K=$(git rev-parse main); [ -n "$2" ] && { sed -i '' "$2" manifest.json; git commit -qam kural; }; }
geri() { git checkout -q main; git reset -q --hard "$K"; }

hazir r0 ""; ent "R01 kural degismedi" "$S" "0:BAGLANDI"
hazir r1 's/"aktif-moduller.txt"\]/"aktif-moduller.txt","docs\/"]/'; ent "R02 YESIL sonrasi protected_paths degisti" "$S" "2:HATA"
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "R03 kapi yeni kurallarla yeniden" "YESIL" "$(son)"
./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1; ent "R04 yeni YESIL ile entegrasyon" "$S" "0:BAGLANDI"
hazir r2 's/"allowed_files":\["src\/m\/"\]/"allowed_files":["src\/m\/f.sh"]/'; ent "R05 YESIL sonrasi modulun allowed_files degisti" "$S" "2:HATA"; geri
hazir r3 's/"lint":"true"/"lint":"true --siki"/'; ent "R06 YESIL sonrasi lint komutu degisti" "$S" "2:HATA"; geri
hazir r4 's/"required_commands":\["build","lint","typecheck","unit_test"\]/"required_commands":["build","lint","typecheck","unit_test","stress_test"],"x":1/'; ent "R07 YESIL sonrasi kapi zorunlu listesi degisti" "$S" "2:HATA"; geri
hazir r5 's/"modules":{/"modules":{"M09":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src\/q\/"],"test_file":"tests\/M09.sh","hidden_test_file":""},/'
ent "R08 YESIL sonrasi ilgisiz yeni modul eklendi" "$S" "0:BAGLANDI"
hazir r6 's/"max_load_1m":999/"max_load_1m":50/'; ent "R09 YESIL sonrasi limits degisti" "$S" "0:BAGLANDI"
hazir r7 's/"integration_test":"true"/"integration_test":"true; true"/'; ent "R10 YESIL sonrasi entegrasyon komutu degisti" "$S" "0:BAGLANDI"
echo "-----"
echo "kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ') ; worktree: $(git worktree list | wc -l | tr -d ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
