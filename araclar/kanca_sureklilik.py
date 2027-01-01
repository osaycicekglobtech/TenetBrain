#!/usr/bin/python3
"""TenetBrain sureklilik kancasi (F3; E2, E3, E4). Modelsiz.

Kullanim (kanca tanimindan): /usr/bin/python3 kanca_sureklilik.py claude|codex|agy
Girdi: stdin JSON. Olay adi hook_event_name (Claude, Codex) ya da hookEventName (agy).
  PreCompact (E2), Stop (E3): calisilan klasorde ya da 6 ust klasorunde .tenetbrain/ varsa son kullanici
    isteginden ve git status'tan kisa makbuz taslagi yazar. Stop icin oturum basina 10 dk'da en cok 1.
  UserPromptSubmit (E4): oturum basina mesaj sayaci (yedekler/sayac/oturum/<oturum>.json); 180'de, 200'de
    ve sonra her 20 mesajda, ayrica kayittaki son baglam boyu (girdi + onbellek, cikti haric) tavanin
    %60'ini gecince additionalContext ile devir uyarisi. Tavan tek kaynaktan: tenetbrain_ortak.baglam_tavani
    (kayittaki message.model penceresi; bilinmiyorsa bilgi/ayar.json `tutum.baglam_tavani`; o da yoksa 1M).
  Makbuz taslaginda son istek hukuk icerigi tasiyorsa "(istek gizlendi)" yazilir.
Hicbir kosulda hata ile cikmaz (beklenmeyen hata gunde bir kez hata kuyruguna); hukuk yolunda sessizdir; agy icin cikti her zaman gecerli JSON'dur.
Sinama icin ortam: TENETBRAIN_KOK, TENETBRAIN_EV (HOME degistirilmez).
"""
import json
import os
import sys
import time

UST_ADIM = 6
STOP_ARALIK = 600          # saniye
UYARI_ESIKLERI = (180, 200)
UYARI_ADIM = 20            # 200'den sonra her 20 mesajda bir
ORAN = 0.60


def bos_cikti(arac, olay):
    if arac == "agy":
        return '{"decision": "allow"}' if olay == "Stop" else "{}"
    return ""


def tenetbrain_kok():
    return os.environ.get("TENETBRAIN_KOK") or os.path.expanduser("~/TenetBrain")


def proje_bul(cwd, hukuk_mu):
    if not cwd or hukuk_mu(cwd):
        return None
    ev = os.path.realpath(os.environ.get("TENETBRAIN_EV") or os.path.expanduser("~"))
    d = os.path.realpath(cwd)
    for _ in range(UST_ADIM + 1):
        if hukuk_mu(d):
            return None
        if os.path.isdir(os.path.join(d, ".tenetbrain")):
            return d
        ust = os.path.dirname(d)
        if ust == d or d == ev:
            return None
        d = ust
    return None


# ---------------------------------------------------------------- sayac dosyasi
def sayac_yolu(oturum):
    """yedekler/sayac/oturum/<oturum>.json (F5'in gunluk dosyalari yedekler/sayac/ kokunde).
    Eski yer yedekler/sayac/<oturum>.json varsa bir kez yeni yere tasinir."""
    guvenli = "".join(c for c in str(oturum) if c.isalnum() or c in "-_")[:80] or "bilinmiyor"
    sayac = os.path.join(tenetbrain_kok(), "yedekler", "sayac")
    yeni = os.path.join(sayac, "oturum", guvenli + ".json")
    eski = os.path.join(sayac, guvenli + ".json")
    if not os.path.exists(yeni) and os.path.isfile(eski):
        try:
            os.makedirs(os.path.dirname(yeni), exist_ok=True)
            os.rename(eski, yeni)
        except OSError:
            pass
    return yeni


def sayac_guncelle(oturum, fn):
    """Kilitli oku-degistir-yaz. fn(sozluk) sozlugu degistirir, donusu aynen geri verilir."""
    import fcntl
    yol = sayac_yolu(oturum)
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        try:
            veri = json.loads(f.read() or "{}")
            if not isinstance(veri, dict):
                veri = {}
        except ValueError:
            veri = {}
        donus = fn(veri)
        f.seek(0)
        f.truncate()
        f.write(json.dumps(veri, ensure_ascii=False))
        f.flush()
    return donus


def ayar_oku():
    try:
        with open(os.path.join(tenetbrain_kok(), "bilgi", "ayar.json"), encoding="utf-8") as f:
            v = json.load(f)
            return v if isinstance(v, dict) else {}
    except Exception:
        return {}


# ---------------------------------------------------------------- kayit okuma (sondan)
def son_kullanim_model(S, kayit, arac):
    """Kayittaki son baglam kullanimi (token) ve model adi: (kullanim | None, model | None)."""
    if not kayit:
        return None, None
    for d in S.kuyruk_oku(kayit):
        if arac == "codex":
            p = d.get("payload") if isinstance(d.get("payload"), dict) else {}
            if p.get("type") == "token_count" and isinstance(p.get("info"), dict):
                u = p["info"].get("last_token_usage") or {}
                return int(u.get("input_tokens") or 0) or None, None  # cikti baglam olcusu degil
            continue
        if d.get("type") != "assistant" or d.get("isSidechain"):
            continue
        msj = d.get("message") or {}
        u = msj.get("usage")
        if isinstance(u, dict):
            from tenetbrain_ortak import baglam_kullanimi
            return baglam_kullanimi(u), msj.get("model")
    return None, None


def son_kullanim(S, kayit, arac):
    """Kayittaki son baglam kullanimi (token) ya da None."""
    return son_kullanim_model(S, kayit, arac)[0]


def son_istek(S, kayit, arac):
    """Kayittaki son insan istegi (arac ciktisi ve makine istemi atlanir)."""
    if not kayit:
        return ""
    if arac == "codex":
        import dreaming_on_ozet as D
        for d in S.kuyruk_oku(kayit):
            p = d.get("payload") if isinstance(d.get("payload"), dict) else {}
            if d.get("type") == "response_item" and p.get("type") == "message" and p.get("role") == "user":
                metin = D._codex_icerik(p.get("content"))
                if metin.strip() and not D.CODEX_MAKINE.match(metin):
                    return metin
        return ""
    for bayt in (262144, 4194304):  # uzun ajan turunda son insan istegi geride kalabilir
        for d in S.kuyruk_oku(kayit, bayt):
            c = S.claude_satir_coz(d)
            if c and c[0] == "user":
                return c[1]
    return ""


def git_stat(proje):
    """(en cok 5 dosya, ozet). Izlenmeyen ve commit'e hazirlanmis dosyalar dahil; TenetBrain'in makbuzlari haric."""
    import subprocess
    try:
        p = subprocess.run(["git", "--no-optional-locks", "-C", proje, "status", "--porcelain", "-z",
                            "--", ":(top)", ":(exclude).tenetbrain/makbuz"],
                           capture_output=True, text=True, errors="replace", timeout=3)
    except Exception:
        return [], ""
    if p.returncode != 0:
        return [], ""
    dosyalar, yeni, hazir, acik = [], 0, 0, 0
    parcalar = iter(p.stdout.split("\0"))
    for s in parcalar:
        if len(s) < 4:
            continue
        x, y = s[0], s[1]
        if "R" in (x, y) or "C" in (x, y):
            next(parcalar, None)  # -z: yeniden adlandirmada eski ad ayri parcadir
        dosyalar.append(s[3:])
        if x == "?":
            yeni += 1
            continue
        hazir += x != " "
        acik += y != " "
    if not dosyalar:
        return [], "degisiklik yok"
    return dosyalar[:5], "%d dosya (hazirlanmis %d, hazirlanmamis %d, izlenmeyen %d)" % (
        len(dosyalar), hazir, acik, yeni)


def hata_bildir(arac, olay, hata):
    """Beklenmeyen kanca hatasini hata kuyruguna yazar: yalniz tur, dosya ve satir (ileti ve yol yazilmaz:
    hukuk ve sir sizmaz). Ayni hata gunde bir kez."""
    try:
        yer, tb = "?", hata.__traceback__
        while tb:
            ad = os.path.basename(tb.tb_frame.f_code.co_filename)
            if os.path.dirname(os.path.abspath(tb.tb_frame.f_code.co_filename)) == \
                    os.path.dirname(os.path.abspath(__file__)):
                yer = "%s:%d" % (ad, tb.tb_lineno)  # TenetBrain icindeki en derin satir
            tb = tb.tb_next
        tur = type(hata).__name__
        bilinen = olay if olay in ("Stop", "PreCompact", "UserPromptSubmit") else "olay"
        d = os.path.join(tenetbrain_kok(), "yedekler", "kanca-hata")
        os.makedirs(d, exist_ok=True)
        isaret = "%s-%s-%s" % (time.strftime("%Y%m%d"), tur, yer.replace(":", "-"))
        try:
            os.close(os.open(os.path.join(d, isaret), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644))
        except FileExistsError:
            return
        import tenetbrain
        tenetbrain.hata_ekle("kanca_sureklilik %s: %s (%s)" % (bilinen, tur, yer), arac, "kanca")
    except Exception:
        pass


# ---------------------------------------------------------------- olaylar
def makbuz_taslagi(S, arac, olay, oturum, proje, kayit, istek):
    if olay == "Stop" and oturum:
        simdi = time.time()

        def izin(v):
            if simdi - float(v.get("son_stop_makbuz") or 0) < STOP_ARALIK:
                return False
            v["son_stop_makbuz"] = simdi
            return True
        if not sayac_guncelle(oturum, izin):
            return
    istek = istek or son_istek(S, kayit, arac)
    from tenetbrain_ortak import hukuk_icerik_mu
    if hukuk_icerik_mu(istek):
        istek = "(istek gizlendi)"
    dosyalar, ozet_git = git_stat(proje)
    from dreaming_on_ozet import kirp
    ozet = "%s taslagi. son istek: %s | git: %s" % (olay, kirp(istek, 260) or "(yok)", ozet_git or "(git yok)")
    try:
        S.makbuz_yaz(proje, arac, ozet, dosyalar)
    except S.Red:
        pass  # hukuk izi ya da gecersiz icerik: sessiz
    except PermissionError:
        pass  # hata 16: salt okur kum havuzunda (Codex) makbuz yazilamaz; devral DURUM.md ve git'ten kurar


def mesaj_sayaci(S, arac, oturum, kayit):
    if not oturum:
        return None
    from tenetbrain_ortak import baglam_tavani
    kullanim, model = son_kullanim_model(S, kayit, arac)
    tavan = baglam_tavani(kullanim, ayar_oku(), model)  # F6 k3: pencere kayittaki modelden

    esik = (ayar_oku().get("tutum") or {})
    bosluk, buyuk = float(esik.get("bosluk_sn") or 3600), int(esik.get("uyanma_yazma") or 500000)
    simdi = time.time()

    def say(v):
        n = int(v.get("mesaj") or 0) + 1
        v["mesaj"] = n
        uyarilar = []
        son = float(v.get("son_mesaj_t") or 0)
        v["son_mesaj_t"] = simdi
        if son and simdi - son > bosluk and (kullanim or 0) >= buyuk:  # hata 12: soguk onbellekle uyanma
            uyarilar.append("%d dk bostan sonra %d token'lik sohbet uyandi (onbellek yeniden yazildi); bu istegi "
                            "bitir, sonraki isi ardil sohbette surdur" % ((simdi - son) // 60, kullanim))
        if n in UYARI_ESIKLERI or (n > UYARI_ESIKLERI[-1] and (n - UYARI_ESIKLERI[-1]) % UYARI_ADIM == 0):
            uyarilar.append("oturum %d mesaja ulasti (devir esigi 200)" % n)
        if kullanim is not None:
            v["son_kullanim"] = kullanim
            if kullanim >= ORAN * tavan:
                if not v.get("uyari60"):
                    v["uyari60"] = True
                    uyarilar.append("baglam %%%d dolu (%d / %d token, esik %%60)"
                                    % (round(100.0 * kullanim / tavan), kullanim, tavan))
            else:
                v["uyari60"] = False  # sikistirma sonrasi esik yeniden izlenir
        return uyarilar
    uyarilar = sayac_guncelle(oturum, say)
    if not uyarilar:
        return None
    return ("TenetBrain devir uyarisi: " + "; ".join(uyarilar) + ". Devir yaz: DURUM.md guncelle "
            "(tenetbrain.py durum yaz), makbuz birak, ardilini ac; dolu oturuma yeni is yukleme.")


def main():
    arac = sys.argv[1] if len(sys.argv) > 1 else "claude"
    olay = ""
    try:
        ham = sys.stdin.read()
        veri = json.loads(ham) if ham.strip() else {}
        if not isinstance(veri, dict):
            veri = {}
    except Exception:
        veri = {}
    try:
        olay = str(veri.get("hook_event_name") or veri.get("hookEventName") or
                   (sys.argv[2] if len(sys.argv) > 2 else ""))
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from tenetbrain_ortak import hukuk_mu
        cwd = veri.get("cwd") or ""
        if not cwd:
            wp = veri.get("workspacePaths") or []
            cwd = wp[0] if isinstance(wp, list) and wp else os.getcwd()
        cwd = str(cwd)
        if hukuk_mu(cwd):
            sys.stdout.write(bos_cikti(arac, olay))
            return 0
        oturum = str(veri.get("session_id") or veri.get("conversationId") or "")
        kayit = veri.get("transcript_path") or veri.get("transcriptPath") or ""
        import sureklilik as S
        if olay in ("Stop", "PreCompact"):
            proje = proje_bul(cwd, hukuk_mu)
            if proje:
                makbuz_taslagi(S, arac, olay, oturum, proje, kayit, str(veri.get("lastUserInput") or ""))
        elif olay == "UserPromptSubmit" and arac != "agy":
            uyari = mesaj_sayaci(S, arac, oturum, kayit)
            if uyari:
                from tenetbrain_ortak import cikis_suz
                uyari = cikis_suz(uyari, {"arac": arac, "hukuk": "iz"})  # F6 tek kapi
            if uyari:
                sys.stdout.write(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit", "additionalContext": uyari}}, ensure_ascii=False))
                return 0
    except Exception as e:
        hata_bildir(arac, olay, e)  # kanca yine hatasiz cikar; S.Red buraya dusmez (bilerek sessiz)
    sys.stdout.write(bos_cikti(arac, olay))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BaseException:
        sys.exit(0)
