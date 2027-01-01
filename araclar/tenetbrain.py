#!/usr/bin/python3
"""TenetBrain tek komut: esitle, doktor, kontrol, hata, proje, geri-al, yedekle, durum, makbuz, devral, ara, havuz.

Kullanim: /usr/bin/python3 ~/TenetBrain/araclar/tenetbrain.py <komut> [secenekler]
Yalniz standart kutuphane; /usr/bin/python3 3.9 ile calisir.
Sinama icin ortam gecersiz kilmalari: TENETBRAIN_KOK, TENETBRAIN_CLAUDE_MD, TENETBRAIN_CODEX_DIR,
TENETBRAIN_GEMINI_DIR, TENETBRAIN_YEDEK_KOK (Drive yedek klasoru), TENETBRAIN_TRASH (cop komutu ya da "yok"),
TENETBRAIN_HAVUZ_ARAC (havuz.py yolu).
"""
import datetime
import difflib
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ARACLAR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ARACLAR)
from tenetbrain_ortak import belge_hukuk_izi, cikis_suz, cikis_suz_neden, hukuk_mu, maskele  # noqa: E402,F401

IMPORT_SATIRI = "@~/TenetBrain/TENETBRAIN.md"
BASLIK_ISARET = "<!-- TENETBRAIN URETILDI"
TAVAN_TENETBRAIN = 4096
TAVAN_CLAUDE = 22 * 1024
TAVAN_PROJE_AGENTS = 1536
TAVAN_DURUM = 3000
YEDEK_TUT = 7
KUYRUK_BASLIK = "zaman\tarac\tkaynak\tbelirti\tkanit_yolu"
PROJE_BASLIK = "ad\tyol\tprofil\teklenme"
PROFILLER = ("yazilim", "oyun", "video", "icerik")
CLAUDE_ETIKET = "claude-CLAUDE.md"


# ---------------------------------------------------------------- yollar
def yollar():
    ev = os.path.expanduser
    kok = os.environ.get("TENETBRAIN_KOK") or ev("~/TenetBrain")
    codex = os.environ.get("TENETBRAIN_CODEX_DIR") or ev("~/.codex")
    gemini = os.environ.get("TENETBRAIN_GEMINI_DIR") or ev("~/.gemini/config")
    return {
        "kok": kok,
        "tenetbrain": os.path.join(kok, "TENETBRAIN.md"),
        "kurallar": os.path.join(kok, "kurallar"),
        "yerel": os.path.join(kok, "adaptorler", "yerel"),
        "uretilen": os.path.join(kok, "adaptorler", "uretilen.json"),
        "yedek": os.path.join(kok, "yedekler"),
        "son": os.path.join(kok, "yedekler", "esitle-son"),
        "kuyruk": os.path.join(kok, "acik-kaynak", "hata-kuyrugu.tsv"),
        "projeler": os.path.join(kok, "projeler.tsv"),
        "claude": os.environ.get("TENETBRAIN_CLAUDE_MD") or ev("~/.claude/CLAUDE.md"),
        "codex_agents": os.path.join(codex, "AGENTS.md"),
        "codex_hooks": os.path.join(codex, "hooks.json"),
        "codex_config": os.path.join(codex, "config.toml"),
        "gemini_md": os.path.join(gemini, "GEMINI.md"),
        "gemini_hooks": os.path.join(gemini, "hooks.json"),
    }


def simdi():
    return datetime.datetime.now().astimezone()


def zaman_iso():
    return simdi().isoformat(timespec="seconds")


def sha(metin):
    if isinstance(metin, str):
        metin = metin.encode("utf-8")
    return hashlib.sha256(metin).hexdigest()


def oku(yol):
    try:
        with open(yol, "r", encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, NotADirectoryError):
        return None


def yaz_atomik(yol, metin):
    """Sembolik baglantiyi izleyerek asil dosyaya yazar; izinleri korur; benzersiz gecici ad."""
    hedef = os.path.realpath(yol)
    d = os.path.dirname(hedef)
    if d:
        os.makedirs(d, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=d or ".", prefix=".tenetbrain-", suffix=".yaz")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(metin)
        if os.path.exists(hedef):
            shutil.copymode(hedef, gecici)
        else:
            os.chmod(gecici, 0o644)
        os.replace(gecici, hedef)
    except BaseException:
        if os.path.exists(gecici):
            os.rename(gecici, gecici + ".yarim")
        raise


def temizle(metin):
    metin = re.sub(r"[\t\r\n\x0b\x0c]+", " ", metin or "")
    return re.sub(r" {2,}", " ", metin).strip()


def satir_farki(a, b):
    """(eklenen, silinen) satir sayisi."""
    a = (a or "").splitlines()
    b = (b or "").splitlines()
    ek = sil = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            sil += i2 - i1
        if tag in ("replace", "insert"):
            ek += j2 - j1
    return ek, sil


# ---------------------------------------------------------------- hata kuyrugu
def kuyruk_hazirla(y):
    os.makedirs(os.path.dirname(y["kuyruk"]), exist_ok=True)
    try:
        fd = os.open(y["kuyruk"], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(KUYRUK_BASLIK + "\n")


def hata_ekle(belirti, arac=None, kaynak="elle", kanit=""):
    """Kuyruga satir ekler. Donus: (basari, ileti)."""
    y = yollar()
    if hukuk_mu(belirti, kanit) or cikis_suz_neden(belirti + "\n" + (kanit or ""), {"hedef": "dosya"})[1] == "hukuk":
        return False, "reddedildi: hukuk izi hata kuyruguna girmez"  # F6: icerik de suzulur
    arac = arac or os.environ.get("TENETBRAIN_ARAC") or "bilinmiyor"
    belirti = maskele(temizle(belirti))[:300]
    kanit = maskele(temizle(kanit))
    if not belirti:
        return False, "bos belirti"
    satir = "\t".join([zaman_iso(), temizle(arac), temizle(kaynak), belirti, kanit])
    kuyruk_hazirla(y)
    with open(y["kuyruk"], "a", encoding="utf-8") as f:
        f.write(satir + "\n")
    return True, "kuyruga eklendi"


def kuyruk_bekleyen():
    metin = oku(yollar()["kuyruk"]) or ""
    satirlar = [s for s in metin.splitlines() if s.strip()]
    if satirlar and satirlar[0].startswith("zaman\t"):
        satirlar = satirlar[1:]
    return len(satirlar)


def kuyruk_al():
    """Kuyrugu atomik olarak yedekler/kuyruk-<zaman>.tsv'ye tasir; yerinde yalniz baslik kalir."""
    y = yollar()
    if kuyruk_bekleyen() == 0:
        return None
    os.makedirs(y["yedek"], exist_ok=True)
    ad = simdi().strftime("%Y%m%d-%H%M%S")
    hedef = os.path.join(y["yedek"], "kuyruk-%s.tsv" % ad)
    n = 2
    while os.path.exists(hedef):
        hedef = os.path.join(y["yedek"], "kuyruk-%s-%d.tsv" % (ad, n))
        n += 1
    os.rename(y["kuyruk"], hedef)  # ayni dosya sisteminde atomik
    kuyruk_hazirla(y)
    return hedef


def komut_hata(argv):
    if argv == ["bekleyen"]:
        print(kuyruk_bekleyen())
        return 0
    if argv == ["ayikla", "--al"]:
        hedef = kuyruk_al()
        print(hedef if hedef else "0")
        return 0
    kullanim = ('kullanim: tenetbrain.py hata "<belirti>" [--arac X] [--kanit YOL] [--kaynak K] '
                '| hata bekleyen | hata ayikla --al')
    if argv and argv[0] in ("bekleyen", "ayikla"):
        print("taninmayan alt komut bicimi: hata %s\n%s" % (" ".join(argv), kullanim), file=sys.stderr)
        return 2
    arac, kanit, kaynak, belirti = None, "", "elle", None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("-") and not (a in ("--arac", "--kaynak", "--kanit") and i + 1 < len(argv)):
            print("taninmayan secenek: %s\n%s" % (a, kullanim), file=sys.stderr)
            return 2
        if a in ("--arac", "--kaynak", "--kanit") and i + 1 < len(argv):
            if a == "--arac":
                arac = argv[i + 1]
            elif a == "--kaynak":
                kaynak = argv[i + 1]
            else:
                kanit = argv[i + 1]
            i += 2
            continue
        belirti = a if belirti is None else belirti + " " + a
        i += 1
    if not belirti:
        print('kullanim: tenetbrain.py hata "<belirti>" [--arac X] [--kanit YOL] [--kaynak K] '
              '| hata bekleyen | hata ayikla --al', file=sys.stderr)
        return 2
    ok, ileti = hata_ekle(belirti, arac=arac, kaynak=kaynak, kanit=kanit)
    print(ileti, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 3


# ---------------------------------------------------------------- hukuk taramasi
def kural_dosyalari(y):
    dosyalar = [y["tenetbrain"]]
    for kok in (y["kurallar"], y["yerel"]):
        for d, _, fs in os.walk(kok):
            dosyalar.extend(os.path.join(d, f) for f in sorted(fs) if not f.startswith("."))
    return dosyalar


def hukuk_taramasi(y):
    """TENETBRAIN.md, kurallar/ ve adaptorler/yerel/ icinde hukuk izi olan dosyalar (goreli yol)."""
    bulunan = []
    for yol in kural_dosyalari(y):
        metin = oku(yol)
        if metin and belge_hukuk_izi(metin):
            bulunan.append(os.path.relpath(yol, y["kok"]))
    return bulunan


# ---------------------------------------------------------------- uretim
def baslik(govde, kaynak_ad):
    return ("%s · kaynak ~/TenetBrain/TENETBRAIN.md + adaptorler/yerel/%s · zaman %s · ozet sha256:%s · "
            "ELLE DUZENLEME: degisiklik TENETBRAIN.md ya da yerel eke yazilir, sonra tenetbrain.py esitle -->"
            % (BASLIK_ISARET, kaynak_ad, zaman_iso(), sha(govde)[:12]))


def govde_uret(tenetbrain_metin, yerel_metin):
    govde = tenetbrain_metin.rstrip("\n") + "\n"
    yerel_metin = (yerel_metin or "").strip("\n")
    if yerel_metin:
        govde += "\n<!-- YEREL EK (adaptorler/yerel) -->\n" + yerel_metin + "\n"
    return govde


KANCA_ACILIS = "kanca_acilis.py"
KANCA_SUREKLILIK = "kanca_sureklilik.py"
BIZIM_KANCA = re.compile(r"(?:^|[/\s\"'])kanca_[a-z_]+\.py\b")


def kanca_komutu(arac, betik=KANCA_ACILIS):
    return "/usr/bin/python3 %s %s" % (os.path.join(ARACLAR, betik), arac)


def bizim_kanca_mi(handler, betik=None):
    """TenetBrain'in urettigi kanca (araclar/kanca_*.py) mi; betik verilirse yalniz o betik
    (esitle bir olayda yalniz kendi betigini yeniler, baska TenetBrain kancasini silmez)."""
    if not isinstance(handler, dict):
        return False
    komut = str(handler.get("command", ""))
    if betik:
        return bool(re.search(r"(?:^|[/\s\"'])" + re.escape(betik) + r"\b", komut))
    return bool(BIZIM_KANCA.search(komut))


# Codex olaylari (ikili semasi: session-start, pre-compact, stop, user-prompt-submit .command.input)
CODEX_KANCALARI = [
    ("SessionStart", "startup|resume|clear|compact", KANCA_ACILIS),
    ("PreCompact", None, KANCA_SUREKLILIK),
    ("Stop", None, KANCA_SUREKLILIK),
    ("UserPromptSubmit", None, KANCA_SUREKLILIK),
]


def json_oku(metin):
    try:
        veri = json.loads(metin) if metin else {}
    except ValueError:
        veri = {}
    return veri if isinstance(veri, dict) else {}


def codex_hooks_uret(eski_metin):
    """Codex hooks.json: {"hooks": {Olay: [{matcher, hooks:[{type,command,timeout}]}]}}.
    Baska kancalar korunur, eski TenetBrain girdisi degistirilir."""
    veri = json_oku(eski_metin)
    kancalar = veri.setdefault("hooks", {})
    if not isinstance(kancalar, dict):
        kancalar = veri["hooks"] = {}
    for olay, matcher, betik in CODEX_KANCALARI:
        yeni = []
        for g in kancalar.get(olay) or []:
            if isinstance(g, dict) and isinstance(g.get("hooks"), list):
                kalan = [h for h in g["hooks"] if not bizim_kanca_mi(h, betik)]
                if not kalan:
                    continue  # yalniz TenetBrain kancasi olan grup yeniden yazilir
                if len(kalan) != len(g["hooks"]):
                    g = dict(g, hooks=kalan)  # ayni gruptaki baska kancalar korunur
            yeni.append(g)
        grup = {"hooks": [{"type": "command", "command": kanca_komutu("codex", betik), "timeout": 10}]}
        if matcher:
            grup = dict({"matcher": matcher}, **grup)
        yeni.append(grup)
        kancalar[olay] = yeni
    return json.dumps(veri, ensure_ascii=False, indent=2) + "\n"


def gemini_hooks_uret(eski_metin):
    """agy hooks.json: {"<kanca adi>": {"SessionStart": [{type,command,timeout}]}} (duz liste)."""
    veri = json_oku(eski_metin)
    veri["tenetbrain-acilis"] = {"SessionStart": [{"type": "command", "command": kanca_komutu("agy"), "timeout": 10}]}
    # agy'de PreCompact ve UserPromptSubmit karsiligi yok (ikilideki resmi belge); yalniz Stop.
    veri["tenetbrain-sureklilik"] = {"Stop": [{"type": "command", "command": kanca_komutu("agy", KANCA_SUREKLILIK),
                                          "timeout": 10}]}
    return json.dumps(veri, ensure_ascii=False, indent=2) + "\n"


def claude_uret(eski_metin):
    """Ilk satir tam olarak IMPORT_SATIRI olur; baska satirdaki ayni satir ilk satira tasinir
    (iki kez eklenmez); dosyanin kalani degismez."""
    eski_metin = eski_metin or ""
    satirlar = eski_metin.split("\n")
    if satirlar[0] == IMPORT_SATIRI:
        return eski_metin
    kalan = [s for s in satirlar if s != IMPORT_SATIRI]
    return IMPORT_SATIRI + "\n" + "\n".join(kalan)


def uretilmis_mi(metin):
    return bool(metin) and metin.startswith(BASLIK_ISARET)


def govde_ayir(metin):
    """Uretilmis dosyanin baslik satiri disindaki kismi."""
    if not uretilmis_mi(metin):
        return None
    return metin.split("\n", 1)[1] if "\n" in metin else ""


def uretilen_oku(y):
    try:
        v = json.loads(oku(y["uretilen"]) or "{}")
        return v.get("dosyalar") or {}
    except ValueError:
        return {}


def elle_eklenenler(taban, simdiki):
    """taban'da olmayip simdiki'de bulunan satirlar ve silinen satir sayisi."""
    a = (taban or "").splitlines()
    b = (simdiki or "").splitlines()
    ek, sil = [], 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            sil += i2 - i1
        if tag in ("replace", "insert"):
            ek.extend(b[j1:j2])
    while ek and not ek[-1].strip():
        ek.pop()
    while ek and not ek[0].strip():
        ek.pop(0)
    return ek, sil


def planla(y):
    """Donus: (plan, bilgiler). plan: [(etiket, yol, yeni_metin, gocler)];
    gocler: {yerel_yol: yeni yerel ek}; bilgiler: kuyruga dusecek bilgi satirlari."""
    tenetbrain = oku(y["tenetbrain"])
    if tenetbrain is None:
        raise SystemExit("hata: TENETBRAIN.md yok: " + y["tenetbrain"])
    boyut = len(tenetbrain.encode("utf-8"))
    if boyut > TAVAN_TENETBRAIN:
        raise SystemExit("hata (T1): TENETBRAIN.md %d bayt, tavan %d; uretim yapilmadi" % (boyut, TAVAN_TENETBRAIN))
    izli = hukuk_taramasi(y)
    if izli:
        raise SystemExit("hata: hukuk izi bulundu, uretim yapilmadi: " + ", ".join(izli))
    kayit = uretilen_oku(y)
    plan, bilgiler = [], []
    for etiket, anahtar, yerel_ad in (("codex-AGENTS.md", "codex_agents", "codex.md"),
                                       ("gemini-GEMINI.md", "gemini_md", "gemini.md")):
        yol = y[anahtar]
        eski = oku(yol)
        yerel_yol = os.path.join(y["yerel"], yerel_ad)
        yerel = oku(yerel_yol)
        gocler = {}
        if yerel is None:
            yerel = ""
            gocler[yerel_yol] = yerel
        eski_m = maskele(eski) if eski else eski  # yerel ek git'te izlenir: sirlar maskelenir
        if eski_m and cikis_suz_neden(eski_m, {"hedef": "dosya", "hukuk": "belge"})[1] == "hukuk" \
                and not uretilmis_mi(eski) and eski_m.strip() not in yerel:
            raise SystemExit("hata: %s icinde hukuk izi var; uretim yapilmadi" % yol)  # F6 tek kapi
        if eski_m and eski_m.strip() and not uretilmis_mi(eski) and eski_m.strip() not in yerel:
            # yonetilmeyen (elle yazilmis) hedef icerigi yerel eke tasinir, kaybolmaz
            if belge_hukuk_izi(eski_m):
                raise SystemExit("hata: %s icinde hukuk izi var; uretim yapilmadi" % yol)
            yerel = (yerel.rstrip("\n") + "\n\n" + eski_m) if yerel.strip() else eski_m
            gocler[yerel_yol] = yerel
        elif uretilmis_mi(eski) and kayit.get(yol) and kayit[yol] != sha(eski):
            # E14: uretilmis dosyaya elle eklenen satirlar yerel eke GOC olarak tasinir
            onceki = oku(os.path.join(y["son"], etiket))
            taban = govde_ayir(onceki) if uretilmis_mi(onceki) else govde_uret(tenetbrain, yerel)
            ek, sil = elle_eklenenler(taban, govde_ayir(eski))
            ek = [maskele(s) for s in ek]  # yerel ek git'te izlenir: sirlar maskelenir
            if ek and (belge_hukuk_izi("\n".join(ek)) or cikis_suz_neden(
                    "\n".join(ek), {"hedef": "dosya", "hukuk": "belge"})[1] == "hukuk"):
                raise SystemExit("hata: %s icindeki elle eklemede hukuk izi var; uretim yapilmadi" % yol)
            if ek:
                blok = "<!-- GÖÇ %s · elle eklenen satirlar (%s) -->\n%s\n" % (zaman_iso(), yol, "\n".join(ek))
                yerel = (yerel.rstrip("\n") + "\n\n" + blok) if yerel.strip() else blok
                gocler[yerel_yol] = yerel
            bilgiler.append("esitle: elle degisiklik %s; +%d satir yerel eke (%s) tasindi, -%d satir yedekte"
                            % (yol, len(ek), yerel_ad, sil))
        govde = govde_uret(tenetbrain, yerel)
        if eski is not None and govde_ayir(eski) == govde:
            yeni = eski  # icerik ayni: zaman damgasi degismesin
        else:
            yeni = baslik(govde, yerel_ad) + "\n" + govde
        plan.append((etiket, yol, yeni, gocler))
    plan.append(("codex-hooks.json", y["codex_hooks"], codex_hooks_uret(oku(y["codex_hooks"])), {}))
    plan.append(("gemini-hooks.json", y["gemini_hooks"], gemini_hooks_uret(oku(y["gemini_hooks"])), {}))
    plan.append((CLAUDE_ETIKET, y["claude"], claude_uret(oku(y["claude"])), {}))
    return plan, bilgiler


def damga():
    return simdi().strftime("%Y%m%d-%H%M")


def yedek_dizini_ac(y, tur):
    taban = os.path.join(y["yedek"], "esitle")
    os.makedirs(taban, exist_ok=True)
    ad = damga()
    d = os.path.join(taban, ad)
    n = 2
    while os.path.exists(d):
        d = os.path.join(taban, "%s-%d" % (ad, n))
        n += 1
    os.makedirs(d)
    return d, {"tur": tur, "zaman": zaman_iso(), "dosyalar": {}}


def yedege_al(yedek_dir, manifest, etiket, yol):
    var = os.path.exists(yol)
    if var:
        shutil.copy2(yol, os.path.join(yedek_dir, etiket))
    manifest["dosyalar"][etiket] = {"yol": yol, "vardi": var}


def manifest_yaz(yedek_dir, manifest):
    yaz_atomik(os.path.join(yedek_dir, "manifest.json"), json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")


def komut_esitle(argv):
    kuru = "--kuru" in argv
    y = yollar()
    plan, bilgiler = planla(y)
    degisen = [(e, yol, yeni, g) for (e, yol, yeni, g) in plan if oku(yol) != yeni]
    if kuru:
        for etiket, yol, yeni, gocler in plan:
            durum = "YAZILACAK" if oku(yol) != yeni else "degismez"
            print("== %s  %s  [%s]  sha256:%s  %d bayt" % (etiket, yol, durum, sha(yeni), len(yeni.encode("utf-8"))))
            for s in yeni.split("\n")[:5]:
                print("   | " + s[:160])
            for gy, gm in gocler.items():
                print("   > yerel ek guncellenecek: %s (%d bayt)" % (gy, len(gm.encode("utf-8"))))
        for b in bilgiler:
            print("   ! " + b)
        print("kuru kosu: %d hedef, %d degisecek; hicbir dosya yazilmadi" % (len(plan), len(degisen)))
        return 0
    for etiket, yol, yeni, gocler in plan:
        for gy, gm in gocler.items():
            if oku(gy) != gm:
                yaz_atomik(gy, gm)
    if degisen:
        yedek_dir, manifest = yedek_dizini_ac(y, "esitle")
        for etiket, yol, yeni, g in degisen:
            yedege_al(yedek_dir, manifest, etiket, yol)
        manifest_yaz(yedek_dir, manifest)
        for etiket, yol, yeni, g in degisen:
            yaz_atomik(yol, yeni)
    for etiket, yol, yeni, g in plan:
        if etiket.endswith(".md") and etiket != CLAUDE_ETIKET:
            son = os.path.join(y["son"], etiket)
            if oku(son) != yeni:
                yaz_atomik(son, yeni)  # E14 karsilastirmasi icin son uretilen hal (git disi)
    for b in bilgiler:
        hata_ekle(b, arac="tenetbrain", kaynak="esitle")
    kayit = {"surum": 1, "zaman": zaman_iso(), "dosyalar": {}}
    for etiket, yol, yeni, g in plan:
        if etiket != CLAUDE_ETIKET:
            kayit["dosyalar"][yol] = sha(yeni)
    if uretilen_oku(y) != kayit["dosyalar"]:
        yaz_atomik(y["uretilen"], json.dumps(kayit, ensure_ascii=False, indent=2) + "\n")
    print("esitle: %d hedef, %d yazildi%s" % (len(plan), len(degisen),
                                             ("; %d elle degisiklik yerel eke" % len(bilgiler)) if bilgiler else ""))
    havuz_esitle(y)
    return 0


# ---------------------------------------------------------------- ortak-havuz ortak havuzu (Duet, dot, Grok icin Drive klasoru)
HAVUZ_SURE = 180


def havuz_kos(y, argv):
    """~/Projects/ortak-havuz aracini TenetBrain'teki ayarla kosar. Donus: (kod, cikti); ayar yoksa (None, '')."""
    ayar = os.path.join(y["kok"], "adaptorler", "havuz", "ayar.json")
    if not os.path.isfile(ayar):
        return None, ""
    arac = os.environ.get("TENETBRAIN_HAVUZ_ARAC") or os.path.expanduser("~/Projects/ortak-havuz/havuz.py")
    if not os.path.isfile(arac):
        return 3, "ortak-havuz araci yok (SSD takili mi?): " + arac
    try:
        p = subprocess.run(["/usr/bin/python3", arac, "--ayar", ayar] + list(argv), capture_output=True, text=True,
                           timeout=HAVUZ_SURE)
    except subprocess.TimeoutExpired:
        return 1, "ortak-havuz %d saniyede bitmedi" % HAVUZ_SURE
    return p.returncode, (p.stdout + p.stderr).strip()


def havuz_esitle(y):
    """esitle sonunda: once GELEN notlari alinir, sonra KART ve PROJELER uretilir. Hata esitlemeyi dusurmez,
    kuyruga yazilir."""
    for komut in ("topla", "uret"):
        kod, cikti = havuz_kos(y, [komut])
        if kod is None:
            return
        satirlar = maskele(cikti).splitlines() or ["cikti yok"]
        print("havuz %s: %s" % (komut, satirlar[-1] if kod == 0 else "HATA %d, %s" % (kod, satirlar[0])))
        if kod:  # kuyruga yalniz kod girer: ileti not icerigi tasiyabilir, hukuk sozcugu kaydi reddettirir
            tamam, ileti = hata_ekle("havuz %s basarisiz (cikis %d); ayrinti: tenetbrain.py havuz %s --kuru"
                                     % (komut, kod, komut), arac="tenetbrain", kaynak="esitle")
            if not tamam:
                print("havuz hatasi kuyruga yazilamadi: " + ileti)


def komut_havuz(argv):
    """tenetbrain.py havuz [uret|topla|doktor|talimat] ...: havuz.py'ye aktarir; secenek yoksa topla + uret."""
    y = yollar()
    if not argv:
        havuz_esitle(y)
        return 0
    kod, cikti = havuz_kos(y, argv)
    if kod is None:
        print("havuz ayari yok: adaptorler/havuz/ayar.json", file=sys.stderr)
        return 1
    print(maskele(cikti))
    return kod


# ---------------------------------------------------------------- geri-al
def claude_ilk_satir_geri(simdiki, yedek):
    """CLAUDE.md icin yalniz ilk satir duzeni geri alinir; sonradan eklenen kurallar korunur.
    Donus: yeni metin, ya da dosya esitle ile acildiysa ve baska icerik yoksa None."""
    satirlar = (simdiki or "").split("\n")
    if satirlar and satirlar[0] == IMPORT_SATIRI:
        satirlar = satirlar[1:]
    if yedek is None:
        kalan = "\n".join(satirlar)
        return None if not kalan.strip() else kalan
    ys = yedek.split("\n")
    if IMPORT_SATIRI in ys:  # esitle satiri baska yerden tasimisti: eski yerine koy
        k = ys.index(IMPORT_SATIRI)
        satirlar.insert(min(k, len(satirlar)), IMPORT_SATIRI)
    return "\n".join(satirlar)


def komut_geri_al(argv):
    y = yollar()
    taban = os.path.join(y["yedek"], "esitle")

    def sira(d):
        p = os.path.basename(d).split("-")
        return (p[0], p[1] if len(p) > 1 else "", int(p[2]) if len(p) > 2 and p[2].isdigit() else 1)

    adaylar = []
    for d in sorted(glob.glob(os.path.join(taban, "*")), key=sira):
        m = oku(os.path.join(d, "manifest.json"))
        try:
            m = json.loads(m) if m else None
        except ValueError:
            m = None
        if m and m.get("tur") == "esitle" and not m.get("geri_alindi"):
            adaylar.append((d, m))
    if not adaylar:
        print("geri-al: geri alinacak esitle yedegi yok", file=sys.stderr)
        return 1
    kaynak_dir, kaynak_m = adaylar[-1]
    yeni_dir, yeni_m = yedek_dizini_ac(y, "geri-al")
    yeni_m["kaynak"] = os.path.basename(kaynak_dir)
    rapor = []
    for etiket, bilgi in kaynak_m["dosyalar"].items():
        yol = bilgi["yol"]
        simdiki = oku(yol)
        yedege_al(yeni_dir, yeni_m, etiket, yol)  # mevcut hal yeni yedege (silme yok)
        eski = oku(os.path.join(kaynak_dir, etiket)) if bilgi["vardi"] else None
        if etiket == CLAUDE_ETIKET:
            hedef = claude_ilk_satir_geri(simdiki, eski)
        else:
            hedef = eski
        if hedef is None:
            if os.path.exists(yol):
                os.rename(yol, os.path.join(yeni_dir, etiket + ".kaldirildi"))
            ek, sil = 0, len((simdiki or "").splitlines())
        else:
            if hedef != simdiki:
                yaz_atomik(yol, hedef)
            ek, sil = satir_farki(simdiki, hedef)
        rapor.append("%s +%d/-%d satir%s" % (etiket, ek, sil, " (yalniz ilk satir)" if etiket == CLAUDE_ETIKET else ""))
    # geri konan hal yeni taban olur: sonraki esitle geri almayi "elle degisiklik" sanmasin
    kayit = uretilen_oku(y)
    for etiket, bilgi in kaynak_m["dosyalar"].items():
        if etiket == CLAUDE_ETIKET:
            continue
        simdiki = oku(bilgi["yol"])
        if simdiki is None:
            kayit.pop(bilgi["yol"], None)
        else:
            kayit[bilgi["yol"]] = sha(simdiki)
        if etiket.endswith(".md") and uretilmis_mi(simdiki):
            yaz_atomik(os.path.join(y["son"], etiket), simdiki)
    yaz_atomik(y["uretilen"], json.dumps({"surum": 1, "zaman": zaman_iso(), "dosyalar": kayit},
                                         ensure_ascii=False, indent=2) + "\n")
    manifest_yaz(yeni_dir, yeni_m)
    kaynak_m["geri_alindi"] = os.path.basename(yeni_dir)
    manifest_yaz(kaynak_dir, kaynak_m)
    print("geri-al: %s geri kondu; onceki hal %s" % (os.path.basename(kaynak_dir), yeni_dir))
    for r in rapor:
        print("  " + r)
    return 0


# ---------------------------------------------------------------- projeler
def projeler_oku(y):
    metin = oku(y["projeler"]) or ""
    satirlar = []
    for s in metin.splitlines():
        if not s.strip() or s.startswith("ad\t"):
            continue
        p = s.split("\t")
        while len(p) < 4:
            p.append("")
        satirlar.append(p[:4])
    return satirlar


def komut_proje(argv):
    y = yollar()
    if not argv or argv[0] not in ("ekle", "listele"):
        print("kullanim: tenetbrain.py proje ekle <yol> [--profil yazilim|oyun|video|icerik] | proje listele",
              file=sys.stderr)
        return 2
    if argv[0] == "listele":
        satirlar = projeler_oku(y)
        if not satirlar:
            print("kayitli proje yok")
        for ad, yol, profil, eklenme in satirlar:
            print("%s\t%s\t%s\t%s%s" % (ad, profil, eklenme, yol, "" if os.path.isdir(yol) else "  [YOL YOK]"))
        return 0
    rest = argv[1:]
    profil = "yazilim"
    if "--profil" in rest:
        i = rest.index("--profil")
        if i + 1 >= len(rest):
            print("--profil degeri eksik", file=sys.stderr)
            return 2
        profil = rest[i + 1]
        rest = rest[:i] + rest[i + 2:]
    if profil not in PROFILLER:
        print("gecersiz profil: %s (%s)" % (profil, ", ".join(PROFILLER)), file=sys.stderr)
        return 2
    if len(rest) != 1:
        print("proje yolu tek olmali", file=sys.stderr)
        return 2
    yol = os.path.realpath(os.path.expanduser(rest[0]))
    if hukuk_mu(yol):
        print("reddedildi: hukuk yolu TenetBrain'e girmez", file=sys.stderr)
        return 3
    if not os.path.isdir(yol):
        print("klasor yok: " + yol, file=sys.stderr)
        return 1
    satirlar = projeler_oku(y)
    if any(s[1] == yol for s in satirlar):
        print("zaten kayitli: " + yol)
        return 0
    ad = temizle(os.path.basename(yol))
    satirlar.append([ad, yol, profil, simdi().strftime("%Y-%m-%d")])
    metin = PROJE_BASLIK + "\n" + "".join("\t".join(s) + "\n" for s in satirlar)
    yaz_atomik(y["projeler"], metin)  # proje klasorune hicbir sey yazilmaz (E5)
    print("eklendi: %s (%s)" % (ad, profil))
    return 0


# ---------------------------------------------------------------- doktor
def kanca_farklari():
    """kancalar/ (kaynak) ile canli Claude kanca klasoru arasinda [(ad, durum)]; durum: yok | farkli."""
    y = yollar()
    kaynak = os.path.join(y["kok"], "kancalar")
    canli = os.environ.get("TENETBRAIN_HOOKS") or os.path.expanduser("~/.claude/hooks")
    farklar = []
    if not os.path.isdir(kaynak):
        return farklar, kaynak, canli
    for ad in sorted(os.listdir(kaynak)):
        if not ad.endswith(".py"):
            continue
        a, b = oku(os.path.join(kaynak, ad)), oku(os.path.join(canli, ad))
        if b is None:
            farklar.append((ad, "yok"))
        elif a != b:
            farklar.append((ad, "farkli"))
    return farklar, kaynak, canli


def komut_kanca(argv):
    """kanca fark: kaynak ile canli kopyayi karsilastirir (1: fark var). kanca kur: kaynagi canliya kopyalar;
    ezilen dosya yedekler/ altina alinir. settings.json'a dokunmaz."""
    if argv not in (["fark"], ["kur"]):
        print("kullanim: tenetbrain.py kanca fark|kur", file=sys.stderr)
        return 2
    farklar, kaynak, canli = kanca_farklari()
    if argv == ["fark"]:
        for ad, d in farklar:
            print("%s: %s" % (ad, d))
        print("kanca: %d fark" % len(farklar))
        return 1 if farklar else 0
    os.makedirs(canli, exist_ok=True)
    yedek = os.path.join(yollar()["yedek"], "kancalar-" + simdi().strftime("%Y%m%d-%H%M%S"))
    # ortak modul once: yeni kanca eski ortakla bir an bile calismasin
    for ad, d in sorted(farklar, key=lambda f: f[0] != "tenetbrain_ortak.py"):
        hedef = os.path.join(canli, ad)
        if d == "farkli":
            os.makedirs(yedek, exist_ok=True)
            shutil.copy2(hedef, os.path.join(yedek, ad))
        yaz_atomik(hedef, oku(os.path.join(kaynak, ad)))
        print("kuruldu: " + ad)
    print("kanca: %d dosya kuruldu" % len(farklar))
    return 0


def doktor_bulgular(y):
    bulgular = ["kanca kaynaktan farkli: %s (%s); tenetbrain.py kanca kur" % f for f in kanca_farklari()[0]]
    tenetbrain = oku(y["tenetbrain"])
    if tenetbrain is None:
        bulgular.append("TENETBRAIN.md yok: " + y["tenetbrain"])
    elif len(tenetbrain.encode("utf-8")) > TAVAN_TENETBRAIN:
        bulgular.append("TENETBRAIN.md tavan asimi: %d > %d bayt" % (len(tenetbrain.encode("utf-8")), TAVAN_TENETBRAIN))
    for g in hukuk_taramasi(y):
        bulgular.append("kural dosyasinda hukuk izi var (esitle uretmez): " + g)
    kayit_metin = oku(y["uretilen"])
    try:
        kayit = json.loads(kayit_metin).get("dosyalar", {}) if kayit_metin else None
    except ValueError:
        kayit = None
        bulgular.append("uretilen.json okunamadi")
    if kayit is None and kayit_metin is None:
        bulgular.append("esitle hic kosmamis: adaptorler/uretilen.json yok")
    for anahtar in ("codex_agents", "gemini_md", "codex_hooks", "gemini_hooks"):
        yol = y[anahtar]
        metin = oku(yol)
        if metin is None:
            bulgular.append("uretilen dosya yok: " + yol)
            continue
        if kayit is not None:
            beklenen = kayit.get(yol)
            if beklenen is None:
                bulgular.append("uretilen.json kaydi yok: " + yol)
            elif beklenen != sha(metin):
                bulgular.append("elle degisiklik cakismasi (hash tutmuyor): " + yol)
        if anahtar.endswith("hooks") and "kanca_acilis.py" not in metin:
            bulgular.append("TenetBrain acilis kancasi yok: " + yol)
    codex_ayar = oku(y["codex_config"]) or ""
    for m in re.finditer(r"^\[mcp_servers\.([^\].]+)", codex_ayar, re.M):
        if re.search(r"yarg|hukuk|uyap|mevzuat|ictihat", m.group(1), re.I):
            bulgular.append("Codex ayarinda hukuk MCP sunucusu var (hukuk Codex'e girmez): " + m.group(1))
    claude = oku(y["claude"])
    if claude is None:
        bulgular.append("Claude dosyasi yok: " + y["claude"])
    else:
        satirlar = claude.split("\n")
        if satirlar[0] != IMPORT_SATIRI:
            bulgular.append("Claude ilk satiri %s degil: %s" % (IMPORT_SATIRI, y["claude"]))
        if sum(1 for s in satirlar if s.strip() == IMPORT_SATIRI) > 1:
            bulgular.append("Claude ice aktarma satiri birden cok: " + y["claude"])
        if len(claude.encode("utf-8")) > TAVAN_CLAUDE:
            bulgular.append("CLAUDE.md tavan asimi: %d > %d bayt" % (len(claude.encode("utf-8")), TAVAN_CLAUDE))
    for ad, yol, profil, eklenme in projeler_oku(y):
        if not os.path.isdir(yol):
            bulgular.append("projeler.tsv yolu yok: %s (%s)" % (ad, yol))
            continue
        agents = os.path.join(yol, "AGENTS.md")
        if os.path.exists(agents) and os.path.getsize(agents) > TAVAN_PROJE_AGENTS:
            bulgular.append("proje AGENTS.md tavan asimi: %s %d > %d bayt" % (
                ad, os.path.getsize(agents), TAVAN_PROJE_AGENTS))
        durum = oku(os.path.join(yol, ".tenetbrain", "DURUM.md"))
        if durum is not None and len(durum) > TAVAN_DURUM:
            bulgular.append("DURUM.md tavan asimi: %s %d > %d karakter" % (ad, len(durum), TAVAN_DURUM))
    return bulgular


def komut_doktor(argv):
    y = yollar()
    bulgular = doktor_bulgular(y)
    os.makedirs(y["yedek"], exist_ok=True)
    ayrinti = os.path.join(y["yedek"], "doktor-son.txt")
    satirlar = ["tenetbrain doktor " + zaman_iso()] + ["- " + b for b in bulgular] + (["temiz"] if not bulgular else [])
    yaz_atomik(ayrinti, "\n".join(satirlar) + "\n")
    # ayni bulgu ayni gun bir kez kuyruga
    durum_yol = os.path.join(y["yedek"], "doktor-bildirilen.json")
    bugun = simdi().strftime("%Y-%m-%d")
    try:
        bildirilen = json.loads(oku(durum_yol) or "{}")
    except ValueError:
        bildirilen = {}
    gunluk = bildirilen.get(bugun, [])
    for b in bulgular:
        if b in gunluk:
            continue
        hata_ekle(b, arac=os.environ.get("TENETBRAIN_ARAC") or "tenetbrain", kaynak="doktor", kanit=ayrinti)
        gunluk.append(b)
    yaz_atomik(durum_yol, json.dumps({bugun: gunluk}, ensure_ascii=False, indent=2) + "\n")
    if bulgular:
        print("doktor: %d bulgu (ayrinti %s)" % (len(bulgular), ayrinti))
        return 1
    print("doktor: temiz")
    return 0


# ---------------------------------------------------------------- kontrol (F6, E9)
KONTROL_HARIC = {"kanitlar.md"}          # kanit dosyasi tarihce: eski yol ve komut dogal
KONTROL_ESKI_GUN = 90
KONTROL_KANIT = 5                        # bu kadar kanitli kural eskise de arsive aday degildir
KONTROL_PROJE_KOMUT = {"expo"}           # projeye kurulu (npx) komutlar: PATH'te aranmaz
TAVAN_CEKIRDEK_SATIR = 120
_KOD_PARCASI = re.compile(r"`([^`\n]+)`")
_BAGLANTI = re.compile(r"\[\[([^\]\n|#]+)(?:[|#][^\]\n]*)?\]\]")
_K_ETIKET = re.compile(r"\[k:\s*(?P<k>\d+)\s*·\s*(\d{1,2})\.(\d{1,2})")
_YER_TUTUCU = re.compile(r"[<>*$\{\}|]")
_KOMUT_ADI = re.compile(r"^[a-z][a-z0-9_.+\-]*$")


def kontrol_dosyalari(y):
    dosyalar = []
    for klasor in (y["kurallar"], os.path.join(y["kok"], "bilgi")):
        for yol in sorted(glob.glob(os.path.join(klasor, "*.md"))):
            if os.path.basename(yol) not in KONTROL_HARIC:
                dosyalar.append(yol)
    return dosyalar


def _kural_normal(satir):
    from tenetbrain_ortak import katla
    m = re.sub(r"\[k:[^\]]*\]", " ", satir)
    m = re.sub(r"[`*_]", "", katla(m))
    return re.sub(r"\s+", " ", m).strip(" .;")


def _etiket_tarihi(gun, ay, bugun):
    try:
        t = datetime.date(bugun.year, ay, gun)
    except ValueError:
        return None
    if t > bugun:  # yil yazilmaz: gelecekteki tarih gecen yila aittir
        try:
            t = datetime.date(bugun.year - 1, ay, gun)
        except ValueError:
            return None
    return t


def kontrol_bulgular(y, bugun=None):
    """Salt okunur icerik dogrulugu. Hicbir dosyayi degistirmez. Donus: [bulgu satiri]."""
    bugun = bugun or simdi().date()
    bulgular = []
    ad_dizini = set()
    for d, alt, fs in os.walk(y["kok"]):
        alt[:] = [a for a in alt if not a.startswith(".")]
        ad_dizini.update(os.path.splitext(f)[0].lower() for f in fs if f.endswith(".md"))
    kurallar = {}
    for yol in kontrol_dosyalari(y):
        metin = oku(yol) or ""
        goreli = os.path.relpath(yol, y["kok"])
        for no, satir in enumerate(metin.splitlines(), 1):
            if hukuk_mu(satir):
                continue  # hukuk izli satir denetlenmez, bulguya da girmez
            yer = "%s:%d" % (goreli, no)
            for parca in _KOD_PARCASI.findall(satir):
                parca = parca.strip()
                if not parca or _YER_TUTUCU.search(parca):
                    continue
                ilk = parca.split()[0]
                if ilk.startswith("~/") or (ilk.startswith("/") and ilk.count("/") >= 2):
                    hedef = os.path.expanduser(parca if (" " in parca and not parca.split()[1].startswith("-"))
                                               and os.path.exists(os.path.expanduser(parca)) else ilk)
                    if not os.path.exists(hedef.rstrip("/") or "/"):
                        bulgular.append("kirik yol: %s (%s)" % (ilk, yer))
                elif len(parca.split()) >= 2 and _KOMUT_ADI.match(ilk) and "=" not in ilk:
                    if ilk not in KONTROL_PROJE_KOMUT and shutil.which(ilk) is None and not os.path.exists(os.path.expanduser(ilk)):
                        bulgular.append("komut yok: %s (%s)" % (ilk, yer))
            for hedef in _BAGLANTI.findall(satir):
                # kurallar/claude.md baglantilari Claude'un kendi bellegine gider; TenetBrain orayi okumaz
                if goreli != "kurallar/claude.md" and hedef.strip().lower() not in ad_dizini:
                    bulgular.append("kirik baglanti: [[%s]] (%s)" % (hedef.strip(), yer))
            if re.match(r"^\s*[-*] ", satir):
                k = _kural_normal(re.sub(r"^\s*[-*] ", "", satir))
                if len(k) >= 30:
                    kurallar.setdefault(k, []).append(yer)
                e = _K_ETIKET.search(satir)
                if e:
                    t = _etiket_tarihi(int(e.group(2)), int(e.group(3)), bugun)
                    if t and (bugun - t).days > KONTROL_ESKI_GUN and int(e.group("k")) < KONTROL_KANIT:
                        bulgular.append("eski kural (>%d gun, arsive aday): %s (%s)"
                                        % (KONTROL_ESKI_GUN, t.strftime("%d.%m"), yer))
    for k, yerler in sorted(kurallar.items()):
        dosyalar = sorted(set(x.rsplit(":", 1)[0] for x in yerler))
        if len(dosyalar) > 1:
            bulgular.append("tekrar kural: %s" % ", ".join(yerler))
    tenetbrain = oku(y["tenetbrain"])
    if tenetbrain is not None and len(tenetbrain.encode("utf-8")) > TAVAN_TENETBRAIN:
        bulgular.append("TENETBRAIN.md tavan asimi: %d > %d bayt" % (len(tenetbrain.encode("utf-8")), TAVAN_TENETBRAIN))
    cekirdek = oku(y["claude"])
    if cekirdek is not None:
        if len(cekirdek.encode("utf-8")) > TAVAN_CLAUDE:
            bulgular.append("cekirdek (CLAUDE.md) tavan asimi: %d > %d bayt"
                            % (len(cekirdek.encode("utf-8")), TAVAN_CLAUDE))
        n = len(cekirdek.splitlines())
        if n > TAVAN_CEKIRDEK_SATIR:
            bulgular.append("cekirdek (CLAUDE.md) satir tavani asimi: %d > %d" % (n, TAVAN_CEKIRDEK_SATIR))
    temiz = []
    for b in bulgular:  # F6 tek kapi: bulgu satiri da suzulur
        t = cikis_suz(b, {"hedef": "dosya", "hukuk": "iz"})
        if t:
            temiz.append(t)
    return temiz


def _kontrol_bugun_bildirildi_mi(y, bugun):
    """Bugun kuyruga kaynak=kontrol kaydi dustu mu (kuyruk ve bugun alinmis kuyruk yedekleri). Yazmaz."""
    adaylar = [y["kuyruk"]] + glob.glob(os.path.join(y["yedek"], "kuyruk-%s-*.tsv" % bugun.strftime("%Y%m%d")))
    for yol in adaylar:
        for satir in (oku(yol) or "").splitlines():
            p = satir.split("\t")
            if len(p) >= 3 and p[2] == "kontrol" and p[0].startswith(bugun.isoformat()):
                return True
    return False


def komut_kontrol(argv):
    """tenetbrain.py kontrol: salt okunur; yalniz yedekler/kontrol-son.txt yazar ve gunde bir kez kuyruga
    kaynak=kontrol ozet satiri ekler. Cikis 0 (bulgular danisma niteliginde)."""
    if argv:
        print("kullanim: tenetbrain.py kontrol", file=sys.stderr)
        return 2
    y = yollar()
    bugun = simdi().date()
    hepsi = kontrol_bulgular(y, bugun)
    adaylar = [b for b in hepsi if b.startswith("eski kural")]   # hata 7: arsiv adayi kusur degil, ayri sayilir
    bulgular = [b for b in hepsi if not b.startswith("eski kural")]
    os.makedirs(y["yedek"], exist_ok=True)
    ayrinti = os.path.join(y["yedek"], "kontrol-son.txt")
    satirlar = ["tenetbrain kontrol " + zaman_iso()] + ["- " + b for b in bulgular] + (["temiz"] if not bulgular else [])
    satirlar += ["arsiv adayi: " + a for a in adaylar]
    yaz_atomik(ayrinti, "\n".join(satirlar) + "\n")
    if bulgular and not _kontrol_bugun_bildirildi_mi(y, bugun):
        turler = {}
        for b in bulgular:
            t = b.split(":", 1)[0]
            turler[t] = turler.get(t, 0) + 1
        ozet = ", ".join("%s %d" % (t, n) for t, n in sorted(turler.items()))
        hata_ekle("kontrol: %d bulgu (%s)" % (len(bulgular), ozet), arac=os.environ.get("TENETBRAIN_ARAC") or "tenetbrain",
                  kaynak="kontrol", kanit=ayrinti)
    if bulgular:
        print("kontrol: %d bulgu (ayrinti %s)" % (len(bulgular), ayrinti))
    else:
        print("kontrol: temiz" + (" (%d arsiv adayi kural, ayrinti %s)" % (len(adaylar), ayrinti) if adaylar else ""))
    return 0


# ---------------------------------------------------------------- yedekle
def yedek_kok_bul():
    if os.environ.get("TENETBRAIN_YEDEK_KOK"):
        d = os.environ["TENETBRAIN_YEDEK_KOK"]
        return d if os.path.isdir(d) else None
    adaylar = glob.glob(os.path.expanduser(
        "~/Library/CloudStorage/*/*/TENETBRAIN-YEDEKLERI"))
    adaylar = [a for a in adaylar if os.path.isdir(a)]
    return adaylar[0] if adaylar else None


def trash_komutu():
    t = os.environ.get("TENETBRAIN_TRASH")
    if t:
        return None if t == "yok" else t
    return shutil.which("trash") or ("/usr/bin/trash" if os.path.exists("/usr/bin/trash") else None)


def cope_at(yol):
    """Dosyayi Cop'e atar. Donus: basari."""
    t = trash_komutu()
    if not t:
        return False
    return subprocess.run([t, yol], capture_output=True).returncode == 0 and not os.path.exists(yol)


def komut_yedekle(argv):
    y = yollar()
    kok = yedek_kok_bul()
    if not kok:
        hata_ekle("yedekle: Drive yedek klasoru bulunamadi (TENETBRAIN-YEDEKLERI)", arac="tenetbrain",
                  kaynak="yedekle")
        print("yedekle: Drive yedek klasoru yok; hata kuyruguna yazildi", file=sys.stderr)
        return 1
    hedef_dir = os.path.join(kok, "tenetbrain")
    os.makedirs(hedef_dir, exist_ok=True)
    hedef = os.path.join(hedef_dir, "tenetbrain-%s.bundle" % simdi().strftime("%Y%m%d"))
    gecici = hedef + ".yaziliyor"
    p = subprocess.run(["git", "-C", y["kok"], "bundle", "create", gecici, "--all"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        hata_ekle("yedekle: git bundle basarisiz: " + p.stderr.strip()[:200], arac="tenetbrain", kaynak="yedekle")
        if os.path.exists(gecici) and not cope_at(gecici):
            hata_ekle("yedekle: yarim bundle Cop'e atilamadi (trash yok ya da basarisiz)", arac="tenetbrain",
                      kaynak="yedekle", kanit=gecici)
        print("yedekle: git bundle basarisiz", file=sys.stderr)
        return 1
    os.replace(gecici, hedef)
    tum = sorted(glob.glob(os.path.join(hedef_dir, "tenetbrain-*.bundle")))
    eskiler = tum[:-YEDEK_TUT]
    atilan = sum(1 for e in eskiler if cope_at(e))
    if atilan < len(eskiler):
        hata_ekle("yedekle: %d eski bundle Cop'e atilamadi (trash yok ya da basarisiz), birikiyor"
                  % (len(eskiler) - atilan), arac="tenetbrain", kaynak="yedekle", kanit=hedef_dir)
    print("yedekle: %s (%d bayt); tutulan %d, cope %d" % (
        hedef, os.path.getsize(hedef), len(tum) - atilan, atilan))
    return 0


# ---------------------------------------------------------------- giris
# ---------------------------------------------------------------- sureklilik (F3)
def _secenekler(argv, bilinen, bayraklar=()):
    """Konumsal argumanlar ve --secenek degerleri. Taninmayan secenek SystemExit degil Red."""
    import sureklilik as S
    konum, sec = [], {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in bayraklar:
            sec[a] = True
            i += 1
        elif a in bilinen and i + 1 < len(argv):
            sec[a] = argv[i + 1]
            i += 2
        elif a.startswith("-"):
            raise S.Red("taninmayan ya da degersiz secenek: " + a, 2)
        else:
            konum.append(a)
            i += 1
    return konum, sec


def _sureklilik_kos(fn, argv, kullanim):
    import sureklilik as S
    try:
        return fn(S, argv)
    except S.Red as e:
        print(str(e), file=sys.stderr)
        if e.kod == 2 and "cakisma" not in str(e):
            print(kullanim, file=sys.stderr)
        return e.kod


def komut_durum(argv):
    kullanim = ("kullanim: tenetbrain.py durum oku <proje> [--revizyon] [--arac X] | "
                "durum yaz <proje> --revizyon N --dosya <yeni.md> [--arac X]")

    def is_(S, argv):
        konum, sec = _secenekler(argv, ("--revizyon", "--dosya", "--arac"),
                                 ("--revizyon",) if argv[:1] == ["oku"] else ())
        if len(konum) != 2 or konum[0] not in ("oku", "yaz"):
            raise S.Red("eksik ya da fazla arguman", 2)
        if konum[0] == "oku":
            proje = S.proje_coz(konum[1])
            rev, _, govde, yol = S.durum_oku(proje)
            if sec.get("--revizyon"):
                print(rev)
            elif not os.path.exists(yol):
                print("revizyon: 0 (DURUM.md yok: %s)" % yol)
            else:
                arac = sec.get("--arac") or os.environ.get("TENETBRAIN_ARAC") or "bilinmiyor"
                temiz, neden = cikis_suz_neden(oku(yol) or "", {"arac": arac})  # F6 tek kapi
                if temiz:
                    print(temiz, end="" if temiz.endswith("\n") else "\n")
                else:
                    print("revizyon: %d (DURUM.md bu araca verilmez: %s)" % (rev, neden))
            return 0
        if "--revizyon" not in sec or "--dosya" not in sec:
            raise S.Red("durum yaz icin --revizyon ve --dosya gerekli", 2)
        try:
            beklenen = int(sec["--revizyon"])
        except ValueError:
            raise S.Red("--revizyon sayi olmali", 2)
        proje = S.proje_coz(konum[1])
        govde = oku(sec["--dosya"])
        if govde is None:
            raise S.Red("dosya yok: " + sec["--dosya"], 2)
        try:
            yeni = S.durum_yaz(proje, beklenen, govde, sec.get("--arac"))
        except S.Red as e:
            if e.kod == 2 and "cakisma" in str(e):
                print("revizyon: %d" % S.durum_oku(proje)[0])
            raise
        print("yazildi: revizyon %d" % yeni)
        S.makbuz_buda(proje)  # tutma: son 30 makbuz (kanca disinda)
        return 0
    return _sureklilik_kos(is_, argv, kullanim)


def komut_makbuz(argv):
    kullanim = ('kullanim: tenetbrain.py makbuz <proje> --arac X --ozet "<metin>" [--dosyalar a,b] '
                '[--kaynak ic|dis] [--gizlilik ozel|disari-yok|hassas] | makbuz son <proje> [--arac X]')

    def is_(S, argv):
        if argv[:1] == ["son"]:
            konum, sec = _secenekler(argv[1:], ("--arac",))
            if len(konum) != 1:
                raise S.Red("eksik ya da fazla arguman", 2)
            yol, metin = S.makbuz_son(S.proje_coz(konum[0]))
            if not yol:
                print("makbuz yok")
                return 0
            arac = sec.get("--arac") or os.environ.get("TENETBRAIN_ARAC") or "bilinmiyor"
            temiz = S.makbuz_suz(metin, arac)  # F6 tek kapi
            if not temiz:
                print("makbuz bu araca verilmez")
                return 0
            print("# " + yol)
            print(temiz, end="" if temiz.endswith("\n") else "\n")
            return 0
        konum, sec = _secenekler(argv, ("--arac", "--ozet", "--dosyalar", "--kaynak", "--gizlilik"))
        if len(konum) != 1 or "--arac" not in sec or "--ozet" not in sec:
            raise S.Red("eksik ya da fazla arguman", 2)
        dosyalar = [d for d in (sec.get("--dosyalar") or "").split(",") if d.strip()]
        proje = S.proje_coz(konum[0])
        print(S.makbuz_yaz(proje, sec["--arac"], sec["--ozet"], dosyalar,
                           kaynak=sec.get("--kaynak"), gizlilik=sec.get("--gizlilik")))
        S.makbuz_buda(proje)  # tutma: son 30 makbuz (kanca disinda)
        return 0
    return _sureklilik_kos(is_, argv, kullanim)


def komut_devral(argv):
    kullanim = "kullanim: tenetbrain.py devral <proje> [--haric <oturum>] [--arac claude|codex|agy|gemini]"

    def is_(S, argv):
        konum, sec = _secenekler(argv, ("--haric", "--arac"))
        if len(konum) != 1:
            raise S.Red("proje yolu gerekli", 2)
        if hukuk_mu(konum[0], os.path.realpath(os.path.expanduser(konum[0]))):
            return 0  # hukuk yolu hicbir sey vermez
        proje = S.proje_coz(konum[0])
        try:
            metin = S.devral_metni(proje, sec.get("--haric"), sec.get("--arac"))
        except Exception as e:
            hata_ekle("devral basarisiz: %s" % type(e).__name__, arac="tenetbrain", kaynak="devral", kanit=proje)
            print("devral basarisiz: %s (hata kuyruguna yazildi)" % type(e).__name__, file=sys.stderr)
            return 1
        if metin:
            print(metin)
        return 0
    return _sureklilik_kos(is_, argv, kullanim)


def komut_ara(argv):
    """`ara.py`'ye aktarir (F4): tenetbrain.py ara "<sorgu>" [--oturum X] [--tavan N] | ara olc --gun N"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ara as _ara
    return _ara.main(argv)


def komut_yakala(argv):
    """`yakala.py`'ye aktarir (F10)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import yakala as _yakala
    return _yakala.main(argv)


KOMUTLAR = {
    "ara": komut_ara,
    "yakala": komut_yakala,
    "esitle": komut_esitle,
    "doktor": komut_doktor,
    "kanca": komut_kanca,
    "kontrol": komut_kontrol,
    "hata": komut_hata,
    "proje": komut_proje,
    "geri-al": komut_geri_al,
    "yedekle": komut_yedekle,
    "durum": komut_durum,
    "makbuz": komut_makbuz,
    "devral": komut_devral,
    "havuz": komut_havuz,
}


def main(argv):
    if not argv or argv[0] not in KOMUTLAR:
        print("kullanim: tenetbrain.py <%s> ..." % "|".join(KOMUTLAR), file=sys.stderr)
        return 2
    return KOMUTLAR[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
