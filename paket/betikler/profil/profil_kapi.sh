#!/usr/bin/env bash
# profil_kapi.sh: manifest.json "profil" alanina gore ek kapiyi kosar (TenetBrain 6.1).
# yazilim (varsayilan) icin ek kapi yoktur: kapi.sh ve entegrasyon.sh yeterlidir, cikis 0.
# Kullanim: profil_kapi.sh [proje_koku]. Cikis: ek betigin cikisi (0 GECTI, 1 KALDI, 2 ortam, 3 REDDEDILDI)
set -u
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
K="$(cd "${1:-.}" 2>/dev/null && pwd -P)" || { echo "HATA: klasor yok: ${1:-.}" >&2; exit 2; }
PY=/usr/bin/python3; [ -x "$PY" ] || PY=python3
# Gecerli manifestte profil alani yoksa yazilim; manifest yok, okunamaz ya da bozuksa HATA (cikis 2):
# yapilandirma hatasi ek kapiyi sessizce atlatmasin.
P="$("$PY" -c 'import json,sys
try: m = json.load(open(sys.argv[1]))
except Exception: print("HATA"); sys.exit(0)
print((m.get("profil") if isinstance(m, dict) else "HATA") or "yazilim")' "$K/manifest.json")"
case "$P" in
  HATA) echo "HATA: manifest.json yok, okunamadi ya da bozuk: $K/manifest.json" >&2; exit 2 ;;
  yazilim) echo "PROFIL_KAPI: GECTI yazilim (ek kapi yok; kapi.sh ve entegrasyon.sh yeterli)"; exit 0 ;;
  oyun|video|icerik) exec bash "$D/$P.sh" "$K" ;;
  *) echo "HATA: bilinmeyen profil: $P (yazilim|oyun|video|icerik)" >&2; exit 2 ;;
esac
