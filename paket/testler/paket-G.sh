#!/bin/bash
# Paket G: ASCII disi (Turkce) yollar ve ana dal parametresi (KAPI_ANA_DAL)  (TenetBrain paket G)
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
BETIK="${SC_BETIK:-$SP/../betikler}"
CALISMA="${SC_CALISMA:-$SP/../.calisma/tek-kosu}"
[ -n "$SP" ] && [ -f "$BETIK/kapi.sh" ] || { echo "betik klasoru yok: $BETIK"; exit 2; }
mkdir -p "$CALISMA"

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
son() { tail -1 durum.tsv | cut -f4; }

depo() { # $1 ad, $2 modul klasoru (allowed), $3 ana dal adi
  R="$CALISMA/paket-G-$1-$(date +%s)-$$"; mkdir -p "$R"
  cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
  cd "$R" || exit 1
  git init -q -b main; git config user.email t@t; git config user.name t
  # Kullanicinin olasi yerel ayarina guvenmemek icin quotepath bilerek varsayilan (true) birakilir
  git config core.quotepath true
  mkdir -p tests "$2"
  cat > tests/run.sh <<'T'
#!/bin/bash
set -u
if [ "$#" -gt 0 ]; then L="$*"; else L="$(ls tests/M*.sh)"; fi
rc=0; for f in $L; do bash "$f" || { echo "FAIL $f"; rc=1; }; done; exit $rc
T
  cat > manifest.json <<J
{"limits":{"max_load_1m":999},
 "commands":{"build":"true","lint":"true","typecheck":"true","unit_test":"bash tests/run.sh","integration_test":"true"},
 "required_commands":["build","lint","typecheck","unit_test"],
 "required_integration_commands":["unit_test","integration_test"],
 "protected_paths":["sozlesme/","tests/","manifest.json","kapi.sh","entegrasyon.sh","durum_yaz.sh","aktif-moduller.txt"],
 "modules":{
  "M01":{"risk":"normal","contract_version":"S-v1.0","depends_on":[],"allowed_files":["$2/"],"test_file":"tests/M01.sh","hidden_test_file":""}}}
J
  printf 'test "$(bash "%s/görünüm.sh")" = 42\n' "$2" > tests/M01.sh
  echo 'echo 42' > "$2/görünüm.sh"; printf 'M01\n' > aktif-moduller.txt
  printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
  git add -A; git commit -qm taban
  if [ "$3" != "main" ]; then git branch "$3"; fi
}
teslim() { # $1 dal, $2 taban dal, $3 dosya, $4 icerik
  git checkout -q -b "$1" "$2"; mkdir -p "$(dirname "$3")"; printf '%s\n' "$4" > "$3"; git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main; }

echo "===== Turkce yollar (core.quotepath acik)"
depo tr "PILOTARSİVİ/Görünümler" main
teslim g1 main "PILOTARSİVİ/Görünümler/görünüm.sh" "echo 42 # degisti"
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "G01 izinli Turkce klasorde degisiklik" "0:YESIL" "$?:$(son)"
./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "G02 Turkce yollu teslimin entegrasyonu" "0:BAGLANDI" "$?:$(son)"
: > durum.tsv; teslim g2 main "PILOTARSİVİ/Başka/dosya.sh" "echo x"
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "G03 izin disi Turkce klasor" "1:KIRMIZI" "$?:$(son)"
sonuc "G04 kanitta okunabilir Turkce yol" "evet" "$(grep -q 'PILOTARSİVİ/Başka/dosya.sh' "$(ls -t kanit/M01-kapi-* | head -1)" && echo evet || echo hayir)"
: > durum.tsv; teslim g3 main "PILOTARSİVİ/Görünümler/yeni dosya.sh" "echo y"
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "G05 izinli klasorde bosluklu Turkce dosya adi" "0:YESIL" "$?:$(son)"

echo "===== Ana dal parametresi (KAPI_ANA_DAL)"
depo dal "src/m" pilot
MAIN0=$(git rev-parse main)
export KAPI_ANA_DAL=pilot
teslim d1 pilot "src/m/görünüm.sh" "echo 42 # pilot"
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "G06 pilot dalina gore kapi" "0:YESIL" "$?:$(son)"
sonuc "G07 kanitta pilot dalinin kimligi" "$(git rev-parse --short=12 pilot)" "$(sed -n 's/^Manifest: .*manifest.json @ \(.\{12\}\).*/\1/p' "$(ls -t kanit/M01-kapi-* | head -1)")"
./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "G08 pilot dalina baglama" "0:BAGLANDI" "$?:$(son)"
sonuc "G09 pilot dali teslimi iceriyor" "evet" "$(git merge-base --is-ancestor "$S" pilot && echo evet || echo hayir)"
sonuc "G10 main dokunulmadi" "$MAIN0" "$(git rev-parse main)"
: > durum.tsv; teslim d2 pilot "src/m/görünüm.sh" "echo 42 # pilot 2"
./kapi.sh M01 "$S" >/dev/null 2>&1; ./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
K=$(git rev-parse pilot); git checkout -q pilot; sed -i '' 's#"allowed_files":\["src/m/"\]#"allowed_files":["src/m/x.sh"]#' manifest.json; git commit -qam kural; git checkout -q main
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "G11 pilot dalinda YESIL sonrasi kural kaymasi" "2:HATA" "$?:$(son)"
git branch -f pilot "$K"
: > durum.tsv; git checkout -q pilot; teslim d3 pilot "src/m/görünüm.sh" "echo 42 # pilot 3"; git checkout -q pilot
./kapi.sh M01 "$S" >/dev/null 2>&1; ./durum_yaz.sh DENETIM M01 ATLANDI "$S" S-v1.0 >/dev/null 2>&1
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "G12 pilot dali kokte checkout'ta (ff)" "0:BAGLANDI" "$?:$(son)"
sonuc "G13 ff sonrasi calisma agaci temiz" "temiz" "$(git diff --quiet HEAD && echo temiz || echo kirli)"
git checkout -q main
: > durum.tsv; export KAPI_ANA_DAL=yok-boyle-dal
./kapi.sh M01 "$S" >/dev/null 2>&1; sonuc "G14 var olmayan ana dal, kapi" "2" "$?"
./entegrasyon.sh M01 "$S" >/dev/null 2>&1; sonuc "G15 var olmayan ana dal, entegrasyon" "2" "$?"
unset KAPI_ANA_DAL
echo "-----"
echo "kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ') ; worktree: $(git worktree list | wc -l | tr -d ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
