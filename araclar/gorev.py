#!/usr/bin/python3
"""TenetBrain gorev kaydi ve projeler arasi acik konular (F9; TASARIM 5-5, E11).

Kullanim:
  gorev.py ekle "<baslik>" --proje P [--siradaki S] [--bitis B] [--son-tarih YYYY-AA-GG|GG.AA.YYYY]
                [--sahip K] [--durum acik|suruyor|bekliyor]
  gorev.py guncelle <kimlik> [--durum D] [--siradaki S] [--bitis B] [--son-tarih T] [--sahip K]
                [--baslik B] [--proje P]
  gorev.py liste [--hepsi] [--proje P] [--json]
  gorev.py gecikme [--kuru] [--json]      son tarihi gecmis ya da 7 gundur guncellenmemis acik gorevler;
                                          kuru degilse gunde bir kez hata kuyruguna duser
  gorev.py konu ekle "<konu>" [--projeler a,b] [--sonraki S]
  gorev.py konu kapat <no|metin parcasi>
  gorev.py konu liste [--hepsi] [--json]

Dosyalar: ~/TenetBrain/gorevler.tsv, ~/TenetBrain/konular.md (en cok 60 madde; asinca en eski kapalilar
konular-arsiv.md'ye), gunluk gecikme izi yedekler/gorev-gecikme-son. Hukuk izli metin reddedilir
(hukuk sureleri songunler dosyasinda kalir; F9 onu okumaz). Her metin tenetbrain_ortak suzgecinden gecer.
Yollar TENETBRAIN_KOK ile degisir. Yalniz standart kutuphane, /usr/bin/python3 3.9.
"""
import contextlib
import datetime
import fcntl
import functools
import importlib.util
import json
import os
import re
import sys
import tempfile

BURADA = os.path.dirname(os.path.abspath(__file__))


def _yukle(ad, dosya):
    spec = importlib.util.spec_from_file_location(ad, os.path.join(BURADA, dosya))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ortak = _yukle("tenetbrain_ortak_gorev", "tenetbrain_ortak.py")

ALANLAR = ("kimlik", "proje", "baslik", "durum", "siradaki", "bitis_olcutu", "son_tarih", "sahip", "guncelleme")
DURUMLAR = ("acik", "suruyor", "bekliyor", "bitti", "iptal")
ACIK_DURUMLAR = ("acik", "suruyor", "bekliyor")
BAYAT_GUN = 7
BEKLIYOR_BAYAT_GUN = 30   # dis bagimlilik bekleyen gorev her gun alarm vermesin
KONU_TAVAN = 60
KONU_DESEN = re.compile(r"^- \[(aktif|kapalı|kapali)\] (\d{2}\.\d{2}) · (.*?) · (.*?) · (.*)$")
KONU_BASLIK = ("# Projeler arası açık konular\n\n"
               "> Biçim: `- [aktif|kapalı] GG.AA · konu · ilgili projeler · sonraki adım`. "
               "En çok %d madde; aşınca en eski kapalılar `konular-arsiv.md`'ye iner. "
               "Yazım: `gorev.py konu ekle|kapat|liste`. Hukuk konusu buraya girmez.\n\n" % KONU_TAVAN)


class Ret(Exception):
    """Kullaniciya donen ret (cikis 2)."""


# ---------------------------------------------------------------- yollar ve zaman
def yollar():
    kok = os.environ.get("TENETBRAIN_KOK") or os.path.expanduser("~/TenetBrain")
    return {
        "kok": kok,
        "gorevler": os.path.join(kok, "gorevler.tsv"),
        "konular": os.path.join(kok, "konular.md"),
        "arsiv": os.path.join(kok, "konular-arsiv.md"),
        "gecikme_son": os.path.join(kok, "yedekler", "gorev-gecikme-son"),
    }


def simdi():
    """Sinamada TENETBRAIN_SIMDI (ISO) ile sabitlenir."""
    s = os.environ.get("TENETBRAIN_SIMDI")
    if s:
        return datetime.datetime.fromisoformat(s)
    return datetime.datetime.now().replace(microsecond=0)


def tarih_coz(s):
    """YYYY-AA-GG ya da GG.AA.YYYY -> 'YYYY-AA-GG'; bos -> ''. Gecersiz -> Ret."""
    s = (s or "").strip()
    if not s:
        return ""
    for bicim in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.datetime.strptime(s, bicim).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise Ret("tarih anlaşılmadı: %s (YYYY-AA-GG ya da GG.AA.YYYY)" % s)


# ---------------------------------------------------------------- suzgec
def temiz(metin, ayrac=False):
    """Tek satir; sekme ve satir sonu bosluk olur. ayrac: konu ayraci '·' da atilir."""
    m = " ".join(str(metin or "").replace("\t", " ").split())
    if ayrac:
        m = m.replace("·", ",")
    return m


# Gizlilik on bilgisi ya da <!-- gizli --> isareti: tek satira inince etiket kaybolur (Codex P1), reddedilir
GIZLI_IZ = re.compile(r"gizlilik\s*:|<!--\s*gizli\b", re.I)


def suz(*metinler):
    """Hukuk ya da gizlilik izi varsa Ret; yoksa sirlari maskelenmis tek satir metinler."""
    cikti = []
    for m in metinler:
        if not m:
            cikti.append("")
            continue
        if GIZLI_IZ.search(ortak.katla(str(m))):
            raise Ret("reddedildi: gizlilik etiketli metin görev kaydına girmez (tek satırda etiket korunamaz)")
        s, neden = ortak.cikis_suz_neden(m, {"hedef": "dosya"})
        if neden == "hukuk":
            raise Ret("reddedildi: hukuk izi görev kaydına girmez (hukuk süreleri kendi dosyasında kalır)")
        cikti.append(temiz(s))
    return cikti


# ---------------------------------------------------------------- gorevler.tsv
def gorev_oku():
    yol = yollar()["gorevler"]
    if not os.path.isfile(yol):
        return []
    satirlar = []
    with open(yol, encoding="utf-8") as f:
        for i, s in enumerate(f):
            s = s.rstrip("\n")
            if not s.strip() or (i == 0 and s.startswith("kimlik\t")):
                continue
            p = s.split("\t")
            p += [""] * (len(ALANLAR) - len(p))
            satirlar.append(dict(zip(ALANLAR, p[:len(ALANLAR)])))
    return satirlar


def yaz_atomik(yol, metin):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    fd, gecici = tempfile.mkstemp(prefix=os.path.basename(yol) + ".", suffix=".tmp", dir=os.path.dirname(yol))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(metin)
        os.replace(gecici, yol)
    except BaseException:
        if os.path.exists(gecici):
            os.unlink(gecici)
        raise


@contextlib.contextmanager
def kilit(ad):
    """Oku-degistir-yaz butunu icin dosya kilidi (es zamanli iki sohbet ayni kimligi uretmesin)."""
    y = yollar()
    yol = os.path.join(y["kok"], "yedekler", os.path.basename(y[ad]) + ".kilit")
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def kilitli(ad):
    def sar(fn):
        @functools.wraps(fn)
        def ic(*a, **k):
            with kilit(ad):
                return fn(*a, **k)
        return ic
    return sar


def gorev_yaz(satirlar):
    govde = ["\t".join(ALANLAR)]
    for g in satirlar:
        govde.append("\t".join(temiz(g.get(a, "")) for a in ALANLAR))
    yaz_atomik(yollar()["gorevler"], "\n".join(govde) + "\n")


def yeni_kimlik(satirlar):
    en = 0
    for g in satirlar:
        m = re.match(r"^G(\d+)$", g.get("kimlik", ""))
        if m:
            en = max(en, int(m.group(1)))
    return "G%03d" % (en + 1)


@kilitli("gorevler")
def gorev_ekle(baslik, proje, siradaki="", bitis="", son_tarih="", sahip="", durum="acik"):
    if durum not in DURUMLAR:
        raise Ret("durum: " + "|".join(DURUMLAR))
    baslik, proje, siradaki, bitis, sahip = suz(baslik, proje, siradaki, bitis, sahip)
    if not baslik or not proje:
        raise Ret("başlık ve proje gerekli")
    satirlar = gorev_oku()
    g = {"kimlik": yeni_kimlik(satirlar), "proje": proje, "baslik": baslik, "durum": durum,
         "siradaki": siradaki, "bitis_olcutu": bitis, "son_tarih": tarih_coz(son_tarih),
         "sahip": sahip, "guncelleme": simdi().isoformat()}
    satirlar.append(g)
    gorev_yaz(satirlar)
    return g


@kilitli("gorevler")
def gorev_guncelle(kimlik, **alanlar):
    satirlar = gorev_oku()
    g = next((x for x in satirlar if x["kimlik"] == kimlik), None)
    if g is None:
        raise Ret("görev yok: " + kimlik)
    eslem = {"siradaki": "siradaki", "bitis": "bitis_olcutu", "sahip": "sahip", "baslik": "baslik", "proje": "proje"}
    degisen = False
    for anahtar, alan in eslem.items():
        v = alanlar.get(anahtar)
        if v is not None:
            g[alan] = suz(v)[0]
            degisen = True
    if alanlar.get("son_tarih") is not None:
        g["son_tarih"] = tarih_coz(alanlar["son_tarih"])
        degisen = True
    d = alanlar.get("durum")
    if d is not None:
        if d not in DURUMLAR:
            raise Ret("durum: " + "|".join(DURUMLAR))
        g["durum"] = d
        degisen = True
    if not degisen:
        raise Ret("değişecek alan verilmedi")
    if not g["baslik"] or not g["proje"]:
        raise Ret("başlık ve proje boş olamaz")
    g["guncelleme"] = simdi().isoformat()
    gorev_yaz(satirlar)
    return g


def gecikme_nedeni(g, an=None):
    """Acik gorev icin '' ya da neden ('son tarih gecti 08.12', '9 gundur guncellenmedi')."""
    if g.get("durum") not in ACIK_DURUMLAR:
        return ""
    an = an or simdi()
    bugun = an.strftime("%Y-%m-%d")
    st = g.get("son_tarih") or ""
    if st:
        try:
            st = tarih_coz(st)  # elle duzenlenmis GG.AA.YYYY de okunur
        except Ret:
            return "son tarih okunamadı"
        if st < bugun:
            return "son tarih geçti " + datetime.datetime.strptime(st, "%Y-%m-%d").strftime("%d.%m")
    try:
        gt = datetime.datetime.fromisoformat(g.get("guncelleme") or "")
    except ValueError:
        return "güncelleme zamanı okunamadı"
    if gt.tzinfo is not None and an.tzinfo is None:
        gt = gt.replace(tzinfo=None)
    gun = (an - gt).days
    if gun >= (BEKLIYOR_BAYAT_GUN if g.get("durum") == "bekliyor" else BAYAT_GUN):
        return "%d gündür güncellenmedi" % gun
    return ""


def gecikenler(an=None):
    sonuc = []
    for g in gorev_oku():
        n = gecikme_nedeni(g, an)
        if n:
            d = dict(g)
            d["neden"] = n
            sonuc.append(d)
    return sonuc


def gecikme_kuyruga(geciken, an=None):
    """Gunde bir kez: her geciken gorev hata kuyruguna bir satir. Donus: yazilan sayi (bugun yazildiysa 0)."""
    y = yollar()
    an = an or simdi()
    bugun = an.strftime("%Y-%m-%d")
    try:
        with open(y["gecikme_son"], encoding="utf-8") as f:
            if f.read().strip() == bugun:
                return 0
    except OSError:
        pass
    tenetbrain = _yukle("tenetbrain_gorev", "tenetbrain.py")
    yazilan = 0
    for g in geciken:
        ok, _ = tenetbrain.hata_ekle("görev gecikti: %s %s (%s): %s" % (g["kimlik"], g["proje"], g["neden"], g["baslik"]),
                                arac="tenetbrain", kaynak="gorev", kanit=y["gorevler"])
        yazilan += 1 if ok else 0
    if yazilan == len(geciken):  # kismi basarisizlikta gun isaretlenmez; ertesi cagri yeniden dener
        yaz_atomik(y["gecikme_son"], bugun + "\n")
    return yazilan


# ---------------------------------------------------------------- konular.md
def konu_oku():
    """Donus: (maddeler, diger satirlar yok sayilir). Madde: {durum, tarih, konu, projeler, sonraki}."""
    yol = yollar()["konular"]
    maddeler = []
    if os.path.isfile(yol):
        with open(yol, encoding="utf-8") as f:
            for s in f:
                m = KONU_DESEN.match(s.rstrip("\n"))
                if m:
                    maddeler.append({"durum": "kapalı" if m.group(1) != "aktif" else "aktif", "tarih": m.group(2),
                                     "konu": m.group(3), "projeler": m.group(4), "sonraki": m.group(5)})
    return maddeler


def konu_satiri(k):
    return "- [%s] %s · %s · %s · %s" % (k["durum"], k["tarih"], k["konu"], k["projeler"] or "-", k["sonraki"] or "-")


def konu_yaz(maddeler):
    """Tavan: 60 madde. Asarsa en eski kapalilar arsive iner. Aktifler tavani asarsa Ret."""
    aktif = sum(1 for k in maddeler if k["durum"] == "aktif")
    if aktif > KONU_TAVAN:
        raise Ret("aktif konu tavanı (%d) doldu; önce birini kapat" % KONU_TAVAN)
    inen = []
    while len(maddeler) > KONU_TAVAN:
        i = next(i for i, k in enumerate(maddeler) if k["durum"] != "aktif")
        inen.append(maddeler.pop(i))
    y = yollar()
    if inen:
        eski = ""
        if os.path.isfile(y["arsiv"]):
            with open(y["arsiv"], encoding="utf-8") as f:
                eski = f.read()
        if not eski:
            eski = "# Konular arşivi\n\n> `konular.md` tavanı aşınca inen kapalı konular (eskiden yeniye).\n\n"
        yaz_atomik(y["arsiv"], eski.rstrip("\n") + "\n" + "\n".join(konu_satiri(k) for k in inen) + "\n")
    yaz_atomik(y["konular"], KONU_BASLIK + "\n".join(konu_satiri(k) for k in maddeler) + ("\n" if maddeler else ""))
    return len(inen)


@kilitli("konular")
def konu_ekle(konu, projeler="", sonraki=""):
    konu, projeler, sonraki = suz(konu, projeler, sonraki)
    konu, projeler, sonraki = temiz(konu, True), temiz(projeler, True), temiz(sonraki, True)
    if not konu:
        raise Ret("konu boş")
    maddeler = konu_oku()
    if sum(1 for k in maddeler if k["durum"] == "aktif") >= KONU_TAVAN:
        raise Ret("aktif konu tavanı (%d) doldu; önce birini kapat" % KONU_TAVAN)
    k = {"durum": "aktif", "tarih": simdi().strftime("%d.%m"), "konu": konu, "projeler": projeler, "sonraki": sonraki}
    maddeler.append(k)
    inen = konu_yaz(maddeler)
    return k, inen


@kilitli("konular")
def konu_kapat(secici):
    maddeler = konu_oku()
    aktifler = [k for k in maddeler if k["durum"] == "aktif"]
    secici = (secici or "").strip()
    if secici.isdigit():
        n = int(secici)
        if not 1 <= n <= len(aktifler):
            raise Ret("aktif konu no 1-%d arası" % len(aktifler))
        hedef = aktifler[n - 1]
    else:
        ara = ortak.katla(secici)
        bulunan = [k for k in aktifler if ara and ara in ortak.katla(k["konu"])]
        if len(bulunan) != 1:
            raise Ret("%d konu eşleşti; no ya da daha uzun parça ver" % len(bulunan))
        hedef = bulunan[0]
    hedef["durum"] = "kapalı"
    konu_yaz(maddeler)
    return hedef


def konu_aktif():
    return [k for k in konu_oku() if k["durum"] == "aktif"]


# ---------------------------------------------------------------- komut satiri
def _secenekler(argv, bayraklar, anahtarlar):
    """Basit ayristirici: (konumlar, {anahtar: deger}, {bayrak}). Bilinmeyen -- secenegi Ret."""
    konum, deger, bayrak = [], {}, set()
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in bayraklar:
            bayrak.add(a)
        elif a in anahtarlar:
            if i + 1 >= len(argv):
                raise Ret(a + " değer bekliyor")
            deger[a] = argv[i + 1]
            i += 1
        elif a.startswith("--"):
            raise Ret("bilinmeyen seçenek: " + a)
        else:
            konum.append(a)
        i += 1
    return konum, deger, bayrak


def _gorev_satiri(g):
    ek = []
    if g.get("son_tarih"):
        ek.append("son " + g["son_tarih"])
    if g.get("sahip"):
        ek.append(g["sahip"])
    s = "%s [%s] %s · %s" % (g["kimlik"], g["durum"], g["proje"], g["baslik"])
    if g.get("siradaki"):
        s += " · sıradaki: " + g["siradaki"]
    if ek:
        s += " (" + ", ".join(ek) + ")"
    if g.get("neden"):
        s += " ! " + g["neden"]
    return s


GOREV_ANAHTAR = ("--proje", "--siradaki", "--bitis", "--son-tarih", "--sahip", "--durum", "--baslik")


def komut_ekle(argv):
    k, d, _ = _secenekler(argv, (), GOREV_ANAHTAR)
    if len(k) != 1:
        raise Ret('kullanım: gorev.py ekle "<başlık>" --proje P ...')
    g = gorev_ekle(k[0], d.get("--proje", ""), d.get("--siradaki", ""), d.get("--bitis", ""),
                   d.get("--son-tarih", ""), d.get("--sahip", ""), d.get("--durum", "acik"))
    print("eklendi: " + _gorev_satiri(g))
    return 0


def komut_guncelle(argv):
    k, d, _ = _secenekler(argv, (), GOREV_ANAHTAR)
    if len(k) != 1:
        raise Ret("kullanım: gorev.py guncelle <kimlik> --durum D ...")
    g = gorev_guncelle(k[0], durum=d.get("--durum"), siradaki=d.get("--siradaki"), bitis=d.get("--bitis"),
                       son_tarih=d.get("--son-tarih"), sahip=d.get("--sahip"), baslik=d.get("--baslik"),
                       proje=d.get("--proje"))
    print("güncellendi: " + _gorev_satiri(g))
    return 0


def komut_liste(argv):
    _, d, b = _secenekler(argv, ("--hepsi", "--json"), ("--proje",))
    satirlar = [g for g in gorev_oku() if "--hepsi" in b or g["durum"] in ACIK_DURUMLAR]
    if d.get("--proje"):
        satirlar = [g for g in satirlar if g["proje"] == d["--proje"]]
    for g in satirlar:
        n = gecikme_nedeni(g)
        if n:
            g["neden"] = n
    if "--json" in b:
        print(json.dumps(satirlar, ensure_ascii=False, indent=1))
    else:
        for g in satirlar:
            print(_gorev_satiri(g))
        if not satirlar:
            print("görev yok")
    return 0


def komut_gecikme(argv):
    _, _, b = _secenekler(argv, ("--kuru", "--json"), ())
    geciken = gecikenler()
    yazilan = 0 if "--kuru" in b or not geciken else gecikme_kuyruga(geciken)
    if "--json" in b:
        print(json.dumps({"geciken": geciken, "kuyruga": yazilan}, ensure_ascii=False, indent=1))
    else:
        for g in geciken:
            print(_gorev_satiri(g))
        print("geciken %d; kuyruğa %d" % (len(geciken), yazilan))
    return 0


def komut_konu(argv):
    if not argv:
        raise Ret("kullanım: gorev.py konu ekle|kapat|liste")
    alt, argv = argv[0], argv[1:]
    if alt == "ekle":
        k, d, _ = _secenekler(argv, (), ("--projeler", "--sonraki"))
        if len(k) != 1:
            raise Ret('kullanım: gorev.py konu ekle "<konu>" [--projeler a,b] [--sonraki S]')
        madde, inen = konu_ekle(k[0], d.get("--projeler", ""), d.get("--sonraki", ""))
        print("eklendi: " + konu_satiri(madde) + (" (arşive inen %d)" % inen if inen else ""))
        return 0
    if alt == "kapat":
        k, _, _ = _secenekler(argv, (), ())
        if len(k) != 1:
            raise Ret("kullanım: gorev.py konu kapat <no|metin parçası>")
        print("kapandı: " + konu_satiri(konu_kapat(k[0])))
        return 0
    if alt == "liste":
        _, _, b = _secenekler(argv, ("--hepsi", "--json"), ())
        maddeler = konu_oku() if "--hepsi" in b else konu_aktif()
        if "--json" in b:
            print(json.dumps(maddeler, ensure_ascii=False, indent=1))
        else:
            for i, k in enumerate(maddeler, 1):
                print("%d. %s" % (i, konu_satiri(k)))
            if not maddeler:
                print("konu yok")
        return 0
    raise Ret("kullanım: gorev.py konu ekle|kapat|liste")


def main(argv):
    tablo = {"ekle": komut_ekle, "guncelle": komut_guncelle, "liste": komut_liste,
             "gecikme": komut_gecikme, "konu": komut_konu}
    if not argv or argv[0] not in tablo:
        print(__doc__.strip().split("\n\n")[1])
        return 2
    try:
        return tablo[argv[0]](argv[1:])
    except Ret as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
