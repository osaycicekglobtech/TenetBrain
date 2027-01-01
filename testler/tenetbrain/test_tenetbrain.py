#!/usr/bin/python3
"""F2 cekirdek sinamalari: araclar/tenetbrain.py ve araclar/kanca_acilis.py.
Calistir: /usr/bin/python3 ~/TenetBrain/testler/tenetbrain/test_tenetbrain.py
Her sinama gecici klasorde koşar; TENETBRAIN_KOK, TENETBRAIN_CLAUDE_MD, TENETBRAIN_CODEX_DIR, TENETBRAIN_GEMINI_DIR,
TENETBRAIN_YEDEK_KOK gecici yerlere yonlendirilir (HOME degismez, canli dosyalara dokunulmaz).
Cikti: her dusen sinama icin 'DUSTU <ad>: <neden>', son satir 'SONUC gecen / toplam'."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

DEPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TENETBRAIN_PY = os.path.join(DEPO, "araclar", "tenetbrain.py")
KANCA_PY = os.path.join(DEPO, "araclar", "kanca_acilis.py")
TENETBRAIN_MD = os.path.join(DEPO, "TENETBRAIN.md")
ESKI_CODEX = "Eski codex kurali: 3 defa tara.\n"
ESKI_CLAUDE = "# CLAUDE kurallari\nsatir 2\n"

GECICI = tempfile.mkdtemp(prefix="tenetbrain-f2-")
SONUC = []


class Ortam(object):
    def __init__(self, ad):
        self.d = os.path.join(GECICI, ad)
        self.kok = os.path.join(self.d, "TenetBrain")
        self.claude = os.path.join(self.d, "claude", "CLAUDE.md")
        self.codex = os.path.join(self.d, "codex")
        self.gemini = os.path.join(self.d, "gemini", "config")
        self.drive = os.path.join(self.d, "drive")
        for k in (self.kok, os.path.dirname(self.claude), self.codex, self.gemini):
            os.makedirs(k)
        shutil.copy(TENETBRAIN_MD, os.path.join(self.kok, "TENETBRAIN.md"))
        yaz(self.claude, ESKI_CLAUDE)
        yaz(os.path.join(self.codex, "AGENTS.md"), ESKI_CODEX)

    def env(self, ek=None):
        e = dict(os.environ, TENETBRAIN_KOK=self.kok, TENETBRAIN_CLAUDE_MD=self.claude, TENETBRAIN_CODEX_DIR=self.codex,
                 TENETBRAIN_GEMINI_DIR=self.gemini, TENETBRAIN_YEDEK_KOK=self.drive)
        e.pop("TENETBRAIN_ARAC", None)
        e.update(ek or {})
        return e

    def kos(self, *args, **kw):
        p = subprocess.run(["/usr/bin/python3", TENETBRAIN_PY] + list(args), capture_output=True, text=True,
                           env=self.env(kw.get("env")))
        return p.returncode, p.stdout + p.stderr

    def p(self, *parca):
        return os.path.join(self.kok, *parca)

    def kuyruk(self):
        m = oku(self.p("acik-kaynak", "hata-kuyrugu.tsv")) or ""
        return [s for s in m.splitlines() if s.strip()]


def yaz(yol, metin):
    d = os.path.dirname(yol)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)


def oku(yol):
    try:
        with open(yol, encoding="utf-8") as f:
            return f.read()
    except IOError:
        return None


def sinama(fn):
    ad = fn.__name__
    try:
        fn(Ortam(ad))
        SONUC.append((ad, None))
    except AssertionError as e:
        SONUC.append((ad, str(e) or "assert"))
    except Exception as e:  # beklenmeyen hata da dusme sayilir
        SONUC.append((ad, "%s: %s" % (type(e).__name__, e)))
    return fn


def esit(a, b, ne):
    assert a == b, "%s: %r != %r" % (ne, a, b)


def anlik(o):
    yollar = [o.claude, os.path.join(o.codex, "AGENTS.md"), os.path.join(o.codex, "hooks.json"),
              os.path.join(o.gemini, "GEMINI.md"), os.path.join(o.gemini, "hooks.json")]
    return {y: oku(y) for y in yollar}


# ------------------------------------------------------------------ esitle
@sinama
def esitle_ilk_kosu(o):
    k, c = o.kos("esitle")
    esit(k, 0, "cikis " + c)
    ag = oku(os.path.join(o.codex, "AGENTS.md"))
    assert ag.startswith("<!-- TENETBRAIN URETILDI"), "codex baslik yok"
    assert "TENETBRAIN-SINAMA-7Q4" in ag, "TENETBRAIN.md icerigi yok"
    assert ESKI_CODEX.strip() in ag, "eski codex icerigi yerel eke tasinmadi"
    esit(oku(o.p("adaptorler", "yerel", "codex.md")), ESKI_CODEX, "yerel codex aynen")
    gm = oku(os.path.join(o.gemini, "GEMINI.md"))
    assert gm.startswith("<!-- TENETBRAIN URETILDI") and "TENETBRAIN-SINAMA-7Q4" in gm, "gemini uretilmedi"
    ch = json.loads(oku(os.path.join(o.codex, "hooks.json")))
    h = ch["hooks"]["SessionStart"][0]["hooks"][0]
    assert h["type"] == "command" and "kanca_acilis.py codex" in h["command"], "codex kanca bicimi"
    gh = json.loads(oku(os.path.join(o.gemini, "hooks.json")))
    assert "kanca_acilis.py agy" in gh["tenetbrain-acilis"]["SessionStart"][0]["command"], "agy kanca bicimi"
    kayit = json.loads(oku(o.p("adaptorler", "uretilen.json")))
    esit(len(kayit["dosyalar"]), 4, "uretilen.json kayit sayisi")
    yedekler = os.listdir(o.p("yedekler", "esitle"))
    esit(len(yedekler), 1, "yedek dizini")
    m = json.loads(oku(o.p("yedekler", "esitle", yedekler[0], "manifest.json")))
    esit(oku(o.p("yedekler", "esitle", yedekler[0], "codex-AGENTS.md")), ESKI_CODEX, "eski codex yedekte")
    assert m["dosyalar"]["codex-hooks.json"]["vardi"] is False, "manifest vardi alani"


@sinama
def esitle_ikinci_kosu_degisiklik_yok(o):
    o.kos("esitle")
    once = anlik(o)
    k, c = o.kos("esitle")
    esit(k, 0, "cikis")
    assert "0 yazildi" in c, "ikinci kosu yazdi: " + c
    esit(anlik(o), once, "dosyalar degisti")
    esit(len(os.listdir(o.p("yedekler", "esitle"))), 1, "gereksiz yedek")


@sinama
def esitle_kuru_yazmaz(o):
    once = anlik(o)
    k, c = o.kos("esitle", "--kuru")
    esit(k, 0, "cikis")
    esit(anlik(o), once, "kuru kosu yazdi")
    assert not os.path.exists(o.p("adaptorler")), "kuru kosu adaptorler yazdi"
    assert c.count("sha256:") >= 5 and "hicbir dosya yazilmadi" in c, "kuru cikti eksik"


@sinama
def claude_satiri_bir_kez(o):
    o.kos("esitle")
    o.kos("esitle")
    m = oku(o.claude)
    esit(m.split("\n")[0], "@~/TenetBrain/TENETBRAIN.md", "ilk satir")
    esit(m.count("@~/TenetBrain/TENETBRAIN.md"), 1, "satir sayisi")
    esit(m.split("\n", 1)[1], ESKI_CLAUDE, "kalan degisti")


@sinama
def tenetbrain_4kb_reddi(o):
    yaz(o.p("TENETBRAIN.md"), "x" * 4097)
    once = anlik(o)
    k, c = o.kos("esitle")
    assert k != 0, "4 KB asimi kabul edildi"
    assert "T1" in c, "T1 iletisi yok: " + c
    esit(anlik(o), once, "asimda dosya yazildi")


@sinama
def yerel_ek_korunur(o):
    o.kos("esitle")
    yaz(o.p("adaptorler", "yerel", "codex.md"), "YEREL-EK-OZEL satiri\n")
    yaz(o.p("adaptorler", "yerel", "gemini.md"), "GEMINI-EK satiri\n")
    k, c = o.kos("esitle")
    esit(k, 0, "cikis")
    assert "YEREL-EK-OZEL" in oku(os.path.join(o.codex, "AGENTS.md")), "codex yerel ek yok"
    assert "GEMINI-EK" in oku(os.path.join(o.gemini, "GEMINI.md")), "gemini yerel ek yok"
    esit(oku(o.p("adaptorler", "yerel", "codex.md")), "YEREL-EK-OZEL satiri\n", "yerel ek ezildi")


@sinama
def kanca_baska_girdiler_korunur(o):
    yaz(os.path.join(o.codex, "hooks.json"), json.dumps({"hooks": {"PostToolUse": [
        {"matcher": "Write", "hooks": [{"type": "command", "command": "./baska.sh"}]}]}}))
    yaz(os.path.join(o.gemini, "hooks.json"), json.dumps({"lint": {"PostToolUse": []}}))
    o.kos("esitle")
    o.kos("esitle")
    ch = json.loads(oku(os.path.join(o.codex, "hooks.json")))
    esit(ch["hooks"]["PostToolUse"][0]["hooks"][0]["command"], "./baska.sh", "codex baska kanca")
    esit(len(ch["hooks"]["SessionStart"]), 1, "tenetbrain kancasi tekrarlandi")
    gh = json.loads(oku(os.path.join(o.gemini, "hooks.json")))
    assert "lint" in gh and "tenetbrain-acilis" in gh, "agy baska kanca"


@sinama
def kanca_ayni_gruptaki_baska_komut_korunur(o):
    o.kos("esitle")
    yol = os.path.join(o.codex, "hooks.json")
    v = json.loads(oku(yol))
    v["hooks"]["SessionStart"][0]["hooks"].append({"type": "command", "command": "./baska-acilis.sh"})
    yaz(yol, json.dumps(v))
    o.kos("esitle")
    tum = [h["command"] for g in json.loads(oku(yol))["hooks"]["SessionStart"] for h in g["hooks"]]
    assert "./baska-acilis.sh" in tum, "ayni gruptaki baska kanca silindi"
    esit(sum(1 for c in tum if "kanca_acilis.py" in c), 1, "tenetbrain kancasi sayisi")


@sinama
def yonetilmeyen_gemini_bos_yerel_eke_tasinir(o):
    yaz(o.p("adaptorler", "yerel", "gemini.md"), "")
    yaz(os.path.join(o.gemini, "GEMINI.md"), "ESKI-GEMINI-KURALI\n")
    o.kos("esitle")
    esit(oku(o.p("adaptorler", "yerel", "gemini.md")), "ESKI-GEMINI-KURALI\n", "yerel eke tasinmadi")
    assert "ESKI-GEMINI-KURALI" in oku(os.path.join(o.gemini, "GEMINI.md")), "eski kural kayboldu"
    o.kos("esitle")
    esit(oku(o.p("adaptorler", "yerel", "gemini.md")).count("ESKI-GEMINI"), 1, "tekrar tasindi")


@sinama
def geri_al(o):
    o.kos("esitle")
    k, c = o.kos("geri-al")
    esit(k, 0, "cikis " + c)
    esit(oku(o.claude), ESKI_CLAUDE, "claude geri gelmedi")
    esit(oku(os.path.join(o.codex, "AGENTS.md")), ESKI_CODEX, "codex geri gelmedi")
    assert not os.path.exists(os.path.join(o.codex, "hooks.json")), "esitle ile acilan dosya kalkmadi"
    # kaldirilan dosya silinmez, yedege tasinir
    tasinan = [f for r, _, fs in os.walk(o.p("yedekler")) for f in fs if f.endswith(".kaldirildi")]
    assert tasinan, "kaldirilan dosya yedekte yok"
    k2, c2 = o.kos("geri-al")
    assert k2 != 0, "ayni yedek iki kez geri alindi"


# ------------------------------------------------------------------ hata
@sinama
def hata_satir_bicimi(o):
    k, c = o.kos("hata", "esitle yavas", "--arac", "codex", "--kanit", "/x/log.txt")
    esit(k, 0, "cikis " + c)
    s = o.kuyruk()
    esit(s[0], "zaman\tarac\tkaynak\tbelirti\tkanit_yolu", "baslik")
    p = s[1].split("\t")
    esit(len(p), 5, "sutun")
    esit(p[1:], ["codex", "elle", "esitle yavas", "/x/log.txt"], "alanlar")
    assert p[0][:4].isdigit() and "T" in p[0], "zaman bicimi"
    o.kos("hata", "ortamdan", env={"TENETBRAIN_ARAC": "agy"})
    o.kos("hata", "aracsiz")
    esit(o.kuyruk()[2].split("\t")[1], "agy", "TENETBRAIN_ARAC")
    esit(o.kuyruk()[3].split("\t")[1], "bilinmiyor", "varsayilan arac")


@sinama
def hata_sekme_temizligi(o):
    o.kos("hata", "a\tb\nc\r\nd" + "z" * 400)
    p = o.kuyruk()[1].split("\t")
    esit(len(p), 5, "sutun")
    assert p[3].startswith("a b c d"), "temizlik: " + p[3][:20]
    esit(len(p[3]), 300, "300 karakter siniri")


@sinama
def hata_hukuk_reddi(o):
    k, c = o.kos("hata", "dosya /Volumes/ORNEK-DISK/ORNEK-HUKUK/x bozuk")
    assert k != 0 and "reddedildi" in c, "hukuk kabul edildi"
    k, c = o.kos("hata", "x", "--kanit", "~/.claude/projects/-Users-x-OzelArsiv/memory/a.md")
    assert k != 0, "hukuk kanit kabul edildi"
    esit(len(o.kuyruk()), 0, "kuyruga yazildi")


@sinama
def hata_sir_maskeleme(o):
    gizli = ["sk-ant-" + "a" * 30, "ghp_" + "b" * 36, "AKIA" + "C" * 16, "api_key=" + "d" * 20]
    o.kos("hata", "anahtar " + " ".join(gizli), "--kanit", "token: " + "e" * 25)
    s = o.kuyruk()[1]
    for g in gizli + ["e" * 25]:
        assert g[-12:] not in s, "maskelenmedi: " + g[:8]
    assert s.count("***") >= 5, "maske sayisi: " + s
    o.kos("hata", '{"password":"example-secret-123"}')
    assert "example-secret-123" not in o.kuyruk()[2], "JSON icindeki sir maskelenmedi"


@sinama
def hata_bekleyen(o):
    k, c = o.kos("hata", "bekleyen")
    esit(c.strip(), "0", "bos kuyruk")
    o.kos("hata", "bir")
    o.kos("hata", "iki")
    k, c = o.kos("hata", "bekleyen")
    esit(c.strip(), "2", "iki satir")


# ------------------------------------------------------------------ doktor
@sinama
def doktor_temiz_ve_elle_degisiklik(o):
    o.kos("esitle")
    k, c = o.kos("doktor")
    esit(k, 0, "temiz beklenirdi: " + c + str(oku(o.p("yedekler", "doktor-son.txt"))))
    yaz(os.path.join(o.codex, "AGENTS.md"), oku(os.path.join(o.codex, "AGENTS.md")) + "elle ekleme\n")
    k, c = o.kos("doktor")
    esit(k, 1, "bulgu beklenirdi")
    assert "elle degisiklik" in oku(o.p("yedekler", "doktor-son.txt")), "cakisma yakalanmadi"
    s = [x for x in o.kuyruk()[1:] if x.split("\t")[2] == "doktor"]
    esit(len(s), 1, "doktor kuyruk satiri")


@sinama
def doktor_ayni_gun_tekrar_yok(o):
    k, c = o.kos("doktor")  # esitle kosmamis: bulgular var
    esit(k, 1, "bulgu")
    n = len(o.kuyruk())
    assert n > 1, "kuyruga dusmedi"
    o.kos("doktor")
    esit(len(o.kuyruk()), n, "ayni gun tekrar yazildi")


@sinama
def doktor_tavanlar_ve_projeler(o):
    o.kos("esitle")
    pr = os.path.join(o.d, "proje")
    os.makedirs(os.path.join(pr, ".tenetbrain"))
    yaz(os.path.join(pr, "AGENTS.md"), "a" * 1600)
    yaz(os.path.join(pr, ".tenetbrain", "DURUM.md"), "d" * 3001)
    o.kos("proje", "ekle", pr)
    yaz(o.p("projeler.tsv"), oku(o.p("projeler.tsv")) + "kayip\t/yok/boyle/yol\tyazilim\t2026-12-09\n")
    yaz(o.claude, oku(o.claude) + "x" * 23000)
    k, c = o.kos("doktor")
    esit(k, 1, "bulgu")
    d = oku(o.p("yedekler", "doktor-son.txt"))
    for ne in ("proje AGENTS.md tavan", "DURUM.md tavan", "projeler.tsv yolu yok", "CLAUDE.md tavan"):
        assert ne in d, "yakalanmadi: " + ne


@sinama
def doktor_codex_hukuk_mcp(o):
    o.kos("esitle")
    yaz(os.path.join(o.codex, "config.toml"), '[mcp_servers.node_repl]\ncommand = "x"\n\n[mcp_servers.yargipro-npx]\ncommand = "npx"\n')
    k, c = o.kos("doktor")
    esit(k, 1, "bulgu")
    d = oku(o.p("yedekler", "doktor-son.txt"))
    assert "hukuk MCP sunucusu var" in d and "yargipro-npx" in d, "hukuk sunucusu yakalanmadi"
    assert "node_repl" not in d, "hukuk disi sunucu bulgu sayildi"
    yaz(os.path.join(o.codex, "config.toml"), '[mcp_servers.node_repl]\ncommand = "x"\n')
    k, c = o.kos("doktor")
    esit(k, 0, "temiz beklenirdi: " + c)


# ------------------------------------------------------------------ proje
@sinama
def proje_ekle_klasore_yazmaz(o):
    pr = os.path.join(o.d, "Projem")
    os.makedirs(pr)
    yaz(os.path.join(pr, "a.txt"), "x")
    once = sorted(os.listdir(pr))
    k, c = o.kos("proje", "ekle", pr, "--profil", "oyun")
    esit(k, 0, "cikis " + c)
    esit(sorted(os.listdir(pr)), once, "proje klasorune yazildi")
    s = oku(o.p("projeler.tsv")).splitlines()
    esit(s[0], "ad\tyol\tprofil\teklenme", "baslik")
    p = s[1].split("\t")
    esit(p[:3], ["Projem", os.path.realpath(pr), "oyun"], "satir")
    k, c = o.kos("proje", "ekle", pr)
    esit(len(oku(o.p("projeler.tsv")).splitlines()), 2, "ikinci kayit")
    k, c = o.kos("proje", "listele")
    assert "Projem" in c, "listele"
    k, c = o.kos("proje", "ekle", pr, "--profil", "kotu")
    assert k != 0, "gecersiz profil kabul"


# ------------------------------------------------------------------ yedekle
@sinama
def yedekle_bundle_ve_eksik_klasor(o):
    k, c = o.kos("yedekle")  # drive klasoru yok
    assert k != 0, "eksik klasor kabul"
    assert any("yedekle" in s for s in o.kuyruk()[1:]), "kuyruga dusmedi"
    os.makedirs(o.drive)
    subprocess.run(["git", "-C", o.kok, "init", "-q"], check=True)
    subprocess.run(["git", "-C", o.kok, "-c", "user.name=t", "-c", "user.email=t@t", "add", "TENETBRAIN.md"], check=True)
    subprocess.run(["git", "-C", o.kok, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "t"],
                   check=True)
    k, c = o.kos("yedekle")
    esit(k, 0, "cikis " + c)
    b = os.listdir(os.path.join(o.drive, "tenetbrain"))
    esit(len(b), 1, "bundle")
    assert b[0].startswith("tenetbrain-") and b[0].endswith(".bundle"), b[0]
    v = subprocess.run(["git", "bundle", "verify", os.path.join(o.drive, "tenetbrain", b[0])], capture_output=True,
                       cwd=o.kok)
    esit(v.returncode, 0, "bundle dogrulama")


# ------------------------------------------------------------------ kanca
def kanca(arac, veri):
    p = subprocess.run(["/usr/bin/python3", KANCA_PY, arac], input=json.dumps(veri), capture_output=True,
                       text=True)
    return p.returncode, p.stdout


@sinama
def kanca_acilis_ciktilari(o):
    pr = os.path.join(o.d, "pr", "alt")
    os.makedirs(os.path.join(o.d, "pr", ".tenetbrain"))
    os.makedirs(pr)
    yaz(os.path.join(o.d, "pr", ".tenetbrain", "DURUM.md"), "SON-IS: deneme\n" + "y" * 2000 + "\nKALAN-SONDA\n" + "y" * 2000)
    k, c = kanca("codex", {"cwd": pr, "hook_event_name": "SessionStart"})
    esit(k, 0, "codex cikis")
    v = json.loads(c)["hookSpecificOutput"]
    esit(v["hookEventName"], "SessionStart", "olay")
    assert "SON-IS: deneme" in v["additionalContext"], "durum yok"
    assert "KALAN-SONDA" in v["additionalContext"], "600'den sonrasi dustu"
    assert v["additionalContext"].count("y") <= 3010, "3000 siniri"
    k, c = kanca("agy", {"workspacePaths": [pr]})
    v = json.loads(c)
    assert "SON-IS" in v["injectSteps"][0]["systemMessage"]["systemMessage"], "agy durum"
    esit(set(v.keys()), {"injectSteps"}, "agy bilinmeyen anahtar")
    k, c = kanca("agy", {"cwd": os.path.join(o.d, "bos")})
    esit((k, c), (0, "{}"), "agy durum yok")
    k, c = kanca("codex", {"cwd": "/tmp"})
    esit((k, c), (0, ""), "codex durum yok")
    hk = os.path.join(o.d, "ORNEK-HUKUK", "dava")
    os.makedirs(os.path.join(hk, ".tenetbrain"))
    yaz(os.path.join(hk, ".tenetbrain", "DURUM.md"), "gizli")
    k, c = kanca("codex", {"cwd": hk})
    esit((k, c), (0, ""), "hukuk yolunda cikti")
    k, c = kanca("codex", {})
    esit(k, 0, "bos girdi")


# ------------------------------------------------------------------ denetim F2 tur 1 eklemeleri
sys.path.insert(0, os.path.join(DEPO, "araclar"))
import tenetbrain_ortak  # noqa: E402

def nfd(s):
    import unicodedata
    return unicodedata.normalize("NFD", s)


HUKUK_ORNEKLERI = [
    "~/Desktop/ÖRNEK HUKUK/Ali/2024-1 Esas",
    nfd("/Users/x/Desktop/ÖRNEK HUKUK/Veli"),
    "/Volumes/ORNEK-DISK/ORNEK-HUKUK/x",
    "ÖRNEK-HUKUK klasoru",
    "mcp__Yarg__PRO__ictihat_ara cagrisi",
    "mcp__00000000-0000-4000-8000-000000000000__ictihat_ara",
    "mcp__x__mevzuat_getir",
    "aym_ictihat_ara",
    "semantik_ictihat_ara",
    "kurum_karari_ara",
    "~/Desktop/GELEN TEBLİGAT 2/songunler.tsv",
    "kisi@ornekhukuk.com",
    "uyap evraki",
    "~/.claude/projects/-Users-x-OzelArsiv/memory/a.md",
]
TEMIZ_ORNEKLER = ["tenetbrain esitle yavas", "kuyruk dosyasi", "duyapi", "mevzuat okumasi"]


@sinama
def e14_uretilmis_dosyaya_elle_satir_korunur(o):
    o.kos("esitle")
    yol = os.path.join(o.codex, "AGENTS.md")
    yaz(yol, oku(yol) + "ELLE-EKLENEN-KURAL\n")
    k, c = o.kos("esitle")
    esit(k, 0, "cikis " + c)
    assert "ELLE-EKLENEN-KURAL" in oku(yol), "elle satir ezildi"
    yerel = oku(o.p("adaptorler", "yerel", "codex.md"))
    assert "GÖÇ " in yerel and "ELLE-EKLENEN-KURAL" in yerel, "yerel eke GOC yok"
    assert any(s.split("\t")[2] == "esitle" for s in o.kuyruk()[1:]), "kuyrukta bilgi satiri yok"
    k, c = o.kos("esitle")
    assert "0 yazildi" in c, "ucuncu kosu yazdi: " + c
    esit(oku(yol).count("ELLE-EKLENEN-KURAL"), 1, "tekrar")
    k, c = o.kos("doktor")
    assert "elle degisiklik" not in (oku(o.p("yedekler", "doktor-son.txt")) or ""), "goc sonrasi cakisma kaldi"


@sinama
def hukuk_izi_uc_arac_ayni(o):
    sys.path.insert(0, os.path.join(DEPO, "araclar"))
    import dreaming_on_ozet
    for h in HUKUK_ORNEKLERI:
        assert tenetbrain_ortak.hukuk_mu(h), "ortak yakalamadi: " + h
        assert dreaming_on_ozet.hukuk_mu(h), "dreaming yakalamadi: " + h
        k, c = o.kos("hata", "belirti " + h)
        assert k != 0 and "reddedildi" in c, "tenetbrain.py hata kabul etti: " + h
    for t in TEMIZ_ORNEKLER:
        assert not tenetbrain_ortak.hukuk_mu(t), "yanlis pozitif: " + t
    esit(len(o.kuyruk()), 0, "kuyruga hukuk girdi")
    hk = os.path.join(o.d, nfd("ÖRNEK HUKUK"), "dava")
    os.makedirs(os.path.join(hk, ".tenetbrain"))
    yaz(os.path.join(hk, ".tenetbrain", "DURUM.md"), "x")
    esit(kanca("codex", {"cwd": hk}), (0, ""), "kanca hukuk yolunda")
    esit(kanca("agy", {"cwd": hk}), (0, "{}"), "agy kanca hukuk yolunda")


@sinama
def maskeleme_yeni_desenler(o):
    gizli = ["sk_live_51HabcdefGHIJKLmnop", "rk_live_abcdefghijkl12", "ya29.a0AfH6SMBxxxxxxxxxxxxxxx",
             "https://user:Gizl1Parola@host/x", "Authorization: Basic dXNlcjpwYXNzd29yZA=="]
    for g in gizli:
        o.kos("hata", "sir " + g)
    tum = "\n".join(o.kuyruk())
    for parca in ("51Habcdef", "abcdefghijkl12", "a0AfH6SMB", "Gizl1Parola", "dXNlcjpwYXNz"):
        assert parca not in tum, "maskelenmedi: " + parca
    assert "https://user:***@host/x" in tum, "URL bicimi bozuldu"


@sinama
def kanca_durum_sirri_maskelenir(o):
    pr = os.path.join(o.d, "pr")
    os.makedirs(os.path.join(pr, ".tenetbrain"))
    yaz(os.path.join(pr, ".tenetbrain", "DURUM.md"), "anahtar sk-ant-" + "q" * 30 + " api_key=GIZLIDEGER123\n")
    k, c = kanca("codex", {"cwd": pr})
    ac = json.loads(c)["hookSpecificOutput"]["additionalContext"]
    assert "q" * 20 not in ac and "GIZLIDEGER123" not in ac, "kanca sir sizdirdi"
    k, c = kanca("agy", {"cwd": pr})
    assert "GIZLIDEGER123" not in c, "agy kanca sir sizdirdi"


@sinama
def claude_satiri_baska_yerdeyken(o):
    ilk = "# baslik\n@~/TenetBrain/TENETBRAIN.md\nkural\n"
    yaz(o.claude, ilk)
    o.kos("esitle")
    m = oku(o.claude)
    esit(m.split("\n")[0], "@~/TenetBrain/TENETBRAIN.md", "ilk satir")
    esit(m.count("@~/TenetBrain/TENETBRAIN.md"), 1, "ikinci kez eklendi")
    o.kos("geri-al")
    esit(oku(o.claude), ilk, "geri-al satiri eski yerine koymadi")


@sinama
def geri_al_claude_yalniz_ilk_satir(o):
    o.kos("esitle")
    yaz(o.claude, oku(o.claude) + "SONRADAN-KURAL\n")
    k, c = o.kos("geri-al")
    esit(k, 0, "cikis")
    esit(oku(o.claude), ESKI_CLAUDE + "SONRADAN-KURAL\n", "sonraki kural kayboldu")
    assert "claude-CLAUDE.md +0/-1 satir (yalniz ilk satir)" in c, "satir sayisi yazilmadi: " + c
    assert "codex-AGENTS.md +" in c, "codex satir sayisi yok"


@sinama
def geri_al_iki_kez_art_arda(o):
    o.kos("esitle")
    yaz(o.p("TENETBRAIN.md"), oku(o.p("TENETBRAIN.md")) + "- YENI-KART-SATIRI\n")
    o.kos("esitle")
    yol = os.path.join(o.codex, "AGENTS.md")
    assert "YENI-KART-SATIRI" in oku(yol), "ikinci esitle"
    o.kos("geri-al")
    m = oku(yol)
    assert "YENI-KART-SATIRI" not in m and "TENETBRAIN-SINAMA-7Q4" in m, "ilk geri-al ikinci esitle'yi almadi"
    o.kos("geri-al")
    esit(oku(yol), ESKI_CODEX, "ikinci geri-al ilk esitle'yi almadi")
    esit(oku(o.claude), ESKI_CLAUDE, "claude")


@sinama
def kural_dosyasinda_hukuk_izi(o):
    yaz(o.p("kurallar", "genel.md"), "- ders: ~/Desktop/ÖRNEK HUKUK/Ali dosyasi\n")
    once = anlik(o)
    k, c = o.kos("esitle")
    assert k != 0 and "hukuk izi" in c, "esitle uretti: " + c
    esit(anlik(o), once, "hukuk izinde dosya yazildi")
    k, c = o.kos("doktor")
    esit(k, 1, "doktor bulgu")
    assert "kurallar/genel.md" in oku(o.p("yedekler", "doktor-son.txt")), "doktor yakalamadi"
    yaz(o.p("kurallar", "genel.md"), "temiz\n")
    yaz(o.p("adaptorler", "yerel", "gemini.md"), "uyap notu\n")
    k, c = o.kos("esitle")
    assert k != 0, "yerel ekte hukuk izi kabul edildi"


@sinama
def hata_ayikla_al(o):
    k, c = o.kos("hata", "ayikla", "--al")
    esit(c.strip(), "0", "bos kuyruk")
    o.kos("hata", "bir")
    o.kos("hata", "iki")
    k, c = o.kos("hata", "ayikla", "--al")
    yol = c.strip()
    assert os.path.basename(yol).startswith("kuyruk-") and yol.endswith(".tsv"), yol
    esit(len(oku(yol).splitlines()), 3, "tasinan satir")
    esit(o.kuyruk(), ["zaman\tarac\tkaynak\tbelirti\tkanit_yolu"], "yerinde yalniz baslik")
    k, c = o.kos("hata", "bekleyen")
    esit(c.strip(), "0", "bekleyen")


@sinama
def yaz_baglanti_ve_izin_korunur(o):
    asil = os.path.join(o.d, "dotfiles", "CLAUDE.md")
    yaz(asil, ESKI_CLAUDE)
    os.remove(o.claude)
    os.symlink(asil, o.claude)
    o.kos("esitle")
    assert os.path.islink(o.claude), "baglanti duz dosya oldu"
    assert oku(asil).startswith("@~/TenetBrain/TENETBRAIN.md"), "asil hedef guncellenmedi"
    yol = os.path.join(o.codex, "AGENTS.md")
    os.chmod(yol, 0o600)
    yaz(o.p("TENETBRAIN.md"), oku(o.p("TENETBRAIN.md")) + "- ek\n")
    o.kos("esitle")
    esit(oct(os.stat(yol).st_mode & 0o777), oct(0o600), "izin korunmadi")
    artik = [f for f in os.listdir(o.codex) if f.startswith(".tenetbrain-")]
    esit(artik, [], "gecici dosya kaldi")


def git_depo(o):
    subprocess.run(["git", "-C", o.kok, "init", "-q"], check=True)
    for a in (["add", "TENETBRAIN.md"], ["commit", "-qm", "t"]):
        subprocess.run(["git", "-C", o.kok, "-c", "user.name=t", "-c", "user.email=t@t"] + a, check=True)


@sinama
def yedekle_tutma_ve_trash_yok(o):
    git_depo(o)
    hedef = os.path.join(o.drive, "tenetbrain")
    os.makedirs(hedef)
    for g in range(1, 8):
        yaz(os.path.join(hedef, "tenetbrain-2026110%d.bundle" % g), "eski")
    cop = os.path.join(o.d, "cop")
    os.makedirs(cop)
    sahte = os.path.join(o.d, "sahte-trash.sh")
    yaz(sahte, '#!/bin/sh\nmv "$1" "%s/"\n' % cop)
    os.chmod(sahte, 0o755)
    k, c = o.kos("yedekle", env={"TENETBRAIN_TRASH": sahte})
    esit(k, 0, "cikis " + c)
    kalan = sorted(os.listdir(hedef))
    esit(len(kalan), 7, "yalniz 7 kalmali")
    esit(os.listdir(cop), ["tenetbrain-20261101.bundle"], "en eski Cop'e")
    yaz(os.path.join(hedef, "tenetbrain-20261001.bundle"), "daha eski")
    k, c = o.kos("yedekle", env={"TENETBRAIN_TRASH": "yok"})
    esit(k, 0, "trash yokken cikis")
    assert any("Cop'e atilamadi" in s for s in o.kuyruk()[1:]), "trash yok kuyruga dusmedi"


@sinama
def yedekle_bundle_hatasi_kuyrukta(o):
    os.makedirs(o.drive)
    k, c = o.kos("yedekle")  # git deposu degil: bundle duser
    assert k != 0, "bundle hatasi kabul"
    assert any("git bundle basarisiz" in s for s in o.kuyruk()[1:]), "kuyruga dusmedi"
    artik = [f for f in os.listdir(os.path.join(o.drive, "tenetbrain")) if f.endswith(".yaziliyor")]
    esit(artik, [], "yarim bundle kaldi")


@sinama
def kanca_sinir_durumlari(o):
    for girdi in ("{bozuk", "", "[1,2]"):
        p = subprocess.run(["/usr/bin/python3", KANCA_PY, "agy"], input=girdi, capture_output=True, text=True,
                           cwd=o.d)
        esit(p.returncode, 0, "agy cikis")
        json.loads(p.stdout)  # her zaman gecerli JSON
    k, c = kanca("agy", {"workspacePaths": []})
    esit(k, 0, "bos workspacePaths")
    json.loads(c)
    kok = os.path.join(o.d, "derin")
    os.makedirs(os.path.join(kok, ".tenetbrain"))
    yaz(os.path.join(kok, ".tenetbrain", "DURUM.md"), "DERIN-DURUM")
    alti = os.path.join(kok, "1", "2", "3", "4", "5", "6")
    yedi = os.path.join(alti, "7")
    os.makedirs(yedi)
    k, c = kanca("codex", {"cwd": alti})
    assert "DERIN-DURUM" in c, "6 ust klasorde bulunmadi"
    esit(kanca("codex", {"cwd": yedi}), (0, ""), "7 ust klasor siniri asildi")
    ev = os.path.join(kok, "ev")
    os.makedirs(os.path.join(ev, "x"))
    p = subprocess.run(["/usr/bin/python3", KANCA_PY, "codex"], input=json.dumps({"cwd": os.path.join(ev, "x")}),
                       capture_output=True, text=True, env=dict(os.environ, TENETBRAIN_EV=ev))
    esit(p.stdout, "", "ev dizininde durmadi")


@sinama
def geri_al_sonrasi_esitle_goc_yapmaz(o):
    o.kos("esitle")
    yaz(o.p("TENETBRAIN.md"), oku(o.p("TENETBRAIN.md")) + "- ESKI-KALDIRILACAK-KURAL\n")
    o.kos("esitle")
    yaz(o.p("TENETBRAIN.md"), oku(o.p("TENETBRAIN.md")).replace("- ESKI-KALDIRILACAK-KURAL\n", ""))
    o.kos("esitle")
    o.kos("geri-al")
    k, c = o.kos("esitle")
    esit(k, 0, "cikis " + c)
    assert "ESKI-KALDIRILACAK-KURAL" not in oku(o.p("adaptorler", "yerel", "codex.md")), "geri-al GOC sanildi"
    assert "ESKI-KALDIRILACAK-KURAL" not in oku(os.path.join(o.codex, "AGENTS.md")), "kaldirilan kural canlandi"
    assert not any(s.split("\t")[2] == "esitle" for s in o.kuyruk()[1:]), "yanlis elle degisiklik uyarisi"


@sinama
def goc_sirlari_maskeler(o):
    yaz(os.path.join(o.codex, "AGENTS.md"), "eski kural\nOPENAI_API_KEY=sk-proj-abcdefghijklmnopqrstuv\n")
    o.kos("esitle")
    yerel = oku(o.p("adaptorler", "yerel", "codex.md"))
    assert "abcdefghijklmnopqrstuv" not in yerel and "eski kural" in yerel, "baslıksiz gocte sir: " + yerel
    yol = os.path.join(o.codex, "AGENTS.md")
    yaz(yol, oku(yol) + "token: GIZLITOKEN123456\n")
    o.kos("esitle")
    yerel = oku(o.p("adaptorler", "yerel", "codex.md"))
    assert "GIZLITOKEN123456" not in yerel and "GÖÇ " in yerel, "E14 gocte sir"
    assert "GIZLITOKEN123456" not in oku(yol), "hedefte sir kaldi"


@sinama
def url_parola_bolu_isaretli(o):
    esit(tenetbrain_ortak.maskele("https://user:Gizl1/Parola@host/x"), "https://user:***@host/x", "bolulu parola")


@sinama
def havuz_ayari_yoksa_esitle_sessiz(o):
    k, c = o.kos("esitle", env={"TENETBRAIN_HAVUZ_ARAC": "/yok/havuz.py"})
    esit(k, 0, "esitle")
    assert "havuz" not in c, "ayar yokken havuz denendi: " + c


@sinama
def havuz_esitle_topla_sonra_uret(o):
    yaz(o.p("adaptorler", "havuz", "ayar.json"), "{}")
    arac = os.path.join(o.d, "havuz.py")
    yaz(arac, "import sys\nopen(%r, 'a').write(sys.argv[3] + ' ')\nprint('tamam ' + sys.argv[3])\n" % os.path.join(o.d, "iz"))
    k, c = o.kos("esitle", env={"TENETBRAIN_HAVUZ_ARAC": arac})
    esit(k, 0, "esitle")
    esit(oku(os.path.join(o.d, "iz")), "topla uret ", "sira")
    assert "havuz uret: tamam uret" in c, c
    o.kos("esitle", "--kuru", env={"TENETBRAIN_HAVUZ_ARAC": arac})
    esit(oku(os.path.join(o.d, "iz")), "topla uret ", "kuru kosu havuza dokundu")


@sinama
def havuz_hatasi_esitlemeyi_dusurmez(o):
    yaz(o.p("adaptorler", "havuz", "ayar.json"), "{}")
    arac = os.path.join(o.d, "havuz.py")
    sir = "sk-" + "aB3dE5fG" * 4
    yaz(arac, "import sys\nprint('hata: icra dosyasi %s', file=sys.stderr)\nsys.exit(2)\n" % sir)
    k, c = o.kos("esitle", env={"TENETBRAIN_HAVUZ_ARAC": arac})
    esit(k, 0, "esitle")
    assert "HATA 2" in c and sir not in c, c
    assert any("havuz uret basarisiz" in s for s in o.kuyruk()), "kuyruga yazilmadi"
    assert not any("icra" in s or sir in s for s in o.kuyruk()), "ileti kuyruga girdi"
    esit(o.kos("havuz", "uret", env={"TENETBRAIN_HAVUZ_ARAC": arac})[0], 2, "dogrudan komut cikis kodu")


def main():
    gecen = 0
    for ad, neden in SONUC:
        if neden is None:
            gecen += 1
        else:
            print("DUSTU %s: %s" % (ad, neden))
    shutil.rmtree(GECICI, ignore_errors=True)
    print("SONUC", gecen, "/", len(SONUC))
    sys.exit(0 if gecen == len(SONUC) else 1)


if __name__ == "__main__":
    main()
