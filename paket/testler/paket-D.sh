#!/bin/bash
# Paket D: K-060 onay gecerliligi, bariyerler ve kurtarma yollari  (TenetBrain paket D)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
R="$CALISMA/paket-D-$(date +%s)-$$"; mkdir -p "$R"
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
cat > manifest.json <<'J'
{"limits":{"max_load_1m":999},
 "commands":{"build":"true","lint":"true","typecheck":"true","unit_test":"bash tests/run.sh","integration_test":"true"},
 "required_commands":["build","lint","typecheck","unit_test"],
 "required_integration_commands":["unit_test","integration_test"],
 "protected_paths":["sozlesme/","tests/","manifest.json","kapi.sh","entegrasyon.sh","durum_yaz.sh","aktif-moduller.txt"],
 "modules":{
  "M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/m/"],"test_file":"tests/M01.sh","hidden_test_file":""},
  "M03":{"risk":"kritik","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/x/"],"test_file":"tests/M03.sh","hidden_test_file":""},
  "M05":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/v/"],"test_file":"tests/M05.sh","hidden_test_file":""},
  "M08":{"risk":"normal","contract_version":"S-v1.0","depends_on":["M05"],"allowed_files":["src/p/"],"test_file":"tests/M08.sh","hidden_test_file":""}}}
J
echo 'test "$(bash src/m/f.sh)" = 42' > tests/M01.sh; echo 'grep -q iyi src/x/k' > tests/M03.sh
echo 'test -f src/v/i' > tests/M05.sh; echo 'test -f src/p/q' > tests/M08.sh
echo 'echo 42' > src/m/f.sh; echo 'iyi' > src/x/k; printf 'M01\nM03\n' > aktif-moduller.txt
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
git add -A; git commit -qm taban

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-64s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
ent() { ./entegrasyon.sh "$2" "$3" >/dev/null 2>&1; sonuc "$1" "$4" "$?:$(son)"; }
kp() { ./kapi.sh "$@" >/dev/null 2>&1; }
dy() { ./durum_yaz.sh "$@" >/dev/null 2>&1; }
kart() { local f="kanit/k-$RANDOM$RANDOM.md"; printf 'KART\nTeslim_SHA: %s\nKARAR: %s\n' "$1" "$2" > "$f"; echo "$f"; }
m1() { # dal adi, f.sh icerigi -> T
  git checkout -q main; git checkout -qb "$1" "${BASE:-main}"; printf '%s\n# %s\n' "$2" "$RANDOM" > src/m/f.sh; git commit -qam x; T=$(git rev-parse HEAD); git checkout -q main; }
m3() { git checkout -q main; git checkout -qb "$1"; printf '%s\n' "$2" > src/x/k; git commit -qam x; T=$(git rev-parse HEAD); git checkout -q main; }
temiz() { : > durum.tsv; }

echo "===== Bariyerler"
temiz; m3 d1a "iyi 1"; S1=$T; kp M03 "$S1"; dy DENETIM M03 UYGUN "$S1" S-v1.0 1/2 "$(kart "$S1" UYGUN)"
m3 d1b "kotu"; kp M03 "$T"; m3 d1c "kotu 2"; kp M03 "$T"; M0=$(git rev-parse main)
sonuc "P01 hazirlik: iki kirmizi sonrasi kapi durumu" "ESCALATE" "$(son)"
ent "P02 eski onayli SHA1, is ESCALATE (kritik)" M03 "$S1" "1:RET"; sonuc "P03 main degismedi" "$M0" "$(git rev-parse main)"
temiz; m1 d2a "echo 42"; S1=$T; kp M01 "$S1"; dy DENETIM M01 ATLANDI "$S1" S-v1.0
m1 d2b "echo 41"; kp M01 "$T"; ent "P04 eski onayli SHA1, sonra yeni teslim KIRMIZI 1/2" M01 "$S1" "1:RET"
m1 d2c "echo 42"; S3=$T; kp M01 "$S3"; dy DENETIM M01 ATLANDI "$S3" S-v1.0
ent "P05 kurtarma: duzeltilmis SHA3 YESIL+ATLANDI" M01 "$S3" "0:BAGLANDI"
temiz; m3 d3 "iyi 3"; S=$T; kp M03 "$S"; dy DENETIM M03 UYGUN "$S" S-v1.0 1/2 "$(kart "$S" UYGUN)"; dy DENETIM M03 RET "$S" S-v1.0 1/2 "$(kart "$S" RET)"
ent "P06 UYGUN sonrasi DENETIM RET" M03 "$S" "1:RET"
temiz; m3 d4 "iyi 4"; S=$T; kp M03 "$S"; dy DENETIM M03 UYGUN "$S" S-v1.0 1/2 "$(kart "$S" UYGUN)"; dy DENETIM M03 ESCALATE "$S" S-v1.0 2/2 - "2. RET"
ent "P07 UYGUN sonrasi DENETIM ESCALATE" M03 "$S" "1:RET"
temiz; m1 d5 "echo 42"; S=$T; kp M01 "$S"; dy DENETIM M01 ATLANDI "$S" S-v1.0; dy ISCI M01 BLOCK_TEST "$S" S-v1.0 - - "test celiskili"
ent "P08 YESIL sonrasi ISCI BLOCK_TEST" M01 "$S" "1:RET"

echo "===== Onayi dusurmeyen durumlar"
temiz; m1 d6 "echo 42"; S=$T; kp M01 "$S"; dy DENETIM M01 ATLANDI "$S" S-v1.0; kp M01 "$S" S-v9
sonuc "P09 hazirlik: kapi HATA uretildi" "HATA" "$(son)"; ent "P10 YESIL+ATLANDI sonrasi KAPI HATA" M01 "$S" "0:BAGLANDI"
git checkout -q main; K=$(git rev-parse main); sed -i '' 's/"max_load_1m":999/"max_load_1m":0/' manifest.json; git commit -qam yuk
temiz; BASE=$K m1 d7 "echo 42"; S=$T; kp M01 "$S" ; sonuc "P11 hazirlik: yuk esigi 0, kapi" "BEKLEME" "$(son)"
git checkout -q main; git reset -q --hard "$K"; kp M01 "$S"; dy DENETIM M01 ATLANDI "$S" S-v1.0
git checkout -q main; sed -i '' 's/"max_load_1m":999/"max_load_1m":0/' manifest.json; git commit -qam yuk2; kp M01 "$S"
sonuc "P12 hazirlik: YESIL+ATLANDI sonrasi BEKLEME" "BEKLEME" "$(son)"
ent "P13 YESIL+ATLANDI sonrasi KAPI BEKLEME" M01 "$S" "0:BAGLANDI"; git checkout -q main; git reset -q --hard "$K"
temiz; git checkout -q main; git checkout -qb d8; mkdir -p src/p; echo q > src/p/q; git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main
kp M08 "$S"; dy DENETIM M08 ATLANDI "$S" S-v1.0; ent "P14 M08 bagimlisi aktif degil" M08 "$S" "3:SIRA_BEKLE"
git checkout -q main; git checkout -qb d8b; mkdir -p src/v; echo i > src/v/i; git add -A; git commit -qm x; S5=$(git rev-parse HEAD); git checkout -q main
kp M05 "$S5"; dy DENETIM M05 ATLANDI "$S5" S-v1.0; ent "P15 M05 baglanir" M05 "$S5" "0:BAGLANDI"
ent "P16 M08 ayni onaylarla yeniden (SIRA_BEKLE onayi dusurmez)" M08 "$S" "0:BAGLANDI"
git checkout -q main; K=$(git rev-parse main); sed -i '' 's/"integration_test":"true"/"integration_test":"exit 1"/' manifest.json; git commit -qam it
temiz; BASE=$K m1 d9 "echo 42"; S=$T; kp M01 "$S"; dy DENETIM M01 ATLANDI "$S" S-v1.0; ent "P17 birlesik test kirmizi" M01 "$S" "1:RET"
git checkout -q main; git reset -q --hard "$K"; ent "P18 ortam duzeldi, ayni onaylarla (entegrasyon RET onayi dusurmez)" M01 "$S" "0:BAGLANDI"

echo "===== ESCALATE sonrasi surum artisi ile kurtarma"
temiz; m1 d10a "echo 1"; kp M01 "$T"; m1 d10b "echo 2"; kp M01 "$T"; sonuc "P19 hazirlik: ESCALATE" "ESCALATE" "$(son)"
m1 d10c "echo 42"; S=$T; kp M01 "$S"; sonuc "P20 ayni surumde yeni teslim (kapi kilitli)" "HATA" "$(son)"
git checkout -q main; sed -i '' 's/"M01":{"risk":"normal","contract_version":"S-v1.0"/"M01":{"risk":"normal","contract_version":"S-v1.1"/' manifest.json; git commit -qam surum
git checkout -q d10c; git rebase -q main >/dev/null 2>&1; S=$(git rev-parse HEAD); git checkout -q main
kp M01 "$S"; sonuc "P21 S-v1.1 ile kapi" "YESIL" "$(son)"; dy DENETIM M01 ATLANDI "$S" S-v1.1
ent "P22 S-v1.1 ile entegrasyon (eski surumun ESCALATE'i engellemez)" M01 "$S" "0:BAGLANDI"
echo "-----"
echo "worktree satiri: $(git worktree list | wc -l | tr -d ' ') ; kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
