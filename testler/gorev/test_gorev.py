#!/usr/bin/python3
"""F9 sinamalari: araclar/gorev.py (gorev, gecikme, konu), araclar/iz.py (sohbet izi), panel v2 verisi.
Calistir: /usr/bin/python3 ~/TenetBrain/testler/gorev/test_gorev.py
Her sey gecici klasorde; yollar TENETBRAIN_* ortam degiskenleriyle yonlendirilir (HOME degismez).
Cikti: her dusen sinama icin 'DUSTU <ad>: <neden>', son satir 'SONUC gecen / toplam'."""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile

DEPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARACLAR = os.path.join(DEPO, "araclar")
PY = "/usr/bin/python3"

gecici = tempfile.mkdtemp(prefix="tenetbrain-gorev-")
KOK = os.path.join(gecici, "TenetBrain")
BOS = os.path.join(gecici, "bos")
TARAYICI = os.path.join(gecici, "sahte_tarayici.py")
CLAUDE_KAYIT = os.path.join(gecici, "claude")
for d in (KOK, BOS, CLAUDE_KAYIT):
    os.makedirs(d, exist_ok=True)

# Sahte Claude tarayicisi: her .jsonl'nin ilk satiri oturum_coz sozlugu, sonrakiler asistan kayitlari
with open(TARAYICI, "w", encoding="utf-8") as f:
    f.write('''import glob, json, os
PROJELER = %r
def oturum_dosyalari():
    return sorted(glob.glob(os.path.join(PROJELER, "*.jsonl")))
def oturum_coz(yol, bas, bit):
    with open(yol, encoding="utf-8") as fh:
        d = json.loads(fh.readline())
    from datetime import datetime
    d["p_ilk"] = datetime.fromisoformat(d.pop("ilk_iso"))
    d["p_son"] = datetime.fromisoformat(d.pop("son_iso"))
    return d
''' % CLAUDE_KAYIT)

ORTAM = {"TENETBRAIN_KOK": KOK, "TENETBRAIN_TARAYICI": TARAYICI, "TENETBRAIN_CLAUDE_PROJELER": CLAUDE_KAYIT,
         "TENETBRAIN_CODEX_OTURUM": BOS, "TENETBRAIN_AGY_BEYIN": os.path.join(BOS, "brain"),
         "TENETBRAIN_IZ": os.path.join(KOK, "yedekler", "dreaming-iz.json"),
         "TENETBRAIN_OTURUM_DIR": BOS, "TENETBRAIN_CODEX_DIR": BOS, "TENETBRAIN_AGY_DIR": BOS}
os.environ.update(ORTAM)
os.environ.pop("TENETBRAIN_SIMDI", None)
sys.path.insert(0, ARACLAR)
import gorev  # noqa: E402
import iz  # noqa: E402
import dreaming_on_ozet as oz  # noqa: E402

SIR = "sk-ant-api03-ABCDEFGHIJKLMNOPQRSTUVWX"
SONUC = []
YER = datetime.datetime.now().astimezone().tzinfo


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


def oku(yol):
    try:
        with open(yol, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def sifirla():
    for ad in ("gorevler.tsv", "konular.md", "konular-arsiv.md", "sohbetler", "yedekler", "acik-kaynak"):
        y = os.path.join(KOK, ad)
        if os.path.isdir(y):
            shutil.rmtree(y)
        elif os.path.exists(y):
            os.remove(y)
    os.environ.pop("TENETBRAIN_SIMDI", None)


def reddedildi(f, *a, **k):
    try:
        f(*a, **k)
    except gorev.Ret:
        return True
    return False


# ---------------------------------------------------------------- gorevler
@sinama("gorev_ekle_guncelle")
def _():
    sifirla()
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-01T10:00:00"
    g = gorev.gorev_ekle("Panel v2", "TenetBrain", siradaki="sablon", bitis="sinama yesil", son_tarih="15.12.2026",
                         sahip="F9")
    assert g["kimlik"] == "G001" and g["son_tarih"] == "2026-12-15", g
    g2 = gorev.gorev_ekle("Ikinci", "Ornekler")
    assert g2["kimlik"] == "G002"
    satirlar = oku(os.path.join(KOK, "gorevler.tsv")).splitlines()
    assert satirlar[0] == "\t".join(gorev.ALANLAR), "baslik satiri"
    assert len(satirlar) == 3 and len(satirlar[1].split("\t")) == 9, satirlar
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-03T09:00:00"
    g = gorev.gorev_guncelle("G001", durum="suruyor", siradaki="test\tyaz")
    assert g["durum"] == "suruyor" and g["siradaki"] == "test yaz" and g["guncelleme"].startswith("2026-12-03"), g
    assert reddedildi(gorev.gorev_guncelle, "G001", durum="yanlis"), "gecersiz durum"
    assert reddedildi(gorev.gorev_guncelle, "G099", durum="bitti"), "olmayan kimlik"
    assert reddedildi(gorev.gorev_ekle, "x", "p", son_tarih="31-31-2026"), "gecersiz tarih"
    liste = gorev.gorev_oku()
    assert [x["kimlik"] for x in liste] == ["G001", "G002"]


@sinama("gecikme_ve_kuyruk")
def _():
    sifirla()
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-01T10:00:00"
    gorev.gorev_ekle("Son tarihli", "A", son_tarih="2026-12-05")
    gorev.gorev_ekle("Bayatlayan", "B")
    gorev.gorev_ekle("Biten", "C", son_tarih="2026-12-02")
    gorev.gorev_guncelle("G003", durum="bitti")
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-06T10:00:00"
    g = {x["kimlik"]: x["neden"] for x in gorev.gecikenler()}
    assert list(g) == ["G001"] and "son tarih" in g["G001"], g
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-08T11:00:00"
    g = {x["kimlik"]: x["neden"] for x in gorev.gecikenler()}
    assert set(g) == {"G001", "G002"} and "7 gündür" in g["G002"], g
    assert gorev.gecikme_kuyruga(gorev.gecikenler()) == 2, "ilk gun kuyruga yazmali"
    assert gorev.gecikme_kuyruga(gorev.gecikenler()) == 0, "ayni gun ikinci kez yazmamali"
    k = oku(os.path.join(KOK, "acik-kaynak", "hata-kuyrugu.tsv"))
    assert k.count("görev gecikti") == 2 and "\tgorev\t" in k, k
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-09T11:00:00"
    assert gorev.gecikme_kuyruga(gorev.gecikenler()) == 2, "ertesi gun yeniden"
    r = subprocess.run([PY, os.path.join(ARACLAR, "gorev.py"), "gecikme", "--kuru"], capture_output=True, text=True,
                       env=dict(os.environ))
    assert r.returncode == 0 and "geciken 2; kuyruğa 0" in r.stdout, r.stdout + r.stderr


@sinama("hukuk_reddi_ve_sir")
def _():
    sifirla()
    once = oku(os.path.join(KOK, "gorevler.tsv"))
    for baslik, proje in (("ÖRNEK-HUKUK klasörünü düzenle", "x"), ("Dilekçe taslağı", "x"),
                          ("Takip", "/Volumes/ORNEK-DISK/ORNEK-HUKUK/2026"), ("UYAP evrakı indir", "x"),
                          ("songunler.tsv güncelle", "x")):
        assert reddedildi(gorev.gorev_ekle, baslik, proje), baslik
    assert oku(os.path.join(KOK, "gorevler.tsv")) == once, "hukuk reddi dosyaya dokunmamali"
    g = gorev.gorev_ekle("Anahtar yenile", "TenetBrain", siradaki="eski " + SIR + " iptal")
    assert SIR not in oku(os.path.join(KOK, "gorevler.tsv")) and "***" in g["siradaki"], g
    assert reddedildi(gorev.gorev_guncelle, "G001", siradaki="mahkeme kalemine git"), "guncellemede hukuk"
    r = subprocess.run([PY, os.path.join(ARACLAR, "gorev.py"), "ekle", "icra takibi", "--proje", "x"],
                       capture_output=True, text=True, env=dict(os.environ))
    assert r.returncode == 2 and "hukuk" in r.stderr, (r.returncode, r.stderr)
    r = subprocess.run([PY, os.path.join(ARACLAR, "gorev.py"), "ekle", "Normal is", "--proje", "TenetBrain"],
                       capture_output=True, text=True, env=dict(os.environ))
    assert r.returncode == 0 and "G002" in r.stdout, r.stdout + r.stderr


# ---------------------------------------------------------------- konular
@sinama("konu_ekle_kapat_liste")
def _():
    sifirla()
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-09T10:00:00"
    k, inen = gorev.konu_ekle("Ortak süzgeç · tek kaynak", "TenetBrain, Ornekler", "F6 bitince")
    assert inen == 0 and k["konu"] == "Ortak süzgeç , tek kaynak" and k["tarih"] == "09.12", k
    gorev.konu_ekle("Panel yayını", "TenetBrain")
    metin = oku(os.path.join(KOK, "konular.md"))
    assert "- [aktif] 09.12 · Ortak süzgeç , tek kaynak · TenetBrain, Ornekler · F6 bitince" in metin, metin
    assert "- [aktif] 09.12 · Panel yayını · TenetBrain · -" in metin, metin
    assert len(gorev.konu_aktif()) == 2
    gorev.konu_kapat("panel")
    assert [x["konu"] for x in gorev.konu_aktif()] == ["Ortak süzgeç , tek kaynak"]
    assert "- [kapalı] 09.12 · Panel yayını" in oku(os.path.join(KOK, "konular.md"))
    gorev.konu_kapat("1")
    assert gorev.konu_aktif() == []
    assert reddedildi(gorev.konu_ekle, "UETS tebligatları", "x"), "hukuk konu"
    assert reddedildi(gorev.konu_kapat, "yok-boyle"), "eslesmeyen kapatma"


@sinama("konu_tavan_ve_arsiv")
def _():
    sifirla()
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-09T10:00:00"
    maddeler = [{"durum": "kapalı" if i < 10 else "aktif", "tarih": "01.12", "konu": "Konu %02d" % i,
                 "projeler": "P", "sonraki": "-"} for i in range(60)]
    gorev.konu_yaz(maddeler)
    k, inen = gorev.konu_ekle("Yeni konu", "P")
    assert inen == 1, inen
    hepsi = gorev.konu_oku()
    assert len(hepsi) == 60 and hepsi[0]["konu"] == "Konu 01", hepsi[0]
    arsiv = oku(os.path.join(KOK, "konular-arsiv.md"))
    assert "- [kapalı] 01.12 · Konu 00 · P · -" in arsiv, arsiv
    aktif = [{"durum": "aktif", "tarih": "01.12", "konu": "A%02d" % i, "projeler": "P", "sonraki": "-"}
             for i in range(60)]
    gorev.konu_yaz(aktif)
    assert reddedildi(gorev.konu_ekle, "Fazla", "P"), "60 aktif varken ekleme reddedilmeli"
    assert len(gorev.konu_aktif()) == 60


# ---------------------------------------------------------------- sohbet izi
def ozet(kimlik, mesajlar, kaynak="claude", son_yanit="Tamam, karar verildi. Ayrinti sonra.", **ek):
    o = oz.bos_ozet(kaynak, kimlik, "/yok/" + kimlik)
    o["proje"] = "/Users/x/Projects/ornek"
    o["baslik"] = "Karar sohbeti " + kimlik
    zt = datetime.datetime(2026, 12, 9, 14, 30, tzinfo=YER)
    o["ilk"], o["son"] = zt, zt
    o["mesajlar"] = [{"saat": "14:30", "metin": m} for m in mesajlar]
    o["metin_izleri"] = list(mesajlar)
    o["son_yanit"] = son_yanit
    o.update(ek)
    return o


DORT = ["Hangi veritabanini secelim?", "Maliyet nasil?", "Peki yedekleme?", "Tamam, karar verelim."]


@sinama("iz_secimi")
def _():
    sifirla()
    assert iz.secim_nedeni(ozet("a1", DORT)) == "", "4 insan mesajli dosyasiz oturum secilmeli"
    assert iz.secim_nedeni(ozet("a2", DORT[:3])) == "az-mesaj"
    assert iz.secim_nedeni(ozet("a3", DORT, yazilan=2)) == "dosya"
    o = ozet("a4", DORT)
    o["araclar"]["apply_patch"] = 1
    assert iz.secim_nedeni(o) == "dosya", "patch"
    o = ozet("a5", DORT)
    o["metin_izleri"].append("git -C /x commit -m 'y'")
    assert iz.secim_nedeni(o) == "dosya", "commit"
    o = ozet("a6", DORT + ["git commit ne demek?"])
    assert iz.secim_nedeni(o) == "", "kullanicinin 'git commit' sozu dosya degisikligi sayilmaz"
    makine = DORT[:3] + ["Another Claude session sent a message: x", "<task-notification>y"]
    assert iz.secim_nedeni(ozet("a7", makine)) == "az-mesaj", "makine iletileri insan sayilmaz"
    assert iz.secim_nedeni(ozet("a8", DORT, kokeni="codex_exec", kaynak="codex")) == "az-mesaj", "yardimci is emri"
    assert iz.secim_nedeni(ozet("a9", DORT, alt_ajan=True)) == "alt-ajan"
    assert iz.secim_nedeni(ozet("b1", DORT[:3] + ["dilekçeyi gözden geçir"])) == "hukuk"
    o = ozet("b2", DORT)
    o["proje"] = "/Volumes/ORNEK-DISK/ORNEK-HUKUK/x"
    assert iz.secim_nedeni(o) == "hukuk", "hukuk yolu"


@sinama("iz_ozet_tavan_ve_maske")
def _():
    sifirla()
    uzun = ["Uzun istek " + "kelime " * 200 + SIR] + DORT[1:]
    o = ozet("c1", uzun, son_yanit="Ilk cumle burada bitiyor. " + "ikinci " * 100)
    m = iz.ozet_metni(o)
    assert len(m) <= iz.OZET_TAVAN, len(m)
    assert SIR not in m and "ikinci ikinci" not in m and m.startswith("İstek: Uzun istek"), m[:80]
    s = iz.iz_satiri(o)
    assert s and s.endswith("<!-- iz:claude:c1 -->") and "\n" not in s, s
    assert " · ornek · Karar sohbeti c1 · " in s, s
    o = ozet("c2", ["Sor: " + SIR] + DORT[1:], son_yanit="Sonuc. ")
    assert SIR not in (iz.iz_satiri(o) or ""), "sir maskelenmeli"


@sinama("iz_gece_yazim_ve_tekrar")
def _():
    sifirla()
    adaylar = [ozet("d1", DORT), ozet("d2", DORT[:2]), ozet("d3", DORT, yazilan=1),
               ozet("d4", DORT[:3] + ["avukat ile görüş"]), ozet("d5", DORT, kaynak="codex")]
    r = iz.gece(adaylar, kuru=True)
    assert r["secilen"] == 2 and not os.path.exists(os.path.join(KOK, "sohbetler")), "kuru kosu yazmamali"
    r = iz.gece(adaylar)
    s = r["sayac"]
    assert r["secilen"] == 2 and s["az-mesaj"] == 1 and s["dosya"] == 1 and s["hukuk"] == 1, r
    yol = os.path.join(KOK, "sohbetler", "2026-12.md")
    metin = oku(yol)
    assert metin.count("<!-- iz:") == 2 and "iz:claude:d1" in metin and "iz:codex:d5" in metin, metin
    assert "avukat" not in metin and "d3" not in metin
    assert oku(os.path.join(KOK, "sohbetler", ".gitignore")).splitlines()[1:] == ["*", "!.gitignore"]
    r = iz.gece(adaylar)
    assert r["secilen"] == 0 and r["sayac"]["tekrar"] == 2, r
    assert oku(yol).count("<!-- iz:") == 2, "tekrar yazilmamali"
    son = iz.son_izler(10)
    assert [x["baslik"] for x in son] == ["Karar sohbeti d5", "Karar sohbeti d1"], son
    assert not os.path.exists(os.environ["TENETBRAIN_IZ"]), "dreaming izine yazilmamali"


@sinama("iz_uctan_uca_tarayici")
def _():
    sifirla()
    bas = datetime.datetime(2026, 12, 9, 0, 0, tzinfo=YER)
    bit = bas + datetime.timedelta(days=1)

    def kayit(kimlik, mesajlar, yazilan=None):
        d = {"id": kimlik, "proje": "/Users/x/Projects/uc", "baslik": "Uctan uca " + kimlik, "kaynak": "insan",
             "kullanici_mesajlari": [{"saat": "10:00", "metin": m} for m in mesajlar], "surtunme": [],
             "araclar": {}, "arac_hatalari": [], "yazilan_dosyalar": yazilan or {}, "calistirilan_komutlar": [],
             "kendi": False, "alt_ajan": False, "ilk_iso": "2026-12-09T10:00:00+03:00",
             "son_iso": "2026-12-09T10:20:00+03:00"}
        asistan = {"type": "assistant", "timestamp": "2026-12-09T10:20:00+03:00",
                   "message": {"content": [{"type": "text", "text": "Sonuc net. Devam."}]}}
        with open(os.path.join(CLAUDE_KAYIT, kimlik + ".jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps(d) + "\n" + json.dumps(asistan) + "\n")

    kayit("e1", DORT)
    kayit("e2", DORT, yazilan={"/x/y.py": 1})
    ozetler, hukuk = iz.oturumlari_topla(bas, bit)
    assert sorted(o["id"] for o in ozetler) == ["e1", "e2"] and hukuk == 0, [o["id"] for o in ozetler]
    r = iz.gece(ozetler)
    assert r["secilen"] == 1 and r["basliklar"] == ["Claude · uc · Uctan uca e1"], r
    assert "Sonuç: Sonuc net." in oku(os.path.join(KOK, "sohbetler", "2026-12.md"))


@sinama("denetim_ozel_arsiv_hukuk")
def _():
    sifirla()
    o = ozet("f1", DORT)
    o["proje"] = os.path.expanduser("~/OzelArsiv")
    assert iz.secim_nedeni(o) == "hukuk", "~/OzelArsiv cwd, notr metin hukuk sayilmali"
    o = ozet("f2", DORT)
    o["proje"] = os.path.expanduser("~/OzelArsiv/notlar")
    assert iz.secim_nedeni(o) == "hukuk", "~/OzelArsiv alti"
    o = ozet("f3", DORT)
    o["proje"] = None
    o["yol"] = "/Users/x/.claude/projects/-Users-x-OzelArsiv/abc.jsonl"
    assert iz.secim_nedeni(o) == "hukuk", "kayit yolu -OzelArsiv"
    o = ozet("f4", DORT)
    o["proje"] = "/Users/x/OzelArsivArsiv"
    assert iz.secim_nedeni(o) == "", "OzelArsiv ile baslayan baska klasor hukuk degil"
    r = iz.gece([ozet("f5", DORT, proje=os.path.expanduser("~/OzelArsiv"))])
    assert r["secilen"] == 0 and r["sayac"]["hukuk"] == 1 and not os.path.exists(os.path.join(KOK, "sohbetler"))


@sinama("denetim_otomatik_iletiler")
def _():
    sifirla()
    # 09.12'de yanlis secilen oturumun bicimi: 3 gercek mesaj + TALIMAT gece yoklamasi + oturum olaylari
    cenaze = ["evet projeyi gelistirebilecek fikirlerini alayim", "uygulama kullanici cekme kancalarini incelesene",
              "evet, besini de gelistir.",
              "<side-sessions-event>None of the sessions you started is working",
              "CENAZE HİZMET gece yoklaması (TALİMAT): GELİŞTİRME-5 durumu nedir?",
              "<side-sessions-event>None of the sessions you started is working",
              "CENAZE HİZMET gece yoklaması (TALİMAT): ikinci tur"]
    assert iz.secim_nedeni(ozet("h1", cenaze)) == "az-mesaj", iz.insan_mesajlari(ozet("h1", cenaze))
    otomatik = DORT[:3] + [
        "Another Claude session sent a message: <cross-session-message from=x>BAŞLA</cross-session-message>",
        "<cross-session-message from=x>y</cross-session-message>", "<task-notification>bitti</task-notification>",
        "UserPromptSubmit hook additional context: TenetBrain kural hatırlatması: ...",
        "<system-reminder>x</system-reminder>", "<scheduled-task name=gece>calis</scheduled-task>",
        "PROJE X · TALİMAT (TALİMAT): iş emri geldi", "Türkçe çalış. Sen TENETBRAIN · DAL · F8 dal sohbetinin Opus alt ajanısın.",
        "Background (from the session that started this one): x", DORT[2], " ".join(DORT[1].split()) + " "]
    assert len(iz.insan_mesajlari(ozet("h2", otomatik))) == 3, iz.insan_mesajlari(ozet("h2", otomatik))
    assert iz.secim_nedeni(ozet("h2", otomatik)) == "az-mesaj"
    assert iz.secim_nedeni(ozet("h3", DORT + ["CENAZE HİZMET gece yoklaması (TALİMAT): x"])) == ""


@sinama("denetim_kucukler")
def _():
    sifirla()
    o = ozet("k1", DORT, proje="/Users/x/Library/scratch-workspaces/scratch-2026-12-05-317b8d")
    assert iz.proje_adi(o) == "sohbet", iz.proje_adi(o)
    o = ozet("k2", DORT, proje="/Users/x/Projects/ornekler/.claude/worktrees/dal-1")
    assert iz.proje_adi(o) == "ornekler", iz.proje_adi(o)
    r = subprocess.run([PY, os.path.join(ARACLAR, "iz.py"), "gece", "--gun", "x"], capture_output=True, text=True,
                       env=dict(os.environ))
    assert r.returncode == 2 and "kullanım" in r.stderr, (r.returncode, r.stderr)
    r = subprocess.run([PY, os.path.join(ARACLAR, "iz.py"), "gece", "--gun"], capture_output=True, text=True,
                       env=dict(os.environ))
    assert r.returncode == 2, r.stderr
    # elle GG.AA.YYYY yazilmis son tarih: cokmez, dogru karsilastirilir
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-09T10:00:00"
    with open(os.path.join(KOK, "gorevler.tsv"), "w", encoding="utf-8") as f:
        f.write("\t".join(gorev.ALANLAR) + "\n")
        f.write("G001\tA\tElle ileri\tacik\t\t\t10.12.2026\t\t2026-12-09T09:00:00\n")
        f.write("G002\tA\tElle gecmis\tacik\t\t\t08.12.2026\t\t2026-12-09T09:00:00\n")
        f.write("G003\tA\tBozuk tarih\tacik\t\t\tyarin\t\t2026-12-09T09:00:00\n")
    g = {x["kimlik"]: x["neden"] for x in gorev.gecikenler()}
    assert "G001" not in g and g.get("G002") == "son tarih geçti 08.12" and g.get("G003") == "son tarih okunamadı", g
    # bekliyor: 7 gun bayatlik alarmi yok, 30 gunde var
    sifirla()
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-01T10:00:00"
    gorev.gorev_ekle("Codex limiti bekleniyor", "A", durum="bekliyor")
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-10T10:00:00"
    assert gorev.gecikenler() == [], "bekliyor 9 gunde alarm vermemeli"
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-31T10:00:00"
    assert [x["kimlik"] for x in gorev.gecikenler()] == ["G001"]
    # kismi basarisizlik: gun isaretlenmez (hukuk izli elle satir hata kuyruguna girmez)
    sifirla()
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-09T10:00:00"
    with open(os.path.join(KOK, "gorevler.tsv"), "w", encoding="utf-8") as f:
        f.write("\t".join(gorev.ALANLAR) + "\n")
        f.write("G001\tA\tNormal\tacik\t\t\t2026-12-01\t\t2026-12-09T09:00:00\n")
        f.write("G002\tA\tdilekçe\tacik\t\t\t2026-12-01\t\t2026-12-09T09:00:00\n")
    assert gorev.gecikme_kuyruga(gorev.gecikenler()) == 1
    assert not os.path.exists(os.path.join(KOK, "yedekler", "gorev-gecikme-son")), "kismi yazimda isaret olmamali"


# ---------------------------------------------------------------- codex_incele duzeltmeleri
@sinama("codex_gizlilik_kilit_ham_siralama")
def _():
    sifirla()
    # P1: gizlilik on bilgisi / gizli isareti tek satira inince kaybolur: reddedilir
    assert reddedildi(gorev.gorev_ekle, "---\ngizlilik: ozel\n---\nnot", "TenetBrain"), "gizlilik on bilgisi"
    assert reddedildi(gorev.gorev_ekle, "is <!-- gizli -->", "TenetBrain"), "gizli isareti"
    assert reddedildi(gorev.konu_ekle, "konu", "TenetBrain", "Gizlilik : hassas"), "konu gizlilik"
    assert not os.path.exists(os.path.join(KOK, "gorevler.tsv")), "reddedilen yazildi"
    o = ozet("g1", DORT[:3] + ["Son not <!-- gizli -->"])
    assert iz.secim_nedeni(o) == "gizli", "gizli isaretli oturum izde"
    # P2: es zamanli ekleme ayni kimligi uretmez, gorev kaybolmaz
    kod = ("import sys; sys.path.insert(0, %r); import gorev\n"
           "for i in range(15): gorev.gorev_ekle('is %%s-%%d' %% (sys.argv[1], i), 'P')") % ARACLAR
    ps = [subprocess.Popen([PY, "-c", kod, str(n)], env=dict(os.environ)) for n in range(4)]
    assert all(p.wait() == 0 for p in ps), "es zamanli cagri dustu"
    liste = gorev.gorev_oku()
    kim = [x["kimlik"] for x in liste]
    assert len(liste) == 60 and len(set(kim)) == 60, (len(liste), len(set(kim)))
    assert not [f for f in os.listdir(KOK) if f.endswith(".tmp")], "gecici dosya kaldi"
    # P2: tarih penceresi disindaki yazma araci da sayilir (ham kayit)
    ham = os.path.join(gecici, "eski-oturum.jsonl")
    with open(ham, "w", encoding="utf-8") as f:
        f.write('{"type":"function_call","name":"apply_patch","arguments":"x"}\n')
    o = ozet("h1", DORT)
    o["yol"] = ham
    assert iz.secim_nedeni(o) == "dosya", "eski yazma araci"
    with open(ham, "w", encoding="utf-8") as f:
        f.write('{"tools":[{"name":"Edit","description":"x"},{"name":"apply_patch"}]}\n'
                '{"type":"message","text":"git commit ve *** Begin Patch anlatimi"}\n'
                '{"type":"tool_use","id":"t1","name":"Read","input":{}}\n')
    assert iz.secim_nedeni(o) == "", "arac tanimi ve anlatim yazma sayilmamali"
    with open(ham, "a", encoding="utf-8") as f:
        f.write('{"type":"tool_use","id":"t2","name":"Edit","input":{}}\n')
    assert iz.secim_nedeni(o) == "dosya", "Claude tool_use Edit"
    # P2: gecmis gun sonradan eklense de son izler zaman sirasinda
    d = os.path.join(KOK, "sohbetler")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "2026-12.md"), "w", encoding="utf-8") as f:
        f.write("- 09.12 14:30 · claude · p · Yeni · ozet <!-- iz:claude:y -->\n"
                "- 02.12 10:00 · claude · p · Eski · ozet <!-- iz:claude:e -->\n"
                "- 09.12 09:00 · codex · p · Sabah · ozet <!-- iz:codex:s -->\n")
    assert [i["baslik"] for i in iz.son_izler(2)] == ["Yeni", "Sabah"], iz.son_izler(3)


@sinama("agy_yazma_araclari")
def _():
    sifirla()
    # pencere ici: agy_coz araclari sayar (write_file) -> dosya
    o = ozet("ag1", DORT, kaynak="agy")
    o["araclar"]["write_file"] = 1
    assert iz.secim_nedeni(o) == "dosya", "agy pencere ici write_file"
    # tum gecmis: PLANNER_RESPONSE.tool_calls liste bicimi
    ham = os.path.join(gecici, "agy-oturum.jsonl")
    def yaz(*satirlar):
        with open(ham, "w", encoding="utf-8") as f:
            for d in satirlar:
                f.write(json.dumps(d) + "\n")
    o = ozet("ag2", DORT, kaynak="agy")
    o["yol"] = ham
    yaz({"type": "USER_INPUT", "content": "x"},
        {"type": "PLANNER_RESPONSE", "content": "", "tool_calls": [{"name": "search_web", "args": {}}]})
    assert iz.secim_nedeni(o) == "", "okuma araci yazma sayilmamali"
    yaz({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "edit_file", "args": {"path": "/x"}}]})
    assert iz.secim_nedeni(o) == "dosya", "agy liste edit_file"
    yaz({"type": "PLANNER_RESPONSE", "tool_calls": "[{'name': 'write_to_file', 'args': {'p': 1}}]"})
    assert iz.secim_nedeni(o) == "dosya", "agy metin bicimi write_to_file"
    yaz({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command",
                                                     "args": {"CommandLine": "git -C /x commit -m y"}}]})
    assert iz.secim_nedeni(o) == "dosya", "agy run_command commit"
    yaz({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "ls"}}]})
    assert iz.secim_nedeni(o) == "", "agy run_command ls yazma degil"


# ---------------------------------------------------------------- panel v2
@sinama("panel_v2_veri_ve_suzgec")
def _():
    sifirla()
    import panel  # TENETBRAIN_* yukarida ayarli
    os.environ["TENETBRAIN_SIMDI"] = "2026-12-01T10:00:00"
    gorev.gorev_ekle("Gecikecek is", "TenetBrain", son_tarih="2026-12-02", siradaki="adim " + SIR)
    gorev.gorev_ekle("Taze is", "Ornekler")
    gorev.gorev_ekle("Biten is", "X")
    gorev.gorev_guncelle("G003", durum="bitti")
    # elle yazilmis hukuk satiri: gorev.py reddederdi; panel yine de gostermemeli
    with open(os.path.join(KOK, "gorevler.tsv"), "a", encoding="utf-8") as f:
        f.write("G009\tx\tdilekçe hazırla\tacik\t\t\t\t\t2026-12-01T10:00:00\n")
    gorev.konu_ekle("Ortak konu", "TenetBrain, Ornekler", "karar")
    iz.gece([ozet("p1", DORT)])
    os.environ.pop("TENETBRAIN_SIMDI", None)
    v = panel.veri_uret()
    assert v["surum"] == 2
    g = v["gorevler"]
    assert g["acik_sayi"] == 2 and g["geciken"] >= 1, g
    assert [x["baslik"] for x in g["acik"]][0] == "Gecikecek is" and g["acik"][0]["gecikme"], g["acik"]
    assert [k["konu"] for k in v["konular"]] == ["Ortak konu"], v["konular"]
    assert [i["baslik"] for i in v["sohbet_izi"]] == ["Karar sohbeti p1"], v["sohbet_izi"]
    dok = json.dumps(v, ensure_ascii=False)
    assert SIR not in dok and "dilekçe" not in dok, "sir ya da hukuk panele sizdi"
    assert any(u["tur"] == "görev" for u in v["uyarilar"]), "gecikme uyarisi"
    sablon = oku(os.path.join(DEPO, "panel", "sablon.html"))
    for kim in ('id="gorevler"', 'id="konular"', 'id="izler"', "V.gorevler", "V.konular", "V.sohbet_izi"):
        assert kim in sablon, kim
    os.makedirs(os.path.join(KOK, "panel"), exist_ok=True)
    shutil.copy(os.path.join(DEPO, "panel", "sablon.html"), os.path.join(KOK, "panel", "sablon.html"))
    html = panel.sayfa_uret(v)
    assert "/*VERI*/null" not in html and "Gecikecek is" in html


shutil.rmtree(gecici, ignore_errors=True)
print("SONUC %d / %d" % (sum(SONUC), len(SONUC)))
sys.exit(0 if all(SONUC) else 1)
