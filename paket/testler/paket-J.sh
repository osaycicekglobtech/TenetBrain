#!/bin/bash
# Paket J: kurulum betigi kur.sh (kuru kosu, uygula, guncelle, dogrula, uctan uca akis)  (TenetBrain paket J)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
KUR="${SC_KUR:-$SP/../kur.sh}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -x "$KUR" ] || { echo "kur.sh yok: $KUR"; exit 2; }
mkdir -p "$CALISMA"
unset KAPI_ANA_DAL AKTIF_TESTLER
# Gercek ~/TenetBrain ve kanca listesine dokunma: kayit atlanir, sablon paketten, istisna listesi bos
export TENETBRAIN_PY=yok TENETBRAIN_SABLON="$SP/../sablonlar/yok" TENETBRAIN_ISTISNA=yok

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
mfa() { /usr/bin/python3 -c 'import json,sys;m=json.load(open("manifest.json"));print(eval(sys.argv[1]))' "$1"; }

yeni() { # $1 ad -> R (git deposu, ilk commit'li)
  R="$CALISMA/paket-J-$1-$(date +%s)-$$"; mkdir -p "$R"; cd "$R" || exit 1
  git init -q -b main; git config user.email t@t; git config user.name t
}

echo "----- Hedef denetimi"
D="$CALISMA/paket-J-gitsiz-$$"; mkdir -p "$D"
"$KUR" "$D" >/dev/null 2>&1; sonuc "J01 git deposu olmayan klasor" "3" "$?"
yeni bos; "$KUR" "$R" >/dev/null 2>&1; sonuc "J02 commit'i olmayan depo" "3" "$?"
SAHTE_EV="$CALISMA/paket-J-ev-$$"; mkdir -p "$SAHTE_EV/Desktop/p"; ( cd "$SAHTE_EV/Desktop/p" && git init -q -b main && git -c user.email=t@t -c user.name=t commit -q --allow-empty -m ilk )
SC_EV="$SAHTE_EV" "$KUR" "$SAHTE_EV/Desktop/p" >/dev/null 2>&1; sonuc "J03 iCloud ile esitlenen klasor (Desktop)" "3" "$?"
"$KUR" "$(cd "$SP/.." && pwd -P)" >/dev/null 2>&1; sonuc "J04a paketin kendisine kurulum" "3" "$?"

echo "----- npm projesine kurulum"
yeni npm
echo '{"name":"x","scripts":{"build":"true","test":"true"}}' > package.json; echo 'node_modules/' > .gitignore
git add -A; git commit -qm ilk
"$KUR" "$R" >/dev/null 2>&1; RC=$?
sonuc "J04 kuru kosu hicbir dosyaya dokunmaz" "0:" "$RC:$(git status --porcelain)"
echo x >> package.json
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "J05 kirli calisma agacinda uygula" "3" "$?"
git checkout -q package.json
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "J06 temiz agacta uygula" "0" "$?"
sonuc "J07 betikler, manifest, aktif liste, belge klasoru yazildi" "evet" "$( [ -x kapi.sh ] && [ -x entegrasyon.sh ] && [ -x durum_yaz.sh ] && [ -f manifest.json ] && [ -f aktif-moduller.txt ] && [ -f tenetbrain/TENETBRAIN-IS.md ] && [ -f tenetbrain/roller/DAL.md ] && [ -f tenetbrain/KURULUM.md ] && echo evet || echo hayir)"
sonuc "J08 manifest npm komutlarini tespit etti" "npm run build|npm run test --|['build', 'unit_test']" "$(mfa 'm["commands"]["build"]')|$(mfa 'm["commands"]["unit_test"]')|$(mfa 'm["required_commands"]')"
sonuc "J09 .gitignore satirlari eklendi, eskisi korundu" "evet" "$(grep -qx 'node_modules/' .gitignore && grep -qx 'kanit/' .gitignore && grep -qxF '.env*' .gitignore && echo evet || echo hayir)"
"$KUR" "$R" --dogrula >/dev/null 2>&1; sonuc "J10 commit'lenmeden dogrula" "1" "$?"
git add -A; git commit -qm "TenetBrain kurulumu"
"$KUR" "$R" --dogrula >/dev/null 2>&1; sonuc "J11 commit sonrasi dogrula" "0" "$?"
"$KUR" "$R" --uygula >/dev/null 2>&1; RC=$?
sonuc "J12 ikinci uygula degisiklik uretmez" "0:" "$RC:$(git status --porcelain)"

echo "----- Eski kurulumun guncellenmesi"
yeni gun
sed 's/^# kapi.sh v[0-9.]*:/# kapi.sh v3.3:/' "$SP/../betikler/kapi.sh" > kapi.sh; chmod +x kapi.sh
echo '{"commands":{"unit_test":"bash t.sh"},"required_commands":["unit_test"],"protected_paths":[],"modules":{"M01":{"contract_version":"S-v1.0","allowed_files":["src/"],"test_file":"t.sh"}}}' > manifest.json
printf 'M01\n' > aktif-moduller.txt; git add -A; git commit -qm eski
sonuc "J13 kuru kosu guncellemeyi gosterir" "evet" "$("$KUR" "$R" 2>/dev/null | grep -q 'GUNCELLE  kapi.sh (v3.3 -> v' && echo evet || echo hayir)"
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "J13b eski surum betik: --guncelle olmadan uygula" "3:v3.3" "$?:$(sed -n '2s/^# kapi.sh \(v[0-9.]*\):.*/\1/p' kapi.sh)"
"$KUR" "$R" --uygula --guncelle >/dev/null 2>&1
sonuc "J14 guncelleme: modul ve aktif liste korunur, yeni alanlar eklenir" "['M01']|[]|M01" "$(mfa 'list(m["modules"])')|$(mfa 'm["env_error_patterns"]')|$(cat aktif-moduller.txt)"

echo "----- Ana dal ve yigin"
yeni dal; touch a; git add -A; git commit -qm ilk; git branch pilot
"$KUR" "$R" --uygula --ana-dal pilot >/dev/null 2>&1; sonuc "J15 ana dalda olmadan uygula" "3" "$?"
"$KUR" "$R" --uygula --ana-dal yok-boyle >/dev/null 2>&1; sonuc "J16 var olmayan ana dal" "3" "$?"
yeni xc; mkdir Uyg.xcodeproj; touch Uyg.xcodeproj/project.pbxproj; git add -A; git commit -qm ilk
"$KUR" "$R" --uygula >/dev/null 2>&1
sonuc "J17 Xcode projesinde ortam hatasi desenleri dolu gelir" "xcode|3" "$(mfa 'm["platform"]')|$(mfa 'len(m["env_error_patterns"])')"

echo "----- Uctan uca: kurulum, modul, kapi, entegrasyon"
yeni uc; mkdir -p src tests; echo 'echo 42' > src/m.sh; git add -A; git commit -qm ilk
"$KUR" "$R" --uygula >/dev/null 2>&1
cat > tests/run.sh <<'T'
#!/bin/bash
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || rc=1; done; exit $rc
T
echo 'test "$(bash src/m.sh)" = 42' > tests/M01.sh
/usr/bin/python3 - <<'PY'
import json
m = json.load(open("manifest.json"))
m["commands"]["unit_test"] = "bash tests/run.sh"
m["limits"]["max_load_1m"] = 999
m["modules"]["M01"] = {"risk": "normal", "contract_version": "S-v1.0", "depends_on": [], "allowed_files": ["src/"], "test_file": "tests/M01.sh", "hidden_test_file": ""}
json.dump(m, open("manifest.json", "w"), indent=2)
PY
git add -A; git commit -qm "kurulum ve SOZ-01"
"$KUR" "$R" --dogrula >/dev/null 2>&1; sonuc "J18 uctan uca: dogrula" "0" "$?"
git checkout -q -b isci main; echo 'echo 42 # isci' > src/m.sh; git commit -qam isci; S=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "J19 uctan uca: kapi" "0:YESIL" "$?:$(tail -1 durum.tsv | cut -f4)"
./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "J20 uctan uca: entegrasyon" "0:BAGLANDI" "$?:$(tail -1 durum.tsv | cut -f4)"
sonuc "J21 uctan uca: ana dal teslimi iceriyor ve agac temiz" "evet" "$(git merge-base --is-ancestor "$S" main && [ -z "$(git status --porcelain --untracked-files=no)" ] && echo evet || echo hayir)"

echo "----- Yeni proje (--ilk)"
Y="$CALISMA/paket-J-ilk-$(date +%s)-$$"; mkdir -p "$Y"
"$KUR" "$Y" --ilk >/dev/null 2>&1; RC=$?
sonuc "J22 --ilk kuru kosu bos klasore dokunmaz" "0:0" "$RC:$(ls -A "$Y" | wc -l | tr -d ' ')"
Y2="$CALISMA/paket-J-ilkdolu-$(date +%s)-$$"; mkdir -p "$Y2"; touch "$Y2/dosya"
"$KUR" "$Y2" --ilk --uygula >/dev/null 2>&1; sonuc "J23 --ilk bos olmayan klasorde" "3" "$?"
"$KUR" "$Y" --ilk --uygula >/dev/null 2>&1; RC=$?
sonuc "J24 --ilk --uygula: depo, ana dal ve kurulum" "0:main:evet" "$RC:$(git -C "$Y" symbolic-ref --short HEAD 2>/dev/null):$( [ -x "$Y/kapi.sh" ] && [ -f "$Y/manifest.json" ] && echo evet || echo hayir)"

echo "----- Yerinde kurulumda ana dal ve canli is"
yeni bel; touch a; git add -A; git commit -qm ilk; git checkout -q -b gelistirme
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "J25 kokte main olmayan dal, --ana-dal yok" "3" "$?"
yeni bas; touch a; git add -A; git commit -qm ilk; git checkout -q -b diger; git worktree add -q "$R-anadal" main
"$KUR" "$R" --uygula --ana-dal main >/dev/null 2>&1; sonuc "J26 ana dal baska klasorde acik" "3" "$?"
git worktree remove --force "$R-anadal"
yeni kil; touch a; git add -A; git commit -qm ilk; mkdir .durum.lock
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "J27 durum kilidi var (canli is)" "3" "$?"
rmdir .durum.lock

echo "----- Kopya ile kurulum (kaynak dokunulmaz)"
yeni kay; mkdir -p src; echo 'echo 42' > src/m.sh; git add -A; git commit -qm ilk
git branch pilot; git checkout -q -b entegrasyon; echo eski > eski.txt; git add -A; git commit -qm eski
git worktree add -q "$R-agaclar/ISCI-1" -b isci/1 pilot
echo 'yarim is' > "$R-agaclar/ISCI-1/src/yarim.sh"; echo 'izlenmeyen' > notlar.txt; mkdir .durum.lock
KAY="$R"
ozet() { # kaynagin degismemesi gereken her sey
  printf '%s|' "$(git -C "$KAY" symbolic-ref --short HEAD)" "$(git -C "$KAY" for-each-ref --format='%(refname)=%(objectname)' | shasum | cut -c1-12)" \
    "$(git -C "$KAY" worktree list --porcelain | shasum | cut -c1-12)" "$(GIT_OPTIONAL_LOCKS=0 git -C "$KAY" status --porcelain | shasum | cut -c1-12)" \
    "$(GIT_OPTIONAL_LOCKS=0 git -C "$KAY-agaclar/ISCI-1" status --porcelain | shasum | cut -c1-12)" "$(stat -f '%m' "$KAY/.git/index")" \
    "$(find "$KAY" -path "$KAY/.git" -prune -o -type f -print | sort | shasum | cut -c1-12)"
}
ONCE="$(ozet)"
K="$CALISMA/paket-J-kopya-$(date +%s)-$$"
"$KUR" "$KAY" --kopya "$K" --ana-dal pilot >/dev/null 2>&1; RC=$?
sonuc "J28 kopya kuru kosu: kopya acilmaz, kaynak ayni" "0:yok:ayni" "$RC:$( [ -e "$K" ] && echo var || echo yok):$( [ "$(ozet)" = "$ONCE" ] && echo ayni || echo FARKLI)"
"$KUR" "$KAY" --kopya "$K" --uygula >/dev/null 2>&1; sonuc "J29 kopya, ana dal belirsiz (kaynak kokte entegrasyon)" "3" "$?"
"$KUR" "$KAY" --kopya "$KAY/ic" --uygula --ana-dal pilot >/dev/null 2>&1; sonuc "J30 kopya kaynagin icine" "3" "$?"
"$KUR" "$KAY" --kopya "$KAY-agaclar" --uygula --ana-dal pilot >/dev/null 2>&1; sonuc "J31 kopya yolu dolu" "3" "$?"
"$KUR" "$KAY" --kopya "$K" --uygula --ana-dal pilot >/dev/null 2>&1; RC=$?
sonuc "J32 kopya uygula (kaynakta canli is varken)" "0" "$RC"
sonuc "J33 kaynak hicbir sekilde degismedi" "ayni" "$( [ "$(ozet)" = "$ONCE" ] && echo ayni || echo FARKLI)"
sonuc "J34 kopya koku ana dalda, kurulum yerinde" "pilot:evet" "$(git -C "$K" symbolic-ref --short HEAD):$( [ -x "$K/kapi.sh" ] && [ -f "$K/tenetbrain/KURULUM.md" ] && echo evet || echo hayir)"
sonuc "J35 kopyaya yalniz commit'li icerik gelir" "yok:yok:yok:yok" "$( [ -e "$K/notlar.txt" ] && echo var || echo yok):$( [ -e "$K/eski.txt" ] && echo var || echo yok):$( [ -e "$K/.durum.lock" ] && echo var || echo yok):$( [ -e "$K/src/yarim.sh" ] && echo var || echo yok)"
sonuc "J36 kopyadan kaynaga push kapali" "PUSH-KAPALI-kaynak-dokunulmaz" "$(git -C "$K" remote get-url --push kaynak)"
( cd "$K" && /usr/bin/python3 -c 'import json;m=json.load(open("manifest.json"));m["commands"]["unit_test"]="bash t.sh";json.dump(m,open("manifest.json","w"),indent=2)' && git add -A && git -c user.email=t@t -c user.name=t commit -qm kurulum )
"$KUR" "$K" --dogrula --ana-dal pilot > "$CALISMA/j37-$$.txt" 2>&1; RC=$?
sonuc "J37 kopya: commit sonrasi dogrula, kok ana dalda" "0:evet" "$RC:$(grep -q 'OK    kok klasor ana dalda (pilot)' "$CALISMA/j37-$$.txt" && echo evet || echo hayir)"
rmdir "$KAY/.durum.lock"

echo "-----"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
