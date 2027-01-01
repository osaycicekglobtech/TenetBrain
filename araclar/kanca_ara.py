#!/usr/bin/python3
"""TenetBrain kural hatirlatma kancasi (Claude UserPromptSubmit, F4).

Girdi: stdin JSON (prompt, session_id, cwd). Kullanici istegini sorgu yapar,
ara(sorgu, oturum=session_id, tavan=1200); sonuc varsa hookSpecificOutput.additionalContext olarak verir.
Hukuk yolundaki (cwd) oturumda ve hukuk izli istekte sessiz. Hicbir kosulda hata ile cikmaz.
"""
import json
import os
import sys

TAVAN = 1200
SORGU_SINIR = 2000   # cok uzun isteklerde yalniz basi sorgu olur (hiz)


def main():
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from tenetbrain_ortak import cikis_suz, hukuk_mu
        from ara import ara
    except Exception:
        return 0
    try:
        ham = sys.stdin.read()
        veri = json.loads(ham) if ham.strip() else {}
        if not isinstance(veri, dict):
            return 0
        cwd = str(veri.get("cwd") or "")
        if cwd and hukuk_mu(cwd):
            return 0
        sorgu = str(veri.get("prompt") or "")[:SORGU_SINIR]
        if len(sorgu.strip()) < 3:
            return 0
        oturum = veri.get("session_id") or None
        sonuc = ara(sorgu, oturum=oturum, tavan=TAVAN, arac="claude")
        # F6 son kapi: kural bloklari icin belge duzeyi (klasorun yalin anilmasi serbest)
        sonuc = cikis_suz(sonuc, {"arac": "claude", "hukuk": "belge"}) if sonuc else ""
        if not sonuc:
            return 0
        cikti = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                        "additionalContext": "TenetBrain kural hatırlatması:\n" + sonuc}}
        sys.stdout.write(json.dumps(cikti, ensure_ascii=False))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        pass
    sys.exit(0)
