#!/usr/bin/python3
"""TenetBrain sureklilik (F3): revizyonlu DURUM.md, makbuz, devral ve kayit okuyuculari.

tenetbrain.py (durum, makbuz, devral komutlari) ve kanca_sureklilik.py bunu ice aktarir.
Hukuk ve sir suzgeci tenetbrain_ortak'tan; Codex ve agy kayit ayristiricilari dreaming_on_ozet'ten.
Yalniz standart kutuphane, /usr/bin/python3 3.9.
Sinama icin ortam: TENETBRAIN_KOK, TENETBRAIN_CLAUDE_PROJELER, TENETBRAIN_CODEX_OTURUM, TENETBRAIN_AGY_BEYIN,
TENETBRAIN_AGY_GECMIS, TENETBRAIN_EV (ev dizini siniri; HOME degistirilmez).
"""
import contextlib
import datetime
import json
import os
import re
import subprocess
import time

import tenetbrain as T
from tenetbrain_ortak import (belge_hukuk_izi, cikis_suz, cikis_suz_neden, dis_veri_sar,  # noqa: F401
                         gizlilik_etiketi, hukuk_icerik_mu, hukuk_mu, maskele)

TAVAN_DURUM = 3000
TAVAN_MAKBUZ = 600
TAVAN_DEVRAL = 2500
MESAJ_SAYISI = 6
GIT_SATIR = 15
KILIT_BEKLE = 3.0       # saniye
MAKBUZ_TUT = 30         # son 30 makbuz tutulur (budama kanca disinda: makbuz ve durum yaz komutlari)
ARAC_DESENI = re.compile(r"^[a-z][a-z0-9\-]{0,19}$")


class Red(Exception):
    """Kullaniciya giden ret: (ileti, cikis kodu)."""

    def __init__(self, ileti, kod=3):
        Exception.__init__(self, ileti)
        self.kod = kod


# ---------------------------------------------------------------- proje ve kilit
def proje_coz(proje):
    """Proje klasorunun gercek yolu; yoksa Red(2). Hukuk yolu Red(3)."""
    if not proje:
        raise Red("proje yolu gerekli", 2)
    yol = os.path.realpath(os.path.expanduser(proje))
    if hukuk_mu(proje, yol):
        raise Red("reddedildi: hukuk yolu TenetBrain'e girmez", 3)
    if not os.path.isdir(yol):
        raise Red("proje klasoru yok: " + yol, 2)
    return yol


def tenetbrain_dizini(proje):
    return os.path.join(proje, ".tenetbrain")


@contextlib.contextmanager
def kilit(proje):
    """<proje>/.tenetbrain/.kilit dosyasinda fcntl.flock. Sahibi olen surecin kilidi kendiliginden
    birakilir; bayat kilit ve bayat kilidi silme yarisi yoktur. 3 sn icinde alinamazsa Red(4)."""
    import fcntl
    d = tenetbrain_dizini(proje)
    os.makedirs(d, exist_ok=True)
    k = os.path.join(d, ".durum.kilit")  # eski surumun .kilit dizinine carpmasin
    fd = os.open(k, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        son = time.time() + KILIT_BEKLE
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() > son:
                    raise Red("kilit alinamadi: " + k, 4)
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)  # kapatma kilidi birakir


# ---------------------------------------------------------------- DURUM.md (E13)
def on_bilgi_ayir(metin):
    """'---' ile sarili on bilgiyi ayirir: tek ayristirici tenetbrain_ortak.on_bilgi (BOM, CRLF, bas bosluk).
    Donus: (sozluk, govde)."""
    from tenetbrain_ortak import on_bilgi
    return on_bilgi(metin or "")


def revizyon_sayi(meta):
    try:
        return max(0, int(meta.get("revizyon", "0")))
    except ValueError:
        return 0


def durum_oku(proje):
    """Donus: (revizyon, meta, govde, yol). Dosya yoksa revizyon 0, govde ''."""
    yol = os.path.join(tenetbrain_dizini(proje), "DURUM.md")
    metin = T.oku(yol)
    if metin is None:
        return 0, {}, "", yol
    meta, govde = on_bilgi_ayir(metin)
    return revizyon_sayi(meta), meta, govde, yol


def durum_yaz(proje, beklenen, govde, arac):
    """Beklenen revizyon guncelle tutarsa yazar. Donus: yeni revizyon. Red(2) cakisma, Red(3) icerik."""
    verilen_meta, govde = on_bilgi_ayir(govde)  # verilen dosyanin on bilgisinden yalniz gizlilik kalir
    govde = maskele(govde).strip("\n") + "\n"
    if len(govde) > TAVAN_DURUM:
        raise Red("reddedildi: govde %d karakter, tavan %d" % (len(govde), TAVAN_DURUM), 3)
    iz = belge_hukuk_izi(govde)
    _, neden = cikis_suz_neden(govde, {"hedef": "dosya"})  # F6 tek kapi: sir + hukuk izi ve icerigi
    if iz or neden == "hukuk":
        raise Red("reddedildi: hukuk izi ya da hukuk icerigi DURUM.md'ye girmez (%s)" % (iz or "icerik"), 3)
    arac = arac or os.environ.get("TENETBRAIN_ARAC") or "bilinmiyor"
    if not ARAC_DESENI.match(arac):
        raise Red("gecersiz arac adi: " + arac, 2)
    with kilit(proje):
        guncel, eski_meta, _, yol = durum_oku(proje)
        if beklenen != guncel:
            raise Red("cakisma: beklenen revizyon %d, guncel revizyon %d" % (beklenen, guncel), 2)
        yeni = guncel + 1
        # gizlilik etiketi (F6): verilen dosyadaki, yoksa onceki DURUM.md'deki korunur
        giz = gizlilik_etiketi(verilen_meta.get("gizlilik")) or gizlilik_etiketi(eski_meta.get("gizlilik"))
        ek = ("gizlilik: %s\n" % giz) if giz else ""
        metin = "---\nrevizyon: %d\nguncelleyen: %s\nzaman: %s\n%s---\n%s" % (
            yeni, arac, T.zaman_iso(), ek, govde)
        T.yaz_atomik(yol, metin)
    return yeni


# ---------------------------------------------------------------- makbuz
def makbuz_dizini(proje):
    return os.path.join(tenetbrain_dizini(proje), "makbuz")


def makbuz_yaz(proje, arac, ozet, dosyalar=None, kaynak=None, gizlilik=None):
    """<proje>/.tenetbrain/makbuz/YYYYAAGG-SSDDSS-<arac>.md, en cok 600 karakter. Donus: yol.
    kaynak='dis': ozet dis kaynakli (web, belge, arac ciktisi); okunurken dis veri diye sarilir (E10).
    gizlilik: ozel | disari-yok | hassas (F6)."""
    if kaynak not in (None, "", "ic", "dis"):
        raise Red("gecersiz kaynak: %s (ic|dis)" % kaynak, 2)
    giz = gizlilik_etiketi(gizlilik) if gizlilik else ""
    if not arac or not ARAC_DESENI.match(arac):
        raise Red("gecersiz arac adi: %s" % arac, 2)
    ozet = maskele(T.temizle(ozet))
    dosyalar = [maskele(T.temizle(d)) for d in (dosyalar or []) if d and d.strip()]
    if not ozet:
        raise Red("bos ozet", 2)
    iz = belge_hukuk_izi(ozet + "\n" + "\n".join(dosyalar))
    _, neden = cikis_suz_neden(ozet + "\n" + "\n".join(dosyalar), {"hedef": "dosya"})  # F6 tek kapi
    if iz or neden == "hukuk":
        raise Red("reddedildi: hukuk izi ya da hukuk icerigi makbuza girmez (%s)" % (iz or "icerik"), 3)
    an = T.simdi()
    bas = "arac: %s\nzaman: %s\n" % (arac, an.isoformat(timespec="seconds"))
    if kaynak == "dis":
        bas += "kaynak: dis\n"
    if giz:
        bas += "gizlilik: %s\n" % giz
    if dosyalar:
        bas += "dosyalar: %s\n" % ", ".join(dosyalar)[:200]
    bas += "ozet: "
    kalan = TAVAN_MAKBUZ - len(bas) - 1
    if len(ozet) > kalan:
        ozet = ozet[: kalan - 1] + "…"
    metin = bas + ozet + "\n"
    d = makbuz_dizini(proje)
    os.makedirs(d, exist_ok=True)
    ad = "%s-%s" % (an.strftime("%Y%m%d-%H%M%S"), arac)
    n = 1
    while True:  # O_EXCL: ayni saniyede ayni aractan iki makbuz birbirini ezmez
        yol = os.path.join(d, ad + (".md" if n == 1 else "-%d.md" % n))
        try:
            fd = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            break
        except FileExistsError:
            n += 1
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(metin)
    return yol


def makbuz_buda(proje, tut=MAKBUZ_TUT):
    """En yeni `tut` makbuz disindakileri Cop'e atar (kanca cagirmaz). Donus: atilan sayisi."""
    d = makbuz_dizini(proje)
    try:
        adlar = [a for a in os.listdir(d) if a.endswith(".md") and not a.startswith(".")]
    except OSError:
        return 0
    if len(adlar) <= tut:
        return 0

    def anahtar(a):
        try:
            return (os.path.getmtime(os.path.join(d, a)), a)
        except OSError:
            return (0, a)
    atilan = 0
    for a in sorted(adlar, key=anahtar)[: len(adlar) - tut]:
        if T.cope_at(os.path.join(d, a)):
            atilan += 1
    return atilan


def makbuz_meta(metin):
    """Makbuz basligi (ozet: satirina kadar 'anahtar: deger'). Donus: sozluk (kucuk harf)."""
    meta = {}
    for satir in (metin or "").splitlines():
        if satir.startswith("ozet:") or ":" not in satir:
            break
        a, b = satir.split(":", 1)
        meta[a.strip().lower()] = b.strip()
    return meta


def makbuz_suz(metin, arac):
    """Makbuzu cagiran araca gore suzer (gizlilik, hukuk, sir; kaynak: dis ise sarar). '' = verilmez."""
    meta = makbuz_meta(metin)
    return cikis_suz(metin, {"arac": arac, "meta": meta, "dis": meta.get("kaynak") == "dis"})


def makbuz_son(proje):
    """Donus: (yol, metin) ya da (None, None)."""
    d = makbuz_dizini(proje)
    try:
        adlar = [a for a in os.listdir(d) if a.endswith(".md") and not a.startswith(".")]
    except OSError:
        return None, None
    if not adlar:
        return None, None

    def anahtar(a):
        try:
            return (os.path.getmtime(os.path.join(d, a)), a)
        except OSError:
            return (0, a)
    yol = os.path.join(d, max(adlar, key=anahtar))
    return yol, T.oku(yol)


# ---------------------------------------------------------------- Claude kayitlari
GURULTU_ON = re.compile(r"^\s*(?:<command-|<local-command|Caveat:|\[Request interrupted)")


def claude_projeler_dizini():
    return os.environ.get("TENETBRAIN_CLAUDE_PROJELER") or os.path.expanduser("~/.claude/projects")


def claude_kodla(yol):
    return re.sub(r"[^A-Za-z0-9]", "-", yol)


def _claude_metin(icerik, rol):
    """Kullanici/asistan iceriginden duz metin; arac sonucu ve arac cagrisi atlanir."""
    if isinstance(icerik, str):
        return icerik
    if isinstance(icerik, list):
        return "\n".join(b.get("text", "") for b in icerik
                         if isinstance(b, dict) and b.get("type") == "text")
    return ""


def claude_arac_izi(d):
    """Kayit satirindaki tool_use adi ve girdisinde hukuk izi (Yargi araci, hukuk yolu) var mi."""
    m = d.get("message") if isinstance(d, dict) else None
    ic = m.get("content") if isinstance(m, dict) else None
    if not isinstance(ic, list):
        return False
    for b in ic:
        if isinstance(b, dict) and b.get("type") == "tool_use":
            try:
                girdi = json.dumps(b.get("input"), ensure_ascii=False)
            except (TypeError, ValueError):
                girdi = str(b.get("input"))
            if hukuk_mu(str(b.get("name") or "")) or hukuk_icerik_mu(girdi):  # F6 O2: girdi icerik dahil
                return True
    return False


def claude_satir_coz(d):
    """Tek kayit satiri -> (rol, metin, zaman) ya da None (yan zincir, meta, arac ciktisi)."""
    if not isinstance(d, dict) or d.get("isSidechain") or d.get("isMeta") or d.get("isApiErrorMessage"):
        return None  # API hata satiri ("Not logged in", limit) asistan yaniti degildir
    t = d.get("type")
    if t not in ("user", "assistant"):
        return None
    from dreaming_on_ozet import GURULTU  # system-reminder vb. makine eki atilir (hukuk sinamasindan once)
    m = d.get("message") or {}
    metin = GURULTU.sub(" ", _claude_metin(m.get("content"), t))
    if not metin.strip() or GURULTU_ON.match(metin):
        return None
    return t, metin, d.get("timestamp")


def claude_oturum_coz(yol):
    """Claude oturumu -> ozet sozlugu {arac, id, yol, cwd, son, mesajlar[(zt, rol, metin)]}
    ya da 'hukuk' ya da None."""
    from dreaming_on_ozet import zaman
    o = {"arac": "claude", "id": os.path.splitext(os.path.basename(yol))[0], "yol": yol,
         "cwd": None, "son": None, "mesajlar": []}
    giris_yok = False
    try:
        fh = open(yol, encoding="utf-8", errors="replace")
    except OSError:
        return None
    with fh:
        for satir in fh:
            try:
                d = json.loads(satir)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if d.get("cwd") and not o["cwd"]:
                o["cwd"] = str(d.get("cwd"))
                if hukuk_mu(o["cwd"]):
                    return "hukuk"
            if not d.get("isSidechain") and claude_arac_izi(d):
                return "hukuk"  # Yargi araci ya da hukuk yolu kullanilmis oturum
            if d.get("isApiErrorMessage") and d.get("error") == "authentication_failed":
                giris_yok = True
            c = claude_satir_coz(d)
            if not c:
                continue
            rol, metin, ts = c
            if hukuk_icerik_mu(metin):
                return "hukuk"  # supheli metin: oturum devrale girmez
            zt = zaman(ts)
            o["mesajlar"].append((zt, "kullanici" if rol == "user" else "asistan", metin))
            if zt and (o["son"] is None or zt > o["son"]):
                o["son"] = zt
    if giris_yok and not any(r == "asistan" for _, r, _m in o["mesajlar"]):
        return None  # canli deneme 09.12: girissiz `claude -p` hic baslamamis oturumdur
    return o if o["mesajlar"] else None


def kuyruk_oku(yol, bayt=262144):
    """Dosyanin son `bayt` kadarindaki tam JSON satirlari, sondan basa."""
    try:
        with open(yol, "rb") as f:
            f.seek(0, 2)
            boy = f.tell()
            f.seek(max(0, boy - bayt))
            veri = f.read()
    except OSError:
        return []
    satirlar = veri.decode("utf-8", "replace").splitlines()
    if boy > bayt and satirlar:
        satirlar = satirlar[1:]  # yarim ilk satir
    sonuc = []
    for s in reversed(satirlar):
        try:
            d = json.loads(s)
        except ValueError:
            continue
        if isinstance(d, dict):
            sonuc.append(d)
    return sonuc


# ---------------------------------------------------------------- devral
def _altinda(cwd, proje):
    if not cwd:
        return False
    c = os.path.realpath(cwd)
    return c == proje or c.startswith(proje.rstrip("/") + "/")


def _haric_mi(haric, kimlik, yol):
    if isinstance(haric, (list, tuple)):
        return any(_haric_mi(h, kimlik, yol) for h in haric)
    return bool(haric) and (haric == kimlik or haric in os.path.basename(yol))


def claude_aday(proje, haric):
    kok = claude_projeler_dizini()
    kod = claude_kodla(proje)
    dosyalar = []
    try:
        dizinler = [a for a in os.listdir(kok) if a == kod or a.startswith(kod + "-")]
        tam = os.path.join(kok, kod)
    except OSError:
        return None
    for a in dizinler:
        d = os.path.join(kok, a)
        try:
            for f in os.listdir(d):
                if f.endswith(".jsonl"):
                    y = os.path.join(d, f)
                    dosyalar.append((os.path.getmtime(y), y))
        except OSError:
            continue
    for _, y in sorted(dosyalar, reverse=True):
        if _haric_mi(haric, os.path.splitext(os.path.basename(y))[0], y):
            continue
        o = claude_oturum_coz(y)
        if o in (None, "hukuk"):
            continue
        if o["cwd"] and not _altinda(o["cwd"], proje):
            continue  # ayni onekli kardes klasor
        if not o["cwd"] and os.path.dirname(y) != tam:
            continue  # cwd yoksa yalniz projenin kendi klasoru (onek kardesi olabilir)
        return o
    return None


def _dreaming_ozeti(o, arac):
    msj = [(m.get("zt"), "kullanici", m.get("metin") or "") for m in o.get("mesajlar", [])]
    msj += [(m.get("zt"), "asistan", m.get("metin") or "") for m in o.get("yanitlar", [])]
    return {"arac": arac, "id": o.get("id"), "yol": o.get("yol"), "cwd": o.get("proje"),
            "son": o.get("son"), "mesajlar": msj}


def _cok_eski():
    return datetime.datetime.fromtimestamp(0).astimezone()


def codex_aday(proje, haric):
    import dreaming_on_ozet as D
    adaylar = []
    for kok, _, dosyalar in os.walk(D.CODEX_OTURUM):
        for f in dosyalar:
            if not f.endswith(".jsonl"):
                continue
            y = os.path.join(kok, f)
            try:
                with open(y, encoding="utf-8", errors="replace") as fh:
                    ilk = json.loads(fh.readline() or "{}")
            except (OSError, ValueError):
                continue
            p = ilk.get("payload") if isinstance(ilk, dict) else None
            cwd = p.get("cwd") if isinstance(p, dict) else None
            if not _altinda(cwd, proje) or _haric_mi(haric, str(p.get("id") or ""), y):
                continue
            try:
                adaylar.append((os.path.getmtime(y), y))
            except OSError:
                continue
    for _, y in sorted(adaylar, reverse=True):
        o, iz, _ = D.codex_coz(y, _cok_eski(), T.simdi(), {})
        if o is None or iz == "hukuk":
            continue
        return _dreaming_ozeti(o, "codex")
    return None


AGY_YOL_ANAHTARLARI = ("Path", "TargetFile", "AbsolutePath", "Cwd", "DirectoryPath", "SearchPath")


AGY_OKUMA_ARACLARI = ("read_file", "view_file", "list_dir", "list_directory", "grep_search", "find_by_name",
                      "search_files", "codebase_search", "read_url_content", "view_code_item")


def _agy_cagrilari(d):
    """PLANNER_RESPONSE satirinin arac cagrilari [(ad, args)]; liste ya da metin biciminde gelebilir
    (F7 Codex P2: metin bicimi dreaming'in _agy_araclar'iyla cozulur)."""
    import dreaming_on_ozet as D
    cagrilar, _ = D._agy_araclar(d.get("tool_calls"))
    return cagrilar


def _agy_yol_izi(yol, proje):
    """agy transkriptindeki arac cagrilarindan biri proje altindaki mutlak bir yola dokunduysa True."""
    for d in kuyruk_oku(yol, 4194304):
        for _, args in _agy_cagrilari(d):
            if not isinstance(args, dict):
                continue
            for a in AGY_YOL_ANAHTARLARI:
                v = args.get(a)
                if isinstance(v, str) and v.startswith("/") and _altinda(v, proje):
                    return True
    return False


def _agy_arac_satirlari(yol, proje):
    """agy'nin yaptigi is (yazma, komut) devral ozetine girsin: PLANNER_RESPONSE basina tek satir.
    Okuma araclari atlanir; proje altindaki yol goreli yazilir."""
    from dreaming_on_ozet import zaman
    sonuc = []
    for d in reversed(kuyruk_oku(yol, 4194304)):
        if d.get("type") != "PLANNER_RESPONSE":
            continue
        parcalar = []
        for ad, args in _agy_cagrilari(d):
            if ad in AGY_OKUMA_ARACLARI:
                continue
            ayrinti = ""
            if isinstance(args, dict):
                for a in AGY_YOL_ANAHTARLARI[:3] + ("CommandLine",):
                    v = args.get(a)
                    if isinstance(v, str) and v.strip():
                        if v.startswith("/") and _altinda(v, proje):
                            v = os.path.relpath(os.path.realpath(v), proje)
                        ayrinti = _kisa(v, 80)
                        break
            parcalar.append((ad + " " + ayrinti).strip())
        if parcalar:
            sonuc.append((zaman(d.get("created_at")), "asistan", "araclar: " + "; ".join(parcalar)))
    return sonuc


def agy_aday(proje, haric):
    import dreaming_on_ozet as D
    klasorler = D.agy_calisma_klasorleri()
    adaylar = []
    for kimlik, y in D.agy_dosyalari(_cok_eski()):
        if _haric_mi(haric, kimlik, y):
            continue
        if not klasorler.get(kimlik):
            # canli deneme 09.12: basliksiz `agy -p` history.jsonl'e calisma klasoru yazmaz;
            # klasor arac cagrilarinin mutlak yollarindan cikarilir (yalniz gecmis kaydi yoksa)
            if _agy_yol_izi(y, proje):
                klasorler[kimlik] = proje
        if not _altinda(klasorler.get(kimlik), proje):
            continue
        try:
            adaylar.append((os.path.getmtime(y), kimlik, y))
        except OSError:
            continue
    for _, kimlik, y in sorted(adaylar, reverse=True):
        o, iz, _ = D.agy_coz(kimlik, y, _cok_eski(), T.simdi(), {}, klasorler)
        if o is None or iz == "hukuk":
            continue
        oz = _dreaming_ozeti(o, "agy")
        oz["mesajlar"] += _agy_arac_satirlari(y, proje)
        return oz
    return None


def git_ozeti(proje):
    satirlar = []
    for baslik, arg in (("git status --short", ["status", "--short"]), ("git diff --stat", ["diff", "--stat"])):
        try:
            # core.quotepath=off: Turkce adlar oktal kacisla hukuk desenini atlatmasin (F6 denetim 6)
            p = subprocess.run(["git", "-C", proje, "-c", "core.quotepath=off"] + arg, capture_output=True,
                               text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            continue
        if p.returncode != 0:
            continue
        cikti = [s for s in p.stdout.splitlines() if s.strip() and not hukuk_icerik_mu(s)]  # F6 k2
        satirlar.append("%s (son %d satir):" % (baslik, GIT_SATIR))
        satirlar.extend(maskele(s) for s in (cikti[-GIT_SATIR:] or ["(temiz)"]))
    return satirlar


def _kisa(metin, n):
    from dreaming_on_ozet import kirp
    return kirp(metin, n)


def tenetbrain_projesi_mi(proje):
    """F6 O2: devral yalniz projeler.tsv'deki projelerde (ya da altlarinda) calisir;
    liste bossa yalniz .tenetbrain/ klasoru olan projede."""
    y = T.yollar()
    kayitli = []
    for satir in T.projeler_oku(y):
        try:
            kayitli.append(os.path.realpath(os.path.expanduser(satir[1])))
        except Exception:
            continue
    kayitli = [k for k in kayitli if k]
    if kayitli:
        return any(_altinda(proje, k) for k in kayitli)
    return os.path.isdir(tenetbrain_dizini(proje))


def devral_metni(proje, haric=None, arac=None):
    """Devir metni (en cok 2.500 karakter). Hukuk yolunda ve TenetBrain projesi olmayan klasorde ''.
    arac: cagiran arac (claude | codex | agy | gemini); disari-yok notlar yalniz Claude'a verilir."""
    if hukuk_mu(proje):
        return ""
    proje = os.path.realpath(proje)
    if hukuk_mu(proje) or not tenetbrain_projesi_mi(proje):
        return ""
    arac = arac or os.environ.get("TENETBRAIN_ARAC") or "bilinmiyor"
    # canli deneme 09.12: Codex icinden cagrilan devral kendi acik oturumunu "son oturum" secmesin
    haric = [h for h in (haric, os.environ.get("CODEX_THREAD_ID")) if h] or None
    try:
        makbuz_buda(proje)  # F6 k1: Stop kancasinin biriktirdigi makbuzlar devralda da budanir
    except Exception:
        pass
    parcalar = ["# TenetBrain devral: %s (%s)" % (proje, T.zaman_iso())]
    rev, meta, govde, _ = durum_oku(proje)
    g = cikis_suz(govde.strip(), {"arac": arac, "meta": meta})
    if g:
        parcalar.append("## DURUM.md (revizyon %d, %s)" % (rev, meta.get("guncelleyen", "?")))
        parcalar.append(g if len(g) <= 700 else g[:699] + "…")
    elif govde.strip():
        parcalar.append("## DURUM.md bu araca verilmez (revizyon %d)" % rev)
    else:
        parcalar.append("## DURUM.md yok (revizyon %d)" % rev)
    _, makbuz = makbuz_son(proje)
    if makbuz:
        mm = makbuz_meta(makbuz)
        # Codex F6 P1: once makbuzun tamami suzulur (400. karakterden sonraki gizli isareti kaybolmasin), sonra kirpilir
        m = cikis_suz(makbuz.strip(), {"arac": arac, "meta": mm})
        if m:
            if len(m) > 400:
                m = m[:399] + "…"
            if mm.get("kaynak") == "dis":
                m = dis_veri_sar(m)
            parcalar.append("## Son makbuz")
            parcalar.append(m)
    adaylar = []
    for ad, fn in (("claude", claude_aday), ("codex", codex_aday), ("agy", agy_aday)):
        try:
            o = fn(proje, haric)
        except Exception as e:  # tek aracin kaydi bozuksa digerleri surer
            T.hata_ekle("devral %s kaydi okunamadi: %s" % (ad, type(e).__name__), arac="tenetbrain",
                        kaynak="devral", kanit=proje)
            o = None
        if o:
            adaylar.append(o)
    if adaylar:
        o = max(adaylar, key=lambda x: x["son"] or _cok_eski())
        zt = o["son"].isoformat(timespec="minutes") if o["son"] else "?"
        parcalar.append("## Son oturum: %s %s (son etkinlik %s)" % (o["arac"], o["id"], zt))
        msj = sorted(o["mesajlar"], key=lambda x: x[0] or _cok_eski())[-MESAJ_SAYISI:]
        oturum_satirlari = []
        for _, rol, metin in msj:
            # Codex F6 P1: tek satira indirmeden once tam mesaj suzulur (on bilgi ve gizli isaret tanınsın)
            k = cikis_suz(metin or "", {"arac": arac})
            k = cikis_suz(_kisa(k, 160), {"arac": arac}) if k else ""
            if k:
                oturum_satirlari.append("- %s: %s" % (rol, k))
        oturum_metni = "\n".join(oturum_satirlari)
    else:
        parcalar.append("## Son oturum bulunamadi (Claude, Codex, agy)")
        oturum_metni = ""
    git = git_ozeti(proje)
    kuyruk = (["## git"] + git) if git else []
    # canli deneme 09.12: Codex DURUM.md'yi kilitsiz elle yazdi; yazma yolu her devralda hatirlatilir
    kuyruk.append("## Yazma: tenetbrain.py durum yaz <proje> --revizyon %d --dosya <yeni.md> --arac %s; "
                  "tenetbrain.py makbuz <proje> --arac %s --ozet \"...\" (elle yazma)" % (rev, arac, arac))
    if oturum_metni:
        # E10: baska oturumdan ice aktarilan metin veridir; tavana sigacak kadar kirpilip sarilir
        sabit = len("\n".join(parcalar + kuyruk)) + 160
        butce = max(0, TAVAN_DEVRAL - sabit)
        if len(oturum_metni) > butce:
            oturum_metni = oturum_metni[: max(0, butce - 1)] + "…"
        if butce > 20:
            parcalar.append(dis_veri_sar(oturum_metni))
    parcalar.extend(kuyruk)
    metin = "\n".join(parcalar)
    if len(metin) > TAVAN_DEVRAL:
        metin = metin[: TAVAN_DEVRAL - 1] + "…"
    # son kapi: kalan sir maskelenir, hukuk izi kalmissa hicbir sey verilmez (kapali hata)
    return cikis_suz(metin, {"arac": "claude", "hukuk": "iz"})
