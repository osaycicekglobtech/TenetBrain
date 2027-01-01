#!/usr/bin/python3
"""TenetBrain acilis kancasi (Codex ve Antigravity/agy SessionStart).

Kullanim (hooks.json icinden): /usr/bin/python3 kanca_acilis.py codex|agy
Girdi: stdin JSON (Codex: cwd; agy: cwd ya da workspacePaths).
Calisilan klasorde ya da en cok 6 ust klasorunde (ev dizininde durur) .tenetbrain/DURUM.md varsa
ilk 3000 karakterini sirlari maskeleyerek baglama verir. Hukuk izinde hicbir sey vermez.
Hicbir kosulda hata ile cikmaz; agy icin cikti her zaman gecerli JSON'dur.
Sinama icin: TENETBRAIN_EV (ev dizini siniri; HOME degistirilmez).
"""
import json
import os
import sys

SINIR = 3000          # DURUM.md tavani (TENETBRAIN.md); sondaki 'Kalan' bolumu dusmesin
OKUMA_SINIR = 65536   # suzgec butun dosyayi gorur (on bilgi, gizli madde); baglama ilk SINIR karakter gider
UST_ADIM = 6


def bos_cikti(arac):
    return "{}" if arac == "agy" else ""


def durum_bul(cwd, hukuk_mu):
    if not cwd or hukuk_mu(cwd):
        return None
    ev = os.path.realpath(os.environ.get("TENETBRAIN_EV") or os.path.expanduser("~"))
    d = os.path.realpath(cwd)
    for _ in range(UST_ADIM + 1):  # calisilan klasor + 6 ust klasor
        if hukuk_mu(d):
            return None
        aday = os.path.join(d, ".tenetbrain", "DURUM.md")
        if os.path.isfile(aday):
            return aday
        ust = os.path.dirname(d)
        if ust == d or d == ev:
            return None
        d = ust
    return None


def main():
    arac = sys.argv[1] if len(sys.argv) > 1 else "codex"
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from tenetbrain_ortak import cikis_suz, hukuk_mu
    except Exception:
        sys.stdout.write(bos_cikti(arac))  # suzgec yoksa hicbir sey verme
        return 0
    try:
        ham = sys.stdin.read()
        veri = json.loads(ham) if ham.strip() else {}
        if not isinstance(veri, dict):
            veri = {}
    except Exception:
        veri = {}
    try:
        cwd = veri.get("cwd") or ""
        if not cwd:
            wp = veri.get("workspacePaths") or []
            cwd = wp[0] if isinstance(wp, list) and wp else os.getcwd()
        yol = durum_bul(str(cwd), hukuk_mu)
        if not yol:
            sys.stdout.write(bos_cikti(arac))
            return 0
        with open(yol, "r", encoding="utf-8", errors="replace") as f:
            metin = f.read(OKUMA_SINIR)
        # F6 tek kapi: gizlilik etiketi (arac adina gore), gizli madde, hukuk izi ve icerigi, sir
        temiz = cikis_suz(metin, {"arac": arac})
        if not temiz:
            sys.stdout.write(bos_cikti(arac))
            return 0
        icerik = "TenetBrain proje durumu (%s, ilk %d karakter):\n%s" % (yol, SINIR, temiz[:SINIR])
        if arac == "agy":
            cikti = {"injectSteps": [{"systemMessage": {"systemMessage": icerik}}]}
        else:
            cikti = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": icerik}}
        sys.stdout.write(json.dumps(cikti, ensure_ascii=False))
    except Exception:
        sys.stdout.write(bos_cikti(arac))
    return 0


if __name__ == "__main__":
    sys.exit(main())
