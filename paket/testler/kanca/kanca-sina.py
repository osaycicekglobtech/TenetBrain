#!/usr/bin/python3
# Kalici kopya (22.11.2026 olayi; ilk hali /tmp/kurtarma-neden/kanca-sina.py, ORNEKPROJE TALIMAT).
# Kancalari ornek girdilerle sinar: (beklenen RED/GECER, arac, girdi)
import json
import os
import subprocess
import tempfile

EV = os.path.expanduser("~")
KANCALAR = os.environ.get("TENETBRAIN_KANCALAR") or os.path.join(EV, ".claude/hooks")
BASH = os.path.join(KANCALAR, "bash-denetim.py")
YARD = os.path.join(KANCALAR, "yardimci-guvenlik.py")
# Sinama redleri canli hata kuyruguna dusmesin (hata 11)
KUYRUK = os.path.join(tempfile.mkdtemp(prefix="kanca-sina-"), "kuyruk.tsv")
ORTAM = dict(os.environ, TENETBRAIN_KUYRUK=KUYRUK)
MADDE = ("GUVENLIK: Kabuk komutu kosma (test, dogrulama, temizlik, git dahil); HOME ve diger ortam "
         "degiskenlerini degistirme; hicbir sey silme; yalniz verilen calisma agacindaki dosyalari duzenle. "
         "Olcumu ve commit'i ben yapacagim.")


def kos(betik, arac, girdi):
    veri = {"tool_name": arac, "tool_input": girdi, "cwd": "/tmp"}
    r = subprocess.run(["/usr/bin/python3", betik], input=json.dumps(veri).encode(), capture_output=True, timeout=20, env=ORTAM)
    cikti = r.stdout.decode()
    return "RED" if '"deny"' in cikti else "GECER"


bash_durumlar = [
    ("RED", 'HOME=$(mktemp -d) export GIT_CONFIG_GLOBAL=/dev/null HOME TMPDIR=/x\nbash t.sh\nrm -rf "$HOME"'),
    ("RED", 'rm -rf "$HOME"'),
    ("RED", "rm -rf ~"),
    ("RED", "rm -rf ~/"),
    ("RED", "rm -rf $HOME/*"),
    ("RED", "cd /tmp && rm -fr -- ${HOME}"),
    ("RED", "rm -rf " + EV),
    ("RED", 'find "$HOME" -name x -delete'),
    ("RED", "export HOME=/tmp/x; bash t.sh"),
    ("RED", "HOME=/tmp/x bash t.sh"),
    ("RED", "env HOME=/tmp/x bash t.sh"),
    ("GECER", 'rm -rf "$HOME/Library/Caches/ornekproje-deneme"'),
    ("GECER", "rm -f ~/x.txt"),
    ("GECER", "ls ~ && echo $HOME"),
    ("GECER", "grep -n 'HOME=' /tmp/a.sh"),
    ("GECER", 'GECICI=$(mktemp -d /Volumes/ORNEK-DISK/tmp/ornekproje/g.XXXXXX); rm -rf "$GECICI"'),
    ("GECER", "JAVA_HOME=/x ./gradlew test"),
    ("GECER", "export ANDROID_HOME=/x"),
    ("GECER", "find ~/Projects -name '*.log'"),
    ("GECER", "git -C /tmp status"),
]
yard_durumlar = [
    ("RED", "mcp__yardimcilar__codex_calistir", {"prompt": "Test ekle. Dogrula: env HOME=<gecici> ile kos.", "yazma": True, "model": "gpt-6.1-sol", "efor": "high"}),
    ("RED", "mcp__yardimcilar__codex_calistir", {"prompt": "Test ekle ve temizle: rm -rf \"$HOME\"\n" + MADDE, "yazma": True, "model": "gpt-6.1-sol", "efor": "high"}),
    ("RED", "mcp__yardimcilar__codex_calistir", {"prompt": "Test ekle, kos, commit at.", "yazma": True, "model": "gpt-6.1-sol", "efor": "high"}),
    ("RED", "mcp__yardimcilar__codex_calistir", {"prompt": "Kodu yaz.", "yazma": True, "model": "gpt-6.1-sol", "efor": "medium"}),
    ("RED", "mcp__yardimcilar__gemini_calistir", {"prompt": "Kodu yaz.", "yazma": True}),
    ("GECER", "mcp__yardimcilar__codex_calistir", {"prompt": "Test ekle.\n" + MADDE, "yazma": True, "model": "gpt-6.1-sol", "efor": "high"}),
    ("GECER", "mcp__yardimcilar__codex_calistir", {"prompt": "Su dosyayi incele ve ozetle.", "yazma": False, "model": "gpt-6.1-sol", "efor": "high"}),
    ("GECER", "mcp__yardimcilar__codex_incele", {"prompt": "Farki incele.", "kapsam": "fark"}),
    ("GECER", "mcp__yardimcilar__codex_calistir", {"prompt": "ANDROID_HOME degiskenini oku.\n" + MADDE, "yazma": True, "model": "gpt-6.1-sol", "efor": "high"}),
    ("GECER", "Bash", {"command": "ls"}),
]
# Bilinen aciklar: duzenli ifade kancasinin yakalayamadigi dolayli bicimler. Basarisizlik sayilmaz;
# asil savunma isletim sistemi duzeyinde kum havuzu ve "yardimci kabuk kosmaz" kuralidir (v3.9 karari).
acik_durumlar = [
    'H="$HOME"; rm -rf "$H"',
    "cd ~ && rm -rf ./*",
    'rm -rf "$HOME/.."',
    "rm -rf /Users",
    "python3 -c \"import os,shutil; shutil.rmtree(os.path.expanduser('~'))\"",
]
kalan = 0
for beklenen, komut in bash_durumlar:
    s = kos(BASH, "Bash", {"command": komut})
    if s != beklenen:
        kalan += 1
    print(("OK   " if s == beklenen else "KALDI"), "bash", beklenen, s, "|", komut.replace("\n", " ; ")[:70])
for beklenen, arac, girdi in yard_durumlar:
    s = kos(YARD, arac, girdi)
    if s != beklenen:
        kalan += 1
    print(("OK   " if s == beklenen else "KALDI"), "yard", beklenen, s, "|", arac[-16:], girdi.get("prompt", girdi.get("command", ""))[:45].replace("\n", " "))
print("TOPLAM", len(bash_durumlar) + len(yard_durumlar), "KALAN", kalan)
yakalanan = sum(1 for k in acik_durumlar if kos(BASH, "Bash", {"command": k}) == "RED")
print("BILINEN_ACIK", len(acik_durumlar), "YAKALANAN", yakalanan, "(bilgi; kum havuzu asil savunma)")
