#!/usr/bin/python3
"""TenetBrain sohbet izi (F9; TASARIM E12): dosya degistirmeyen anlamli sohbetlerin kisa ozeti aylik dosyaya.

Kullanim:
  iz.py gece [--kuru] [--gun N] [--tarih YYYY-AA-GG]   (varsayilan --gun 2: dun ve bugun; tekrar yazilmaz)
  iz.py son [N]                                         son N iz basligi (varsayilan 10)

Secim: dreaming on ozetinin cozumleyicileri (araclar/dreaming_on_ozet.py, modelsiz) ile Claude, Codex ve
Antigravity oturumlari okunur. Yazilir: dosya degistirmemis (Edit/Write/patch/commit yok), en az 4 insan
mesaji olan, alt ajan ya da yardimci is emri olmayan, hukuk izi tasimayan oturum. Ozet en cok 450 karakter:
ilk istek + son yanitin ilk cumlesi, suzgecten gecmis ve maskeli. Hedef: sohbetler/YYYY-AA.md (git disi).
Dreaming'in iz ve kuyruk dosyalarina yazmaz. Yollar TENETBRAIN_* ile degisir. /usr/bin/python3 3.9, standart kutuphane.
"""
import datetime
import glob
import json
import os
import re
import sys

BURADA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURADA)
import dreaming_on_ozet as oz  # noqa: E402
import tenetbrain_ortak as ortak  # noqa: E402

OZET_TAVAN = 450
MIN_MESAJ = 4
SON_ADET = 10
YAZMA_ARACLARI = {
    "write", "edit", "multiedit", "notebookedit",                         # Claude
    "apply_patch", "write_file", "edit_file", "create_file",               # Codex
    "write_to_file", "replace_file_content", "multi_replace_file_content",  # Antigravity
    "str_replace_editor", "replace",
}
DEGISTIRME_IZI = re.compile(r"\bgit\s+(?:-C\s+\S+\s+)?commit\b|\*\*\* Begin Patch|\bapply_patch\b")
# Ham kayitta yazma araci cagrisi (tarih penceresi disindaki eski adimlar da sayilir; Codex P2)
# Yalniz cagri kaydi sayilir (tool_use / function_call); istemdeki arac tanimi listesi ("name":"Edit") sayilmaz
HAM_YAZMA = re.compile(
    r'"type"\s*:\s*"(?:tool_use|function_call|custom_tool_call|tool_call)"[^{}]{0,300}?'
    r'"name"\s*:\s*"(?:%s)"' % "|".join(re.escape(a) for a in sorted(YAZMA_ARACLARI)), re.I)
HAM_TAVAN = 64 * 1024 * 1024
GIZLI_IZ = re.compile(r"gizlilik\s*:|<!--\s*gizli\b", re.I)
IZ_ISARETI = re.compile(r"<!-- iz:(\S+) -->")
SATIR = re.compile(r"^- (\d{2}\.\d{2} \d{2}:\d{2}) · (\w+) · (.*?) · (.*?) · .*<!-- iz:(\S+) -->\s*$")
CUMLE_SONU = re.compile(r"(?<=[.!?…])\s+")
# Insan yazmamis kullanici rolu iletileri (oturumlar arasi ileti, gorev bildirimi, olay); dreaming desenine ek
MAKINE = re.compile(
    r"^\s*(?:Another Claude session sent a message|<cross-session-message|<task-notification|"
    r"<side-sessions-event|<ci-monitor-event|<command-name>|<local-command|Caveat: The messages below|"
    r"\[Request interrupted|This session is being continued from a previous conversation|"
    r"<scheduled-task|<system-reminder|UserPromptSubmit hook|SessionStart hook|[A-Za-z]+ hook additional context|"
    r"TenetBrain kural hat|\[Image: original|"
    r"(?:Türkçe çalış\.\s*)?Sen [^\n]{0,80}(?:alt ajan|dal sohbeti|ajan[ıi]s[ıi]n)|"
    r"[^\n]{0,80}gece yoklamas[ıi]|[^\n]{0,80}\((?:TALİMAT|TALIMAT|talimat)\)\s*:)", re.I)
# ~/OzelArsiv ve alti hukuk olgu belleginin klasoru (panel/sayac ile ayni kural; F6 tenetbrain_ortak'a merkezilestirsin)
OZEL_ARSIV = os.path.expanduser("~/OzelArsiv")
ARAC_ADI = {"claude": "Claude", "codex": "Codex", "agy": "Antigravity"}


def yollar():
    kok = os.environ.get("TENETBRAIN_KOK") or os.path.expanduser("~/TenetBrain")
    return {"kok": kok, "sohbetler": os.path.join(kok, "sohbetler")}


# ---------------------------------------------------------------- secim
def insan_mesajlari(o):
    """Insanin yazdigi mesaj metinleri: makine istemleri, yardimci is emri ve bos mesaj sayilmaz."""
    if o.get("kokeni") == "codex_exec":
        return []
    sonuc = []
    for m in o.get("mesajlar") or []:
        t = str(m.get("metin") or "")
        if not t.strip() or oz.CLAUDE_MAKINE.match(t) or oz.CODEX_MAKINE.match(t) or MAKINE.match(t):
            continue
        if any(" ".join(t.split()) == " ".join(x.split()) for x in sonuc):
            continue  # ayni metnin tekrari (yeniden gonderim, otomatik dongu) bir kez sayilir
        sonuc.append(t)
    return sonuc


def ozel_arsiv_mu(o):
    """Calisma klasoru ya da kayit yolu ~/OzelArsiv altinda (Claude proje klasoru adi -...-OzelArsiv[-...])."""
    cwd = str(o.get("proje") or "").rstrip("/")
    if cwd == OZEL_ARSIV or cwd.startswith(OZEL_ARSIV + "/"):
        return True
    yol = str(o.get("yol") or "")
    return bool(re.search(r"-OzelArsiv(?:-|/|$)", yol))


def agy_degistirdi(ham):
    """Antigravity: PLANNER_RESPONSE.tool_calls (liste ya da metin) icinde yazma araci ya da
    run_command ile commit/patch (F7 Codex P2: HAM_YAZMA bu bicimi gormuyordu)."""
    for satir in ham.splitlines():
        if "PLANNER_RESPONSE" not in satir:
            continue
        try:
            d = json.loads(satir)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("type") != "PLANNER_RESPONSE":
            continue
        cagrilar, _ = oz._agy_araclar(d.get("tool_calls"))
        for ad, args in cagrilar:
            if str(ad).lower() in YAZMA_ARACLARI:
                return True
            if str(ad).lower() == "run_command" and DEGISTIRME_IZI.search(str(args or "")):
                return True
    return False


def ham_degistirdi(yol, kaynak=""):
    """Oturum kaydinin tamaminda yazma araci cagrisi var mi (okunamazsa False)."""
    try:
        if not yol or os.path.getsize(yol) > HAM_TAVAN:
            return False
        with open(yol, encoding="utf-8", errors="replace") as f:
            ham = f.read()
    except OSError:
        return False
    if kaynak == "agy" and agy_degistirdi(ham):
        return True
    return bool(HAM_YAZMA.search(ham))  # ham metinde commit/patch aranmaz: sistem istemlerinde gecer


def dosya_degistirdi(o):
    if o.get("yazilan"):
        return True
    if any(str(a).lower() in YAZMA_ARACLARI for a in (o.get("araclar") or {})):
        return True
    mesajlar = {str(m.get("metin") or "") for m in o.get("mesajlar") or []}
    if any(DEGISTIRME_IZI.search(str(x)) for x in o.get("metin_izleri") or [] if x not in mesajlar):
        return True
    yol = str(o.get("yol") or "")
    return os.path.isfile(yol) and ham_degistirdi(yol, o.get("kaynak") or "")


def secim_nedeni(o):
    """'' ise yazilir; degilse atlama nedeni: alt-ajan | dosya | az-mesaj | hukuk | gizli."""
    if ozel_arsiv_mu(o) or ortak.hukuk_mu(o.get("proje") or "", o.get("yol") or ""):
        return "hukuk"
    if o.get("alt_ajan") or o.get("kokeni") in ("alt-ajan", "zamanlanmis"):
        return "alt-ajan"
    if dosya_degistirdi(o):
        return "dosya"
    insan = insan_mesajlari(o)
    if len(insan) < MIN_MESAJ:
        return "az-mesaj"
    if ortak.hukuk_icerik_mu(o.get("proje") or "", o.get("baslik") or "", o.get("son_yanit") or "", *insan):
        return "hukuk"
    if any(GIZLI_IZ.search(ortak.katla(str(t))) for t in [o.get("baslik") or "", o.get("son_yanit") or ""] + insan):
        return "gizli"
    return ""


def _kisa(metin, n):
    m = oz.kirp(metin, 10 ** 6)  # gurultu atilir, tek kapi suzgeci ('' = hukuk/sir)
    return m if len(m) <= n else m[: n - 1].rstrip() + "…"


def ilk_cumle(metin):
    m = oz.kirp(metin, 10 ** 6)
    return CUMLE_SONU.split(m, 1)[0] if m else ""


def proje_adi(o):
    """Panel/sayac ile ayni adlandirma: scratch klasoru 'sohbet', worktree depo adina iner."""
    p = str(o.get("proje") or "").rstrip("/")
    if "/scratch-workspaces/" in p or os.path.basename(p).startswith("scratch-"):
        return "sohbet"
    for isaret in ("/.claude/worktrees/", "/.worktrees/", "/worktrees/"):
        if isaret in p:
            p = p.split(isaret)[0]
            break
    if p == os.path.expanduser("~"):
        return "ev"
    return os.path.basename(p) or "-"


def ozet_metni(o):
    """Ilk istek + son yanitin ilk cumlesi; en cok 450 karakter."""
    insan = insan_mesajlari(o)
    istek = _kisa(insan[0], 300) if insan else ""
    sonuc = ilk_cumle(o.get("son_yanit") or "")
    metin = "İstek: " + (istek or "-")
    if sonuc:
        metin += " Sonuç: " + sonuc
    metin = metin.replace("·", ",").replace("<!--", "").replace("-->", "")
    return metin if len(metin) <= OZET_TAVAN else metin[: OZET_TAVAN - 1].rstrip() + "…"


def anahtar(o):
    return "%s:%s" % (o.get("kaynak"), o.get("id"))


def iz_satiri(o):
    """Tek satir; hukuk izi kalirsa None."""
    zt = o.get("son") or o.get("ilk")
    zaman = zt.strftime("%d.%m %H:%M") if zt else "--.-- --:--"
    insan = insan_mesajlari(o)
    baslik = _kisa(o.get("baslik") or "", 80) or _kisa(insan[0] if insan else "", 60) or "(başlıksız)"
    baslik = baslik.replace("·", ",")
    proje = _kisa(proje_adi(o), 40).replace("·", ",") or "-"
    satir = "- %s · %s · %s · %s · %s <!-- iz:%s -->" % (
        zaman, o.get("kaynak"), proje, baslik, ozet_metni(o), anahtar(o))
    s, neden = ortak.cikis_suz_neden(satir, {"hedef": "dosya"})
    if neden:
        return None
    return " ".join(s.split())


# ---------------------------------------------------------------- dosya
def yazilmislar():
    gorulen = set()
    for yol in glob.glob(os.path.join(yollar()["sohbetler"], "*.md")):
        try:
            with open(yol, encoding="utf-8") as f:
                gorulen.update(IZ_ISARETI.findall(f.read()))
        except OSError:
            pass
    return gorulen


def dosyaya_ekle(ay, satirlar):
    d = yollar()["sohbetler"]
    os.makedirs(d, exist_ok=True)
    gi = os.path.join(d, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w", encoding="utf-8") as f:
            f.write("# sohbet izi git disi: ozetler hukuk icermez ama kisisel olabilir\n*\n!.gitignore\n")
    yol = os.path.join(d, ay + ".md")
    yeni = not os.path.exists(yol)
    with open(yol, "a", encoding="utf-8") as f:
        if yeni:
            f.write("# Sohbet izi %s\n\n> Dosya değiştirmeyen anlamlı sohbetler, en çok %d karakter; "
                    "`iz.py gece` yazar, hukuk girmez.\n\n" % (ay, OZET_TAVAN))
        for s in satirlar:
            f.write(s + "\n")
    return yol


def _iz_anahtari(i):
    z = i["zaman"]  # "GG.AA SS:DD"; ay "YYYY-AA"
    return (i["ay"], z[3:5], z[0:2], z[6:], i["_sira"])


def son_izler(adet=SON_ADET):
    """Son N iz: {zaman, arac, proje, baslik}; dosya sirasi degil zaman sirasi (yeniden eskiye).
    Gecmis gun sonradan eklense de guncel izler one gecer (Codex P2)."""
    sonuc = []
    for yol in sorted(glob.glob(os.path.join(yollar()["sohbetler"], "*.md")), reverse=True):
        try:
            with open(yol, encoding="utf-8") as f:
                satirlar = f.read().splitlines()
        except OSError:
            continue
        for s in satirlar:
            m = SATIR.match(s)
            if m:
                sonuc.append({"ay": os.path.basename(yol)[:-3], "zaman": m.group(1), "arac": m.group(2),
                              "proje": m.group(3), "baslik": m.group(4), "_sira": len(sonuc)})
    sonuc.sort(key=_iz_anahtari, reverse=True)  # esit zamanda sonra yazilan once
    for i in sonuc:
        i.pop("_sira")
    return sonuc[:adet]


# ---------------------------------------------------------------- toplama
def oturumlari_topla(bas, bit):
    """Dreaming cozumleyicileriyle oturumlar (iz yok sayilir, dreaming dosyalarina yazilmaz).
    Donus: (ozetler, hukuk_atlanan)."""
    ozetler, hukuk = [], 0
    tar = oz.tarayici_yukle()
    if tar is not None:
        for o, _ in oz.claude_tara(tar, bas, bit, {}):
            ozetler.append(o)
    for yol in oz.codex_dosyalari(bas):
        o, neden, _ = oz.codex_coz(yol, bas, bit, {})
        if neden == "hukuk":
            hukuk += 1
        elif o:
            ozetler.append(o)
    klasorler = oz.agy_calisma_klasorleri()
    for kimlik, yol in oz.agy_dosyalari(bas):
        o, neden, _ = oz.agy_coz(kimlik, yol, bas, bit, {}, klasorler)
        if neden == "hukuk":
            hukuk += 1
        elif o:
            ozetler.append(o)
    return ozetler, hukuk


def gece(ozetler, kuru=False, hukuk_onceden=0):
    """Secer ve (kuru degilse) yazar. Donus: rapor sozlugu."""
    gorulen = yazilmislar()
    sayac = {"aday": len(ozetler), "dosya": 0, "az-mesaj": 0, "hukuk": hukuk_onceden, "alt-ajan": 0, "gizli": 0, "tekrar": 0}
    secilen = []
    for o in sorted(ozetler, key=lambda o: (o.get("son") or o.get("ilk") or datetime.datetime.min.replace(
            tzinfo=datetime.timezone.utc))):
        n = secim_nedeni(o)
        if n:
            sayac[n] += 1
            continue
        if anahtar(o) in gorulen:
            sayac["tekrar"] += 1
            continue
        s = iz_satiri(o)
        if not s:
            sayac["hukuk"] += 1
            continue
        gorulen.add(anahtar(o))
        zt = o.get("son") or o.get("ilk") or datetime.datetime.now()
        secilen.append((zt.strftime("%Y-%m"), s, o))
    yazilan = {}
    if not kuru:
        aylar = {}
        for ay, s, _ in secilen:
            aylar.setdefault(ay, []).append(s)
        for ay, satirlar in aylar.items():
            yazilan[dosyaya_ekle(ay, satirlar)] = len(satirlar)
    basliklar = []
    for _, s, o in secilen:
        m = SATIR.match(s)
        basliklar.append("%s · %s · %s" % (ARAC_ADI.get(o.get("kaynak"), o.get("kaynak")),
                                          m.group(3) if m else "-", m.group(4) if m else "-"))
    kaynak = {}
    for _, _, o in secilen:
        kaynak[o.get("kaynak")] = kaynak.get(o.get("kaynak"), 0) + 1
    return {"sayac": sayac, "secilen": len(secilen), "kaynak": kaynak, "basliklar": basliklar, "yazilan": yazilan}


def komut_gece(argv):
    kuru = "--kuru" in argv
    gun, tarih = 2, None
    try:
        if "--gun" in argv:
            gun = max(1, int(argv[argv.index("--gun") + 1]))
        if "--tarih" in argv:
            tarih = argv[argv.index("--tarih") + 1]
            datetime.datetime.strptime(tarih, "%Y-%m-%d")
    except (IndexError, ValueError):
        print("kullanım: iz.py gece [--kuru] [--gun N] [--tarih YYYY-AA-GG]", file=sys.stderr)
        return 2
    simdi = datetime.datetime.now().astimezone()
    if tarih:
        g = datetime.datetime.strptime(tarih, "%Y-%m-%d").replace(tzinfo=simdi.tzinfo)
        bas, bit = g, g + datetime.timedelta(days=1)
    else:
        bas = (simdi - datetime.timedelta(days=gun - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
        bit = simdi
    ozetler, hukuk = oturumlari_topla(bas, bit)
    r = gece(ozetler, kuru, hukuk)
    s = r["sayac"]
    print("iz %s: aday %d, %s %d (%s); atlanan: dosya değiştiren %d, 4 mesaj altı %d, hukuk %d, alt ajan %d, gizli %d, "
          "önceden yazılmış %d" % (
              "kuru" if kuru else "gece", s["aday"], "yazılacak" if kuru else "yazılan", r["secilen"],
              ", ".join("%s %d" % (ARAC_ADI.get(k, k), v) for k, v in sorted(r["kaynak"].items())) or "-",
              s["dosya"], s["az-mesaj"], s["hukuk"], s["alt-ajan"], s["gizli"], s["tekrar"]))
    for b in r["basliklar"]:
        print("- " + b)
    return 0


def komut_son(argv):
    adet = int(argv[0]) if argv and argv[0].isdigit() else SON_ADET
    for i in son_izler(adet):
        print("%s · %s · %s · %s" % (i["zaman"], i["arac"], i["proje"], i["baslik"]))
    return 0


def main(argv):
    tablo = {"gece": komut_gece, "son": komut_son}
    if not argv or argv[0] not in tablo:
        print(__doc__.strip().split("\n\n")[1])
        return 2
    return tablo[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
