#!/usr/bin/env bash
# kapi.sh v3.8: ayrik worktree, tam SHA, kapsam, gizli test, dinamik zorunlu komut ve kanit kapisi
# Kullanim: ./kapi.sh <IS_ID> <TESLIM_SHA_ya_da_DAL> [BEKLENEN_SOZLESME_V]
#   IS_ID "SOZ-" ile basliyorsa sozlesme dilimi kipidir (Mimar teslimi).
#   IS_ID "<MODUL>.<YAPRAK>" ise yaprak teslimidir; kurallar MODUL'den okunur (K-068).
#   Yaprakta manifest required_commands_yaprak varsa yalniz o komutlar ve unit_test kosar (K-069).
# Ortam: KAPI_GIZLI_KOK = depo disindaki gizli test klasoru (gizli testi olan modul icin zorunlu)
#        KAPI_ANA_DAL  = ana dal adi (varsayilan main; K-063)
# Manifest clean_env: kapi komutlarindan once temizlenecek ortam degiskenleri (K-064)
# Manifest env_error_patterns: ortam hatasi sayilacak cikti desenleri (K-065); eslesme tabanda dogrulanir (v3.8.5)
# Eklenen kod satirlarinda HOME atamasi ve ev dizinini hedefleyen silme KIRMIZI (K-071, v3.9)
# Cikis: 0 YESIL, 1 KIRMIZI/ESCALATE (isci hatasi), 2 HATA (yapilandirma/ortam), 3 BEKLEME (yuk)
set -euo pipefail

IS_ID="${1:-}"; TESLIM="${2:-}"; BEKLENEN_SOZ_V="${3:-}"
[ -n "$IS_ID" ] && [ -n "$TESLIM" ] || { echo "Kullanim: kapi.sh <IS_ID> <TESLIM_SHA> [SOZ_V]" >&2; exit 2; }

ORTAK="$(git rev-parse --path-format=absolute --git-common-dir)"
KOK="$(dirname "$ORTAK")"
[ -d "$KOK/.git" ] || { echo "HATA: ana depo koku bulunamadi" >&2; exit 2; }
DURUM="$KOK/durum.tsv"
LOCKDIR="$KOK/.durum.lock"
mkdir -p "$KOK/kanit" "$KOK/.kapi"
touch "$DURUM"

SOZ_KIPI=0
case "$IS_ID" in SOZ-*) SOZ_KIPI=1 ;; esac
# Yaprak kimligi <MODUL>.<YAPRAK> (K-068): kurallar MODUL'den okunur; sayac, kayit ve kanit IS_ID ile tutulur.
MODUL="$IS_ID"; YAPRAK=""
case "$IS_ID" in *.*) MODUL="${IS_ID%%.*}"; YAPRAK="${IS_ID#*.}"
  { [ -n "$MODUL" ] && [ -n "$YAPRAK" ] && [ "${YAPRAK#*.}" = "$YAPRAK" ]; } || { echo "HATA: gecersiz yaprak kimligi: $IS_ID (MODUL.YAPRAK)" >&2; exit 2; } ;; esac

MAN="$KOK/.kapi/manifest-main-$$.json"
# Ana dal parametresi (K-063); varsayilan main
ANA_DAL="${KAPI_ANA_DAL:-main}"
git check-ref-format --branch "$ANA_DAL" >/dev/null 2>&1 || { echo "HATA: gecersiz ana dal adi: $ANA_DAL" >&2; exit 2; }
# Ana dal bir kez sabitlenir; manifest, taban ve kanittaki kimlik hep bu commit'ten uretilir (K-062)
KURAL_MAIN_SHA="$(git -C "$KOK" rev-parse --verify "refs/heads/${ANA_DAL}^{commit}" 2>/dev/null)" || { echo "HATA: ana dal cozumlenemedi: $ANA_DAL" >&2; exit 2; }
git -C "$KOK" show "${KURAL_MAIN_SHA}:manifest.json" > "$MAN" 2>/dev/null || { echo "HATA: ${KURAL_MAIN_SHA}:manifest.json okunamadi" >&2; exit 2; }
KAPI_BETIK_SHA="$(shasum -a 256 "${BASH_SOURCE[0]}" | awk '{print $1}')"

mf() {
  python3 - "$MAN" "$MODUL" "$1" <<'PY'
import json, sys
try:
    m = json.load(open(sys.argv[1]))
    k = sys.argv[3]
    if k == "protected":
        print("\n".join(m.get("protected_paths", []))); sys.exit(0)
    if k == "shared":
        print("\n".join(m.get("shared_files", []))); sys.exit(0)
    if k == "required":
        print("\n".join(m.get("required_commands", ["unit_test"]))); sys.exit(0)
    if k == "required_yaprak":
        if "required_commands_yaprak" not in m:
            print("__YOK__"); sys.exit(0)
        l = m["required_commands_yaprak"]
        if not isinstance(l, list) or not all(isinstance(x, str) and x for x in l):
            print("__HATA__"); sys.exit(0)
        print("\n".join(l)); sys.exit(0)
    if k == "maxload":
        print(m.get("limits", {}).get("max_load_1m", 25)); sys.exit(0)
    if k == "install_inputs":
        print("\n".join(m.get("install_inputs", []))); sys.exit(0)
    if k.startswith("cmd:"):
        print(m.get("commands", {}).get(k[4:], "")); sys.exit(0)
    mods = m.get("modules", {})
    if sys.argv[2] not in mods:
        sys.exit(2)
    mod = mods[sys.argv[2]]
    if k == "allowed":
        print("\n".join(mod.get("allowed_files", [])))
    elif k == "version":
        print(mod.get("contract_version", ""))
    elif k == "test":
        print(mod.get("test_file", ""))
    elif k == "hidden_test":
        print(mod.get("hidden_test_file", ""))
except SystemExit:
    raise
except Exception:
    sys.exit(2)
PY
}

satir_yaz() {
  local durum="$1" tur="$2" notm="$3" kh="-" i=0
  [ -n "${KANIT:-}" ] && [ -f "$KOK/$KANIT" ] && kh="$(shasum -a 256 "$KOK/$KANIT" | awk '{print $1}')"
  until mkdir "$LOCKDIR" 2>/dev/null; do
    i=$((i + 1)); [ "$i" -lt 300 ] || { echo "HATA: durum kilidi 30 sn alinamadi ($LOCKDIR)" >&2; exit 2; }
    sleep 0.1
  done
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date '+%Y-%m-%d %H:%M:%S')" "KAPI" "$IS_ID" "$durum" "${TESLIM_SHA:--}" \
    "${TABAN_SHA:--}" "${SOZ_V:--}" "$tur" "${KANIT:--}" "$kh" "$notm" >> "$DURUM"
  rmdir "$LOCKDIR"
}

hata_cik() {
  echo "HATA: $1" >&2
  [ -n "${KANIT:-}" ] && echo "SONUC: HATA: $1" >> "$KOK/$KANIT"
  satir_yaz "HATA" "-" "$1"
  exit 2
}

AGAC=""
temizle() {
  rm -f "$MAN" "${ORTAM_DESEN:-}"
  if [ -n "$AGAC" ]; then git -C "$KOK" worktree remove --force "$AGAC" >/dev/null 2>&1 || true; fi
  if [ -n "${TABAN_AGAC:-}" ]; then git -C "$KOK" worktree remove --force "$TABAN_AGAC" >/dev/null 2>&1 || true; fi
}
trap temizle EXIT

if [ "$SOZ_KIPI" = 1 ]; then
  SOZ_V="-"
else
  SOZ_V="$(mf version)" || hata_cik "Bilinmeyen IS_ID ya da bozuk manifest: $IS_ID"
  [ -n "$SOZ_V" ] || hata_cik "contract_version tanimsiz: $IS_ID"
fi

TESLIM_SHA="$(git -C "$KOK" rev-parse --verify "${TESLIM}^{commit}" 2>/dev/null)" || hata_cik "Gecersiz commit/dal: $TESLIM"
TABAN_SHA="$(git -C "$KOK" merge-base "$KURAL_MAIN_SHA" "$TESLIM_SHA" 2>/dev/null)" || hata_cik "main ile ortak taban yok"
KISA_SHA="${TESLIM_SHA:0:12}"

if [ -n "$BEKLENEN_SOZ_V" ] && [ "$BEKLENEN_SOZ_V" != "$SOZ_V" ]; then
  hata_cik "Sozlesme surumu uyusmazligi: cagri=$BEKLENEN_SOZ_V manifest=$SOZ_V"
fi

# ESCALATE olmus is bu sozlesme surumunde yeniden kapiya giremez (K-046 & K-060)
ESC_SAYI="$(awk -F'\t' -v id="$IS_ID" -v v="$SOZ_V" '$3==id && $7==v && $4=="ESCALATE"' "$DURUM" | wc -l | tr -d ' ')"
[ "$ESC_SAYI" -eq 0 ] || hata_cik "Is bu sozlesme surumunde ESCALATE durumunda; TALIMAT/MIMAR karari gerekli"

ONCEKI="$(awk -F'\t' -v id="$IS_ID" -v v="$SOZ_V" \
  '$2=="KAPI" && $3==id && $7==v && ($4=="KIRMIZI" || $4=="ESCALATE")' "$DURUM" | wc -l | tr -d ' ')"
TUR=$((ONCEKI + 1))
KANIT="kanit/${IS_ID}-kapi-${SOZ_V}-tur${TUR}-${KISA_SHA}-$(date '+%Y%m%d-%H%M%S')-$$.txt"

kirmizi() {
  echo "SONUC: KIRMIZI: $1" >> "$KOK/$KANIT"
  if [ "$TUR" -ge 2 ]; then satir_yaz "ESCALATE" "${TUR}/2" "$1"; else satir_yaz "KIRMIZI" "${TUR}/2" "$1"; fi
  exit 1
}

{
  echo "MEKANIK KAPI v3.8: $IS_ID | Tur: $TUR | Sozlesme kipi: $SOZ_KIPI"
  echo "Teslim_SHA: $TESLIM_SHA"
  echo "Taban_SHA: $TABAN_SHA"
  echo "Sozlesme_V: $SOZ_V"
  echo "Ana_dal: $ANA_DAL"
  echo "Manifest: ${ANA_DAL}:manifest.json @ $KURAL_MAIN_SHA"
  echo "Kapi_betik_sha256: $KAPI_BETIK_SHA"
} > "$KOK/$KANIT"

# 1. Yuk kontrolu (K-050)
YUK="$(sysctl -n vm.loadavg 2>/dev/null | awk '{print $2}' || true)"
[ -n "$YUK" ] || YUK="$(cut -d' ' -f1 /proc/loadavg 2>/dev/null || echo 0)"
ESIK="$(mf maxload)"
if awk -v y="$YUK" -v e="$ESIK" 'BEGIN{exit !(y>e)}'; then
  echo "BEKLEME: yuk $YUK > $ESIK" >> "$KOK/$KANIT"
  satir_yaz "BEKLEME" "-" "yuk $YUK > $ESIK"
  exit 3
fi

# 2. Kapsam: ekleme, silme, rename (her iki yol da)
# core.quotepath kapali: ASCII disi yollar kacissiz yazilir, allowed_files ile birebir karsilastirilir (K-063)
DEGISEN_RAW="$(git -C "$KOK" -c core.quotepath=off diff --name-status -M "$TABAN_SHA" "$TESLIM_SHA")"
[ -n "$DEGISEN_RAW" ] || kirmizi "Bos teslim: tabana gore degisen dosya yok"
{ echo "--- DEGISEN DOSYALAR"; echo "$DEGISEN_RAW"; } >> "$KOK/$KANIT"
PROT="$(mf protected)"
SHARED=""
if [ "$SOZ_KIPI" = 0 ]; then
  ALLOWED="$(mf allowed)"
  [ -n "$ALLOWED" ] || hata_cik "allowed_files bos: $IS_ID"
  SHARED="$(mf shared)" || hata_cik "manifest shared_files okunamadi"
fi

kontrol_dosya() {
  local f="$1" izin=0 p a
  case "$f" in
    .env*|*/.env*|*.pem|*.key|*.p12|*.keystore) kirmizi "Gizli dosya teslimde: $f" ;;
  esac
  [ "$SOZ_KIPI" = 1 ] && return 0
  while IFS= read -r p; do
    [ -n "$p" ] || continue
    case "$f" in "$p"*) kirmizi "Korunan yol degisti: $f (bu dosya SOZ/MIMAR isi; MODUL teslimine koyma)" ;; esac
  done <<< "$PROT"
  case "$f" in kanit/*) return 0 ;; esac
  while IFS= read -r a; do
    [ -n "$a" ] || continue
    [ "$f" = "$a" ] && izin=1
    case "$a" in */) case "$f" in "$a"*) izin=1 ;; esac ;; esac
  done <<< "$ALLOWED"
  while IFS= read -r a; do
    [ -n "$a" ] || continue
    [ "$f" = "$a" ] && izin=1
    case "$a" in */) case "$f" in "$a"*) izin=1 ;; esac ;; esac
  done <<< "$SHARED"
  [ "$izin" = 1 ] || kirmizi "Kapsam disi dosya degisikligi: $f (allowed_files ya da manifest shared_files ile izin verilmeli; degilse SOZ/MIMAR isi)"
}
while IFS=$'\t' read -r _stat p1 p2; do
  [ -n "${p1:-}" ] && kontrol_dosya "$p1"
  [ -n "${p2:-}" ] && kontrol_dosya "$p2"
done <<< "$DEGISEN_RAW"

# Teslim install girdilerini degistirdi mi? (K-056)
IG="$(mf install_inputs)"
INSTALL_GIRDI_DEGISTI=0
if [ -n "$IG" ]; then
  while IFS=$'\t' read -r _s q1 q2; do
    for q in "${q1:-}" "${q2:-}"; do
      [ -n "$q" ] || continue
      while IFS= read -r g; do
        [ -n "$g" ] || continue
        [ "$q" = "$g" ] && INSTALL_GIRDI_DEGISTI=1
        case "$g" in */) case "$q" in "$g"*) INSTALL_GIRDI_DEGISTI=1 ;; esac ;; esac
      done <<< "$IG"
    done
  done <<< "$DEGISEN_RAW"
fi
echo "Install girdisi degisti: $INSTALL_GIRDI_DEGISTI" >> "$KOK/$KANIT"

# 3. Yalniz eklenen satirlarda tamamlanmamis kod ve gizli bilgi deseni
EKLENEN="$(git -C "$KOK" -c core.quotepath=off diff -U0 "$TABAN_SHA" "$TESLIM_SHA" | grep -E '^\+' | grep -vE '^\+\+\+ ' || true)"
if [ "$SOZ_KIPI" = 0 ] && grep -qE '(TODO|FIXME|HACK|Not implemented)' <<< "$EKLENEN"; then
  grep -nE '(TODO|FIXME|HACK|Not implemented)' <<< "$EKLENEN" | cut -c1-120 >> "$KOK/$KANIT"
  kirmizi "Tamamlanmamis kod isareti (TODO/FIXME/HACK)"
fi
SIR_DESEN='-----BEGIN [A-Z ]*PRIVATE KEY-----|aws_secret_access_key[[:space:]]*[:=][[:space:]]*["'\'']?[A-Za-z0-9/+=]{40}|(api_key|apikey|secret|token)[[:space:]]*[:=][[:space:]]*["'\''][A-Za-z0-9_/+=-]{16,}'
SIR_SAYI="$(grep -cE -- "$SIR_DESEN" <<< "$EKLENEN" || true)"
if [ "${SIR_SAYI:-0}" -gt 0 ]; then
  echo "--- SIR DESENI: eklenen satirlarda $SIR_SAYI eslesme (deger yazilmadi)" >> "$KOK/$KANIT"
  kirmizi "SUSPECT: eklenen satirlarda gizli bilgi deseni"
fi

# 3b. Ev dizini guvenligi (K-071, 22.11.2026 olayi: `HOME=$(mktemp -d) export ... HOME` ardindan `rm -rf "$HOME"`
#     ev dizinini sildi). Yalniz teslimin EKLEDIGI satirlar ve yalniz kod/betik dosyalari taranir; var olan satirlar
#     ve belgeler kirmizi uretmez. HOME atamasi ve ev dizinini hedefleyen silme KIRMIZI; `HOME=$HOME` (gercek degeri
#     korur) serbest. Bilincli istisna (ornek: sunucuda hizmet kullanicisi) satir sonunda `kapi:home-izinli` isareti
#     tasir ve denetimde gorunur. Degisken hedefli ozyinelemeli silme kanita UYARI olarak yazilir, denetim onek
#     dogrulamasina bakar.
EKLENEN_KOD="$(git -C "$KOK" -c core.quotepath=off diff -U0 "$TABAN_SHA" "$TESLIM_SHA" -- \
  '*.sh' '*.bash' '*.zsh' '*.command' '*.py' '*.js' '*.mjs' '*.cjs' '*.ts' '*.tsx' '*.yml' '*.yaml' \
  '*.gradle' '*.kts' '*.rb' '*.pl' 'Makefile' '*.mk' 2>/dev/null | grep -E '^\+' | grep -vE '^\+\+\+ ' | grep -v 'kapi:home-izinli' || true)"
EV_ATAMA='(^|[^A-Za-z0-9_])(export[[:space:]]+|env[[:space:]]+|local[[:space:]]+|declare[[:space:]]+(-[A-Za-z]+[[:space:]]+)*|typeset[[:space:]]+(-[A-Za-z]+[[:space:]]+)*)?["'\'']?HOME='
EV_KORU='(^|[^A-Za-z0-9_])["'\'']?HOME=["'\'']?\$\{?HOME\}?["'\'']?([[:space:]]|$)'
# /Us[e]rs: kisisel mutlak yol taramalarina takilmamak icin (v3.10.1)
EV_SIL='(^|[^A-Za-z0-9_])rm[[:space:]]+(-[A-Za-z]+[[:space:]]+)*(--[[:space:]]+)?["'\'']?(\$HOME|\$\{HOME\}|~|/Us[e]rs/[A-Za-z0-9._-]+)/?\*?["'\'']?([[:space:]]|$|;|&|\|)'
EV_ATAMA_SATIR="$(grep -E -- "$EV_ATAMA" <<< "$EKLENEN_KOD" | grep -vE -- "$EV_KORU" || true)"
if [ -n "$EV_ATAMA_SATIR" ]; then
  echo "--- EV DIZINI: eklenen satirlarda HOME atamasi (K-071)" >> "$KOK/$KANIT"
  cut -c1-160 <<< "$EV_ATAMA_SATIR" >> "$KOK/$KANIT"
  kirmizi "HOME atamasi (K-071): HOME hicbir betikte ya da testte yeniden atanmaz; urun kodu yolu acik bir degiskenden okusun"
fi
EV_SIL_SATIR="$(grep -E -- "$EV_SIL" <<< "$EKLENEN_KOD" || true)"
if [ -n "$EV_SIL_SATIR" ]; then
  echo "--- EV DIZINI: eklenen satirlarda ev dizinini hedefleyen silme (K-071)" >> "$KOK/$KANIT"
  cut -c1-160 <<< "$EV_SIL_SATIR" >> "$KOK/$KANIT"
  kirmizi "Ev dizinini hedefleyen silme (K-071)"
fi
SIL_UYARI="$(grep -E -- '(^|[^A-Za-z0-9_])rm[[:space:]]+-[A-Za-z]*[rR][A-Za-z]*[[:space:]]+[^|;&]*\$' <<< "$EKLENEN_KOD" || true)"
if [ -n "$SIL_UYARI" ]; then
  echo "UYARI: degisken hedefli ozyinelemeli silme, $(wc -l <<< "$SIL_UYARI" | tr -d ' ') satir (K-071: onek dogrulamasi denetimde)" >> "$KOK/$KANIT"
  cut -c1-160 <<< "$SIL_UYARI" >> "$KOK/$KANIT"
fi

# 4. Gizli test depoda olmamali; depo disindan kopyalanir
GIZLI_TEST=""
if [ "$SOZ_KIPI" = 0 ]; then
  GIZLI_TEST="$(mf hidden_test)"
  if [ -n "$GIZLI_TEST" ]; then
    if git -C "$KOK" cat-file -e "${TESLIM_SHA}:${GIZLI_TEST}" 2>/dev/null; then
      hata_cik "Gizli test depoda duruyor (isci okuyabilir): $GIZLI_TEST"
    fi
    [ -n "${KAPI_GIZLI_KOK:-}" ] && [ -f "$KAPI_GIZLI_KOK/$GIZLI_TEST" ] || hata_cik "Gizli test bulunamadi: \$KAPI_GIZLI_KOK/$GIZLI_TEST"
  fi
fi

clean_env_oku() {
  python3 - "$1" <<'PY'
import json, re, sys
m = json.load(open(sys.argv[1]))
l = m.get("clean_env", [])
if not isinstance(l, list):
    print("ERR:clean_env liste degil"); sys.exit(0)
yasak = {"PATH", "HOME", "USER", "SHELL", "TMPDIR", "LANG", "LC_ALL", "PWD", "TESLIM_SHA", "TABAN_SHA"}
for a in l:
    if not isinstance(a, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", a):
        print("ERR:gecersiz degisken adi: %r" % (a,)); sys.exit(0)
    if a in yasak or a.startswith("KAPI_"):
        print("ERR:temizlenemez degisken: %s" % a); sys.exit(0)
print(" ".join(l))
PY
}

# 4b. Ortam temizligi (K-064): entegrasyonun kendi degiskenleri ve manifestteki clean_env listesi
# kapi komutlarina kabuktan sizmaz. Betigin kendi kabugunda unset yapilmaz; komutlar env -u ile calisir.
CLEAN_ENV="$(clean_env_oku "$MAN")" || hata_cik "manifest clean_env okunamadi"
case "$CLEAN_ENV" in ERR:*) hata_cik "manifest clean_env: ${CLEAN_ENV#ERR:}" ;; esac
TEMIZ_LISTE="AKTIF_TESTLER AKTIF_MODULLER KAYNAK_TESLIM_SHA BIRLESIM_SHA${CLEAN_ENV:+ $CLEAN_ENV}"
ENV_TEMIZ="env"
for _tv in $TEMIZ_LISTE; do ENV_TEMIZ="$ENV_TEMIZ -u $_tv"; done
echo "Temizlenen_ortam: $TEMIZ_LISTE" >> "$KOK/$KANIT"

ortam_desen_oku() {
  # $1 manifest, $2 cikti dosyasi. env_error_patterns (K-065) her satira bir ERE olarak yazilir.
  python3 - "$1" "$2" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
l = m.get("env_error_patterns", [])
if not isinstance(l, list):
    print("ERR:env_error_patterns liste degil"); sys.exit(0)
for p in l:
    if not isinstance(p, str) or not p.strip() or "\n" in p or len(p) < 6:
        print("ERR:gecersiz desen (bos, cok satirli ya da 6 karakterden kisa): %r" % (p,)); sys.exit(0)
open(sys.argv[2], "w").write("".join(p + "\n" for p in l))
print("OK")
PY
}

# 4c. Ortam hatasi desenleri (K-065): basarisiz komutun ciktisi bu desenlerden birine uyarsa
# sonuc KIRMIZI degil HATA'dir (tur saymaz). Desenler gecerli ERE olmalidir.
ORTAM_DESEN="$KOK/.kapi/ortam-desen-$$.txt"
DESEN_SONUC="$(ortam_desen_oku "$MAN" "$ORTAM_DESEN")" || hata_cik "manifest env_error_patterns okunamadi"
case "$DESEN_SONUC" in ERR:*) hata_cik "manifest env_error_patterns: ${DESEN_SONUC#ERR:}" ;; esac
if [ -s "$ORTAM_DESEN" ]; then
  set +e; grep -E -f "$ORTAM_DESEN" < /dev/null >/dev/null 2>&1; _drc=$?; set -e
  [ "$_drc" -le 1 ] || hata_cik "manifest env_error_patterns: gecersiz duzenli ifade"
  echo "Ortam_hata_desenleri: $(wc -l < "$ORTAM_DESEN" | tr -d ' ')" >> "$KOK/$KANIT"
fi

ortam_hatasi_mi() {
  [ -s "$ORTAM_DESEN" ] || return 1
  tail -n "+$(( $1 + 1 ))" "$KOK/$KANIT" | grep -E -q -f "$ORTAM_DESEN"
}

# Ortam dogrulamasi (K-065, v3.8.5): desen teslimin ciktisinda eslesince ayni komut teslim olmadan ortak
# tabanda (TABAN_SHA) bir kez kosar. Isci tabani degistiremez; desen tabanda da eslesirse gercek ortam
# hatasidir (donus 0), tabanda gecer ya da desen tekrar etmezse hata teslimden gelir (donus 1).
TABAN_AGAC=""; TABAN_HAZIR=""
tabanda_tekrar_mi() {
  local ad="$1" komut="$2" ek="${3:-}" bas kod=0 e ekler="" yol ins
  echo "--- ortam_dogrulama: $ad ortak tabanda ($TABAN_SHA) teslimsiz yeniden kosuyor" >> "$KOK/$KANIT"
  if [ -z "$TABAN_HAZIR" ]; then
    TABAN_HAZIR="hazir"
    yol="$KOK/.kapi/${IS_ID}-tur${TUR}-${KISA_SHA}-taban"
    git -C "$KOK" worktree remove --force "$yol" >/dev/null 2>&1 || true
    if ! git -C "$KOK" worktree add --detach "$yol" "$TABAN_SHA" >> "$KOK/$KANIT" 2>&1; then
      TABAN_HAZIR="kurulamadi"
    else
      TABAN_AGAC="$yol"
      ins="$(mf "cmd:install")"
      if [ -n "$ins" ] && ! ( cd "$TABAN_AGAC" && $ENV_TEMIZ bash -c "$ins" ) >> "$KOK/$KANIT" 2>&1; then
        TABAN_HAZIR="kurulamadi"
      fi
    fi
  fi
  if [ "$TABAN_HAZIR" = "kurulamadi" ]; then
    echo "ortam_dogrulama: taban agaci hazirlanamadi (tesliminden bagimsiz); ortam hatasi sayilir" >> "$KOK/$KANIT"
    return 0
  fi
  for e in $ek; do
    if [ -e "$TABAN_AGAC/$e" ]; then
      ekler="$ekler $e"
    elif [ -n "${GIZLI_TEST:-}" ] && [ "$e" = "$GIZLI_TEST" ]; then
      mkdir -p "$TABAN_AGAC/$(dirname "$e")"; cp "$KAPI_GIZLI_KOK/$e" "$TABAN_AGAC/$e"; ekler="$ekler $e"
    fi
  done
  bas="$(wc -l < "$KOK/$KANIT" | tr -d ' ')"
  ( cd "$TABAN_AGAC" && $ENV_TEMIZ bash -c "$komut$ekler" ) >> "$KOK/$KANIT" 2>&1 || kod=$?
  if [ "$kod" -ne 0 ] && ortam_hatasi_mi "$bas"; then
    echo "ortam_dogrulama: desen tabanda da eslesti (gercek ortam hatasi)" >> "$KOK/$KANIT"
    return 0
  fi
  echo "ortam_dogrulama: tabanda tekrar etmedi (kod $kod); hata teslimden" >> "$KOK/$KANIT"
  return 1
}

test_sayisi_yaz() {
  # Test calistiricisi "test_ozet: gecen=N kalan=M ..." satiri basarsa son satir kanita yazilir.
  # gecen=0 ise 1 doner; cagiran yalniz basarili unit_test icin kapiyi KIRMIZI yapar.
  local sayim
  sayim="$(awk -v bas="$1" '
    NR <= bas { next }
    /^test_ozet: gecen=[0-9]+ kalan=[0-9]+/ { split($2, g, "="); split($3, k, "="); gecen = g[2] + 0; kalan = k[2] + 0; var = 1 }
    END { if (var) printf "TEST_SAYISI: gecen=%d kalan=%d\n", gecen, kalan; else print "TEST_SAYISI: NOT_RUN (test_ozet satiri yok)" }
  ' "$KOK/$KANIT")" || return 0
  printf '%s\n' "$sayim" >> "$KOK/$KANIT"
  case "$sayim" in TEST_SAYISI:\ gecen=0\ *) return 1 ;; esac
  return 0
}

# 5. Ayrik worktree
AGAC_YOL="$KOK/.kapi/${IS_ID}-tur${TUR}-${KISA_SHA}"
git -C "$KOK" worktree remove --force "$AGAC_YOL" >/dev/null 2>&1 || true
git -C "$KOK" worktree prune
[ ! -e "$AGAC_YOL" ] || hata_cik "Gecici agac yolu dolu ve worktree degil: $AGAC_YOL"
git -C "$KOK" worktree add --detach "$AGAC_YOL" "$TESLIM_SHA" >> "$KOK/$KANIT" 2>&1 || hata_cik "worktree add basarisiz"
AGAC="$AGAC_YOL"
[ "$(git -C "$AGAC" rev-parse HEAD)" = "$TESLIM_SHA" ] || hata_cik "Worktree SHA dogrulamasi basarisiz"

# Ayni anda kosan dallar ayni test portunu paylasmasin: port calisma klasorunden turetilir (20000-39999)
TENETBRAIN_PORT="${TENETBRAIN_PORT:-$((20000 + $(printf '%s' "$AGAC" | cksum | awk '{print $1}') % 20000))}"
export TESLIM_SHA TABAN_SHA TENETBRAIN_PORT
REQ_LIST="$(mf required)"
TAMAMLANAN_KOMUTLAR=","

zorunlu_mu() { grep -qx "$1" <<< "$REQ_LIST"; }

# Seviyeye gore kapi (K-069): yaprakta required_commands_yaprak tanimliysa yalniz o komutlar ve modulun
# kabul testi kosar; tam derleme ve agir testler dal teslimi kapisinda (KAPI_ANA_DAL=agac/<ANA>) bir kez kosar.
SEVIYE="tam"
if [ -n "$YAPRAK" ] && [ "$SOZ_KIPI" = 0 ]; then
  RY="$(mf required_yaprak)" || hata_cik "manifest required_commands_yaprak okunamadi"
  case "$RY" in
    __HATA__) hata_cik "manifest required_commands_yaprak bos olmayan metinlerden olusan bir liste olmali" ;;
    __YOK__) ;;
    *) SEVIYE="yaprak"; REQ_LIST="$RY" ;;
  esac
fi
echo "Seviye: $SEVIYE" >> "$KOK/$KANIT"
seviyede_mi() { [ "$SEVIYE" = "tam" ] || [ "$1" = "unit_test" ] || zorunlu_mu "$1"; }

calistir() {
  local ad="$1" ek="${2:-}" komut
  komut="$(mf "cmd:$ad")"
  if [ -z "$komut" ]; then
    echo "--- $ad: NOT_RUN (manifestte tanimsiz)" >> "$KOK/$KANIT"
    if zorunlu_mu "$ad"; then hata_cik "Zorunlu komut manifestte tanimsiz: $ad"; fi
    return 0
  fi
  echo "--- $ad: $komut $ek" >> "$KOK/$KANIT"
  if [ "$ad" = "install" ]; then
    if ! ( cd "$AGAC" && $ENV_TEMIZ bash -c "$komut $ek" ) >> "$KOK/$KANIT" 2>&1; then
      [ "$INSTALL_GIRDI_DEGISTI" = 1 ] && kirmizi "install hatasi (teslim install girdilerini degistirdi)"
      hata_cik "install (ortam hazirlama) hatasi"
    fi
    if ! git -C "$AGAC" diff --quiet || ! git -C "$AGAC" diff --cached --quiet; then
      git -C "$AGAC" status --short >> "$KOK/$KANIT"
      [ "$INSTALL_GIRDI_DEGISTI" = 1 ] && kirmizi "install izlenen dosyayi degistirdi (teslimin install girdileri tutarsiz)"
      hata_cik "install izlenen dosyayi degistirdi; dosyaya dokunmayan komut kullanin (npm ci gibi)"
    fi
  else
    local bas kod=0
    bas="$(wc -l < "$KOK/$KANIT" | tr -d ' ')"
    ( cd "$AGAC" && $ENV_TEMIZ bash -c "$komut $ek" ) >> "$KOK/$KANIT" 2>&1 || kod=$?
    if [ "$ad" = "unit_test" ]; then
      if ! test_sayisi_yaz "$bas"; then
        if [ "$kod" -eq 0 ]; then
          kirmizi "test kosusu modulu atladi (test_ozet gecen=0)"
        fi
      fi
    fi
    if [ "$kod" -ne 0 ]; then
      if ortam_hatasi_mi "$bas"; then
        tabanda_tekrar_mi "$ad" "$komut" "$ek" \
          && hata_cik "Ortam hatasi ($ad, tur saymaz): env_error_patterns teslimde ve tabanda eslesti"
        kirmizi "$ad hatasi (ortam deseni eslesti ama tabanda tekrar etmedi; hata teslimden)"
      fi
      kirmizi "$ad hatasi"
    fi
  fi
  TAMAMLANAN_KOMUTLAR="${TAMAMLANAN_KOMUTLAR}${ad},"
}

for ad in install build lint typecheck; do
  if seviyede_mi "$ad"; then
    calistir "$ad"
  else
    echo "--- $ad: NOT_RUN (yaprak seviyesi; tam kontrol dal teslimi kapisinda)" >> "$KOK/$KANIT"
  fi
done

if [ "$SOZ_KIPI" = 0 ]; then
  TEST_DOSYA="$(mf test)"
  [ -n "$TEST_DOSYA" ] && [ -f "$AGAC/$TEST_DOSYA" ] || hata_cik "Kabul testi dosyasi bulunamadi: $TEST_DOSYA"
  calistir unit_test "$TEST_DOSYA"
  if [ -n "$GIZLI_TEST" ]; then
    mkdir -p "$AGAC/$(dirname "$GIZLI_TEST")"
    cp "$KAPI_GIZLI_KOK/$GIZLI_TEST" "$AGAC/$GIZLI_TEST"
    echo "Gizli_test_sha256: $(shasum -a 256 "$AGAC/$GIZLI_TEST" | awk '{print $1}') ($GIZLI_TEST; kayit icin, entegrasyonda dogrulanmaz)" >> "$KOK/$KANIT"
    calistir unit_test "$GIZLI_TEST"
    rm -f "$AGAC/$GIZLI_TEST"
  fi
else
  echo "--- unit_test: N/A (sozlesme dilimi; testler bos govdeye karsi kirmizi olmali)" >> "$KOK/$KANIT"
  echo "TEST_SAYISI: NOT_RUN (sozlesme dilimi)" >> "$KOK/$KANIT"
  TAMAMLANAN_KOMUTLAR="${TAMAMLANAN_KOMUTLAR}unit_test,"
fi

# 5b. required_commands listesinde olup henuz calismamis ek zorunlu komutlari yurut ve dogrula (K-057)
while IFS= read -r req_ad; do
  [ -n "$req_ad" ] || continue
  if [ "$SOZ_KIPI" = 1 ] && [ "$req_ad" = "unit_test" ]; then continue; fi
  # Sir taramasi asagidaki uc durumlu adimda yalniz bir kez calisir
  if [ "$req_ad" = "secret_scan" ]; then continue; fi
  if [[ "$TAMAMLANAN_KOMUTLAR" != *",${req_ad},"* ]]; then
    calistir "$req_ad"
  fi
  [[ "$TAMAMLANAN_KOMUTLAR" == *",${req_ad},"* ]] || hata_cik "Zorunlu kontrol tamamlanmadi: $req_ad"
done <<< "$REQ_LIST"

# 6. Uc durumlu sir taramasi: 0 CLEAN, 1 SUSPECT (isci), diger SCAN_ERR (ortam)
SEC_CMD="$(mf "cmd:secret_scan")"
if [ -n "$SEC_CMD" ]; then
  echo "--- secret_scan: $SEC_CMD" >> "$KOK/$KANIT"
  set +e
  ( cd "$AGAC" && $ENV_TEMIZ bash -c "$SEC_CMD" ) >> "$KOK/$KANIT" 2>&1
  SEC_RC=$?
  set -e
  case "$SEC_RC" in
    0) echo "secret_scan: CLEAN" >> "$KOK/$KANIT" ;;
    1) kirmizi "SUSPECT: secret_scan eslesme buldu" ;;
    *) hata_cik "SCAN_ERR: secret_scan calismadi (kod $SEC_RC)" ;;
  esac
  TAMAMLANAN_KOMUTLAR="${TAMAMLANAN_KOMUTLAR}secret_scan,"
else
  echo "--- secret_scan: NOT_RUN (tanimsiz; yalniz eklenen satir deseni bakildi)" >> "$KOK/$KANIT"
  if zorunlu_mu secret_scan; then hata_cik "Zorunlu komut manifestte tanimsiz: secret_scan"; fi
fi

# 7. Test sirasinda HEAD veya izlenen kaynak/test dosyalari degisti mi?
[ "$(git -C "$AGAC" rev-parse HEAD)" = "$TESLIM_SHA" ] || kirmizi "Test sirasinda HEAD degisti"
if ! git -C "$AGAC" diff --quiet || ! git -C "$AGAC" diff --cached --quiet; then
  git -C "$AGAC" status --short >> "$KOK/$KANIT"
  kirmizi "Kontrol komutlari izlenen kaynak veya test dosyalarini degistirdi"
fi

echo "SONUC: YESIL" >> "$KOK/$KANIT"
satir_yaz "YESIL" "${TUR}/2" "Kapsam, derleme, lint, tip, test ve sir kontrolu gecti"
exit 0
