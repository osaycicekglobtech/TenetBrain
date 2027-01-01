#!/usr/bin/env bash
# durum_yaz.sh v3.8: rollerin durum.tsv'ye kilitli ve dogrulanmis yazmasi (K-059)
# Kullanim: ./durum_yaz.sh <ROL> <IS_ID> <DURUM> <TESLIM_SHA|-> <SOZLESME_V|-> [TUR|-] [KANIT_YOLU|-] [NOT]
#   ROL: TALIMAT | ISCI | DENETIM   (KAPI ve ENTEGRASYON satirlarini yalniz kendi betikleri yazar)
#   IS_ID: SOZ-* ya da ana dal manifestindeki <MODUL>[.<YAPRAK>] biciminde bilinen bir kimlik
#   SOZLESME_V: ISCI/DENETIM icin SOZ-* kimliginde "-"; digerlerinde ayni IS_ID ve SHA'nin
#     son KAPI satirindaki surum, KAPI satiri yoksa manifestteki contract_version
#   TALIMAT yeni surum yazabilir; DENETIM karari UYGUN|RET|ATLANDI|ESCALATE olmalidir
# Ortam: DURUM_KILIT_SN = kilit bekleme suresi, saniye (varsayilan 30)
# Cikis: 0 yazildi, 2 reddedildi (gecersiz rol, durum, SHA, kanit ya da kilit alinamadi)
set -euo pipefail

ROL="${1:-}"; IS_ID="${2:-}"; DURUM_KODU="${3:-}"; SHA="${4:-}"; SOZ_V="${5:-}"
TUR="${6:--}"; KANIT="${7:--}"; NOTM="${8:--}"
red() { echo "RED: $1" >&2; exit 2; }
[ -n "$ROL" ] && [ -n "$IS_ID" ] && [ -n "$DURUM_KODU" ] && [ -n "$SHA" ] && [ -n "$SOZ_V" ] \
  || red "Kullanim: durum_yaz.sh <ROL> <IS_ID> <DURUM> <TESLIM_SHA|-> <SOZLESME_V|-> [TUR] [KANIT] [NOT]"

ORTAK="$(git rev-parse --path-format=absolute --git-common-dir)"
KOK="$(dirname "$ORTAK")"
[ -d "$KOK/.git" ] || red "ana depo koku bulunamadi"
DURUM="$KOK/durum.tsv"
LOCKDIR="$KOK/.durum.lock"
touch "$DURUM"

case "$ROL:$DURUM_KODU" in
  TALIMAT:GOREV|TALIMAT:ONAY_DUSTU) ;;
  ISCI:BITTI|ISCI:BLOCK|ISCI:BLOCK_TEST) ;;
  DENETIM:UYGUN|DENETIM:RET|DENETIM:ATLANDI|DENETIM:ESCALATE) ;;
  *) red "$ROL rolu $DURUM_KODU durumunu yazamaz (denetim karari UYGUN|RET|ATLANDI|ESCALATE)" ;;
esac

for v in "$ROL" "$IS_ID" "$DURUM_KODU" "$SHA" "$SOZ_V" "$TUR" "$KANIT" "$NOTM"; do
  case "$v" in *$'\t'*|*$'\n'*) red "Alanda sekme ya da satir sonu var" ;; esac
done

MANIFEST_SOZ_V=""
case "$IS_ID" in
  SOZ-*) ;;
  *)
    MODUL="${IS_ID%%.*}"
    ANA_DAL="${KAPI_ANA_DAL:-main}"
    modul_var() { git -C "$KOK" show "$1:manifest.json" 2>/dev/null | python3 -c 'import json, sys
sys.exit(0 if sys.argv[1] in json.load(sys.stdin).get("modules", {}) else 1)' "$MODUL" 2>/dev/null; }
    # Ortam verilmemis ve modul ana dalda yoksa: modulu tasiyan TEK acik agac dali kullanilir
    if [ -z "${KAPI_ANA_DAL:-}" ] && ! modul_var "$ANA_DAL"; then
      ADAY=""; SAYI=0
      for d in $(git -C "$KOK" for-each-ref --format='%(refname:short)' refs/heads/agac/); do
        if modul_var "$d"; then ADAY="$d"; SAYI=$((SAYI + 1)); fi
      done
      [ "$SAYI" -le 1 ] || red "$MODUL birden cok agacta var; KAPI_ANA_DAL=agac/<ANA> ile yazin"
      [ "$SAYI" = 0 ] || ANA_DAL="$ADAY"
    fi
    MANIFEST_JSON="$(git -C "$KOK" show "${ANA_DAL}:manifest.json" 2>/dev/null)" || red "manifest okunamadi"
    MANIFEST_SOZ_V="$(printf '%s\n' "$MANIFEST_JSON" | python3 -c 'import json, sys
try:
    m = json.load(sys.stdin)
    mod = m.get("modules", {})[sys.argv[1]]
    v = mod.get("contract_version", "")
    if not isinstance(v, str):
        sys.exit(2)
    print(v)
except Exception:
    sys.exit(2)' "$MODUL")" \
      || red "Bilinmeyen IS_ID: $IS_ID (manifest modul adi ya da SOZ-*; dal adi degil)"
    ;;
esac

if [ "$SHA" = "-" ]; then
  case "$DURUM_KODU" in GOREV|ONAY_DUSTU) ;; *) red "$DURUM_KODU icin tam teslim SHA'si zorunlu" ;; esac
else
  [[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || red "TESLIM_SHA 40 karakterlik tam SHA olmali"
  git -C "$KOK" cat-file -e "${SHA}^{commit}" 2>/dev/null || red "TESLIM_SHA depoda yok: $SHA"
fi

case "$ROL" in
  ISCI|DENETIM)
    case "$IS_ID" in
      SOZ-*) BEKLENEN_SOZ_V="-" ;;
      *)
        BEKLENEN_SOZ_V="$(awk -F'\t' -v id="$IS_ID" -v sha="$SHA" \
          '$2=="KAPI" && $3==id && $5==sha {v=$7} END {if (v != "") print v}' "$DURUM")"
        [ -n "$BEKLENEN_SOZ_V" ] || BEKLENEN_SOZ_V="$MANIFEST_SOZ_V"
        ;;
    esac
    [ "$SOZ_V" = "$BEKLENEN_SOZ_V" ] \
      || red "SOZLESME_V uyusmuyor: verilen=$SOZ_V beklenen=$BEKLENEN_SOZ_V (kapi satiri/manifest)"
    ;;
esac

KH="-"
if [ "$KANIT" != "-" ]; then
  [ -f "$KOK/$KANIT" ] || red "Kanit dosyasi yok: $KANIT"
  KH="$(shasum -a 256 "$KOK/$KANIT" | awk '{print $1}')"
fi
case "$DURUM_KODU" in
  UYGUN|RET)
    [ "$KANIT" != "-" ] || red "$DURUM_KODU icin kanit karti zorunlu"
    grep -qx "Teslim_SHA: $SHA" "$KOK/$KANIT" || red "Kanit kartinda 'Teslim_SHA: $SHA' satiri yok"
    grep -qx "KARAR: $DURUM_KODU" "$KOK/$KANIT" || red "Kanit kartinda 'KARAR: $DURUM_KODU' satiri yok"
    ;;
esac

BEKLE_SN="${DURUM_KILIT_SN:-30}"
i=0
until mkdir "$LOCKDIR" 2>/dev/null; do
  i=$((i + 1)); [ "$i" -lt $((BEKLE_SN * 10)) ] || red "durum kilidi ${BEKLE_SN} sn alinamadi ($LOCKDIR)"
  sleep 0.1
done
trap 'rmdir "$LOCKDIR" 2>/dev/null || true' EXIT
printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
  "$(date '+%Y-%m-%d %H:%M:%S')" "$ROL" "$IS_ID" "$DURUM_KODU" "$SHA" "-" "$SOZ_V" "$TUR" "$KANIT" "$KH" "$NOTM" >> "$DURUM"
echo "YAZILDI: $ROL $IS_ID $DURUM_KODU"
