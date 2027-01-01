#!/usr/bin/python3
"""TenetBrain paneli v2 (F7, F9): tek bakista projeler, sohbetler, token ve limitler, son isler, uyarilar;
v2: gorevler (acik, geciken), projeler arasi aktif konular, son 10 sohbet izi basligi.

Kullanim:
  panel.py veri [--tazele]     panel/uretilen/veri.json (git disi). --tazele once `sayac.py gun --sessiz` cagirir.
  panel.py sayfa               veri.json'u panel/sablon.html'e gomer: panel/uretilen/index.html
  panel.py yayinla [--tazele]  veri + sayfa, sonra Claude oturumunun yapacagi artifact cagrisini yazar
  panel.py kaydet <surum>      yayindan sonra panel/artifact.json'a yeni surumu yazar

Gizlilik: sohbet metni okunmaz; yalniz baslik, zaman, sayi. Hukuk izli her sey yalniz "hukuk" toplami olur;
her metin tenetbrain_ortak.cikis_suz suzgecinden (arac "panel": disari sayilir) gecer. Yollar TENETBRAIN_* ile degisir.
Yalniz standart kutuphane, /usr/bin/python3 3.9.
"""
import datetime
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

BURADA = os.path.dirname(os.path.abspath(__file__))


def _yukle(ad, dosya):
    spec = importlib.util.spec_from_file_location(ad, os.path.join(BURADA, dosya))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ortak = _yukle("tenetbrain_ortak_panel", "tenetbrain_ortak.py")
sayac = _yukle("sayac_panel", "sayac.py")
gorev = _yukle("gorev_panel", "gorev.py")
iz = _yukle("iz_panel", "iz.py")

ARACLAR = ("claude", "codex", "agy", "gemini")
SUZ = {"arac": "panel", "hedef": "baglam"}
GUN_SN = 86400
SON_IS_ADET = 20
GOREV_ADET = 30
KONU_ADET = 60


# ---------------------------------------------------------------- yollar
def yollar():
    y = sayac.yollar()
    ev = os.path.expanduser
    kok = y["kok"]
    y.update({
        "panel": os.path.join(kok, "panel"),
        "uretilen": os.path.join(kok, "panel", "uretilen"),
        "sablon": os.path.join(kok, "panel", "sablon.html"),
        "artifact": os.path.join(kok, "panel", "artifact.json"),
        "projeler_tsv": os.path.join(kok, "projeler.tsv"),
        "kuyruk": os.path.join(kok, "acik-kaynak", "hata-kuyrugu.tsv"),
        "doktor": os.path.join(kok, "yedekler", "doktor-son.txt"),
        "kontrol": os.path.join(kok, "yedekler", "kontrol-son.txt"),
        "oturum_sayac": os.path.join(kok, "yedekler", "sayac", "oturum"),
        "agy": os.environ.get("TENETBRAIN_AGY_DIR") or ev("~/.gemini/antigravity-cli"),
    })
    return y


# ---------------------------------------------------------------- yardimcilar
GIZLI_ETIKET = ("ozel", "disari-yok")


def suz(metin, uzunluk=None, ek=None):
    """Panelden gecen her metin: suzgec + tek satir + kisaltma. Hukuk ya da ozel ise ''.
    ek: kaynagin gizlilik/dis bilgisi (cikis_suz baglamina eklenir)."""
    m = ortak.cikis_suz(str(metin or ""), dict(SUZ, **(ek or {})))
    m = " ".join(m.split())
    if uzunluk and len(m) > uzunluk:
        m = m[: uzunluk - 1].rstrip() + "…"
    return m


def hukuk_proje(ad):
    """Proje anahtari hukuk mu (sayac eski onbellekte ~/OzelArsiv'i 'OzelArsiv' adiyla tutmus olabilir)."""
    ad = str(ad or "")
    duz = re.sub(r"[-_.]+", " ", ad)  # hata 17: ad da icerik gibi suzulur (ornek "x-dilekce", "hukuk sitesi")
    return ad == "OzelArsiv" or "hukuk" in ortak.katla(ad) or ortak.hukuk_icerik_mu(ad, duz)


def oku(yol):
    try:
        with open(yol, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def json_oku(yol):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def iso(t):
    if t is None:
        return None
    return datetime.datetime.fromtimestamp(t).isoformat(timespec="seconds")


ISO_DESEN = re.compile(r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2})(\.\d+)?(Z|z|[+-]\d{2}:?\d{2})?$")


def zaman_coz(s):
    """ISO metni (Z ya da +03:00) ya da sayi (sn/ms) -> epoch sn."""
    if s is None or s == "":
        return None
    if isinstance(s, (int, float)) or (isinstance(s, str) and s.isdigit()):
        v = float(s)
        return v / 1000.0 if v > 1e11 else v
    m = ISO_DESEN.match(str(s).strip())
    if not m:
        return None
    try:
        d = datetime.datetime.strptime(m.group(1).replace(" ", "T"), "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None
    kesir = float("0" + m.group(2)) if m.group(2) else 0.0
    dilim = m.group(3)
    if dilim and dilim not in ("Z", "z"):
        isaret = 1 if dilim[0] == "+" else -1
        sa, dk = int(dilim[1:3]), int(dilim[-2:])
        fark = datetime.timedelta(hours=sa, minutes=dk) * isaret
    else:
        fark = datetime.timedelta(0)   # Z ya da dilimsiz: UTC (Codex ve sayac kaynaklari UTC yazar)
    return (d - fark).replace(tzinfo=datetime.timezone.utc).timestamp() + kesir


# ---------------------------------------------------------------- projeler
def proje_listesi():
    """projeler.tsv satirlari + TenetBrain kokunun kendisi. Hukuk yollari yalniz sayilir."""
    y = yollar()
    liste, hukuk = [], 0
    gorulen = set()
    adaylar = [("TenetBrain", y["kok"])]
    for i, satir in enumerate((oku(y["projeler_tsv"]) or "").splitlines()):
        parca = satir.split("\t")
        if i == 0 and parca[:1] == ["ad"]:
            continue
        if len(parca) >= 2 and parca[1].strip():
            adaylar.append((parca[0].strip(), os.path.expanduser(parca[1].strip())))
    for ad, yol in adaylar:
        gercek = os.path.realpath(yol)
        if gercek in gorulen:
            continue
        gorulen.add(gercek)
        if ortak.hukuk_mu(ad, yol, gercek):
            hukuk += 1
            continue
        liste.append((ad, gercek))
    return liste, hukuk


def makbuzlar(yol):
    """<proje>/.tenetbrain/makbuz/*.md -> [{arac, zaman, ozet}] (yeniden eskiye)."""
    d = os.path.join(yol, ".tenetbrain", "makbuz")
    sonuc = []
    for f in glob.glob(os.path.join(d, "*.md")):
        metin = oku(f) or ""
        alan = {}
        for s in metin.splitlines():
            if ":" in s:
                a, v = s.split(":", 1)
                alan.setdefault(a.strip().lower(), v.strip())
        t = zaman_coz(alan.get("zaman"))
        if t is None:
            try:
                t = os.path.getmtime(f)
            except OSError:
                continue
        giz = ortak.gizlilik_etiketi(alan.get("gizlilik"))
        ozet = alan.get("ozet", "")
        if giz in GIZLI_ETIKET:
            ozet = "(gizli kayıt)"   # kaynak gizliligi ozetten once uygulanir
        else:
            ozet = suz(ozet, 200, {"gizlilik": giz, "dis": alan.get("kaynak") == "dis"}) or ("(gizli kayıt)" if ozet else "")
        sonuc.append({"arac": (alan.get("arac") or "bilinmiyor").lower(), "t": t, "ozet": ozet})
    sonuc.sort(key=lambda m: m["t"], reverse=True)
    return sonuc


def durum_dosyasi(yol):
    for aday in (os.path.join(yol, ".tenetbrain", "DURUM.md"), os.path.join(yol, "DURUM.md")):
        if os.path.isfile(aday):
            return aday
    return None


def revizyon(metin):
    meta, _ = ortak.on_bilgi(metin or "")
    try:
        return int(str(meta.get("revizyon") or "0").strip())
    except ValueError:
        return 0


def durum_ozeti(govde, uzunluk=300, ek=None):
    """DURUM govdesinin ilk `uzunluk` karakteri; suzgec satir satir uygulanir, reddedilen satir duser.
    ek: on bilginin gizlilik etiketi (hassas da suzgece aktarilir)."""
    parcalar = []
    for s in (govde or "").splitlines():
        v = suz(s.lstrip("#-* "), None, ek)
        if v:
            parcalar.append(v)
        if sum(len(x) + 3 for x in parcalar) > uzunluk:
            break
    metin = " · ".join(parcalar)
    return metin if len(metin) <= uzunluk else metin[: uzunluk - 1].rstrip() + "…"


def projeler_topla():
    liste, hukuk = proje_listesi()
    projeler, isler, denemeler = [], [], []
    for ad, yol in liste:
        dy = durum_dosyasi(yol)
        metin = oku(dy) if dy else None
        meta, govde = ortak.on_bilgi(metin or "")
        giz = ortak.gizlilik_etiketi(meta.get("gizlilik"))
        ek = {"gizlilik": giz} if giz else None
        if giz in GIZLI_ETIKET:
            govde = ""          # gizli DURUM: ozet ve deneme satiri cikmaz
        govde = ortak.gizli_maddeleri_at(govde or "")
        mb = makbuzlar(yol)
        for m in mb:
            isler.append({"arac": m["arac"], "t": m["t"], "proje": ad, "tur": "makbuz", "ozet": m["ozet"]})
        for s in (govde or "").splitlines():
            k = ortak.katla(s)
            if "codex" in k and "deneme" in k and "bekl" in k:
                v = suz(s.lstrip("-* "), 200, ek)
                if v:
                    denemeler.append({"proje": ad, "metin": v})
        projeler.append({
            "ad": suz(ad, 60) or "adsiz",
            "durum": durum_ozeti(govde, 300, ek),
            "durum_var": bool(metin),
            "revizyon": revizyon(metin),
            "durum_zaman": iso(os.path.getmtime(dy)) if dy else None,
            "son_makbuz": iso(mb[0]["t"]) if mb else None,
            "makbuz_sayisi": len(mb),
        })
    return projeler, hukuk, isler, denemeler


# ---------------------------------------------------------------- sohbetler (masaustu oturumlari)
def oturum_dosyalari(simdi, pencere=GUN_SN):
    kok = yollar()["oturumlar"]
    sonuc = []
    for f in glob.glob(os.path.join(kok, "*", "*", "local_*.json")):
        try:
            if os.path.getmtime(f) >= simdi - pencere - 3600:
                sonuc.append(f)
        except OSError:
            pass
    return sonuc


def sohbetler_topla(simdi):
    y = yollar()
    liste, hukuk, isler = [], 0, []
    ayar = sayac.ayar_oku()
    for f in oturum_dosyalari(simdi):
        d = json_oku(f)
        if not isinstance(d, dict) or d.get("recordKind") not in (None, "ccd"):
            continue
        son = zaman_coz(d.get("lastActivityAt")) or zaman_coz(d.get("createdAt"))
        if son is None or son < simdi - GUN_SN:
            continue
        cwd = str(d.get("cwd") or d.get("originCwd") or "")
        proje = sayac.proje_adi(cwd)
        baslik_ham = str(d.get("title") or "")
        if hukuk_proje(proje) or hukuk_proje(baslik_ham):
            hukuk += 1
            continue
        baslik = suz(baslik_ham, 80)
        if baslik_ham and not baslik:
            hukuk += 1          # suzgec reddetti: ad ve metin yok, yalniz sayi
            continue
        cli = d.get("cliSessionId") or ""
        sy = json_oku(os.path.join(y["oturum_sayac"], cli + ".json")) if cli else None
        sy = sy if isinstance(sy, dict) else {}
        kullanim = sy.get("son_kullanim")
        oran = None
        if isinstance(kullanim, (int, float)) and kullanim > 0:
            model = sy.get("model") or d.get("model")
            oran = round(100.0 * kullanim / sayac.baglam_tavani(kullanim, ayar, model), 1)
        kayit = {
            "baslik": baslik or "(başlıksız)",
            "rol": sayac.rol_bul(baslik_ham),
            "proje": suz(proje, 40) or "bilinmiyor",
            "son_etkinlik": iso(son),
            "bosta_dk": max(0, int((simdi - son) // 60)),
            "mesaj": sy.get("mesaj") if isinstance(sy.get("mesaj"), int) else None,
            "baglam_yuzde": oran,
            "devir_uyari": bool(sy.get("uyari60")) or (oran is not None and oran >= 60),
            "arsiv": bool(d.get("isArchived")),
            "model": suz(d.get("model"), 30),
        }
        liste.append(kayit)
        isler.append({"arac": "claude", "t": son, "proje": kayit["proje"], "tur": "oturum", "ozet": kayit["baslik"]})
    liste.sort(key=lambda k: k["son_etkinlik"] or "", reverse=True)
    return liste, hukuk, isler


# ---------------------------------------------------------------- codex
LIMIT_DESEN = re.compile(r"try again at ([A-Za-z]{3,9} \d{1,2}(?:st|nd|rd|th)?, \d{4},? \d{1,2}:\d{2} ?[AP]M)", re.I)


def limit_zamani(metin):
    m = LIMIT_DESEN.search(metin or "")
    if not m:
        return None
    s = re.sub(r"(\d)(st|nd|rd|th)", r"\1", m.group(1)).replace(",", "")
    s = " ".join(s.split())
    for bicim in ("%b %d %Y %I:%M %p", "%B %d %Y %I:%M %p", "%b %d %Y %I:%M%p"):
        try:
            return datetime.datetime.strptime(s, bicim).timestamp()
        except ValueError:
            pass
    return None


def codex_topla(simdi, gun=7):
    """Codex oturumlari: proje, zaman, model, limit durumu. Mesaj metni okunmaz (yalniz hata alani)."""
    kok = yollar()["codex"]
    dosyalar = []
    for f in glob.glob(os.path.join(kok, "**", "*.jsonl"), recursive=True):
        try:
            mt = os.path.getmtime(f)
        except OSError:
            continue
        if mt >= simdi - gun * GUN_SN:
            dosyalar.append((mt, f))
    dosyalar.sort(reverse=True)
    isler, son_limit, hukuk = [], None, 0
    oran, oran_t = None, 0
    for mt, f in dosyalar[:200]:
        cwd, model, hata_t, hata_yen = "", "", None, None
        try:
            h = open(f, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with h:
            for i, satir in enumerate(h):
                if i == 0 or '"turn_context"' in satir[:200]:
                    try:
                        d = json.loads(satir)
                    except ValueError:
                        continue
                    p = d.get("payload") if isinstance(d, dict) else None
                    if isinstance(p, dict):
                        cwd = cwd or str(p.get("cwd") or "")
                        model = model or str(p.get("model") or "")
                elif "usage_limit_exceeded" in satir or "usage limit" in satir:
                    try:
                        d = json.loads(satir)
                    except ValueError:
                        continue
                    if not limit_olayi_mi(d):
                        continue        # kullanici metninde gecen "usage limit" limit sayilmaz
                    t = zaman_coz(d.get("timestamp")) or mt
                    p_ = d.get("payload") or {}
                    hata_t, hata_yen = t, limit_zamani(json.dumps(p_.get("error") or p_.get("codex_error_info") or p_, ensure_ascii=False))
                elif '"rate_limits"' in satir and '"used_percent"' in satir:
                    try:
                        d = json.loads(satir)
                        rl = d["payload"]["rate_limits"]
                        pr = rl.get("primary") or {}
                        if isinstance(pr, dict) and pr.get("used_percent") is not None:
                            tz = zaman_coz(d.get("timestamp")) or mt
                            if oran is None or tz >= oran_t:
                                oran_t = tz
                                oran = {"yuzde": pr.get("used_percent"), "zaman": iso(tz)}
                    except Exception:
                        pass
        proje = sayac.proje_adi(cwd)
        if hata_t and (son_limit is None or hata_t > son_limit["t"]):
            son_limit = {"t": hata_t, "yenilenme": hata_yen}
        if hukuk_proje(proje):
            hukuk += 1
            continue
        isler.append({"arac": "codex", "t": mt, "proje": suz(proje, 40) or "bilinmiyor", "tur": "oturum",
                      "ozet": "Codex oturumu" + (" (" + suz(model, 30) + ")" if model else "")
                      + (": kullanım limiti" if hata_t else "")})
    limit = {"durum": "kayıt yok", "son_ileti": None, "yenilenme": None, "kullanim": oran}
    if son_limit:
        yen = son_limit["yenilenme"]
        limit.update({"son_ileti": iso(son_limit["t"]), "yenilenme": iso(yen),
                      "durum": "limitte" if (yen is None or yen > simdi) else "açıldı"})
    elif dosyalar:
        limit["durum"] = "açık"
    return isler, limit, hukuk


def limit_olayi_mi(d):
    """Yalniz gercek hata olayi: event_msg/error turu ya da codex_error_info alani; kullanici ve model metni degil."""
    if not isinstance(d, dict):
        return False
    p = d.get("payload")
    if not isinstance(p, dict):
        return False
    tur = str(p.get("type") or "")
    if tur in ("user_message", "agent_message", "message", "agent_reasoning", "reasoning",
               "function_call", "function_call_output", "custom_tool_call", "custom_tool_call_output"):
        return False
    if tur in ("error", "stream_error") or "error" in tur:
        return True
    return any(k in p for k in ("codex_error_info", "error_info", "error"))


# ---------------------------------------------------------------- agy ve gemini
def agy_topla(simdi, gun=7):
    """~/.gemini/antigravity-cli/history.jsonl: yalniz zaman, calisma klasoru, tur. Metin alani okunmaz."""
    yol = os.path.join(yollar()["agy"], "history.jsonl")
    isler, hukuk, gorulen = [], 0, set()
    for satir in reversed((oku(yol) or "").splitlines()):
        try:
            d = json.loads(satir)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        t = zaman_coz(d.get("timestamp"))
        if t is None or t < simdi - gun * GUN_SN:
            continue
        kimlik = d.get("conversationId") or t
        if kimlik in gorulen:
            continue
        gorulen.add(kimlik)
        proje = sayac.proje_adi(d.get("workspace"))
        if hukuk_proje(proje):
            hukuk += 1
            continue
        tur = suz(d.get("type"), 30)
        isler.append({"arac": "agy", "t": t, "proje": suz(proje, 40) or "bilinmiyor", "tur": "oturum",
                      "ozet": "Antigravity konuşması" + (" (" + tur + ")" if tur else "")})
    return isler, hukuk


# ---------------------------------------------------------------- token
def sade(t):
    t = t if isinstance(t, dict) else {}
    return {a: int(t.get(a) or 0) for a in sayac.ALANLAR + ("birim",)}


def topla_ekle(hedef, kaynak):
    for a in hedef:
        hedef[a] += int(kaynak.get(a) or 0)


def hukuk_katla(sozluk):
    """{proje: toplam} icinde hukuk izli anahtarlari tek 'hukuk' toplamina indirger."""
    sonuc = {}
    for ad, t in (sozluk or {}).items():
        anahtar = "hukuk" if hukuk_proje(ad) else (suz(ad, 40) or "hukuk")
        hedef = sonuc.setdefault(anahtar, sade({}))
        topla_ekle(hedef, sade(t))
    return sonuc


TAZELE_HATASI = []


def token_topla(tarih, tazele=False):
    del TAZELE_HATASI[:]
    if tazele:
        try:
            subprocess.run([sys.executable, os.path.join(BURADA, "sayac.py"), "gun", "--tarih", tarih, "--sessiz"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=600)
        except (subprocess.TimeoutExpired, OSError):
            TAZELE_HATASI.append("sayac tazeleme zaman asimi; onbellekteki veri kullanildi")
    bugun = sayac.onbellek_oku(tarih)
    hafta = []
    for i in range(6, -1, -1):
        g = sayac.tarih_kaydir(tarih, -i)
        v = bugun if i == 0 else sayac.onbellek_oku(g)
        c = (v or {}).get("claude") or {}
        cx = (v or {}).get("codex") or {}
        hafta.append({"tarih": g, "var": bool(v), "claude": sade(c.get("toplam")),
                      "codex": {k: int(cx.get(k) or 0) for k in ("girdi", "onbellekli_girdi", "cikti", "akil_cikti", "oturum")}})
    if not bugun:
        return {"tarih": tarih, "var": False, "hafta": hafta}
    c = bugun.get("claude") or {}
    proje_rol = {}
    for ad, roller in (c.get("proje_rol") or {}).items():
        if hukuk_proje(ad):
            continue                       # hukuk: rol kirilimi yok, yalniz toplam
        proje_rol[suz(ad, 40) or "?"] = {suz(r, 20) or "?": sade(t) for r, t in (roller or {}).items()}
    hafta_toplam = sade({})
    for h in hafta:
        topla_ekle(hafta_toplam, h["claude"])
    return {
        "tarih": tarih,
        "var": True,
        "uretim": bugun.get("uretim"),
        "birim_tanimi": bugun.get("birim_tanimi"),
        "claude": {
            "toplam": sade(c.get("toplam")),
            "kaynak": {k: sade(v) for k, v in (c.get("kaynak") or {}).items()},
            "proje": hukuk_katla(c.get("proje")),
            "rol": {suz(k, 20) or "?": sade(v) for k, v in (c.get("rol") or {}).items()},
            "proje_rol": proje_rol,
        },
        "codex": {k: int((bugun.get("codex") or {}).get(k) or 0)
                  for k in ("girdi", "onbellekli_girdi", "cikti", "akil_cikti", "oturum")},
        "agy": {"durum": suz((bugun.get("agy") or {}).get("durum"), 40) or "kayıt yok"},
        "anomali": len(bugun.get("anomali") or []),
        "hafta": hafta,
        "hafta_claude": hafta_toplam,
    }


# ---------------------------------------------------------------- uyarilar
def uyarilar_topla(token, sohbetler, limit, denemeler):
    y = yollar()
    u = []
    dok = oku(y["doktor"])
    doktor = {"zaman": None, "bulgu": [], "var": dok is not None}
    if dok:
        satirlar = dok.splitlines()
        if satirlar and satirlar[0].startswith("tenetbrain doktor"):
            doktor["zaman"] = satirlar[0].replace("tenetbrain doktor", "").strip()
        doktor["bulgu"] = [v for v in (suz(s[2:], 160) for s in satirlar if s.startswith("- ")) if v]
    for b in doktor["bulgu"]:
        u.append({"tur": "doktor", "duzey": "yuksek", "metin": b})
    kon = oku(y["kontrol"])
    if kon:
        for s in kon.splitlines()[1:]:
            v = suz(s.lstrip("- "), 160)
            if v and v != "temiz":
                u.append({"tur": "kontrol", "duzey": "orta", "metin": v})
    kuyruk_metin = oku(y["kuyruk"]) or ""
    satirlar = [s for s in kuyruk_metin.splitlines() if s.strip()]
    if satirlar and satirlar[0].startswith("zaman\t"):
        satirlar = satirlar[1:]
    kuyruk = len(satirlar)
    if kuyruk:
        u.append({"tur": "hata", "duzey": "orta", "metin": "Hata kuyruğunda %d kayıt bekliyor" % kuyruk})
    butce = []
    if token.get("var"):
        ayar = sayac.ayar_oku()
        for ad, t in sorted(token["claude"]["proje"].items()):
            if ad == "hukuk":
                continue
            sinir = sayac.proje_butcesi(ad, ayar)
            if isinstance(sinir, (int, float)) and sinir > 0 and t["birim"] > sinir:
                oran = round(100.0 * t["birim"] / sinir)
                butce.append({"proje": ad, "birim": t["birim"], "sinir": sinir, "yuzde": oran})
                u.append({"tur": "bütçe", "duzey": "yuksek",
                          "metin": "%s günlük bütçenin %%%d'inde" % (ad, oran)})
        if token.get("anomali"):
            u.append({"tur": "sayaç", "duzey": "dusuk", "metin": "Bugün %d sayaç anomalisi" % token["anomali"]})
    else:
        u.append({"tur": "sayaç", "duzey": "orta", "metin": "Bugünün sayaç önbelleği yok (sayac.py gun)"})
    for s in sohbetler:
        if s["devir_uyari"] and not s["arsiv"]:
            u.append({"tur": "devir", "duzey": "orta",
                      "metin": "%s bağlam %s; devir zamanı" % (s["baslik"], ("%%%s" % s["baglam_yuzde"]) if s["baglam_yuzde"] is not None else "eşikte")})
    if limit.get("durum") == "limitte":
        u.append({"tur": "codex", "duzey": "yuksek",
                  "metin": "Codex kullanım limitinde" + (", yenilenme " + limit["yenilenme"] if limit.get("yenilenme") else "")})
    for d in denemeler:
        u.append({"tur": "deneme", "duzey": "dusuk", "metin": "%s: %s" % (d["proje"], d["metin"])})
    for m in TAZELE_HATASI:
        u.append({"tur": "sayaç", "duzey": "orta", "metin": "Sayaç tazeleme zaman aşımı; önbellekteki veri gösteriliyor"})
        break
    return u, doktor, kuyruk, butce


# ---------------------------------------------------------------- v2: gorevler, konular, sohbet izi
def gorevler_topla():
    """Acik gorevler (gecikme nedeniyle) ve geciken sayisi. Suzgecte bos kalan alan satiri dusurur."""
    acik, geciken = [], 0
    for g in gorev.gorev_oku():
        if g.get("durum") not in gorev.ACIK_DURUMLAR:
            continue
        baslik = suz(g.get("baslik"), 120)
        proje = suz(g.get("proje"), 40)
        if not baslik or not proje:
            continue
        neden = gorev.gecikme_nedeni(g)
        geciken += 1 if neden else 0
        acik.append({"kimlik": suz(g.get("kimlik"), 10), "proje": proje, "baslik": baslik,
                     "durum": g.get("durum"), "siradaki": suz(g.get("siradaki"), 120),
                     "son_tarih": g.get("son_tarih") or None, "sahip": suz(g.get("sahip"), 30),
                     "gecikme": suz(neden, 60)})
    acik.sort(key=lambda g: (not g["gecikme"], g["son_tarih"] or "9999"))
    return {"acik": acik[:GOREV_ADET], "acik_sayi": len(acik), "geciken": geciken}


def konular_topla():
    sonuc = []
    for k in gorev.konu_aktif()[:KONU_ADET]:
        konu = suz(k.get("konu"), 140)
        if not konu:
            continue
        sonuc.append({"tarih": k.get("tarih"), "konu": konu, "projeler": suz(k.get("projeler"), 80),
                      "sonraki": suz(k.get("sonraki"), 140)})
    return sonuc


def sohbet_izi_topla():
    sonuc = []
    for i in iz.son_izler(10):
        baslik = suz(i.get("baslik"), 100)
        if not baslik:
            continue
        sonuc.append({"zaman": suz(i.get("zaman"), 12), "arac": suz(i.get("arac"), 10),
                      "proje": suz(i.get("proje"), 40), "baslik": baslik})
    return sonuc


# ---------------------------------------------------------------- veri
def veri_uret(tazele=False, simdi=None):
    simdi = time.time() if simdi is None else simdi
    tarih = time.strftime("%Y-%m-%d", time.localtime(simdi))
    projeler, h_proje, isler_m, denemeler = projeler_topla()
    sohbetler, h_sohbet, isler_c = sohbetler_topla(simdi)
    isler_x, limit, h_codex = codex_topla(simdi)
    isler_a, h_agy = agy_topla(simdi)
    token = token_topla(tarih, tazele)
    uyarilar, doktor, kuyruk, butce = uyarilar_topla(token, sohbetler, limit, denemeler)
    gorevler = gorevler_topla()
    if gorevler["geciken"]:
        uyarilar.append({"tur": "görev", "duzey": "orta", "metin": "%d görev gecikti" % gorevler["geciken"]})
    hepsi = []
    for i in isler_m + isler_c + isler_x + isler_a:
        ozet = suz(i["ozet"], 160)
        if not ozet:
            continue
        hepsi.append({"arac": i["arac"], "zaman": iso(i["t"]), "t": i["t"], "proje": suz(i["proje"], 40) or "bilinmiyor",
                      "tur": i["tur"], "ozet": ozet})
    hepsi.sort(key=lambda i: i["t"], reverse=True)
    arac_son = {}
    for a in ARACLAR:
        ilk = next((i for i in hepsi if i["arac"] == a), None)
        arac_son[a] = {k: v for k, v in ilk.items() if k != "t"} if ilk else None
    son_isler = [{k: v for k, v in i.items() if k != "t"} for i in hepsi[:SON_IS_ADET]]
    return {
        "surum": 2,
        "uretim": iso(simdi),
        "tarih": tarih,
        "projeler": projeler,
        "sohbetler": sohbetler,
        "token": token,
        "codex_limit": limit,
        "arac_son": arac_son,
        "son_isler": son_isler,
        "uyarilar": uyarilar,
        "doktor": doktor,
        "hata_kuyrugu": kuyruk,
        "butce": butce,
        "codex_denemeleri": denemeler,
        "gorevler": gorevler,
        "konular": konular_topla(),
        "sohbet_izi": sohbet_izi_topla(),
        "hukuk": {"proje": h_proje, "sohbet": h_sohbet, "codex": h_codex, "agy": h_agy},
    }


def yaz_atomik(yol, metin):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        f.write(metin)
    os.replace(gecici, yol)


def sayfa_uret(veri):
    sablon = oku(yollar()["sablon"])
    if sablon is None:
        raise SystemExit("sablon yok: " + yollar()["sablon"])
    gomulu = json.dumps(veri, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return sablon.replace("/*VERI*/null", gomulu, 1)


# ---------------------------------------------------------------- komutlar
def komut_veri(argv):
    veri = veri_uret(tazele="--tazele" in argv)
    yol = os.path.join(yollar()["uretilen"], "veri.json")
    yaz_atomik(yol, json.dumps(veri, ensure_ascii=False, indent=1) + "\n")
    print("veri: %s (%d proje, %d sohbet, %d is, %d uyari, %d gorev, %d konu, %d iz)" % (
        yol, len(veri["projeler"]), len(veri["sohbetler"]), len(veri["son_isler"]), len(veri["uyarilar"]),
        veri["gorevler"]["acik_sayi"], len(veri["konular"]), len(veri["sohbet_izi"])))
    return 0


def komut_sayfa(argv):
    y = yollar()
    veri = json_oku(os.path.join(y["uretilen"], "veri.json"))
    if not isinstance(veri, dict):
        print("once: panel.py veri", file=sys.stderr)
        return 2
    yol = os.path.join(y["uretilen"], "index.html")
    yaz_atomik(yol, sayfa_uret(veri))
    print("sayfa: " + yol)
    return 0


def komut_yayinla(argv):
    if komut_veri(argv) or komut_sayfa(argv):
        return 1
    y = yollar()
    a = json_oku(y["artifact"]) or {}
    sayfa = os.path.join(y["uretilen"], "index.html")
    if not a.get("slug"):
        print("YENI: mcp__claude-artifacts__publish_files files=[{as:index.html, path:%s}] "
              "title='TenetBrain paneli' icon=chart; sonra panel/artifact.json'a slug yaz" % sayfa)
        return 0
    print("Claude oturumu icin (paylasma yapma, read degerini koru):")
    print("1) mcp__claude-artifacts__get_artifact slug=%s  -> version, read" % a["slug"])
    print("2) mcp__claude-artifacts__publish_files slug=%s base_version=<version> "
          "files=[{as:index.html, path:%s}]  (read owner degilse shared_live=<read>)" % (a["slug"], sayfa))
    print("3) /usr/bin/python3 %s kaydet <yeni version>" % os.path.abspath(__file__))
    return 0


def komut_kaydet(argv):
    if len(argv) != 1:
        print("kullanim: panel.py kaydet <surum>", file=sys.stderr)
        return 2
    y = yollar()
    a = json_oku(y["artifact"]) or {}
    if not a.get("slug"):
        print("artifact.json'da slug yok", file=sys.stderr)
        return 2
    a["surum"] = argv[0]
    a["guncelleme"] = iso(time.time())
    yaz_atomik(y["artifact"], json.dumps(a, ensure_ascii=False, indent=1) + "\n")
    print("kaydedildi: " + argv[0])
    return 0


def main(argv):
    tablo = {"veri": komut_veri, "sayfa": komut_sayfa, "yayinla": komut_yayinla, "kaydet": komut_kaydet}
    if not argv or argv[0] not in tablo:
        print(__doc__.strip().split("\n\n")[1])
        return 2
    return tablo[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
