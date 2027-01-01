#!/usr/bin/env bash
# kur.sh: TenetBrain is yurutme paketini bir projeye kurar, gunceller ya da kurulumu dogrular.
# Uc yol vardir; her biri once kuru kosuyla (plan) calisir, --uygula ile yapilir:
#   Yerinde : kur.sh <proje_koku> [--uygula] [--ana-dal <dal>]
#   Yeni    : kur.sh <bos_klasor> --ilk [--uygula] [--ana-dal <dal>]       git init + ilk commit + kurulum
#   Kopya   : kur.sh <kaynak_depo> --kopya <yeni_kok> [--uygula] [--ana-dal <dal>]
#             kaynaga dokunmadan (yalniz okuyarak) klonlar, kopyanin kokunu ana dala alir ve oraya kurar
#   Dogrula : kur.sh <proje_koku> --dogrula [--ana-dal <dal>]          commit sonrasi denetim
# Ortak secenekler:
#   --kuru            acikca kuru kosu (varsayilan; hicbir dosya yazilmaz, plan dokulur)
#   --profil <p>      yazilim|oyun|video|icerik (varsayilan: manifestteki, yoksa yazilim); manifest ve AGENTS.md'ye yazilir
#   --github          kurulumu commit'ler; ANA KURAL denetimi gecerse gh ile PRIVATE depo acar ve push eder
#                     (var olan origin yalniz github.com/<GH_ORG>/ ve PRIVATE ise push edilir)
#   --guncelle        yerinde kipte var olan betikleri degistirmeye ve eski v3 kurulumunu (kapi.sh var, .tenetbrain/ yok)
#                     yukseltmeye izin verir; verilmezse --uygula cikis 3 (yalniz TALIMAT ya da kullanici karariyla)
# Projeye yazilanlar: betikler, manifest.json, aktif-moduller.txt, .gitignore satirlari, tenetbrain/ (kart, roller,
#   ayrinti, profil betikleri), AGENTS.md (en cok 1500 bayt), CLAUDE.md (@AGENTS.md), .tenetbrain/DURUM.md (revizyon 1).
# Sablonlar: $TENETBRAIN_SABLON (varsayilan ~/TenetBrain/sablonlar), yoksa paketin sablonlar/proje/ kopyasi.
# Hukuk klasoru (TENETBRAIN_HUKUK_KOK, varsayilan /Volumes/ORNEK-DISK/ORNEK-HUKUK), .hukuk isaretli klasor ve hukuka hizmet eden
#   araclar (TENETBRAIN_HUKUK_KOMSU ad listesi ya da adinda 'hukuk' gecen klasor) reddedilir; TenetBrain deposu (~/TenetBrain) da.
# Kayit: ~/TenetBrain/araclar/tenetbrain.py proje ekle (TENETBRAIN_PY ile degisir; TENETBRAIN_PY=yok atlar; komut yoksa uyari).
# Not: kapi unit_test komutunun sonuna test dosyasi yolunu ekler; komut bunu kabul etmeli (gerekirse sarmalayici betik).
# Cikis: 0 tamam, 1 dogrulama basarisiz, 2 kullanim/ortam hatasi, 3 hedef uygun degil
set -euo pipefail

PAKET="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SURUM="$(tr -d '[:space:]' < "$PAKET/SURUM")"
# SURUM betiklerin (kapi, entegrasyon, durum_yaz, is_agaci) surumudur; kartlar v4
ETIKET="v4 (kart v4, betik v$SURUM)"
HEDEF_IN="${1:-}"; shift || true
KIP="kuru"; ANA_DAL=""; HAZIRLIK="yerinde"; KOPYA_IN=""; PROFIL_IN=""; GITHUB=0; KURU_ZORLA=0; GUNCELLE_IZIN=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --uygula) KIP="uygula" ;;
    --dogrula) KIP="dogrula" ;;
    --ana-dal) shift; ANA_DAL="${1:-}" ;;
    --ilk) HAZIRLIK="ilk" ;;
    --kopya) shift; HAZIRLIK="kopya"; KOPYA_IN="${1:-}" ;;
    --kuru) KURU_ZORLA=1 ;;
    --profil) shift; PROFIL_IN="${1:-}" ;;
    --github) GITHUB=1 ;;
    --guncelle) GUNCELLE_IZIN=1 ;;
    *) echo "HATA: bilinmeyen secenek: $1" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$HEDEF_IN" ] || { echo "Kullanim: kur.sh <proje_koku> [--kuru|--uygula|--dogrula] [--ilk | --kopya <yeni_kok>] [--ana-dal <dal>] [--profil yazilim|oyun|video|icerik] [--github] [--guncelle]" >&2; exit 2; }
[ "$KURU_ZORLA" = 0 ] || KIP="kuru"
case "$PROFIL_IN" in ""|yazilim|oyun|video|icerik) ;; *) echo "HATA: gecersiz profil: $PROFIL_IN (yazilim|oyun|video|icerik)" >&2; exit 2 ;; esac
[ "$HAZIRLIK" != "kopya" ] || [ -n "$KOPYA_IN" ] || { echo "HATA: --kopya icin yeni kok yolu gerekli" >&2; exit 2; }
[ "$KIP" != "dogrula" ] || [ "$HAZIRLIK" = "yerinde" ] || { echo "HATA: --dogrula yalniz kurulu projede calisir" >&2; exit 2; }
[ -d "$HEDEF_IN" ] || { echo "UYGUN DEGIL: klasor yok: $HEDEF_IN" >&2; exit 3; }
HEDEF="$(cd "$HEDEF_IN" && pwd -P)"
[ -n "$HEDEF" ] && [ "$HEDEF" != "/" ] || exit 2

uygun_degil() { echo "UYGUN DEGIL: $1" >&2; exit 3; }
# iCloud denetiminin ev koku. Testler HOME degistirmez, SC_EV verir (K-071).
EV="$(cd "${SC_EV:-$HOME}" && pwd -P)"
icloud_mu() {
  case "$1" in
    "$EV/Desktop"|"$EV/Desktop/"*|"$EV/Documents"|"$EV/Documents/"*|*"/Library/Mobile Documents/"*) return 0 ;;
  esac
  return 1
}
# Hukuk TenetBrain disidir: hukuk klasoru altinda ya da .hukuk isaretli klasorde kurulum yapilmaz
HUKUK_KOK="${TENETBRAIN_HUKUK_KOK:-/Volumes/ORNEK-DISK/ORNEK-HUKUK}"
HUKUK_GERCEK="$(cd "$HUKUK_KOK" 2>/dev/null && pwd -P || echo "$HUKUK_KOK")"
hukuk_mu() {
  case "$1" in "$HUKUK_KOK"|"$HUKUK_KOK/"*|"$HUKUK_GERCEK"|"$HUKUK_GERCEK/"*) return 0 ;; esac
  [ ! -e "$1/.hukuk" ] || return 0
  return 1
}
# Hukuka hizmet eden araclar (git deposu olmasalar da): ad listesi ya da adinda 'hukuk' gecen klasor
HUKUK_KOMSU="${TENETBRAIN_HUKUK_KOMSU:-ornek-arac-a ornek-arac-b ornek-arac-c ornek-arac-d}"
hukuk_komsu_mu() {
  local ad a
  ad="$(basename "$1" | tr '[:upper:]' '[:lower:]')"
  case "$ad" in *hukuk*) return 0 ;; esac
  for a in $HUKUK_KOMSU; do [ "$ad" != "$a" ] || return 0; done
  return 1
}
hukuk_mu "$HEDEF" && { echo "REDDEDILDI: hukuk klasoru ya da .hukuk isaretli klasor TenetBrain'e girmez ($HEDEF)" >&2; exit 3; }
hukuk_komsu_mu "$HEDEF" && { echo "REDDEDILDI: hukuka hizmet eden arac klasoru TenetBrain'e girmez ($HEDEF)" >&2; exit 3; }
# TenetBrain ortak beyin deposuna (ve altina) is yurutme paketi kurulmaz
BEYIN_GERCEK="$(cd "${TENETBRAIN_BEYIN_KOK:-$EV/TenetBrain}" 2>/dev/null && pwd -P || true)"
if [ -n "$BEYIN_GERCEK" ]; then
  case "$HEDEF" in "$BEYIN_GERCEK"|"$BEYIN_GERCEK/"*) echo "REDDEDILDI: TenetBrain deposunun kendisi ($HEDEF); paket buraya kurulmaz" >&2; exit 3 ;; esac
fi
# TenetBrain istisna listesi (kancanin listesi): listedeki proje klasorune yerinde kurulum yapilmaz (calisan isler)
ISTISNA_DOSYA="${TENETBRAIN_ISTISNA:-$EV/.claude/hooks/tenetbrain-istisna.txt}"
istisna_mu() { [ -f "$ISTISNA_DOSYA" ] && grep -v '^#' "$ISTISNA_DOSYA" | sed 's/[[:space:]]*$//' | grep -qxF -- "$(basename "$1")"; }
if [ "$HAZIRLIK" != "kopya" ] && istisna_mu "$HEDEF"; then
  echo "REDDEDILDI: '$(basename "$HEDEF")' TenetBrain istisna listesinde ($ISTISNA_DOSYA); calisan projeye kurulmaz. Gerekirse kopya yolu: --kopya <yeni_kok>" >&2; exit 3
fi
SABLON_KOK="${TENETBRAIN_SABLON:-$EV/TenetBrain/sablonlar}"
sablon() { if [ -f "$SABLON_KOK/$1" ]; then echo "$SABLON_KOK/$1"; else echo "$PAKET/sablonlar/proje/$1"; fi; }
TENETBRAIN_PY="${TENETBRAIN_PY:-$EV/TenetBrain/araclar/tenetbrain.py}"
PYB=/usr/bin/python3; [ -x "$PYB" ] || PYB=python3
GH_ORG="${TENETBRAIN_GITHUB_ORG:-ornek-hesap}"
AGENTS_TAVAN=1500
command -v git >/dev/null && command -v python3 >/dev/null && command -v shasum >/dev/null \
  || { echo "HATA: git, python3 ve shasum gerekli" >&2; exit 2; }
# Kaynak depoyu okurken git'in index'e istege bagli yazmasini kapat (kaynaga dokunmamak icin)
export GIT_OPTIONAL_LOCKS=0

# Ana dal secimi: verilmediyse kokteki dal; main/master degilse belirsizdir.
ana_dal_sec() { # $1 depo, $2 bos dal icin varsayilan
  local cur
  if [ -n "$ANA_DAL" ]; then return 0; fi
  cur="$(git -C "$1" symbolic-ref --short HEAD 2>/dev/null || echo "$2")"
  ANA_DAL="$cur"
  case "$cur" in
    main|master) ANA_DAL_BELIRSIZ=0 ;;
    *) ANA_DAL_BELIRSIZ=1 ;;
  esac
}
ANA_DAL_BELIRSIZ=0

# Canli is belirtileri (yalniz okur): diger worktree'ler, kilitler, yakin durum kaydi, kirli agaclar
CANLI_IS=0; CANLI_SATIRLAR=""
canli_is_tara() { # $1 depo koku
  local k="$1" wt n=0 kirli=0
  while IFS= read -r wt; do
    [ -n "$wt" ] && [ "$wt" != "$k" ] || continue
    n=$((n + 1))
    if [ -d "$wt" ] && [ -n "$(git -C "$wt" status --porcelain --untracked-files=no 2>/dev/null)" ]; then
      kirli=$((kirli + 1)); CANLI_SATIRLAR="${CANLI_SATIRLAR}  - commit'lenmemis degisiklikli agac: $wt\n"
    fi
  done <<< "$(git -C "$k" worktree list --porcelain | sed -n 's/^worktree //p')"
  [ "$n" -eq 0 ] || CANLI_SATIRLAR="${CANLI_SATIRLAR}  - kok disinda $n worktree acik\n"
  for l in .durum.lock .entegrasyon.lock; do
    [ ! -d "$k/$l" ] || { CANLI_IS=1; CANLI_SATIRLAR="${CANLI_SATIRLAR}  - kilit var: $l (kapi ya da entegrasyon suruyor olabilir)\n"; }
  done
  if [ -f "$k/durum.tsv" ] && [ -n "$(find "$k/durum.tsv" -mmin -120 2>/dev/null)" ]; then
    CANLI_IS=1; CANLI_SATIRLAR="${CANLI_SATIRLAR}  - durum.tsv son 2 saatte yazilmis\n"
  fi
  [ "$kirli" -eq 0 ] || CANLI_IS=1
}

# 0. Hazirlik: yeni proje ya da kopya
[ "$HEDEF" != "$PAKET" ] || uygun_degil "hedef paketin kendisi"
if [ "$HAZIRLIK" = "ilk" ]; then
  icloud_mu "$HEDEF" && uygun_degil "iCloud ile esitlenen klasor ($HEDEF); yeni projeyi SSD'de acin (~/Projects/disk-bakim/yeni_proje.sh <ad>)"
  [ "$(git -C "$HEDEF" rev-parse --show-toplevel 2>/dev/null || true)" != "$HEDEF" ] || uygun_degil "klasor zaten git deposu; --ilk olmadan calistirin"
  [ -z "$(ls -A "$HEDEF" | grep -vx '.DS_Store' || true)" ] || uygun_degil "klasor bos degil; --ilk yalniz bos klasorde calisir"
  [ -n "$ANA_DAL" ] || ANA_DAL="main"
  git check-ref-format --branch "$ANA_DAL" >/dev/null 2>&1 || uygun_degil "gecersiz ana dal adi: $ANA_DAL"
  git config user.email >/dev/null 2>&1 || { echo "HATA: git user.email tanimsiz" >&2; exit 2; }
  if [ "$KIP" = "kuru" ]; then
    echo "TenetBrain $ETIKET: yeni proje"
    echo "Hedef: $HEDEF  (ana dal: $ANA_DAL)"
    echo "Plan:"
    echo "  git init -b $ANA_DAL ve ilk commit (.gitignore)"
    echo "  ardindan kurulum: betikler, manifest taslagi (yigin: bilinmiyor, profil: ${PROFIL_IN:-yazilim}), aktif liste, tenetbrain/"
    echo "  AGENTS.md (sablondan, en cok $AGENTS_TAVAN bayt), CLAUDE.md (@AGENTS.md), .tenetbrain/DURUM.md (revizyon 1), .gitignore satirlari"
    [ "$GITHUB" = 0 ] || echo "  GITHUB: kurulum commit'lenir; ANA KURAL gecerse gh repo create $GH_ORG/$(basename "$HEDEF") --private --source --push"
    echo "KURU KOSU: hicbir dosya degismedi. Uygulamak icin: $0 $HEDEF --ilk --uygula --ana-dal $ANA_DAL${PROFIL_IN:+ --profil $PROFIL_IN}$( [ "$GITHUB" = 0 ] || echo ' --github')"
    exit 0
  fi
  git -C "$HEDEF" init -q -b "$ANA_DAL"
  printf '.DS_Store\n' > "$HEDEF/.gitignore"
  git -C "$HEDEF" add .gitignore
  git -C "$HEDEF" commit -q -m "Ilk commit"
  echo "Yeni depo acildi: $HEDEF ($ANA_DAL)"
fi

KAYNAK=""; KAYNAK_SHA=""
if [ "$HAZIRLIK" = "kopya" ]; then
  KAYNAK="$(git -C "$HEDEF" rev-parse --show-toplevel 2>/dev/null || true)"
  [ -n "$KAYNAK" ] || uygun_degil "kaynak git deposu degil: $HEDEF"
  KAYNAK="$(cd "$KAYNAK" && pwd -P)"
  [ "$KAYNAK" = "$HEDEF" ] || uygun_degil "kaynak depo koku degil; kok: $KAYNAK"
  ana_dal_sec "$KAYNAK" main
  git -C "$KAYNAK" rev-parse --verify "refs/heads/${ANA_DAL}^{commit}" >/dev/null 2>&1 || uygun_degil "kaynakta ana dal yok: $ANA_DAL"
  KAYNAK_SHA="$(git -C "$KAYNAK" rev-parse "refs/heads/$ANA_DAL")"
  case "$KOPYA_IN" in /*) ;; *) KOPYA_IN="$(pwd -P)/$KOPYA_IN" ;; esac
  [ ! -e "$KOPYA_IN" ] || uygun_degil "kopya yolu dolu: $KOPYA_IN"
  KOPYA_UST="$(dirname "$KOPYA_IN")"
  [ -d "$KOPYA_UST" ] || uygun_degil "kopyanin ust klasoru yok: $KOPYA_UST"
  KOPYA="$(cd "$KOPYA_UST" && pwd -P)/$(basename "$KOPYA_IN")"
  if [ -n "$BEYIN_GERCEK" ]; then
    case "$KOPYA" in "$BEYIN_GERCEK"|"$BEYIN_GERCEK/"*) echo "REDDEDILDI: kopya TenetBrain deposunun icine acilamaz ($KOPYA)" >&2; exit 3 ;; esac
  fi
  icloud_mu "$KOPYA" && uygun_degil "kopya iCloud ile esitlenen klasore acilamaz ($KOPYA)"
  { hukuk_mu "$KOPYA" || hukuk_komsu_mu "$KOPYA"; } && { echo "REDDEDILDI: kopya hukuk klasorune acilamaz ($KOPYA)" >&2; exit 3; }
  istisna_mu "$KOPYA" && { echo "REDDEDILDI: kopya adi '$(basename "$KOPYA")' TenetBrain istisna listesinde; baska ad verin" >&2; exit 3; }
  case "$KOPYA" in "$KAYNAK"|"$KAYNAK/"*) uygun_degil "kopya kaynagin icinde olamaz" ;; esac
  GEREKEN_KB="$(( $(du -sk "$KAYNAK/.git" | awk '{print $1}') * 3 + 102400 ))"
  BOS_KB="$(df -Pk "$KOPYA_UST" | awk 'NR==2 {print $4}')"
  canli_is_tara "$KAYNAK"
  IZLENMEYEN="$(git -C "$KAYNAK" status --porcelain 2>/dev/null | wc -l | tr -d ' ')"
  if [ "$KIP" = "kuru" ]; then
    echo "TenetBrain $ETIKET: kopya ile kurulum"
    echo "Kaynak: $KAYNAK (dokunulmaz; yalniz okunur)"
    echo "Kopya:  $KOPYA  (ana dal: $ANA_DAL @ ${KAYNAK_SHA:0:12})"
    [ "$ANA_DAL_BELIRSIZ" = 0 ] || echo "UYARI: ana dal belirsiz (kaynak kokte '$ANA_DAL' acik); dogru dal degilse --ana-dal ile belirtin"
    echo "Disk: gereken ~$((GEREKEN_KB / 1024)) MB, bos $((BOS_KB / 1024)) MB"
    if [ -n "$CANLI_SATIRLAR" ]; then printf 'Kaynakta canli is belirtileri (kopyayi engellemez):\n%b' "$CANLI_SATIRLAR"; fi
    [ "$IZLENMEYEN" = 0 ] || echo "NOT: kaynakta commit'lenmemis ya da izlenmeyen $IZLENMEYEN yol var; kopyaya yalniz commit'li icerik gelir (durum.tsv, kanit/, worktree'ler gelmez)"
    echo "Plan:"
    echo "  git clone --no-hardlinks (kaynak uzak adi 'kaynak', push kapali)"
    echo "  kopyanin kokunu $ANA_DAL dalina al"
    echo "  ardindan kopyaya kurulum (plan, kopya acildiktan sonra yazdirilir)"
    echo "KURU KOSU: hicbir dosya degismedi. Uygulamak icin: $0 $KAYNAK --kopya $KOPYA --uygula --ana-dal $ANA_DAL"
    exit 0
  fi
  [ "$ANA_DAL_BELIRSIZ" = 0 ] || uygun_degil "ana dal belirsiz (kaynak kokte '$ANA_DAL' acik); --ana-dal ile belirtin"
  [ "$BOS_KB" -gt "$GEREKEN_KB" ] || uygun_degil "disk yetersiz: gereken ~$((GEREKEN_KB / 1024)) MB, bos $((BOS_KB / 1024)) MB"
  git clone -q --no-hardlinks --origin kaynak "$KAYNAK" "$KOPYA"
  git -C "$KOPYA" checkout -q -B "$ANA_DAL" "kaynak/$ANA_DAL"
  git -C "$KOPYA" remote set-url --push kaynak "PUSH-KAPALI-kaynak-dokunulmaz"
  for k in user.name user.email; do
    v="$(git -C "$KAYNAK" config --local "$k" 2>/dev/null || true)"; [ -z "$v" ] || git -C "$KOPYA" config "$k" "$v"
  done
  [ "$(git -C "$KOPYA" rev-parse HEAD)" = "$KAYNAK_SHA" ] || { echo "HATA: kopya ana dal kimligi kaynakla uyusmuyor" >&2; exit 2; }
  echo "Kopya acildi: $KOPYA ($ANA_DAL @ ${KAYNAK_SHA:0:12}); kaynak degistirilmedi"
  HEDEF="$KOPYA"
fi

# 1. Hedef denetimi
icloud_mu "$HEDEF" && uygun_degil "iCloud ile esitlenen klasor ($HEDEF); depoyu SSD'ye tasiyin"
KOK="$(git -C "$HEDEF" rev-parse --show-toplevel 2>/dev/null || true)"
[ -n "$KOK" ] || uygun_degil "git deposu degil (yeni proje icin --ilk, mevcut depo icin once git init ve ilk commit)"
KOK="$(cd "$KOK" && pwd -P)"
[ "$KOK" = "$HEDEF" ] || uygun_degil "depo koku degil; kok: $KOK"
git -C "$HEDEF" rev-parse --verify HEAD >/dev/null 2>&1 || uygun_degil "depoda hic commit yok"
ana_dal_sec "$HEDEF" main
git -C "$HEDEF" rev-parse --verify "refs/heads/${ANA_DAL}^{commit}" >/dev/null 2>&1 || uygun_degil "ana dal yok: $ANA_DAL"
# Ana dal kokten baska bir worktree'de acik mi?
ANA_DAL_BASKA=""
ANA_DAL_BASKA="$(git -C "$HEDEF" worktree list --porcelain | awk -v d="refs/heads/$ANA_DAL" -v k="$HEDEF" '
  /^worktree / { w = substr($0, 10) } $0 == "branch " d && w != k { print w }' | head -1)"
if [ "$HAZIRLIK" = "yerinde" ] && [ "$KIP" != "dogrula" ]; then canli_is_tara "$HEDEF"; fi

BETIKLER="kapi.sh entegrasyon.sh durum_yaz.sh is_agaci.sh"
# .gitignore: cekirdek satirlar dogrulamada zorunlu; sablondaki ek satirlar (ornek .tenetbrain/makbuz/) eski kurulumda uyari
GI_CEKIRDEK=("kanit/" ".kapi/" "durum.tsv" ".durum.lock" ".entegrasyon.lock" ".env*" "*.pem" "*.key")
GI=("${GI_CEKIRDEK[@]}")
while IFS= read -r s; do
  case "$s" in ""|"#"*) continue ;; esac
  case " ${GI[*]} " in *" $s "*) ;; *) GI+=("$s") ;; esac
done < "$(sablon gitignore)"
BELGE_KLASOR="tenetbrain"
# Eski v3 belge klasoru: geriye uyumlu tanınır, silinmez (kur.sh ad temizligi taramasinda izinli dosyadir)
ESKI_KLASOR="super-cekirdek"

# Profil: --profil > manifestteki > yazilim
MEVCUT_PROFIL="$(python3 -c '
import json, sys
try: print(json.load(open(sys.argv[1])).get("profil") or "")
except Exception: print("")' "$HEDEF/manifest.json" 2>/dev/null || true)"
# Otomatik cikarim (soru sormadan): oyun motoru ya da varlik klasoru -> oyun; video/render projesi -> video;
# kod yok, yalniz metin -> icerik; aksi yazilim
profil_cikar() {
  python3 - "$HEDEF" <<'PY2'
import json, os, sys
k = sys.argv[1]
KOD = (".js", ".jsx", ".ts", ".tsx", ".py", ".swift", ".kt", ".java", ".go", ".rs", ".c", ".cc", ".cpp", ".h",
       ".cs", ".php", ".rb", ".dart", ".vue", ".svelte", ".m", ".gd", ".lua")
METIN = (".md", ".txt", ".docx", ".odt", ".rtf", ".tex", ".html")
VIDEO = (".mp4", ".mov", ".mkv", ".prproj", ".fcpxml", ".drp", ".kdenlive", ".mlt", ".aep", ".srt")  # [3:-1] kurgu dosyasi: kod olsa da video; .srt ve medya yalniz kod yoksa
OYUN_DOSYA = ("project.godot", "ProjectSettings/ProjectVersion.txt")
yollar = []
for kd, dz, ds in os.walk(k):
    dz[:] = [d for d in dz if not d.startswith(".") and d not in ("node_modules", "tenetbrain", "kanit", "build", "dist")]
    for d in ds:
        yollar.append(os.path.relpath(os.path.join(kd, d), k))
    if len(yollar) > 5000:
        break
def var(*a): return os.path.exists(os.path.join(k, *a))
bag = {}
try:
    pj = json.load(open(os.path.join(k, "package.json")))
    bag = dict(pj.get("dependencies", {}), **pj.get("devDependencies", {}))
except Exception:
    pass
uz = [os.path.splitext(y)[1].lower() for y in yollar]
kod = sum(1 for u in uz if u in KOD)
if any(var(f) for f in OYUN_DOSYA) or any(y.endswith(".uproject") for y in yollar) \
        or any(b in bag for b in ("phaser", "pixi.js", "kaboom", "excalibur", "@babylonjs/core")) \
        or var("assets", "sprites") or var("Assets", "Scenes") or var("assets", "sounds"):
    print("oyun")
elif "remotion" in bag or any(b.startswith("@remotion/") for b in bag) \
        or any(u in VIDEO[3:-1] for u in uz) or ((var("render") or var("renders")) and kod == 0) \
        or (kod == 0 and any(u in VIDEO for u in uz)):
    print("video")
elif kod == 0 and not var("package.json") and any(os.path.splitext(y)[1].lower() in METIN
        and not os.path.basename(y).upper().startswith(("README", "LICENSE", "CHANGELOG", "AGENTS", "CLAUDE")) for y in yollar) \
        and not any(var(f) for f in ("Cargo.toml", "go.mod", "Package.swift", "pyproject.toml")):
    print("icerik")
else:
    print("yazilim")
PY2
}
PROFIL_KAYNAK="verilen"
if [ -n "$PROFIL_IN" ]; then PROFIL="$PROFIL_IN"
elif [ -n "$MEVCUT_PROFIL" ]; then PROFIL="$MEVCUT_PROFIL"; PROFIL_KAYNAK="manifest"
else PROFIL="$(profil_cikar)"; PROFIL_KAYNAK="cikarim"; fi
case "$PROFIL" in yazilim|oyun|video|icerik) ;; *) uygun_degil "manifestte gecersiz profil: $PROFIL (--profil ile duzeltin)" ;; esac
profil_kapi_metni() { case "$1" in
  yazilim) echo 'yok; yazılım kapısı (`kapi.sh`, `entegrasyon.sh`) yeterli' ;;
  oyun) echo '`tenetbrain/profil/profil_kapi.sh` (varlık denetimi), yazılım kapısına ek' ;;
  video) echo '`tenetbrain/profil/profil_kapi.sh` (süre, çözünürlük, ses, altyazı, render hatasız)' ;;
  icerik) echo '`tenetbrain/profil/profil_kapi.sh` (biçim ve kaynak; hukuk hariç)' ;;
esac; }
sablon_doldur() { # $1 sablon dosyasi -> stdout
  python3 - "$1" "$(basename "$HEDEF")" "$PROFIL" "$(profil_kapi_metni "$PROFIL")" "$ANA_DAL" "$(date '+%Y-%m-%dT%H:%M:%S%z')" <<'PY2'
import sys
t = open(sys.argv[1], encoding="utf-8").read()
for k, v in zip(("PROJE", "PROFIL", "PROFIL_KAPI", "ANA_DAL", "ZAMAN"), sys.argv[2:]):
    t = t.replace("{{%s}}" % k, v)
sys.stdout.write(t)
PY2
}
AGENTS_YENI="$(sablon_doldur "$(sablon AGENTS.md)")"
AGENTS_BOY="$(printf '%s\n' "$AGENTS_YENI" | wc -c | tr -d ' ')"
[ "$AGENTS_BOY" -le "$AGENTS_TAVAN" ] || uygun_degil "AGENTS.md sablonu tavani asiyor ($AGENTS_BOY > $AGENTS_TAVAN bayt): $(sablon AGENTS.md)"
kayit_durumu() {
  if [ "$TENETBRAIN_PY" = "yok" ] || [ ! -f "$TENETBRAIN_PY" ]; then echo "ATLA (tenetbrain.py yok: $TENETBRAIN_PY)"
  elif ! grep -q 'proje ekle' "$TENETBRAIN_PY"; then echo "ATLA (tenetbrain.py 'proje ekle' desteklemiyor)"
  else echo "KAYIT"; fi
}
# Ornek dosyalar (.env.example gibi) gizli sayilmaz
ORNEK_DESEN='\.(example|sample|template|dist)$'
ana_kural() { # bos cikti: gecti
  local izli gecmis
  izli="$(git -C "$HEDEF" ls-files | grep -iE '\.env|\.pem|\.key' | grep -viE "$ORNEK_DESEN" || true)"
  [ -z "$izli" ] || echo "depoda izlenen gizli dosya: $(echo "$izli" | head -3 | tr '\n' ' ')"
  # Push tum gecmisi gonderir: gecmiste eklenmis (sonradan silinmis olsa da) gizli dosya da durdurur
  gecmis="$(git -C "$HEDEF" log --all --diff-filter=A --name-only --format= 2>/dev/null | grep -iE '\.env|\.pem|\.key' | grep -viE "$ORNEK_DESEN" | sort -u || true)"
  [ -z "$gecmis" ] || [ "$gecmis" = "$izli" ] || echo "git gecmisinde gizli dosya: $(echo "$gecmis" | head -3 | tr '\n' ' ')"
  grep -qxF '.env*' "$HEDEF/.gitignore" 2>/dev/null || echo ".gitignore'da .env* yok"
}

# Var olan origin yalniz github.com/<GH_ORG>/ altinda olabilir (TENETBRAIN: ornek-hesap altinda PRIVATE depo)
origin_urlleri() { # origin'in butun fetch ve push adresleri (pushurl dahil), tekrarsiz
  { git -C "$HEDEF" remote get-url --all origin; git -C "$HEDEF" remote get-url --push --all origin; } 2>/dev/null | awk 'NF && !g[$0]++'
}
origin_uygun() { # 0: origin yok ya da butun adresleri uygun
  local u
  git -C "$HEDEF" remote get-url origin >/dev/null 2>&1 || return 0
  while IFS= read -r u; do
    [ -n "$u" ] || continue
    printf '%s' "$u" | grep -qiE "github\.com[:/]$GH_ORG/" || return 1
  done <<EOF_URL
$(origin_urlleri)
EOF_URL
  return 0
}

mevcut_surum() { sed -n '2s/^# kapi\.sh v\([0-9.]*\):.*/\1/p' "$HEDEF/kapi.sh" 2>/dev/null || true; }

# 2. Yigin tespiti ve onerilen komutlar (yalniz manifest yoksa kullanilir)
YIGIN_JSON="$(python3 - "$HEDEF" <<'PY'
import json, os, sys, glob
k = sys.argv[1]
def var(*a): return os.path.exists(os.path.join(k, *a))
c = {}; yigin = "bilinmiyor"; inp = []
if var("package.json"):
    yigin = "node"
    try: s = json.load(open(os.path.join(k, "package.json"))).get("scripts", {})
    except Exception: s = {}
    if var("pnpm-lock.yaml"): pm, ci, inp = "pnpm", "pnpm install --frozen-lockfile", ["package.json", "pnpm-lock.yaml"]
    elif var("yarn.lock"): pm, ci, inp = "yarn", "yarn install --frozen-lockfile", ["package.json", "yarn.lock"]
    else: pm, ci, inp = "npm", "npm ci --prefer-offline", ["package.json", "package-lock.json"]
    c["install"] = ci
    for ad, adaylar in (("build", ["build"]), ("lint", ["lint"]), ("typecheck", ["typecheck", "type-check", "tsc"]), ("unit_test", ["test", "test:unit"])):
        for a in adaylar:
            if a in s: c[ad] = "%s run %s" % (pm, a) + (" --" if ad == "unit_test" and pm == "npm" else ""); break
elif var("Cargo.toml"):
    yigin = "rust"; inp = ["Cargo.toml", "Cargo.lock"]
    c.update(build="cargo build --locked", lint="cargo clippy --locked -- -D warnings")
elif var("go.mod"):
    yigin = "go"; inp = ["go.mod", "go.sum"]
    c.update(build="go build ./...", lint="go vet ./...")
elif var("pyproject.toml") or var("requirements.txt"):
    yigin = "python"; c.update(unit_test="python3 -m pytest -q")
elif var("Package.swift"):
    yigin = "swift"; c.update(build="swift build")
elif glob.glob(os.path.join(k, "*.xcodeproj")) or glob.glob(os.path.join(k, "*.xcworkspace")):
    yigin = "xcode"
print(json.dumps({"yigin": yigin, "commands": c, "install_inputs": inp}))
PY
)"
YIGIN="$(python3 -c 'import json,sys;print(json.loads(sys.argv[1])["yigin"])' "$YIGIN_JSON")"

manifest_uret() { # $1 cikti
  python3 - "$PAKET/sablonlar/manifest.json" "$YIGIN_JSON" "$(basename "$HEDEF")" "$1" "$BELGE_KLASOR" "$PROFIL" <<'PY'
import json, sys
t = json.load(open(sys.argv[1])); y = json.loads(sys.argv[2])
cmds = {k: "" for k in ("install", "build", "lint", "typecheck", "unit_test", "integration_test", "secret_scan")}
cmds.update(y["commands"])
req = [k for k in ("build", "lint", "typecheck") if cmds.get(k)] + ["unit_test"]
pp = ["tests/", "manifest.json", "kapi.sh", "entegrasyon.sh", "durum_yaz.sh", "is_agaci.sh", "aktif-moduller.txt", sys.argv[5] + "/"]
env_desen = []
if y["yigin"] in ("xcode", "swift"):
    env_desen = ["failed preflight checks", "Failed to (install|launch) the test runner", "Unable to boot (the )?Simulator"]
m = {
  "project_name": sys.argv[3], "profil": sys.argv[6], "platform": y["yigin"],
  "limits": t.get("limits", {"max_parallel_heavy_jobs": 2, "max_load_1m": 25}),
  "commands": cmds,
  "required_commands": req,
  "required_integration_commands": ["unit_test"] + (["integration_test"] if cmds.get("integration_test") else []),
  "required_commands_yaprak": [k for k in ("lint",) if cmds.get(k)],
  "required_integration_commands_yaprak": ["unit_test"],
  "install_inputs": y["install_inputs"],
  "clean_env": [], "env_error_patterns": env_desen,
  "protected_paths": pp, "modules": {}}
open(sys.argv[4], "w").write(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
PY
}

# 3. Plan
echo "TenetBrain $ETIKET kurulumu"
echo "Hedef: $HEDEF  (ana dal: $ANA_DAL, yigin: $YIGIN)"
MS="$(mevcut_surum)"
if [ -n "$MS" ]; then echo "Mevcut kurulum: v$MS"; else echo "Mevcut kurulum: yok"; fi

if [ "$KIP" = "dogrula" ]; then
  set +e
  HATA=0
  bildir() { if [ "$1" = 0 ]; then echo "  OK    $2"; else echo "  HATA  $2"; HATA=1; fi; }
  if [ "$(git -C "$HEDEF" symbolic-ref --short HEAD 2>/dev/null)" = "$ANA_DAL" ]; then echo "  OK    kok klasor ana dalda ($ANA_DAL)"
  else echo "  UYARI kok klasor ana dalda degil; ana dal ${ANA_DAL_BASKA:-baska bir yerde}. Entegrasyon calisir ama onerilen duzen: kok = ana dal"; fi
  [ "$ANA_DAL_BELIRSIZ" = 0 ] || echo "  UYARI ana dal kokteki daldan tahmin edildi ($ANA_DAL); farkliysa --ana-dal verin"
  for b in $BETIKLER; do
    if [ -f "$HEDEF/$b" ]; then
      [ "$(shasum -a 256 < "$HEDEF/$b")" = "$(shasum -a 256 < "$PAKET/betikler/$b")" ]; bildir $? "$b paketteki v$SURUM ile ayni"
      git -C "$HEDEF" cat-file -e "refs/heads/$ANA_DAL:$b" 2>/dev/null \
        && [ "$(git -C "$HEDEF" show "refs/heads/$ANA_DAL:$b" | shasum -a 256)" = "$(shasum -a 256 < "$HEDEF/$b")" ]; bildir $? "$b ana dalda commit'li"
      [ -x "$HEDEF/$b" ]; bildir $? "$b calistirilabilir"
    else bildir 1 "$b var"; fi
  done
  git -C "$HEDEF" show "refs/heads/$ANA_DAL:manifest.json" > /dev/null 2>&1; bildir $? "manifest.json ana dalda commit'li"
  MRAP="$(git -C "$HEDEF" show "refs/heads/$ANA_DAL:manifest.json" 2>/dev/null | python3 -c '
import json, sys
try: m = json.load(sys.stdin)
except Exception as e: print("JSON bozuk: %s" % e); sys.exit(0)
eks = [k for k in ("commands", "required_commands", "protected_paths", "modules") if k not in m]
if eks: print("eksik alan: " + ",".join(eks)); sys.exit(0)
bos = [k for k in m["required_commands"] if not m["commands"].get(k)]
if bos: print("zorunlu ama tanimsiz komut: " + ",".join(bos)); sys.exit(0)
print("OK %d modul" % len(m["modules"]))' || true)"
  case "$MRAP" in OK*) bildir 0 "manifest gecerli (${MRAP#OK })" ;; *) bildir 1 "manifest: ${MRAP:-okunamadi}" ;; esac
  for s in "${GI_CEKIRDEK[@]}"; do grep -qxF -- "$s" "$HEDEF/.gitignore" 2>/dev/null; bildir $? ".gitignore: $s"; done
  for s in "${GI[@]}"; do
    case " ${GI_CEKIRDEK[*]} " in *" $s "*) continue ;; esac
    grep -qxF -- "$s" "$HEDEF/.gitignore" 2>/dev/null && echo "  OK    .gitignore: $s" || echo "  UYARI .gitignore: $s yok (eski kurulum; yerinde guncelleme ekler)"
  done
  git -C "$HEDEF" cat-file -e "refs/heads/$ANA_DAL:aktif-moduller.txt" 2>/dev/null; bildir $? "aktif-moduller.txt ana dalda"
  if [ -f "$HEDEF/$BELGE_KLASOR/TENETBRAIN-IS.md" ] && [ -d "$HEDEF/$BELGE_KLASOR/roller" ]; then bildir 0 "$BELGE_KLASOR/ calisma karti ve rol kartlari"
  elif [ -d "$HEDEF/$ESKI_KLASOR" ]; then echo "  UYARI eski v3 belge klasoru ($ESKI_KLASOR/) var, $BELGE_KLASOR/ yok; gecis icin yerinde guncelleme: $0 $HEDEF --uygula"
  else bildir 1 "$BELGE_KLASOR/ calisma karti ve rol kartlari"; fi
  [ ! -d "$HEDEF/$ESKI_KLASOR" ] || [ ! -f "$HEDEF/$BELGE_KLASOR/TENETBRAIN-IS.md" ] || echo "  UYARI eski $ESKI_KLASOR/ klasoru duruyor; artik kullanilmaz, inceleyip elle kaldirin (git rm -r $ESKI_KLASOR)"
  case "${MEVCUT_PROFIL:-yazilim}" in yazilim|oyun|video|icerik) bildir 0 "profil: ${MEVCUT_PROFIL:-yazilim (varsayilan)}" ;; *) bildir 1 "profil gecersiz: $MEVCUT_PROFIL" ;; esac
  if [ -f "$HEDEF/AGENTS.md" ]; then
    B="$(wc -c < "$HEDEF/AGENTS.md" | tr -d ' ')"; [ "$B" -le "$AGENTS_TAVAN" ]; bildir $? "AGENTS.md $B bayt (tavan $AGENTS_TAVAN)"
  else echo "  UYARI AGENTS.md yok (eski kurulum; yerinde guncelleme yazar)"; fi
  [ -f "$HEDEF/.tenetbrain/DURUM.md" ] && echo "  OK    .tenetbrain/DURUM.md var" || echo "  UYARI .tenetbrain/DURUM.md yok (eski kurulum; yerinde guncelleme yazar)"
  [ -z "$(git -C "$HEDEF" ls-files | grep -iE '(^|/)\.env|\.pem$|\.key$' | grep -viE "$ORNEK_DESEN" || true)" ]; bildir $? "depoda .env, .pem, .key yok (ornek dosyalar haric)"
  if [ "$HATA" = 0 ]; then echo "DOGRULAMA: TAMAM"; exit 0; else echo "DOGRULAMA: BASARISIZ"; exit 1; fi
fi

PLAN=()
BETIK_GUNCELLE=0
for b in $BETIKLER; do
  if [ ! -f "$HEDEF/$b" ]; then PLAN+=("YENI      $b")
  elif cmp -s "$HEDEF/$b" "$PAKET/betikler/$b"; then PLAN+=("AYNI      $b")
  else PLAN+=("GUNCELLE  $b (v${MS:-?} -> v$SURUM)"); BETIK_GUNCELLE=$((BETIK_GUNCELLE + 1)); fi
done
# Eski v3 kurulumu: kapi.sh var ama .tenetbrain/ yok (calisan proje olabilir); bayraksiz yukseltilmez
ESKI_KURULUM=0
[ ! -f "$HEDEF/kapi.sh" ] || [ -d "$HEDEF/.tenetbrain" ] || ESKI_KURULUM=1
GUNCELLE_GEREK=0
if [ "$HAZIRLIK" = "yerinde" ] && { [ "$ESKI_KURULUM" = 1 ] || [ "$BETIK_GUNCELLE" -gt 0 ]; }; then GUNCELLE_GEREK=1; fi
if [ -f "$HEDEF/manifest.json" ]; then
  EKSIK_ALAN="$(python3 -c '
import json, sys
m = json.load(open(sys.argv[1]))
e = [k for k in ("clean_env", "env_error_patterns") if k not in m]
if "is_agaci.sh" not in m.get("protected_paths", []): e.append("protected_paths+is_agaci.sh")
if sys.argv[3] not in m.get("protected_paths", []): e.append("protected_paths+" + sys.argv[3])
if m.get("profil") != sys.argv[2]: e.append("profil=" + sys.argv[2])
print(" ".join(e))' "$HEDEF/manifest.json" "$PROFIL" "$BELGE_KLASOR/" 2>/dev/null)" \
    || { echo "HATA: mevcut manifest.json bozuk JSON; elle duzeltin" >&2; exit 2; }
  if [ -n "$EKSIK_ALAN" ]; then PLAN+=("GUNCELLE  manifest.json (eksik alanlar eklenir: $EKSIK_ALAN; Xcode/Swift'te ortam desenleri taslakla, digerlerinde bos)"); else PLAN+=("KORU      manifest.json"); fi
else
  PLAN+=("YENI      manifest.json ($YIGIN yigininden taslak; modules bos)")
fi
[ -f "$HEDEF/aktif-moduller.txt" ] && PLAN+=("KORU      aktif-moduller.txt") || PLAN+=("YENI      aktif-moduller.txt (bos)")
EKLENECEK=""
EKLENECEK=()
for s in "${GI[@]}"; do grep -qxF -- "$s" "$HEDEF/.gitignore" 2>/dev/null || EKLENECEK+=("$s"); done
[ "${#EKLENECEK[@]}" -gt 0 ] && PLAN+=("EKLE      .gitignore: ${EKLENECEK[*]}") || PLAN+=("AYNI      .gitignore")
PLAN+=("YAZ       $BELGE_KLASOR/ (TENETBRAIN-IS.md, roller/, AYRINTI-v4.md, KURTARMA-YONERGESI.md, profil/, denetim-karti.md, SURUM, KURULUM.md)")
AGENTS_PROFIL_DEGIS=0
if [ ! -f "$HEDEF/AGENTS.md" ]; then PLAN+=("YENI      AGENTS.md ($AGENTS_BOY bayt, tavan $AGENTS_TAVAN; sablon: $(sablon AGENTS.md))")
else
  AP="$(sed -n 's/^profil: *//p' "$HEDEF/AGENTS.md" | head -1)"
  if [ -n "$AP" ] && [ "$AP" != "$PROFIL" ]; then AGENTS_PROFIL_DEGIS=1; PLAN+=("GUNCELLE  AGENTS.md (yalniz profil ve Ek kapı satirlari: $AP -> $PROFIL)")
  else PLAN+=("KORU      AGENTS.md (projenin dosyasi)"); fi
  grep -q 'TenetBrain/TENETBRAIN.md' "$HEDEF/AGENTS.md" || PLAN+=("UYARI     AGENTS.md TenetBrain acilis satirini icermiyor; elle ekleyin: Önce ~/TenetBrain/TENETBRAIN.md ve .tenetbrain/DURUM.md oku")
  [ "$(wc -c < "$HEDEF/AGENTS.md" | tr -d ' ')" -le "$AGENTS_TAVAN" ] || PLAN+=("UYARI     AGENTS.md tavani ($AGENTS_TAVAN bayt) asiyor; kisaltin")
fi
if [ ! -f "$HEDEF/CLAUDE.md" ]; then PLAN+=("YENI      CLAUDE.md (@AGENTS.md)")
elif grep -qxF '@AGENTS.md' "$HEDEF/CLAUDE.md"; then PLAN+=("AYNI      CLAUDE.md")
else PLAN+=("UYARI     CLAUDE.md var, @AGENTS.md satiri yok; dosyaya dokunulmaz, elle ekleyin"); fi
[ -f "$HEDEF/.tenetbrain/DURUM.md" ] && PLAN+=("KORU      .tenetbrain/DURUM.md") || PLAN+=("YENI      .tenetbrain/DURUM.md (revizyon 1)")
[ ! -d "$HEDEF/$ESKI_KLASOR" ] || PLAN+=("ESKI      $ESKI_KLASOR/ korunur (silinmez); gecis notu $BELGE_KLASOR/KURULUM.md'ye yazilir, inceleyip elle kaldirin")
KD="$(kayit_durumu)"
[ "$KD" = "KAYIT" ] && PLAN+=("KAYIT     tenetbrain.py proje ekle $HEDEF --profil $PROFIL") || PLAN+=("KAYIT     $KD")
if [ "$GITHUB" = 1 ]; then
  if git -C "$HEDEF" remote get-url origin >/dev/null 2>&1; then PLAN+=("GITHUB    kurulum commit'i; ANA KURAL gecerse ve GitHub origin PRIVATE ise: git push -u origin $ANA_DAL (origin zaten var)")
  else PLAN+=("GITHUB    kurulum commit'i; ANA KURAL gecerse: gh repo create $GH_ORG/$(basename "$HEDEF") --private --source $HEDEF --remote origin --push"); fi
  origin_uygun || PLAN+=("UYARI     origin github.com/$GH_ORG/ altinda degil ($(origin_urlleri | tr '\n' ' ')); push yapilmayacak, cikis 1")
  AK_ONCE="$(ana_kural | grep -v "gitignore'da" || true)"
  [ -z "$AK_ONCE" ] || PLAN+=("UYARI     ANA KURAL simdiden gecmiyor ($AK_ONCE); push yapilmayacak")
fi
echo "Profil: $PROFIL ($PROFIL_KAYNAK)"
echo "Plan:"; for p in "${PLAN[@]}"; do echo "  $p"; done

KIRLI="$(git -C "$HEDEF" status --porcelain --untracked-files=no)"
if [ "$KIP" = "kuru" ]; then
  [ -z "$KIRLI" ] || echo "UYARI: calisma agacinda commit'lenmemis degisiklik var; --uygula oncesi commit'leyin ya da saklayin"
  [ "$ANA_DAL_BELIRSIZ" = 0 ] || echo "UYARI: ana dal belirsiz (kokte '$ANA_DAL' acik); --uygula icin --ana-dal ile belirtin"
  [ -z "$ANA_DAL_BASKA" ] || echo "UYARI: ana dal '$ANA_DAL' baska klasorde acik ($ANA_DAL_BASKA); yerinde kurulum icin kok ana dalda olmali"
  [ "$ESKI_KURULUM" = 0 ] || echo "UYARI: eski v3 kurulumu (kapi.sh v${MS:-?} var, .tenetbrain/ yok); calisan proje olabilir. Kendiliginden yukseltilmez: yalniz TALIMAT ya da kullanici karariyla --guncelle"
  [ "$BETIK_GUNCELLE" = 0 ] || [ "$HAZIRLIK" != "yerinde" ] || echo "UYARI: $BETIK_GUNCELLE betik degisecek (GUNCELLE); --guncelle olmadan --uygula cikis 3"
  if [ -n "$CANLI_SATIRLAR" ]; then printf 'Canli is belirtileri:\n%b' "$CANLI_SATIRLAR"; fi
  if [ "$CANLI_IS" = 1 ] || [ -n "$ANA_DAL_BASKA" ] || [ "$ANA_DAL_BELIRSIZ" = 1 ]; then
    echo "ONERI: projeye dokunmadan kurmak icin kopya yolu: $0 $HEDEF --kopya ${HEDEF}-tenetbrain --ana-dal <dal>"
  fi
  if [ "$ANA_DAL_BELIRSIZ" = 1 ]; then DAL_ONERI="<dal>"; else DAL_ONERI="$ANA_DAL"; fi
  echo "KURU KOSU: hicbir dosya degismedi. Uygulamak icin: $0 $HEDEF --uygula --ana-dal $DAL_ONERI --profil $PROFIL$( [ "$GITHUB" = 0 ] || echo ' --github')$( [ "$GUNCELLE_GEREK" = 0 ] || echo ' --guncelle (yalniz TALIMAT ya da kullanici karariyla)')"
  exit 0
fi

# 4. Uygula
if [ "$HAZIRLIK" = "yerinde" ]; then
  [ "$ANA_DAL_BELIRSIZ" = 0 ] || uygun_degil "ana dal belirsiz (kokte '$ANA_DAL' acik); --ana-dal ile belirtin"
  [ -z "$ANA_DAL_BASKA" ] || uygun_degil "ana dal '$ANA_DAL' baska klasorde acik ($ANA_DAL_BASKA); projeye dokunmadan kurmak icin --kopya <yeni_kok> kullanin"
  [ "$CANLI_IS" = 0 ] || uygun_degil "projede canli is belirtisi var (kilit, yakin durum kaydi ya da kirli agac); --kopya <yeni_kok> kullanin"
fi
[ -z "$KIRLI" ] || uygun_degil "calisma agacinda commit'lenmemis degisiklik var; once commit'leyin ya da saklayin"
if [ "$GUNCELLE_GEREK" = 1 ] && [ "$GUNCELLE_IZIN" = 0 ]; then
  [ "$ESKI_KURULUM" = 0 ] || uygun_degil "eski v3 kurulumu (kapi.sh var, .tenetbrain/ yok); yukseltme yalniz --guncelle ile (TALIMAT ya da kullanici karari)"
  uygun_degil "$BETIK_GUNCELLE var olan betik degisecek; yalniz --guncelle ile (TALIMAT ya da kullanici karari)"
fi
if [ "$GITHUB" = 1 ] && ! origin_uygun; then
  echo "ANA KURAL: GECMEDI (origin github.com/$GH_ORG/ altinda degil: $(git -C "$HEDEF" remote get-url origin)). Hicbir dosya yazilmadi, push yok." >&2
  exit 1
fi
if [ "$GITHUB" = 1 ] && ! git -C "$HEDEF" remote get-url origin >/dev/null 2>&1; then
  command -v gh >/dev/null || { echo "HATA: --github icin gh gerekli (brew install gh, gh auth login)" >&2; exit 2; }
fi
[ "$(git -C "$HEDEF" symbolic-ref --short HEAD 2>/dev/null || true)" = "$ANA_DAL" ] \
  || uygun_degil "kurulum ana dalda yapilmali; once: git -C $HEDEF checkout $ANA_DAL"
for b in $BETIKLER; do cp "$PAKET/betikler/$b" "$HEDEF/$b"; chmod +x "$HEDEF/$b"; done
if [ -f "$HEDEF/manifest.json" ]; then
  python3 - "$HEDEF/manifest.json" "$YIGIN" "$PROFIL" "$BELGE_KLASOR/" <<'PY'
import json, sys
p = sys.argv[1]; m = json.load(open(p)); d = False
xc = ["failed preflight checks", "Failed to (install|launch) the test runner", "Unable to boot (the )?Simulator"]
for k in ("clean_env", "env_error_patterns"):
    if k not in m:
        m[k] = xc if (k == "env_error_patterns" and sys.argv[2] in ("xcode", "swift")) else []; d = True
pp = m.setdefault("protected_paths", [])
if "is_agaci.sh" not in pp: pp.append("is_agaci.sh"); d = True
if sys.argv[4] not in pp: pp.append(sys.argv[4]); d = True
if m.get("profil") != sys.argv[3]: m["profil"] = sys.argv[3]; d = True
if d: open(p, "w").write(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
PY
else
  manifest_uret "$HEDEF/manifest.json"
fi
[ -f "$HEDEF/aktif-moduller.txt" ] || : > "$HEDEF/aktif-moduller.txt"
touch "$HEDEF/.gitignore"
if [ "${#EKLENECEK[@]}" -gt 0 ]; then
  [ -z "$(tail -c1 "$HEDEF/.gitignore")" ] || echo >> "$HEDEF/.gitignore"
  echo "# TenetBrain" >> "$HEDEF/.gitignore"
  for s in "${EKLENECEK[@]}"; do printf '%s\n' "$s" >> "$HEDEF/.gitignore"; done
fi
mkdir -p "$HEDEF/$BELGE_KLASOR/roller" "$HEDEF/$BELGE_KLASOR/profil"
cp "$PAKET/TENETBRAIN-IS.md" "$PAKET/SURUM" "$HEDEF/$BELGE_KLASOR/"
cp "$PAKET/roller/"*.md "$HEDEF/$BELGE_KLASOR/roller/"
# Ayrinti projeye kopyalanir; kartlardaki paket yolu proje ici yola cevrilir (proje paket bagi olmadan da okunur)
cp "$PAKET/belgeler/AYRINTI-v4.md" "$PAKET/belgeler/KURTARMA-YONERGESI.md" "$HEDEF/$BELGE_KLASOR/"
for f in "$HEDEF/$BELGE_KLASOR/TENETBRAIN-IS.md" "$HEDEF/$BELGE_KLASOR/roller/"*.md; do
  sed -i '' 's|~/TenetBrain/paket/belgeler/|'"$BELGE_KLASOR"'/|g' "$f"
done
cp "$PAKET/betikler/profil/"* "$HEDEF/$BELGE_KLASOR/profil/"; chmod +x "$HEDEF/$BELGE_KLASOR/profil/"*.sh
[ -f "$HEDEF/AGENTS.md" ] || printf '%s\n' "$AGENTS_YENI" > "$HEDEF/AGENTS.md"
if [ "$AGENTS_PROFIL_DEGIS" = 1 ]; then
  python3 - "$HEDEF/AGENTS.md" "$PROFIL" "$(profil_kapi_metni "$PROFIL")" <<'PY'
import re, sys
p = sys.argv[1]; t = open(p, encoding="utf-8").read()
t = re.sub(r"(?m)^profil: *.*$", lambda _: "profil: " + sys.argv[2], t, count=1)
t = re.sub(r"(?m)^Ek kapı: *.*$", lambda _: "Ek kapı: " + sys.argv[3], t, count=1)
open(p, "w", encoding="utf-8").write(t)
PY
fi
[ -f "$HEDEF/CLAUDE.md" ] || printf '@AGENTS.md\n' > "$HEDEF/CLAUDE.md"
if [ ! -f "$HEDEF/.tenetbrain/DURUM.md" ]; then mkdir -p "$HEDEF/.tenetbrain"; sablon_doldur "$(sablon DURUM.md)" > "$HEDEF/.tenetbrain/DURUM.md"; fi
cp "$PAKET/sablonlar/denetim-karti.md" "$HEDEF/$BELGE_KLASOR/"
PKT_COMMIT="$(git -C "$PAKET" rev-parse --short HEAD 2>/dev/null || echo yok)"
PKT_KIRLI=""; [ -z "$(git -C "$PAKET" status --porcelain 2>/dev/null)" ] || PKT_KIRLI=" (paket agacinda commit'lenmemis degisiklik vardi)"
cat > "$HEDEF/$BELGE_KLASOR/KURULUM.md" <<EOF
# TenetBrain kurulumu

- Surum: kart v4, betik v$SURUM (paket commit $PKT_COMMIT$PKT_KIRLI)
- Tarih: $(date '+%d.%m.%Y %H:%M')
- Ana dal: $ANA_DAL (kapi ve entegrasyon \`KAPI_ANA_DAL=$ANA_DAL\` ile calistirilir)
- Yigin: $YIGIN
- Profil: $PROFIL; ek kapi: $(profil_kapi_metni "$PROFIL")
- Kurulum yolu: $HAZIRLIK${KAYNAK:+ (kaynak: $KAYNAK @ $KAYNAK_SHA; kaynak degistirilmedi, uzak adi 'kaynak', push kapali)}
- Betik sha256: $(for b in $BETIKLER; do printf '%s=%s ' "$b" "$(shasum -a 256 < "$HEDEF/$b" | cut -c1-12)"; done)

## Sonraki adimlar
1. \`manifest.json\` icindeki bos komutlari doldurun; zorunlu komutlar (\`required_commands\`) bos kalamaz.
2. Gizli testler icin depo disinda bir klasor acin; kapiyi \`KAPI_GIZLI_KOK=<klasor>\` ile calistirin.
3. Isci ve sozlesme agaclarini kokun yanina acin: \`$(dirname "$HEDEF")/$(basename "$HEDEF")-agaclar/<IS>\`; kok klasor ana dalda kalir, orada elle calisilmaz.
4. Kurulumu commit'leyin, sonra dogrulayin: \`<paket>/kur.sh $HEDEF --dogrula --ana-dal $ANA_DAL\`.
5. Agac ve dal (v4, yaprak yok): \`./is_agaci.sh agac ac <ANA>\`, \`dal ac <ANA> <IS>\`; dal kapidan sonra TALIMAT'in kostugu entegrasyonla govdeye (\`KAPI_ANA_DAL=agac/<ANA>\`) baglanir; agac bitince \`./is_agaci.sh agac bitir <ANA> --onay\`. Alt ajani yalniz dal sohbeti acar (Opus, fork yok, dal basina en cok 3); model ve efor bellekteki \`model-efor-tablosu.md\`'den verilir.
6. TALIMAT oturumunu yalniz \`$BELGE_KLASOR/TENETBRAIN-IS.md\` ve \`manifest.json\` ile acin (dal sohbetine \`$BELGE_KLASOR/roller/DAL.md\` ve is emri); ilk is ilk sozlesme dilimidir (\`SOZ-01\`): ilk 3-5 modulun manifest tanimi, bos imzalar ve kabul testleri.
7. Mevcut calisan modulleri \`aktif-moduller.txt\`'ye yalniz agacta gecen testleri varsa yazin (K-054).
8. Profil oyun, video ya da icerikse kapidan sonra \`$BELGE_KLASOR/profil/profil_kapi.sh\` kosulur (ayarlar manifest \`profil_ayar\`).
EOF
if [ -d "$HEDEF/$ESKI_KLASOR" ]; then
  cat >> "$HEDEF/$BELGE_KLASOR/KURULUM.md" <<EOF

## Gecis notu (eski v3 belge klasoru)
- \`$ESKI_KLASOR/\` klasoru bulundu ve SILINMEDI. Yeni kart ve roller \`$BELGE_KLASOR/\` altindadir; eski klasor artik okunmaz.
- Icinde projeye ozgu not yoksa kaldirin: \`git rm -r $ESKI_KLASOR\` ve commit. Ayrinti: paketin \`belgeler/GECIS-TENETBRAIN.md\`.
EOF
  echo "UYARI: eski $ESKI_KLASOR/ klasoru duruyor (silinmedi); gecis notu $BELGE_KLASOR/KURULUM.md"
fi
echo "UYGULANDI (profil $PROFIL). Degisen dosyalar:"
git -C "$HEDEF" status --short

# 5. TenetBrain kaydi (kosullu; basarisizlik kurulumu bozmaz)
KD="$(kayit_durumu)"
if [ "$KD" = "KAYIT" ]; then
  if "$PYB" "$TENETBRAIN_PY" proje ekle "$HEDEF" --profil "$PROFIL"; then :; else echo "UYARI: tenetbrain.py proje ekle basarisiz (cikis $?); kurulum gecerli, kaydi elle yapin"; fi
else echo "UYARI: TenetBrain kaydi atlandi: $KD"; fi

# 6. GitHub (yalniz --github): commit, ANA KURAL, PRIVATE depo ve push
if [ "$GITHUB" = 1 ]; then
  EKLE=()
  for f in $BETIKLER manifest.json aktif-moduller.txt .gitignore "$BELGE_KLASOR" AGENTS.md CLAUDE.md .tenetbrain/DURUM.md; do [ ! -e "$HEDEF/$f" ] || EKLE+=("$f"); done
  git -C "$HEDEF" add -- "${EKLE[@]}"
  git -C "$HEDEF" diff --cached --quiet || git -C "$HEDEF" commit -q -m "TenetBrain v4 kurulumu (kart v4, betik v$SURUM, profil $PROFIL)" \
    || { echo "HATA: kurulum commit'i atilamadi" >&2; exit 2; }
  AK="$(ana_kural)"
  if [ -n "$AK" ]; then
    echo "ANA KURAL: GECMEDI ($AK). Uzak depo acilmadi, push yapilmadi; gizli dosyayi depodan cikarin (git rm --cached) ve yeniden deneyin." >&2
    exit 1
  fi
  echo "ANA KURAL: TAMAM"
  if git -C "$HEDEF" remote get-url origin >/dev/null 2>&1; then
    # Var olan GitHub uzagi PRIVATE degilse (ya da dogrulanamazsa) push yok: ANA KURAL private depo ister
    # fetch ve push (pushurl) adreslerinin hepsi denetlenir: push gercekte nereye gidiyorsa o PRIVATE olmali
    origin_uygun || { echo "ANA KURAL: GECMEDI (origin github.com/$GH_ORG/ altinda degil: $(origin_urlleri | tr '\n' ' ')). Push yapilmadi." >&2; exit 1; }
    while IFS= read -r URL; do
      [ -n "$URL" ] || continue
      GORUNUR="$(gh repo view "$URL" --json visibility -q .visibility 2>/dev/null || true)"
      [ "$GORUNUR" = "PRIVATE" ] || { echo "ANA KURAL: GECMEDI (origin $URL PRIVATE degil ya da dogrulanamadi: ${GORUNUR:-bilinmiyor}). Push yapilmadi." >&2; exit 1; }
    done <<EOF_URL
$(origin_urlleri)
EOF_URL
    git -C "$HEDEF" push -u origin "$ANA_DAL" || { echo "HATA: push basarisiz" >&2; exit 1; }
  else
    gh repo create "$GH_ORG/$(basename "$HEDEF")" --private --source "$HEDEF" --remote origin --push \
      || { echo "HATA: gh repo create basarisiz; kurulum commit'li, uzak yok" >&2; exit 1; }
  fi
  echo "GITHUB: $GH_ORG/$(basename "$HEDEF") (private) push edildi"
  echo "Sonraki adim: $0 $HEDEF --dogrula --ana-dal $ANA_DAL"
else
  echo "Sonraki adim: degisiklikleri inceleyip commit'leyin, ardindan: $0 $HEDEF --dogrula --ana-dal $ANA_DAL"
fi
echo "KLASOR GUVENI: masaustu uygulamasi yeni klasorde ilk sohbette guven penceresi acar. Bilgisayar basindayken su iki klasorde birer sohbet acip onaylayin; yoksa dal sohbeti acilamaz: $HEDEF ve $(dirname "$HEDEF")/$(basename "$HEDEF")-agaclar"
