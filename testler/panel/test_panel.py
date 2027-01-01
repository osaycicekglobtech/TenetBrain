#!/usr/bin/python3
"""F7 panel sinamalari: araclar/panel.py (veri, sayfa, suzgec, bos ve eksik veri, sizinti).
Calistir: /usr/bin/python3 ~/TenetBrain/testler/panel/test_panel.py
Sahte kayitlar gecici klasorde; yollar TENETBRAIN_* ortam degiskenleriyle yonlendirilir (HOME degismez).
Cikti: her dusen sinama icin 'DUSTU <ad>: <neden>', son satir 'SONUC gecen / toplam'."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

DEPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARACLAR = os.path.join(DEPO, "araclar")
PANEL = os.path.join(ARACLAR, "panel.py")
PY = "/usr/bin/python3"

gecici = tempfile.mkdtemp(prefix="tenetbrain-panel-")
KOK = os.path.join(gecici, "TenetBrain")
PROJ = os.path.join(gecici, "projects")
OTUR = os.path.join(gecici, "oturumlar")
CODEX = os.path.join(gecici, "codex")
AGY = os.path.join(gecici, "agy")
ORTAM = {"TENETBRAIN_KOK": KOK, "TENETBRAIN_CLAUDE_PROJELER": PROJ, "TENETBRAIN_OTURUM_DIR": OTUR,
         "TENETBRAIN_CODEX_DIR": CODEX, "TENETBRAIN_AGY_DIR": AGY}
os.environ.update(ORTAM)
sys.path.insert(0, ARACLAR)
import panel  # noqa: E402

HUKUK_IZ = "GIZLIHUKUK_5521"
SOHBET_METNI = "SOHBETMETNI_9917"
SIR = "sk-ant-api03-ABCDEFGHIJKLMNOPQRSTUVWX"
HUKUK_YOL = "/Volumes/ORNEK-DISK/ORNEK-HUKUK/dava-" + HUKUK_IZ
SIMDI = time.time()
BUGUN = time.strftime("%Y-%m-%d")
SONUC = []


def sinama(ad):
    def sar(f):
        try:
            f()
            SONUC.append(True)
        except AssertionError as e:
            SONUC.append(False)
            print("DUSTU %s: %s" % (ad, e))
        except Exception as e:
            SONUC.append(False)
            print("HATA %s: %s: %s" % (ad, type(e).__name__, e))
        return f
    return sar


def yaz(yol, metin):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)


def temizle():
    for d in (KOK, PROJ, OTUR, CODEX, AGY):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(KOK, "panel"))
    shutil.copy(os.path.join(DEPO, "panel", "sablon.html"), os.path.join(KOK, "panel", "sablon.html"))


def oturum(ad, baslik, cwd, dk_once, cli=None, sayac=None, arsiv=False):
    yol = os.path.join(OTUR, "a", "b", "local_%s.json" % ad)
    yaz(yol, json.dumps({"recordKind": "ccd", "sessionId": "local_" + ad, "cliSessionId": cli or ad,
                         "cwd": cwd, "title": baslik, "lastActivityAt": int((SIMDI - dk_once * 60) * 1000),
                         "createdAt": int((SIMDI - 7200) * 1000), "isArchived": arsiv, "model": "claude-opus-5-5",
                         "lastTurnReport": SOHBET_METNI, "postTurnSummary": {"status_detail": SOHBET_METNI}}))
    if sayac:
        yaz(os.path.join(KOK, "yedekler", "sayac", "oturum", (cli or ad) + ".json"), json.dumps(sayac))


def codex_oturum(ad, cwd, limit=False):
    satirlar = [
        {"timestamp": "2026-12-09T00:50:48.995Z", "type": "session_meta", "payload": {"cwd": cwd, "id": ad}},
        {"timestamp": "2026-12-09T00:50:49.000Z", "type": "turn_context", "payload": {"cwd": cwd, "model": "gpt-6.1-sol"}},
        {"timestamp": "2026-12-09T00:50:50.000Z", "type": "response_item", "payload": {"content": SOHBET_METNI}},
    ]
    if limit:
        satirlar.append({"timestamp": "2026-12-09T00:50:53.924Z", "type": "event_msg", "payload": {
            "type": "task_complete", "error": "{'message': 'You've hit your usage limit. Visit https://x to purchase more "
            "credits or try again at Dec 10th, 2099 6:39 PM.', 'codex_error_info': 'usage_limit_exceeded'}"}})
    yaz(os.path.join(CODEX, "sessions", "2026", "12", "09", "rollout-%s.jsonl" % ad),
        "\n".join(json.dumps(s) for s in satirlar) + "\n")


def sayac_onbellek(proje):
    t = {"girdi": 10, "cikti": 20, "yazma_5dk": 30, "yazma_1sa": 40, "okuma": 1000, "istek": 5, "hata": 0, "birim": 4321}
    veri = {"tarih": BUGUN, "uretim": BUGUN + "T04:00:00", "birim_tanimi": "x",
            "claude": {"toplam": t, "kaynak": {"ana": t}, "proje": proje,
                       "rol": {"DAL": t}, "proje_rol": {k: {"DAL": t} for k in proje}},
            "codex": {"girdi": 7, "onbellekli_girdi": 3, "cikti": 2, "akil_cikti": 1, "oturum": 1},
            "agy": {"durum": "token kaydi yok"}, "anomali": []}
    yaz(os.path.join(KOK, "yedekler", "sayac", BUGUN.replace("-", "") + ".json"), json.dumps(veri))
    return t


def uret():
    v = panel.veri_uret(simdi=SIMDI)
    return v, json.dumps(v, ensure_ascii=False), panel.sayfa_uret(v)


@sinama("bos_veri")
def _():
    temizle()
    v, j, html = uret()
    assert v["token"]["var"] is False, "bos onbellekte token var sanildi"
    assert all(v["arac_son"][a] is None for a in panel.ARACLAR), "bos veride arac son isi var"
    assert v["sohbetler"] == [] and v["son_isler"] == [], "bos veride sohbet ya da is var"
    assert any(u["tur"] == "sayaç" for u in v["uyarilar"]), "onbellek yok uyarisi yok"
    assert "/*VERI*/null" not in html and html.startswith("<!DOCTYPE html>"), "sayfa gomulmedi"


@sinama("eksik_arac")
def _():
    temizle()
    oturum("c1", "TENETBRAIN · DAL · deneme", "/Users/x/Projects/ornek", 5)
    v, j, html = uret()
    assert v["arac_son"]["claude"] and v["arac_son"]["claude"]["ozet"] == "TENETBRAIN · DAL · deneme", "claude son isi yanlis"
    assert v["arac_son"]["codex"] is None and v["arac_son"]["agy"] is None and v["arac_son"]["gemini"] is None, "olmayan arac dolu"
    assert v["codex_limit"]["durum"] == "kayıt yok", "codex kaydi yokken limit durumu: %s" % v["codex_limit"]["durum"]
    asil = panel.subprocess.run

    def asim(*a, **k):
        raise subprocess.TimeoutExpired(a[0] if a else "sayac", 600)
    panel.subprocess.run = asim
    try:
        v = panel.veri_uret(tazele=True, simdi=SIMDI)
    finally:
        panel.subprocess.run = asil
    assert any("zaman aşımı" in u["metin"] for u in v["uyarilar"]), "tazele zaman asimi uyarisi yok"
    v = panel.veri_uret(simdi=SIMDI)
    assert not any("zaman aşımı" in u["metin"] for u in v["uyarilar"]), "zaman asimi uyarisi sonraki uretimde kaldi"


@sinama("hukuk_suzgeci")
def _():
    temizle()
    oturum("h1", "Dava " + HUKUK_IZ, HUKUK_YOL, 3)
    oturum("h2", "ÖRNEK HUKUK dilekçe " + HUKUK_IZ, "/Users/x/Projects/ornek", 4)
    oturum("h3", "Bellek " + HUKUK_IZ, "/Users/x/OzelArsiv", 6)
    oturum("h4", "Falanca Filanca icra takibine itiraz", "/Users/x/Projects/notr", 5)
    oturum("n1", "TENETBRAIN · TALİMAT", "/Users/x/TenetBrain", 2)
    codex_oturum("hx", HUKUK_YOL)
    yaz(os.path.join(AGY, "history.jsonl"), json.dumps({"display": SOHBET_METNI, "timestamp": str(int(SIMDI * 1000)),
                                                        "workspace": HUKUK_YOL, "conversationId": "a1"}) + "\n")
    yaz(os.path.join(KOK, "projeler.tsv"), "ad\tyol\tprofil\teklenme\nhuk\t%s\tx\ty\n" % HUKUK_YOL)
    sayac_onbellek({"TenetBrain": {"birim": 1}, "OzelArsiv": {"birim": 5}, "hukuk": {"birim": 7},
                    "ORNEK-HUKUK-" + HUKUK_IZ: {"birim": 11}})
    v, j, html = uret()
    for metin, ad in ((j, "veri"), (html, "sayfa")):
        assert HUKUK_IZ not in metin, "hukuk izi %s icinde" % ad
        assert "ORNEK-HUKUK" not in metin and "ÖRNEK" not in metin, "hukuk adi %s icinde" % ad
        assert "Falanca Filanca" not in metin, "notr klasorde hukuk basligi %s icinde" % ad
    assert v["hukuk"] == {"proje": 1, "sohbet": 4, "codex": 1, "agy": 1}, "hukuk sayilari: %s" % v["hukuk"]
    pr = v["token"]["claude"]["proje"]
    assert set(pr) == {"TenetBrain", "hukuk"} and pr["hukuk"]["birim"] == 23, "hukuk toplami katlanmadi: %s" % pr
    assert "hukuk" not in v["token"]["claude"]["proje_rol"] and "OzelArsiv" not in v["token"]["claude"]["proje_rol"], "hukuk rol kirilimi var"
    assert [s["baslik"] for s in v["sohbetler"]] == ["TENETBRAIN · TALİMAT"], "sohbet listesi: %s" % v["sohbetler"]


@sinama("sir_ve_metin_sizintisi")
def _():
    temizle()
    oturum("s1", "Anahtar " + SIR, "/Users/x/Projects/ornek", 2, sayac={"mesaj": 12, "son_kullanim": 150000, "uyari60": True})
    oturum("s2", "Kapanış </script><script>alert(1)</script>", "/Users/x/Projects/ornek", 3)
    codex_oturum("c1", "/Users/x/Projects/ornek")
    yaz(os.path.join(KOK, ".tenetbrain", "makbuz", "20261209-010101-gemini.md"),
        "arac: gemini\nzaman: %s\nozet: gemini isi %s bitti\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), SIR))
    v, j, html = uret()
    for metin, ad in ((j, "veri"), (html, "sayfa")):
        assert SIR not in metin, "sir %s icinde" % ad
        assert SOHBET_METNI not in metin, "sohbet metni %s icinde" % ad
    assert html.count("</script>") == 1, "gomulu veri script etiketini kapatti"
    assert "<script>alert" not in html, "baslik ham HTML olarak gomuldu"
    g = v["arac_son"]["gemini"]
    assert g and "***" in g["ozet"], "gemini makbuzu yok ya da maskelenmedi: %s" % g
    s1 = [s for s in v["sohbetler"] if "Anahtar" in s["baslik"]][0]
    beklenen = round(100.0 * 150000 / panel.sayac.baglam_tavani(150000, panel.sayac.ayar_oku()), 1)
    assert s1["mesaj"] == 12 and s1["baglam_yuzde"] == beklenen and s1["devir_uyari"], "F3 sayaci okunmadi: %s" % s1
    assert any(u["tur"] == "devir" for u in v["uyarilar"]), "devir uyarisi yok"


@sinama("dogruluk_kaynakla")
def _():
    temizle()
    t = sayac_onbellek({"TenetBrain": {"birim": 4321, "istek": 5}})
    oturum("o1", "Eski oturum", "/Users/x/TenetBrain", 90)
    oturum("o2", "TENETBRAIN · DAL · yeni", "/Users/x/TenetBrain", 1)
    oturum("o3", "Dun", "/Users/x/TenetBrain", 60 * 30)
    codex_oturum("c1", "/Users/x/Projects/web", limit=True)
    yaz(os.path.join(AGY, "history.jsonl"), json.dumps({"timestamp": str(int((SIMDI - 600) * 1000)), "type": "prompt",
                                                        "workspace": "/Users/x/Projects/agyproje", "conversationId": "k"}) + "\n")
    v, j, html = uret()
    top = v["token"]["claude"]["toplam"]
    assert all(top[k] == t[k] for k in t), "bugunku toplam onbellekten farkli: %s" % top
    assert v["token"]["codex"]["girdi"] == 7, "codex toplami farkli"
    assert v["arac_son"]["claude"]["ozet"] == "TENETBRAIN · DAL · yeni", "claude son isi: %s" % v["arac_son"]["claude"]
    assert len(v["sohbetler"]) == 2, "24 saat penceresi yanlis: %d" % len(v["sohbetler"])
    assert v["arac_son"]["agy"]["proje"] == "agyproje", "agy son isi: %s" % v["arac_son"]["agy"]
    lim = v["codex_limit"]
    assert lim["durum"] == "limitte" and lim["yenilenme"] == "2099-12-10T18:39:00", "limit ayristirma: %s" % lim
    assert v["arac_son"]["codex"]["proje"] == "web" and "limit" in v["arac_son"]["codex"]["ozet"], "codex son isi yanlis"
    assert any(u["tur"] == "codex" for u in v["uyarilar"]), "codex limit uyarisi yok"
    assert '"birim": 4321' in json.dumps(v["token"]["claude"]["toplam"]), "birim gomulmedi"


@sinama("durum_ve_deneme")
def _():
    temizle()
    yaz(os.path.join(KOK, ".tenetbrain", "DURUM.md"), "---\nrevizyon: 4\n---\n# Durum\n- F2 bitti\n- Yargı ayrıntısı %s\n"
        "- F2: Codex denemesi bekliyor (yarin)\n" % HUKUK_IZ)
    yaz(os.path.join(KOK, "acik-kaynak", "hata-kuyrugu.tsv"), "zaman\tarac\n1\ta\n2\tb\n")
    yaz(os.path.join(KOK, "yedekler", "doktor-son.txt"), "tenetbrain doktor 2026-12-09T03:00:00+03:00\n- kanca eksik\n")
    v, j, html = uret()
    p = v["projeler"][0]
    assert p["revizyon"] == 4 and "F2 bitti" in p["durum"], "DURUM ozeti: %s" % p
    assert HUKUK_IZ not in j and "Yargı" not in p["durum"], "hukuk satiri DURUM ozetine girdi"
    assert len(p["durum"]) <= 300, "DURUM ozeti 300'u asti"
    assert v["hata_kuyrugu"] == 2, "kuyruk sayisi: %s" % v["hata_kuyrugu"]
    assert v["doktor"]["bulgu"] == ["kanca eksik"], "doktor: %s" % v["doktor"]
    assert len(v["codex_denemeleri"]) == 1, "deneme: %s" % v["codex_denemeleri"]


@sinama("codex_f7_bulgulari")
def _():
    temizle()
    mk = os.path.join(KOK, ".tenetbrain", "makbuz")
    yaz(os.path.join(mk, "20261209-010000-claude.md"), "arac: claude\nzaman: 2026-12-09T01:00:00+03:00\n"
        "gizlilik: ozel\nozet: GIZLIMAKBUZ_1 ozel is\n")
    yaz(os.path.join(mk, "20261209-010100-codex.md"), "arac: codex\nzaman: 2026-12-09T01:01:00+03:00\n"
        "gizlilik: disari-yok\nozet: GIZLIMAKBUZ_2 disari is\n")
    yaz(os.path.join(mk, "20261209-010200-agy.md"), "arac: agy\nzaman: 2026-12-09T01:02:00+03:00\nozet: acik makbuz\n")
    yaz(os.path.join(KOK, ".tenetbrain", "DURUM.md"), "# Durum\n- acik satir\n- <!-- gizli --> GIZLIMADDE_1\n"
        "  GIZLIDEVAM_1 devam satiri\n- son satir\n")
    pdir = os.path.join(gecici, "gizliproje")
    yaz(os.path.join(pdir, ".tenetbrain", "DURUM.md"), "---\ngizlilik: ozel\n---\n# Durum\n- GIZLIDURUM_1\n"
        "- F9: Codex denemesi bekliyor GIZLIDURUM_2\n")
    sirli = os.path.join(gecici, "sirli")
    yaz(os.path.join(sirli, ".tenetbrain", "makbuz", "20261209-020000-claude.md"),
        "arac: claude\nzaman: 2026-12-09T02:00:00+03:00\nozet: sirli proje isi\n")
    yaz(os.path.join(KOK, "projeler.tsv"), "ad\tyol\tprofil\teklenme\ngizli\t%s\tx\ty\nproje-%s\t%s\tx\ty\n"
        % (pdir, SIR, sirli))
    satirlar = [
        {"timestamp": "2026-12-09T00:50:48.995Z", "type": "session_meta", "payload": {"cwd": "/Users/x/p", "id": "r"}},
        {"timestamp": "2026-12-09T00:51:00.000Z", "type": "event_msg", "payload": {
            "type": "user_message", "message": "usage limit bilgisini acikla, usage_limit_exceeded nedir"}},
        {"timestamp": "2026-12-09T00:52:00.000Z", "type": "event_msg", "payload": {
            "type": "token_count", "rate_limits": {"primary": {"used_percent": 10}}}},
        {"timestamp": "2026-12-09T00:53:00.000Z", "type": "event_msg", "payload": {
            "type": "token_count", "rate_limits": {"primary": {"used_percent": 85}}}},
    ]
    yaz(os.path.join(CODEX, "sessions", "2026", "12", "09", "rollout-r.jsonl"),
        "\n".join(json.dumps(x) for x in satirlar) + "\n")
    v, j, html = uret()
    for metin, ad in ((j, "veri"), (html, "sayfa")):
        for iz in ("GIZLIMAKBUZ_1", "GIZLIMAKBUZ_2", "GIZLIMADDE_1", "GIZLIDEVAM_1", "GIZLIDURUM_1", "GIZLIDURUM_2", SIR):
            assert iz not in metin, "%s %s icinde" % (iz, ad)
    assert "acik makbuz" in j, "acik makbuz kayboldu"
    tenetbrain = next(p for p in v["projeler"] if p["ad"] == "TenetBrain")
    assert "acik satir" in tenetbrain["durum"] and "son satir" in tenetbrain["durum"], "DURUM ozeti: %s" % tenetbrain["durum"]
    assert v["codex_denemeleri"] == [], "gizli DURUM'dan deneme cikti: %s" % v["codex_denemeleri"]
    assert v["codex_limit"]["durum"] == "açık", "kullanici metni limit sayildi: %s" % v["codex_limit"]
    assert v["codex_limit"]["kullanim"]["yuzde"] == 85, "en yeni oran secilmedi: %s" % v["codex_limit"]["kullanim"]


@sinama("f10_bulgulari")
def _():
    temizle()
    yaz(os.path.join(KOK, ".tenetbrain", "DURUM.md"), "---\ngizlilik: hassas\n---\n# Durum\n- hassas satir\n")
    oturum("m1", "TENETBRAIN · DAL · kucuk pencere", "/Users/x/TenetBrain", 3, sayac={"mesaj": 4, "son_kullanim": 100000})
    yol = os.path.join(OTUR, "a", "b", "local_m1.json")
    d = json.load(open(yol)); d["model"] = "claude-haiku-5-5"; yaz(yol, json.dumps(d))
    v, j, html = uret()
    tenetbrain = next(p for p in v["projeler"] if p["ad"] == "TenetBrain")
    assert "hassas" in tenetbrain["durum"] and "tam metin verilmez" in tenetbrain["durum"], "hassas etiketi aktarilmadi: %s" % tenetbrain["durum"]
    m1 = [x for x in v["sohbetler"] if "kucuk pencere" in x["baslik"]][0]
    assert m1["baglam_yuzde"] == 50.0, "model penceresi kullanilmadi: %s" % m1["baglam_yuzde"]
    assert panel.zaman_coz("2026-12-09T03:00:00+03:00") == panel.zaman_coz("2026-12-09T00:00:00Z"), "saat dilimi kaydi"
    assert panel.zaman_coz("2026-12-09T00:00:00.250Z") - panel.zaman_coz("2026-12-09T00:00:00Z") == 0.25, "kesir"
    assert panel.zaman_coz("bozuk") is None, "bozuk zaman"


@sinama("komut_satiri")
def _():
    temizle()
    ortam = dict(os.environ, **ORTAM)
    for k in (["veri"], ["sayfa"], ["yayinla"]):
        r = subprocess.run([PY, PANEL] + k, capture_output=True, text=True, env=ortam, timeout=120)
        assert r.returncode == 0, "%s cikis %d: %s" % (k[0], r.returncode, r.stderr[-300:])
    assert os.path.isfile(os.path.join(KOK, "panel", "uretilen", "index.html")), "index.html yok"
    assert "YENI" in r.stdout, "slug yokken yeni yayin yonergesi yok"
    yaz(os.path.join(KOK, "panel", "artifact.json"), json.dumps({"slug": "abc"}))
    r = subprocess.run([PY, PANEL, "kaydet", "v9"], capture_output=True, text=True, env=ortam)
    assert r.returncode == 0 and json.load(open(os.path.join(KOK, "panel", "artifact.json")))["surum"] == "v9", "kaydet"


shutil.rmtree(gecici, ignore_errors=True)
print("SONUC %d / %d" % (sum(SONUC), len(SONUC)))
sys.exit(0 if all(SONUC) else 1)
