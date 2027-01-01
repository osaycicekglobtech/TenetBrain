#!/usr/bin/env python3
"""TenetBrain profil ek kapilari (TASARIM 6.1): oyun varlik denetimi, video kontrol listesi, icerik bicim ve kaynak.

Kullanim: profil_denetim.py <oyun|video|icerik> [proje_koku]
Ayarlar manifest.json icinde "profil_ayar": {"oyun": {...}, "video": {...}, "icerik": {...}}.
Cikis: 0 GECTI, 1 KALDI, 2 kullanim ya da ortam hatasi, 3 REDDEDILDI (icerikte hukuk).
Yazilim profili bu betigi cagirmaz; yazilim kapisi kapi.sh ve entegrasyon.sh'dir.
"""
import json
import os
import re
import sys

HUKUK_KOK_VARSAYILAN = "/Volumes/ORNEK-DISK/ORNEK-HUKUK"
CIZGI = re.compile(u"[–—]")
HATA_DESENI = re.compile(r"\b(error|hata|failed|basarisiz)\b", re.I)


def gercek(yol):
    return os.path.realpath(os.path.expanduser(yol))


def hukuk_kok():
    return gercek(os.environ.get("TENETBRAIN_HUKUK_KOK") or HUKUK_KOK_VARSAYILAN)


def hukuk_yolu_mu(yol):
    y, h = gercek(yol), hukuk_kok()
    return y == h or y.startswith(h + os.sep)


def manifest_oku(kok):
    try:
        with open(os.path.join(kok, "manifest.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


class Denetim(object):
    def __init__(self, profil):
        self.profil = profil
        self.n = 0
        self.hatalar = []

    def kontrol(self, ad, tamam, ayrinti=""):
        self.n += 1
        if tamam:
            print("  OK    %s" % ad)
        else:
            print("  HATA  %s%s" % (ad, (": " + ayrinti) if ayrinti else ""))
            self.hatalar.append(ad)

    def bitir(self):
        durum = "GECTI" if not self.hatalar else "KALDI"
        print("PROFIL_KAPI: %s %s (%d kontrol, %d hata)" % (durum, self.profil, self.n, len(self.hatalar)))
        return 0 if not self.hatalar else 1


# ---------------------------------------------------------------- oyun
GORUNTU_IMZA = {
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".gif": [b"GIF87a", b"GIF89a"],
    ".webp": [b"RIFF"],
    ".wav": [b"RIFF"],
    ".ogg": [b"OggS"],
}


def oyun(kok, ayar):
    d = Denetim("oyun")
    klasor = os.path.join(kok, ayar.get("varlik_klasoru", "assets"))
    azami = float(ayar.get("azami_varlik_mb", 50)) * 1024 * 1024
    d.kontrol("varlik klasoru var (%s)" % os.path.relpath(klasor, kok), os.path.isdir(klasor))
    liste = ayar.get("varlik_listesi")
    if liste:
        eksik = []
        try:
            with open(os.path.join(kok, liste), encoding="utf-8") as f:
                gerekenler = [s.strip() for s in f if s.strip() and not s.startswith("#")]
        except OSError:
            gerekenler = None
        d.kontrol("varlik listesi okunur (%s)" % liste, gerekenler is not None)
        for g in gerekenler or []:
            if not os.path.isfile(os.path.join(klasor, g)):
                eksik.append(g)
        d.kontrol("listedeki varliklar mevcut", not eksik, ", ".join(eksik[:10]))
    bos, buyuk, bozuk = [], [], []
    if os.path.isdir(klasor):
        for kokdz, _, dosyalar in os.walk(klasor):
            for ad in dosyalar:
                if ad == ".DS_Store":
                    continue
                p = os.path.join(kokdz, ad)
                g = os.path.relpath(p, klasor)
                boy = os.path.getsize(p)
                if boy == 0:
                    bos.append(g)
                    continue
                if boy > azami:
                    buyuk.append("%s (%.1f MB)" % (g, boy / 1048576.0))
                imzalar = GORUNTU_IMZA.get(os.path.splitext(ad)[1].lower())
                if imzalar:
                    with open(p, "rb") as f:
                        bas = f.read(16)
                    if not any(bas.startswith(i) for i in imzalar):
                        bozuk.append(g)
    d.kontrol("bos (0 bayt) varlik yok", not bos, ", ".join(bos[:10]))
    d.kontrol("boyut tavani asilmiyor (%.0f MB)" % (azami / 1048576.0), not buyuk, ", ".join(buyuk[:10]))
    d.kontrol("bozuk varlik yok (dosya imzasi)", not bozuk, ", ".join(bozuk[:10]))
    return d.bitir()


# ---------------------------------------------------------------- video
def video(kok, ayar):
    d = Denetim("video")
    yol = os.path.join(kok, ayar.get("kontrol_dosyasi", "video-kontrol.json"))
    try:
        with open(yol, encoding="utf-8") as f:
            k = json.load(f)
    except (OSError, ValueError) as e:
        d.kontrol("kontrol listesi okunur (%s)" % os.path.relpath(yol, kok), False, type(e).__name__)
        return d.bitir()
    d.kontrol("kontrol listesi okunur (%s)" % os.path.relpath(yol, kok), True)
    sure = k.get("sure_sn")
    aralik = ayar.get("sure_sn_aralik", [1, 36000])
    d.kontrol("sure %s sn, aralik %s" % (sure, aralik),
              isinstance(sure, (int, float)) and aralik[0] <= sure <= aralik[1])
    hedef = ayar.get("cozunurluk")
    coz = k.get("cozunurluk", "")
    d.kontrol("cozunurluk %s%s" % (coz or "?", (" = " + hedef) if hedef else ""),
              bool(re.match(r"^\d+x\d+$", str(coz))) and (not hedef or coz == hedef))
    ses = k.get("ses_lufs")
    sa = ayar.get("ses_lufs_aralik", [-16, -12])
    d.kontrol("ses %s LUFS, aralik %s" % (ses, sa), isinstance(ses, (int, float)) and sa[0] <= ses <= sa[1])
    alt = k.get("altyazi")
    if ayar.get("altyazi_zorunlu", True) or alt:
        metin = ""
        if alt:
            try:
                with open(os.path.join(kok, alt), encoding="utf-8") as f:
                    metin = f.read()
            except OSError:
                metin = ""
        d.kontrol("altyazi var ve zaman damgali (%s)" % (alt or "yok"), "-->" in metin)
    log = k.get("render_log")
    hatali = None
    if log:
        try:
            with open(os.path.join(kok, log), encoding="utf-8") as f:
                hatali = [s.strip() for s in f if HATA_DESENI.search(s)]
        except OSError:
            hatali = None
    d.kontrol("render hatasiz (%s)" % (log or "log yok"), hatali == [], "; ".join((hatali or [])[:3]))
    return d.bitir()


# ---------------------------------------------------------------- icerik
def hukuk_isaretli(kok, m, dosyalar):
    if hukuk_yolu_mu(kok):
        return "proje hukuk klasoru altinda"
    if os.path.exists(os.path.join(kok, ".hukuk")):
        return ".hukuk isareti var"
    if m.get("hukuk") is True or str(m.get("alan", "")).lower() == "hukuk":
        return "manifest hukuk isaretli"
    for p in dosyalar:
        try:
            with open(p, encoding="utf-8") as f:
                bas = f.read(400)
        except (OSError, UnicodeDecodeError):
            continue
        if bas.startswith("---") and re.search(r"(?m)^hukuk:\s*(evet|true)\s*$", bas):
            return "hukuk isaretli belge: " + os.path.relpath(p, kok)
    return ""


def icerik(kok, ayar, m):
    klasor = os.path.join(kok, ayar.get("klasor", "icerik"))
    uzantilar = tuple(ayar.get("uzantilar", [".md", ".txt"]))
    dosyalar = []
    if os.path.isdir(klasor):
        for kokdz, _, ad_l in os.walk(klasor):
            dosyalar += [os.path.join(kokdz, a) for a in sorted(ad_l) if a.endswith(uzantilar)]
    neden = hukuk_isaretli(kok, m, dosyalar)
    if neden:
        print("PROFIL_KAPI: REDDEDILDI icerik (hukuk TenetBrain disidir: %s)" % neden)
        return 3
    d = Denetim("icerik")
    d.kontrol("icerik klasoru var ve bos degil (%s)" % os.path.relpath(klasor, kok), bool(dosyalar))
    kaynak_zorunlu = ayar.get("kaynak_zorunlu", True)
    for p in dosyalar:
        g = os.path.relpath(p, kok)
        try:
            with open(p, encoding="utf-8") as f:
                metin = f.read()
        except (OSError, UnicodeDecodeError):
            d.kontrol("%s okunur (UTF-8)" % g, False)
            continue
        sorun = []
        if not metin.strip():
            sorun.append("bos")
        if p.endswith(".md") and not re.search(r"(?m)^# \S", metin):
            sorun.append("baslik (# ) yok")
        if CIZGI.search(metin):
            sorun.append("uzun ya da orta cizgi var")
        d.kontrol("%s bicim" % g, not sorun, ", ".join(sorun))
        if kaynak_zorunlu and p.endswith(".md"):
            bolum = re.search(r"(?ms)^##\s*Kaynak(lar)?\s*$(.*?)(?=^#|\Z)", metin)
            dolu = bool(bolum) and bool(re.search(r"(?m)^\s*[-*]\s+\S", bolum.group(2)))
            d.kontrol("%s kaynak bolumu dolu" % g, dolu)
    return d.bitir()


def main(argv):
    if not argv or argv[0] not in ("oyun", "video", "icerik"):
        print("kullanim: profil_denetim.py <oyun|video|icerik> [proje_koku]", file=sys.stderr)
        return 2
    kok = gercek(argv[1] if len(argv) > 1 else os.getcwd())
    if not os.path.isdir(kok):
        print("HATA: klasor yok: " + kok, file=sys.stderr)
        return 2
    m = manifest_oku(kok)
    ayar = (m.get("profil_ayar") or {}).get(argv[0]) or {}
    print("TenetBrain profil kapisi: %s (%s)" % (argv[0], kok))
    if argv[0] == "oyun":
        return oyun(kok, ayar)
    if argv[0] == "video":
        return video(kok, ayar)
    return icerik(kok, ayar, m)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
