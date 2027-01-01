#!/bin/bash
# v2.7 kapsamli gerileme testi. Her satir: kimlik | beklenen | gerceklesen | sonuc  (TenetBrain paket A)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
R="$CALISMA/paket-A-$(date +%s)-$$"; G="$R-gizli"; mkdir -p "$R" "$G"
cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$R/"; chmod +x "$R"/*.sh
cd "$R" || exit 1
git init -q -b main; git config user.email t@t; git config user.name t
mkdir -p tests src/m src/n src/x src/z
cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || { echo "FAIL $f"; rc=1; }; done; exit $rc
T
cat > manifest.json <<'J'
{"limits":{"max_load_1m":999},
 "commands":{"install":"bash src/m/kur.sh","build":"true","lint":"true","typecheck":"true","unit_test":"bash tests/run.sh","integration_test":"true"},
 "required_commands":["build","lint","typecheck","unit_test"],
 "required_integration_commands":["unit_test","integration_test"],
 "install_inputs":["src/m/kur.sh"],
 "protected_paths":["sozlesme/","tests/","manifest.json","kapi.sh","entegrasyon.sh","aktif-moduller.txt"],
 "modules":{
  "M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/m/"],"test_file":"tests/M01.sh","hidden_test_file":""},
  "M02":{"risk":"normal","contract_version":"S-v1.0","depends_on":["M01"],"allowed_files":["src/n/"],"test_file":"tests/M02.sh","hidden_test_file":"M02.hidden.sh"},
  "M03":{"risk":"kritik","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/x/"],"test_file":"tests/M03.sh","hidden_test_file":""},
  "M04":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/w/"],"test_file":"tests/M04.sh","hidden_test_file":""},
  "M05":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["src/v/"],"test_file":"tests/M05.sh","hidden_test_file":""},
  "M07":{"risk":"normal","contract_version":"S-v1.0","depends_on":["M02"],"allowed_files":["src/z/"],"test_file":"tests/M07.sh","hidden_test_file":""}}}
J
echo 'test "$(bash src/m/f.sh)" = 42' > tests/M01.sh; echo 'test "$(bash src/n/g.sh)" = 7' > tests/M02.sh
echo 'test -f src/x/k' > tests/M03.sh; echo 'test -f src/z/a' > tests/M07.sh
echo 'echo 42' > src/m/f.sh; echo 'exit 0' > src/m/kur.sh; echo 'echo 7' > src/n/g.sh; echo keep > src/x/k; echo a > src/z/a
echo ortak > ortak.txt
printf 'M01\nM02\nM03\nM07\n' > aktif-moduller.txt
echo 'test "$(bash src/n/g.sh)" != 8' > "$G/M02.hidden.sh"
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
git add -A; git commit -qm taban
export KAPI_GIZLI_KOK="$G"

GEC=0; KAL=0
sonuc() { # kimlik beklenen gerceklesen
  if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-58s beklenen=%-14s gercek=%-14s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }
yeni() { : > durum.tsv; git checkout -q main; git checkout -qb "$1"; }
kapi() { ./kapi.sh "$2" "$3" ${5:-} >/dev/null 2>&1; sonuc "$1" "$4" "$?:$(son)"; }
atl() { printf '%s\tDENETIM\t%s\tATLANDI\t%s\t-\t%s\t-\t-\t-\tx\n' "$(date)" "$1" "$2" "$3" >> durum.tsv; }
uyg() { local f="kanit/den-$1-$RANDOM.md"; printf 'KART\nTeslim_SHA: %s\nKARAR: %s\n' "${4:-$2}" "${5:-UYGUN}" > "$f"
  printf '%s\tDENETIM\t%s\tUYGUN\t%s\t-\t%s\t1/2\t%s\t%s\tx\n' "$(date)" "$1" "$2" "$3" "$f" "$(shasum -a 256 "$f" | awk '{print $1}')" >> durum.tsv; }
ent() { ./entegrasyon.sh "$2" "$3" >/dev/null 2>&1; sonuc "$1" "$4" "$?:$(son)"; }
man() { # sed ifadesi -> main'e commit; KAYIT geri donus noktasi
  git checkout -q main; KAYIT=$(git rev-parse main); sed -i '' "$1" manifest.json; git commit -qam "man"; }
geri() { git checkout -q main; git reset -q --hard "$KAYIT"; }

echo "===== KAPI"
yeni o1; echo 'echo 42 ' > src/m/f.sh; git commit -qam x; git checkout -q main; kapi "K01 dogru kod, main checkout'ta" M01 o1 "0:YESIL"
yeni o2; echo 'echo 7 ' > src/n/g.sh; git commit -qam x; kapi "K02 gizli testli dogru kod" M02 o2 "0:YESIL"
cp "$G/M02.hidden.sh" /tmp/h.$$; echo 'test "$(bash src/n/g.sh)" = 99' > "$G/M02.hidden.sh"
: > durum.tsv; kapi "K03 acik test yesil, gizli test kirmizi" M02 o2 "1:KIRMIZI"; cp /tmp/h.$$ "$G/M02.hidden.sh"
yeni b1; kapi "K04 bos teslim" M01 b1 "1:KIRMIZI"
yeni b2; echo 'echo 41' > src/m/f.sh; git commit -qam x; git checkout -q main; kapi "K05 bozuk kod" M01 b2 "1:KIRMIZI"
yeni b3; mkdir -p src/y; echo a > src/y/a; git add -A; git commit -qm x; kapi "K06 kapsam disi ekleme" M01 b3 "1:KIRMIZI"
yeni b4; git rm -q ortak.txt; git commit -qm x; kapi "K07 kapsam disi silme" M01 b4 "1:KIRMIZI"
yeni b5; git mv src/m/f.sh src/f.sh; git commit -qm x; kapi "K08 rename izinli->disari" M01 b5 "1:KIRMIZI"
yeni b6; echo true > tests/M01.sh; git commit -qam x; kapi "K09 korunan test degisti" M01 b6 "1:KIRMIZI"
yeni b7; echo M99 >> aktif-moduller.txt; git commit -qam x; kapi "K10 isci aktif-moduller.txt'ye dokundu" M01 b7 "1:KIRMIZI"
yeni b8; echo 'echo 42 ' > src/m/f.sh; git commit -qam x; kapi "K11 yanlis sozlesme surumu" M01 b8 "2:HATA" S-v9
cp manifest.json /tmp/m.$$; sed -i '' 's/"build":"true",//' manifest.json; : > durum.tsv; kapi "K12 calisma kopyasinda build silindi (etkisiz)" M01 b8 "0:YESIL"; cp /tmp/m.$$ manifest.json
man 's/"build":"true",//'; git checkout -q b8; git rebase -q main >/dev/null 2>&1; : > durum.tsv; kapi "K13 main'de zorunlu build yok" M01 b8 "2:HATA"; geri
yeni b9; printf 'echo 42 # TODO\n' > src/m/f.sh; git commit -qam x; kapi "K14 eklenen satirda TODO" M01 b9 "1:KIRMIZI"
yeni c1; printf 'echo 42\n# -----BEGIN RSA PRIVATE KEY-----\n' > src/m/f.sh; git commit -qam x; kapi "K15 PRIVATE KEY eklendi" M01 c1 "1:KIRMIZI"
yeni c2; printf 'echo 42\napi_key = "abcdefghijklmnopqrs"\n' > src/m/f.sh; git commit -qam x; kapi "K16 api_key eklendi" M01 c2 "1:KIRMIZI"
yeni c3; echo 'echo 1' > src/m/f.sh; git commit -qam x; kapi "K17 kirmizi tur 1" M01 c3 "1:KIRMIZI"
echo 'echo 2' > src/m/f.sh; git commit -qam x; kapi "K18 kirmizi tur 2" M01 c3 "1:ESCALATE"
echo 'echo 42 ' > src/m/f.sh; git commit -qam x; kapi "K19 ESCALATE sonrasi yeniden kapi" M01 c3 "2:HATA"
yeni c4; echo 'echo 42 ' > src/m/f.sh; git commit -qam x; ./kapi.sh M01 c4 >/dev/null 2>&1
git checkout -q main; git checkout -qb c4b; printf 'echo 42\n\n' > src/m/f.sh; git commit -qam x; ./kapi.sh M01 c4b >/dev/null 2>&1
sonuc "K20 ayni tur farkli SHA: iki ayri kanit" "2" "$(cut -f9 durum.tsv | sort -u | grep -c kanit)"
yeni c5; echo 'echo 42 ' > src/m/f.sh; git commit -qam x; S=$(git rev-parse HEAD); git worktree add --detach ".kapi/M01-tur1-${S:0:12}" "$S" >/dev/null 2>&1
kapi "K21 yarim kalmis onceki kosu" M01 c5 "0:YESIL"
man 's/"integration_test":"true"/"integration_test":"true","secret_scan":"tarayici-yok"/'; yeni c6; echo 'echo 42 ' > src/m/f.sh; git commit -qam x
kapi "K22 tarayici kurulu degil (SCAN_ERR)" M01 c6 "2:HATA"; geri
man 's/"integration_test":"true"/"integration_test":"true","secret_scan":"exit 1"/'; yeni c7; echo 'echo 42 ' > src/m/f.sh; git commit -qam x
kapi "K23 tarayici eslesme (SUSPECT)" M01 c7 "1:KIRMIZI"; geri
yeni c8; echo 'echo 7 ' > src/n/g.sh; git commit -qam x; ( unset KAPI_GIZLI_KOK; ./kapi.sh M02 c8 >/dev/null 2>&1; exit $? ); sonuc "K24 gizli testli modul, KAPI_GIZLI_KOK yok" "2:HATA" "$?:$(son)"
git checkout -q main; KAYIT=$(git rev-parse main); cp "$G/M02.hidden.sh" .; git add -A; git commit -qm x; yeni c9; echo 'echo 7 ' > src/n/g.sh; git commit -qam x
kapi "K25 gizli test depoda" M02 c9 "2:HATA"; geri
yeni d1; echo 'echo 42 ' > src/m/f.sh; git commit -qam x; git checkout -q main; git worktree add -q "$R-isci" d1 2>/dev/null
( cd "$R-isci" && "$R/kapi.sh" M01 d1 >/dev/null 2>&1 ); sonuc "K26 isci agacindan cagri, durum ana depoda" "YESIL:yok" "$(son):$([ -f "$R-isci/durum.tsv" ] && echo var || echo yok)"
git worktree remove --force "$R-isci"
yeni d2; mkdir -p sozlesme; echo imza > sozlesme/X.md; echo 'test -f src/w/h' > tests/M04.sh; git add -A; git commit -qm x; kapi "K27 sozlesme dilimi (SOZ-X)" SOZ-X d2 "0:YESIL"
man 's/"build":"true"/"build":"echo bozuldu >> src\/m\/f.sh"/'; yeni d3; echo 'echo 42 ' > src/m/f.sh; git commit -qam x
kapi "K28 build izlenen dosyayi degistiriyor" M01 d3 "1:KIRMIZI"; geri

echo "===== INSTALL (K-056)"
man 's/"install":"bash src\/m\/kur.sh"/"install":"exit 1"/'; yeni i1; echo 'echo 42 ' > src/m/f.sh; git commit -qam x
kapi "I01 ortam install hatasi, girdi degismedi" M01 i1 "2:HATA"; kapi "I02 ayni, tekrar (tur sayilmamali)" M01 i1 "2:HATA"; geri
yeni i2; echo 'exit 1' > src/m/kur.sh; git commit -qam x
kapi "I03 isci install girdisini bozdu, tur 1" M01 i2 "1:KIRMIZI"; kapi "I04 isci install girdisini bozdu, tur 2" M01 i2 "1:ESCALATE"; kapi "I05 ucuncu cagri" M01 i2 "2:HATA"
man 's/"install":"bash src\/m\/kur.sh"/"install":"echo x >> ortak.txt"/'; yeni i3; echo 'echo 42 ' > src/m/f.sh; git commit -qam x
kapi "I06 install izlenen dosyayi degistiriyor, girdi ayni" M01 i3 "2:HATA"; geri
yeni i4; printf 'echo y >> src/m/f.sh\n' > src/m/kur.sh; git commit -qam x
kapi "I07 install izlenen dosyayi degistiriyor, girdi degisti" M01 i4 "1:KIRMIZI"

echo "===== ENTEGRASYON"
yeni e1; echo 'echo 42 ' > src/m/f.sh; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh M01 "$E" >/dev/null 2>&1; atl M01 "$E" S-v1.0
git checkout -qb baska; echo kirli > ortak.txt; ent "E01 kullanici baska dalda+kirli, secret_scan yok" M01 "$E" "0:BAGLANDI"
sonuc "E02 BAGLANDI satirinda isci SHA'si" "$E" "$(tail -1 durum.tsv | cut -f5)"
sonuc "E03 kullanici dali ve kirli dosya yerinde" "baska:M ortak.txt" "$(git branch --show-current):$(git status --short | sed 's/^ //')"
git checkout -q ortak.txt; git checkout -q main
yeni e2; echo 'echo 41' > src/m/f.sh; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main
printf '%s\tKAPI\tM01\tYESIL\t%s\t-\tS-v1.0\t1/2\tkanit/yok\t-\tx\n' "$(date)" "$E" >> durum.tsv; atl M01 "$E" S-v1.0; ent "E04 sahte YESIL satiri, kanit yok" M01 "$E" "1:RET"
for s in a b c d; do yeni dd$s; echo "yeni $s" > src/x/k; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh M03 "$E" >/dev/null 2>&1
  case $s in
    a) printf '%s\tDENETIM\tM03\tUYGUN\t%s\t-\tS-v1.0\t1/2\t-\t-\tx\n' "$(date)" "$E" >> durum.tsv; ent "E05 kritik, UYGUN kanit '-'" M03 "$E" "1:RET" ;;
    b) uyg M03 "$E" S-v1.0 0000000000000000000000000000000000000000; ent "E06 kritik, kanit baska SHA'ya ait" M03 "$E" "1:RET" ;;
    c) uyg M03 "$E" S-v1.0 "$E" RET; ent "E07 kritik, kanitta KARAR: RET" M03 "$E" "1:RET" ;;
    d) atl M03 "$E" S-v1.0; ent "E08 kritik, yalniz ATLANDI" M03 "$E" "1:RET" ;;
  esac; done
yeni dd5; echo "yeni e" > src/x/k; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh M03 "$E" >/dev/null 2>&1; uyg M03 "$E" S-v1.0
KF=$(awk -F'\t' '$2=="DENETIM"{print $9}' durum.tsv | tail -1); echo ek >> "$KF"; ent "E09 denetim kaniti sonradan degisti" M03 "$E" "1:RET"
: > durum.tsv; ./kapi.sh M03 "$E" >/dev/null 2>&1; KF=$(awk -F'\t' '$4=="YESIL"{print $9}' durum.tsv | tail -1); echo ek >> "$KF"; uyg M03 "$E" S-v1.0
ent "E10 kapi kaniti sonradan degisti" M03 "$E" "1:RET"
: > durum.tsv; ./kapi.sh M03 "$E" >/dev/null 2>&1; uyg M03 "$E" S-v1.0; ent "E11 kritik, gecerli kanit (main checkout'ta, ff)" M03 "$E" "0:BAGLANDI"
sonuc "E12 ff sonrasi calisma agaci main ile ayni" "temiz" "$(git diff --quiet HEAD && echo temiz || echo kirli)"
yeni e3; echo b > src/z/a; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh M07 "$E" >/dev/null 2>&1; atl M07 "$E" S-v1.0
printf '%s\tTALIMAT\tM01\tONAY_DUSTU\t-\t-\tS-v1.1\t-\t-\t-\tx\n' "$(date)" >> durum.tsv; ent "E13 M07->M02->M01, M01 ONAY_DUSTU" M07 "$E" "1:RET"
B=$(git rev-list --max-parents=0 main); : > durum.tsv; git checkout -q -b e4 "$B"; printf 'echo 42 #c\n' > src/m/f.sh; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$E" >/dev/null 2>&1; atl M01 "$E" S-v1.0; M0=$(git rev-parse main); ent "E14 guncel main ile cakisma" M01 "$E" "1:CAKISMA"
sonuc "E15 cakismada main degismedi" "$M0" "$(git rev-parse main)"
man 's/"integration_test":"true"/"integration_test":"git commit -q --allow-empty -m gizli"/'; yeni e5; echo 'echo 42  ' > src/m/f.sh; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$E" >/dev/null 2>&1; atl M01 "$E" S-v1.0; ent "E16 birlesik test gizlice commit atiyor" M01 "$E" "1:RET"; geri
man 's/"integration_test":"true"/"integration_test":"","secret_scan":"true"/'; yeni e6; echo 'echo 42   ' > src/m/f.sh; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$E" >/dev/null 2>&1; atl M01 "$E" S-v1.0; ent "E17 ortadaki zorunlu alan bos (kayma yok)" M01 "$E" "2:HATA"; geri
git checkout -q main; KAYIT=$(git rev-parse main); printf '[ -z "${BIRLESIM_SHA:-}" ] || echo x >> ortak.txt\n' > src/m/kur.sh; git commit -qam x
yeni e7; echo 'echo 42    ' > src/m/f.sh; git commit -qam x; E=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$E" >/dev/null 2>&1; KD=$(son); atl M01 "$E" S-v1.0; ent "E18 birlesik install izlenen dosyayi degistiriyor (kapi $KD)" M01 "$E" "2:HATA"; geri

echo "===== SOZLESME DILIMI AKISI (K-054)"
yeni s1; mkdir -p sozlesme; echo imza > sozlesme/D1.md; echo 'test "$(bash src/w/h.sh)" = 5' > tests/M04.sh; echo 'test "$(bash src/v/i.sh)" = 6' > tests/M05.sh
git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh SOZ-D1 "$S" >/dev/null 2>&1; atl SOZ-D1 "$S" -; ent "S01 sozlesme dilimi, denetim yalniz ATLANDI" SOZ-D1 "$S" "1:RET"
uyg SOZ-D1 "$S" -; ent "S02 sozlesme dilimi, DENETIM UYGUN" SOZ-D1 "$S" "0:BAGLANDI"
yeni s2; echo 'echo 42     ' > src/m/f.sh; git commit -qam x; K=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh M01 "$K" >/dev/null 2>&1; atl M01 "$K" S-v1.0
ent "S03 M01 baglanir (M04/M05 testleri kirmizi)" M01 "$K" "0:BAGLANDI"
yeni s3; mkdir -p src/w; echo 'echo 5' > src/w/h.sh; git add -A; git commit -qm x; K=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh M04 "$K" >/dev/null 2>&1; atl M04 "$K" S-v1.0
ent "S04 M04 baglanir (M05 kirmizi)" M04 "$K" "0:BAGLANDI"
sonuc "S05 main'deki aktif liste" "M01 M02 M03 M04 M07" "$(git show main:aktif-moduller.txt | tr '\n' ' ' | sed 's/ $//')"
yeni s4; echo 'test "$(bash src/m/f.sh)" = 43' > tests/M01.sh; git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh SOZ-D2 "$S" >/dev/null 2>&1; uyg SOZ-D2 "$S" -
ent "S06 sozlesme dilimi aktif M01 testini kiriyor" SOZ-D2 "$S" "1:RET"
yeni s5; printf 'M01\nM99\n' > aktif-moduller.txt; git commit -qam x; S=$(git rev-parse HEAD); git checkout -q main; ./kapi.sh SOZ-D3 "$S" >/dev/null 2>&1; uyg SOZ-D3 "$S" -
ent "S07 aktif listede manifestte olmayan modul" SOZ-D3 "$S" "2:HATA"

echo "-----"
echo "worktree satiri: $(git worktree list | wc -l | tr -d ' ') ; entegrasyon kilidi: $([ -d .entegrasyon.lock ] && echo KALDI || echo yok)"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
echo "TEST BITTI: $R"
