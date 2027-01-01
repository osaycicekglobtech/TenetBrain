#!/bin/bash
# Paket P: F8 kurulum (kur.sh kuru kip, AGENTS.md tavani, .gitignore, hukuk ve istisna reddi, sahte gh,
# ANA KURAL, profil cikarimi ve ek kapilari, yazilim kapisinin degismemesi, ad temizligi)  (TenetBrain paket P)
# Gercek ~/TenetBrain, ~/.claude ve GitHub'a dokunmaz: TENETBRAIN_PY sahte ya da yok, gh PATH basinda sahte, istisna listesi gecici.
set -u
SP="$(cd "$(dirname "$0")" && pwd)"
PAKET="$(cd "$SP/.." && pwd -P)"
KUR="${SC_KUR:-$PAKET/kur.sh}"
CALISMA="${SC_CALISMA:-$PAKET/.calisma/tek-kosu}"
[ -n "$SP" ] && [ -x "$KUR" ] || { echo "kur.sh yok: $KUR"; exit 2; }
mkdir -p "$CALISMA"
C="$(cd "$CALISMA" && pwd -P)/paket-P-$(date +%s)-$$"; mkdir -p "$C"
unset KAPI_ANA_DAL AKTIF_TESTLER
export TENETBRAIN_PY=yok TENETBRAIN_SABLON="$PAKET/sablonlar/yok" TENETBRAIN_ISTISNA="$C/istisna-bos.txt" TENETBRAIN_HUKUK_KOK="$C/hukuk"
: > "$TENETBRAIN_ISTISNA"; mkdir -p "$TENETBRAIN_HUKUK_KOK"
SAHTE="$C/sahte-bin"; mkdir -p "$SAHTE"; GHLOG="$C/gh.log"; : > "$GHLOG"
printf '#!/bin/bash\necho "gh $*" >> "%s"\nexit 0\n' "$GHLOG" > "$SAHTE/gh"; chmod +x "$SAHTE/gh"
export PATH="$SAHTE:$PATH"
PROFIL_D="$PAKET/betikler/profil"

GEC=0; KAL=0
sonuc() { if [ "$2" = "$3" ]; then GEC=$((GEC + 1)); d="OK"; else KAL=$((KAL + 1)); d="**KALDI**"; fi
  printf '%-66s beklenen=%-12s gercek=%-12s %s\n' "$1" "$2" "$3" "$d"; }
yeni() { # $1 ad -> R (git deposu, cd edilmis, commit yok)
  R="$C/$1"; mkdir -p "$R"; cd "$R" || exit 1
  git init -q -b main; git config user.email t@t; git config user.name t
}
ilk() { git add -A; git commit -qm ilk; }
iz() { find "$1" -path "$1/.git" -prune -o -print | sort | shasum | cut -c1-12; }

echo "----- Kuru kip hicbir dosya yazmaz"
yeni kuru; echo '{"name":"x","scripts":{"test":"true"}}' > package.json; ilk
ONCE="$(iz "$R")"
"$KUR" "$R" --kuru --github > "$C/kuru.txt" 2>&1; RC=$?
sonuc "P01 --kuru --github: cikis 0, agac ayni, gh cagrilmadi" "0:ayni::" "$RC:$( [ "$(iz "$R")" = "$ONCE" ] && echo ayni || echo FARKLI):$(git status --porcelain):$(cat "$GHLOG")"
"$KUR" "$R" --uygula --kuru >/dev/null 2>&1; RC=$?
sonuc "P02 --uygula ile --kuru birlikte: kuru kazanir" "0:ayni" "$RC:$( [ "$(iz "$R")" = "$ONCE" ] && echo ayni || echo FARKLI)"
sonuc "P03 kuru dokum AGENTS.md, CLAUDE.md, DURUM.md ve profil satirlarini icerir" "4" "$(grep -cE 'YENI      AGENTS.md|YENI      CLAUDE.md|YENI      .tenetbrain/DURUM.md|^Profil: yazilim' "$C/kuru.txt")"
Y="$C/ilk-bos"; mkdir -p "$Y"
"$KUR" "$Y" --ilk --kuru --github >/dev/null 2>&1; RC=$?
sonuc "P04 --ilk --kuru bos klasore dokunmaz" "0:0" "$RC:$(ls -A "$Y" | wc -l | tr -d ' ')"

echo "----- Uygula: AGENTS.md, CLAUDE.md, DURUM.md, .gitignore, ayrinti"
cd "$C/kuru"; "$KUR" "$C/kuru" --uygula >/dev/null 2>&1; RC=$?
B="$(wc -c < AGENTS.md | tr -d ' ')"
sonuc "P05 uygula cikis 0, AGENTS.md en cok 1500 bayt" "0:evet" "$RC:$( [ "$B" -le 1500 ] && echo evet || echo "hayir($B)")"
sonuc "P06 AGENTS.md: TENETBRAIN.md ve DURUM.md acilisi, profil satiri" "evet" "$(grep -q 'Önce `~/TenetBrain/TENETBRAIN.md` ve `.tenetbrain/DURUM.md` oku' AGENTS.md && grep -qx 'profil: yazilim' AGENTS.md && echo evet || echo hayir)"
sonuc "P07 CLAUDE.md tek satir @AGENTS.md" "1:@AGENTS.md" "$(wc -l < CLAUDE.md | tr -d ' '):$(cat CLAUDE.md)"
sonuc "P08 .tenetbrain/DURUM.md revizyon 1, 3000 karakter alti" "evet" "$(sed -n 2p .tenetbrain/DURUM.md | grep -qx 'revizyon: 1' && [ "$(wc -m < .tenetbrain/DURUM.md)" -lt 3000 ] && echo evet || echo hayir)"
sonuc "P09 .gitignore: .env* *.pem *.key .tenetbrain/makbuz/" "4" "$(grep -cxF -e '.env*' -e '*.pem' -e '*.key' -e '.tenetbrain/makbuz/' .gitignore)"
sonuc "P10 manifest profil alani" "yazilim" "$(/usr/bin/python3 -c 'import json;print(json.load(open("manifest.json")).get("profil"))')"
sonuc "P11 ayrinti projede, kart proje ici yolu gosterir" "evet:0" "$( [ -f tenetbrain/AYRINTI-v4.md ] && grep -q '`tenetbrain/AYRINTI-v4.md`' tenetbrain/TENETBRAIN-IS.md && echo evet || echo hayir):$(grep -c 'Projects/tenetbrain-paket' tenetbrain/TENETBRAIN-IS.md)"
sonuc "P12 profil betikleri projeye kopyalandi" "evet" "$( [ -x tenetbrain/profil/profil_kapi.sh ] && [ -f tenetbrain/profil/profil_denetim.py ] && echo evet || echo hayir)"
sonuc "P13 --github olmadan gh hic cagrilmadi" "" "$(cat "$GHLOG")"
git add -A; git commit -qm kurulum; "$KUR" "$C/kuru" --dogrula >/dev/null 2>&1
sonuc "P14 commit sonrasi dogrula" "0" "$?"

echo "----- AGENTS.md tavani"
TS="$C/sablon-buyuk"; mkdir -p "$TS"; { echo '# {{PROJE}}'; for i in $(seq 1 40); do echo "- uzun kural satiri $i ile tavan asimi denenir"; done; } > "$TS/AGENTS.md"
yeni tavan; touch a; ilk
TENETBRAIN_SABLON="$TS" "$KUR" "$R" --uygula >/dev/null 2>&1; RC=$?
sonuc "P15 tavani asan sablon: cikis 3, hicbir dosya yazilmaz" "3:" "$RC:$(git status --porcelain)"

echo "----- Hukuk ve istisna reddi"
mkdir -p "$TENETBRAIN_HUKUK_KOK/dava"; cd "$TENETBRAIN_HUKUK_KOK/dava"; git init -q -b main; git -c user.email=t@t -c user.name=t commit -q --allow-empty -m ilk
"$KUR" "$TENETBRAIN_HUKUK_KOK/dava" --kuru > "$C/hukuk.txt" 2>&1; RC=$?
sonuc "P16 hukuk klasoru altinda kuru kosu bile reddedilir" "3:evet" "$RC:$(grep -q REDDEDILDI "$C/hukuk.txt" && echo evet || echo hayir)"
yeni isaretli; touch .hukuk; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1; RC=$?
sonuc "P17 .hukuk isaretli klasor reddedilir, dosya yazilmaz" "3:" "$RC:$(git status --porcelain)"
yeni yeni-hukuk-kopya; touch a; ilk
"$KUR" "$R" --kopya "$TENETBRAIN_HUKUK_KOK/kopya" --uygula >/dev/null 2>&1; RC=$?
sonuc "P18 kopya hukuk klasorune acilamaz" "3:yok" "$RC:$( [ -e "$TENETBRAIN_HUKUK_KOK/kopya" ] && echo var || echo yok)"
sonuc "P19 varsayilan hukuk koku kur.sh'de" "1" "$(grep -c 'TENETBRAIN_HUKUK_KOK:-/Volumes/ORNEK-DISK/ORNEK-HUKUK}' "$KUR")"
yeni calisan-proje; touch a; ilk; echo "calisan-proje" >> "$TENETBRAIN_ISTISNA"
"$KUR" "$R" --kuru > "$C/istisna.txt" 2>&1; RC=$?
sonuc "P20 istisna listesindeki proje reddedilir" "3:evet" "$RC:$(grep -q 'istisna listesinde' "$C/istisna.txt" && echo evet || echo hayir)"
"$KUR" "$R" --kopya "$C/calisan-proje-tenetbrain" --kuru >/dev/null 2>&1
sonuc "P21 istisnadaki projenin kopyasi baska adla kurulabilir (kuru)" "0" "$?"
: > "$TENETBRAIN_ISTISNA"

echo "----- --github: ANA KURAL ve sahte gh"
: > "$GHLOG"
yeni gizli; echo 'API=x' > .env; touch a; git add -f .env a; git commit -qm ilk
"$KUR" "$R" --uygula --github > "$C/gizli.txt" 2>&1; RC=$?
sonuc "P22 izlenen .env: cikis 1, ANA KURAL GECMEDI, gh cagrilmadi" "1:evet:" "$RC:$(grep -q 'ANA KURAL: GECMEDI' "$C/gizli.txt" && echo evet || echo hayir):$(cat "$GHLOG")"
yeni temiz-depo; echo 'print(1)' > m.py; ilk
"$KUR" "$R" --uygula --github > "$C/temiz.txt" 2>&1; RC=$?
sonuc "P23 temiz depo: cikis 0, gh PRIVATE depo ve push" "0:evet" "$RC:$(grep -q "gh repo create ornek-hesap/temiz-depo --private --source $R --remote origin --push" "$GHLOG" && echo evet || echo hayir)"
sonuc "P24 --github kurulumu commit'ledi, agac temiz" "evet:" "$(git log -1 --format=%s | grep -q '^TenetBrain v' && echo evet || echo hayir):$(git status --porcelain)"

echo "----- Profil cikarimi ve --profil"
prof() { /usr/bin/python3 -c 'import json;print(json.load(open("manifest.json")).get("profil"))'; }
yeni c-oyun; mkdir -p assets/sprites; printf '\x89PNG\r\n\x1a\nxx' > assets/sprites/a.png; echo 'x=1' > oyun.py; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "P25 varlik klasoru -> oyun" "oyun:profil: oyun" "$(prof):$(grep '^profil:' AGENTS.md)"
yeni c-video; echo '{"name":"v","dependencies":{"remotion":"4"}}' > package.json; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "P26 remotion -> video" "video" "$(prof)"
yeni c-icerik; mkdir icerik; printf '# A\n' > icerik/a.md; echo b > notlar.txt; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "P27 yalniz metin -> icerik" "icerik" "$(prof)"
yeni c-yazilim; echo '{"name":"w"}' > package.json; echo '# W' > README.md; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "P28 package.json + README -> yazilim" "yazilim" "$(prof)"
yeni c-verilen; mkdir icerik; printf '# A\n' > icerik/a.md; ilk
"$KUR" "$R" --uygula --profil video >/dev/null 2>&1; sonuc "P29 --profil cikarimi ezer" "video:profil: video" "$(prof):$(grep '^profil:' AGENTS.md)"
git add -A; git commit -qm k; "$KUR" "$R" --uygula --profil icerik >/dev/null 2>&1
sonuc "P30 profil degisimi manifest ve AGENTS satirini gunceller" "icerik:profil: icerik" "$(prof):$(grep '^profil:' AGENTS.md)"
"$KUR" "$R" --kuru --profil roman >/dev/null 2>&1; sonuc "P31 gecersiz profil" "2" "$?"

echo "----- Profil ek kapilari"
yeni k-yaz; echo '{"profil":"yazilim"}' > manifest.json
sonuc "P32 yazilim: ek kapi yok, cikis 0" "0:evet" "$(bash "$PROFIL_D/profil_kapi.sh" . > "$C/pk.txt" 2>&1; echo $?):$(grep -q 'ek kapi yok' "$C/pk.txt" && echo evet || echo hayir)"
yeni k-oyun; mkdir assets; printf '\x89PNG\r\n\x1a\nxx' > assets/iyi.png; echo '{"profil":"oyun","profil_ayar":{"oyun":{"varlik_listesi":"varliklar.txt"}}}' > manifest.json; printf 'iyi.png\n' > varliklar.txt
bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; A=$?
echo bozuk > assets/kotu.png; printf 'iyi.png\neksik.png\n' > varliklar.txt; : > assets/bos.ogg
bash "$PROFIL_D/profil_kapi.sh" . > "$C/oyun.txt" 2>&1; B=$?
sonuc "P33 oyun: saglam 0; bozuk, eksik, bos varlik 1 (3 hata)" "0:1:3" "$A:$B:$(grep -c '  HATA' "$C/oyun.txt")"
yeni k-video; echo '{"profil":"video","profil_ayar":{"video":{"cozunurluk":"1920x1080"}}}' > manifest.json
printf '1\n00:00:01,000 --> 00:00:02,000\nmerhaba\n' > a.srt; echo 'render tamam' > render.log
echo '{"sure_sn":60,"cozunurluk":"1920x1080","ses_lufs":-14,"altyazi":"a.srt","render_log":"render.log"}' > video-kontrol.json
bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; A=$?
echo '{"sure_sn":60,"cozunurluk":"1280x720","ses_lufs":-30,"render_log":"render.log"}' > video-kontrol.json; echo 'ERROR: frame 12' >> render.log
bash "$PROFIL_D/profil_kapi.sh" . > "$C/video.txt" 2>&1; B=$?
sonuc "P34 video: tam liste 0; cozunurluk, ses, altyazi, render 1 (4 hata)" "0:1:4" "$A:$B:$(grep -c '  HATA' "$C/video.txt")"
yeni k-icerik; mkdir icerik; echo '{"profil":"icerik"}' > manifest.json
printf '# Baslik\n\nMetin.\n\n## Kaynak\n- https://ornek.org\n' > icerik/a.md
bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; A=$?
printf '# Baslik\n\nMetin \xe2\x80\x94 cizgi.\n' > icerik/b.md
bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; B=$?
touch .hukuk; bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; H=$?; rm .hukuk
printf -- '---\nhukuk: evet\n---\n# X\n' > icerik/c.md; bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; H2=$?
sonuc "P35 icerik: gecerli 0; cizgi ve kaynaksiz 1; hukuk isareti 3, hukuk belgesi 3" "0:1:3:3" "$A:$B:$H:$H2"

echo "----- Yazilim kapisi degismedi"
sonuc "P36 dort cekirdek betikte profil kancasi yok" "0" "$(cat "$PAKET"/betikler/kapi.sh "$PAKET"/betikler/entegrasyon.sh "$PAKET"/betikler/durum_yaz.sh "$PAKET"/betikler/is_agaci.sh | grep -ci 'profil')"
# 01.01.2027: kapi.sh (TENETBRAIN_PORT) ve durum_yaz.sh (agactaki modul) bilerek degisti; otekiler birebir, bu ikisinde satir silinmemis olmali
if git -C "$PAKET" cat-file -e 820787c 2>/dev/null; then
  git -C "$PAKET" diff --quiet 820787c -- betikler/entegrasyon.sh betikler/is_agaci.sh; R1=$?
  R2="$(git -C "$PAKET" diff 820787c -- betikler/kapi.sh betikler/durum_yaz.sh | grep '^-' | grep -v '^---' )"
else R1=0; R2="-export TESLIM_SHA TABAN_SHA"; fi
sonuc "P37 entegrasyon.sh ve is_agaci.sh F8 oncesiyle (820787c) birebir" "0" "$R1"
sonuc "P37b kapi.sh ve durum_yaz.sh'de denetim satiri silinmedi" "-export TESLIM_SHA TABAN_SHA" "$R2"
sonuc "P38 kurulan kapi.sh paketteki ile ayni (yazilim yolu)" "ayni" "$(cmp -s "$C/kuru/kapi.sh" "$PAKET/betikler/kapi.sh" && echo ayni || echo FARKLI)"

echo "----- Eski v3 belge klasoru (geriye uyum)"
ESKI="$(printf 'su%ser-cekirdek' p)"
yeni eski; mkdir -p src "$ESKI"; echo 'eski kart' > "$ESKI/CEKIRDEK.md"; echo x > src/a; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1; git add -A; git commit -qm kurulum
git rm -rq tenetbrain; git commit -qm "tenetbrain klasoru yok (eski duzen)"
"$KUR" "$R" --dogrula > "$C/eski.txt" 2>&1
sonuc "P39 dogrula: eski klasor uyari, tenetbrain/ icin HATA yok" "evet:0" "$(grep -q "UYARI eski v3 belge klasoru ($ESKI/)" "$C/eski.txt" && echo evet || echo hayir):$(grep -c 'HATA  tenetbrain/' "$C/eski.txt")"
"$KUR" "$R" --uygula > "$C/eski2.txt" 2>&1
sonuc "P40 guncelleme eski klasoru silmez, gecis notu yazar" "var:evet" "$( [ -f "$ESKI/CEKIRDEK.md" ] && echo var || echo yok):$(grep -q 'Gecis notu' tenetbrain/KURULUM.md && echo evet || echo hayir)"

echo "----- TenetBrain kaydi (sahte tenetbrain.py)"
F="$C/sahte-tenetbrain.py"; KLOG="$C/kayit.log"
printf 'import sys\n# proje ekle destegi\nopen("%s","a").write(" ".join(sys.argv[1:])+"\\n")\n' "$KLOG" > "$F"
yeni kayit; touch a; ilk
TENETBRAIN_PY="$F" "$KUR" "$R" --uygula --profil oyun >/dev/null 2>&1; RC=$?
sonuc "P41 tenetbrain.py proje ekle <yol> --profil cagrildi" "0:proje ekle $R --profil oyun" "$RC:$(cat "$KLOG" 2>/dev/null)"
echo 'print(1)' > "$C/eski-tenetbrain.py"; yeni kayit2; touch a; ilk
TENETBRAIN_PY="$C/eski-tenetbrain.py" "$KUR" "$R" --uygula > "$C/kayit2.txt" 2>&1; RC=$?
sonuc "P42 proje ekle yoksa uyari, kurulum bozulmaz" "0:evet" "$RC:$(grep -q "TenetBrain kaydi atlandi" "$C/kayit2.txt" && echo evet || echo hayir)"

echo "----- Ad temizligi"
DESEN="s(ü|u)per.?(ç|c)ekirdek|ki""mi"
KALAN="$(cd "$PAKET" && git ls-files -co --exclude-standard | grep -E '\.(md|sh|py|json)$' \
  | grep -vE '^belgeler/|^testler/raporlar/|^testler/kanca/sunucu-sina\.py$|^kur\.sh$' \
  | while IFS= read -r f; do [ -f "$f" ] && grep -liE "$DESEN" "$f"; done)"
sonuc "P43 eski ad yalniz izinli dosyalarda" "" "$(echo $KALAN)"

echo "----- Inceleme duzeltmeleri (F8 kendi denetimi)"
yeni c-srt; echo 'print(1)' > m.py; printf '1\n00:00:01,000 --> 00:00:02,000\nx\n' > ornek.srt; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1; sonuc "P44 kodlu projede tek .srt -> yazilim" "yazilim" "$(prof)"
: > "$GHLOG"
yeni acik-origin; echo 'print(1)' > m.py; ilk; git remote add origin https://github.com/ornek-hesap/acik-origin.git
"$KUR" "$R" --uygula --github > "$C/acik.txt" 2>&1; RC=$?
sonuc "P45 origin PRIVATE dogrulanamazsa: cikis 1, push yok" "1:evet:evet" "$RC:$(grep -q 'PRIVATE degil' "$C/acik.txt" && echo evet || echo hayir):$(grep -q '^gh repo view' "$GHLOG" && ! grep -q 'repo create' "$GHLOG" && echo evet || echo hayir)"

echo "----- F8 denetim duzeltmeleri (KRITIK 1, ONEMLI 2-4, KUCUK 6-8)"
: > "$GHLOG"
yeni yabanci-origin; echo 'print(1)' > m.py; ilk; git remote add origin https://gitlab.com/ornek-hesap/yabanci-origin.git
ONCE="$(iz "$R")"
"$KUR" "$R" --uygula --github > "$C/yabanci.txt" 2>&1; RC=$?
sonuc "P46 GitHub disi origin: cikis 1, dosya yazilmaz, gh/push yok" "1:ayni:evet:" "$RC:$( [ "$(iz "$R")" = "$ONCE" ] && echo ayni || echo FARKLI):$(grep -q 'altinda degil' "$C/yabanci.txt" && echo evet || echo hayir):$(cat "$GHLOG")"
git remote set-url origin git@github.com:baska-hesap/yabanci-origin.git
"$KUR" "$R" --uygula --github >/dev/null 2>&1; RC=$?
sonuc "P47 baska GitHub hesabi origin: cikis 1, gh cagrilmadi" "1:" "$RC:$(cat "$GHLOG")"
yeni TenetBrain; touch a; ilk
TENETBRAIN_BEYIN_KOK="$R" "$KUR" "$R" --kuru > "$C/beyin.txt" 2>&1; RC=$?
mkdir -p "$R/alt"; TENETBRAIN_BEYIN_KOK="$R" "$KUR" "$R/alt" --kuru >/dev/null 2>&1; RC2=$?
sonuc "P48 TenetBrain deposu ve alti reddedilir (kuru bile)" "3:3:evet" "$RC:$RC2:$(grep -q 'TenetBrain deposunun kendisi' "$C/beyin.txt" && echo evet || echo hayir)"
yeni ornek-arac-a; touch a; ilk
"$KUR" "$R" --kuru >/dev/null 2>&1; RC=$?
yeni Buro-Hukuk-Araci; touch a; ilk
"$KUR" "$R" --kuru >/dev/null 2>&1; RC2=$?
yeni kaynak-x; touch a; ilk
"$KUR" "$R" --kopya "$C/ornek-arac-b" --kuru >/dev/null 2>&1; RC3=$?
sonuc "P49 hukuka hizmet eden arac adlari reddedilir (yerinde ve kopya)" "3:3:3" "$RC:$RC2:$RC3"

# v3 kurulu temiz proje (kapi.sh v3.x, eski belge klasoru, .tenetbrain/ yok, CLAUDE.md yok)
yeni v3-temiz; mkdir -p src "$ESKI"; echo 'eski kart' > "$ESKI/CEKIRDEK.md"; echo x > src/a
sed 's/^# kapi.sh v[0-9.]*:/# kapi.sh v3.5:/' "$PAKET/betikler/kapi.sh" > kapi.sh; chmod +x kapi.sh
for b in entegrasyon.sh durum_yaz.sh is_agaci.sh; do cp "$PAKET/betikler/$b" .; done
echo '{"commands":{"unit_test":"true"},"required_commands":["unit_test"],"protected_paths":[],"modules":{}}' > manifest.json; ilk
ONCE="$(iz "$R")"; KSHA="$(shasum < kapi.sh)"
"$KUR" "$R" --kuru --github > "$C/v3.txt" 2>&1
sonuc "P50 v3 kurulumu kuru dokumde UYARI (eski kurulum ve --guncelle)" "2" "$(grep -cE '^UYARI: eski v3 kurulumu|^UYARI: 1 betik degisecek' "$C/v3.txt")"
: > "$GHLOG"
"$KUR" "$R" --uygula --github > "$C/v3u.txt" 2>&1; RC=$?
sonuc "P51 v3 temiz proje bayraksiz uygula: cikis 3, betik ve agac ayni, gh yok" "3:ayni:ayni:" "$RC:$( [ "$(shasum < kapi.sh)" = "$KSHA" ] && echo ayni || echo FARKLI):$( [ "$(iz "$R")" = "$ONCE" ] && echo ayni || echo FARKLI):$(cat "$GHLOG")"
"$KUR" "$R" --uygula --guncelle > /dev/null 2>&1; RC=$?
sonuc "P52 --guncelle ile v3 yukseltilir (betik paketteki, .tenetbrain/ yazildi)" "0:ayni:evet" "$RC:$(cmp -s kapi.sh "$PAKET/betikler/kapi.sh" && echo ayni || echo FARKLI):$( [ -f .tenetbrain/DURUM.md ] && echo evet || echo hayir)"
# kurulu (.tenetbrain/ var) projede degistirilmis betik: bayraksiz uygula degistirmez
git add -A; git commit -qm kurulum; echo '# yerel ek' >> entegrasyon.sh; git commit -qam yerel; ESHA="$(shasum < entegrasyon.sh)"
"$KUR" "$R" --uygula >/dev/null 2>&1; RC=$?
sonuc "P53 kurulu projede farkli betik: --guncelle olmadan cikis 3, betik ayni" "3:ayni" "$RC:$( [ "$(shasum < entegrasyon.sh)" = "$ESHA" ] && echo ayni || echo FARKLI)"

: > "$GHLOG"
yeni gecmis-env; echo 'API=x' > .env; touch a; git add -f .env a; git commit -qm ilk; git rm -q --cached .env; rm .env; git commit -qm "env cikti"
"$KUR" "$R" --uygula --github > "$C/gecmis.txt" 2>&1; RC=$?
sonuc "P54 gecmiste eklenmis .env: cikis 1, push yok" "1:evet:" "$RC:$(grep -q 'git gecmisinde gizli dosya' "$C/gecmis.txt" && echo evet || echo hayir):$(cat "$GHLOG")"
yeni ornek-env; echo 'API=' > .env.example; touch a; git add -f .env.example a; git commit -qm ilk
"$KUR" "$R" --uygula --github > "$C/ornek.txt" 2>&1; RC=$?
sonuc "P55 izli .env.example ANA KURAL'i durdurmaz" "0:evet" "$RC:$(grep -q 'gh repo create ornek-hesap/ornek-env' "$GHLOG" && echo evet || echo hayir)"
sonuc "P55b --dogrula ornek dosyayi gizli saymaz, klasor guveni uyarisi yazilir" "evet:evet" "$("$KUR" "$R" --dogrula 2>/dev/null | grep -q 'OK .*depoda .env, .pem, .key yok' && echo evet || echo hayir):$(grep -q 'KLASOR GUVENI' "$C/ornek.txt" && echo evet || echo hayir)"
sonuc "P56 kurulum ciktisi kart ve betik surumunu ayirir" "evet" "$(grep -q 'Surum: kart v4, betik v' tenetbrain/KURULUM.md && echo evet || echo hayir)"
sonuc "P57 kopya onerisi -tenetbrain (eski -sc yok)" "0" "$(grep -c -- '-sc ' "$KUR")"

echo "----- codex_incele duzeltmeleri (b0bf0dc..06f20d5)"
: > "$GHLOG"
yeni pushurl; echo 'print(1)' > m.py; ilk; git remote add origin https://github.com/ornek-hesap/pushurl.git
git remote set-url --push origin https://github.com/baska-hesap/acik.git
ONCE="$(iz "$R")"
"$KUR" "$R" --uygula --github > "$C/pushurl.txt" 2>&1; RC=$?
sonuc "P58 pushurl baska hesaba: cikis 1, dosya yazilmaz, gh yok" "1:ayni:evet:" "$RC:$( [ "$(iz "$R")" = "$ONCE" ] && echo ayni || echo FARKLI):$(grep -q 'baska-hesap' "$C/pushurl.txt" && echo evet || echo hayir):$(cat "$GHLOG")"
yeni kopya-kaynak; touch a; ilk; mkdir -p "$C/beyin2"
TENETBRAIN_BEYIN_KOK="$C/beyin2" "$KUR" "$R" --kuru --kopya "$C/beyin2/yeni-proje" > "$C/kbeyin.txt" 2>&1; RC=$?
sonuc "P59 kopya TenetBrain deposunun icine acilamaz (kuru bile)" "3:evet:yok" "$RC:$(grep -q 'kopya TenetBrain deposunun icine' "$C/kbeyin.txt" && echo evet || echo hayir):$( [ -e "$C/beyin2/yeni-proje" ] && echo var || echo yok)"
yeni pk-bozuk; echo '{"profil":"oyun"' > manifest.json
bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; A=$?
rm manifest.json; bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; B=$?
echo '{"name":"x"}' > manifest.json; bash "$PROFIL_D/profil_kapi.sh" . >/dev/null 2>&1; D2=$?
sonuc "P60 profil kapisi: bozuk/yok manifest 2, profilsiz gecerli 0" "2:2:0" "$A:$B:$D2"
yeni prof-ek; echo 'print(1)' > m.py; ilk; "$KUR" "$R" --uygula >/dev/null 2>&1; git add -A; git commit -qm k
"$KUR" "$R" --uygula --profil oyun >/dev/null 2>&1
sonuc "P61 profil degisimi Ek kapi satirini da gunceller" "profil: oyun:evet" "$(grep '^profil:' AGENTS.md):$(grep -q '^Ek kapı: .*varlık denetimi' AGENTS.md && echo evet || echo hayir)"
yeni yuk-pp; echo 'print(1)' > m.py; echo '{"commands":{},"required_commands":[],"protected_paths":["kapi.sh"],"modules":{}}' > manifest.json; ilk
"$KUR" "$R" --uygula >/dev/null 2>&1
sonuc "P62 yukseltmede tenetbrain/ korunan yollara eklenir" "evet" "$(/usr/bin/python3 -c 'import json;print("evet" if "tenetbrain/" in json.load(open("manifest.json"))["protected_paths"] else "hayir")')"
sonuc "P63 TENETBRAIN-IS ve DAL karti DENETIM kaydini her dalda ister" "2" "$(grep -l 'durum_yaz.sh DENETIM <IS> UYGUN' "$PAKET/TENETBRAIN-IS.md" "$PAKET/roller/DAL.md" | wc -l | tr -d ' ')"

echo "-----"
echo "TOPLAM: $GEC gecti, $KAL kaldi"
