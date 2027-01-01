#!/usr/bin/env bash
# video.sh: TenetBrain video profili ek kapisi: kontrol listesi (sure, cozunurluk, ses, altyazi, render hatasiz)
# Kullanim: video.sh [proje_koku]   (varsayilan: bulunulan klasor). Cikis: 0 GECTI, 1 KALDI, 2 ortam, 3 REDDEDILDI
set -u
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
PY=/usr/bin/python3; [ -x "$PY" ] || PY=python3
exec "$PY" "$D/profil_denetim.py" video "${1:-.}"
