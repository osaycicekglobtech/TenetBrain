#!/usr/bin/env bash
# oyun.sh: TenetBrain oyun profili ek kapisi: varlik denetimi (eksik, bos, bozuk, boyut); yazilim kapisina EK olarak kosar
# Kullanim: oyun.sh [proje_koku]   (varsayilan: bulunulan klasor). Cikis: 0 GECTI, 1 KALDI, 2 ortam, 3 REDDEDILDI
set -u
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
PY=/usr/bin/python3; [ -x "$PY" ] || PY=python3
exec "$PY" "$D/profil_denetim.py" oyun "${1:-.}"
