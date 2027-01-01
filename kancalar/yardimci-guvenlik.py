#!/usr/bin/python3
# PreToolUse kancasi (kullanici karari 22.11.2026, ev dizini silinme olayi):
# Yardimcilara (Codex, Gemini) giden istemi denetler.
#  1. Istemde HOME atamasi ya da ev dizinini hedefleyen silme komutu varsa reddeder.
#  2. Yazma izinli iste istemin guvenlik maddesini tasimasini sart kosar
#     (yardimci kabuk komutu kosmaz; olcum, dogrulama, temizlik ve commit Claude oturumunda yapilir).
# Olay: Cursor `HOME=$(mktemp -d) export ... HOME ...` ardindan `rm -rf "$HOME"` kostu; zsh'te one yazilan
# atama satir bitince geri dondugu icin gercek ev dizini silindi.
# Beklenmeyen her durumda sessizce gecer; kanca hicbir zaman isi kilitlememeli.
import json
import re
import sys

MADDE = (
    "GUVENLIK: Kabuk komutu kosma (test, dogrulama, temizlik, git dahil); HOME ve diger ortam "
    "degiskenlerini degistirme; hicbir sey silme; yalniz verilen calisma agacindaki dosyalari duzenle. "
    "Olcumu ve commit'i ben yapacagim."
)
ISARETLER = ("kabuk komutu kosma", "kabuk komutu koşma")
HOME_ATAMA = re.compile(r"(^|[^A-Za-z0-9_])HOME\s*=")
EV_SILME = re.compile(
    r"\brm\s+(?:-[A-Za-z]+\s+)*(?:--\s+)?[\"']?(?:\$HOME|\$\{HOME\}|~|/Users/[A-Za-z0-9._-]+)[\"']?/?(?:\*|\.\*)?[\"']?(?=\s|;|&|\||\)|`|$)"
)


def reddet(sebep):
    try:
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from tenetbrain_ortak import kuyruga_yaz
        kuyruga_yaz("yardimci-guvenlik", sebep)
    except Exception:
        pass
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "yardimci-guvenlik kancasi: " + sebep,
    }}, ensure_ascii=False))
    sys.exit(0)


def main():
    try:
        veri = json.load(sys.stdin)
    except Exception:
        return
    arac = veri.get("tool_name") or ""
    if not arac.startswith("mcp__yardimcilar__"):
        return
    g = veri.get("tool_input") or {}
    istem = g.get("prompt") or ""
    if not isinstance(istem, str):
        return
    if HOME_ATAMA.search(istem):
        reddet(
            "istemde HOME atamasi var. HOME hicbir komutta, testte ya da istemde yeniden atanmaz "
            "(22.11.2026: ev dizini bu yuzden silindi). Yalitim gerekiyorsa urun kodu yolu acik bir "
            "degiskenden okusun; istemi HOME gecmeyecek bicimde yeniden yaz."
        )
    if EV_SILME.search(istem):
        reddet("istemde ev dizinini hedefleyen silme komutu var; cikar.")
    if g.get("yazma"):
        kucuk = istem.lower()
        if not any(i in kucuk for i in ISARETLER):
            reddet(
                "yazma izinli yardimci isinde guvenlik maddesi zorunlu. Istemin sonuna su satiri AYNEN ekle ve "
                "dogrulama/test/commit adimlarini kendin yap: \"" + MADDE + "\""
            )


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        pass
