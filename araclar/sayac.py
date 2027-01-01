#!/usr/bin/python3
"""TenetBrain token sayaci (F5, T9 ve E6). Mesaj metni hicbir yere yazilmaz; yalniz sayilar.

Kullanim:
  sayac.py gun [--tarih YYYY-AA-GG] [--kuru] [--sessiz]   tek satir ozet + yedekler/sayac/<YYYYAAGG>.json
  sayac.py hafta [--tarih YYYY-AA-GG]                     son 7 gun tablosu (gecmis gunler onbellekten)
  sayac.py karsilastir <taban-gun> <gun> [--proje X]      F8 olcumu: birim farki yuzde
  sayac.py doldur [--bas G --son G] [--tazele]            gecmis gunlerin onbellegi (tek gecis)
  sayac.py araclar [--gun 7]                              MCP sunucusu basina arac ve kullanim sayisi (T8)
  sayac.py butce [--bas 2026-11-25 --son 2026-12-08] [--yaz]   proje basina gunluk butce (medyan x 2)
  sayac.py butce --oneri [--bas G --son G] [--yaz]        esik onerisi p90 x 1,5 (son 7 gun)
  Butce kipi bilgi/ayar.json butce.kip: "uyari" (varsayilan, ret yok) ya da "ret".

Birim (maliyet esdegeri girdi tokeni): girdi + 1,25 x yazma_5dk + 2 x yazma_1sa + 0,1 x okuma + 5 x cikti.
Butce ve karsilastirma bu birimle yapilir. Hukuk izli proje adiyla degil "hukuk" toplami olarak gorunur.
Kaynaklar: ~/.claude/projects/**/*.jsonl (alt ajanlar dahil), oturum basligi claude-code-sessions/*/*/local_*.json,
Codex ~/.codex/sessions (token_count olaylari). Yollar TENETBRAIN_* ortam degiskenleriyle degisir (sinama icin).
Yalniz standart kutuphane, /usr/bin/python3 3.9.
"""
import calendar
import glob
import json
import re
import os
import statistics
import subprocess
import sys
import time

BURADA = os.path.dirname(os.path.abspath(__file__))
try:
    # ~/.claude/hooks altinda da 'tenetbrain_ortak' adli baska bir modul var; kancadan ice aktarilinca
    # yanlisinin gelmemesi icin araclar/tenetbrain_ortak.py yoldan, ayri adla yuklenir.
    import importlib.util as _iu
    _spec = _iu.spec_from_file_location("tenetbrain_ortak_araclar", os.path.join(BURADA, "tenetbrain_ortak.py"))
    _ortak = _iu.module_from_spec(_spec)
    _spec.loader.exec_module(_ortak)
    hukuk_mu, katla, baglam_tavani = _ortak.hukuk_mu, _ortak.katla, _ortak.baglam_tavani
except Exception:
    sys.path.insert(0, BURADA)
    from tenetbrain_ortak import baglam_tavani, hukuk_mu, katla  # noqa: E402

ALANLAR = ("girdi", "cikti", "yazma_5dk", "yazma_1sa", "okuma", "istek", "hata")
ONBELLEK_TAZE_SN = 600          # kanca en cok 10 dk eski onbellegi kullanir
BOSLUK_SN = 3600                # T5: 1 saatten uzun bosluk
UYANMA_YAZMA = 500000           # bosluktan sonra tek istekte onbellek yazma esigi
TAVAN_ORAN = 0.8                # baglam tavaninin %80'i
VARSAYILAN_ESIK = {"bosluk_sn": BOSLUK_SN, "uyanma_yazma": UYANMA_YAZMA, "tavan_oran": TAVAN_ORAN}


# ---------------------------------------------------------------- yollar
def yollar():
    ev = os.path.expanduser
    kok = os.environ.get("TENETBRAIN_KOK") or ev("~/TenetBrain")
    return {
        "kok": kok,
        "onbellek": os.path.join(kok, "yedekler", "sayac"),
        "ayar": os.path.join(kok, "bilgi", "ayar.json"),
        "projeler": os.environ.get("TENETBRAIN_CLAUDE_PROJELER") or ev("~/.claude/projects"),
        "oturumlar": os.environ.get("TENETBRAIN_OTURUM_DIR") or os.environ.get("TENETBRAIN_OTURUMLAR") or ev("~/Library/Application Support/Claude/claude-code-sessions"),
        "codex": os.path.join(os.environ.get("TENETBRAIN_CODEX_DIR") or ev("~/.codex"), "sessions"),
    }


def ayar_oku():
    try:
        with open(yollar()["ayar"], encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


# ---------------------------------------------------------------- yardimcilar
def bos():
    return dict((a, 0) for a in ALANLAR)


def ekle(hedef, kaynak):
    for a in ALANLAR:
        hedef[a] = hedef.get(a, 0) + kaynak.get(a, 0)


def birim(s):
    return int(s.get("girdi", 0) + 1.25 * s.get("yazma_5dk", 0) + 2 * s.get("yazma_1sa", 0)
               + 0.1 * s.get("okuma", 0) + 5 * s.get("cikti", 0))


def gun_araligi(tarih):
    """tarih 'YYYY-AA-GG' -> yerel gun baslangic ve bitis (epoch)."""
    t = time.strptime(tarih, "%Y-%m-%d")
    bas = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
    son = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + 1, 0, 0, 0, 0, 0, -1))
    return bas, son


def zaman_coz(ts):
    """ISO UTC ('2026-12-09T10:11:12.345Z') -> epoch."""
    try:
        return float(calendar.timegm(time.strptime(str(ts)[:19], "%Y-%m-%dT%H:%M:%S")))
    except Exception:
        return None


def bugun():
    return time.strftime("%Y-%m-%d")


def proje_adi(cwd):
    """cwd -> proje anahtari. Hukuk izi 'hukuk'; worktree yolu depo adina iner."""
    cwd = str(cwd or "").rstrip("/")
    if not cwd:
        return "bilinmiyor"
    if hukuk_mu(cwd) or ozel_arsiv_mu(cwd):
        return "hukuk"
    if "/scratch-workspaces/" in cwd:
        return "sohbet"          # klasorsuz masaustu sohbetleri tek toplam
    for isaret in ("/.claude/worktrees/", "/.worktrees/", "/worktrees/"):
        if isaret in cwd:
            cwd = cwd.split(isaret)[0]
            break
    ad = os.path.basename(cwd) or cwd
    if cwd == os.path.expanduser("~"):
        return "ev"
    return ad


def ozel_arsiv_mu(cwd):
    """~/OzelArsiv ve alti: hukuk olgu belleginin projesi (denetim F5 O2) -> hukuk toplami."""
    kok = os.path.expanduser("~/OzelArsiv")
    return cwd == kok or cwd.startswith(kok + "/")


def dizin_proje(dizin_adi):
    """~/.claude/projects alt klasor adindan (cwd bilinmezse) proje anahtari."""
    if hukuk_mu(dizin_adi) or dizin_adi.endswith("-OzelArsiv") or "-OzelArsiv-" in dizin_adi:
        return "hukuk"
    if "scratch-workspaces" in dizin_adi:
        return "sohbet"
    parca = [p for p in dizin_adi.split("-") if p]
    return parca[-1] if parca else "bilinmiyor"


def rol_kelimeleri(baslik):
    """Basligin rol parcasi kelimeleri: `<PROJE> · <ROL> · <IS>` biciminde ROL parcasi,
    ayrac yoksa tum baslik. Kelime tam eslesir ('TALIMATSIZ' TALIMAT degildir; codex_incele F5)."""
    t = katla(baslik or "")
    parcalar = [x.strip() for x in t.split("·")]
    if len(parcalar) >= 2:
        t = parcalar[1]
    return re.findall(r"[a-z0-9]+", t)


def rol_bul(baslik):
    k = rol_kelimeleri(baslik)
    if "talimat" in k:
        return "TALIMAT"
    if any(x.startswith("denet") for x in k):
        return "DENETIM"
    if any(x.startswith("mimar") for x in k):
        return "MIMAR"
    if any(x.startswith("tasarim") for x in k):
        return "TASARIM"
    if "dal" in k:
        return "DAL"
    return "diger"


def basliklar():
    """cliSessionId -> baslik (oturum json'larindan)."""
    sonuc = {}
    for f in glob.glob(os.path.join(yollar()["oturumlar"], "*", "*", "local_*.json")):
        try:
            with open(f, encoding="utf-8") as h:
                d = json.load(h)
        except Exception:
            continue
        cli = d.get("cliSessionId")
        if cli:
            sonuc[cli] = str(d.get("title") or "")
    return sonuc


def kayit_dosyalari(bas):
    kok = yollar()["projeler"]
    dosyalar = glob.glob(os.path.join(kok, "*", "*.jsonl")) + glob.glob(os.path.join(kok, "*", "*", "subagents", "*.jsonl"))
    sonuc = []
    for f in dosyalar:
        try:
            if os.path.getmtime(f) >= bas:
                sonuc.append(f)
        except OSError:
            pass
    return sonuc


def tavan_bul(toplam_baglam, ayar):
    """Tek tavan islevi tenetbrain_ortak.baglam_tavani (F3 kancasi da onu kullanir)."""
    return baglam_tavani(toplam_baglam, ayar)


# ---------------------------------------------------------------- claude taramasi
def dosya_tara(f, bas, son, baslik_haritasi):
    """Tek kayit dosyasi -> (proje, rol, alt_mi, oturum, istekler, hata_sayisi).
    istekler: [(zaman, ozet_dict, baglam)] (mesaj kimligiyle tekillenmis)."""
    kok = yollar()["projeler"]
    goreli = os.path.relpath(f, kok).split(os.sep)
    alt = "subagents" in goreli
    oturum = goreli[1] if alt else os.path.basename(f)[:-6]
    cwd = None
    tekil = {}
    sira = []
    hata = []
    onceki_son = None  # bas'tan onceki son istegin zamani (gece yarisini asan bosluk icin)
    try:
        h = open(f, encoding="utf-8", errors="replace")
    except OSError:
        return None
    with h:
        for satir in h:
            if '"usage"' not in satir and '"cwd"' not in satir and "isApiErrorMessage" not in satir:
                continue
            try:
                d = json.loads(satir)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if cwd is None and d.get("cwd"):
                cwd = d.get("cwd")
            t = zaman_coz(d.get("timestamp"))
            if t is not None and t < bas:
                m0 = d.get("message")
                if isinstance(m0, dict) and isinstance(m0.get("usage"), dict):
                    onceki_son = t if onceki_son is None else max(onceki_son, t)
                continue
            if t is None or t >= son:
                continue
            if d.get("isApiErrorMessage"):
                hata.append(t)
            m = d.get("message")
            u = m.get("usage") if isinstance(m, dict) else None
            if not isinstance(u, dict):
                continue
            kimlik = m.get("id") or d.get("requestId") or d.get("uuid") or len(sira)
            cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else None
            yazma = int(u.get("cache_creation_input_tokens") or 0)
            if cc is not None:
                y1 = int(cc.get("ephemeral_1h_input_tokens") or 0)
                y5 = int(cc.get("ephemeral_5m_input_tokens") or 0)
                if y1 + y5 < yazma:
                    y5 += yazma - y1 - y5
            else:
                y1, y5 = 0, yazma
            ozet = {"girdi": int(u.get("input_tokens") or 0), "cikti": int(u.get("output_tokens") or 0),
                    "yazma_5dk": y5, "yazma_1sa": y1, "okuma": int(u.get("cache_read_input_tokens") or 0),
                    "istek": 1, "hata": 0}
            baglam = ozet["girdi"] + ozet["okuma"] + y5 + y1
            if kimlik not in tekil:
                sira.append(kimlik)
            tekil[kimlik] = (t, ozet, baglam)
    proje = proje_adi(cwd) if cwd else dizin_proje(goreli[0])
    rol = rol_bul(baslik_haritasi.get(oturum, ""))
    return proje, rol, alt, oturum, [tekil[k] for k in sira], hata, onceki_son


def yerel_gun(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def claude_say(tarih, ayar=None):
    return claude_say_aralik([tarih], ayar)[tarih]


def claude_say_aralik(tarihler, ayar=None):
    """Kayitlari TEK geciste tarar, gun basina (ozet, anomali) doner."""
    ayar = ayar if ayar is not None else ayar_oku()
    bas = min(gun_araligi(g)[0] for g in tarihler)
    son = max(gun_araligi(g)[1] for g in tarihler)
    bh = basliklar()
    gunluk = dict((g, []) for g in tarihler)
    for f in kayit_dosyalari(bas):
        r = dosya_tara(f, bas, son, bh)
        if not r:
            continue
        p, ro, alt, oturum, istekler, hatalar, onceki_son = r
        parca = {}
        for i in istekler:
            parca.setdefault(yerel_gun(i[0]), ([], []))[0].append(i)
        for t in hatalar:
            parca.setdefault(yerel_gun(t), ([], []))[1].append(t)
        zamanlar = sorted(i[0] for i in istekler)
        for g, (ist, hat) in parca.items():
            if g in gunluk:
                # gunun ilk isteginden onceki son istek (onceki gun ya da tarama oncesi)
                ilk = min([i[0] for i in ist] or [gun_araligi(g)[0]])
                once = [z for z in zamanlar if z < ilk]
                onceki = once[-1] if once else onceki_son
                gunluk[g].append((p, ro, alt, oturum, ist, len(hat), onceki))
    return dict((g, gun_topla(k, ayar)) for g, k in gunluk.items())


def gun_topla(kayitlar, ayar):
    esik = dict(VARSAYILAN_ESIK)
    esik.update(dict((k, v) for k, v in (ayar.get("tutum") or {}).items() if k in esik))
    toplam, proje, rol, kaynak = bos(), {}, {}, {"ana": bos(), "alt_ajan": bos()}
    proje_rol = {}
    oturum_istek = {}
    for kayit in kayitlar:
        p, ro, alt, oturum, istekler, hata = kayit[:6]
        onceki_t = kayit[6] if len(kayit) > 6 else None
        if not istekler and not hata:
            continue
        s = bos()
        for _, ozet, _b in istekler:
            ekle(s, ozet)
        s["hata"] += hata
        ekle(toplam, s)
        ekle(proje.setdefault(p, bos()), s)
        ekle(rol.setdefault(ro, bos()), s)
        ekle(proje_rol.setdefault(p, {}).setdefault(ro, bos()), s)
        ekle(kaynak["alt_ajan" if alt else "ana"], s)
        if not alt:
            e = oturum_istek.setdefault(oturum, {"proje": p, "istekler": [], "onceki": None})
            e["istekler"].extend(istekler)
            if onceki_t is not None and (e["onceki"] is None or onceki_t < e["onceki"]):
                e["onceki"] = onceki_t
    # anomaliler (yalniz ana oturum; alt ajan kisa omurlu)
    anomali = []
    for oturum, v in oturum_istek.items():
        ist = sorted(v["istekler"], key=lambda x: x[0])
        tavan = tavan_bul(max([b for _, _, b in ist] or [0]), ayar)
        onceki = v.get("onceki")
        uyandi = tavan_asti = False
        for t, ozet, baglam in ist:
            yazma = ozet["yazma_5dk"] + ozet["yazma_1sa"]
            if (not uyandi and onceki is not None and t - onceki > esik["bosluk_sn"]
                    and yazma > esik["uyanma_yazma"]):
                uyandi = True
                anomali.append({"tur": "bosta_uyanma", "oturum": oturum[:8], "proje": v["proje"],
                                "deger": yazma, "bosluk_dk": int((t - onceki) // 60)})
            if not tavan_asti and baglam > esik["tavan_oran"] * tavan:
                tavan_asti = True
                anomali.append({"tur": "buyuk_baglam", "oturum": oturum[:8], "proje": v["proje"],
                                "deger": baglam, "tavan": tavan})
            onceki = t
    for d in (toplam,):
        d["birim"] = birim(d)
    for grup in (proje, rol, kaynak):
        for d in grup.values():
            d["birim"] = birim(d)
    for p in proje_rol.values():
        for d in p.values():
            d["birim"] = birim(d)
    return {"toplam": toplam, "proje": proje, "rol": rol, "proje_rol": proje_rol, "kaynak": kaynak}, anomali


# ---------------------------------------------------------------- codex ve agy
def codex_say(tarih):
    """~/.codex/sessions altindaki token_count olaylari: oturum basina son toplam - gun basindaki toplam."""
    bas, son = gun_araligi(tarih)
    toplam = {"girdi": 0, "onbellekli_girdi": 0, "cikti": 0, "akil_cikti": 0, "oturum": 0}
    for f in glob.glob(os.path.join(yollar()["codex"], "**", "*.jsonl"), recursive=True):
        try:
            if os.path.getmtime(f) < bas:
                continue
            h = open(f, encoding="utf-8", errors="replace")
        except OSError:
            continue
        once, sonra = None, None
        with h:
            for satir in h:
                if "token_count" not in satir:
                    continue
                try:
                    d = json.loads(satir)
                except ValueError:
                    continue
                p = d.get("payload") if isinstance(d, dict) else None
                if not isinstance(p, dict) or p.get("type") != "token_count":
                    continue
                info = p.get("info") if isinstance(p.get("info"), dict) else {}
                tu = info.get("total_token_usage") if isinstance(info.get("total_token_usage"), dict) else None
                t = zaman_coz(d.get("timestamp"))
                if tu is None or t is None:
                    continue
                if t < bas:
                    once = tu
                elif t < son:
                    sonra = tu
        if sonra is None:
            continue
        once = once or {}
        toplam["oturum"] += 1
        for a, k in (("girdi", "input_tokens"), ("onbellekli_girdi", "cached_input_tokens"),
                     ("cikti", "output_tokens"), ("akil_cikti", "reasoning_output_tokens")):
            toplam[a] += max(0, int(sonra.get(k) or 0) - int(once.get(k) or 0))
    return toplam


def agy_say(tarih):
    """Antigravity/Gemini (agy) token kaydi metin disi bicimde tutulmuyor; varsa yalniz durum doner."""
    kok = os.path.expanduser("~/.gemini/antigravity-cli")
    return {"durum": "token kaydi yok" if os.path.isdir(kok) else "kurulu degil"}


# ---------------------------------------------------------------- butce
def butce_tablosu(ayar=None):
    ayar = ayar if ayar is not None else ayar_oku()
    b = ayar.get("butce") if isinstance(ayar.get("butce"), dict) else {}
    return b


def proje_butcesi(proje, ayar=None):
    b = butce_tablosu(ayar)
    pg = b.get("proje_gunluk")
    if isinstance(pg, (int, float)):
        return pg
    if isinstance(pg, dict):
        v = pg.get(proje, pg.get("_varsayilan"))
        if isinstance(v, (int, float)):
            return v
    return None


def onbellek_yolu(tarih):
    return os.path.join(yollar()["onbellek"], tarih.replace("-", "") + ".json")


def onbellek_oku(tarih):
    try:
        with open(onbellek_yolu(tarih), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def butce_kipi(ayar=None):
    """'uyari' (varsayilan: hic ret yok, uyari metni) ya da 'ret' (yalniz ayarla acilir)."""
    k = butce_tablosu(ayar).get("kip")
    return "ret" if k == "ret" else "uyari"


def oturum_basligi(cli, gun=7):
    """cliSessionId -> baslik; yalniz son 'gun' gunde degisen oturum json'larina bakar."""
    if not cli:
        return None
    sinir = time.time() - gun * 86400
    adaylar = []
    for f in glob.glob(os.path.join(yollar()["oturumlar"], "*", "*", "local_*.json")):
        try:
            m = os.path.getmtime(f)
        except OSError:
            continue
        if m >= sinir:
            adaylar.append((m, f))
    adaylar.sort(reverse=True)  # kanca suresi: yeniden eskiye, en cok 120 dosya, once metin icinde kimlik
    for _, f in adaylar[:120]:
        try:
            with open(f, encoding="utf-8") as h:
                ham = h.read()
            if cli not in ham:
                continue
            d = json.loads(ham)
        except Exception:
            continue
        if cli in (d.get("cliSessionId"), d.get("lastAssistantCliSessionId")):
            return str(d.get("title") or "")
    return None


def butce_denetle(cwd, baslik=None, oturum=None, simdi=None):
    """Kanca icin: yalniz onbellek okur (kayit taramaz). Asim yoksa None; varsa
    {"kip": "uyari"|"ret", "ileti": metin}. Onbellek yoksa ya da 10 dk'dan eskiyse None.
    TALIMAT baslikli oturum ve hukuk her iki kipte de muaf (denetim F5 O1). Asimin kuyruk kaydi
    'sayac.py gun' tazelemesinde gunde bir kez dusulur (butce_asimi / genel_butce_asimi)."""
    simdi = simdi or time.time()
    tarih = time.strftime("%Y-%m-%d", time.localtime(simdi))
    yol = onbellek_yolu(tarih)
    try:
        if simdi - os.path.getmtime(yol) > ONBELLEK_TAZE_SN:
            return None
    except OSError:
        return None
    p = proje_adi(cwd)
    if p == "hukuk":
        return None
    if baslik is None and oturum:
        baslik = oturum_basligi(oturum)
    if baslik and rol_bul(baslik) == "TALIMAT":
        return None
    veri = onbellek_oku(tarih)
    if not isinstance(veri, dict):
        return None
    ayar = ayar_oku()
    kip = butce_kipi(ayar)
    c = veri.get("claude") or {}
    pb = proje_butcesi(p, ayar)
    kullanilan = ((c.get("proje") or {}).get(p) or {}).get("birim", 0)
    gb = butce_tablosu(ayar).get("genel_gunluk")
    genel = (c.get("toplam") or {}).get("birim", 0)
    if pb and kullanilan > pb:
        olcu = "'%s' projesi bugün %s birim kullandı, günlük bütçe %s (aşım %s)" % (
            p, binlik(kullanilan), binlik(pb), binlik(kullanilan - pb))
        anahtar = "butce.proje_gunluk"
    elif isinstance(gb, (int, float)) and gb and genel > gb:
        olcu = "genel: bugün toplam %s birim, günlük bütçe %s (aşım %s)" % (
            binlik(genel), binlik(gb), binlik(genel - gb))
        anahtar = "butce.genel_gunluk"
    else:
        return None
    if kip == "ret":
        ileti = ("token bütçesi aşıldı: %s. Yeni Opus sohbeti ve alt ajan açılmaz; TALİMAT'a raporla "
                 "(kullanıcı onayıyla ~/TenetBrain/bilgi/ayar.json içinde %s artırılır)." % (olcu, anahtar))
    else:
        ileti = ("TenetBrain bütçe uyarısı: token bütçesi aşıldı: %s. İş sürüyor (uyarı kipi, ret yok); "
                 "aşımı TALİMAT'a raporla." % olcu)
    return {"kip": kip, "ileti": ileti}


def binlik(n):
    n = int(n)
    if n >= 10 ** 6:
        return "%.1fM" % (n / 1e6)
    if n >= 10 ** 3:
        return "%dK" % (n // 1000)
    return str(n)


# ---------------------------------------------------------------- anomali kuyrugu
def kuyruga(anomaliler, tarih):
    """Ayni oturum ve tur icin gunde bir kez tenetbrain.py hata kuyruguna (kaynak=sayac)."""
    if not anomaliler:
        return 0
    iz_yol = os.path.join(yollar()["onbellek"], "anomali-iz.json")
    try:
        with open(iz_yol, encoding="utf-8") as f:
            iz = json.load(f)
    except Exception:
        iz = {}
    gorulen = set(iz.get(tarih) or [])
    try:
        if BURADA not in sys.path:
            sys.path.insert(0, BURADA)
        import tenetbrain
        ekle_fn = tenetbrain.hata_ekle
    except Exception:
        return 0
    yazilan = 0
    for a in anomaliler:
        anahtar = "%s:%s" % (a.get("oturum") or a.get("proje"), a["tur"])
        if anahtar in gorulen:
            continue
        if a["tur"] == "bosta_uyanma":
            belirti = ("sayac: bosta uyanma, oturum %s (%s) %d dk bosluktan sonra tek istekte %s onbellek yazma"
                       % (a["oturum"], a["proje"], a["bosluk_dk"], binlik(a["deger"])))
        elif a["tur"] == "buyuk_baglam":
            belirti = ("sayac: buyuk baglam, oturum %s (%s) tek istekte %s girdi (tavan %s, %%80 ustu)"
                       % (a["oturum"], a["proje"], binlik(a["deger"]), binlik(a["tavan"])))
        elif a["tur"] == "genel_butce_asimi":
            belirti = ("sayac: genel butce asimi, bugun toplam %s birim (butce %s)"
                       % (binlik(a["deger"]), binlik(a["butce"])))
        else:
            belirti = ("sayac: butce asimi, %s projesi %s birim (butce %s)"
                       % (a["proje"], binlik(a["deger"]), binlik(a["butce"])))
        ok, _ = ekle_fn(belirti, arac="claude", kaynak="sayac", kanit=onbellek_yolu(tarih))
        gorulen.add(anahtar)
        if ok:
            yazilan += 1
    iz = dict((k, v) for k, v in iz.items() if k >= time.strftime("%Y-%m-%d", time.localtime(time.time() - 3 * 86400)))
    iz[tarih] = sorted(gorulen)
    yaz_json(iz_yol, iz)
    return yazilan


def yaz_json(yol, veri):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici = yol + ".%d.gecici" % os.getpid()
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(gecici, yol)


# ---------------------------------------------------------------- komutlar
def gun_hesapla(tarih, kuru=False, hazir=None):
    ayar = ayar_oku()
    claude, anomali = hazir if hazir is not None else claude_say(tarih, ayar)
    for p, s in claude["proje"].items():
        pb = proje_butcesi(p, ayar)
        if pb and s["birim"] > pb:
            anomali.append({"tur": "butce_asimi", "oturum": None, "proje": p, "deger": s["birim"], "butce": pb})
    gb = butce_tablosu(ayar).get("genel_gunluk")
    if isinstance(gb, (int, float)) and gb and claude["toplam"].get("birim", 0) > gb:
        anomali.append({"tur": "genel_butce_asimi", "oturum": None, "proje": "genel",
                        "deger": claude["toplam"]["birim"], "butce": gb})
    veri = {"tarih": tarih, "uretim": time.strftime("%Y-%m-%dT%H:%M:%S"), "birim_tanimi":
            "girdi + 1.25*yazma_5dk + 2*yazma_1sa + 0.1*okuma + 5*cikti",
            "claude": claude, "codex": codex_say(tarih), "agy": agy_say(tarih), "anomali": anomali}
    if not kuru:
        yaz_json(onbellek_yolu(tarih), veri)
        # gecmis gun taramasi kuyrugu doldurmasin: anomali yalniz bugun icin kuyruga
        veri["kuyruga_yazilan"] = kuyruga(anomali, tarih) if tarih == bugun() else 0
    return veri


def ozet_satiri(veri):
    c = veri["claude"]
    t = c["toplam"]
    ilk = sorted(c["proje"].items(), key=lambda x: -x[1]["birim"])[:3]
    rol = sorted(c["rol"].items(), key=lambda x: -x[1]["birim"])[:3]
    cx = veri["codex"]
    return ("%s claude birim=%s istek=%d girdi=%s cikti=%s yazma5dk=%s yazma1sa=%s okuma=%s hata=%d | proje: %s | rol: %s"
            " | codex girdi=%s cikti=%s | anomali=%d"
            % (veri["tarih"], binlik(t["birim"]), t["istek"], binlik(t["girdi"]), binlik(t["cikti"]),
               binlik(t["yazma_5dk"]), binlik(t["yazma_1sa"]), binlik(t["okuma"]), t["hata"],
               ", ".join("%s %s" % (k, binlik(v["birim"])) for k, v in ilk) or "-",
               ", ".join("%s %s" % (k, binlik(v["birim"])) for k, v in rol) or "-",
               binlik(cx["girdi"]), binlik(cx["cikti"]), len(veri["anomali"])))


def gun_al(tarih, tazele=False):
    """Gecmis gun icin onbellek varsa onu, yoksa hesaplar (bugun her zaman hesaplanir)."""
    if not tazele and tarih < bugun():
        v = onbellek_oku(tarih)
        if isinstance(v, dict) and v.get("claude"):
            return v
    return gun_hesapla(tarih)


def tarih_kaydir(tarih, gun):
    t = time.strptime(tarih, "%Y-%m-%d")
    return time.strftime("%Y-%m-%d", time.localtime(time.mktime((t.tm_year, t.tm_mon, t.tm_mday + gun, 12, 0, 0, 0, 0, -1))))


def arg_al(argv, ad, varsayilan=None):
    if ad in argv:
        i = argv.index(ad)
        if i + 1 < len(argv):
            return argv[i + 1]
    return varsayilan


def komut_gun(argv):
    tarih = arg_al(argv, "--tarih", bugun())
    veri = gun_hesapla(tarih, kuru="--kuru" in argv)
    if "--sessiz" not in argv:
        print(ozet_satiri(veri))
    return 0


def komut_hafta(argv):
    son = arg_al(argv, "--tarih", bugun())
    gecmis_doldur([tarih_kaydir(son, -i) for i in range(6, 0, -1)])
    print("%-10s %8s %7s %8s %8s %9s %7s  %s" % ("gun", "birim", "istek", "yazma5", "yazma1s", "okuma", "cikti", "ilk proje"))
    for i in range(6, -1, -1):
        g = tarih_kaydir(son, -i)
        v = gun_al(g)
        t = v["claude"]["toplam"]
        ilk = sorted(v["claude"]["proje"].items(), key=lambda x: -x[1]["birim"])[:1]
        print("%-10s %8s %7d %8s %8s %9s %7s  %s" % (g, binlik(t["birim"]), t["istek"], binlik(t["yazma_5dk"]),
                                                   binlik(t["yazma_1sa"]), binlik(t["okuma"]), binlik(t["cikti"]),
                                                   ("%s %s" % (ilk[0][0], binlik(ilk[0][1]["birim"]))) if ilk else "-"))
    return 0


def komut_karsilastir(argv):
    konum = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] != "--proje")]
    if len(konum) < 2:
        print("kullanim: sayac.py karsilastir <taban-gun> <gun> [--proje X]")
        return 2
    taban, gun = konum[0], konum[1]
    proje = arg_al(argv, "--proje")
    sonuc = []
    for g in (taban, gun):
        v = gun_al(g)
        c = v["claude"]
        s = ((c["proje"].get(proje_adi(proje) if "/" in proje else proje)) if proje else c["toplam"]) or bos()
        sonuc.append(s)
    a, b = birim(sonuc[0]), birim(sonuc[1])
    oran = (100.0 * (b - a) / a) if a else 0.0
    print("%s %s: taban %s birim (%d istek) -> %s birim (%d istek), degisim %+.1f%%%s"
          % (proje or "toplam", "%s->%s" % (taban, gun), binlik(a), sonuc[0].get("istek", 0), binlik(b),
             sonuc[1].get("istek", 0), oran, " (hedef -%60: " + ("TUTTU" if a and oran <= -60 else "tutmadi") + ")"))
    return 0


def komut_araclar(argv):
    gunn = int(arg_al(argv, "--gun", "7"))
    bas = time.time() - gunn * 86400
    kok = yollar()["projeler"]
    acik = {}      # sunucu -> {"arac": set, "oturum": set}
    kullanim = {}  # sunucu -> sayi
    oturum_say = 0
    dosyalar = glob.glob(os.path.join(kok, "*", "*.jsonl")) + glob.glob(os.path.join(kok, "*", "*", "subagents", "*.jsonl"))
    for f in dosyalar:
        try:
            if os.path.getmtime(f) < bas:
                continue
            h = open(f, encoding="utf-8", errors="replace")
        except OSError:
            continue
        if os.sep + "subagents" + os.sep not in f:
            oturum_say += 1
        with h:
            for satir in h:
                if "deferred_tools_delta" not in satir and '"tool_use"' not in satir:
                    continue
                try:
                    d = json.loads(satir)
                except ValueError:
                    continue
                if not isinstance(d, dict):
                    continue
                t = zaman_coz(d.get("timestamp"))
                if t is not None and t < bas:
                    continue  # eski oturumun donem disi satiri (codex_incele F5)
                a = d.get("attachment")
                if isinstance(a, dict) and a.get("type") == "deferred_tools_delta":
                    for ad in (a.get("addedNames") or []) + (a.get("readdedNames") or []):
                        s = sunucu(ad)
                        if s:
                            e = acik.setdefault(s, {"arac": set(), "oturum": set()})
                            e["arac"].add(ad)
                            e["oturum"].add(f)
                m = d.get("message")
                if isinstance(m, dict) and isinstance(m.get("content"), list):
                    for blok in m["content"]:
                        if isinstance(blok, dict) and blok.get("type") == "tool_use":
                            s = sunucu(str(blok.get("name") or ""))
                            if s:
                                kullanim[s] = kullanim.get(s, 0) + 1
    # bir araci hukuk izli olan sunucu butunuyle "hukuk-baglayici" toplamina iner (ad gorunmez)
    hukuklu = set(s for s, e in acik.items() if any(hukuk_mu(a) for a in e["arac"]))
    for s in list(hukuklu):
        e = acik.pop(s)
        h = acik.setdefault("hukuk-baglayici", {"arac": set(), "oturum": set()})
        h["arac"] |= e["arac"]
        h["oturum"] |= e["oturum"]
        if s in kullanim:
            kullanim["hukuk-baglayici"] = kullanim.get("hukuk-baglayici", 0) + kullanim.pop(s)
    for s in [k for k in kullanim if hukuk_mu("mcp__" + k + "__x")]:
        kullanim["hukuk-baglayici"] = kullanim.get("hukuk-baglayici", 0) + kullanim.pop(s)
    satirlar = []
    for s in sorted(set(acik) | set(kullanim)):
        e = acik.get(s, {"arac": set(), "oturum": set()})
        satirlar.append({"sunucu": s, "arac": len(e["arac"]), "acik_oturum": len(e["oturum"]), "kullanim": kullanim.get(s, 0)})
    satirlar.sort(key=lambda x: (x["kullanim"], -x["arac"]))
    veri = {"uretim": time.strftime("%Y-%m-%dT%H:%M:%S"), "gun": gunn, "oturum": oturum_say, "sunucular": satirlar,
            "hic_kullanilmayan": [x["sunucu"] for x in satirlar if x["kullanim"] == 0]}
    yaz_json(os.path.join(yollar()["onbellek"], "araclar-%s.json" % bugun().replace("-", "")), veri)
    print("%-48s %6s %8s %8s" % ("sunucu", "arac", "oturum", "kullanim"))
    for x in satirlar:
        print("%-48s %6d %8d %8d" % (x["sunucu"][:48], x["arac"], x["acik_oturum"], x["kullanim"]))
    print("hic kullanilmayan: %d sunucu, toplam %d arac adi" % (len(veri["hic_kullanilmayan"]),
                                                               sum(x["arac"] for x in satirlar if x["kullanim"] == 0)))
    return 0


def sunucu(ad):
    if not ad.startswith("mcp__"):
        return None
    parca = ad.split("__")
    if len(parca) < 3:
        return None
    s = parca[1]
    return s


def gecmis_doldur(tarihler, tazele=False):
    """Onbellegi olmayan gecmis gunleri tek geciste hesaplayip yazar."""
    eksik = [g for g in tarihler if g < bugun() and (tazele or not isinstance(onbellek_oku(g), dict))]
    if not eksik:
        return 0
    ayar = ayar_oku()
    sonuc = claude_say_aralik(eksik, ayar)
    for g in eksik:
        gun_hesapla(g, hazir=sonuc[g])
    return len(eksik)


def gun_listesi(bas, son):
    sonuc, g = [], bas
    while g <= son:
        sonuc.append(g)
        g = tarih_kaydir(g, 1)
    return sonuc


def komut_doldur(argv):
    bas = arg_al(argv, "--bas", tarih_kaydir(bugun(), -7))
    son = arg_al(argv, "--son", tarih_kaydir(bugun(), -1))
    n = gecmis_doldur(gun_listesi(bas, son), tazele="--tazele" in argv)
    print("doldur: %d gun hesaplandi (%s..%s)" % (n, bas, son))
    return 0


def yuzdelik(degerler, oran):
    d = sorted(degerler)
    if not d:
        return 0
    i = oran * (len(d) - 1)
    alt = int(i)
    ust = min(alt + 1, len(d) - 1)
    return d[alt] + (d[ust] - d[alt]) * (i - alt)


def komut_oneri(argv):
    """Esik onerisi: proje basina kullanimli gunlerin p90 x 1,5 (ayar.json yalniz --yaz ile degisir)."""
    son = arg_al(argv, "--son", tarih_kaydir(bugun(), -1))
    bas = arg_al(argv, "--bas", tarih_kaydir(son, -6))
    gunler = gun_listesi(bas, son)
    gecmis_doldur(gunler)
    proje_gunleri, genel = {}, []
    for g in gunler:
        v = onbellek_oku(g) or gun_al(g)
        c = v["claude"]
        genel.append(c["toplam"]["birim"])
        gunluk = {}
        for p, s in c["proje"].items():
            k = "hukuk" if p == "OzelArsiv" else p
            gunluk[k] = gunluk.get(k, 0) + s["birim"]
        for p, b in gunluk.items():
            if b > 0:
                proje_gunleri.setdefault(p, []).append(b)
    mevcut = butce_tablosu().get("proje_gunluk") or {}
    print("oneri %s..%s: proje basina kullanimli gunlerin p90 x 1,5 (ayar.json degismez)" % (bas, son))
    print("%-28s %5s %9s %9s" % ("proje", "gun", "oneri", "mevcut"))
    for p, v in sorted(proje_gunleri.items(), key=lambda x: -yuzdelik(x[1], 0.9)):
        m = mevcut.get(p) if isinstance(mevcut, dict) else mevcut
        print("%-28s %5d %9s %9s" % (p[:28], len(v), binlik(1.5 * yuzdelik(v, 0.9)),
                                     binlik(m) if isinstance(m, (int, float)) else "-"))
    print("genel_gunluk oneri %s (mevcut %s)" % (binlik(1.5 * yuzdelik(genel, 0.9)),
                                                binlik(butce_tablosu().get("genel_gunluk") or 0)))
    if "--yaz" in argv:
        # yalniz yukseltir; 3 gunden az kullanilan projeye ve scratchpad'e (proje degil) butce konmaz
        ayar = ayar_oku()
        b = dict(ayar.get("butce") or {})
        tablo = dict(b.get("proje_gunluk") or {})
        for p, v in proje_gunleri.items():
            if len(v) >= 3:
                tablo[p] = max(int(tablo.get(p) or 0), int(1.5 * yuzdelik(v, 0.9)))
        tablo.pop("scratchpad", None)
        b.update(proje_gunluk=tablo, genel_gunluk=max(int(b.get("genel_gunluk") or 0), int(1.5 * yuzdelik(genel, 0.9))),
                 hesap="%s..%s p90 x 1,5 (yalniz yukseltir; en az 3 kullanimli gun)" % (bas, son))
        ayar["butce"] = b
        yaz_json(yollar()["ayar"], ayar)
        print("yazildi: " + yollar()["ayar"])
    return 0


def komut_butce(argv):
    if "--oneri" in argv:
        return komut_oneri(argv)
    bas = arg_al(argv, "--bas", "2026-11-25")
    son = arg_al(argv, "--son", "2026-12-08")
    gecmis_doldur(gun_listesi(bas, son))
    proje_gunleri, genel = {}, []
    g = bas
    while g <= son:
        v = gun_al(g)
        c = v["claude"]
        genel.append(c["toplam"]["birim"])
        gunluk = {}
        for p, s in c["proje"].items():
            k = "hukuk" if p == "OzelArsiv" else p     # eski onbellek: ~/OzelArsiv artik hukuk toplaminda
            gunluk[k] = gunluk.get(k, 0) + s["birim"]
        for p, b in gunluk.items():
            if b > 0:
                proje_gunleri.setdefault(p, []).append(b)
        g = tarih_kaydir(g, 1)
    # hata 13: 3 gunden az kullanilmis projeye butce konmaz (scratchpad, tek gunluk dal yanlis alarm veriyordu)
    tablo = dict((p, int(2 * statistics.median(v))) for p, v in proje_gunleri.items() if len(v) >= 3)
    hepsi = [x for v in proje_gunleri.values() for x in v]
    # gecmisi olmayan projeye proje butcesi konmaz (yalniz genel butce baglar); oneri ayri tutulur
    varsayilan_oneri = int(2 * statistics.median(hepsi)) if hepsi else 0
    genel_b = int(2 * statistics.median(genel)) if genel else 0
    butce = {"proje_gunluk": tablo, "genel_gunluk": genel_b, "varsayilan_oneri": varsayilan_oneri,
             "hesap": "%s..%s arasi gunluk birimin medyani x 2 (proje: yalniz kullanimli gunler)" % (bas, son),
             "birim": "girdi + 1.25*yazma_5dk + 2*yazma_1sa + 0.1*okuma + 5*cikti"}
    for p, v in sorted(tablo.items(), key=lambda x: -x[1])[:12]:
        print("%-30s %s" % (p, binlik(v)))
    print("genel_gunluk %s | gecmissiz proje onerisi %s (uygulanmaz)" % (binlik(genel_b), binlik(varsayilan_oneri)))
    if "--yaz" in argv:
        ayar = ayar_oku()
        eski = ayar.get("butce") if isinstance(ayar.get("butce"), dict) else {}
        butce["proje_gunluk"].pop("OzelArsiv", None)
        ayar["butce"] = dict(eski, **butce)
        ayar["butce"].setdefault("kip", "uyari")
        ayar.setdefault("tutum", dict(VARSAYILAN_ESIK, okuma_siniri_bayt=262144))
        yaz_json(yollar()["ayar"], ayar)
        print("yazildi: " + yollar()["ayar"])
    return 0


def tazele_arka_plan():
    """Onbellek 10 dk'dan eskiyse 'gun --sessiz'i ayrik surecte baslatir (Stop kancasi). Kilitli."""
    tarih = bugun()
    try:
        if time.time() - os.path.getmtime(onbellek_yolu(tarih)) <= ONBELLEK_TAZE_SN:
            return False
    except OSError:
        pass
    kilit = os.path.join(yollar()["onbellek"], ".tazele.kilit")
    os.makedirs(yollar()["onbellek"], exist_ok=True)
    try:
        if time.time() - os.path.getmtime(kilit) > 900:   # olu kilit
            os.rmdir(kilit)
    except OSError:
        pass
    try:
        os.mkdir(kilit)
    except OSError:
        return False
    betik = ("import os,sys,subprocess\n"
             "try:\n subprocess.call([sys.executable, %r, 'gun', '--sessiz'], stdout=subprocess.DEVNULL, "
             "stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)\n"
             "finally:\n os.rmdir(%r)\n") % (os.path.abspath(__file__), kilit)
    subprocess.Popen([sys.executable, "-c", betik], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     stdin=subprocess.DEVNULL, start_new_session=True, close_fds=True)
    return True


def main(argv):
    if not argv:
        print(__doc__.strip().split("\n\n")[1])
        return 2
    k, geri = argv[0], argv[1:]
    tablo = {"gun": komut_gun, "hafta": komut_hafta, "karsilastir": komut_karsilastir,
             "araclar": komut_araclar, "butce": komut_butce, "doldur": komut_doldur}
    if k not in tablo:
        print("bilinmeyen komut: " + k)
        return 2
    return tablo[k](geri)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
