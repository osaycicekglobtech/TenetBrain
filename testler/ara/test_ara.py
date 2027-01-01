#!/usr/bin/python3
"""F4 arama sinamalari: araclar/ara.py ve araclar/kanca_ara.py.
Calistir: /usr/bin/python3 ~/TenetBrain/testler/ara/test_ara.py
Sahte TenetBrain koku ve sahte Claude kayitlari gecici klasorde kurulur (TENETBRAIN_KOK, TENETBRAIN_CLAUDE_KAYIT); HOME degismez.
Cikti: her dusen sinama icin "DUSTU <ad>: ..." satiri, sonda "SONUC gecen / hepsi"."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ARAC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "araclar")
ARAC = os.path.realpath(ARAC)
sys.path.insert(0, ARAC)
import ara as A  # noqa: E402

gecici = tempfile.mkdtemp(prefix="tenetbrain-ara-")
KOK = os.path.join(gecici, "TenetBrain")
KAYIT = os.path.join(gecici, "projects")
os.makedirs(os.path.join(KOK, "kurallar"))
os.makedirs(os.path.join(KOK, "bilgi"))
os.makedirs(KAYIT)
os.environ["TENETBRAIN_KOK"] = KOK
os.environ["TENETBRAIN_CLAUDE_KAYIT"] = KAYIT

GENEL = """# TenetBrain genel kurallar
> Aciklama notu: kural degil.

## Davranis
- iOS simülatör iznini kullanıcı başındayken iste; ret gelirse tekrarlama, `xcrun simctl boot` ile simülatörü aç. [k:9 · 21.11]
- Push öncesi `git ls-files | grep -iE '\\.env|\\.pem|\\.key'` boş olmalı; `.gitignore`'a `.env*` yaz. [k:2 · 09.12]
- Ağır işi (tam suit, paketleme, xcodebuild) AGIR-IS-SIRASI.md SIMDI satırıyla sırayla yap; bitince SIMDI'yi BOŞ yap. [k:12 · 09.12]
- Hukuk işi açıldıysa önce /Volumes/ORNEK-DISK/ORNEK-HUKUK/CLAUDE.md dosyasını oku; dilekçe kuralları orada. [k:1 · 09.12]
- TALİMAT ~200 mesajda ya da bağlam %60'ta devir notu yazar, ardılını kendisi açar. [k:97 · 09.12]
- Bellek dosyasını günlük gibi büyütme, durum özeti tut.
  Eskisini sil; bu satır maddenin devamıdır.

## Ortam
Bu makinede poppler yok. PDF için fitz kullan,
çıplak python3 içinde fitz yok.

Node sürümü v24; nvm ile gelir.
"""

GIZLI = """---
gizlilik: ozel
---
- Gizli simülatör kuralı: bu satır asla aramaya gelmemeli.
"""

ESKI = """---
yerine_gecti: genel.md
tarih: 01.12.2026
---
- Eski simülatör kuralı: yerine geçildi, aramaya gelmemeli.
"""

UZUN = "- " + " ".join(["uzunkural%d" % i for i in range(40)]) + " anahtarsozcuk anahtarsozcuk anahtarsozcuk\n"


def yaz(ad, metin, klasor="kurallar"):
    with open(os.path.join(KOK, klasor, ad), "w", encoding="utf-8") as f:
        f.write(metin)


yaz("genel.md", GENEL)
yaz("gizli.md", GIZLI)
yaz("eski.md", ESKI)
yaz("kanitlar.md", "- 09.12 · simülatör iznini · kanıt oturum x\n")
yaz("ortam.md", "# Bilgi\n- Sunucu adı tenetbrain-sunucu; yedekler gece alınır.\n", "bilgi")

hata = 0
toplam = 0


def sina(ad, kosul, ayrinti=""):
    global hata, toplam
    toplam += 1
    if not kosul:
        hata += 1
        print("DUSTU %s: %s" % (ad, ayrinti))


def kanca(veri, ortam=None):
    env = dict(os.environ)
    env.update(ortam or {})
    t0 = time.time()
    p = subprocess.run(["/usr/bin/python3", os.path.join(ARAC, "kanca_ara.py")], input=veri,
                       capture_output=True, text=True, env=env)
    return p, time.time() - t0


def main():
    # 1. bolme
    bloklar = A.bol(GENEL, "kurallar/genel.md")
    metinler = [b["metin"] for b in bloklar]
    sina("bolme-madde", any(m.startswith("iOS simülatör") for m in metinler), metinler[:2])
    sina("bolme-devam", any("maddenin devamıdır" in m and m.startswith("Bellek") for m in metinler))
    sina("bolme-paragraf", any(m.startswith("Bu makinede poppler") and "fitz yok" in m for m in metinler))
    sina("bolme-ikinci-paragraf", any(m.startswith("Node sürümü") for m in metinler))
    sina("bolme-not-disi", not any("Aciklama notu" in m for m in metinler))
    sina("bolme-kimlik", len(set(b["kimlik"] for b in bloklar)) == len(bloklar)
         and bloklar[0]["kimlik"].startswith("kurallar/genel.md#1#"))

    # 2. hukuk blogu dizinde yok, sira numarasi korunur
    sina("hukuk-blok-disi", not any("ORNEK-HUKUK" in m for m in metinler))
    sina("hukuk-sira-korunur", [b["sira"] for b in bloklar if b["metin"].startswith("TALİMAT")] == [5])

    # 3. gizlilik ve yerine_gecti disi; kanitlar.md disi
    sina("gizli-dosya", A.bol(GIZLI, "kurallar/gizli.md") == [])
    sina("yerine-gecti", A.bol(ESKI, "kurallar/eski.md") == [])
    s = A.ara("simülatör kuralı")
    sina("gizli-aramada-yok", "Gizli" not in s and "Eski simülatör" not in s and "kanıt oturum" not in s, s)

    # 4. puan sirasi
    for sorgu, beklenen in [("simülatör aç", "iOS simülatör"), ("push öncesi ne yapayım", "Push öncesi"),
                            ("ağır iş sırası", "Ağır işi"), ("devir notu", "TALİMAT ~200"),
                            ("pdf okuyacağım", "Bu makinede poppler"), ("sunucu yedek", "Sunucu adı")]:
        s = A.ara(sorgu)
        ilk = s.split("\n")[0] if s else ""
        sina("sira:" + sorgu, beklenen in ilk, ilk[:80])
    s = A.ara("simülatör aç")
    sina("bicim", s.startswith("[kaynak:kurallar/genel.md#1] "), s[:60])
    sina("bilgi-kaynak", "[kaynak:bilgi/ortam.md#1]" in A.ara("sunucu yedek"))

    # 5. hukuk sorgusu bos
    sina("hukuk-sorgu", A.ara("dilekçe yaz") == "")
    sina("hukuk-sorgu-uyap", A.ara("UYAP evrak simülatör") == "")

    # 6. esik alti bos
    sina("esik-bos", A.ara("zürafa kutup ayısı") == "")
    sina("bos-sorgu", A.ara("   ") == "" and A.ara("ve ile bir") == "")

    # 7. tavan
    for t in (1500, 300, 120):
        s = A.ara("simülatör push ağır devir bellek pdf node", tavan=t)
        sina("tavan:%d" % t, 0 < len(s) <= t, len(s))
    yaz("uzun.md", UZUN)
    s = A.ara("anahtarsozcuk", tavan=200)
    sina("tavan-kirpma", 0 < len(s) <= 200 and s.endswith("…"), len(s))

    # 8. oturum defteri
    s1 = A.ara("simülatör aç", oturum="otur-1")
    s2 = A.ara("simülatör aç", oturum="otur-1")
    s3 = A.ara("simülatör aç", oturum="otur-2")
    sina("defter-ilk", "iOS simülatör" in s1)
    sina("defter-tekrar-yok", "iOS simülatör" not in s2, s2[:80])
    sina("defter-baska-oturum", "iOS simülatör" in s3)
    defter = os.path.join(KOK, "yedekler", "ara-defter")
    sina("defter-dosya", os.path.isfile(os.path.join(defter, "otur-1.json")))
    # 2 gunden eski defter sonraki kosuda Cop'e
    eski = os.path.join(defter, "eski-oturum.json")
    with open(eski, "w") as f:
        f.write('{"bloklar": {}}')
    os.utime(eski, (time.time() - 3 * 86400,) * 2)
    A.ara("node sürümü", oturum="otur-3")
    sina("defter-temizlik", not os.path.exists(eski))

    # 9. onbellek yenilenmesi
    onb = os.path.join(KOK, "yedekler", "ara-dizin.json")
    sina("onbellek-var", os.path.isfile(onb))
    sina("yeni-kural-once-yok", A.ara("kuantumkedi") == "")
    yaz("yeni.md", "- Kuantumkedi kuralı: yeni eklenen satır.\n")
    sina("onbellek-yeni-dosya", "Kuantumkedi" in A.ara("kuantumkedi"))
    yol = os.path.join(KOK, "kurallar", "yeni.md")
    yaz("yeni.md", "- Kuantumkedi kuralı değişti: ikinci sürüm metni.\n")
    os.utime(yol, (time.time() + 5,) * 2)
    sina("onbellek-mtime", "ikinci sürüm" in A.ara("kuantumkedi"))
    # 9a. disari-yok blok goreli esikten once elenir (F10 codex_incele P2)
    yaz("disariyok.md", "---\ngizlilik: disari-yok\n---\n- Zebrakuş mavikedi zebrakuş mavikedi zebrakuş mavikedi zebrakuş mavikedi.\n")
    yaz("zebra.md", "- Zebrakuş notu: genel bir kural satırı, zebrakuş burada iki kez geçer ve başka bilgi taşır.\n")
    sorgu = "zebrakuş mavikedi"
    puanlar = A.puanla(A.dizin_yukle(), sorgu)
    sina("disariyok-tepe-ham", len(puanlar) == 1 and puanlar[0][1]["dosya"].endswith("disariyok.md"),
         [(round(p_, 2), b_["dosya"]) for p_, b_ in puanlar])
    sc = A.ara(sorgu, arac="codex")
    sina("disariyok-codex-esik-once", "Zebrakuş notu" in sc and "mavikedi" not in sc, sc[:120])
    sina("disariyok-claude-gorur", "mavikedi" in A.ara(sorgu, arac="claude"))
    # 9b. onbellekte sir ham durmaz (codex_incele P2)
    yaz("sirli.md", "- Sirlikedi kuralı: api_key=sk-test1234567890abcdefABCDEF bu satırda.\n")
    A.ara("sirlikedi")
    with open(onb, encoding="utf-8") as f:
        icerik = f.read()
    sina("onbellek-sir-maskeli", "sk-test1234567890abcdefABCDEF" not in icerik and "Sirlikedi" in icerik)

    # 10. kanca: bicim, sure, hukuk, bozuk girdi
    p, sure = kanca(json.dumps({"prompt": "simülatörü açıp test et", "session_id": "kanca-1", "cwd": "/x"}))
    try:
        v = json.loads(p.stdout)
        ek = v["hookSpecificOutput"]["additionalContext"]
        ok = v["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit" and \
            ek.startswith("TenetBrain kural hatırlatması:\n[kaynak:") and len(ek) <= 1200 + 40
    except Exception as e:
        ok, ek = False, str(e)
    sina("kanca-json", ok and p.returncode == 0, p.stdout[:120])
    sina("kanca-sure", sure < 0.5, round(sure, 3))
    p, _ = kanca(json.dumps({"prompt": "simülatörü açıp test et", "session_id": "kanca-1", "cwd": "/x"}))
    sina("kanca-tekrar-yok", "iOS simülatör" not in p.stdout and p.returncode == 0, p.stdout[:80])
    p, _ = kanca(json.dumps({"prompt": "simülatör aç", "session_id": "k2",
                             "cwd": "/Volumes/ORNEK-DISK/ORNEK-HUKUK/dosya"}))
    sina("kanca-hukuk-cwd", p.stdout == "" and p.returncode == 0, p.stdout[:80])
    p, _ = kanca("bozuk {json")
    sina("kanca-bozuk", p.stdout == "" and p.returncode == 0, p.stderr[-120:])
    p, _ = kanca(json.dumps({"prompt": "simülatör aç", "session_id": "k3"}), {"TENETBRAIN_KOK": "/yok/olan/kok"})
    sina("kanca-kok-yok", p.returncode == 0 and p.stdout == "", p.stderr[-120:])

    # 11. olc: sahte kayitla sayim
    kul = os.path.join(defter, "kullanim.jsonl")
    if os.path.exists(kul):
        os.remove(kul)
    simdi = time.time()

    def girdi(oturum, kaynak, metin, z):
        with open(kul, "a", encoding="utf-8") as f:
            f.write(json.dumps({"z": z, "oturum": oturum, "blok": kaynak, "kaynak": kaynak,
                                "metin": metin}, ensure_ascii=False) + "\n")

    def kayit(klasor, oturum, kayitlar):
        d = os.path.join(KAYIT, klasor)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, oturum + ".jsonl"), "w", encoding="utf-8") as f:
            for k in kayitlar:
                f.write(json.dumps(k, ensure_ascii=False) + "\n")

    def iso(z):
        return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(z)) + ".123Z"

    def asistan(z, metin, cwd="/Users/x/TenetBrain"):
        return {"type": "assistant", "cwd": cwd, "timestamp": iso(z),
                "message": {"role": "assistant", "content": [{"type": "text", "text": metin}]}}

    kural = "Ağır işi tam suit paketleme xcodebuild sırası ile SIMDI satırıyla sırayla yap"
    girdi("o-a", "kurallar/genel.md#3", kural, simdi - 3600)          # parca ile kullanildi
    girdi("o-a", "kurallar/genel.md#1", "simülatör iznini iste", simdi - 3600)  # kaynak yolu ile
    girdi("o-b", "kurallar/genel.md#2", "Push öncesi git ls-files boş olmalı yaz", simdi - 3600)  # kullanilmadi
    girdi("o-c", "kurallar/genel.md#5", "devir notu yazar ardılını açar ve sürer", simdi - 3600)  # once soylendi
    girdi("o-h", "kurallar/genel.md#5", "devir notu", simdi - 3600)    # hukuk oturumu: sayilmaz
    girdi("o-e", "kurallar/genel.md#2", "Push öncesi", simdi - 10 * 86400)  # pencere disi
    girdi("o-y", "kurallar/genel.md#2", "Push öncesi", simdi - 3600)   # kaydi yok: sayilmaz
    kayit("-Users-x-TenetBrain", "o-a", [
        asistan(simdi - 4000, "eski mesaj: kurallar/genel.md#1"),
        asistan(simdi - 3000, "Simdi agir isi tam suit paketleme xcodebuild sirasi ile SIMDI satiriyla bekliyorum"),
        asistan(simdi - 2000, "kurala gore kurallar/genel.md#1 uyarinca izni istiyorum")])
    kayit("-Users-x-TenetBrain", "o-b", [asistan(simdi - 3000, "push yaptim")])
    kayit("-Users-x-TenetBrain", "o-c", [asistan(simdi - 4000, "devir notu yazar ardilini acar ve surer"),
                                    asistan(simdi - 3000, "tamam")])
    kayit("-Users-x-hukuk", "o-h", [asistan(simdi - 3000, "devir notu", cwd="/Volumes/ORNEK-DISK/ORNEK-HUKUK")])
    n, m, satir = A.olc(7)
    sina("olc-sayim", (n, m) == (4, 2), satir)
    sina("olc-bicim", satir.startswith("verilen 4, kullanilan 2, oran %50"), satir)
    p = subprocess.run(["/usr/bin/python3", os.path.join(ARAC, "ara.py"), "olc", "--gun", "7"],
                       capture_output=True, text=True)
    sina("olc-komut", p.returncode == 0 and p.stdout.startswith("verilen 4"), p.stdout + p.stderr[-100:])

    # 12. komut satiri arama
    p = subprocess.run(["/usr/bin/python3", os.path.join(ARAC, "ara.py"), "simülatör aç", "--tavan", "300"],
                       capture_output=True, text=True)
    sina("komut-ara", p.returncode == 0 and p.stdout.startswith("[kaynak:") and len(p.stdout.strip()) <= 300,
         p.stdout[:80] + p.stderr[-100:])

    shutil.rmtree(gecici, ignore_errors=True)
    print("SONUC", toplam - hata, "/", toplam)
    sys.exit(1 if hata else 0)


if __name__ == "__main__":
    main()
