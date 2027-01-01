#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""F2-dreaming sinamalari: araclar/dreaming_on_ozet.py
Calistir: /usr/bin/python3 ~/TenetBrain/testler/dreaming/test_on_ozet.py
Sahte Claude, Codex ve Antigravity kayitlari gecici klasorde uretilir; kaynak yollari
TENETBRAIN_* ortam degiskenleriyle yonlendirilir (HOME degismez). Gercek kayitlara dokunulmaz."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BETIK = os.path.join(KOK, "araclar", "dreaming_on_ozet.py")
TARAYICI = os.path.expanduser("~/.claude/dreaming/tarayici.py")

gecici = tempfile.mkdtemp(prefix="tenetbrain-dreaming-")
SONUC = []


def ts(dk_once):
    z = datetime.now(timezone.utc) - timedelta(minutes=dk_once)
    return z.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def jsonl(yol, satirlar):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "a", encoding="utf-8") as fh:
        for s in satirlar:
            fh.write(s if isinstance(s, str) else json.dumps(s, ensure_ascii=False))
            fh.write("\n")


class Ortam:
    def __init__(self, ad, tenetbrain_araci=True):
        self.d = os.path.join(gecici, ad)
        self.codex = os.path.join(self.d, "codex", "sessions")
        self.beyin = os.path.join(self.d, "agy", "brain")
        self.gecmis = os.path.join(self.d, "agy", "history.jsonl")
        self.claude = os.path.join(self.d, "claude", "projects")
        self.tenetbrain = os.path.join(self.d, "tenetbrainkok")
        self.iz = os.path.join(self.d, "iz", "dreaming-iz.json")
        self.kayit = os.path.join(self.d, "hata-cagrilari.log")
        for k in (self.codex, self.beyin, self.claude, self.tenetbrain):
            os.makedirs(k, exist_ok=True)
        if tenetbrain_araci:
            os.makedirs(os.path.join(self.tenetbrain, "araclar"))
            with open(os.path.join(self.tenetbrain, "araclar", "tenetbrain.py"), "w", encoding="utf-8") as fh:
                fh.write("import json, sys\n"
                         "with open(%r, 'a', encoding='utf-8') as f:\n"
                         "    f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + '\\n')\n" % self.kayit)

    def kos(self, *ek):
        env = dict(os.environ)
        env.update({
            "TENETBRAIN_CODEX_OTURUM": self.codex, "TENETBRAIN_AGY_BEYIN": self.beyin,
            "TENETBRAIN_AGY_GECMIS": self.gecmis, "TENETBRAIN_IZ": self.iz, "TENETBRAIN_KOK": self.tenetbrain,
            "TENETBRAIN_TARAYICI": TARAYICI, "TENETBRAIN_CLAUDE_PROJELER": self.claude,
        })
        cikti = os.path.join(self.d, "cikti.md")
        r = subprocess.run([sys.executable, BETIK, "--cikti", cikti] + list(ek), env=env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=60)
        metin = open(cikti, encoding="utf-8").read() if os.path.exists(cikti) else ""
        return r.returncode, metin, r.stderr

    def cagrilar(self):
        if not os.path.exists(self.kayit):
            return []
        return [json.loads(x) for x in open(self.kayit, encoding="utf-8") if x.strip()]


def codex_oturum(o, ad, cwd, satirlar, originator="Codex Desktop"):
    gun = datetime.now().strftime("%Y/%m/%d")
    yol = os.path.join(o.codex, gun, "rollout-x-%s.jsonl" % ad)
    bas = [{"timestamp": ts(30), "type": "session_meta",
            "payload": {"id": ad, "cwd": cwd, "originator": originator}},
           {"timestamp": ts(30), "type": "turn_context", "payload": {"cwd": cwd, "model": "m"}}]
    jsonl(yol, (bas if not os.path.exists(yol) else []) + satirlar)
    return yol


def cx_kullanici(metin, dk):
    return {"timestamp": ts(dk), "type": "response_item",
            "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": metin}]}}


def cx_asistan(metin, dk):
    return {"timestamp": ts(dk), "type": "response_item",
            "payload": {"type": "message", "role": "assistant",
                        "content": [{"type": "output_text", "text": metin}]}}


def agy_oturum(o, kimlik, satirlar, calisma=None):
    yol = os.path.join(o.beyin, kimlik, ".system_generated", "logs", "transcript_full.jsonl")
    jsonl(yol, satirlar)
    if calisma:
        jsonl(o.gecmis, [{"display": "x", "timestamp": 1, "workspace": calisma, "conversationId": kimlik}])
    return yol


def sina(ad, kosul, ayrinti=""):
    SONUC.append((ad, bool(kosul)))
    print(("GECTI " if kosul else "DUSTU ") + ad + ("" if kosul else "  :: " + ayrinti[:300]))


# --- 1. arac ciktisi atlanir, sir maskelenir, Claude kaynagi ------------------
o = Ortam("temel")
codex_oturum(o, "cx-temel", "/proje/temel", [
    cx_kullanici("Su anahtari kullan sk-ant-abcdefghijklmnopqrstuvwxyz012345 ve password=hunter2xyz", 20),
    {"timestamp": ts(19), "type": "response_item",
     "payload": {"type": "function_call", "name": "exec_command", "call_id": "c1", "arguments": "{\"cmd\":\"ls\"}"}},
    {"timestamp": ts(19), "type": "response_item",
     "payload": {"type": "function_call_output", "call_id": "c1",
                 "output": "GIZLI_ARAC_CIKTISI_123 uzun dokum {\"exit_code\":0}"}},
    {"timestamp": ts(18), "type": "response_item",
     "payload": {"type": "function_call", "name": "exec_command", "call_id": "c2", "arguments": "{}"}},
    {"timestamp": ts(18), "type": "response_item",
     "payload": {"type": "function_call_output", "call_id": "c2",
                 "output": "ICERIK_SIZMASIN {\"exit_code\":2,\"output\":\"x\"}\nError: dosya bulunamadi"}},
    cx_asistan("Ara yanit", 17),
    cx_asistan("Son yanit: is bitti ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123", 16),
])
agy_oturum(o, "agy-temel", [
    {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": ts(15),
     "content": "<USER_REQUEST>\nagy istegi token: abcdef123456\n</USER_REQUEST>"},
    {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "created_at": ts(14),
     "tool_calls": "[{'name': 'read_file', 'args': {'Path': '/a/b'}}]"},
    {"step_index": 2, "source": "MODEL", "type": "GENERIC", "created_at": ts(14),
     "content": "AGY_ARAC_CIKTISI_SIZMASIN"},
    {"step_index": 3, "source": "MODEL", "type": "PLANNER_RESPONSE", "created_at": ts(13), "content": "agy son yanit"},
], calisma="/proje/agy")
jsonl(os.path.join(o.claude, "-proje-claude", "cl-temel.jsonl"), [
    {"type": "user", "timestamp": ts(12), "cwd": "/proje/claude", "sessionId": "cl-temel",
     "message": {"role": "user", "content": "Claude istegi AKIAABCDEFGHIJKLMNOP gizli"}},
    {"type": "assistant", "timestamp": ts(11), "cwd": "/proje/claude",
     "message": {"role": "assistant", "model": "m", "content": [
         {"type": "text", "text": "claude son yanit"},
         {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]}},
    {"type": "user", "timestamp": ts(11), "cwd": "/proje/claude",
     "message": {"role": "user", "content": [
         {"type": "tool_result", "content": "CLAUDE_ARAC_CIKTISI_SIZMASIN"}]}},
])
kod, m, hata = o.kos("--kuru")
sina("temel: cikis 0", kod == 0, hata)
sina("arac ciktisi atlanir (codex)", "GIZLI_ARAC_CIKTISI_123" not in m and "ICERIK_SIZMASIN" not in m, m)
sina("arac adi ve hata satiri kalir (codex)", "exec_command×2" in m and "exit 2" in m and "Error: dosya" in m, m)
sina("arac ciktisi atlanir (agy)", "AGY_ARAC_CIKTISI_SIZMASIN" not in m and "read_file×1" in m, m)
sina("arac ciktisi atlanir (claude)", "CLAUDE_ARAC_CIKTISI_SIZMASIN" not in m, m)
sina("sir maskelenir", all(x not in m for x in (
    "abcdefghijklmnopqrstuvwxyz012345", "hunter2xyz", "ghp_ABCDEF", "abcdef123456", "AKIAABCDEFGHIJKLMNOP"))
     and "***" in m, m)
sina("asistanin son yaniti alinir", "Son yanit: is bitti" in m and "Ara yanit" not in m
     and "agy son yanit" in m and "claude son yanit" in m, m)
sina("uc kaynak bolumu", "## Claude (1 oturum)" in m and "## Codex (1 oturum)" in m
     and "## Antigravity (1 oturum)" in m and "## TenetBrain sinyalleri" in m and "Boyut:" in m, m)
sina("agy calisma klasoru gecmisten", "/proje/agy" in m, m)
sina("kuru kosu iz yazmaz", not os.path.exists(o.iz))

# --- 2. mesaj 280 karakter ----------------------------------------------------
o = Ortam("uzun")
codex_oturum(o, "cx-uzun", "/proje/uzun", [cx_kullanici("A" * 1000, 5)])
kod, m, _ = o.kos("--kuru")
satir = [x for x in m.splitlines() if "AAAA" in x]
sina("mesaj en cok 280 karakter", satir and len(satir[0].split("] ", 1)[1]) <= 280, str(satir)[:200])

# --- 3. hukuk kaydi tumuyle atlanir --------------------------------------------
o = Ortam("hukuk")
codex_oturum(o, "cx-hukuk1", "/Volumes/ORNEK-DISK/ORNEK-HUKUK/dava", [cx_kullanici("HUKUK_METNI_1", 5)])
codex_oturum(o, "cx-hukuk2", "/proje/normal", [cx_kullanici("NORMAL_ILK", 6),
                                                cx_kullanici("bak ~/ÖRNEK HUKUK/x HUKUK_METNI_2", 5)])
codex_oturum(o, "cx-temiz", "/proje/temiz", [cx_kullanici("TEMIZ_METIN", 5)])
agy_oturum(o, "agy-hukuk", [
    {"type": "USER_INPUT", "created_at": ts(5), "content": "HUKUK_METNI_3 dosya -OzelArsiv/memory/x.md"}])
agy_oturum(o, "agy-hukuk-klasor", [{"type": "USER_INPUT", "created_at": ts(5), "content": "HUKUK_METNI_4"}],
           calisma="/Volumes/ORNEK-DISK/ORNEK-HUKUK")
kod, m, _ = o.kos()
sina("hukuk metni ciktiya girmez", all(("HUKUK_METNI_%d" % i) not in m for i in range(1, 5))
     and "NORMAL_ILK" not in m, m)
sina("hukuk sayaci", "Atlanan hukuk kaydı: Codex 2, Antigravity 2" in m and "TEMIZ_METIN" in m, m)
iz = json.load(open(o.iz, encoding="utf-8"))
sina("hukuk yolu ize yazilmaz", not any("HUKUK" in k.upper() for k in iz), str(iz))

# --- 3b. hukuk: son yanit ve arac hata satiri (P1) ------------------------------
o = Ortam("hukuk-son")
codex_oturum(o, "cx-sonhukuk", "/proje/a", [
    cx_kullanici("SON_YANIT_HUKUK_MESAJI", 6),
    {"timestamp": ts(5), "type": "event_msg",
     "payload": {"type": "task_complete", "last_agent_message": "Bitti: /Volumes/ORNEK-DISK/ORNEK-HUKUK/dava/x.udf"}}])
codex_oturum(o, "cx-hatahukuk", "/proje/b", [
    cx_kullanici("HATA_SATIRI_HUKUK_MESAJI", 6),
    {"timestamp": ts(5), "type": "response_item",
     "payload": {"type": "function_call", "name": "exec_command", "call_id": "h1", "arguments": "{}"}},
    {"timestamp": ts(5), "type": "response_item",
     "payload": {"type": "function_call_output", "call_id": "h1",
                 "output": "{\"exit_code\":1}\nError: ÖRNEK HUKUK klasoru bulunamadi"}}])
codex_oturum(o, "cx-temiz2", "/proje/c", [cx_kullanici("TEMIZ_KALIR", 5)])
kod, m, _ = o.kos("--kuru")
sina("hukuk: son yanit izi kaydi atlatir", "SON_YANIT_HUKUK_MESAJI" not in m and "ORNEK-HUKUK" not in m, m)
sina("hukuk: hata satiri izi kaydi atlatir", "HATA_SATIRI_HUKUK_MESAJI" not in m and "ÖRNEK" not in m
     and "Atlanan hukuk kaydı: Codex 2" in m and "TEMIZ_KALIR" in m, m)

# --- 4. iz: ikinci kosu yalniz yeniyi isler ------------------------------------
o = Ortam("iz")
yol = codex_oturum(o, "cx-iz", "/proje/iz", [cx_kullanici("ILK_MESAJ", 20)])
agy_oturum(o, "agy-iz", [{"type": "USER_INPUT", "created_at": ts(20), "content": "AGY_ILK"}], calisma="/proje/agyiz")
jsonl(os.path.join(o.claude, "-proje-cliz", "cl-iz.jsonl"), [
    {"type": "user", "timestamp": ts(20), "cwd": "/proje/cliz",
     "message": {"role": "user", "content": "CLAUDE_ILK"}}])
kod, m1, _ = o.kos()
kod, m2, _ = o.kos()
sina("iz: ilk kosu isler", "ILK_MESAJ" in m1 and "AGY_ILK" in m1 and "CLAUDE_ILK" in m1, m1)
sina("iz: ikinci kosu bos", "ILK_MESAJ" not in m2 and "AGY_ILK" not in m2 and "CLAUDE_ILK" not in m2
     and "## Codex (0 oturum)" in m2 and "## Claude (0 oturum)" in m2, m2)
codex_oturum(o, "cx-iz", "/proje/iz", [cx_kullanici("YENI_MESAJ", 5)])
agy_oturum(o, "agy-iz", [{"type": "USER_INPUT", "created_at": ts(5), "content": "AGY_YENI"}])
jsonl(os.path.join(o.claude, "-proje-cliz", "cl-iz.jsonl"), [
    {"type": "user", "timestamp": ts(5), "cwd": "/proje/cliz",
     "message": {"role": "user", "content": "CLAUDE_YENI"}}])
kod, m3, _ = o.kos()
sina("iz: ucuncu kosu yalniz yeniyi isler", "YENI_MESAJ" in m3 and "ILK_MESAJ" not in m3
     and "AGY_YENI" in m3 and "AGY_ILK" not in m3 and "CLAUDE_YENI" in m3 and "CLAUDE_ILK" not in m3, m3)
kod, m4, _ = o.kos("--sifirla", "--kuru")
sina("iz: --sifirla bastan isler", "ILK_MESAJ" in m4 and "YENI_MESAJ" in m4, m4)

# --- 5. TenetBrain sinyalleri kuyruga duser -----------------------------------------
o = Ortam("sinyal")
codex_oturum(o, "cx-tenetbrain", "/Users/x/TenetBrain", [
    cx_kullanici("tenetbrain.py esitle ise yaramadi, Bearer abcdefghijklmnopqrstu ile denedim", 10)])
codex_oturum(o, "cx-baska", "/proje/baska", [cx_kullanici("bu da calismiyor", 10)])
codex_oturum(o, "cx-exec", "/Users/x/TenetBrain", [cx_kullanici("is emri: calismiyor ise duzelt", 10)],
             originator="codex_exec")
agy_oturum(o, "agy-tekrar", [
    {"type": "USER_INPUT", "created_at": ts(9), "content": "yanlış dosyaya yazdın, TENETBRAIN.md değil"},
    {"type": "USER_INPUT", "created_at": ts(8), "content": "Yanlış dosyaya yazdın, TENETBRAIN.md değil!"},
], calisma="/proje/a")
kod, m, _ = o.kos()
c = o.cagrilar()
sina("sinyal: ise yaramadi kuyrukta", any(x[0] == "hata" and "işe yaramadı" in x[1] and x[2:4] == ["--arac", "dreaming"]
                                          and "--kanit" in x and "codex:cx-tenetbrain" in x[-1] for x in c), str(c))
sina("sinyal: tekrar eden duzeltme kuyrukta", any("aynı düzeltme 2 kez" in x[1] and "agy" in x[-1] for x in c), str(c))
sina("sinyal: TenetBrain disi ve codex_exec sinyal uretmez", len(c) == 2 and not any("cx-baska" in x[-1] or "cx-exec" in x[-1]
                                                                                for x in c), str(c))
sina("sinyal: alinti maskeli ve 120 sinirli", "abcdefghijklmnopqrstu" not in m and "TenetBrain sinyalleri (2)" in m
     and all(len(x.split('"')[1]) <= 120 for x in m.splitlines() if x.startswith("- ") and "kuyrukta" in x), m)

# --- 5b. gunluk duzeltme sayaci artimli kosular arasinda korunur (P2) -----------
o = Ortam("sayac")
codex_oturum(o, "cx-say", "/Users/x/TenetBrain", [cx_kullanici("yanlış dosyaya yazdın", 20)])
kod, m1, _ = o.kos()
codex_oturum(o, "cx-say", "/Users/x/TenetBrain", [cx_kullanici("Yanlış dosyaya yazdın!", 10)])
kod, m2, _ = o.kos()
c = o.cagrilar()
sina("sayac: tek koşuda tek tekrar sinyal vermez", "TenetBrain sinyalleri (0)" in m1, m1)
sina("sayac: ikinci koşudaki tekrar sayilir", len(c) == 1 and "aynı düzeltme 2 kez" in c[0][1], str(c))
iz = json.load(open(o.iz, encoding="utf-8"))
sina("sayac: izde metin saklanmaz", "yanlış" not in json.dumps(iz, ensure_ascii=False).lower()
     and iz.get("_duzeltme", {}).get("gun") == datetime.now().strftime("%Y-%m-%d"), str(iz))
codex_oturum(o, "cx-say", "/Users/x/TenetBrain", [cx_kullanici("yanlış dosyaya yazdın", 5)])
kod, m3, _ = o.kos()
sina("sayac: ayni gun bir kez bildirilir", len(o.cagrilar()) == 1, str(o.cagrilar()))
iz = json.load(open(o.iz, encoding="utf-8"))
iz["_duzeltme"]["gun"] = "2000-01-01"
json.dump(iz, open(o.iz, "w", encoding="utf-8"))
codex_oturum(o, "cx-say", "/Users/x/TenetBrain", [cx_kullanici("yanlış dosyaya yazdın", 2)])
kod, m4, _ = o.kos()
sina("sayac: ertesi gun sifirlanir", len(o.cagrilar()) == 1 and "TenetBrain sinyalleri (0)" in m4, m4)

# --- 6. tenetbrain.py yoksa hata vermez ---------------------------------------------
o = Ortam("aracsiz", tenetbrain_araci=False)
codex_oturum(o, "cx-t", "/Users/x/TenetBrain/alt", [cx_kullanici("doktor olmadı yine", 5)])
kod, m, hata = o.kos()
sina("tenetbrain.py yoksa cikis 0 ve sinyal ciktida", kod == 0 and "tenetbrain.py yok" in m, m + hata)

# --- 7. bilinmeyen satir bicimi cokertmez --------------------------------------
o = Ortam("bozuk")
codex_oturum(o, "cx-bozuk", "/proje/bozuk", [
    "bu json degil", "[1,2,3]", "null", "\"dize\"",
    {"timestamp": ts(5), "type": "response_item", "payload": "dize-payload"},
    {"timestamp": "zaman-degil", "type": "response_item", "payload": {"type": "message", "role": "user"}},
    {"timestamp": ts(5), "type": "yeni_tur", "payload": {"type": "bilinmeyen", "x": [1]}},
    {"timestamp": ts(5), "type": "response_item", "payload": {"type": "message", "role": "user", "content": 42}},
    {"timestamp": ts(5), "type": "response_item", "payload": {"type": "function_call_output", "output": None}},
    cx_kullanici("SAGLAM_MESAJ", 4),
])
agy_oturum(o, "agy-bozuk", [
    "{{{", "[]", {"type": "PLANNER_RESPONSE", "created_at": ts(5), "tool_calls": "bozuk ( liste"},
    {"type": "TAMAMEN_YENI", "created_at": ts(5), "content": {"ic": 1}},
    {"type": "USER_INPUT", "created_at": None, "content": "zamansiz"},
    {"type": "ERROR_MESSAGE", "created_at": ts(4), "error": "API 503"},
    {"type": "USER_INPUT", "created_at": ts(4), "content": "AGY_SAGLAM"},
])
os.makedirs(os.path.join(o.beyin, "bos-klasor"))
kod, m, hata = o.kos("--kuru")
sina("bilinmeyen bicim cokertmez", kod == 0 and "SAGLAM_MESAJ" in m and "AGY_SAGLAM" in m and "API 503" in m, m + hata)

# --- 8. kaynak klasoru yoksa ----------------------------------------------------
o = Ortam("yok")
shutil.rmtree(os.path.join(o.d, "codex"))
shutil.rmtree(os.path.join(o.d, "agy"))
kod, m, hata = o.kos("--kuru")
sina("kaynak yoksa cikis 0", kod == 0 and "## Codex (0 oturum)" in m, m + hata)

shutil.rmtree(gecici, ignore_errors=True)
gecen = sum(1 for _, g in SONUC if g)
print("SONUC %d / %d" % (gecen, len(SONUC)))
sys.exit(0 if gecen == len(SONUC) else 1)
