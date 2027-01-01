#!/usr/bin/python3
"""F3 sureklilik sinamalari: tenetbrain.py durum/makbuz/devral/hata, kanca_sureklilik.py, kanca redleri.
Calistir: /usr/bin/python3 ~/TenetBrain/testler/sureklilik/test_sureklilik.py
Her sinama gecici klasorde koşar; TENETBRAIN_KOK, TENETBRAIN_CLAUDE_PROJELER, TENETBRAIN_CODEX_OTURUM, TENETBRAIN_AGY_BEYIN,
TENETBRAIN_AGY_GECMIS, TENETBRAIN_EV, TENETBRAIN_KUYRUK gecici yerlere yonlendirilir (HOME degismez, canli dosyaya dokunulmaz).
Cikti: her dusen sinama icin 'DUSTU <ad>: <neden>', son satir 'SONUC gecen / toplam'."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone

DEPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TENETBRAIN_PY = os.path.join(DEPO, "araclar", "tenetbrain.py")
KANCA = os.path.join(DEPO, "araclar", "kanca_sureklilik.py")
HOOKS = os.path.join(DEPO, "kancalar")
ANAHTAR = "sk-ant-" + "a1b2c3d4e5f6g7h8i9j0k1l2"
HUKUK_YOL = "/Volumes/ORNEK-DISK/ORNEK-HUKUK/dosya/x.udf"

GECICI = tempfile.mkdtemp(prefix="tenetbrain-f3-")
SONUC = []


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


def jsonl(yol, satirlar):
    yaz(yol, "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in satirlar))


def ts(dk):
    return (datetime.now(timezone.utc) - timedelta(minutes=dk)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class Ortam(object):
    def __init__(self, ad):
        self.d = os.path.join(GECICI, ad)
        self.kok = os.path.join(self.d, "TenetBrain")
        self.claude = os.path.join(self.d, "claude-projeler")
        self.codex = os.path.join(self.d, "codex-oturum")
        self.beyin = os.path.join(self.d, "agy", "brain")
        self.gecmis = os.path.join(self.d, "agy", "history.jsonl")
        self.proje = os.path.join(self.d, "proje")
        for k in (self.kok, self.claude, self.codex, self.beyin, self.proje,
                  os.path.join(self.kok, "acik-kaynak")):
            os.makedirs(k)
        self.proje = os.path.realpath(self.proje)

    def env(self, ek=None):
        e = dict(os.environ, TENETBRAIN_KOK=self.kok, TENETBRAIN_CLAUDE_PROJELER=self.claude,
                 TENETBRAIN_CODEX_OTURUM=self.codex, TENETBRAIN_AGY_BEYIN=self.beyin, TENETBRAIN_AGY_GECMIS=self.gecmis,
                 TENETBRAIN_EV=self.d, TENETBRAIN_KUYRUK=os.path.join(self.kok, "acik-kaynak", "hata-kuyrugu.tsv"))
        e.pop("TENETBRAIN_ARAC", None)
        e.update(ek or {})
        return e

    def kos(self, *args, **kw):
        if args[:1] == ("devral",) and len(args) > 1 and args[1] == self.proje:
            # F6 O2: devral yalniz TenetBrain projesinde (projeler.tsv bos: .tenetbrain/ sart)
            os.makedirs(os.path.join(self.proje, ".tenetbrain"), exist_ok=True)
        p = subprocess.run(["/usr/bin/python3", TENETBRAIN_PY] + list(args), capture_output=True, text=True,
                           env=self.env(kw.get("env")))
        return p.returncode, p.stdout + p.stderr

    def kanca(self, veri, arac="claude", env=None):
        bas = time.time()
        p = subprocess.run(["/usr/bin/python3", KANCA, arac], input=json.dumps(veri), capture_output=True,
                           text=True, env=self.env(env))
        return p.returncode, p.stdout, time.time() - bas

    def git(self):
        for a in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
            subprocess.run(["git", "-C", self.proje] + a, capture_output=True)
        yaz(os.path.join(self.proje, "a.txt"), "bir\n")
        subprocess.run(["git", "-C", self.proje, "add", "a.txt"], capture_output=True)
        subprocess.run(["git", "-C", self.proje, "commit", "-qm", "ilk"], capture_output=True)
        yaz(os.path.join(self.proje, "a.txt"), "bir\niki\n")

    def kuyruk(self):
        m = oku(os.path.join(self.kok, "acik-kaynak", "hata-kuyrugu.tsv")) or ""
        return [s for s in m.splitlines() if s.strip() and not s.startswith("zaman\t")]

    def makbuzlar(self):
        d = os.path.join(self.proje, ".tenetbrain", "makbuz")
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    def claude_oturum(self, kimlik, satirlar, cwd=None):
        kod = re.sub(r"[^A-Za-z0-9]", "-", cwd or self.proje)
        yol = os.path.join(self.claude, kod, kimlik + ".jsonl")
        jsonl(yol, satirlar)
        return yol


def cl_k(metin, dk, cwd="/x", **ek):
    d = {"type": "user", "timestamp": ts(dk), "cwd": cwd, "message": {"role": "user", "content": metin}}
    d.update(ek)
    return d


def cl_a(metin, dk, usage=None, model=None):
    m = {"role": "assistant", "content": [{"type": "text", "text": metin}]}
    if usage:
        m["usage"] = usage
    if model:
        m["model"] = model
    return {"type": "assistant", "timestamp": ts(dk), "message": m}


def cl_arac_sonucu(metin, dk):
    return {"type": "user", "timestamp": ts(dk),
            "message": {"role": "user", "content": [{"type": "tool_result", "content": metin}]}}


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


# ------------------------------------------------------------------ durum (E13)
@sinama
def durum_revizyon_ve_cakisma(o):
    f = os.path.join(o.d, "yeni.md")
    yaz(f, "son is: F3\nsiradaki: devral\n")
    k, c = o.kos("durum", "oku", o.proje, "--revizyon")
    esit((k, c.strip()), (0, "0"), "bos durum revizyonu")
    k, c = o.kos("durum", "yaz", o.proje, "--revizyon", "0", "--dosya", f, "--arac", "codex")
    esit(k, 0, "ilk yazim: " + c)
    metin = oku(os.path.join(o.proje, ".tenetbrain", "DURUM.md"))
    assert metin.startswith("---\nrevizyon: 1\nguncelleyen: codex\nzaman: "), "on bilgi: " + metin[:80]
    assert "son is: F3" in metin, "govde yok"
    k, c = o.kos("durum", "yaz", o.proje, "--revizyon", "0", "--dosya", f, "--arac", "agy")
    esit(k, 2, "eski revizyonla yazim reddedilmeli")
    assert "revizyon: 1" in c and "cakisma" in c, "guncel revizyon yazilmadi: " + c
    assert "guncelleyen: codex" in oku(os.path.join(o.proje, ".tenetbrain", "DURUM.md")), "reddedilen yazim ezdi"
    k, c = o.kos("durum", "yaz", o.proje, "--revizyon", "1", "--dosya", f, "--arac", "claude")
    esit(k, 0, "dogru revizyonla yazim")
    k, c = o.kos("durum", "oku", o.proje, "--revizyon")
    esit(c.strip(), "2", "revizyon artmadi")
    k, c = o.kos("durum", "oku", o.proje)
    assert "guncelleyen: claude" in c, "oku ciktisi"


@sinama
def durum_tavan_maske_hukuk(o):
    f = os.path.join(o.d, "yeni.md")
    yaz(f, "x" * 3001)
    k, c = o.kos("durum", "yaz", o.proje, "--revizyon", "0", "--dosya", f, "--arac", "claude")
    esit(k, 3, "3.000 tavani")
    assert not os.path.exists(os.path.join(o.proje, ".tenetbrain", "DURUM.md")), "tavan asan yazildi"
    yaz(f, "x" * 2999)
    k, c = o.kos("durum", "yaz", o.proje, "--revizyon", "0", "--dosya", f, "--arac", "claude")
    esit(k, 0, "tavan alti: " + c)
    yaz(f, "anahtar %s ve password=hunter2xyz\n" % ANAHTAR)
    k, c = o.kos("durum", "yaz", o.proje, "--revizyon", "1", "--dosya", f, "--arac", "claude")
    esit(k, 0, "maskeli yazim")
    m = oku(os.path.join(o.proje, ".tenetbrain", "DURUM.md"))
    assert ANAHTAR not in m and "hunter2xyz" not in m and "***" in m, "maskelenmedi"
    yaz(f, "dosya " + HUKUK_YOL)
    k, c = o.kos("durum", "yaz", o.proje, "--revizyon", "2", "--dosya", f, "--arac", "claude")
    esit(k, 3, "hukuk izli govde")
    hp = os.path.join(o.d, "ORNEK-HUKUK", "p")
    os.makedirs(hp)
    yaz(f, "temiz")
    k, c = o.kos("durum", "yaz", hp, "--revizyon", "0", "--dosya", f, "--arac", "claude")
    esit(k, 3, "hukuk projesi")
    assert not os.path.exists(os.path.join(hp, ".tenetbrain")), "hukuk projesinde .tenetbrain acildi"


@sinama
def durum_kilit(o):
    f = os.path.join(o.d, "yeni.md")
    yaz(f, "a")
    k = os.path.join(o.proje, ".tenetbrain", ".durum.kilit")
    os.makedirs(os.path.join(o.proje, ".tenetbrain", ".kilit"))  # eski surumun dizini engel olmamali
    tut = subprocess.Popen(["/usr/bin/python3", "-c",
                            "import fcntl,os,sys; fd=os.open(%r, os.O_RDWR|os.O_CREAT); "
                            "fcntl.flock(fd, fcntl.LOCK_EX); print('tamam', flush=True); sys.stdin.read()" % k],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    tut.stdout.readline()
    kod, c = o.kos("durum", "yaz", o.proje, "--revizyon", "0", "--dosya", f, "--arac", "claude")
    esit(kod, 4, "kilit tutulurken yazildi")
    tut.kill()  # sahibi olunce kilit kendiliginden biter (bayat kilit yok)
    tut.wait()
    kod, c = o.kos("durum", "yaz", o.proje, "--revizyon", "0", "--dosya", f, "--arac", "claude")
    esit(kod, 0, "olen sahibin kilidi birakilmadi: " + c)
    # es zamanli 6 yazim: tam biri kazanir
    ps = [subprocess.Popen(["/usr/bin/python3", TENETBRAIN_PY, "durum", "yaz", o.proje, "--revizyon", "1", "--dosya",
                            f, "--arac", "codex"], env=o.env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
          for _ in range(6)]
    kodlar = sorted(p.wait() for p in ps)
    esit(kodlar, [0, 2, 2, 2, 2, 2], "es zamanli yazim")


# ------------------------------------------------------------------ makbuz
@sinama
def makbuz_bicim_maske(o):
    k, c = o.kos("makbuz", o.proje, "--arac", "codex", "--ozet", "testler yarim " + ANAHTAR,
                 "--dosyalar", "a.py,b.py")
    esit(k, 0, "makbuz: " + c)
    adlar = o.makbuzlar()
    esit(len(adlar), 1, "makbuz sayisi")
    assert re.match(r"^\d{8}-\d{6}-codex\.md$", adlar[0]), "ad bicimi: " + adlar[0]
    m = oku(os.path.join(o.proje, ".tenetbrain", "makbuz", adlar[0]))
    assert m.startswith("arac: codex\nzaman: ") and "dosyalar: a.py, b.py" in m, "icerik: " + m
    assert ANAHTAR not in m and "***" in m, "maskelenmedi"
    k, c = o.kos("makbuz", o.proje, "--arac", "claude", "--ozet", "u" * 2000)
    m2 = [a for a in o.makbuzlar() if "claude" in a]
    assert k == 0 and m2, "uzun makbuz yazilmadi"
    assert len(oku(os.path.join(o.proje, ".tenetbrain", "makbuz", m2[0]))) <= 600, "600 tavani"
    k, c = o.kos("makbuz", "son", o.proje)
    assert k == 0 and "arac: claude" in c, "makbuz son: " + c[:80]
    k, c = o.kos("makbuz", o.proje, "--arac", "claude", "--ozet", "bak " + HUKUK_YOL)
    esit(k, 3, "hukuk izli makbuz")
    k, c = o.kos("makbuz", o.proje, "--arac", "Kotu Ad", "--ozet", "x")
    esit(k, 2, "gecersiz arac adi")
    k, c = o.kos("makbuz", o.proje, "--arac", "claude", "--ozet", "muvekkil icin 2026/123 esas itiraz")
    esit(k, 3, "hukuk icerikli makbuz")
    esit(len(o.makbuzlar()), 2, "reddedilen makbuz yazildi")


@sinama
def makbuz_ayni_saniye_ve_tutma(o):
    kod = ("import sys; sys.path.insert(0, %r); import sureklilik as S; "
           "print('\\n'.join(S.makbuz_yaz(%r, 'codex', 'ozet %%d' %% i) for i in range(5)))"
           % (os.path.join(DEPO, "araclar"), o.proje))
    p = subprocess.run(["/usr/bin/python3", "-c", kod], env=o.env(), capture_output=True, text=True)
    esit(len(set(p.stdout.split())), 5, "ayni saniyede makbuz ezildi: " + p.stderr[-200:])
    esit(len(o.makbuzlar()), 5, "makbuz sayisi")
    d = os.path.join(o.proje, ".tenetbrain", "makbuz")
    for i in range(30):
        yol = os.path.join(d, "20200101-0000%02d-agy.md" % i)
        yaz(yol, "arac: agy\nozet: eski\n")
        os.utime(yol, (1000000 + i, 1000000 + i))
    cop = os.path.join(o.d, "cop")
    os.makedirs(cop)
    sahte = os.path.join(o.d, "cop.sh")
    yaz(sahte, "#!/bin/sh\nmv \"$1\" %s/\n" % cop)
    os.chmod(sahte, 0o755)
    k, c = o.kos("makbuz", o.proje, "--arac", "claude", "--ozet", "yeni", env={"TENETBRAIN_TRASH": sahte})
    esit(k, 0, "makbuz: " + c)
    esit(len(o.makbuzlar()), 30, "tutma siniri 30")
    esit(len(os.listdir(cop)), 6, "Cop'e atilan")
    assert "20200101-000000-agy.md" in os.listdir(cop), "en eski atilmadi"
    assert any("claude" in a for a in o.makbuzlar()), "yeni makbuz budandi"


# ------------------------------------------------------------------ devral
def uc_arac(o, uzun=False):
    ek = (" ayrinti" * 200) if uzun else ""
    o.claude_oturum("cl-eski", [cl_k("claude istegi" + ek, 30, cwd=o.proje), cl_a("claude yaniti", 29),
                                cl_arac_sonucu("CLAUDE_ARAC_CIKTISI", 29)])
    cx = os.path.join(o.codex, "2026", "12", "09", "rollout-cx1.jsonl")
    jsonl(cx, [
        {"timestamp": ts(25), "type": "session_meta", "payload": {"id": "cx1", "cwd": o.proje, "originator": "x"}},
        {"timestamp": ts(20), "type": "response_item", "payload": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "codex istegi " + ANAHTAR}]}},
        {"timestamp": ts(20), "type": "response_item", "payload": {
            "type": "function_call_output", "call_id": "c", "output": "CODEX_ARAC_CIKTISI"}},
        {"timestamp": ts(19), "type": "response_item", "payload": {
            "type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "codex yaniti"}]}},
    ])
    agy = os.path.join(o.beyin, "agy1", ".system_generated", "logs", "transcript_full.jsonl")
    satirlar = [{"type": "USER_INPUT", "content": "agy istegi %d%s" % (i, ek), "created_at": ts(15 - i)}
                for i in range(7)]
    satirlar += [{"type": "GENERIC", "content": "AGY_ARAC_CIKTISI", "created_at": ts(8)},
                 {"type": "PLANNER_RESPONSE", "content": "agy yaniti" + ek, "created_at": ts(7)}]
    jsonl(agy, satirlar)
    jsonl(o.gecmis, [{"conversationId": "agy1", "workspace": o.proje}])
    # baska projenin daha yeni oturumu secilmemeli
    jsonl(os.path.join(o.codex, "2026", "12", "09", "rollout-baska.jsonl"), [
        {"timestamp": ts(1), "type": "session_meta", "payload": {"id": "baska", "cwd": "/baska/proje"}},
        {"timestamp": ts(1), "type": "response_item", "payload": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "BASKA_PROJE"}]}}])


@sinama
def devral_dogru_oturum(o):
    o.git()
    uc_arac(o)
    k, c = o.kos("devral", o.proje)
    esit(k, 0, "devral cikisi: " + c)
    assert "Son oturum: agy agy1" in c, "en yeni oturum agy olmali: " + c
    assert "agy istegi 6" in c and "agy istegi 2" in c and "agy yaniti" in c, "son mesajlar yok"
    assert "agy istegi 1" not in c, "6 mesajdan fazlasi geldi"
    assert "AGY_ARAC_CIKTISI" not in c and "BASKA_PROJE" not in c, "arac ciktisi ya da baska proje sizdi"
    assert "git status --short" in c and "a.txt" in c and "git diff --stat" in c, "git ozeti yok"
    k, c = o.kos("devral", o.proje, "--haric", "agy1")
    assert "Son oturum: codex cx1" in c, "haric sonrasi codex olmali: " + c
    assert "tenetbrain.py durum yaz" in c and "--revizyon" in c, "yazma hatirlatmasi yok: " + c
    # Codex icinden cagri: kendi oturumu (CODEX_THREAD_ID) dislanir
    k, c2 = o.kos("devral", o.proje, "--haric", "agy1", env={"CODEX_THREAD_ID": "cx1"})
    assert "Son oturum: codex cx1" not in c2, "Codex kendi oturumunu secti: " + c2
    assert "codex istegi" in c and "codex yaniti" in c and ANAHTAR not in c, "codex mesaji ya da maske"
    assert "CODEX_ARAC_CIKTISI" not in c, "codex arac ciktisi sizdi"
    shutil.rmtree(os.path.join(o.beyin, "agy1"))
    shutil.rmtree(os.path.join(o.codex, "2026"))
    k, c = o.kos("devral", o.proje)
    assert "Son oturum: claude cl-eski" in c and "claude yaniti" in c, "claude secilmedi: " + c
    assert "CLAUDE_ARAC_CIKTISI" not in c, "claude arac ciktisi sizdi"
    # canli deneme 09.12: girissiz claude -p oturumu (yalniz authentication_failed) secilmez
    hata = cl_a("Not logged in", 0)
    hata.update(isApiErrorMessage=True, error="authentication_failed", cwd=o.proje)
    giris = o.claude_oturum("girissiz", [cl_k("girissiz istek", 0, cwd=o.proje), hata])
    k, c = o.kos("devral", o.proje)
    assert "girissiz" not in c and "Not logged in" not in c, "girissiz claude oturumu secildi: " + c
    os.remove(giris)
    # canli deneme 09.12: gecmis kaydi olmayan basliksiz agy oturumu arac yolundan projeye baglanir
    agy2 = os.path.join(o.beyin, "agy2", ".system_generated", "logs", "transcript_full.jsonl")
    jsonl(agy2, [{"type": "USER_INPUT", "content": "basliksiz agy istegi", "created_at": ts(0)},
                 {"type": "PLANNER_RESPONSE", "created_at": ts(0), "tool_calls": [
                     {"name": "write_file", "args": {"Path": os.path.join(o.proje, "adim2.txt")}}]}])
    k, c = o.kos("devral", o.proje)
    assert "Son oturum: agy agy2" in c and "basliksiz agy istegi" in c, "basliksiz agy bulunmadi: " + c
    assert "araclar: write_file adim2.txt" in c, "agy'nin yaptigi is ozette yok: " + c
    # F7 Codex P2: tool_calls metin biciminde (Python repr) de cozulur
    metin_cagri = repr([{"name": "run_command", "args": {"CommandLine": "make test", "Cwd": o.proje}},
                        {"name": "view_file", "args": {"AbsolutePath": os.path.join(o.proje, "a.txt")}},
                        {"name": "replace_file_content", "args": {"TargetFile": os.path.join(o.proje, "b.py")}}])
    jsonl(agy2, [{"type": "USER_INPUT", "content": "metin bicimli agy istegi", "created_at": ts(0)},
                 {"type": "PLANNER_RESPONSE", "created_at": ts(0), "tool_calls": metin_cagri}])
    k, c = o.kos("devral", o.proje)
    assert "Son oturum: agy agy2" in c, "metin bicimli agy oturumu bulunmadi: " + c
    assert "run_command make test" in c and "replace_file_content b.py" in c, "metin bicimi cozulmedi: " + c
    assert "view_file" not in c, "okuma araci ozete girdi: " + c
    jsonl(agy2, [{"type": "USER_INPUT", "content": "baska yer", "created_at": ts(0)},
                 {"type": "PLANNER_RESPONSE", "created_at": ts(0), "tool_calls": [
                     {"name": "write_file", "args": {"Path": "/baska/proje/x.txt"}}]}])
    k, c = o.kos("devral", o.proje)
    assert "agy2" not in c, "baska klasore yazan agy oturumu secildi: " + c


@sinama
def devral_tavan_ve_durum(o):
    o.git()
    uc_arac(o, uzun=True)
    f = os.path.join(o.d, "yeni.md")
    yaz(f, "DURUMGOVDE " + "d" * 2900)
    o.kos("durum", "yaz", o.proje, "--revizyon", "0", "--dosya", f, "--arac", "codex")
    o.kos("makbuz", o.proje, "--arac", "codex", "--ozet", "MAKBUZOZET testler yarim")
    for i in range(40):
        yaz(os.path.join(o.proje, "yeni-dosya-%02d.txt" % i), "x")
    k, c = o.kos("devral", o.proje)
    esit(k, 0, "devral")
    assert len(c.rstrip("\n")) <= 2500, "2.500 tavani: %d" % len(c)
    assert "DURUMGOVDE" in c and "revizyon 1" in c and "MAKBUZOZET" in c, "durum ya da makbuz yok"


@sinama
def devral_hukuk(o):
    hp = os.path.join(o.d, "ORNEK-HUKUK", "dava")
    os.makedirs(os.path.join(hp, ".tenetbrain"))
    yaz(os.path.join(hp, ".tenetbrain", "DURUM.md"), "gizli dava durumu")
    o.claude_oturum("cl-h", [cl_k("dava istegi", 5, cwd=hp)], cwd=hp)
    k, c = o.kos("devral", hp)
    esit((k, c), (0, ""), "hukuk projesi bos cikti vermeli")
    # normal projede hukuk izli oturum atlanir
    o.claude_oturum("cl-iz", [cl_k("su dosyaya bak " + HUKUK_YOL, 3, cwd=o.proje)])
    k, c = o.kos("devral", o.proje)
    assert "ORNEK" not in c.upper().replace("ORNEK-HUKUK", "") and "cl-iz" not in c, "hukuk izli oturum sizdi"
    assert "x.udf" not in c, "hukuk yolu sizdi"


@sinama
def devral_hukuk_icerigi(o):
    """K1: hukuk disi projede hukuk isi icerigi ya da Yargi araci kullanan oturum devrale girmez."""
    o.git()
    icerik = "Muvekkil Falanca Filanca icin 2026/123 esas sayili dosyada itiraz dilekcesi yaz, borc 450.000 TL"
    o.claude_oturum("cl-temiz", [cl_k("temiz istek", 40, cwd=o.proje), cl_a("temiz yanit", 39)])
    o.claude_oturum("cl-icerik", [cl_k(icerik, 30, cwd=o.proje), cl_a("tamam", 29)])
    k, c = o.kos("devral", o.proje)
    assert "Falanca" not in c and "2026/123" not in c and "cl-icerik" not in c, "claude icerik sizdi: " + c
    assert "cl-temiz" in c, "temiz oturuma dusulmedi: " + c
    arac = {"type": "assistant", "timestamp": ts(19), "message": {"role": "assistant", "content": [
        {"type": "text", "text": "ariyorum"},
        {"type": "tool_use", "id": "t1", "name": "mcp__Yarg__PRO__ictihat_ara", "input": {"q": "kira"}}]}}
    o.claude_oturum("cl-arac", [cl_k("bir arama yap", 20, cwd=o.proje), arac, cl_a("bulundu", 18)])
    k, c = o.kos("devral", o.proje)
    assert "cl-arac" not in c and "bir arama yap" not in c, "Yargi tool_use oturumu sizdi: " + c
    cx = os.path.join(o.codex, "2026", "12", "09", "rollout-cxh.jsonl")
    jsonl(cx, [
        {"timestamp": ts(10), "type": "session_meta", "payload": {"id": "cxh", "cwd": o.proje}},
        {"timestamp": ts(10), "type": "response_item", "payload": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": icerik}]}}])
    agy = os.path.join(o.beyin, "agyh", ".system_generated", "logs", "transcript_full.jsonl")
    jsonl(agy, [{"type": "USER_INPUT", "content": "haciz itiraz metni hazirla", "created_at": ts(5)}])
    jsonl(o.gecmis, [{"conversationId": "agyh", "workspace": o.proje}])
    k, c = o.kos("devral", o.proje)
    assert "cxh" not in c and "agyh" not in c and "haciz" not in c and "Falanca" not in c, "codex/agy sizdi: " + c
    assert "cl-temiz" in c, "temiz oturum secilmedi: " + c
    # Stop makbuzu: hukuk icerikli istek gizlenir
    os.makedirs(os.path.join(o.proje, ".tenetbrain"), exist_ok=True)
    kayit = o.claude_oturum("cl-stop", [cl_k(icerik, 3, cwd=o.proje)])
    o.kanca({"hook_event_name": "Stop", "session_id": "st", "cwd": o.proje, "transcript_path": kayit})
    m = "".join(oku(os.path.join(o.proje, ".tenetbrain", "makbuz", a)) for a in o.makbuzlar())
    assert "(istek gizlendi)" in m and "Falanca" not in m and "2026/123" not in m, "makbuzda icerik: " + m
    k, c = o.kos("devral", o.proje)
    assert "Falanca" not in c, "devral makbuzdan sizdi"


@sinama
def devral_kardes_klasor_cwdsiz(o):
    """k8: kayitta cwd yoksa onek kardesi (proje-yedek) secilmez."""
    kardes = re.sub(r"[^A-Za-z0-9]", "-", o.proje) + "-yedek"
    jsonl(os.path.join(o.claude, kardes, "kardes.jsonl"), [
        {"type": "user", "timestamp": ts(1), "message": {"role": "user", "content": "KARDES_ISTEGI"}}])
    k, c = o.kos("devral", o.proje)
    assert "KARDES_ISTEGI" not in c and "Son oturum bulunamadi" in c, "kardes klasor secildi: " + c


# ------------------------------------------------------------------ kanca: sayac (E4)
def sayac_tohumla(o, oturum, n):
    yaz(os.path.join(o.kok, "yedekler", "sayac", "oturum", oturum + ".json"), json.dumps({"mesaj": n}))


@sinama
def kanca_sayac_180_200(o):
    v = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "cwd": o.proje, "prompt": "x"}
    k, c, _ = o.kanca(v)
    esit((k, c), (0, ""), "ilk mesajda uyari olmamali")
    sayac_tohumla(o, "s1", 179)
    k, c, sure = o.kanca(v)
    d = json.loads(c)
    esit(d["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit", "olay adi")
    assert "180 mesaj" in d["hookSpecificOutput"]["additionalContext"], "180 uyarisi: " + c
    assert "devir yaz" in d["hookSpecificOutput"]["additionalContext"].lower(), "devir sozu yok"
    k, c, _ = o.kanca(v)
    esit(c, "", "181'de uyari olmamali")
    sayac_tohumla(o, "s1", 199)
    k, c, _ = o.kanca(v)
    assert "200 mesaj" in c, "200 uyarisi: " + c
    sayac_tohumla(o, "s1", 219)
    k, c, _ = o.kanca(v)
    assert "220 mesaj" in c, "200 sonrasi 20'de bir: " + c
    # eski yerden gecis: yedekler/sayac/<oturum>.json -> yedekler/sayac/oturum/
    eski = os.path.join(o.kok, "yedekler", "sayac", "s9.json")
    yaz(eski, json.dumps({"mesaj": 179}))
    yaz(os.path.join(o.kok, "yedekler", "sayac", "20261209.json"), "{}")  # F5 gunluk dosyasi dokunulmaz
    k, c, _ = o.kanca(dict(v, session_id="s9"))
    assert "180 mesaj" in c and not os.path.exists(eski), "eski sayac tasinmadi: " + c
    assert os.path.exists(os.path.join(o.kok, "yedekler", "sayac", "20261209.json")), "F5 dosyasi tasindi"
    assert sure < 1.0, "kanca suresi %.2f sn" % sure


@sinama
def kanca_baglam_yuzde_60(o):
    kayit = o.claude_oturum("s2", [cl_k("x", 5), cl_a("y", 4, usage={
        "input_tokens": 10, "cache_creation_input_tokens": 100000, "cache_read_input_tokens": 600000,
        "output_tokens": 500})])
    v = {"hook_event_name": "UserPromptSubmit", "session_id": "s2", "cwd": o.proje, "transcript_path": kayit}
    k, c, _ = o.kanca(v)
    assert "baglam %70" in c and "/ 1000000" in c, "%60 uyarisi (1M pencere, cikti haric): " + c
    k, c, _ = o.kanca(v)
    esit(c, "", "%60 uyarisi tekrarlandi")
    # F6 k3: pencere kayittaki modelden. haiku 200K: 130K kullanim %65 -> uyari; 100K -> yok.
    # model bilinmiyor ve ayar yoksa 1M: 130K -> yok
    for sid, girdi, beklenen, model in (("k1", 130000, True, "claude-haiku-4-5"),
                                        ("k2", 100000, False, "claude-haiku-4-5"),
                                        ("k3", 130000, False, "claude-opus-5-5")):
        kk = o.claude_oturum(sid, [cl_k("x", 5), cl_a("y", 4, usage={
            "input_tokens": 10, "cache_read_input_tokens": girdi - 10, "output_tokens": 90000}, model=model)])
        k, c, _ = o.kanca({"hook_event_name": "UserPromptSubmit", "session_id": sid, "cwd": o.proje,
                           "transcript_path": kk})
        esit("/ 200000" in c, beklenen, "200K pencere %d: %s" % (girdi, c))
    yaz(os.path.join(o.kok, "bilgi", "ayar.json"), json.dumps({"tutum": {"baglam_tavani": 2000000}}))
    v["session_id"] = "s3"
    k, c, _ = o.kanca(v)
    esit(c, "", "tutum.baglam_tavani 2M iken uyari olmamali")
    kod = ("import sys; sys.path.insert(0, %r); import sayac, tenetbrain_ortak as t; "
           "print(sayac.tavan_bul(150000, {}), sayac.tavan_bul(300000, {}), "
           "sayac.tavan_bul(1, {'tutum': {'baglam_tavani': 5}}), t.baglam_tavani(1, None), "
           "t.baglam_tavani(1, {'tutum': {'baglam_tavani': 5}}, 'claude-haiku-4-5'), "
           "t.baglam_tavani(1, None, 'claude-opus-4-8[1m]'), t.baglam_tavani(1, {'tutum': {'baglam_tavani': 7}}, 'x'))"
           % os.path.join(DEPO, "araclar"))
    p = subprocess.run(["/usr/bin/python3", "-c", kod], env=o.env(), capture_output=True, text=True)
    esit(p.stdout.split(), ["1000000", "1000000", "5", "1000000", "200000", "1000000", "7"],
         "tek tavan islevi (F5 sayac, F6 k3 model): " + p.stderr[-200:])
    # hukuk yolunda sessiz, sayac dosyasi da acilmaz
    v2 = {"hook_event_name": "UserPromptSubmit", "session_id": "s4", "cwd": HUKUK_YOL, "transcript_path": kayit}
    k, c, _ = o.kanca(v2)
    esit((k, c), (0, ""), "hukuk yolunda cikti")
    assert not os.path.exists(os.path.join(o.kok, "yedekler", "sayac", "s4.json")), "hukukta sayac acildi"


# ------------------------------------------------------------------ kanca: Stop / PreCompact (E2, E3)
@sinama
def kanca_stop_makbuz_siklik(o):
    o.git()
    os.makedirs(os.path.join(o.proje, ".tenetbrain"), exist_ok=True)
    alt = os.path.join(o.proje, "alt", "klasor")
    os.makedirs(alt)
    kayit = o.claude_oturum("s5", [cl_k("testleri bitir " + ANAHTAR, 5), cl_a("tamam", 4),
                                   cl_arac_sonucu("ARAC_CIKTISI", 3)])
    v = {"hook_event_name": "Stop", "session_id": "s5", "cwd": alt, "transcript_path": kayit}
    k, c, sure = o.kanca(v)
    esit((k, c), (0, ""), "Stop ciktisi bos olmali")
    adlar = o.makbuzlar()
    esit(len(adlar), 1, "Stop makbuzu")
    m = oku(os.path.join(o.proje, ".tenetbrain", "makbuz", adlar[0]))
    assert "arac: claude" in m and "testleri bitir" in m and "a.txt" in m, "makbuz icerigi: " + m
    assert ANAHTAR not in m and "ARAC_CIKTISI" not in m, "maske ya da arac ciktisi"
    assert sure < 1.0, "kanca suresi %.2f sn" % sure
    o.kanca(v)
    esit(len(o.makbuzlar()), 1, "10 dk icinde ikinci Stop makbuzu")
    v["hook_event_name"] = "PreCompact"
    v["trigger"] = "auto"
    o.kanca(v)
    esit(len(o.makbuzlar()), 2, "PreCompact makbuzu")
    # .tenetbrain yoksa yazmaz; agy Stop ciktisi gecerli JSON
    bos = os.path.join(o.d, "tenetbrainsiz")
    os.makedirs(bos)
    k, c, _ = o.kanca({"hookEventName": "Stop", "conversationId": "a1", "workspacePaths": [bos],
                       "lastUserInput": "x"}, arac="agy")
    esit(json.loads(c), {"decision": "allow"}, "agy Stop ciktisi")
    k, c, _ = o.kanca({"hookEventName": "Stop", "conversationId": "a2", "cwd": o.proje,
                       "lastUserInput": "agy son istek"}, arac="agy")
    assert any("agy" in a for a in o.makbuzlar()), "agy makbuzu yazilmadi"


@sinama
def kanca_git_ozeti(o):
    """Izlenmeyen, hazirlanmis ve adi degisen dosya gorulur; TenetBrain'in kendi makbuzu sayilmaz."""
    sys.path.insert(0, os.path.join(DEPO, "araclar"))
    import kanca_sureklilik as KS
    o.git()
    g = ["git", "-C", o.proje]
    subprocess.run(g + ["checkout", "-q", "--", "a.txt"], capture_output=True)
    yaz(os.path.join(o.proje, ".tenetbrain", "makbuz", "x.md"), "m")
    esit(KS.git_stat(o.proje), ([], "degisiklik yok"), "makbuz sayilmamali")
    yaz(os.path.join(o.proje, "yeni dosya.txt"), "y")
    d, c = KS.git_stat(o.proje)
    esit((d, "izlenmeyen 1" in c), (["yeni dosya.txt"], True), "izlenmeyen")
    subprocess.run(g + ["mv", "a.txt", "b.txt"], capture_output=True)
    d, c = KS.git_stat(o.proje)
    esit(sorted(d), ["b.txt", "yeni dosya.txt"], "adi degisen")
    assert c.startswith("2 dosya (hazirlanmis 1,"), c


@sinama
def kanca_hatasi_kuyruga(o):
    yaz(os.path.join(o.proje, ".tenetbrain", "makbuz"), "klasor degil")  # makbuz yazimi patlar
    v = {"hook_event_name": "PreCompact", "session_id": "h1", "cwd": o.proje, "lastUserInput": "GIZLI_ISTEK"}
    for _ in range(2):
        k, c, _s = o.kanca(v)
        esit((k, c), (0, ""), "kanca hatasiz cikmali")
    s = o.kuyruk()
    esit(len(s), 1, "gunde bir satir")
    a = s[0].split("\t")
    esit((a[1], a[2]), ("claude", "kanca"), "arac/kaynak")
    assert "FileExistsError" in a[3] and "GIZLI_ISTEK" not in s[0] and o.proje not in s[0], s[0]
    # bilerek red (S.Red) sessiz kalir
    os.remove(os.path.join(o.proje, ".tenetbrain", "makbuz"))
    k, c, _s = o.kanca(dict(v, lastUserInput="bak " + HUKUK_YOL))
    esit((k, len(o.kuyruk())), (0, 1), "hukuk reddi kuyruga girmemeli")


@sinama
def kanca_soguk_uyanma(o):
    """Hata 12: 1 saatten uzun bostan sonra buyuk baglamla uyanan sohbet uyarilir; taze sohbet uyarilmaz."""
    kayit = o.claude_oturum("sg", [cl_k("x", 5), cl_a("y", 4, usage={
        "input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 550000, "output_tokens": 1})])
    v = {"hook_event_name": "UserPromptSubmit", "session_id": "sg", "cwd": o.proje, "transcript_path": kayit}
    o.kanca(v)
    k, c, _s = o.kanca(v)
    assert "sohbet uyandi" not in c, "taze sohbette uyari: " + c
    yol = os.path.join(o.kok, "yedekler", "sayac", "oturum", "sg.json")
    d = json.loads(oku(yol)); d["son_mesaj_t"] = time.time() - 7200; yaz(yol, json.dumps(d))
    k, c, _s = o.kanca(v)
    assert "sohbet uyandi" in c, "soguk uyanma uyarisi yok: " + c


@sinama
def kanca_makbuz_izinsiz(o):
    """Hata 16: salt okur kum havuzunda PermissionError sessiz gecer, kuyruga dusmez."""
    d = os.path.join(o.proje, ".tenetbrain", "makbuz"); os.makedirs(d); os.chmod(d, 0o500)
    try:
        k, c, _s = o.kanca({"hook_event_name": "PreCompact", "session_id": "iz", "cwd": o.proje, "lastUserInput": "x"})
    finally:
        os.chmod(d, 0o700)
    esit((k, c, len(o.kuyruk())), (0, "", 0), "izinsiz makbuz")


@sinama
def kanca_bozuk_girdi(o):
    for girdi in ("", "{bozuk", "[1,2]"):
        p = subprocess.run(["/usr/bin/python3", KANCA, "agy"], input=girdi, capture_output=True, text=True,
                           env=o.env())
        esit(p.returncode, 0, "bozuk girdide cikis")
        json.loads(p.stdout)


@sinama
def kanca_stop_uzun_kayit(o):
    """Son insan istegi son 256 KB'in gerisinde: 4 MB taramasi istegi bulur, sure 1 sn alti."""
    os.makedirs(os.path.join(o.proje, ".tenetbrain"), exist_ok=True)
    satirlar = [cl_k("GERIDEKI_ISTEK uzun ajan turu", 60, cwd=o.proje)]
    satirlar += [cl_arac_sonucu("c" * 4000, 50) for _ in range(800)]  # ~3,3 MB arac ciktisi
    kayit = o.claude_oturum("uzun", satirlar)
    k, c, sure = o.kanca({"hook_event_name": "Stop", "session_id": "uz", "cwd": o.proje, "transcript_path": kayit})
    m = "".join(oku(os.path.join(o.proje, ".tenetbrain", "makbuz", a)) for a in o.makbuzlar())
    assert "GERIDEKI_ISTEK" in m, "geride kalan istek bulunamadi: " + m
    assert sure < 1.0, "uzun kayitta Stop %.2f sn" % sure


# ------------------------------------------------------------------ kanca redleri kuyruga (§6.3)
def hook_kos(o, betik, veri):
    bas = time.time()
    p = subprocess.run(["/usr/bin/python3", os.path.join(HOOKS, betik)], input=json.dumps(veri),
                       capture_output=True, text=True, env=o.env())
    return p.stdout, time.time() - bas


@sinama
def kanca_reddi_kuyruga(o):
    # Suzgec sinanan depodan gelsin; yoksa kanca kurulu ~/TenetBrain'e duser, kurulu olmayan makinede sinama yaniltir
    os.makedirs(os.path.join(o.kok, "araclar"), exist_ok=True)
    shutil.copy(os.path.join(DEPO, "araclar", "tenetbrain_ortak.py"), os.path.join(o.kok, "araclar"))
    c, sure = hook_kos(o, "tenetbrain-denetim.py", {"tool_name": "mcp__ccd_session__start_session", "cwd": "/x",
                                               "tool_input": {"title": "X · TALIMAT Opus", "prompt": "p"}})
    assert "deny" in c, "baslikta model adi reddedilmedi: " + c
    assert sure < 1.0, "kanca suresi %.2f sn" % sure
    c, _ = hook_kos(o, "yardimci-guvenlik.py", {"tool_name": "mcp__yardimcilar__codex_calistir",
                                                "tool_input": {"prompt": "HOME=/tmp/x calistir " + ANAHTAR}})
    assert "deny" in c, "yardimci reddi yok"
    satirlar = o.kuyruk()
    esit(len(satirlar), 2, "kuyruk satiri sayisi")
    a = satirlar[0].split("\t")
    esit((a[1], a[2]), ("claude", "kanca"), "arac/kaynak")
    assert a[3].startswith("tenetbrain-denetim: ") and "suzgec" not in a[3] and len(a[3]) <= len("tenetbrain-denetim: ") + 120, a[3]
    assert satirlar[1].split("\t")[3].startswith("yardimci-guvenlik: "), satirlar[1]
    # hukuk izli neden yalniz "hukuk izli ret"; anahtar maskelenir
    kod = ("import sys; sys.path.insert(0, %r); import tenetbrain_ortak as t; "
           "t.kuyruga_yaz('deneme', 'yol %s'); t.kuyruga_yaz('deneme', 'anahtar %s')" % (HOOKS, HUKUK_YOL, ANAHTAR))
    subprocess.run(["/usr/bin/python3", "-c", kod], env=o.env(), capture_output=True)
    son = o.kuyruk()
    esit(son[2].split("\t")[3], "deneme: hukuk izli ret", "hukuk izli ret")
    assert ANAHTAR not in son[3] and "***" in son[3], "kuyrukta anahtar maskelenmedi"
    assert "ORNEK" not in "\n".join(son), "kuyruga hukuk yolu girdi"


# ------------------------------------------------------------------ hata komutu (F2 artigi)
@sinama
def hata_taninmayan(o):
    for args in (["ayikla"], ["bekleyen", "x"], ["--bilinmeyen", "x"], ["-x"], ["belirti", "--arac"]):
        k, c = o.kos("hata", *args)
        esit(k, 2, "hata %s reddedilmedi" % args)
    esit(o.kuyruk(), [], "reddedilen hata kuyruga yazildi")
    k, c = o.kos("hata", "gercek belirti", "--arac", "codex")
    esit(k, 0, "gecerli hata")
    k, c = o.kos("hata", "bekleyen")
    esit(c.strip(), "1", "bekleyen")


# ------------------------------------------------------------------ esitle: Codex ve agy F3 kancalari
@sinama
def esitle_sureklilik_kancalari(o):
    shutil.copy(os.path.join(DEPO, "TENETBRAIN.md"), os.path.join(o.kok, "TENETBRAIN.md"))
    cdx = os.path.join(o.d, "codex")
    gem = os.path.join(o.d, "gemini")
    cl = os.path.join(o.d, "c", "CLAUDE.md")
    yaz(cl, "# x\n")
    env = {"TENETBRAIN_CLAUDE_MD": cl, "TENETBRAIN_CODEX_DIR": cdx, "TENETBRAIN_GEMINI_DIR": gem,
           "TENETBRAIN_YEDEK_KOK": os.path.join(o.d, "drive")}
    yaz(os.path.join(cdx, "hooks.json"), json.dumps({"hooks": {"Stop": [
        {"hooks": [{"type": "command", "command": "./baska-stop.sh"}]}], "UserPromptSubmit": [
        {"hooks": [{"type": "command", "command": "/usr/bin/python3 /x/TenetBrain/araclar/kanca_tutum.py codex"}]}]}}))
    for _ in range(2):
        k, c = o.kos("esitle", env=env)
        esit(k, 0, "esitle: " + c[-200:])
    h = json.loads(oku(os.path.join(cdx, "hooks.json")))["hooks"]
    for olay in ("PreCompact", "Stop", "UserPromptSubmit"):
        komutlar = [x["command"] for g in h[olay] for x in g["hooks"]]
        esit(sum(1 for x in komutlar if "kanca_sureklilik.py codex" in x), 1, olay + " tenetbrain kancasi")
    assert any("./baska-stop.sh" in x["command"] for g in h["Stop"] for x in g["hooks"]), "baska kanca silindi"
    assert any("kanca_tutum.py" in x["command"] for g in h["UserPromptSubmit"] for x in g["hooks"]), \
        "baska TenetBrain kancasi (kanca_tutum) silindi"
    esit(len(h["SessionStart"]), 1, "SessionStart tekrarlandi")
    gh = json.loads(oku(os.path.join(gem, "hooks.json")))
    assert "kanca_sureklilik.py agy" in gh["tenetbrain-sureklilik"]["Stop"][0]["command"], "agy Stop kancasi"
    assert "kanca_acilis.py agy" in gh["tenetbrain-acilis"]["SessionStart"][0]["command"], "agy acilis kancasi"


def main():
    for ad, neden in SONUC:
        if neden:
            print("DUSTU %s: %s" % (ad, neden))
    gecen = sum(1 for _, n in SONUC if not n)
    print("SONUC %d / %d" % (gecen, len(SONUC)))
    shutil.rmtree(GECICI, ignore_errors=True)
    return 0 if gecen == len(SONUC) else 1


if __name__ == "__main__":
    sys.exit(main())
