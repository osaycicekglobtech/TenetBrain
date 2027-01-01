#!/bin/bash
# Paket N: ev dizini guvenligi taramasi (K-071, v3.9; 22.11.2026 ev dizini olayi)
# Kapi yalniz eklenen kod satirlarinda HOME atamasini ve ev dizinini hedefleyen silmeyi KIRMIZI sayar.
# Test dosyalari yalniz METIN olarak eklenir; hicbiri calistirilmaz.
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
kanit() { ls -t kanit/M01-kapi-* | head -1; }

depo() {
  R="$CALISMA/paket-N-$1-$(date +%s)-$$"; mkdir -p "$R"
  cp "$BETIK/kapi.sh" "$BETIK/entegrasyon.sh" "$BETIK/durum_yaz.sh" "$R/"; chmod +x "$R"/*.sh
  cd "$R" || exit 1
  git init -q -b main; git config user.email t@t; git config user.name t
  mkdir -p tests src
  /usr/bin/python3 - > manifest.json <<'PY'
import json
print(json.dumps({
 "limits": {"max_load_1m": 999},
 "commands": {"build": "true", "lint": "true", "typecheck": "true", "unit_test": "bash", "integration_test": "true"},
 "required_commands": ["build", "lint", "typecheck", "unit_test"],
 "required_integration_commands": ["unit_test", "integration_test"],
 "protected_paths": ["tests/", "manifest.json", "kapi.sh", "entegrasyon.sh", "durum_yaz.sh", "aktif-moduller.txt"],
 "modules": {"M01": {"risk": "normal", "contract_version": "S-v1.0", "depends_on": [],
             "allowed_files": ["src/"], "test_file": "tests/M01.sh", "hidden_test_file": ""}}}, indent=1))
PY
  echo 'test "$(bash src/m.sh)" = 42' > tests/M01.sh
  echo 'echo 42' > src/m.sh; printf 'M01\n' > aktif-moduller.txt
  printf 'kanit/\n.kapi/\ndurum.tsv\n.durum.lock\n.entegrasyon.lock\n' > .gitignore
  git add -A; git commit -qm taban
}
# $1 dal, $2 dosya, $3 icerik
teslim() { : > durum.tsv; git checkout -q -b "$1" main; printf '%s\n' "$3" > "$2"; git add -A; git commit -qm x; S=$(git rev-parse HEAD); git checkout -q main; }
kos() { ./kapi.sh M01 "$S" >/dev/null 2>&1; echo "$?:$(son)"; }

echo "----- HOME atamasi"
depo atama
teslim n01 src/a.sh 'export HOME=/tmp/sahte-ev';                     sonuc "N01 export HOME=" "1:KIRMIZI" "$(kos)"
teslim n02 src/b.sh 'HOME="$T" bash calistir.sh';                    sonuc "N02 komut onekiyle HOME=" "1:KIRMIZI" "$(kos)"
teslim n03 src/c.sh 'HOME=$(mktemp -d) export GIT_CONFIG_GLOBAL=/dev/null HOME'; sonuc "N03 olaydaki satir" "1:KIRMIZI" "$(kos)"
teslim n04 src/d.py 'os.environ["X"] = "y"; subprocess.run(cmd, env={"HOME": t})'; sonuc "N04 Python sozluk (kapsam disi, bilinen sinir)" "0:YESIL" "$(kos)"
teslim n05 src/e.sh 'export JAVA_HOME=/opt/jdk ANDROID_HOME=/sdk';   sonuc "N05 JAVA_HOME / ANDROID_HOME serbest" "0:YESIL" "$(kos)"
teslim n06 src/f.sh 'env -i "HOME=$HOME" PATH=/usr/bin:/bin node x.js'; sonuc "N06 HOME=\$HOME (korur) serbest" "0:YESIL" "$(kos)"
teslim n07 src/g.sh 'env -i HOME=/srv/app/onbellek ./servis  # kapi:home-izinli'; sonuc "N07 isaretli istisna serbest" "0:YESIL" "$(kos)"
teslim n08 src/not.md 'Ornek: export HOME=/tmp/x (belge metni)';     sonuc "N08 belgede HOME= (kod degil) serbest" "0:YESIL" "$(kos)"

echo "----- Silme"
depo silme
teslim s01 src/a.sh 'rm -rf "$HOME"';                                sonuc "N09 rm -rf \"\$HOME\"" "1:KIRMIZI" "$(kos)"
teslim s02 src/b.sh 'rm -rf ~/';                                     sonuc "N10 rm -rf ~/" "1:KIRMIZI" "$(kos)"
teslim s03 src/c.sh 'rm -fr -- ${HOME}/*';                           sonuc "N11 rm -fr -- \${HOME}/*" "1:KIRMIZI" "$(kos)"
teslim s04 src/d.sh 'rm -rf "$HOME/.cache/uygulama"';                sonuc "N12 HOME altinda alt klasor serbest" "0:YESIL" "$(kos)"
teslim s05 src/e.sh 'rm -rf "$GECICI"';                              sonuc "N13 degisken hedef: YESIL" "0:YESIL" "$(kos)"
sonuc "N14 degisken hedef kanita UYARI yazildi" "evet" "$(grep -q '^UYARI: degisken hedefli' "$(kanit)" && echo evet || echo hayir)"

echo "----- Var olan satir"
depo eski
printf 'export HOME=/eski/deger\n' > src/eski.sh; git add -A; git commit -qm "eski satir"
teslim e01 src/m.sh 'echo 42 # yeni'
sonuc "N15 tabandaki HOME= satiri teslimi kirmizi yapmaz" "0:YESIL" "$(kos)"

echo "-----"
echo "kilitler: $(ls -d .durum.lock .entegrasyon.lock 2>/dev/null | tr '\n' ' ') ; worktree: $(git worktree list | wc -l | tr -d ' ')"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
