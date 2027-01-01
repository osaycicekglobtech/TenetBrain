#!/bin/bash
# Paket F: manifest kimligi yarisi (Codex v3.1 bulgusu). Kullanim: yaris.sh <surum>  (TenetBrain paket F)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"
R="$CALISMA/paket-F-$(date +%s)-$$"; mkdir -p "$R" "$R-sarmal"
cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
GERCEK_PY="$(command -v python3)"
# Sarmalayici: YARIS_KOK tanimliysa ilk python3 cagrisinda main'e kapsami daraltan commit atar, sonra gercek python3'e gecer
cat > "$R-sarmal/python3" <<S
#!/bin/bash
if [ -n "\${YARIS_KOK:-}" ] && [ ! -e "\$YARIS_KOK/.yaris-oldu" ]; then
  touch "\$YARIS_KOK/.yaris-oldu"
  sed -i '' 's#"allowed_files":\["src/m/"\]#"allowed_files":["src/m/g.sh"]#' "\$YARIS_KOK/manifest.json"
  git -C "\$YARIS_KOK" commit -qam "yaris: M01 kapsami daraltildi" >/dev/null
fi
exec "$GERCEK_PY" "\$@"
S
chmod +x "$R-sarmal/python3"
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
printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n.yaris-oldu\n' > .gitignore
git add -A; git commit -qm taban
ESKI_MAIN=$(git rev-parse main)

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }

git checkout -qb t1; printf 'echo 42\n# degisti\n' > src/m/f.sh; git commit -qam x; S=$(git rev-parse HEAD); git checkout -q main
PATH="$R-sarmal:$PATH" YARIS_KOK="$R" ./kapi.sh M01 "$S" >/dev/null 2>&1; KC=$?
YENI_MAIN=$(git rev-parse main)
sonuc "F01 yaris oldu: kapi sirasinda main ilerledi" "evet" "$([ "$YENI_MAIN" != "$ESKI_MAIN" ] && echo evet || echo hayir)"
KANIT=$(ls -t kanit/M01-kapi-* | head -1); KSHA=$(sed -n 's/^Manifest: main:manifest.json @ //p' "$KANIT")
sonuc "F02 kapi (eski kurallarla) sonucu" "0:YESIL" "$KC:$(son)"
sonuc "F03 kanittaki manifest kimligi = kapinin okudugu eski main" "${ESKI_MAIN:0:12}" "${KSHA:0:12}"
./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "F04 entegrasyon: yeni kural src/m/f.sh'yi kapsam disi birakti" "2:HATA" "$?:$(son)"
sonuc "F05 main'e kapsam disi teslim girmedi" "${YENI_MAIN:0:12}" "$(git rev-parse --short=12 main)"
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "F06 kapi yeni kurallarla yeniden: kapsam disi" "1:KIRMIZI" "$?:$(son)"
: > durum.tsv; git checkout -qb t2; printf 'echo yeni\n' > src/m/g.sh; git add -A; git commit -qm y; S2=$(git rev-parse HEAD); git checkout -q main
./kapi.sh M01 "$S2" >/dev/null 2>&1; sonuc "F07 yeni kurala uygun teslim, kapi" "0:YESIL" "$?:$(son)"
./durum_yaz.sh DENETIM M01 ATLANDI "$S2" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S2" >/dev/null 2>&1; sonuc "F08 yeni kurala uygun teslim, entegrasyon" "0:BAGLANDI" "$?:$(son)"
# Kapi betigi farki: kayitli olmayan degistirilmis kapi.sh ile kosu
: > durum.tsv; git checkout -qb t3; printf 'echo yeni2\n' > src/m/g.sh; git commit -qam z; S3=$(git rev-parse HEAD); git checkout -q main
cp kapi.sh "$R-sarmal/kapi-degisik.sh"; echo "# yerel degisiklik" >> "$R-sarmal/kapi-degisik.sh"
bash "$R-sarmal/kapi-degisik.sh" M01 "$S3" >/dev/null 2>&1; ./durum_yaz.sh DENETIM M01 ATLANDI "$S3" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S3" >/dev/null 2>&1; sonuc "F09 kapi main'dekinden farkli kapi.sh ile kostu" "2:HATA" "$?:$(son)"
./kapi.sh M01 "$S3" >/dev/null 2>&1; ./durum_yaz.sh DENETIM M01 ATLANDI "$S3" S-v1.0 >/dev/null 2>&1
sonuc "F10 kapi main'deki betikle yeniden" "YESIL" "$(tail -2 durum.tsv | head -1 | cut -f4)"
./entegrasyon.sh M01 "$S3" >/dev/null 2>&1; sonuc "F11 entegrasyon" "0:BAGLANDI" "$?:$(son)"
echo "-----"
echo "kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ') ; worktree: $(git worktree list | wc -l | tr -d ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
