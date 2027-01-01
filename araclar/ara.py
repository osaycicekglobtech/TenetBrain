#!/usr/bin/python3
"""TenetBrain "gerekeni getir" aramasi (F4, TASARIM T2 ve E7).

Kullanim:
  /usr/bin/python3 araclar/ara.py "<sorgu>" [--tavan 1500] [--oturum <kimlik>]
  /usr/bin/python3 araclar/ara.py olc [--gun 7]
Ice aktarma: from ara import ara; ara(sorgu, oturum=None, tavan=1500) -> str

kurallar/*.md ve bilgi/*.md bloklara bolunur (madde satiri tek blok, baslik altindaki paragraf tek blok),
Turkce katlanmis sozcuklerle BM25 benzeri puanlanir; en iyi bloklar "[kaynak:dosya#sira] metin" bicimiyle,
toplam karakter tavanina sigacak kadar verilir. Oturum defteri ayni blogu bir oturumda bir kez verir.
Sinama icin ortam: TENETBRAIN_KOK (TenetBrain koku), TENETBRAIN_CLAUDE_KAYIT (~/.claude/projects). HOME degistirilmez.
Yalniz standart kutuphane, /usr/bin/python3 3.9.
"""
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tenetbrain_ortak import (belge_hukuk_izi, cikis_suz, gizli_isaretli_mi, gizli_maddeleri_at,  # noqa: E402,F401
                         gizlilik_etiketi, hukuk_icerik_mu, hukuk_mu, katla, maskele)
from tenetbrain_ortak import on_bilgi as _ortak_on_bilgi  # noqa: E402

SURUM = 5   # F6: blokta gizlilik, dis kaynak alani; tur 2 ayristirici; 5: onbellekte sir maskeli
KAYNAK_KLASORLER = ("kurallar", "bilgi")
HARIC_DOSYALAR = {"kanitlar.md", "aday.md"}   # kanit kural degil; aday kullanici onayi almamis
GIZLI_ETIKETLER = {"ozel", "disari-yok", "hassas"}
KOK_UZUNLUK = 5          # Turkce ek kirpma: sozcugun ilk 5 harfi kok sayilir
ESIK = 1.5               # bu puanin altindaki blok gelmez
GORELI_ESIK = 0.5        # en iyi puanin bu oranindan dusuk blok gelmez
EN_COK_BLOK = 6
DEFTER_OMUR = 2 * 86400
KULLANIM_OMUR = 30 * 86400
K1, B = 1.2, 0.75

# Sorgu bu sozcukleri tasiyorsa hukuk isidir: TenetBrain hukuka girmez, bos doner.

DURAK = set("""ve ile bir bu su o da de ki mi mu icin gibi ya veya ama fakat ancak cok az daha en her hic
ne nasil neden niye hangi olan olarak olur oldu ise eger sonra once kadar gore ben sen biz siz onlar
oncesi sonrasi esnasinda bunu sunu onu bana sana beni seni var yok lazim gerek gerekir mi misin mudur the a an to of in on for
and or is are be it this that with""".split())

_SOZCUK = re.compile(r"[a-z0-9]+")


def kok_dizin():
    return os.path.realpath(os.environ.get("TENETBRAIN_KOK") or os.path.expanduser("~/TenetBrain"))


def _yollar(kok):
    yed = os.path.join(kok, "yedekler")
    return os.path.join(yed, "ara-dizin.json"), os.path.join(yed, "ara-defter")


def sozcukler(metin):
    """Katla (kucuk harf, ASCII), sozcuklere ayir, durak sozcukleri at, koke kirp."""
    cikti = []
    for s in _SOZCUK.findall(katla(metin)):
        if len(s) < 3 or s in DURAK:
            continue
        cikti.append(s[:KOK_UZUNLUK])
    return cikti


# ---------------------------------------------------------------- bolme

def on_bilgi(metin):
    """Tek ayristirici: tenetbrain_ortak.on_bilgi (BOM, CRLF, bas bosluk). Donus: (alanlar, govde)."""
    return _ortak_on_bilgi(metin)


def dosya_dislanir_mi(alanlar):
    """Dizine hic girmeyen dosya: gizlilik ozel ya da yerine gecilmis (eski) not.
    disari-yok ve hassas dizine girer; araca gore cikista suzulur (F6)."""
    if gizlilik_etiketi(alanlar.get("gizlilik", "")) == "ozel":
        return True
    return bool(alanlar.get("yerine_gecti", "").strip())


def blok_kimligi(dosya, sira, metin):
    h = hashlib.sha1(metin[:40].encode("utf-8")).hexdigest()[:8]
    return "%s#%d#%s" % (dosya, sira, h)


def bol(metin, dosya):
    """Markdown metnini bloklara boler. Donus: [{kimlik, dosya, sira, metin, baslik}] (dislanan dosyada [])."""
    alanlar, govde = on_bilgi(metin)
    if dosya_dislanir_mi(alanlar):
        return []
    # satir ici gizli parcalar birlestirmeden ONCE atilir (alt madde ve ardisik paragraf birlesmesi)
    satirlar = gizli_maddeleri_at(govde.replace("\r\n", "\n")).splitlines()
    bas = 0
    giz = gizlilik_etiketi(alanlar.get("gizlilik", ""))
    dis = katla(alanlar.get("kaynak", "")).strip() == "dis"
    bloklar = []
    baslik = ""
    parca = []      # o anki blogun satirlari
    madde = False   # o anki blok madde mi

    def kapat():
        if parca:
            m = " ".join(x.strip() for x in parca).strip()
            if m:
                bloklar.append({"metin": m, "baslik": baslik})
        del parca[:]

    for ham in satirlar[bas:]:
        s = ham.rstrip()
        yalin = s.strip()
        if not yalin:
            kapat()
            madde = False
            continue
        if yalin.startswith("#"):
            kapat()
            madde = False
            baslik = yalin.lstrip("#").strip()
            continue
        if yalin.startswith(">"):        # dosya aciklama notu: kural degil
            kapat()
            madde = False
            continue
        if re.match(r"^[-*] ", yalin) and not ham[:1].isspace():
            kapat()
            madde = True
            parca.append(yalin[2:])
            continue
        if madde and ham[:1].isspace():   # maddenin girintili devami
            parca.append(yalin)
            continue
        if madde:                          # girintisiz satir: madde bitti, paragraf basladi
            kapat()
            madde = False
        parca.append(yalin)
    kapat()

    cikti = []
    sira = 0
    for b in bloklar:
        sira += 1
        if belge_hukuk_izi(b["metin"]) or belge_hukuk_izi(b["baslik"]):
            continue
        if gizli_isaretli_mi(b["metin"]) or "<!--" in b["metin"] and "gizli" in katla(b["metin"]):
            continue  # satir ici gizli isaret blok icinde kaldiysa blok hic verilmez (kapali hata)
        k = {"kimlik": blok_kimligi(dosya, sira, b["metin"]), "dosya": dosya, "sira": sira,
             "metin": b["metin"], "baslik": b["baslik"]}
        if giz:
            k["gizlilik"] = giz
        if dis:
            k["dis"] = True
        cikti.append(k)
    return cikti


# ---------------------------------------------------------------- dizin ve onbellek

def kaynak_dosyalar(kok):
    cikti = []
    for k in KAYNAK_KLASORLER:
        for yol in sorted(glob.glob(os.path.join(kok, k, "*.md"))):
            if os.path.basename(yol) in HARIC_DOSYALAR:
                continue
            cikti.append(yol)
    return cikti


def _imza(kok, dosyalar):
    imza = {}
    for y in dosyalar:
        try:
            st = os.stat(y)
            imza[os.path.relpath(y, kok)] = [st.st_mtime, st.st_size]
        except OSError:
            pass
    return imza


def dizin_kur(kok, dosyalar):
    bloklar = []
    for y in dosyalar:
        try:
            with open(y, "r", encoding="utf-8", errors="replace") as f:
                metin = f.read()
        except OSError:
            continue
        bloklar.extend(bol(metin, os.path.relpath(y, kok)))
    for b in bloklar:   # sir onbellege (ara-dizin.json) ham girmesin
        b["baslik"] = maskele(b["baslik"])
        b["metin"] = maskele(b["metin"])
    df = {}
    for b in bloklar:
        terimler = sozcukler(b["baslik"] + " " + b["metin"])
        tf = {}
        for t in terimler:
            tf[t] = tf.get(t, 0) + 1
        b["tf"] = tf
        b["uzunluk"] = len(terimler)
        for t in tf:
            df[t] = df.get(t, 0) + 1
    n = len(bloklar)
    ort = (sum(b["uzunluk"] for b in bloklar) / float(n)) if n else 0.0
    return {"surum": SURUM, "bloklar": bloklar, "df": df, "n": n, "ort": ort}


def dizin_yukle(kok=None):
    """Onbellegi okur; kaynak dosyalarin mtime/boyutu ya da kumesi degistiyse yeniden kurar ve yazar."""
    kok = kok or kok_dizin()
    onbellek, _ = _yollar(kok)
    dosyalar = kaynak_dosyalar(kok)
    imza = _imza(kok, dosyalar)
    try:
        with open(onbellek, "r", encoding="utf-8") as f:
            veri = json.load(f)
        if veri.get("surum") == SURUM and veri.get("imza") == imza:
            return veri
    except (OSError, ValueError):
        pass
    veri = dizin_kur(kok, dosyalar)
    veri["imza"] = imza
    try:
        os.makedirs(os.path.dirname(onbellek), exist_ok=True)
        gecici = onbellek + ".%d.tmp" % os.getpid()
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(gecici, onbellek)
    except OSError:
        pass
    return veri


# ---------------------------------------------------------------- puanlama

def puanla(dizin, sorgu, uygun=None):
    """[(puan, blok)] yuksekten dusuge; esik alti elenmis.
    uygun(blok) verilirse uygun olmayan bloklar (or. arac icin gizli) goreli esikten ONCE elenir;
    yoksa gizli bir tepe blok esigi yukseltir, siralama ve tavan gizli bloklarla dolar."""
    terimler = list(dict.fromkeys(sozcukler(sorgu)))
    if not terimler or not dizin.get("n"):
        return []
    n, ort, df = dizin["n"], dizin["ort"] or 1.0, dizin["df"]
    sonuc = []
    for b in dizin["bloklar"]:
        p = 0.0
        tf = b["tf"]
        for t in terimler:
            f = tf.get(t)
            if not f:
                continue
            idf = math.log(1.0 + (n - df[t] + 0.5) / (df[t] + 0.5))
            p += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * b["uzunluk"] / ort))
        if p >= ESIK and (uygun is None or uygun(b)):
            sonuc.append((p, b))
    sonuc.sort(key=lambda x: (-x[0], x[1]["dosya"], x[1]["sira"]))
    if sonuc:
        tepe = sonuc[0][0]
        sonuc = [x for x in sonuc if x[0] >= tepe * GORELI_ESIK]
    return sonuc


# ---------------------------------------------------------------- oturum defteri

def _oturum_adi(oturum):
    return re.sub(r"[^A-Za-z0-9_\-]", "_", str(oturum))[:80]


def _cope(yol):
    """Kalici silme yok: once trash, olmazsa sessizce birak."""
    try:
        subprocess.run(["/usr/bin/trash", yol], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except Exception:
        pass


def defter_temizle(defter_dizin, simdi=None):
    simdi = simdi or time.time()
    atilan = 0
    for y in glob.glob(os.path.join(defter_dizin, "*.json")):
        try:
            if simdi - os.path.getmtime(y) > DEFTER_OMUR:
                _cope(y)
                atilan += 1
        except OSError:
            pass
        if atilan >= 3:   # kanca suresi icin kosu basina en cok 3 dosya; kalan sonraki koşuda
            break


def defter_oku(defter_dizin, oturum):
    try:
        with open(os.path.join(defter_dizin, _oturum_adi(oturum) + ".json"), "r", encoding="utf-8") as f:
            v = json.load(f)
        return v.get("bloklar", {}) if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def defter_yaz(defter_dizin, oturum, verilenler, simdi):
    os.makedirs(defter_dizin, exist_ok=True)
    yol = os.path.join(defter_dizin, _oturum_adi(oturum) + ".json")
    bloklar = defter_oku(defter_dizin, oturum)
    for b in verilenler:
        bloklar[b["kimlik"]] = simdi
    gecici = yol + ".%d.tmp" % os.getpid()
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump({"oturum": str(oturum), "bloklar": bloklar}, f, ensure_ascii=False)
    os.replace(gecici, yol)
    # E7: kullanim olcumu icin zamanli kayit (oturum defterinden uzun yasar)
    with open(os.path.join(defter_dizin, "kullanim.jsonl"), "a", encoding="utf-8") as f:
        for b in verilenler:
            f.write(json.dumps({"z": simdi, "oturum": str(oturum), "blok": b["kimlik"],
                                "kaynak": "%s#%d" % (b["dosya"], b["sira"]), "metin": b["metin"][:600]},
                               ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- arama

def _satir(b, arac=None):
    """Blok satiri F6 tek kapisindan gecer (gizlilik, hukuk, sir, dis veri); verilmezse ''."""
    m = cikis_suz(b["metin"], {"arac": arac, "gizlilik": b.get("gizlilik"), "hukuk": "belge",
                               "dis": bool(b.get("dis"))})
    return ("[kaynak:%s#%d] %s" % (b["dosya"], b["sira"], m)) if m else ""


def ara(sorgu, oturum=None, tavan=1500, kok=None, arac=None):
    """En iyi bloklari kaynakli satirlar olarak dondurur; eslesme yoksa ''.
    arac: cagiran arac (claude | codex | agy | gemini; yoksa TENETBRAIN_ARAC). disari-yok yalniz Claude'a."""
    if not sorgu or not sorgu.strip() or tavan <= 0:
        return ""
    if hukuk_icerik_mu(sorgu):  # ortak liste: tenetbrain_ortak.hukuk_icerik_mu
        return ""
    kok = kok or kok_dizin()
    _, defter_dizin = _yollar(kok)
    dizin = dizin_yukle(kok)
    satir_onb = {}

    def uygun(b):  # gizlilik/hukuk/dis veri suzgeci goreli esikten once (F10 codex_incele P2)
        satir_onb[b["kimlik"]] = _satir(b, arac)
        return bool(satir_onb[b["kimlik"]])

    adaylar = puanla(dizin, sorgu, uygun)
    if not adaylar:
        return ""
    verilmis = defter_oku(defter_dizin, oturum) if oturum else {}
    satirlar, secilen, toplam = [], [], 0
    for _, b in adaylar:
        if b["kimlik"] in verilmis:
            continue
        s = satir_onb[b["kimlik"]]
        ek = len(s) + (1 if satirlar else 0)
        if toplam + ek > tavan:
            if not satirlar and tavan > 20 and not b.get("dis"):  # tek blok sigmiyorsa kirp (dis veri kirpilmaz)
                s = s[:tavan - 1].rstrip() + "…"
                ek = len(s)
            else:
                continue
        satirlar.append(s)
        secilen.append(b)
        toplam += ek
        if len(secilen) >= EN_COK_BLOK:
            break
    if oturum and secilen:
        simdi = time.time()
        try:
            defter_temizle(defter_dizin, simdi)
            # kullanim kaydina ham metin degil suzulmus metin (F6)
            defter_yaz(defter_dizin, oturum, [dict(b, metin=_satir(b, arac)) for b in secilen], simdi)
        except OSError:
            pass
    return "\n".join(satirlar)


# ---------------------------------------------------------------- olcum (E7)

def _zaman(s):
    if not s:
        return None
    try:
        s = s.replace("Z", "+00:00")
        if "." in s:
            on, arka = s.split(".", 1)
            kesir = re.match(r"\d+", arka)
            kalan = arka[kesir.end():] if kesir else arka
            s = on + "." + (kesir.group(0)[:6].ljust(6, "0") if kesir else "000000") + kalan
            return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S.%f%z").timestamp()
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z").timestamp()
    except ValueError:
        return None


def _asistan_metinleri(yol):
    """Kayittan [(zaman, katlanmis metin)] asistan mesajlari; hukuk izli oturumda None."""
    cikti = []
    try:
        with open(yol, "r", encoding="utf-8", errors="replace") as f:
            for satir in f:
                try:
                    k = json.loads(satir)
                except ValueError:
                    continue
                if not isinstance(k, dict):
                    continue
                if hukuk_mu(k.get("cwd") or ""):
                    return None
                if k.get("type") != "assistant":
                    continue
                z = _zaman(k.get("timestamp"))
                icerik = (k.get("message") or {}).get("content")
                parcalar = []
                if isinstance(icerik, str):
                    parcalar.append(icerik)
                elif isinstance(icerik, list):
                    for c in icerik:
                        if not isinstance(c, dict):
                            continue
                        if c.get("type") == "text":
                            parcalar.append(c.get("text") or "")
                        elif c.get("type") == "tool_use":
                            parcalar.append(json.dumps(c.get("input"), ensure_ascii=False))
                if z is not None and parcalar:
                    cikti.append((z, katla(" ".join(parcalar))))
    except OSError:
        return None
    return cikti


def _parcalar(metin, uzunluk=6):
    s = _SOZCUK.findall(katla(metin))
    return [" ".join(s[i:i + uzunluk]) for i in range(0, max(0, len(s) - uzunluk + 1))]


def olc(gun=7, kok=None, kayit_kok=None):
    """Verilen bloklarin sonradan asistan mesajinda kullanilip kullanilmadigini sayar. Donus: (n, m, satir)."""
    kok = kok or kok_dizin()
    kayit_kok = kayit_kok or os.environ.get("TENETBRAIN_CLAUDE_KAYIT") or os.path.expanduser("~/.claude/projects")
    _, defter_dizin = _yollar(kok)
    simdi = time.time()
    sinir = simdi - gun * 86400
    girdiler, kalanlar = [], []
    kul = os.path.join(defter_dizin, "kullanim.jsonl")
    try:
        with open(kul, "r", encoding="utf-8") as f:
            for satir in f:
                try:
                    g = json.loads(satir)
                except ValueError:
                    continue
                if simdi - g.get("z", 0) <= KULLANIM_OMUR:
                    kalanlar.append(satir)
                if g.get("z", 0) >= sinir:
                    girdiler.append(g)
    except OSError:
        pass
    # 30 gunden eski olcum kayitlarini dosyadan dusur
    try:
        if os.path.exists(kul):
            with open(kul + ".tmp", "w", encoding="utf-8") as f:
                f.writelines(kalanlar)
            os.replace(kul + ".tmp", kul)
    except OSError:
        pass
    oturum_metin = {}
    n = m = 0
    for g in girdiler:
        o = g.get("oturum") or ""
        if o not in oturum_metin:
            yollar = glob.glob(os.path.join(kayit_kok, "*", _oturum_adi(o) + ".jsonl"))
            yollar = [y for y in yollar if not hukuk_mu(y)]
            oturum_metin[o] = _asistan_metinleri(yollar[0]) if yollar else None
        mesajlar = oturum_metin[o]
        if mesajlar is None:          # kayit yok ya da hukuk oturumu: sayilmaz
            continue
        n += 1
        sonra = " ".join(t for z, t in mesajlar if z > g.get("z", 0))
        if not sonra:
            continue
        kaynak = katla(g.get("kaynak") or "")
        if kaynak and kaynak in sonra:
            m += 1
            continue
        if any(p in sonra for p in _parcalar(g.get("metin") or "")):
            m += 1
    oran = (100.0 * m / n) if n else 0.0
    return n, m, "verilen %d, kullanilan %d, oran %%%.0f (son %d gun)" % (n, m, oran, gun)


# ---------------------------------------------------------------- komut satiri

def main(argv):
    if argv and argv[0] == "olc":
        gun = 7
        if "--gun" in argv:
            try:
                gun = int(argv[argv.index("--gun") + 1])
            except (IndexError, ValueError):
                pass
        print(olc(gun)[2])
        return 0
    tavan, oturum, arac, sorgu = 1500, None, None, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--tavan" and i + 1 < len(argv):
            try:
                tavan = int(argv[i + 1])
            except ValueError:
                pass
            i += 2
            continue
        if a == "--oturum" and i + 1 < len(argv):
            oturum = argv[i + 1]
            i += 2
            continue
        if a == "--arac" and i + 1 < len(argv):
            arac = argv[i + 1]
            i += 2
            continue
        sorgu.append(a)
        i += 1
    if not sorgu:
        print('kullanim: ara.py "<sorgu>" [--tavan N] [--oturum K] [--arac X] | ara.py olc [--gun N]',
              file=sys.stderr)
        return 2
    cikti = ara(" ".join(sorgu), oturum=oturum, tavan=tavan, arac=arac)
    if cikti:
        print(cikti)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
