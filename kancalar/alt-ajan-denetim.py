#!/usr/bin/python3
# PreToolUse/Agent kancasi (TenetBrain). Kaynak ~/TenetBrain/kancalar/; canli kopya ~/.claude/hooks (tenetbrain.py kanca kur).
# Model, efor, tip ve sayi siniri yok; model ve efor yazmak da zorunlu degil (kullanici karari 23.12.2026):
# yazilmazsa alt ajan aracin varsayilaniyla (ana sohbetin modeli ve eforu) acilir.
# Kalan tek is: token butcesi (uyari; ret yalniz ayarda kip 'ret' ise).
# Beklenmeyen her durumda sessizce gecer; kanca isi kilitlememeli.
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def reddet(sebep):
    try:
        from tenetbrain_ortak import kuyruga_yaz
        kuyruga_yaz("alt-ajan-denetim", sebep)
    except Exception:
        pass
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "alt-ajan-denetim kancasi: " + sebep,
    }}))
    sys.exit(0)


BUTCE_VERI = None  # F5: main butce denetimini isaretler; tum denetimler gectikten sonra bakilir


def butce_bak(veri):
    """F5 (T9, denetim O1): projenin bugunku token kullanimi butceyi astiysa: kip 'ret' -> reddet;
    kip 'uyari' (varsayilan) -> yalniz additionalContext uyarisi. TALIMAT oturumu ve hukuk muaf (sayac'ta).
    ~/TenetBrain/araclar/sayac.py yalniz yedekler/sayac onbellegini okur; her hata sessizce gecer."""
    try:
        yol = os.path.expanduser("~/TenetBrain/araclar")  # kod yeri sabit; veri koku sayac'ta TENETBRAIN_KOK
        if yol not in sys.path:
            sys.path.append(yol)  # sona: buradaki tenetbrain_ortak golgelenmesin
        import sayac
        sonuc = sayac.butce_denetle(veri.get("cwd") or os.getcwd(), oturum=veri.get("session_id"))
    except Exception:
        return
    if not isinstance(sonuc, dict) or not sonuc.get("ileti"):
        return
    if sonuc.get("kip") == "ret":
        reddet(sonuc["ileti"])
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "additionalContext": sonuc["ileti"]}}, ensure_ascii=False))

def main():
    try:
        veri = json.load(sys.stdin)
    except Exception:
        return
    if veri.get("tool_name") not in ("Agent", "Task"):
        return
    global BUTCE_VERI
    BUTCE_VERI = veri


if __name__ == "__main__":
    try:
        main()
        if BUTCE_VERI is not None:
            butce_bak(BUTCE_VERI)
    except SystemExit:
        raise
    except Exception:
        pass
