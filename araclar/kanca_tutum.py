#!/usr/bin/python3
"""TenetBrain Tutum kancasi (Claude, F5).

PreToolUse:
  Read   -> limit ve offset verilmemis ve dosya okuma_siniri_bayt'tan (varsayilan 256 KB) buyukse ret (T3).
            Gorsel, PDF (pages ile okunur), SVG ve ipynb muaf.
  Agent / mcp__ccd_session__start_session (Opus ya da model verilmemis)
         -> projenin bugunku token kullanimi butceyi asmissa: butce.kip 'uyari' (varsayilan) uyari metni,
            'ret' ise ret (T9). TALIMAT oturumu ve hukuk muaf. Canlida bu yol settings.json'da bagli degil;
            ayni denetim tenetbrain-denetim.py ve alt-ajan-denetim.py'de. Yalniz yedekler/sayac onbellegini okur;
            onbellek yoksa ya da 10 dk'dan eskiyse gecer.
Stop:
  sayac onbellegi 10 dk'dan eskiyse 'sayac.py gun --sessiz' ayrik surecte baslar (kanca beklemez).
Girdi stdin JSON. Hicbir kosulda hata ile cikmaz; sure 1 sn altinda.
"""
import json
import os
import sys

BURADA = os.path.dirname(os.path.abspath(__file__))
OKUMA_SINIRI = 262144
MUAF_UZANTI = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff", ".tif", ".heic", ".pdf", ".svg", ".ipynb")
BUTCE_ARACLARI = ("Agent", "Task", "mcp__ccd_session__start_session")


def reddet(sebep):
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "tenetbrain-tutum kancası: " + sebep,
    }}, ensure_ascii=False))


def okuma_siniri():
    try:
        import sayac
        t = (sayac.ayar_oku().get("tutum") or {}).get("okuma_siniri_bayt")
        if isinstance(t, int) and t > 0:
            return t
    except Exception:
        pass
    return OKUMA_SINIRI


def read_denetle(girdi):
    if not isinstance(girdi, dict):
        return None
    if girdi.get("limit") not in (None, "", 0) or girdi.get("offset") not in (None, "", 0):
        return None   # offset tek basina da yeter: Read offset'ten sonra sinirli satir okur (denetim k1)
    yol = str(girdi.get("file_path") or "")
    if not yol or yol.lower().endswith(MUAF_UZANTI) or girdi.get("pages"):
        return None
    try:
        boyut = os.path.getsize(yol)
    except OSError:
        return None
    sinir = okuma_siniri()
    if boyut > sinir:
        return ("dosya %d KB, sınır %d KB: limitsiz büyük okuma yapılmaz; offset/limit ya da grep kullan."
                % (boyut // 1024, sinir // 1024))
    return None


def opus_mu(girdi):
    model = str((girdi or {}).get("model") or "").lower()
    return model == "" or "opus" in model


def main():
    ham = sys.stdin.read()
    veri = json.loads(ham) if ham.strip() else {}
    if not isinstance(veri, dict):
        return
    olay = veri.get("hook_event_name") or ""
    if BURADA not in sys.path:
        sys.path.insert(0, BURADA)
    if olay == "Stop":
        import sayac
        sayac.tazele_arka_plan()
        return
    if olay != "PreToolUse":
        return
    arac = veri.get("tool_name") or ""
    girdi = veri.get("tool_input") or {}
    if arac == "Read":
        sebep = read_denetle(girdi)
        if sebep:
            reddet(sebep)
        return
    if arac.endswith("start_session") and girdi.get("initiation") in ("offer", "own_initiative"):
        return  # teklif karti oturum baslatmaz; butce denetimi yok (codex_incele F5)
    if arac in BUTCE_ARACLARI and opus_mu(girdi):
        import sayac
        sonuc = sayac.butce_denetle(veri.get("cwd") or os.getcwd(), oturum=veri.get("session_id"))
        if isinstance(sonuc, dict) and sonuc.get("ileti"):
            if sonuc.get("kip") == "ret":
                reddet(sonuc["ileti"])
            else:
                sys.stdout.write(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "PreToolUse", "additionalContext": sonuc["ileti"]}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        pass
    sys.exit(0)
