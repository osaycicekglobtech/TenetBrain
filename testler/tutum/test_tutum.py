#!/usr/bin/python3
"""F5 TenetBrain Tutum sinamalari: sayac.py ve kanca_tutum.py.
Calistir: /usr/bin/python3 ~/TenetBrain/testler/tutum/test_tutum.py
Sahte kayitlar gecici klasorde; yollar TENETBRAIN_* ortam degiskenleriyle yonlendirilir (HOME degismez).
Cikti: her dusen sinama icin 'DUSTU <ad>: <neden>', son satir 'SONUC gecen / toplam'."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ARACLAR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "araclar")
SAYAC = os.path.join(ARACLAR, "sayac.py")
KANCA = os.path.join(ARACLAR, "kanca_tutum.py")
PY = "/usr/bin/python3"

gecici = tempfile.mkdtemp(prefix="tenetbrain-tutum-")
KOK = os.path.join(gecici, "TenetBrain")
PROJ = os.path.join(gecici, "projects")
OTUR = os.path.join(gecici, "oturumlar")
CODEX = os.path.join(gecici, "codex")
for d in (os.path.join(KOK, "bilgi"), os.path.join(KOK, "acik-kaynak"), PROJ, os.path.join(OTUR, "a", "b"), CODEX):
    os.makedirs(d)
ORTAM = dict(os.environ, TENETBRAIN_KOK=KOK, TENETBRAIN_CLAUDE_PROJELER=PROJ, TENETBRAIN_OTURUM_DIR=OTUR, TENETBRAIN_CODEX_DIR=CODEX)
os.environ.update(TENETBRAIN_KOK=KOK, TENETBRAIN_CLAUDE_PROJELER=PROJ, TENETBRAIN_OTURUM_DIR=OTUR, TENETBRAIN_CODEX_DIR=CODEX)
sys.path.insert(0, ARACLAR)
import sayac  # noqa: E402


def _yalitilmis_kancalar():
    """F6 k4: canli ~/.claude/hooks yerine yalitilmis kopya; kancalarin sabit '~/TenetBrain/araclar' yolu
    sinanan checkout'un araclar/ klasorune cevrilir (ana checkout'taki ara durum sinamayi etkilemesin)."""
    kaynak = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "kancalar")
    hedef = os.path.join(gecici, "kancalar")
    os.makedirs(hedef, exist_ok=True)
    if not os.path.isdir(kaynak):
        return hedef
    for ad in os.listdir(kaynak):
        if ".yedek" in ad or not (ad.endswith(".py") or ad.endswith(".txt")) or ad.startswith("."):
            continue
        with open(os.path.join(kaynak, ad), encoding="utf-8") as f:
            metin = f.read()
        metin = metin.replace('os.path.expanduser("~/TenetBrain/araclar")', repr(ARACLAR))
        with open(os.path.join(hedef, ad), "w", encoding="utf-8") as f:
            f.write(metin)
    return hedef


HOOKS = _yalitilmis_kancalar()
ORTAM["TENETBRAIN_HOOKS"] = HOOKS

GIZLI = "GIZLIMETIN_7731_MUVEKKIL"
BUGUN = time.strftime("%Y-%m-%d")
GUN_BAS = sayac.gun_araligi(BUGUN)[0]
SONUC = []


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))


def oturum_yaz(cli, baslik, cwd):
    with open(os.path.join(OTUR, "a", "b", "local_%s.json" % cli), "w", encoding="utf-8") as f:
        json.dump({"title": baslik, "cliSessionId": cli, "cwd": cwd}, f)


def kayit_yaz(dizin, cli, cwd, istekler, alt=None):
    """istekler: [(saniye_gun_basindan, usage_dict, mesaj_id)]"""
    yol = os.path.join(PROJ, dizin, cli, "subagents", alt + ".jsonl") if alt else os.path.join(PROJ, dizin, cli + ".jsonl")
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "cwd": cwd, "timestamp": iso(GUN_BAS + 1),
                            "message": {"role": "user", "content": GIZLI}}) + "\n")
        for sn, u, mid in istekler:
            f.write(json.dumps({"type": "assistant", "cwd": cwd, "sessionId": cli, "timestamp": iso(GUN_BAS + sn),
                                "message": {"id": mid, "model": "claude-opus-5-5", "usage": u,
                                            "content": [{"type": "text", "text": GIZLI}]}}) + "\n")
    return yol


def u(girdi=0, cikti=0, y5=0, y1=0, oku=0, ayrintisiz=False):
    d = {"input_tokens": girdi, "output_tokens": cikti, "cache_read_input_tokens": oku,
         "cache_creation_input_tokens": y5 + y1}
    if not ayrintisiz:
        d["cache_creation"] = {"ephemeral_5m_input_tokens": y5, "ephemeral_1h_input_tokens": y1}
    return d


def kos(*argv):
    p = subprocess.run([PY, SAYAC] + list(argv), env=ORTAM, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    return p.returncode, p.stdout + p.stderr


def kanca(girdi):
    bas = time.time()
    p = subprocess.run([PY, KANCA], input=json.dumps(girdi), env=ORTAM, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True)
    sure = time.time() - bas
    karar = None
    if p.stdout.strip():
        karar = json.loads(p.stdout)["hookSpecificOutput"]
    return p.returncode, karar, sure


def sinama(fn):
    try:
        fn()
        SONUC.append((fn.__name__, None))
    except AssertionError as e:
        SONUC.append((fn.__name__, str(e) or "assert"))
    except Exception as e:
        SONUC.append((fn.__name__, "%s: %s" % (type(e).__name__, e)))
    return fn


def esit(a, b, ne):
    assert a == b, "%s: beklenen %r, gelen %r" % (ne, b, a)


# ---------------------------------------------------------------- sahte veri
oturum_yaz("ses-tal", "TENETBRAIN · TALİMAT", "/Users/x/TenetBrain")
oturum_yaz("ses-dal", "TENETBRAIN · DAL · F5-tutum", "/Users/x/TenetBrain")
oturum_yaz("ses-huk", "Dava dilekçesi", "/Volumes/ORNEK-DISK/ORNEK-HUKUK/Dava-Falanca")
kayit_yaz("-Users-x-TenetBrain", "ses-tal", "/Users/x/TenetBrain", [
    (3600, u(girdi=10, cikti=100, y5=200, y1=1000, oku=5000), "m1"),
    (3600, u(girdi=10, cikti=100, y5=200, y1=1000, oku=5000), "m1"),          # akista tekrar: bir kez sayilir
    (3700, u(girdi=5, cikti=50, y5=300, ayrintisiz=True), "m2"),               # ayrintisiz yazma -> 5 dk
    (3700 + 7200, u(girdi=1, cikti=1, y1=600000, oku=10), "m3"),               # 2 sa bosluk + 600K yazma
])
kayit_yaz("-Users-x-TenetBrain", "ses-dal", "/Users/x/TenetBrain/.claude/worktrees/f5", [
    (4000, u(girdi=1, cikti=10, y1=100, oku=850000), "d1"),                    # %80 x 1M ustu baglam (F6 k3: model bilinmiyor, ayar yok: 1M)
])
kayit_yaz("-Users-x-TenetBrain", "ses-dal", "/Users/x/TenetBrain", [(4100, u(girdi=2, cikti=2), "a1")], alt="agent-1")
kayit_yaz("-Volumes-ORNEK-DISK-ORNEK-HUKUK-Dava-Falanca", "ses-huk", "/Volumes/ORNEK-DISK/ORNEK-HUKUK/Dava-Falanca", [
    (5000, u(girdi=7, cikti=7, y5=7), "h1"),
])
KOD, CIKTI = kos("gun")
VERI = sayac.onbellek_oku(BUGUN) or {}


@sinama
def gun_komutu_tek_satir():
    esit(KOD, 0, "cikis")
    esit(len(CIKTI.strip().splitlines()), 1, "satir sayisi")
    assert "claude birim=" in CIKTI, CIKTI


@sinama
def onbellek_yazma_5dk_1sa_ayri():
    t = VERI["claude"]["proje"]["TenetBrain"]
    esit(t["yazma_1sa"], 1000 + 600000 + 100, "1 sa yazma")
    esit(t["yazma_5dk"], 200 + 300, "5 dk yazma")
    esit(t["istek"], 5, "istek (tekrar tekil, alt ajan dahil)")
    esit(VERI["claude"]["kaynak"]["alt_ajan"]["istek"], 1, "alt ajan istek")


@sinama
def rol_eslemesi():
    esit(sayac.rol_bul("TENETBRAIN · TALİMAT"), "TALIMAT", "talimat")
    esit(sayac.rol_bul("TENETBRAIN · DAL · F5"), "DAL", "dal")
    esit(sayac.rol_bul("Opus DENETİM sohbeti"), "DENETIM", "denetim")
    esit(sayac.rol_bul("MİMAR"), "MIMAR", "mimar")
    esit(sayac.rol_bul("Web tasarım turu"), "TASARIM", "tasarim")
    esit(sayac.rol_bul("Dalga planı"), "diger", "dalga dal degil")
    r = VERI["claude"]["rol"]
    esit(r["TALIMAT"]["istek"], 3, "talimat istek")
    esit(r["DAL"]["istek"], 2, "dal istek (alt ajan ust oturumun rolunde)")


@sinama
def metin_ciktiya_girmez():
    assert GIZLI not in CIKTI, "ozet satirinda metin"
    for kok, _, dosyalar in os.walk(KOK):
        for ad in dosyalar:
            with open(os.path.join(kok, ad), encoding="utf-8", errors="replace") as f:
                assert GIZLI not in f.read(), "metin dosyada: " + ad


@sinama
def hukuk_adsiz():
    assert "hukuk" in VERI["claude"]["proje"], "hukuk toplami yok"
    esit(VERI["claude"]["proje"]["hukuk"]["istek"], 1, "hukuk istek")
    ham = json.dumps(VERI, ensure_ascii=False) + CIKTI
    assert "Dava" not in ham and "ORNEK" not in ham.upper(), "hukuk klasor adi gorundu"


@sinama
def anomali_kuyruga_gunde_bir_kez():
    kos("gun")
    kos("gun")
    with open(os.path.join(KOK, "acik-kaynak", "hata-kuyrugu.tsv"), encoding="utf-8") as f:
        satirlar = [s for s in f.read().splitlines()[1:] if s.strip()]
    uyanma = [s for s in satirlar if "bosta uyanma" in s]
    baglam = [s for s in satirlar if "buyuk baglam" in s]
    esit(len(uyanma), 1, "bosta uyanma satiri")
    esit(len(baglam), 1, "buyuk baglam satiri")
    assert all("\tsayac\t" in s for s in satirlar), "kaynak sayac degil"
    assert all(GIZLI not in s and "Dava" not in s for s in satirlar), "kuyrukta metin ya da hukuk adi"


def butce_yaz(proje_butce, genel=None, kip="ret"):
    b = {"proje_gunluk": proje_butce, "genel_gunluk": genel}
    if kip:
        b["kip"] = kip
    with open(os.path.join(KOK, "bilgi", "ayar.json"), "w", encoding="utf-8") as f:
        json.dump({"baska": 1, "butce": b}, f)


@sinama
def butce_asiminda_start_session_ve_agent_reddi():
    butce_yaz({"TenetBrain": 1000, "_varsayilan": 10 ** 12})
    kos("gun", "--sessiz")
    for arac, girdi in (("mcp__ccd_session__start_session", {"model": "opus", "prompt": "x"}),
                        ("Agent", {"prompt": "x"}),
                        ("Agent", {"prompt": "x", "model": "opus"})):
        kod, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": arac, "tool_input": girdi,
                               "cwd": "/Users/x/TenetBrain"})
        esit(kod, 0, "cikis")
        assert karar and karar["permissionDecision"] == "deny", "%s reddedilmedi" % arac
        assert ("ayar.json" in karar["permissionDecisionReason"] and "aşım" in karar["permissionDecisionReason"]
                and "TALİMAT'a raporla" in karar["permissionDecisionReason"]), karar["permissionDecisionReason"]
    _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Agent",
                         "tool_input": {"prompt": "x", "model": "haiku"}, "cwd": "/Users/x/TenetBrain"})
    esit(karar, None, "opus olmayan alt ajan")
    _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {},
                         "cwd": "/Users/x/BaskaProje"})
    esit(karar, None, "butcesi asilmayan proje")
    butce_yaz({"_varsayilan": 10 ** 12}, genel=10)
    _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {},
                         "cwd": "/Users/x/BaskaProje"})
    assert karar and "genel" in karar["permissionDecisionReason"], "genel butce reddi yok"
    with open(os.path.join(KOK, "bilgi", "ayar.json"), encoding="utf-8") as f:
        esit(json.load(f).get("baska"), 1, "diger anahtar korunur")


@sinama
def uyari_kipi_varsayilan_ret_yok():
    butce_yaz({"TenetBrain": 1000}, kip=None)          # kip yazilmamis -> uyari
    kos("gun", "--sessiz")
    for arac, girdi in (("mcp__ccd_session__start_session", {"model": "opus"}), ("Agent", {})):
        kod, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": arac, "tool_input": girdi,
                               "cwd": "/Users/x/TenetBrain"})
        esit(kod, 0, "cikis")
        assert karar and "permissionDecision" not in karar, "uyari kipinde ret: %r" % karar
        assert "TALİMAT'a raporla" in karar.get("additionalContext", ""), karar
    # gercek kancalar da uyari kipinde reddetmez, uyari verir
    for betik, arac, girdi in (("alt-ajan-denetim.py", "Agent", {"prompt": "x", "model": "opus", "effort": "medium"}),
                               ("tenetbrain-denetim.py", "mcp__ccd_session__start_session",
                                {"title": "TENETBRAIN · DAL · X", "prompt": "x", "model": "claude-opus-5-5", "effort": "medium"})):
        yol = os.path.join(HOOKS, betik)
        if not os.path.exists(yol):
            continue
        p = subprocess.run([PY, yol], input=json.dumps({"tool_name": arac, "tool_input": girdi, "cwd": "/Users/x/TenetBrain",
                                                         "session_id": "yok"}),
                           env=ORTAM, stdout=subprocess.PIPE, universal_newlines=True)
        karar = json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else {}
        assert "permissionDecision" not in karar and "bütçe uyarısı" in karar.get("additionalContext", ""), \
            "%s: %r" % (betik, p.stdout[:200])


@sinama
def talimat_ve_hukuk_muaf():
    oturum_yaz("ses-tal2", "TENETBRAIN · TALİMAT · yedek", "/Users/x/TenetBrain")
    for kip in ("ret", "uyari"):
        butce_yaz({"TenetBrain": 1000, "hukuk": 1}, genel=1, kip=kip)
        kos("gun", "--sessiz")
        _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {},
                             "cwd": "/Users/x/TenetBrain", "session_id": "ses-tal2"})
        esit(karar, None, "TALIMAT muaf (%s)" % kip)
        for cwd in ("/Volumes/ORNEK-DISK/ORNEK-HUKUK/Dava-Falanca", os.path.expanduser("~/OzelArsiv")):
            _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {}, "cwd": cwd})
            esit(karar, None, "hukuk muaf (%s)" % kip)
    esit(sayac.proje_adi(os.path.expanduser("~/OzelArsiv")), "hukuk", "OzelArsiv hukuk")
    esit(sayac.dizin_proje("-Users-x-OzelArsiv"), "hukuk", "OzelArsiv dizini hukuk")


@sinama
def butce_oneri_yazmaz():
    yol = os.path.join(KOK, "bilgi", "ayar.json")
    with open(yol, encoding="utf-8") as f:
        once = f.read()
    kod, cikti = kos("butce", "--oneri", "--bas", BUGUN, "--son", BUGUN)
    esit(kod, 0, "oneri cikis")
    assert "p90 x 1,5" in cikti and "TenetBrain" in cikti, cikti[-300:]
    with open(yol, encoding="utf-8") as f:
        esit(f.read(), once, "ayar.json degismedi")


@sinama
def gercek_kancalarda_butce_reddi():
    """tenetbrain-denetim.py ve alt-ajan-denetim.py (madde 3, yalitilmis kopya) ayni butce reddini verir."""
    hooks = HOOKS  # F6 k4: yalitilmis kopya
    butce_yaz({"TenetBrain": 1000})
    kos("gun", "--sessiz")
    for betik, arac, girdi in (
            ("alt-ajan-denetim.py", "Agent", {"prompt": "x", "model": "opus", "effort": "medium"}),
            ("tenetbrain-denetim.py", "mcp__ccd_session__start_session",
             {"title": "TENETBRAIN · DAL · X", "prompt": "x", "model": "claude-opus-5-5", "effort": "medium"})):
        yol = os.path.join(hooks, betik)
        if not os.path.exists(yol):
            continue
        bas = time.time()
        p = subprocess.run([PY, yol], input=json.dumps({"tool_name": arac, "tool_input": girdi, "cwd": "/Users/x/TenetBrain",
                                                         "session_id": "yok"}),
                           env=ORTAM, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        assert time.time() - bas < 1.0, betik + " yavas"
        karar = json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else {}
        assert "bütçesi aşıldı" in karar.get("permissionDecisionReason", ""), "%s reddetmedi: %r" % (betik, p.stdout[:200])
    # kart onerisi (offer) butceye takilmaz
    p = subprocess.run([PY, os.path.join(hooks, "tenetbrain-denetim.py")], input=json.dumps({
        "tool_name": "mcp__ccd_session__start_session", "cwd": "/Users/x/TenetBrain",
        "tool_input": {"title": "TENETBRAIN · DAL · X", "initiation": "offer"}}),
        env=ORTAM, stdout=subprocess.PIPE, universal_newlines=True)
    assert "bütçesi" not in p.stdout, "offer reddedildi"


@sinama
def onbellek_yokken_ve_eskiyken_gecer():
    butce_yaz({"TenetBrain": 1})
    yol = sayac.onbellek_yolu(BUGUN)
    eski = time.time() - 1200
    os.utime(yol, (eski, eski))
    _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {},
                         "cwd": "/Users/x/TenetBrain"})
    esit(karar, None, "eski onbellek")
    shutil.move(yol, yol + ".kenar")
    try:
        _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {},
                             "cwd": "/Users/x/TenetBrain"})
        esit(karar, None, "onbellek yok")
    finally:
        shutil.move(yol + ".kenar", yol)
        os.utime(yol, None)   # taze: Stop sinamasi arka plan taramasi baslatmasin


@sinama
def read_buyuk_dosya_reddi_limit_ile_izin():
    buyuk = os.path.join(gecici, "buyuk.txt")
    with open(buyuk, "w") as f:
        f.write("a" * 300000)
    kucuk = os.path.join(gecici, "kucuk.txt")
    with open(kucuk, "w") as f:
        f.write("a")
    resim = os.path.join(gecici, "resim.png")
    with open(resim, "wb") as f:
        f.write(b"\0" * 300000)
    _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": buyuk}})
    assert karar and karar["permissionDecision"] == "deny" and "offset/limit" in karar["permissionDecisionReason"], karar
    for ad in ("defter.ipynb", "cizim.svg"):
        with open(os.path.join(gecici, ad), "w") as f:
            f.write("a" * 300000)
    for girdi in ({"file_path": buyuk, "limit": 200}, {"file_path": buyuk, "offset": 10, "limit": 50},
                  {"file_path": buyuk, "offset": 100}, {"file_path": os.path.join(gecici, "defter.ipynb")},
                  {"file_path": os.path.join(gecici, "cizim.svg")},
                  {"file_path": kucuk}, {"file_path": resim}, {"file_path": os.path.join(gecici, "yok.txt")}):
        _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": girdi})
        esit(karar, None, "izin: %s" % json.dumps(girdi)[-40:])


@sinama
def kanca_suresi_ve_bozuk_girdi():
    for girdi in ({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {}, "cwd": "/Users/x/TenetBrain"},
                  {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": SAYAC}},
                  {"hook_event_name": "Stop", "session_id": "s"}):
        kod, _, sure = kanca(girdi)
        esit(kod, 0, "cikis")
        assert sure < 1.0, "kanca %.2f sn" % sure
    p = subprocess.run([PY, KANCA], input="{bozuk", env=ORTAM, stdout=subprocess.PIPE, universal_newlines=True)
    esit((p.returncode, p.stdout), (0, ""), "bozuk girdi")


@sinama
def karsilastir_ve_hafta():
    kod, cikti = kos("karsilastir", BUGUN, BUGUN, "--proje", "TenetBrain")
    esit(kod, 0, "karsilastir cikis")
    assert "+0.0%" in cikti, cikti
    kod, cikti = kos("hafta")
    esit(kod, 0, "hafta cikis")
    esit(len(cikti.strip().splitlines()), 8, "hafta satir")


@sinama
def codex_token_count_farki():
    d = os.path.join(CODEX, "sessions", "2026")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "r.jsonl"), "w") as f:
        for t, g in ((GUN_BAS - 100, 100), (GUN_BAS + 50, 400), (GUN_BAS + 90, 1000)):
            f.write(json.dumps({"timestamp": iso(t), "type": "event_msg", "payload": {"type": "token_count", "info": {
                "total_token_usage": {"input_tokens": g, "cached_input_tokens": 0, "output_tokens": g // 10,
                                      "reasoning_output_tokens": 0}}}}) + "\n")
    v = sayac.codex_say(BUGUN)
    esit(v["girdi"], 900, "codex gun ici girdi")
    esit(v["oturum"], 1, "codex oturum")


@sinama
def codex_incele_f5_duzeltmeleri():
    # 1) TALIMAT rol parcasinda tam kelime; 'TALIMATSIZ' muaf degil
    esit(sayac.rol_bul("ORNEKPROJE · DAL · TALIMATSIZ kurulum"), "DAL", "talimatsiz dal")
    esit(sayac.rol_bul("TENETBRAIN · TALİMAT (ardıl)"), "TALIMAT", "ardil talimat")
    butce_yaz({"TenetBrain": 1000, "_varsayilan": 10 ** 12})
    kos("gun", "--sessiz")
    assert sayac.butce_denetle("/Users/x/TenetBrain", baslik="ORNEKPROJE · DAL · TALIMATSIZ kurulum"), "talimatsiz muaf sayildi"
    esit(sayac.butce_denetle("/Users/x/TenetBrain", baslik="TENETBRAIN · TALİMAT"), None, "talimat muaf")
    # 2) teklif karti butce denetimine girmez
    for ini in ("offer", "own_initiative"):
        _, karar, _ = kanca({"hook_event_name": "PreToolUse", "tool_name": "mcp__ccd_session__start_session",
                             "tool_input": {"initiation": ini, "title": "x"}, "cwd": "/Users/x/TenetBrain"})
        esit(karar, None, "teklif %s" % ini)
    # 3) gece yarisini asan bosluk: onceki gunun son istegi anomaliye tasinir
    t = GUN_BAS + 3600
    ozet = {"girdi": 0, "cikti": 0, "yazma_5dk": 600000, "yazma_1sa": 0, "okuma": 0, "istek": 1, "hata": 0}
    _, an = sayac.gun_topla([("P", "DAL", False, "gecegec1", [(t, ozet, 600000)], 0, t - 7200)], {})
    assert any(a["tur"] == "bosta_uyanma" for a in an), "gece yarisi boslugu yakalanmadi: %r" % an
    # 4-5) araclar: donem disi satir sayilmaz, alt ajan kaydi sayilir
    d = os.path.join(PROJ, "-Users-x-Arac")
    os.makedirs(os.path.join(d, "arac1", "subagents"), exist_ok=True)
    eski = time.time() - 40 * 86400
    def tu(ts, ad):
        return json.dumps({"type": "assistant", "timestamp": iso(ts), "message": {"content": [
            {"type": "tool_use", "name": ad, "input": {}}]}}) + "\n"
    with open(os.path.join(d, "arac1.jsonl"), "w", encoding="utf-8") as f:
        f.write(tu(eski, "mcp__eskisunucu__a"))
    with open(os.path.join(d, "arac1", "subagents", "agent-1.jsonl"), "w", encoding="utf-8") as f:
        f.write(tu(time.time() - 60, "mcp__altsunucu__a"))
    kos("araclar", "--gun", "7")
    yol = os.path.join(sayac.yollar()["onbellek"], "araclar-%s.json" % sayac.bugun().replace("-", ""))
    with open(yol, encoding="utf-8") as f:
        v = dict((x["sunucu"], x["kullanim"]) for x in json.load(f)["sunucular"])
    esit(v.get("eskisunucu", 0), 0, "donem disi kullanim")
    esit(v.get("altsunucu"), 1, "alt ajan kullanimi")


@sinama
def proje_adi_esleme():
    esit(sayac.proje_adi("/Users/x/TenetBrain/.claude/worktrees/f5"), "TenetBrain", "worktree")
    esit(sayac.proje_adi("/Volumes/ORNEK-DISK/ORNEK-HUKUK/X"), "hukuk", "hukuk")
    esit(sayac.proje_adi("/Users/x/Library/Application Support/Claude/scratch-workspaces/a/b"), "sohbet", "sohbet")


shutil.rmtree(gecici, ignore_errors=True)
gecen = 0
for ad, neden in SONUC:
    if neden is None:
        gecen += 1
    else:
        print("DUSTU %s: %s" % (ad, neden))
print("SONUC %d / %d" % (gecen, len(SONUC)))
sys.exit(0 if gecen == len(SONUC) else 1)
