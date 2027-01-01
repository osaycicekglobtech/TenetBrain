#!/usr/bin/python3
"""F1 kanca sinamalari: alt-ajan-denetim.py ve tenetbrain-denetim.py.
Calistir: /usr/bin/python3 ~/TenetBrain/testler/kanca/test_kancalar.py
Gercek kancalari alt surec olarak koşturur; oturum, proje ve kanca klasorleri TENETBRAIN_* ortam degiskenleriyle
gecici klasore yonlendirilir (HOME degismez)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HOOKS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "kancalar")
ALT = os.path.join(HOOKS, "alt-ajan-denetim.py")
TEN = os.path.join(HOOKS, "tenetbrain-denetim.py")

gecici = tempfile.mkdtemp(prefix="tenetbrain-kanca-")
OTUR = os.path.join(gecici, "oturumlar")
PROJ = os.path.join(gecici, "Projeler")
HK = os.path.join(gecici, "hooks")
for d in (os.path.join(OTUR, "a", "b"), PROJ, HK):
    os.makedirs(d)


def oturum_yaz(ad, baslik, cli, cwd="/x"):
    import time
    with open(os.path.join(OTUR, "a", "b", "local_" + ad + ".json"), "w", encoding="utf-8") as f:
        json.dump({"title": baslik, "cliSessionId": cli, "cwd": cwd, "isArchived": False,
                   "lastActivityAt": time.time() * 1000, "sessionId": "local_" + ad}, f)


def kos(kanca, veri, ortam=None):
    env = dict(os.environ, TENETBRAIN_OTURUMLAR=OTUR, TENETBRAIN_PROJELER=PROJ, TENETBRAIN_HOOKS=HK,
               TENETBRAIN_KUYRUK=os.path.join(gecici, "kuyruk.tsv"))  # kanca redleri canli kuyruga dusmesin
    env.update(ortam or {})
    p = subprocess.run(["/usr/bin/python3", kanca], input=json.dumps(veri), capture_output=True, text=True, env=env)
    if not p.stdout.strip():
        return "izin"
    # butce uyarisi yalniz additionalContext tasir (karar yok): izin sayilir
    return "ret" if json.loads(p.stdout)["hookSpecificOutput"].get("permissionDecision") == "deny" else "izin"


def ajan(**g):
    sid = g.pop("_sid", "yok")
    return {"tool_name": "Agent", "tool_input": g, "session_id": sid, "cwd": "/x"}


def acilis(baslik, model="claude-opus-5-5", effort="medium", **ek):
    g = {"title": baslik, "model": model, "effort": effort, "prompt": "p"}
    g.update(ek)
    return {"tool_name": "mcp__ccd_session__start_session", "tool_input": g, "cwd": "/x"}


oturum_yaz("t1", "ORNEKPROJE · TALIMAT", "cli-talimat")
oturum_yaz("d1", "ORNEKPROJE · DAL · Frontend", "cli-dal")
oturum_yaz("ts", "ORNEKPROJE · DAL · TALIMATSIZ kurulum", "cli-tsiz")

DURUMLAR = [
    # alt-ajan-denetim
    ("fork izin", ALT, ajan(subagent_type="fork", model="opus", effort="medium", prompt="p"), "izin"),
    ("Fork buyuk harf modelsiz izin", ALT, ajan(subagent_type="Fork", prompt="p"), "izin"),
    ("Explore serbest", ALT, ajan(subagent_type="Explore", prompt="p"), "izin"),
    ("explore kucuk harf izin", ALT, ajan(subagent_type="explore", prompt="p"), "izin"),
    ("Explore haiku izin", ALT, ajan(subagent_type="Explore", model="haiku", prompt="p"), "izin"),
    ("Explore opus izin", ALT, ajan(subagent_type="Explore", model="opus", prompt="p"), "izin"),
    ("bosluklu fork izin", ALT, ajan(subagent_type=" fork", prompt="p"), "izin"),
    ("TALIMATSIZ baslik dal sayilir izin", ALT, ajan(model="opus", effort="medium", prompt="p", _sid="cli-tsiz"), "izin"),
    ("Plan serbest", ALT, ajan(subagent_type="Plan", prompt="p"), "izin"),
    ("dreaming serbest", ALT, ajan(subagent_type="dreaming", prompt="p"), "izin"),
    ("opus+efor izin", ALT, ajan(model="opus", effort="medium", prompt="p"), "izin"),
    ("general-purpose opus izin", ALT, ajan(subagent_type="general-purpose", model="opus", effort="medium", prompt="p"), "izin"),
    ("sonnet izin", ALT, ajan(model="sonnet", effort="medium", prompt="p"), "izin"),
    ("fable yuksek efor izin", ALT, ajan(model="fable", effort="high", prompt="p"), "izin"),
    ("modelsiz izin", ALT, ajan(effort="medium", prompt="p"), "izin"),
    ("model ve efor yok izin", ALT, ajan(prompt="p"), "izin"),
    ("dal sohbeti opus izin", ALT, ajan(model="opus", effort="medium", prompt="p", _sid="cli-dal"), "izin"),
    ("TALIMAT alt ajani izin", ALT, ajan(model="opus", effort="medium", prompt="p", _sid="cli-talimat"), "izin"),
    ("TALIMAT Explore izin", ALT, ajan(subagent_type="Explore", prompt="p", _sid="cli-talimat"), "izin"),
    ("Agent disi arac izin", ALT, {"tool_name": "Bash", "tool_input": {"command": "ls"}}, "izin"),
    ("bozuk girdi izin", ALT, "bozuk", "izin"),
    # tenetbrain-denetim: start_session
    ("DAL opus izin", TEN, acilis("ORNEKPROJE · DAL · Frontend"), "izin"),
    ("DAL fable yuksek efor izin", TEN, acilis("ORNEKPROJE · DAL · Frontend", model="claude-fable-5-2", effort="high"), "izin"),
    ("DENETIM opus izin", TEN, acilis("TENETBRAIN · DENETİM · F1"), "izin"),
    ("TALIMAT haiku izin", TEN, acilis("ORNEKPROJE · TALİMAT", model="claude-haiku-5-5"), "izin"),
    ("MIMAR opus izin", TEN, acilis("ORNEKPROJE · MİMAR"), "izin"),
    ("baslikta (Opus) ret", TEN, acilis("ORNEKPROJE · TALİMAT (Opus)"), "ret"),
    ("baslikta Sonnet ret", TEN, acilis("YEDEK-1 Sonnet", model="claude-sonnet-5-5"), "ret"),
    ("rolsuz sonnet izin", TEN, acilis("YEDEK-1", model="claude-sonnet-5-5"), "izin"),
    ("uydurma model ret", TEN, acilis("ORNEKPROJE · Frontend", model="gpt-9"), "ret"),
    ("rolsuz opus izin", TEN, acilis("YEDEK-1"), "izin"),
    ("rolsuz fable izin", TEN, acilis("CENAZE · Gorsel", model="claude-fable-5-1"), "izin"),
    ("TASARIM fable xhigh izin", TEN, acilis("CENAZE · TASARIM", model="claude-fable-5-1", effort="xhigh"), "izin"),
    ("offer baslikta model adi ret", TEN, acilis("ORNEKPROJE · DAL · Odeme (Sonnet)", model=None, effort=None, initiation="offer"), "ret"),
    ("proposal_id yalniz izin", TEN, {"tool_name": "mcp__ccd_session__start_session", "tool_input": {"proposal_id": "task_1"}}, "izin"),
    ("proposal_id+prompt modelsiz izin", TEN, {"tool_name": "mcp__ccd_session__start_session", "tool_input": {"proposal_id": "task_1", "prompt": "p"}}, "izin"),
    ("proposal_id+prompt sonnet izin", TEN, {"tool_name": "mcp__ccd_session__start_session", "tool_input": {"proposal_id": "task_1", "prompt": "p", "model": "claude-sonnet-5-5"}}, "izin"),
    ("FABLES sozcugu model adi degil", TEN, acilis("FABLES · YEDEK"), "izin"),
    ("proposal_id+prompt opus izin", TEN, {"tool_name": "mcp__ccd_session__start_session", "tool_input": {"proposal_id": "task_1", "prompt": "p", "model": "claude-opus-5-5", "effort": "medium", "title": "ORNEKPROJE · DAL · X"}}, "izin"),
    ("fork baglami modelsiz izin", TEN, acilis("ORNEKPROJE · DAL · X", model=None, effort=None, context="fork"), "izin"),
    ("fork baglami baslikta model ret", TEN, acilis("ORNEKPROJE · DAL · X Opus", model=None, effort=None, context="fork"), "ret"),
    ("NFD DENETIM sonnet izin", TEN, acilis("ORNEKPROJE · DENETI\u0307M", model="claude-sonnet-5-5"), "izin"),
    ("bitisik Opus5 ret", TEN, acilis("ORNEKPROJE · TALIMAT Opus5"), "ret"),
    ("CORPUS model adi degil", TEN, acilis("CORPUS · YEDEK"), "izin"),
    ("sohbet modelsiz izin", TEN, acilis("YEDEK-1", model=None), "izin"),
    ("sohbet eforsuz izin", TEN, acilis("YEDEK-1", effort=None), "izin"),
    ("sohbet yanlis efor ret", TEN, acilis("YEDEK-1", effort="asiri"), "ret"),
    ("offer serbest", TEN, acilis("X", model=None, effort=None, initiation="offer"), "izin"),
    ("DALGA kelimesi rol degil", TEN, acilis("Reels DALGA kurgu", model="claude-fable-5-1"), "izin"),
    # tenetbrain-denetim: Codex
    ("codex gecerli", TEN, {"tool_name": "mcp__yardimcilar__codex_calistir", "tool_input": {"model": "gpt-6.1-sol", "efor": "high"}}, "izin"),
    ("codex gecersiz model", TEN, {"tool_name": "mcp__yardimcilar__codex_calistir", "tool_input": {"model": "kimi-k3", "efor": "high"}}, "ret"),
    ("codex efor yok izin", TEN, {"tool_name": "mcp__yardimcilar__codex_incele", "tool_input": {"model": "gpt-6.1-sol", "cwd": "/x"}}, "izin"),
    ("codex model yok izin", TEN, {"tool_name": "mcp__yardimcilar__codex_calistir", "tool_input": {"efor": "high"}}, "izin"),
    ("codex gecersiz efor", TEN, {"tool_name": "mcp__yardimcilar__codex_incele", "tool_input": {"model": "gpt-6.1-sol", "efor": "asiri"}}, "ret"),
]


def main():
    hata = 0
    for ad, kanca, veri, bekle in DURUMLAR:
        if veri == "bozuk":
            env = dict(os.environ, TENETBRAIN_OTURUMLAR=OTUR)
            p = subprocess.run(["/usr/bin/python3", kanca], input="{bozuk", capture_output=True, text=True, env=env)
            sonuc = "izin" if not p.stdout.strip() else "ret"
        else:
            sonuc = kos(kanca, veri)
        if sonuc != bekle:
            hata += 1
            print("HATA", ad, "beklenen", bekle, "gelen", sonuc)

    # kurulum zorlamasi: yeni proje, kod dosyasi
    os.makedirs(os.path.join(PROJ, "yeni"))
    os.makedirs(os.path.join(PROJ, "kurulu", ".tenetbrain"))
    os.makedirs(os.path.join(PROJ, "eski"))
    with open(os.path.join(HK, "tenetbrain-istisna.txt"), "w") as f:
        f.write("# baslik\neski\n")
    yaz = lambda yol: {"tool_name": "Write", "tool_input": {"file_path": yol, "content": "x"}}
    ek = [
        ("kurulumsuz projede kod ret", yaz(os.path.join(PROJ, "yeni", "a.ts")), "ret"),
        ("kurulumsuz projede md izin", yaz(os.path.join(PROJ, "yeni", "a.md")), "izin"),
        ("tenetbrain kurulu izin", yaz(os.path.join(PROJ, "kurulu", "a.ts")), "izin"),
        ("kardes agac klasoru izin", yaz(os.path.join(PROJ, "kurulu-agaclar", "a.ts")), "izin"),
        ("istisna proje izin", yaz(os.path.join(PROJ, "eski", "a.ts")), "izin"),
        ("proje disi izin", yaz("/x/a.ts"), "izin"),
        ("codex yazma kurulumsuz ret", {"tool_name": "mcp__yardimcilar__codex_calistir",
                                        "tool_input": {"model": "gpt-6.1-sol", "efor": "high", "yazma": True,
                                                       "cwd": os.path.join(PROJ, "yeni")}}, "ret"),
    ]
    for ad, veri, bekle in ek:
        if kos(TEN, veri) != bekle:
            hata += 1
            print("HATA", ad, "beklenen", bekle)
    for ad, veri in (("MultiEdit kurulumsuz ret", {"tool_name": "MultiEdit", "tool_input": {"file_path": os.path.join(PROJ, "yeni", "b.py")}}),
                     ("NotebookEdit kurulumsuz ret", {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": os.path.join(PROJ, "yeni", "c.py")}})):
        ek.append((ad, veri, "ret"))
        if kos(TEN, veri) != "ret":
            hata += 1
            print("HATA", ad)
    os.remove(os.path.join(HK, "tenetbrain-istisna.txt"))
    ek.append(("istisna okunamazsa izin", None, "izin"))
    if kos(TEN, yaz(os.path.join(PROJ, "yeni", "a.ts"))) != "izin":
        hata += 1
        print("HATA istisna listesi okunamazsa izin beklenirdi")
    open(os.path.join(HK, "tenetbrain-DURAKLAT"), "w").close()
    if kos(TEN, yaz(os.path.join(PROJ, "yeni", "a.ts"))) != "izin":
        hata += 1
        print("HATA DURAKLAT varken izin beklenirdi")

    # gece siniri kaldirildi (12.12): iki baska projede etkin TALIMAT varken ucuncusu gece de gunduz de izinli
    oturum_yaz("g1", "A · TALIMAT", "c1", cwd="/p/a")
    oturum_yaz("g2", "B · TALIMAT", "c2", cwd="/p/b")
    v = acilis("C · TALIMAT")
    v["cwd"] = "/p/c"
    if kos(TEN, v, {"TENETBRAIN_SAAT": "3"}) != "izin":
        hata += 1
        print("HATA gece izin beklenirdi")
    if kos(TEN, v, {"TENETBRAIN_SAAT": "14"}) != "izin":
        hata += 1
        print("HATA gunduz izin beklenirdi")

    # sure: 2 500 eski oturum dosyasi varken eslesmeyen kimlik 1 sn altinda
    import time
    for i in range(2500):
        f = os.path.join(OTUR, "a", "b", "local_eski%d.json" % i)
        with open(f, "w") as h:
            h.write("{}")
        os.utime(f, (time.time() - 10 * 86400,) * 2)
    t0 = time.time()
    s = kos(ALT, ajan(model="opus", effort="medium", prompt="p", _sid="eslesmeyen"))
    sure = time.time() - t0
    if s != "izin" or sure >= 1.0:
        hata += 1
        print("HATA sure", round(sure, 2), s)
    toplam = len(DURUMLAR) + len(ek) + 4
    shutil.rmtree(gecici, ignore_errors=True)
    print("SONUC", toplam - hata, "/", toplam)
    sys.exit(1 if hata else 0)


if __name__ == "__main__":
    main()
