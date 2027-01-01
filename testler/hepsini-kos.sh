#!/bin/bash
# TenetBrain sinama paketinin tamami. Calistir: bash ~/TenetBrain/testler/hepsini-kos.sh
# Dusen sinama hata kuyruguna yazilir (tenetbrain.py hata ... --arac test). Son satir: TOPLAM x/y
KOK="$(cd "$(dirname "$0")/.." && pwd)"
[ -n "$KOK" ] || exit 1
PY=/usr/bin/python3
TOPLAM_GECEN=0
TOPLAM_HEPSI=0
CIKIS=0

kos() {
  ad="$1"; dosya="$2"
  cikti="$("$PY" "$KOK/$dosya" 2>&1)"
  kod=$?
  sonuc="$(printf '%s\n' "$cikti" | grep '^SONUC' | tail -1)"
  gecen="$(printf '%s' "$sonuc" | awk '{print $2}')"
  hepsi="$(printf '%s' "$sonuc" | awk '{print $4}')"
  if [ -z "$gecen" ] || [ -z "$hepsi" ]; then
    gecen=0; hepsi=1
    "$PY" "$KOK/araclar/tenetbrain.py" hata "$ad sinama dosyasi sonuc vermedi" --arac test --kaynak test --kanit "$KOK/$dosya" >/dev/null 2>&1
  fi
  printf '%s\n' "$cikti" | grep -E '^(DUSTU|HATA) ' | while IFS= read -r satir; do
    sinama="$(printf '%s' "$satir" | cut -d' ' -f2 | tr -d ':')"
    "$PY" "$KOK/araclar/tenetbrain.py" hata "$ad/$sinama dustu" --arac test --kaynak test --kanit "$KOK/$dosya" >/dev/null 2>&1
    echo "$ad: $satir"
  done
  [ "$kod" -eq 0 ] || CIKIS=1
  echo "$ad: $gecen/$hepsi"
  TOPLAM_GECEN=$((TOPLAM_GECEN + gecen))
  TOPLAM_HEPSI=$((TOPLAM_HEPSI + hepsi))
}

kos kanca testler/kanca/test_kancalar.py
kos tenetbrain testler/tenetbrain/test_tenetbrain.py
kos dreaming testler/dreaming/test_on_ozet.py
kos sureklilik testler/sureklilik/test_sureklilik.py
kos ara testler/ara/test_ara.py
kos tutum testler/tutum/test_tutum.py
kos yakala testler/yakala/test_yakala.py
kos panel testler/panel/test_panel.py
kos gorev testler/gorev/test_gorev.py
kos guvenlik testler/guvenlik/test_guvenlik.py
echo "TOPLAM $TOPLAM_GECEN/$TOPLAM_HEPSI"
exit $CIKIS
