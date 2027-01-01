#!/usr/bin/env bash
# is_agaci.sh v3.8: agac (ana is) / dal (is) / yaprak (adim) duzeni (K-067, K-068).
#   Agac  = ana is: ana daldan acilan govde dali agac/<ANA>, klasor <kok>-agaclar/<ANA>/govde.
#           Isler govdeye baglanir (kapi ve entegrasyon KAPI_ANA_DAL=agac/<ANA> ile).
#   Dal   = is: govdeden acilan dal/<ANA>/<IS>, klasor <kok>-agaclar/<ANA>/<IS>. Sozlesme dilimi (SOZ-..) de bir daldir.
#   Yaprak= dalin icindeki adim: dalin ucundan acilan alt dal yaprak/<ANA>/<IS>/<Y>, klasor <kok>-agaclar/<ANA>/<IS>.<Y>,
#           kendi sohbeti. Kimligi <IS>.<Y>; kapidan, dal denetiminden ve dal entegrasyonundan (KAPI_ANA_DAL=dal/<ANA>/<IS>) gecip dala baglanir.
# Kullanim:
#   ./is_agaci.sh agac ac <ANA>
#   ./is_agaci.sh dal ac <ANA> <IS>
#   ./is_agaci.sh yaprak ac <ANA> <IS> <Y>
#   ./is_agaci.sh yaprak kapat <ANA> <IS> <Y> [--zorla]  once <IS>.<Y> BAGLANDI olmali
#   ./is_agaci.sh denetim ac <ANA> <IS> <TESLIM_SHA>     ayrik, salt okuma: <kok>-agaclar/<ANA>/DENETIM-<IS>
#   ./is_agaci.sh dal kapat <ANA> <IS> [--zorla]         once BAGLANDI olmali, acik yaprak kalmamali; dal korunur
#   ./is_agaci.sh denetim kapat <ANA> <IS>
#   ./is_agaci.sh agac bitir <ANA> --onay                acik dal kalmamali; ana dal govdeye ileri sarilir (kullanici onayi)
#   ./is_agaci.sh liste
# Ortam: KAPI_ANA_DAL = projenin ana dali (varsayilan main); agac bu daldan acilir ve bitince buna baglanir.
# Cikis: 0 tamam (ac: son satir klasorun tam yolu), 2 hata
set -euo pipefail

hata() { echo "HATA: $1" >&2; exit 2; }
ORTAK="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || hata "git deposu degil"
KOK="$(dirname "$ORTAK")"
[ -d "$KOK/.git" ] || hata "ana depo koku bulunamadi"
[ -n "$KOK" ] && [ "$KOK" != "/" ] || hata "gecersiz kok"
AGACLAR="$(dirname "$KOK")/$(basename "$KOK")-agaclar"
ANA_DAL="${KAPI_ANA_DAL_PROJE:-main}"
DURUM="$KOK/durum.tsv"

kimlik() { # $1 deger, $2 ad
  [ -n "$1" ] || hata "$2 gerekli"
  case "$1" in *[!A-Za-z0-9_.-]*|.*|-*) hata "gecersiz $2: $1 (harf, rakam, _ . -)" ;; esac
}
dal_var() { git -C "$KOK" rev-parse --verify -q "refs/heads/$1" >/dev/null; }
agac_var() { dal_var "agac/$1" || hata "agac yok: agac/$1 (once: is_agaci.sh agac ac $1)"; }
wt_var() { git -C "$KOK" worktree list --porcelain | grep -qxF "worktree $1"; }

NESNE="${1:-}"; KIP="${2:-}"; ANA="${3:-}"; IS="${4:-}"
case "$NESNE:$KIP" in
  agac:ac)
    kimlik "$ANA" "ANA"
    dal_var "$ANA_DAL" || hata "proje ana dali yok: $ANA_DAL (KAPI_ANA_DAL_PROJE)"
    YOL="$AGACLAR/$ANA/govde"
    dal_var "agac/$ANA" && hata "agac zaten var: agac/$ANA"
    [ ! -e "$YOL" ] || hata "klasor dolu: $YOL"
    mkdir -p "$AGACLAR/$ANA"
    git -C "$KOK" worktree add -q -b "agac/$ANA" "$YOL" "refs/heads/$ANA_DAL" || hata "worktree add basarisiz"
    echo "Agac acildi: agac/$ANA (taban: $ANA_DAL @ $(git -C "$KOK" rev-parse --short "refs/heads/$ANA_DAL")); isleri KAPI_ANA_DAL=agac/$ANA ile baglayin"
    echo "$YOL"
    ;;
  dal:ac)
    kimlik "$ANA" "ANA"; kimlik "$IS" "IS"; agac_var "$ANA"
    case "$IS" in govde|DENETIM-*) hata "ayrilmis ad: $IS" ;; *.*) hata "is adinda nokta olmaz (nokta yaprak ayiracidir): $IS" ;; esac
    DAL="dal/$ANA/$IS"; YOL="$AGACLAR/$ANA/$IS"
    [ ! -e "$YOL" ] || hata "dal klasoru zaten var: $YOL (ayni is surerken ikinci klasor acilmaz)"
    if dal_var "$DAL"; then
      git -C "$KOK" worktree add -q "$YOL" "$DAL" || hata "worktree add basarisiz"
      echo "Var olan dal yeniden acildi: $DAL"
    else
      git -C "$KOK" worktree add -q -b "$DAL" "$YOL" "refs/heads/agac/$ANA" || hata "worktree add basarisiz"
      echo "Dal acildi: $DAL (govde @ $(git -C "$KOK" rev-parse --short "refs/heads/agac/$ANA"))"
    fi
    echo "$YOL"
    ;;
  denetim:ac)
    kimlik "$ANA" "ANA"; kimlik "$IS" "IS"; agac_var "$ANA"
    SHA_IN="${5:-}"; [ -n "$SHA_IN" ] || hata "denetim icin TESLIM_SHA gerekli"
    SHA="$(git -C "$KOK" rev-parse --verify "${SHA_IN}^{commit}" 2>/dev/null)" || hata "gecersiz SHA: $SHA_IN"
    YOL="$AGACLAR/$ANA/DENETIM-$IS"
    [ ! -e "$YOL" ] || hata "denetim klasoru zaten var: $YOL"
    git -C "$KOK" worktree add -q --detach "$YOL" "$SHA" || hata "worktree add basarisiz"
    echo "Denetim klasoru (salt okuma, ayrik): $SHA"
    echo "$YOL"
    ;;
  yaprak:ac)
    kimlik "$ANA" "ANA"; kimlik "$IS" "IS"; Y="${5:-}"; kimlik "$Y" "YAPRAK"; agac_var "$ANA"
    case "$IS$Y" in *.*) hata "is ve yaprak adinda nokta olmaz" ;; esac
    dal_var "dal/$ANA/$IS" || hata "dal yok: dal/$ANA/$IS (once: is_agaci.sh dal ac $ANA $IS)"
    YDAL="yaprak/$ANA/$IS/$Y"; YOL="$AGACLAR/$ANA/$IS.$Y"
    [ ! -e "$YOL" ] || hata "yaprak klasoru zaten var: $YOL"
    if dal_var "$YDAL"; then
      git -C "$KOK" worktree add -q "$YOL" "$YDAL" || hata "worktree add basarisiz"
      echo "Var olan yaprak yeniden acildi: $YDAL"
    else
      git -C "$KOK" worktree add -q -b "$YDAL" "$YOL" "refs/heads/dal/$ANA/$IS" || hata "worktree add basarisiz"
      echo "Yaprak acildi: $YDAL (dal @ $(git -C "$KOK" rev-parse --short "refs/heads/dal/$ANA/$IS")); kimlik $IS.$Y, KAPI_ANA_DAL=dal/$ANA/$IS"
    fi
    echo "$YOL"
    ;;
  yaprak:kapat)
    kimlik "$ANA" "ANA"; kimlik "$IS" "IS"; Y="${5:-}"; kimlik "$Y" "YAPRAK"
    ZORLA=0; for a in "${@:6}"; do case "$a" in --zorla) ZORLA=1 ;; *) hata "bilinmeyen secenek: $a" ;; esac; done
    YOL="$AGACLAR/$ANA/$IS.$Y"
    wt_var "$YOL" || hata "boyle bir yaprak klasoru yok: $YOL"
    if [ "$ZORLA" = 0 ]; then
      SON="$(awk -F'\t' -v id="$IS.$Y" '$3==id {s=$4} END {print s}' "$DURUM" 2>/dev/null || true)"
      [ "$SON" = "BAGLANDI" ] || hata "yaprak henuz dala BAGLANDI degil (son durum: ${SON:-yok}); gerekirse --zorla"
    fi
    [ -z "$(git -C "$YOL" status --porcelain 2>/dev/null)" ] || hata "klasorde commit'lenmemis degisiklik var: $YOL"
    git -C "$KOK" worktree remove "$YOL" || hata "worktree remove basarisiz"
    echo "Kapatildi: $YOL (yaprak dali korundu)"
    ;;
  dal:kapat|denetim:kapat)
    kimlik "$ANA" "ANA"; kimlik "$IS" "IS"
    ZORLA=0; for a in "${@:5}"; do case "$a" in --zorla) ZORLA=1 ;; *) hata "bilinmeyen secenek: $a" ;; esac; done
    if [ "$NESNE" = denetim ]; then YOL="$AGACLAR/$ANA/DENETIM-$IS"; else YOL="$AGACLAR/$ANA/$IS"; fi
    wt_var "$YOL" || hata "boyle bir klasor yok: $YOL"
    if [ "$NESNE" = dal ]; then
      ACIK_Y="$(git -C "$KOK" worktree list --porcelain | sed -n 's/^worktree //p' | awk -v a="$AGACLAR/$ANA/$IS." 'index($0,a)==1')"
      [ -z "$ACIK_Y" ] || hata "dalin acik yapraklari var: $(echo $ACIK_Y)"
    fi
    if [ "$NESNE" = dal ] && [ "$ZORLA" = 0 ]; then
      SON="$(awk -F'\t' -v id="$IS" '$3==id {s=$4} END {print s}' "$DURUM" 2>/dev/null || true)"
      [ "$SON" = "BAGLANDI" ] || hata "is henuz BAGLANDI degil (son durum: ${SON:-yok}); is bitmeden dal kapatilmaz (gerekirse --zorla)"
    fi
    [ -z "$(git -C "$YOL" status --porcelain 2>/dev/null)" ] || hata "klasorde commit'lenmemis degisiklik var: $YOL"
    git -C "$KOK" worktree remove "$YOL" || hata "worktree remove basarisiz"
    echo "Kapatildi: $YOL (dal korundu)"
    ;;
  agac:bitir)
    kimlik "$ANA" "ANA"; agac_var "$ANA"
    [ "${4:-}" = "--onay" ] || hata "agaci ana dala baglamak kullanici onayi ister: --onay"
    ACIK="$(git -C "$KOK" worktree list --porcelain | sed -n 's/^worktree //p' | awk -v a="$AGACLAR/$ANA/" 'index($0,a)==1 && $0 != a "govde"')"
    [ -z "$ACIK" ] || hata "acik dal ya da denetim klasoru var: $(echo $ACIK)"
    GOVDE="$AGACLAR/$ANA/govde"
    if wt_var "$GOVDE"; then [ -z "$(git -C "$GOVDE" status --porcelain)" ] || hata "govde klasoru kirli: $GOVDE"; fi
    G_SHA="$(git -C "$KOK" rev-parse "refs/heads/agac/$ANA")"; M_SHA="$(git -C "$KOK" rev-parse "refs/heads/$ANA_DAL")"
    git -C "$KOK" merge-base --is-ancestor "$M_SHA" "$G_SHA" || hata "$ANA_DAL govdenin atasi degil (ana dal ilerledi); once govdeyi $ANA_DAL ile guncelleyip testleri kosun"
    M_YOL="$(git -C "$KOK" worktree list --porcelain | awk -v d="refs/heads/$ANA_DAL" '/^worktree /{w=substr($0,10)} $0=="branch " d {print w}' | head -1)"
    if [ -n "$M_YOL" ]; then
      [ -z "$(git -C "$M_YOL" status --porcelain --untracked-files=no)" ] || hata "$ANA_DAL klasoru kirli: $M_YOL"
      git -C "$M_YOL" merge -q --ff-only "$G_SHA" || hata "ileri sarma basarisiz"
    else
      git -C "$KOK" update-ref "refs/heads/$ANA_DAL" "$G_SHA" "$M_SHA" || hata "ana dal guncellenemedi"
    fi
    if wt_var "$GOVDE"; then git -C "$KOK" worktree remove "$GOVDE" || hata "govde klasoru kaldirilamadi"; fi
    rmdir "$AGACLAR/$ANA" 2>/dev/null || true
    echo "Agac bitti: $ANA_DAL -> $(git -C "$KOK" rev-parse --short "refs/heads/$ANA_DAL") (agac/$ANA korundu)"
    ;;
  liste:*)
    git -C "$KOK" worktree list | awk -v a="$AGACLAR/" 'index($1, a) == 1 { sub(a, "", $1); print }'
    ;;
  *) hata "Kullanim: is_agaci.sh agac ac <ANA> | dal ac <ANA> <IS> | denetim ac <ANA> <IS> <SHA> | yaprak ac <ANA> <IS> <Y> | yaprak kapat <ANA> <IS> <Y> [--zorla] | dal kapat <ANA> <IS> [--zorla] | denetim kapat <ANA> <IS> | agac bitir <ANA> --onay | liste" ;;
esac
