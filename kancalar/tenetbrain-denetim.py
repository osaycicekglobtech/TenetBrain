#!/usr/bin/python3
# PreToolUse kancasi: TenetBrain kurallarini teknik olarak uygular (eski adi cekirdek-denetim.py; 09.12.2026 TenetBrain gecisi).
#  1. TenetBrain kurulmamis yazilim projesinde (TENETBRAIN_PROJELER, varsayilan ~/Projects/<proje>) urun kodu dosyasina yazilmaz,
#     Codex'e yazma izinli is verilmez. Istisna: ~/.claude/hooks/tenetbrain-istisna.txt. tenetbrain-DURAKLAT dosyasi
#     varken bu zorlama kapali (zorunluluk F8 sonunda kullaniciya sorulur).
#  2. Model ve efor zorunlulugu yok (kullanici karari 23.12.2026): sohbet ve Codex cagrisinda yazilmazsa aracin
#     varsayilani gecerlidir. Yazilmis ama taninmayan ad (yazim hatasi) reddedilir ki is bosa gitmesin.
#  3. Baslikta model adi yazilmaz ("(Opus)", "Sonnet" yok). Role gore model zorlamasi 22.12.2026'da kalkti.
#  4. (Gece 2 proje siniri 12.12.2026'da kaldirildi; proje acip bekletmek serbest.)
# Beklenmeyen her durumda sessizce gecer; kanca hicbir zaman isi kilitlememeli.
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tenetbrain_ortak import model_adlari  # noqa: E402

# TENETBRAIN_* ortam degiskenleri yalniz sinama icindir (~/TenetBrain/testler/kanca).
PROJELER = os.environ.get("TENETBRAIN_PROJELER") or os.path.expanduser("~/Projects")
HOOKS = os.environ.get("TENETBRAIN_HOOKS") or os.path.expanduser("~/.claude/hooks")
ISTISNA = os.path.join(HOOKS, "tenetbrain-istisna.txt")
DURAKLAT = os.path.join(HOOKS, "tenetbrain-DURAKLAT")
KOD_UZANTI = {
    ".kt", ".kts", ".java", ".swift", ".m", ".mm", ".h", ".c", ".cc", ".cpp", ".hpp", ".rs", ".go",
    ".py", ".rb", ".php", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".dart",
    ".cs", ".scala", ".sql", ".gradle", ".html", ".css", ".scss", ".sh",
}
CLAUDE_EFORLAR = {"low", "medium", "high", "xhigh", "max"}
CODEX_MODELLER = {"gpt-6.1-sol", "gpt-6-luna", "gpt-6-astra"}
CODEX_EFORLAR = {"low", "medium", "high", "xhigh"}


# Codex model listesi Codex'in kendi kaydindan okunur (03.12.2026); kanca "acikca verildi mi, gercek mi" diye bakar.
def _dinamik_modeller():
    try:
        d = json.load(open(os.path.expanduser("~/.codex/models_cache.json"), encoding="utf-8"))
        CODEX_MODELLER.update(m.get("slug") for m in d.get("models", []) if m.get("slug"))
    except Exception:
        pass


_dinamik_modeller()


def claude_model_gecerli(m):
    import re
    return bool(re.fullmatch(r"claude-(fable|opus|sonnet|haiku)-\d+(-\d+)*(\[1m\])?", str(m or "")))


def reddet(sebep):
    try:
        from tenetbrain_ortak import kuyruga_yaz
        kuyruga_yaz("tenetbrain-denetim", sebep)
    except Exception:
        pass
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "tenetbrain-denetim kancasi: " + sebep,
    }}))
    sys.exit(0)


def istisnalar():
    try:
        with open(ISTISNA, encoding="utf-8") as f:
            return {s.strip() for s in f if s.strip() and not s.startswith("#")}
    except OSError:
        return None  # liste okunamazsa kural uygulanmaz (isi kilitleme)


def kurulu(yol):
    """Proje TenetBrain (ya da gecis surecinde eski cekirdek) ile kurulu mu."""
    if os.path.isdir(os.path.join(yol, ".tenetbrain")):
        return True
    return os.path.isfile(os.path.join(yol, "kapi.sh")) and os.path.isdir(os.path.join(yol, "super-cekirdek"))


def proje_koku(yol):
    try:
        gercek = os.path.realpath(os.path.expanduser(yol))
    except Exception:
        return None
    kok_gercek = os.path.realpath(PROJELER)
    if not gercek.startswith(kok_gercek + "/"):
        return None
    ad = gercek[len(kok_gercek) + 1:].split("/", 1)[0]
    if not ad:
        return None
    aday = ad  # <proje>-agaclar gibi kardes klasorler kurulu projeye aittir
    while "-" in aday:
        aday = aday.rsplit("-", 1)[0]
        if kurulu(os.path.join(kok_gercek, aday)):
            return aday, os.path.join(kok_gercek, aday)
    return ad, os.path.join(kok_gercek, ad)


def kurulum_denetle(yol, neden):
    if os.path.exists(DURAKLAT):
        return
    k = proje_koku(yol)
    if not k:
        return
    ad, kok = k
    ist = istisnalar()
    if ist is None or ad in ist or kurulu(kok):
        return
    reddet("'" + ad + "' projesinde TenetBrain kurulu degil (" + neden + "). Once tenetbrain becerisini calistir (Skill: tenetbrain; kullanicinin /tenetbrain yazmasi gerekmez); eski v3 kurulumuysa TALIMAT'a sor. Kurulmadan urun "
           "kodu yazilmaz, Codex'e yazma isi verilmez.")


def baslik_denetle(baslik):
    adlar = model_adlari(baslik)
    if adlar:
        reddet("Sohbet basliginda model adi yazilmaz (" + ", ".join(adlar).title() + "). "
               "Basligi rol sozcuguyle yaz (ornek '<PROJE> · DAL · <IS>'). Baslik: " + baslik)


def model_efor_denetle(model, efor):
    """Yalniz verilmis degerin yazimina bakar; bos birakmak serbesttir."""
    if model and not claude_model_gecerli(model):
        reddet("Taninmayan model adi: " + str(model) + " (ornek claude-opus-5-5). Bos birakilabilir.")
    if efor and efor not in CLAUDE_EFORLAR:
        reddet("Taninmayan efor: " + str(efor) + " (" + "/".join(sorted(CLAUDE_EFORLAR)) + "). Bos birakilabilir.")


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
    arac = veri.get("tool_name") or ""
    g = veri.get("tool_input") or {}

    if arac in ("Write", "Edit", "NotebookEdit", "MultiEdit"):
        yol = g.get("file_path") or g.get("notebook_path") or ""
        if os.path.splitext(yol)[1].lower() in KOD_UZANTI:
            kurulum_denetle(yol, "kod dosyasi: " + os.path.basename(yol))
        return

    if arac.startswith("mcp__yardimcilar__codex_"):
        model, efor = g.get("model"), g.get("efor")
        if (model and model not in CODEX_MODELLER) or (efor and efor not in CODEX_EFORLAR):
            reddet("Taninmayan Codex modeli ya da eforu: model=" + str(model) + " efor=" + str(efor) + ". Gecerli model "
                   + "/".join(sorted(CODEX_MODELLER)) + ", efor " + "/".join(sorted(CODEX_EFORLAR)) + "; bos birakilabilir.")
        if g.get("yazma"):
            kurulum_denetle(g.get("cwd") or veri.get("cwd") or "", "yazma izinli yardimci isi")
        return

    if arac == "mcp__ccd_session__start_session":
        baslik = g.get("title") or ""
        # F5 (T9): sohbeti fiilen baslatan cagri (kart onerisi degil) icin butce denetlenir
        if g.get("initiation") not in ("offer", "own_initiative"):
            global BUTCE_VERI
            BUTCE_VERI = veri
        if g.get("initiation") == "offer":
            baslik_denetle(baslik)  # karta model verilmez; yalniz baslik
            return
        if g.get("proposal_id") and not g.get("prompt"):
            return  # onerilmis karti oldugu gibi baslatir
        baslik_denetle(baslik)
        if g.get("context") != "fork":  # fork'ta model/efor aracta yok sayilir
            model_efor_denetle(g.get("model"), g.get("effort"))


if __name__ == "__main__":
    try:
        main()
        if BUTCE_VERI is not None:
            butce_bak(BUTCE_VERI)
    except SystemExit:
        raise
    except Exception:
        pass
