#!/usr/bin/python3
# TenetBrain kancalarinin ortak islevleri (alt-ajan-denetim.py, tenetbrain-denetim.py). 09.12.2026.
import glob
import json
import os
import re
import time
import unicodedata

OTURUMLAR = os.environ.get("TENETBRAIN_OTURUMLAR") or os.path.expanduser(
    "~/Library/Application Support/Claude/claude-code-sessions")  # ortam degiskeni yalniz sinama
MODEL_DESENI = re.compile(r"(?<![A-Z])(OPUS|SONNET|HAIKU|FABLE)(?![A-Z])")
_CEVIR = str.maketrans("İıÖöÜüŞşÇçĞğ", "IiOoUuSsCcGg")


def normal(t):
    """NFC'ye getirir, Turkce harfleri ASCII'ye cevirir, buyuk harf yapar."""
    t = unicodedata.normalize("NFC", t or "")
    t = t.translate(_CEVIR)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.upper()


def kelimeler(t):
    return set(re.findall(r"[A-Z0-9]+", normal(t)))


def model_adlari(t):
    return sorted(set(MODEL_DESENI.findall(normal(t))))


def son_oturum_dosyalari(saat=48, sinir=60):
    """Son `saat` icinde degismis oturum dosyalari, yeniden eskiye, en cok `sinir` adet."""
    esik = time.time() - saat * 3600
    adaylar = []
    try:
        for f in glob.iglob(OTURUMLAR + "/*/*/local_*.json"):
            try:
                m = os.stat(f).st_mtime
            except OSError:
                continue
            if m >= esik:
                adaylar.append((m, f))
    except Exception:
        return []
    adaylar.sort(reverse=True)
    return [f for _, f in adaylar[:sinir]]


def oturum_basligi(cli_kimlik):
    """Kanca girdisindeki session_id'ye karsilik gelen masaustu oturumunun basligi; bulunamazsa None."""
    if not cli_kimlik:
        return None
    for f in son_oturum_dosyalari():
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if cli_kimlik in (d.get("cliSessionId"), d.get("lastAssistantCliSessionId")):
            return d.get("title") or ""
    return None


# ---------------------------------------------------------------- hata kuyrugu (TenetBrain F3, 09.12.2026)
_KUYRUK_BASLIK = "zaman\tarac\tkaynak\tbelirti\tkanit_yolu\n"


def _suzgec():
    """~/TenetBrain/araclar/tenetbrain_ortak.py (cikis_suz_neden; eski: hukuk_mu, maskele); yuklenemezse None."""
    import importlib.util
    for kok in (os.environ.get("TENETBRAIN_KOK"), os.path.expanduser("~/TenetBrain")):
        yol = os.path.join(kok, "araclar", "tenetbrain_ortak.py") if kok else ""
        if not yol or not os.path.isfile(yol):
            continue
        try:
            spec = importlib.util.spec_from_file_location("tenetbrain_suzgec", yol)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        except Exception:
            continue
    return None


def kuyruga_yaz(kanca, neden):
    """Kanca reddini TenetBrain hata kuyruguna bir satir olarak ekler (arac=claude, kaynak=kanca).
    Alt surec acmaz; kilitli ekler (en cok ~0.3 sn bekler); hicbir kosulda hata vermez."""
    try:
        import datetime
        import fcntl
        s = _suzgec()
        neden = re.sub(r"\s+", " ", str(neden or "")).strip()
        if s is None:
            belirti = "%s: ret (suzgec yuklenemedi)" % kanca
        elif hasattr(s, "cikis_suz_neden"):  # F6 tek kapi: sir + hukuk izi ve icerigi
            temiz, sebep = s.cikis_suz_neden(neden, {"hedef": "dosya"})
            if sebep == "hukuk":
                belirti = "%s: hukuk izli ret" % kanca
            else:
                belirti = "%s: %s" % (kanca, (temiz or "ret")[:120])
        elif s.hukuk_mu(neden):
            belirti = "%s: hukuk izli ret" % kanca
        else:
            belirti = "%s: %s" % (kanca, s.maskele(neden)[:120])
        belirti = belirti.replace("\t", " ")
        zaman = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        satir = "\t".join([zaman, "claude", "kanca", belirti, ""]) + "\n"
        kok = os.environ.get("TENETBRAIN_KOK") or os.path.expanduser("~/TenetBrain")
        yol = os.environ.get("TENETBRAIN_KUYRUK") or os.path.join(kok, "acik-kaynak", "hata-kuyrugu.tsv")
        d = os.path.dirname(yol)
        if not os.path.isdir(d):
            return False
        fd = os.open(yol, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            son = time.time() + 0.3
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.time() > son:
                        return False
                    time.sleep(0.01)
            if os.fstat(fd).st_size == 0:
                os.write(fd, _KUYRUK_BASLIK.encode("utf-8"))
            os.write(fd, satir.encode("utf-8"))
        finally:
            os.close(fd)
        return True
    except Exception:
        return False
