#!/usr/bin/env bash
# entegrasyon.sh v3.8: sirali, zorunlu kanit, gecisli bagimlilik, dinamik zorunlu komut,
# ESCALATE/KIRMIZI/RET durum gecisi (K-060) ve baglama aninda atomik kilit dogrulamali birlestirme
# Kullanim: ./entegrasyon.sh <IS_ID> <TESLIM_SHA>
# Cikis: 0 BAGLANDI, 1 RET/CAKISMA, 2 HATA, 3 BEKLE (baska entegrasyon suruyor ya da SIRA_BEKLE)
# Ortam: KAPI_ANA_DAL = ana dal adi (varsayilan main; K-063)
set -euo pipefail

IS_ID="${1:-}"; TESLIM_IN="${2:-}"
[ -n "$IS_ID" ] && [ -n "$TESLIM_IN" ] || { echo "Kullanim: entegrasyon.sh <IS_ID> <TESLIM_SHA>" >&2; exit 2; }

ORTAK="$(git rev-parse --path-format=absolute --git-common-dir)"
KOK="$(dirname "$ORTAK")"
[ -d "$KOK/.git" ] || { echo "HATA: ana depo koku bulunamadi" >&2; exit 2; }
DURUM="$KOK/durum.tsv"
LOCKDIR="$KOK/.durum.lock"
ENT_LOCK="$KOK/.entegrasyon.lock"
mkdir -p "$KOK/kanit" "$KOK/.kapi"
touch "$DURUM"

mkdir "$ENT_LOCK" 2>/dev/null || { echo "HATA: baska entegrasyon suruyor ($ENT_LOCK)" >&2; exit 3; }
GECICI=""; MAN=""; TUTULAN_DURUM_KILIDI=0
temizle() {
  [ "$TUTULAN_DURUM_KILIDI" = 1 ] && rmdir "$LOCKDIR" 2>/dev/null || true
  [ -n "$GECICI" ] && git -C "$KOK" worktree remove --force "$GECICI" >/dev/null 2>&1 || true
  [ -n "${TABAN_AGAC:-}" ] && git -C "$KOK" worktree remove --force "$TABAN_AGAC" >/dev/null 2>&1 || true
  [ -n "$MAN" ] && rm -f "$MAN"
  rm -f "${ORTAM_DESEN:-}"
  rmdir "$ENT_LOCK" 2>/dev/null || true
}
trap temizle EXIT

# KAYNAK_TESLIM_SHA betik boyunca asla degistirilmez
TESLIM_SHA="$(git -C "$KOK" rev-parse --verify "${TESLIM_IN}^{commit}" 2>/dev/null)" || { echo "HATA: gecersiz commit" >&2; exit 2; }
ANA_DAL="${KAPI_ANA_DAL:-main}"
git check-ref-format --branch "$ANA_DAL" >/dev/null 2>&1 || { echo "HATA: gecersiz ana dal adi: $ANA_DAL" >&2; exit 2; }
MAIN_BASLANGIC="$(git -C "$KOK" rev-parse --verify "refs/heads/${ANA_DAL}^{commit}" 2>/dev/null)" || { echo "HATA: ana dal cozumlenemedi: $ANA_DAL" >&2; exit 2; }
KANIT="kanit/${IS_ID}-entegrasyon-${TESLIM_SHA:0:12}-$(date '+%Y%m%d-%H%M%S')-$$.txt"
echo "ENTEGRASYON v3.8: $IS_ID | Kaynak_Teslim_SHA: $TESLIM_SHA | ana dal $ANA_DAL: $MAIN_BASLANGIC" > "$KOK/$KANIT"

kilit_al() {
  local i=0
  until mkdir "$LOCKDIR" 2>/dev/null; do
    i=$((i + 1)); [ "$i" -lt 300 ] || { echo "HATA: durum kilidi alinamadi" >&2; exit 2; }
    sleep 0.1
  done
  TUTULAN_DURUM_KILIDI=1
}

kilit_birak() {
  if [ "$TUTULAN_DURUM_KILIDI" = 1 ]; then
    rmdir "$LOCKDIR" 2>/dev/null || true
    TUTULAN_DURUM_KILIDI=0
  fi
}

satir_yaz_kilitsiz() {
  local kh
  kh="$(shasum -a 256 "$KOK/$KANIT" | awk '{print $1}')"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date '+%Y-%m-%d %H:%M:%S')" "ENTEGRASYON" "$IS_ID" "$1" "$TESLIM_SHA" \
    "$MAIN_BASLANGIC" "${SOZ_V:--}" "-" "$KANIT" "$kh" "$2" >> "$DURUM"
}

satir_yaz() {
  if [ "$TUTULAN_DURUM_KILIDI" = 1 ]; then
    satir_yaz_kilitsiz "$1" "$2"
    kilit_birak
  else
    kilit_al
    satir_yaz_kilitsiz "$1" "$2"
    kilit_birak
  fi
}

ret() { echo "SONUC: $1: $2" >> "$KOK/$KANIT"; satir_yaz "$1" "$2"; echo "$1: $2" >&2; exit 1; }
hata_ent() { echo "SONUC: HATA: $1" >> "$KOK/$KANIT"; satir_yaz "HATA" "$1"; echo "HATA: $1" >&2; exit 2; }
sira_bekle() { echo "SONUC: SIRA_BEKLE: $1" >> "$KOK/$KANIT"; satir_yaz "SIRA_BEKLE" "$1"; echo "SIRA_BEKLE: $1" >&2; exit 3; }

# 1. Kurallar ve gecisli (transitive) bagimlilik listesi main'den okunur (\x1f ayraci ile, K-055)
MAN="$KOK/.kapi/manifest-ent-$$.json"
# Kurallar, betigin basinda sabitlenen MAIN_BASLANGIC commit'inden okunur (K-062)
git -C "$KOK" show "${MAIN_BASLANGIC}:manifest.json" > "$MAN" 2>/dev/null || hata_ent "${MAIN_BASLANGIC}:manifest.json okunamadi"
SOZ_KIPI=0; case "$IS_ID" in SOZ-*) SOZ_KIPI=1 ;; esac
# Yaprak kimligi <MODUL>.<YAPRAK> (K-068): kurallar MODUL'den okunur; sayac, kayit ve kanit IS_ID ile tutulur.
MODUL="$IS_ID"; YAPRAK=""
case "$IS_ID" in *.*) MODUL="${IS_ID%%.*}"; YAPRAK="${IS_ID#*.}"
  { [ -n "$MODUL" ] && [ -n "$YAPRAK" ] && [ "${YAPRAK#*.}" = "$YAPRAK" ]; } || hata_ent "gecersiz yaprak kimligi: $IS_ID (MODUL.YAPRAK)" ;; esac

BILGI="$(python3 - "$MAN" "$MODUL" "$SOZ_KIPI" "${YAPRAK:+1}" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
c = m.get("commands", {})
req_int = ",".join(m.get("required_integration_commands", ["unit_test"]))
seviye = "tam"
if len(sys.argv) > 4 and sys.argv[4] == "1" and sys.argv[3] != "1" and "required_integration_commands_yaprak" in m:
    ry = m["required_integration_commands_yaprak"]
    if not isinstance(ry, list) or not all(isinstance(x, str) and x for x in ry):
        sys.exit(2)
    req_int = ",".join(ry); seviye = "yaprak"
if sys.argv[3] == "1":
    v, r, deps_str, pure_deps_str = "-", "kritik", sys.argv[2], ""
else:
    mods = m.get("modules", {})
    if sys.argv[2] not in mods:
        sys.exit(2)
    mod = mods[sys.argv[2]]
    v, r = mod["contract_version"], mod.get("risk", "kritik")
    seen = set()
    stack = [sys.argv[2]]
    while stack:
        cur = stack.pop()
        if cur not in seen:
            seen.add(cur)
            for d in mods.get(cur, {}).get("depends_on", []):
                stack.append(d)
    deps_str = ",".join(seen)
    pure_deps_str = ",".join(seen - {sys.argv[2]})
print("\x1f".join([
    v, r,
    c.get("install", ""),
    c.get("unit_test", ""),
    c.get("integration_test", ""),
    c.get("secret_scan", ""),
    req_int, deps_str, pure_deps_str, seviye
]))
PY
)" || hata_ent "manifestte IS_ID yok veya bozuk: $IS_ID"
IFS=$'\x1f' read -r SOZ_V RISK INSTALL_CMD UNIT_CMD BIRLESIK_CMD SEC_CMD REQ_INT DEPS_CSV PURE_DEPS_CSV SEVIYE_ENT <<< "$BILGI"
echo "Seviye: ${SEVIYE_ENT:-tam}" >> "$KOK/$KANIT"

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

# Ortam temizligi (K-064): manifestteki clean_env degiskenleri birlesik komutlara kabuktan sizmaz.
# Entegrasyonun kendi export ettigi degiskenler (AKTIF_TESTLER vb.) listede olsa da komutlara verilir.
CLEAN_ENV="$(clean_env_oku "$MAN")" || hata_ent "manifest clean_env okunamadi"
case "$CLEAN_ENV" in ERR:*) hata_ent "manifest clean_env: ${CLEAN_ENV#ERR:}" ;; esac
ENV_TEMIZ="env"
for _tv in $CLEAN_ENV; do
  case " AKTIF_TESTLER AKTIF_MODULLER KAYNAK_TESLIM_SHA BIRLESIM_SHA " in *" $_tv "*) continue ;; esac
  ENV_TEMIZ="$ENV_TEMIZ -u $_tv"
done
echo "Temizlenen_ortam: ${CLEAN_ENV:-yok}" >> "$KOK/$KANIT"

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

# Ortam hatasi desenleri (K-065): basarisiz birlesik komutun ciktisi eslesirse RET degil HATA
ORTAM_DESEN="$KOK/.kapi/ortam-desen-ent-$$.txt"
DESEN_SONUC="$(ortam_desen_oku "$MAN" "$ORTAM_DESEN")" || hata_ent "manifest env_error_patterns okunamadi"
case "$DESEN_SONUC" in ERR:*) hata_ent "manifest env_error_patterns: ${DESEN_SONUC#ERR:}" ;; esac
if [ -s "$ORTAM_DESEN" ]; then
  set +e; grep -E -f "$ORTAM_DESEN" < /dev/null >/dev/null 2>&1; _drc=$?; set -e
  [ "$_drc" -le 1 ] || hata_ent "manifest env_error_patterns: gecersiz duzenli ifade"
fi
ortam_hatasi_mi() {
  [ -s "$ORTAM_DESEN" ] || return 1
  tail -n "+$(( $1 + 1 ))" "$KOK/$KANIT" | grep -E -q -f "$ORTAM_DESEN"
}

# Ortam dogrulamasi (K-065, v3.8.5): desen birlesik ciktida eslesince ayni komut teslim olmadan guncel ana dalda
# (MAIN_BASLANGIC) bir kez kosar. Desen orada da eslesirse gercek ortam hatasidir (0), eslesmezse hata teslimden (1).
TABAN_AGAC=""; TABAN_HAZIR=""
tabanda_tekrar_mi() {
  local ad="$1" komut="$2" ek="${3:-}" bas kod=0 e ekler="" yol
  echo "--- ortam_dogrulama: $ad ana dalda ($MAIN_BASLANGIC) teslimsiz yeniden kosuyor" >> "$KOK/$KANIT"
  if [ -z "$TABAN_HAZIR" ]; then
    TABAN_HAZIR="hazir"
    yol="$KOK/.kapi/ent-${IS_ID}-${TESLIM_SHA:0:12}-taban"
    git -C "$KOK" worktree remove --force "$yol" >/dev/null 2>&1 || true
    if ! git -C "$KOK" worktree add --detach "$yol" "$MAIN_BASLANGIC" >> "$KOK/$KANIT" 2>&1; then
      TABAN_HAZIR="kurulamadi"
    else
      TABAN_AGAC="$yol"
      if [ -n "$INSTALL_CMD" ] && ! ( cd "$TABAN_AGAC" && $ENV_TEMIZ bash -c "$INSTALL_CMD" ) >> "$KOK/$KANIT" 2>&1; then
        TABAN_HAZIR="kurulamadi"
      fi
    fi
  fi
  if [ "$TABAN_HAZIR" = "kurulamadi" ]; then
    echo "ortam_dogrulama: taban agaci hazirlanamadi (tesliminden bagimsiz); ortam hatasi sayilir" >> "$KOK/$KANIT"
    return 0
  fi
  for e in $ek; do
    [ -e "$TABAN_AGAC/$e" ] && ekler="$ekler $e"
  done
  bas="$(wc -l < "$KOK/$KANIT" | tr -d ' ')"
  ( cd "$TABAN_AGAC" && $ENV_TEMIZ bash -c "$komut$ekler" ) >> "$KOK/$KANIT" 2>&1 || kod=$?
  if [ "$kod" -ne 0 ] && ortam_hatasi_mi "$bas"; then
    echo "ortam_dogrulama: desen ana dalda da eslesti (gercek ortam hatasi)" >> "$KOK/$KANIT"
    return 0
  fi
  echo "ortam_dogrulama: ana dalda tekrar etmedi (kod $kod); hata teslimden" >> "$KOK/$KANIT"
  return 1
}

ent_cmd_oku() {
  python3 - "$MAN" "$1" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
print(m.get("commands", {}).get(sys.argv[2], ""))
PY
}

# Onay, ESCALATE/KIRMIZI/RET bariyeri (K-060) ve gecisli ONAY_DUSTU dogrulama fonksiyonu
# Hem baslangicta hem de baglama aninda .durum.lock altinda cagrilir (K-058 & K-060)
onay_zinciri_dogrula() {
  # 2a. Bu is bu sozlesme surumunde ESCALATE durumunda mi? (K-060)
  ESC_SATIR="$(awk -F'\t' -v id="$IS_ID" -v v="$SOZ_V" \
    '$3==id && $7==v && $4=="ESCALATE" {print $2" (satir "NR")"}' "$DURUM")"
  [ -z "$ESC_SATIR" ] || ret "RET" "Is bu sozlesme surumunde ESCALATE durumunda; baglanamaz: $ESC_SATIR"

  # 2b. Gecerli son KAPI YESIL kaydini bul
  YESIL_SATIR="$(awk -F'\t' -v id="$IS_ID" -v sha="$TESLIM_SHA" -v v="$SOZ_V" \
    '$2=="KAPI" && $3==id && $4=="YESIL" && $5==sha && $7==v {n=NR; k=$9; h=$10} END{if(n) print n"\037"k"\037"h}' "$DURUM")"
  [ -n "$YESIL_SATIR" ] || ret "RET" "Bu SHA ve sozlesme surumu icin KAPI YESIL yok"
  IFS=$'\x1f' read -r Y_NO KAPI_KANIT KAPI_HASH <<< "$YESIL_SATIR"
  [ -n "$KAPI_KANIT" ] && [ "$KAPI_KANIT" != "-" ] && [ -f "$KOK/$KAPI_KANIT" ] || ret "RET" "Kapi kanit dosyasi yok: $KAPI_KANIT"
  [ -n "$KAPI_HASH" ] && [ "$KAPI_HASH" != "-" ] || ret "RET" "Kapi kanit sha256 degeri bos"
  [ "$(shasum -a 256 "$KOK/$KAPI_KANIT" | awk '{print $1}')" = "$KAPI_HASH" ] || ret "RET" "Kapi kanitinin sha256 degeri durum satiriyla uyusmuyor"
  grep -qx "Teslim_SHA: $TESLIM_SHA" "$KOK/$KAPI_KANIT" || ret "RET" "Kapi kanitindaki SHA uyusmuyor"
  grep -qx "SONUC: YESIL" "$KOK/$KAPI_KANIT" || ret "RET" "Kapi kaniti YESIL ile bitmiyor"

  # 2b2. Kapi kurallari YESIL'den sonra degisti mi? (K-061)
  # Kapinin kullandigi manifest ile guncel main manifesti yalniz kapiyi etkileyen alanlarda karsilastirilir.
  # Yeni modul eklenmesi, limits ve entegrasyon komutlari karsilastirmaya girmez.
  # Kapi ayni ana dala gore mi kostu? (K-063) Ana_dal satiri olmayan eski kanit main sayilir.
  KAPI_ANA_DAL_KANIT="$(sed -n 's/^Ana_dal: //p' "$KOK/$KAPI_KANIT" | head -1)"
  [ "${KAPI_ANA_DAL_KANIT:-main}" = "$ANA_DAL" ] || hata_ent "Kapi baska ana dala gore kostu (${KAPI_ANA_DAL_KANIT:-main}); $ANA_DAL icin kapiyi yeniden kosun"
  KAPI_MAN_SHA="$(sed -n 's/^Manifest: [^ ]*:manifest.json @ \([0-9a-f]\{40\}\)$/\1/p' "$KOK/$KAPI_KANIT" | head -1)"
  [ -n "$KAPI_MAN_SHA" ] || hata_ent "Kapi kanitinda manifest kimligi yok; kapiyi yeniden kosun"
  ESKI_MAN="$KOK/.kapi/manifest-kapi-$$.json"
  git -C "$KOK" show "${KAPI_MAN_SHA}:manifest.json" > "$ESKI_MAN" 2>/dev/null \
    || { rm -f "$ESKI_MAN"; hata_ent "Kapinin kullandigi manifest okunamadi: $KAPI_MAN_SHA"; }
  KURAL_FARK="$(python3 - "$ESKI_MAN" "$MAN" "$MODUL" <<'PY'
import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2])); i = sys.argv[3]
def ozet(m):
    c = m.get("commands", {})
    req = m.get("required_commands", ["unit_test"])
    adlar = {"install", "build", "lint", "typecheck", "unit_test", "secret_scan"} | set(req)
    mod = m.get("modules", {}).get(i, {})
    return {
        "required_commands": req,
        "protected_paths": m.get("protected_paths", []),
        "shared_files": m.get("shared_files", []),
        "install_inputs": m.get("install_inputs", []),
        "clean_env": m.get("clean_env", []),
        "env_error_patterns": m.get("env_error_patterns", []),
        "required_commands_yaprak": m.get("required_commands_yaprak"),
        "required_integration_commands_yaprak": m.get("required_integration_commands_yaprak"),
        "commands": {k: c.get(k, "") for k in sorted(adlar)},
        "module": {k: mod.get(k) for k in ("allowed_files", "test_file", "hidden_test_file", "contract_version")},
    }
x, y = ozet(a), ozet(b)
fark = [k for k in x if x[k] != y[k]]
print("AYNI" if not fark else ",".join(fark))
PY
)" || { rm -f "$ESKI_MAN"; hata_ent "Kural karsilastirmasi yapilamadi"; }
  rm -f "$ESKI_MAN"
  [ "$KURAL_FARK" = "AYNI" ] || hata_ent "Kapi kurallari YESIL'den sonra degisti ($KURAL_FARK); kapiyi yeniden kosun"

  # 2b3. Kapi, main'deki kapi.sh ile mi kostu? (K-062) kapi.sh depoda yoksa bu kontrol atlanir ve kanita yazilir.
  KAPI_BETIK_SHA="$(sed -n 's/^Kapi_betik_sha256: \([0-9a-f]\{64\}\)$/\1/p' "$KOK/$KAPI_KANIT" | head -1)"
  [ -n "$KAPI_BETIK_SHA" ] || hata_ent "Kapi kanitinda kapi betigi kimligi yok; kapiyi yeniden kosun"
  if git -C "$KOK" cat-file -e "${MAIN_BASLANGIC}:kapi.sh" 2>/dev/null; then
    GUNCEL_BETIK_SHA="$(git -C "$KOK" show "${MAIN_BASLANGIC}:kapi.sh" | shasum -a 256 | awk '{print $1}')"
    [ "$KAPI_BETIK_SHA" = "$GUNCEL_BETIK_SHA" ] \
      || hata_ent "Kapi, main'deki kapi.sh'tan farkli bir betikle kostu; kapiyi main'deki betikle yeniden kosun"
  else
    echo "Kapi betigi karsilastirmasi: NOT_RUN (kapi.sh depoda yok)" >> "$KOK/$KANIT"
  fi

  # 2c. Secilen YESIL satirindan (Y_NO) sonra ayni IS_ID ve SOZ_V icin KAPI KIRMIZI/ESCALATE ya da ISCI BLOCK var mi? (K-060)
  SONRAKI_OLUMSUZ="$(awk -F'\t' -v id="$IS_ID" -v v="$SOZ_V" -v y="$Y_NO" \
    'NR>y && $3==id && $7==v && (($2=="KAPI" && ($4=="KIRMIZI" || $4=="ESCALATE")) || ($2=="ISCI" && ($4=="BLOCK" || $4=="BLOCK_TEST"))) {print $2":"$4" (satir "NR")"}' "$DURUM")"
  [ -z "$SONRAKI_OLUMSUZ" ] || ret "RET" "YESIL sonrasinda onayi gecersiz kilan kayit var: $SONRAKI_OLUMSUZ"

  # 2d. Kendisinde veya gecisli bagimliliklarinda (A -> B -> C) YESIL sonrasinda ONAY_DUSTU var mi?
  DUSTU_SATIR="$(awk -F'\t' -v deps=",$DEPS_CSV," -v y="$Y_NO" \
    'NR>y && index(deps, ","$3",")>0 && $4=="ONAY_DUSTU" {print $3" (satir "NR")"}' "$DURUM")"
  [ -z "$DUSTU_SATIR" ] || ret "RET" "YESIL sonrasinda modulde veya bagimlilik zincirinde ONAY_DUSTU var: $DUSTU_SATIR"

  # 2e. YESIL sonrasindaki SON DENETIM kararini kontrol et (son karar RET veya ESCALATE ise baglanamaz - K-060)
  DEN_BILGI="$(awk -F'\t' -v id="$IS_ID" -v sha="$TESLIM_SHA" -v v="$SOZ_V" -v y="$Y_NO" \
    'NR>y && $2=="DENETIM" && $3==id && $5==sha && $7==v {d=$4; k=$9; h=$10} END{if(d) print d"\037"k"\037"h}' "$DURUM")"
  [ -n "$DEN_BILGI" ] || ret "RET" "YESIL sonrasi DENETIM kaydi yok"
  IFS=$'\x1f' read -r DEN DEN_KANIT DEN_HASH <<< "$DEN_BILGI"

  if [ "$RISK" = "kritik" ] || [ "$SOZ_KIPI" = 1 ]; then
    [ "$DEN" = "UYGUN" ] || ret "RET" "Kritik modul ya da sozlesme diliminde YESIL sonrasi DENETIM UYGUN zorunlu (bulunan: $DEN)"
  else
    [ "$DEN" = "UYGUN" ] || [ "$DEN" = "ATLANDI" ] || ret "RET" "YESIL sonrasi DENETIM UYGUN ya da ATLANDI yok (bulunan: $DEN)"
  fi

  if [ "$DEN" = "UYGUN" ]; then
    [ -n "${DEN_KANIT:-}" ] && [ "$DEN_KANIT" != "-" ] && [ -f "$KOK/$DEN_KANIT" ] \
      || ret "RET" "DENETIM UYGUN kararinda gecerli denetim kanit dosyasi zorunludur"
    [ -n "${DEN_HASH:-}" ] && [ "$DEN_HASH" != "-" ] \
      || ret "RET" "DENETIM UYGUN kararinda kanit sha256 degeri zorunludur"
    [ "$(shasum -a 256 "$KOK/$DEN_KANIT" | awk '{print $1}')" = "$DEN_HASH" ] \
      || ret "RET" "Denetim kanitinin sha256 degeri durum satiriyla uyusmuyor"
    grep -qx "Teslim_SHA: $TESLIM_SHA" "$KOK/$DEN_KANIT" \
      || ret "RET" "Denetim kanitindaki Teslim_SHA bu teslimle uyusmuyor"
    grep -qx "KARAR: UYGUN" "$KOK/$DEN_KANIT" \
      || ret "RET" "Denetim kanitinda 'KARAR: UYGUN' satiri bulunamadi"
  fi
}

# 2. Baslangic kanit, ESCALATE ve ONAY_DUSTU kontrolu
onay_zinciri_dogrula

# 3. Gecici agacta guncel main + teslim birlesimi
GECICI_YOL="$KOK/.kapi/ent-${IS_ID}-${TESLIM_SHA:0:12}"
git -C "$KOK" worktree remove --force "$GECICI_YOL" >/dev/null 2>&1 || true
git -C "$KOK" worktree prune
[ ! -e "$GECICI_YOL" ] || hata_ent "gecici yol dolu: $GECICI_YOL"
git -C "$KOK" worktree add --detach "$GECICI_YOL" "$MAIN_BASLANGIC" >> "$KOK/$KANIT" 2>&1 || hata_ent "worktree add basarisiz"
GECICI="$GECICI_YOL"
( cd "$GECICI" && git merge --no-ff --no-edit -m "MERGE: $IS_ID ($SOZ_V) [SHA: $TESLIM_SHA]" "$TESLIM_SHA" ) >> "$KOK/$KANIT" 2>&1 \
  || ret "CAKISMA" "Guncel main ile birlesim cakismasi"

# 3b. Aktif modul listesi ve bagimlilik butunlugu (K-054 & K-059)
AKTIF_DOSYA="aktif-moduller.txt"
ONCEKI_AKTIF="$(tr '\n' ' ' < "$GECICI/$AKTIF_DOSYA" 2>/dev/null || true)"
# Yaprak dala baglanirken aktif liste degismez (modul, dal govdeye baglaninca aktiflesir); yaprak icin
# modulun test dosyasi birlesik testlere ayrica eklenir (K-068).
if [ "$SOZ_KIPI" = 0 ] && [ -z "$YAPRAK" ]; then
  ( cd "$GECICI" && touch "$AKTIF_DOSYA" \
    && { grep -qx "$MODUL" "$AKTIF_DOSYA" || echo "$MODUL" >> "$AKTIF_DOSYA"; } \
    && LC_ALL=C sort -u -o "$AKTIF_DOSYA" "$AKTIF_DOSYA" \
    && git add "$AKTIF_DOSYA" && git commit -q --amend --no-edit ) >> "$KOK/$KANIT" 2>&1 \
    || hata_ent "aktif modul listesi guncellenemedi"
fi

AKTIF_MAN="$MAN"
if [ "$SOZ_KIPI" = 1 ]; then
  AKTIF_MAN="$GECICI/manifest.json"
  [ -f "$AKTIF_MAN" ] || hata_ent "Birlesim manifesti okunamadi: $AKTIF_MAN"
fi
AKTIF_KONTROL="$(python3 - "$AKTIF_MAN" "$GECICI" "$AKTIF_DOSYA" "$SOZ_KIPI" "$PURE_DEPS_CSV" <<'PY'
import json, os, sys
mods = json.load(open(sys.argv[1])).get("modules", {})
gecici = sys.argv[2]
aktif_yol = os.path.join(gecici, sys.argv[3])
soz_kipi = sys.argv[4] == "1"
pure_deps = [d for d in sys.argv[5].split(",") if d]
ids = [l.strip() for l in open(aktif_yol)] if os.path.exists(aktif_yol) else []
ids = [i for i in ids if i]
aktif_set = set(ids)

if not soz_kipi:
    eksik_dep = [d for d in pure_deps if d not in aktif_set]
    if eksik_dep:
        print("ERR_DEP:" + ",".join(eksik_dep))
        sys.exit(0)

out = []
for i in ids:
    if i not in mods:
        print("ERR_MOD:" + i)
        sys.exit(0)
    t = mods[i].get("test_file", "").strip()
    if not t:
        print("ERR_NOTEST:" + i)
        sys.exit(0)
    if not os.path.isfile(os.path.join(gecici, t)):
        print("ERR_MISSING_FILE:" + i + ":" + t)
        sys.exit(0)
    out.append(t)
print("OK:" + " ".join(out))
PY
)" || hata_ent "aktif modul listesi dogrulanamadi"

case "$AKTIF_KONTROL" in
  ERR_DEP:*) sira_bekle "Bagimlilik henuz aktif-moduller.txt icinde degil (once onu baglayin): ${AKTIF_KONTROL#ERR_DEP:}" ;;
  ERR_MOD:*) hata_ent "$AKTIF_DOSYA manifestte olmayan modul iceriyor: ${AKTIF_KONTROL#ERR_MOD:}" ;;
  ERR_NOTEST:*) hata_ent "Aktif modulun test_file alani bos: ${AKTIF_KONTROL#ERR_NOTEST:}" ;;
  ERR_MISSING_FILE:*) hata_ent "Aktif modulun test dosyasi agacta yok: ${AKTIF_KONTROL#ERR_MISSING_FILE:}" ;;
  OK:*) AKTIF_TESTLER="${AKTIF_KONTROL#OK:}"
    if [ -n "$YAPRAK" ] && [ "$SOZ_KIPI" = 0 ]; then
      Y_TEST="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("modules", {}).get(sys.argv[2], {}).get("test_file", ""))' "$MAN" "$MODUL")" \
        || hata_ent "yaprak modulunun test dosyasi okunamadi"
      [ -n "$Y_TEST" ] && [ -f "$GECICI/$Y_TEST" ] || hata_ent "yaprak modulunun test dosyasi agacta yok: ${Y_TEST:-tanimsiz}"
      case " $AKTIF_TESTLER " in *" $Y_TEST "*) ;; *) AKTIF_TESTLER="${AKTIF_TESTLER:+$AKTIF_TESTLER }$Y_TEST" ;; esac
      echo "Yaprak testi birlesik testlere eklendi: $Y_TEST" >> "$KOK/$KANIT"
    fi ;;
  *) hata_ent "Bilinmeyen aktif kontrol sonucu" ;;
esac

AKTIF_MODULLER="$(tr '\n' ' ' < "$GECICI/$AKTIF_DOSYA" 2>/dev/null || true)"
echo "Aktif moduller (onceki -> yeni): [${ONCEKI_AKTIF:-yok}] -> [${AKTIF_MODULLER:-yok}]" >> "$KOK/$KANIT"

# TEST_COMMIT ayri degiskende tutulur; TESLIM_SHA asla ezilmez
TEST_COMMIT="$(git -C "$GECICI" rev-parse HEAD)"
export KAYNAK_TESLIM_SHA="$TESLIM_SHA" BIRLESIM_SHA="$TEST_COMMIT" TABAN_SHA="$MAIN_BASLANGIC" AKTIF_TESTLER AKTIF_MODULLER

# 3c. Birlesik agacta ortam hazirlama (install)
if [ -n "$INSTALL_CMD" ]; then
  echo "--- install: $INSTALL_CMD" >> "$KOK/$KANIT"
  ( cd "$GECICI" && $ENV_TEMIZ bash -c "$INSTALL_CMD" ) >> "$KOK/$KANIT" 2>&1 || hata_ent "Birlesik agacta install (ortam hazirlama) hatasi"
  git -C "$GECICI" diff --quiet && git -C "$GECICI" diff --cached --quiet \
    || hata_ent "Birlesik agacta install izlenen dosyayi degistirdi; dosyaya dokunmayan komut kullanin (npm ci gibi)"
fi

TAMAMLANAN_ENT_KOMUTLAR=","
zorunlu_ent_mi() {
  [[ ",$REQ_INT," == *",$1,"* ]]
}

kos() {
  local ad="$1" komut="$2" ek="${3:-}"
  if [ -z "$komut" ]; then
    echo "--- $ad: NOT_RUN (tanimsiz)" >> "$KOK/$KANIT"
    if [ "$SOZ_KIPI" = 0 ] && zorunlu_ent_mi "$ad"; then
      hata_ent "Zorunlu birlesik kontrol manifestte tanimsiz: $ad"
    fi
    return 0
  fi
  echo "--- $ad: $komut $ek" >> "$KOK/$KANIT"
  local bas kod=0
  bas="$(wc -l < "$KOK/$KANIT" | tr -d ' ')"
  ( cd "$GECICI" && $ENV_TEMIZ bash -c "$komut $ek" ) >> "$KOK/$KANIT" 2>&1 || kod=$?
  if [ "$kod" -ne 0 ]; then
    if ortam_hatasi_mi "$bas"; then
      tabanda_tekrar_mi "$ad" "$komut" "$ek" \
        && hata_ent "Ortam hatasi (birlesik $ad): env_error_patterns birlesimde ve ana dalda eslesti"
      ret "RET" "Birlesik agacta $ad basarisiz (ortam deseni ana dalda tekrar etmedi; hata teslimden)"
    fi
    ret "RET" "Birlesik agacta $ad basarisiz"
  fi
  TAMAMLANAN_ENT_KOMUTLAR="${TAMAMLANAN_ENT_KOMUTLAR}${ad},"
}

if [ -n "$AKTIF_TESTLER" ]; then
  kos "unit_test" "$UNIT_CMD" "$AKTIF_TESTLER"
else
  echo "--- unit_test: N/A (aktif modul yok)" >> "$KOK/$KANIT"
  TAMAMLANAN_ENT_KOMUTLAR="${TAMAMLANAN_ENT_KOMUTLAR}unit_test,"
fi
if [ "${SEVIYE_ENT:-tam}" = "yaprak" ] && ! zorunlu_ent_mi "integration_test"; then
  echo "--- integration_test: NOT_RUN (yaprak seviyesi; tam kontrol dal entegrasyonunda)" >> "$KOK/$KANIT"
else
  kos "integration_test" "$BIRLESIK_CMD"
fi

# 3d. required_integration_commands listesinde olup henuz calismamis ek zorunlu kontrolleri yurut (K-057)
IFS=',' read -ra REQ_INT_ARR <<< "$REQ_INT"
for req_ad in "${REQ_INT_ARR[@]}"; do
  [ -n "$req_ad" ] || continue
  if [ "$SOZ_KIPI" = 1 ] && [ "$req_ad" = "unit_test" ]; then continue; fi
  # Sir taramasi asagidaki uc durumlu adimda yalniz bir kez calisir
  if [ "$req_ad" = "secret_scan" ]; then
    [ -n "$SEC_CMD" ] || [ "$SOZ_KIPI" = 1 ] || hata_ent "Zorunlu birlesik kontrol manifestte tanimsiz: secret_scan"
    continue
  fi
  if [[ "$TAMAMLANAN_ENT_KOMUTLAR" != *",${req_ad},"* ]]; then
    ek_komut="$(ent_cmd_oku "$req_ad")"
    kos "$req_ad" "$ek_komut"
  fi
  if [ "$SOZ_KIPI" = 0 ]; then
    [[ "$TAMAMLANAN_ENT_KOMUTLAR" == *",${req_ad},"* ]] || hata_ent "Zorunlu birlesik kontrol tamamlanmadi: $req_ad"
  fi
done

# Birlesik agacta sir taramasi
BIRLESIK_EKLENEN="$(git -C "$GECICI" -c core.quotepath=off diff -U0 "$MAIN_BASLANGIC" "$TEST_COMMIT" | grep -E '^\+' | grep -vE '^\+\+\+ ' || true)"
SIR_DESEN='-----BEGIN [A-Z ]*PRIVATE KEY-----|aws_secret_access_key[[:space:]]*[:=][[:space:]]*["'\'']?[A-Za-z0-9/+=]{40}|(api_key|apikey|secret|token)[[:space:]]*[:=][[:space:]]*["'\''][A-Za-z0-9_/+=-]{16,}'
SIR_SAYI="$(grep -cE -- "$SIR_DESEN" <<< "$BIRLESIK_EKLENEN" || true)"
if [ "${SIR_SAYI:-0}" -gt 0 ]; then
  ret "RET" "SUSPECT: birlesik farkta gizli bilgi deseni ($SIR_SAYI eslesme)"
fi

if [ -n "$SEC_CMD" ]; then
  set +e
  ( cd "$GECICI" && $ENV_TEMIZ TESLIM_SHA="$TEST_COMMIT" TABAN_SHA="$MAIN_BASLANGIC" bash -c "$SEC_CMD" ) >> "$KOK/$KANIT" 2>&1
  RC=$?
  set -e
  case "$RC" in
    0) echo "secret_scan: CLEAN" >> "$KOK/$KANIT" ;;
    1) ret "RET" "SUSPECT: birlesik agacta sir taramasi eslesme buldu" ;;
    *) hata_ent "SCAN_ERR: birlesik sir taramasi calismadi (kod $RC)" ;;
  esac
fi

# 3e. Testler sirasinda HEAD commit'i veya izlenen dosyalar degisti mi?
[ "$(git -C "$GECICI" rev-parse HEAD)" = "$TEST_COMMIT" ] \
  || ret "RET" "Birlesik testler sirasinda HEAD commit degisti (test komutu commit atti)"
if ! git -C "$GECICI" diff --quiet || ! git -C "$GECICI" diff --cached --quiet; then
  ret "RET" "Birlesik testler sirasinda izlenen dosyalar degisti"
fi

# 4. Atomik durum kilidi (.durum.lock) altinda son ONAY_DUSTU / ESCALATE / KIRMIZI kontrolu ve main ilerletme (K-058 & K-060)
kilit_al
onay_zinciri_dogrula

MAIN_YOL="$(git -C "$KOK" worktree list --porcelain | awk -v b="branch refs/heads/$ANA_DAL" '/^worktree /{w=substr($0,10)} $0==b{print w}')"
if [ -n "$MAIN_YOL" ]; then
  git -C "$MAIN_YOL" diff --quiet && git -C "$MAIN_YOL" diff --cached --quiet \
    || ret "RET" "main checkout'u kirli ($MAIN_YOL); baglama yapilmadi"
  [ "$(git -C "$KOK" rev-parse "refs/heads/$ANA_DAL")" = "$MAIN_BASLANGIC" ] || ret "RET" "Test sirasinda $ANA_DAL ilerledi; yeniden calistirin"
  git -C "$MAIN_YOL" merge --ff-only "$TEST_COMMIT" >> "$KOK/$KANIT" 2>&1 || ret "RET" "main ileri sarilamadi"
else
  git -C "$KOK" update-ref -m "entegrasyon $IS_ID" "refs/heads/$ANA_DAL" "$TEST_COMMIT" "$MAIN_BASLANGIC" \
    || ret "RET" "Test sirasinda $ANA_DAL ilerledi; yeniden calistirin"
fi

YENI_MAIN="$(git -C "$KOK" rev-parse "refs/heads/$ANA_DAL")"
[ "$YENI_MAIN" = "$TEST_COMMIT" ] || hata_ent "$ANA_DAL beklenen commit'te degil"
echo "SONUC: BAGLANDI kaynak_teslim=$TESLIM_SHA ${ANA_DAL}=$YENI_MAIN" >> "$KOK/$KANIT"
satir_yaz_kilitsiz "BAGLANDI" "Yeni $ANA_DAL: $YENI_MAIN"
kilit_birak
echo "BAGLANDI: $IS_ID (Teslim: $TESLIM_SHA) -> $YENI_MAIN"
