#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
TenetBrain araclar/dreaming_on_ozet.py (TASARIM §3.1, §5.1 E8, §6.3)
----------------------------------------------------------------
Gece dreaming ajanina verilecek ham veriyi MODELSIZ ve kucuk uretir.
Kaynaklar (salt okuma): Claude (~/.claude/dreaming/tarayici.py modul olarak),
Codex (~/.codex/sessions/YYYY/AA/GG/*.jsonl), Antigravity
(~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript_full.jsonl).

Suzme: arac ciktilari atlanir (yalniz arac adi ve hata satiri kalir); kullanici
mesajlari ve asistanin son yaniti en cok 280 karakter; sir desenleri *** olur.
Hukuk: Codex ve Antigravity kaydinda calisma klasoru ya da metin hukuk izi
tasiyorsa kayit tumuyle atlanir (yalniz sayac).
Iz: kaynak ve proje basina son islenen kayit zamani (git disi json); ikinci
kosu yalniz yeniyi isler; --sifirla ile bastan.
TenetBrain sinyalleri: TenetBrain ile ilgili kayitlarda "ise yaramadi" turu ifade ya da
ayni duzeltmenin ayni gun 2+ tekrari -> tenetbrain.py hata kuyrugu.

Kullanim:
  /usr/bin/python3 ~/TenetBrain/araclar/dreaming_on_ozet.py --cikti /yol/on-ozet.md
  ... --gun 2 | --tarih 2026-12-09 | --sifirla | --kuru (iz yazmaz, kuyruga yazmaz)

Ortam (sinama icin): TENETBRAIN_CODEX_OTURUM, TENETBRAIN_AGY_BEYIN, TENETBRAIN_AGY_GECMIS,
TENETBRAIN_IZ, TENETBRAIN_KOK, TENETBRAIN_TARAYICI, TENETBRAIN_CLAUDE_PROJELER.
"""

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

EV = os.path.expanduser("~")


def _ortam(ad, varsayilan):
    d = os.environ.get(ad)
    return d if d else varsayilan


TENETBRAIN_KOK = _ortam("TENETBRAIN_KOK", os.path.join(EV, "TenetBrain"))
CODEX_OTURUM = _ortam("TENETBRAIN_CODEX_OTURUM", os.path.join(EV, ".codex", "sessions"))
AGY_BEYIN = _ortam("TENETBRAIN_AGY_BEYIN", os.path.join(EV, ".gemini", "antigravity-cli", "brain"))
AGY_GECMIS = _ortam("TENETBRAIN_AGY_GECMIS", os.path.join(os.path.dirname(AGY_BEYIN), "history.jsonl"))
IZ_YOLU = _ortam("TENETBRAIN_IZ", os.path.join(TENETBRAIN_KOK, "yedekler", "dreaming-iz.json"))
TARAYICI = _ortam("TENETBRAIN_TARAYICI", os.path.join(EV, ".claude", "dreaming", "tarayici.py"))
CLAUDE_PROJELER = os.environ.get("TENETBRAIN_CLAUDE_PROJELER")

MESAJ_SINIR = 280
ALINTI_SINIR = 120

# --- maskeleme, hukuk, sinyal desenleri -------------------------------------

# Hukuk izi ve sir maskeleme tek kaynaktan: araclar/tenetbrain_ortak.py (tenetbrain.py ve kanca ile ayni)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tenetbrain_ortak import cikis_suz, hukuk_icerik_mu, hukuk_mu, katla, maskele  # noqa: E402,F401

TENETBRAIN_IZI = re.compile(r"/TenetBrain(?:/|\b)|tenetbrain\.py|TENETBRAIN\.md|\.tenetbrain/")

ISE_YARAMADI = re.compile(
    r"i(?:ş|s)e yaramad(?:ı|i)|çal(?:ı|i)şm(?:ı|i)yor|calismiyor|yine ayn(?:ı|i)|\bolmad(?:ı|i)\b",
    re.IGNORECASE,
)

GURULTU = re.compile(
    r"<system-reminder>.*?</system-reminder>|<environment_context>.*?</environment_context>|"
    r"<user_instructions>.*?</user_instructions>|<INSTRUCTIONS>.*?</INSTRUCTIONS>|"
    r"</?USER_REQUEST>|<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>|"
    r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>",
    re.DOTALL,
)

# Kullanici rolunde gelen ama insan yazmamis bloklar (Codex)
CODEX_MAKINE = re.compile(
    r"^\s*(?:# AGENTS\.md instructions|<environment_context|<user_instructions|<INSTRUCTIONS|"
    r"<codex_delegation|<turn_aborted|<subagent|<skill)",
)

# Claude tarafinda tarayici'nin insan sandigi makine istemleri (dal sohbeti gorevi, oturum olayi)
CLAUDE_MAKINE = re.compile(
    r"^\s*(?:Background \(from the session that started this one\)|<side-sessions-event|"
    r"<ci-monitor-event|Rol:\s*TENETBRAIN|Sen `?\w+`? ajan)",
)

EXIT_KODU = re.compile(r"\"?exit_code\"?\\?\"?\s*:\s*([1-9][0-9]*)")
HATA_SATIRI = re.compile(r"(?im)^\s*(?:error|hata|fatal|traceback|[A-Za-z]*Error|[A-Za-z]*Exception)\b[^\n]*")


def kirp(s, n=MESAJ_SINIR):
    if s is None:
        return ""
    s = GURULTU.sub(" ", str(s))
    s = re.sub(r"\s+", " ", s).strip()
    s = cikis_suz(s, {"arac": "claude", "hukuk": "iz"})  # F6 tek kapi: sir + hukuk izi ('' = atilir)
    return s if len(s) <= n else s[: n - 1] + "…"


def zaman(ts):
    """ISO ya da epoch ms -> yerel datetime (tz'li); olmazsa None."""
    if ts is None or ts == "":
        return None
    try:
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts / 1000.0).astimezone()
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone()
    except Exception:
        return None


# --- iz ---------------------------------------------------------------------

def iz_oku(sifirla):
    if sifirla:
        return {}
    try:
        with open(IZ_YOLU, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def iz_yaz(iz):
    os.makedirs(os.path.dirname(IZ_YOLU), exist_ok=True)
    gecici = IZ_YOLU + ".gecici"
    with open(gecici, "w", encoding="utf-8") as fh:
        json.dump(iz, fh, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(gecici, IZ_YOLU)


def iz_zamani(iz, anahtar):
    return zaman(iz.get(anahtar))


def iz_ilerlet(iz_yeni, anahtar, zt):
    if zt is None:
        return
    eski = zaman(iz_yeni.get(anahtar))
    if eski is None or zt > eski:
        iz_yeni[anahtar] = zt.isoformat()


# --- ortak oturum ozeti ------------------------------------------------------

def bos_ozet(kaynak, kimlik, yol):
    return {
        "kaynak": kaynak, "id": kimlik, "yol": yol, "proje": None, "baslik": None,
        "ilk": None, "son": None, "mesajlar": [], "son_yanit": "", "araclar": Counter(),
        "hatalar": [], "surtunme": [], "metin_izleri": [], "kokeni": None,
        "yanitlar": [],  # asistan metinleri {zt, metin} (devral icin; dreaming kullanmaz)
        "insan": None,  # None: tum mesajlar insan sayilir; liste: yalniz bunlar
    }


def insan_mesajlari(o):
    """Sinyal icin insan yazdigi bilinen mesajlar (makine istemi sayilmaz)."""
    if o["insan"] is not None:
        return list(o["insan"])
    if o.get("kokeni") == "codex_exec":
        return []  # Claude'un yardimciya verdigi is emri: insan mesaji degil
    return [m.get("metin") or "" for m in o["mesajlar"]]


def tenetbrain_ilgili(o):
    if o["proje"] and TENETBRAIN_IZI.search(o["proje"] + "/"):
        return True
    return any(TENETBRAIN_IZI.search(m) for m in o["metin_izleri"])


# --- Codex ------------------------------------------------------------------

def _codex_icerik(icerik):
    if isinstance(icerik, str):
        return icerik
    if isinstance(icerik, list):
        return "\n".join(
            b.get("text", "") for b in icerik
            if isinstance(b, dict) and b.get("type") in ("input_text", "output_text", "text")
        )
    return ""


def _cikti_metni(cikti):
    if isinstance(cikti, str):
        return cikti
    try:
        return json.dumps(cikti, ensure_ascii=False)
    except Exception:
        return str(cikti)


def codex_dosyalari(bas):
    bulunan = []
    if not os.path.isdir(CODEX_OTURUM):
        return bulunan
    for kok, dizinler, dosyalar in os.walk(CODEX_OTURUM):
        for d in dosyalar:
            if not d.endswith(".jsonl"):
                continue
            yol = os.path.join(kok, d)
            try:
                if datetime.fromtimestamp(os.path.getmtime(yol)).astimezone() < bas:
                    continue
            except OSError:
                continue
            bulunan.append(yol)
    return sorted(bulunan)


def codex_arac_hukuk_mu(d):
    """F6 O1: Codex kayit satirinda Yargi/hukuk araci kullanimi. event_msg McpToolCall (server, tool),
    mcp_tool_call_* (invocation.server/tool), response_item function_call/custom_tool_call adi."""
    p = d.get("payload") if isinstance(d, dict) else None
    if not isinstance(p, dict):
        return False
    adlar = []
    for kap in (p, p.get("item"), p.get("invocation"), (p.get("item") or {}).get("invocation")
                if isinstance(p.get("item"), dict) else None):
        if isinstance(kap, dict):
            if kap.get("type") in ("McpToolCall", "mcp_tool_call", "mcpToolCall") or "server" in kap \
                    or kap.get("type") in ("function_call", "custom_tool_call", "local_shell_call"):
                adlar.extend(str(kap.get(k) or "") for k in ("server", "tool", "name"))
            if kap.get("type") in ("McpToolCall", "mcp_tool_call", "mcpToolCall"):
                girdi = kap.get("arguments") or kap.get("input") or ""
                adlar.append("")
                if hukuk_icerik_mu(girdi if isinstance(girdi, str) else _cikti_metni(girdi)):
                    return True
    adlar = [a for a in adlar if a]
    if hukuk_mu(*adlar):
        return True
    # F6 k5: bilinmeyen sunucu/arac adiyla hukuk aramasi (server=hukukmcp tool=karar_getir): ad parcalari
    # icerik sozlugunden ve arac adina ozgu sozcuklerden gecer
    # KararGetir, UYAPSorgu, getKarar: kucuk-buyuk ve kisaltma-sozcuk sinirlarinda bolunur
    parca = [re.sub(r"[_\-.:/]+", " ", re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", a))
             for a in adlar]
    return hukuk_icerik_mu(*parca) or any(_ARAC_HUKUK.search(katla(x)) for x in parca)


_ARAC_HUKUK = re.compile(r"\b(?:emsal|kanun|hukuk|yargi|mevzuat|ictihat|yonetmelik)(?:lar|ler|i|u)?\b"
                        r"|\bresmi gazete\b"
                        r"|\buyap\b"
                        r"|\bkarar(?:lar|lari|i)? (?:getir|ara|sorgu|sorgula|bul|listele|detay|metin|search|get|fetch)\b"
                        r"|\b(?:getir|ara|sorgula|bul|get|fetch|search) karar(?:lar|lari|i)?\b"
                        r"|\b(?:case law|court decisions?|court rulings?|legal research|statutes?|verdicts?|judgments?"
                        r"|judgements?|lawsuits?|litigation)\b")


def codex_coz(yol, bas, bit, iz):
    """Codex oturumu -> (ozet | None, 'hukuk' | None, son_zaman)."""
    kimlik = os.path.splitext(os.path.basename(yol))[0]
    m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$", kimlik)
    o = bos_ozet("codex", m.group(1) if m else kimlik, yol)
    son_zaman = None
    hukuk = False
    cagri_adi = {}
    try:
        fh = open(yol, encoding="utf-8", errors="replace")
    except Exception:
        return None, None, None
    satirlar = []
    with fh:
        for satir in fh:
            try:
                d = json.loads(satir)
            except Exception:
                continue
            if not isinstance(d, dict):
                continue
            satirlar.append(d)
            p = d.get("payload")
            if not isinstance(p, dict):
                continue
            if d.get("type") in ("session_meta", "turn_context") and p.get("cwd") and not o["proje"]:
                o["proje"] = str(p.get("cwd"))
            if d.get("type") == "session_meta":
                o["kokeni"] = p.get("originator")
                if p.get("id"):
                    o["id"] = str(p.get("id"))
            if codex_arac_hukuk_mu(d):  # F6 O1: zaman penceresinden bagimsiz, butun kayit
                hukuk = True
    if hukuk:
        return None, "hukuk", None
    if hukuk_mu(o["proje"]):
        return None, "hukuk", None
    esik = iz_zamani(iz, "codex|" + (o["proje"] or "?"))
    for d in satirlar:
        p = d.get("payload")
        if not isinstance(p, dict):
            continue
        zt = zaman(d.get("timestamp"))
        if zt is None or not (bas <= zt <= bit):
            continue
        if esik is not None and zt <= esik:
            continue
        t, pt = d.get("type"), p.get("type")
        if t == "turn_context" and p.get("cwd") and hukuk_mu(str(p.get("cwd"))):
            hukuk = True
            break
        if t == "response_item" and pt == "message":
            rol = p.get("role")
            metin = _codex_icerik(p.get("content"))
            if rol == "user":
                if not metin.strip() or CODEX_MAKINE.match(metin):
                    continue
                if hukuk_icerik_mu(metin):
                    hukuk = True
                    break
                o["metin_izleri"].append(metin[:2000])
                o["mesajlar"].append({"zt": zt, "metin": metin})
            elif rol == "assistant" and metin.strip():
                if hukuk_icerik_mu(metin):
                    hukuk = True
                    break
                o["metin_izleri"].append(metin[:500])
                o["son_yanit"] = metin
                o["yanitlar"].append({"zt": zt, "metin": metin})
            else:
                continue
        elif t == "response_item" and pt in ("function_call", "custom_tool_call", "local_shell_call"):
            ad = p.get("name") or pt
            o["araclar"][ad] += 1
            if p.get("call_id"):
                cagri_adi[p.get("call_id")] = ad
            girdi = p.get("input") or p.get("arguments") or ""
            girdi = girdi if isinstance(girdi, str) else _cikti_metni(girdi)
            if hukuk_mu(str(ad)) or hukuk_icerik_mu(girdi):  # F6 O1/O2: arac adi ve girdi icerigi
                hukuk = True
                break
            o["metin_izleri"].append(girdi[:1000])
        elif t == "response_item" and pt in ("function_call_output", "custom_tool_call_output"):
            # arac ciktisi atlanir: yalniz hata satiri
            govde = _cikti_metni(p.get("output"))
            ek = EXIT_KODU.search(govde)
            if ek:
                ad = p.get("name") or cagri_adi.get(p.get("call_id"), "arac")
                hs = HATA_SATIRI.search(govde.replace("\\n", "\n"))
                if hs and hukuk_mu(hs.group(0)):
                    hukuk = True
                    break
                ayrinti = kirp(hs.group(0), 140) if hs else ""
                o["hatalar"].append(kirp("{}: exit {} {}".format(ad, ek.group(1), ayrinti), 180))
                if hs and ISE_YARAMADI.search(hs.group(0)):
                    o["metin_izleri"].append(hs.group(0)[:300])
        elif t == "event_msg" and pt == "turn_aborted":
            o["hatalar"].append("tur yarida kesildi")
        elif t == "event_msg" and pt == "task_complete" and p.get("last_agent_message"):
            son_metin = str(p.get("last_agent_message"))
            if hukuk_icerik_mu(son_metin):
                hukuk = True
                break
            o["son_yanit"] = son_metin
        else:
            continue
        son_zaman = zt if son_zaman is None or zt > son_zaman else son_zaman
        if o["ilk"] is None or zt < o["ilk"]:
            o["ilk"] = zt
        if o["son"] is None or zt > o["son"]:
            o["son"] = zt
    if hukuk:
        return None, "hukuk", None
    if son_zaman is None:
        return None, None, None
    return o, None, son_zaman


# --- Antigravity --------------------------------------------------------------

def agy_calisma_klasorleri():
    harita = {}
    try:
        with open(AGY_GECMIS, encoding="utf-8", errors="replace") as fh:
            for satir in fh:
                try:
                    d = json.loads(satir)
                except Exception:
                    continue
                if isinstance(d, dict) and d.get("conversationId") and d.get("workspace"):
                    harita[str(d["conversationId"])] = str(d["workspace"])
    except Exception:
        pass
    return harita


def agy_dosyalari(bas):
    bulunan = []
    if not os.path.isdir(AGY_BEYIN):
        return bulunan
    for ad in sorted(os.listdir(AGY_BEYIN)):
        gunluk = os.path.join(AGY_BEYIN, ad, ".system_generated", "logs")
        yol = None
        for aday in ("transcript_full.jsonl", "transcript.jsonl"):
            if os.path.isfile(os.path.join(gunluk, aday)):
                yol = os.path.join(gunluk, aday)
                break
        if not yol:
            continue
        try:
            if datetime.fromtimestamp(os.path.getmtime(yol)).astimezone() < bas:
                continue
        except OSError:
            continue
        bulunan.append((ad, yol))
    return bulunan


def _agy_araclar(ham):
    if isinstance(ham, list):
        liste = ham
    elif isinstance(ham, str) and ham.strip():
        try:
            liste = ast.literal_eval(ham)
        except Exception:
            try:
                liste = json.loads(ham)
            except Exception:
                return [(a, "") for a in re.findall(r"'name':\s*'([\w\-\.]+)'", ham)], ham
    else:
        return [], ""
    sonuc = []
    if isinstance(liste, list):
        for c in liste:
            if isinstance(c, dict):
                sonuc.append((str(c.get("name", "?")), c.get("args")))
    return sonuc, ham if isinstance(ham, str) else _cikti_metni(ham)


def agy_coz(kimlik, yol, bas, bit, iz, klasorler):
    o = bos_ozet("agy", kimlik, yol)
    o["proje"] = klasorler.get(kimlik)
    satirlar = []
    try:
        with open(yol, encoding="utf-8", errors="replace") as fh:
            for satir in fh:
                try:
                    d = json.loads(satir)
                except Exception:
                    continue
                if isinstance(d, dict):
                    satirlar.append(d)
    except Exception:
        return None, None, None
    if not o["proje"]:
        for d in satirlar:
            if d.get("type") == "PLANNER_RESPONSE":
                cagrilar, _ = _agy_araclar(d.get("tool_calls"))
                for _, args in cagrilar:
                    if isinstance(args, dict):
                        for k in ("Cwd", "cwd", "WorkingDirectory", "workspace"):
                            if isinstance(args.get(k), str) and args.get(k).startswith("/"):
                                o["proje"] = args.get(k)
                                break
                    if o["proje"]:
                        break
            if o["proje"]:
                break
    if hukuk_mu(o["proje"]):
        return None, "hukuk", None
    esik = iz_zamani(iz, "agy|" + (o["proje"] or "agy:" + kimlik))
    son_zaman = None
    for d in satirlar:
        zt = zaman(d.get("created_at"))
        if zt is None or not (bas <= zt <= bit):
            continue
        if esik is not None and zt <= esik:
            continue
        t = d.get("type")
        if t == "USER_INPUT":
            metin = str(d.get("content") or "")
            if hukuk_icerik_mu(metin):
                return None, "hukuk", None
            if not metin.strip():
                continue
            o["metin_izleri"].append(metin[:2000])
            o["mesajlar"].append({"zt": zt, "metin": metin})
        elif t == "PLANNER_RESPONSE":
            metin = str(d.get("content") or "")
            cagrilar, ham = _agy_araclar(d.get("tool_calls"))
            if hukuk_icerik_mu(metin) or hukuk_mu(ham):
                return None, "hukuk", None
            for ad, _ in cagrilar:
                o["araclar"][ad] += 1
            if ham:
                o["metin_izleri"].append(ham[:1000])
            if metin.strip():
                o["son_yanit"] = metin
                o["metin_izleri"].append(metin[:500])
                o["yanitlar"].append({"zt": zt, "metin": metin})
        elif t == "ERROR_MESSAGE":
            hata = str(d.get("error") or d.get("content") or "hata")
            if hukuk_mu(hata):
                return None, "hukuk", None
            o["hatalar"].append(kirp(hata, 180))
        else:
            # GENERIC (arac ciktisi), SYSTEM_MESSAGE ve bilinmeyen tur atlanir
            continue
        son_zaman = zt if son_zaman is None or zt > son_zaman else son_zaman
        if o["ilk"] is None or zt < o["ilk"]:
            o["ilk"] = zt
        if o["son"] is None or zt > o["son"]:
            o["son"] = zt
    if son_zaman is None:
        return None, None, None
    return o, None, son_zaman


# --- Claude (tarayici.py modul olarak) ---------------------------------------

def tarayici_yukle():
    if not os.path.isfile(TARAYICI):
        return None
    try:
        spec = importlib.util.spec_from_file_location("dreaming_tarayici", TARAYICI)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:
        return None
    if CLAUDE_PROJELER:
        mod.PROJELER = CLAUDE_PROJELER
    return mod


def _claude_son_yanit(yol, bas, bit):
    son = ""
    try:
        with open(yol, encoding="utf-8", errors="replace") as fh:
            for satir in fh:
                if '"assistant"' not in satir:
                    continue
                try:
                    d = json.loads(satir)
                except Exception:
                    continue
                if d.get("type") != "assistant" or d.get("isSidechain"):
                    continue
                zt = zaman(d.get("timestamp"))
                if zt is None or not (bas <= zt <= bit):
                    continue
                m = d.get("message") or {}
                ic = m.get("content")
                if isinstance(ic, list):
                    t = "\n".join(b.get("text", "") for b in ic
                                  if isinstance(b, dict) and b.get("type") == "text")
                    if t.strip():
                        son = t
    except Exception:
        pass
    return son


def claude_tara(tar, bas, bit, iz):
    """tarayici.oturum_coz ile oturumlari cozer; proje izine gore pencereyi daraltir."""
    sonuc = []
    for yol in tar.oturum_dosyalari():
        try:
            if datetime.fromtimestamp(os.path.getmtime(yol)).astimezone() < bas:
                continue
        except OSError:
            continue
        try:
            t = tar.oturum_coz(yol, bas, bit)
        except Exception:
            continue
        if not t:
            continue
        anahtar = "claude|" + (t.get("proje") or "?")
        esik = iz_zamani(iz, anahtar)
        bas_o = bas
        if esik is not None and esik >= bas:
            bas_o = esik + timedelta(microseconds=1)
            if bas_o > bit:
                continue
            try:
                t = tar.oturum_coz(yol, bas_o, bit)
            except Exception:
                continue
            if not t:
                continue
        if t.get("kendi"):
            continue
        if any(hukuk_icerik_mu(k.get("metin", "")) for k in t.get("kullanici_mesajlari", [])):
            continue  # hukuk isi icerigi: oturum ozete girmez (supheli metin gizlenir)
        o = bos_ozet("claude", t["id"], yol)
        o["proje"] = t.get("proje")
        o["baslik"] = t.get("baslik") or t.get("ajan_adi")
        o["ilk"], o["son"] = t.get("p_ilk"), t.get("p_son")
        o["kokeni"] = t.get("kaynak")
        o["alt_ajan"] = t.get("alt_ajan")
        for k in t.get("kullanici_mesajlari", []):
            o["mesajlar"].append({"saat": k.get("saat", ""), "metin": k.get("metin", "")})
            o["metin_izleri"].append(k.get("metin", ""))
        o["surtunme"] = [k.get("metin", "") for k in t.get("surtunme", [])]
        # tarayici yalniz insan istemini surtunme sayar; dal sohbeti gorevini yine de ayikla
        o["insan"] = [x for x in o["surtunme"] if not CLAUDE_MAKINE.match(x)]
        o["surtunme"] = list(o["insan"])
        o["araclar"] = Counter(t.get("araclar", {}))
        o["hatalar"] = list(dict.fromkeys(t.get("arac_hatalari", [])))
        o["yazilan"] = len(t.get("yazilan_dosyalar", {}))
        o["metin_izleri"].extend(list(t.get("yazilan_dosyalar", {}).keys())[:50])
        o["metin_izleri"].extend(t.get("calistirilan_komutlar", [])[:50])
        o["kesinti"] = t.get("kesinti", 0)
        o["son_yanit"] = _claude_son_yanit(yol, bas_o, bit)
        if hukuk_icerik_mu(o["son_yanit"]):
            continue
        sonuc.append((o, anahtar))
    return sonuc


# --- TenetBrain sinyalleri --------------------------------------------------------

def _duzeltme_anahtari(metin):
    s = metin.lower()
    s = re.sub(r"[0-9]+", "#", s)
    s = re.sub(r"[^\wçğıöşü# ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:80]


def sinyal_topla(ozetler, surtunme_mu, gunluk=None, bugun=None):
    """TenetBrain ile ilgili ozetlerden sinyal listesi: (tur, kaynak, kimlik, alinti).
    gunluk: izdeki bugunun duzeltme sayaci {ozet_hash: {"n", "s", "k"}}; artimli
    kosular arasinda tekrar sayisini korur, yerinde guncellenir (metin saklanmaz)."""
    if gunluk is None:
        gunluk = {}
    sinyaller = []
    gorulen = set()
    tekrar = defaultdict(list)
    for o in ozetler:
        if not tenetbrain_ilgili(o):
            continue
        # 1) "ise yaramadi" turu ifade: kullanici mesaji ya da arac hatasi
        insan = insan_mesajlari(o)
        adaylar = insan + list(o["hatalar"])
        for metin in adaylar:
            m = ISE_YARAMADI.search(metin or "")
            if not m:
                continue
            anahtar = ("ise-yaramadi", o["kaynak"], o["id"])
            if anahtar in gorulen:
                break
            gorulen.add(anahtar)
            sinyaller.append(("işe yaramadı sinyali", o["kaynak"], o["id"], kirp(metin, ALINTI_SINIR)))
            break
        # 2) ayni duzeltmenin ayni gun 2+ tekrari
        insan_kume = set(insan)
        for msj in o["mesajlar"]:
            metin = msj.get("metin") or ""
            if not metin or metin not in insan_kume:
                continue
            duzeltme = (o["kaynak"] == "claude") or (surtunme_mu is not None and surtunme_mu(metin))
            if not duzeltme:
                continue
            gun = msj["zt"].strftime("%Y-%m-%d") if msj.get("zt") else (
                o["ilk"].strftime("%Y-%m-%d") if o["ilk"] else "?")
            tekrar[(gun, _duzeltme_anahtari(metin))].append((o["kaynak"], o["id"], metin))
    for (gun, ozu), liste in sorted(tekrar.items()):
        if not ozu:
            continue
        kaynak, kimlik, metin = liste[0]
        kimlikler = list(dict.fromkeys(x[1] for x in liste))
        onceki = {"n": 0, "s": False, "k": []}
        anahtar = hashlib.sha1(ozu.encode("utf-8")).hexdigest()[:16]
        if gun == bugun:
            onceki = gunluk.get(anahtar) or onceki
        toplam = int(onceki.get("n", 0)) + len(liste)
        tum_kimlik = list(dict.fromkeys(list(onceki.get("k", [])) + kimlikler))[:10]
        bildirildi = bool(onceki.get("s"))
        if toplam >= 2 and not bildirildi:
            sinyaller.append(("aynı düzeltme {} kez ({})".format(toplam, gun), kaynak,
                              ",".join(tum_kimlik), kirp(metin, ALINTI_SINIR)))
            bildirildi = True
        if gun == bugun:
            gunluk[anahtar] = {"n": toplam, "s": bildirildi, "k": tum_kimlik}
    return sinyaller


def kuyruga_yaz(sinyaller):
    """tenetbrain.py hata cagirir. Arac yoksa ya da hata verirse durum metni doner, istisna atmaz."""
    arac = os.path.join(TENETBRAIN_KOK, "araclar", "tenetbrain.py")
    if not os.path.isfile(arac):
        return ["kuyruğa yazılamadı: tenetbrain.py yok"] * len(sinyaller)
    durumlar = []
    for tur, kaynak, kimlik, alinti in sinyaller:
        belirti = "dreaming: {} ({})".format(tur, kaynak)
        ozlu = belirti + ": " + " ".join((alinti or "").split())[:100] if alinti else belirti  # hata 23
        kanit = "{}:{}".format(kaynak, kimlik)[:200]
        try:
            for b in dict.fromkeys((ozlu, belirti)):  # alinti suzgecten gecmezse yalniz tur ve sayi yazilir
                r = subprocess.run(
                    [sys.executable, arac, "hata", b, "--arac", "dreaming", "--kanit", kanit],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    timeout=30,
                )
                if r.returncode == 0:
                    break
            durumlar.append("kuyrukta" if r.returncode == 0 else "kuyruk hatası (çıkış {})".format(r.returncode))
        except Exception as e:
            durumlar.append("kuyruk hatası ({})".format(type(e).__name__))
    return durumlar


# --- cikti ------------------------------------------------------------------

def _saat(o, m=None):
    if m is not None:
        if m.get("zt"):
            return m["zt"].strftime("%H:%M")
        return m.get("saat", "")
    return o["ilk"].strftime("%d.%m %H:%M") if o["ilk"] else "?"


def ozet_yaz(y, o, mesaj_tavani=8):
    # Claude'un yardimciya verdigi is emri oturumlari (codex_exec) cok sayida ve
    # makine istemli: tek mesaj, kisa son yanit.
    kisa = o.get("kokeni") == "codex_exec"
    if kisa:
        mesaj_tavani = 1
    baslik = kirp(o.get("baslik") or "", 80) or "(başlıksız)"
    sure = ""
    if o["ilk"] and o["son"]:
        sure = ", {} dk".format(int((o["son"] - o["ilk"]).total_seconds() // 60))
    etiket = ""
    if o.get("kokeni") and o["kokeni"] not in ("insan",):
        etiket = " [{}]".format(o["kokeni"])
    y("### {} `{}`{}\n".format(baslik, str(o["id"])[:8], etiket))
    y("- {}{} · {} mesaj".format(_saat(o), sure, len(o["mesajlar"])))
    if o.get("proje"):
        y(" · `{}`".format(kirp(o["proje"], 90)))
    y("\n")
    for m in o["mesajlar"][:mesaj_tavani]:
        y("- [{}] {}\n".format(_saat(o, m), kirp(m.get("metin"), 140 if kisa else MESAJ_SINIR)))
    if len(o["mesajlar"]) > mesaj_tavani:
        y("- …(+{} mesaj)\n".format(len(o["mesajlar"]) - mesaj_tavani))
    if o.get("surtunme"):
        y("- ⚠ sürtünme: " + " | ".join(kirp(s, 140) for s in o["surtunme"][:3]) + "\n")
    if o.get("kesinti"):
        y("- kesinti: {}\n".format(o["kesinti"]))
    if o["hatalar"]:
        y("- hata ({}): ".format(len(o["hatalar"])) + " | ".join(
            kirp(h, 140) for h in list(dict.fromkeys(o["hatalar"]))[:3]) + "\n")
    if o["araclar"]:
        y("- araç: " + ", ".join("{}×{}".format(k, v)
                                 for k, v in o["araclar"].most_common(3 if kisa else 6)) + "\n")
    if o.get("yazilan"):
        y("- yazılan dosya: {}\n".format(o["yazilan"]))
    if o.get("son_yanit"):
        y("- son yanıt: {}\n".format(kirp(o["son_yanit"], 140 if kisa else MESAJ_SINIR)))
    y("\n")


def main(argv=None):
    p = argparse.ArgumentParser(description="Dreaming icin modelsiz on ozet (Claude, Codex, Antigravity).")
    p.add_argument("--gun", type=int, default=1, help="son N gun (varsayilan 1: bugun; ogleden once dun de dahil)")
    p.add_argument("--tarih", help="YYYY-AA-GG: yalniz o gun")
    p.add_argument("--cikti", help="Markdown cikti dosyasi (yoksa ekrana)")
    p.add_argument("--sifirla", action="store_true", help="izi yok say, bastan isle")
    p.add_argument("--kuru", action="store_true", help="iz yazma, kuyruga yazma (olcum)")
    a = p.parse_args(argv)

    simdi = datetime.now().astimezone()
    if a.tarih:
        g = datetime.strptime(a.tarih, "%Y-%m-%d").replace(tzinfo=simdi.tzinfo)
        bas, bit = g, g + timedelta(days=1)
    else:
        # hata 15: gece yarisindan sonra kosan tur dunu de kapsar (ogleden once bir gun geriden baslar)
        geri = max(a.gun, 1) - 1 + (1 if simdi.hour < 12 else 0)
        bas = (simdi - timedelta(days=geri)).replace(hour=0, minute=0, second=0, microsecond=0)
        bit = simdi

    iz = iz_oku(a.sifirla)
    iz_yeni = dict(iz)
    sayac = Counter()

    # Claude
    tar = tarayici_yukle()
    claude = []
    if tar is not None:
        for o, anahtar in claude_tara(tar, bas, bit, iz):
            claude.append(o)
            iz_ilerlet(iz_yeni, anahtar, o["son"])
    surtunme_mu = getattr(tar, "surtunme_mu", None) if tar is not None else None

    # Codex
    codex = []
    for yol in codex_dosyalari(bas):
        o, neden, son = codex_coz(yol, bas, bit, iz)
        if neden == "hukuk":
            sayac["codex_hukuk"] += 1
            continue
        if o:
            codex.append(o)
            iz_ilerlet(iz_yeni, "codex|" + (o["proje"] or "?"), son)

    # Antigravity
    agy = []
    klasorler = agy_calisma_klasorleri()
    for kimlik, yol in agy_dosyalari(bas):
        o, neden, son = agy_coz(kimlik, yol, bas, bit, iz, klasorler)
        if neden == "hukuk":
            sayac["agy_hukuk"] += 1
            continue
        if o:
            agy.append(o)
            iz_ilerlet(iz_yeni, "agy|" + (o["proje"] or "agy:" + kimlik), son)

    # Sinyaller (hukuk kayitlari zaten disarida)
    # Gunluk duzeltme sayaci: gun anahtarli, ertesi gun sifirlanir
    bugun = simdi.strftime("%Y-%m-%d")
    eski = iz.get("_duzeltme") if isinstance(iz.get("_duzeltme"), dict) else {}
    gunluk = dict(eski.get("sayac") or {}) if eski.get("gun") == bugun else {}
    sinyaller = sinyal_topla(claude + codex + agy, surtunme_mu, gunluk, bugun)
    iz_yeni["_duzeltme"] = {"gun": bugun, "sayac": gunluk}
    if a.kuru:
        durumlar = ["kuru koşu: kuyruğa yazılmadı"] * len(sinyaller)
    else:
        durumlar = kuyruga_yaz(sinyaller)

    parcalar = []
    y = parcalar.append
    y("# DREAMING ÖN ÖZET (modelsiz)\n\n")
    y("- Pencere: {} → {}\n".format(bas.strftime("%d.%m.%Y %H:%M"), bit.strftime("%d.%m.%Y %H:%M")))
    y("- Kurallar: araç çıktısı atlandı, mesaj ≤{} karakter, sırlar ***, hukuk kaydı atlandı\n\n".format(MESAJ_SINIR))

    for ad, liste, tavan in (("Claude", claude, 6), ("Codex", codex, 4), ("Antigravity", agy, 4)):
        y("## {} ({} oturum)\n\n".format(ad, len(liste)))
        if ad == "Claude" and tar is None:
            y("_tarayici.py yüklenemedi_\n\n")
        for o in sorted(liste, key=lambda o: o["ilk"] or simdi):
            parca = []
            ozet_yaz(parca.append, o, tavan)
            y("".join(parca))

    y("## TenetBrain sinyalleri ({})\n\n".format(len(sinyaller)))
    for (tur, kaynak, kimlik, alinti), durum in zip(sinyaller, durumlar):
        y("- {} · {} `{}` · \"{}\" · {}\n".format(tur, kaynak, kimlik[:60], alinti, durum))
    if not sinyaller:
        y("- yok\n")
    y("\n")

    govde = "".join(parcalar)
    son = ("## Sayaçlar\n\n- Oturum: Claude {}, Codex {}, Antigravity {}\n"
           "- Atlanan hukuk kaydı: Codex {}, Antigravity {}\n"
           "- Boyut: {} bayt\n").format(
        len(claude), len(codex), len(agy), sayac["codex_hukuk"], sayac["agy_hukuk"],
        len(govde.encode("utf-8")))
    metin = govde + son
    # F6 son kapi: hukuk izli satir kalmissa atilir, sirlar maskelenir (satir bazinda; ozet butun kalir)
    metin = "".join(s for s in metin.splitlines(True) if not hukuk_mu(s))
    metin = maskele(metin)

    if a.cikti:
        d = os.path.dirname(os.path.abspath(a.cikti))
        os.makedirs(d, exist_ok=True)
        with open(a.cikti, "w", encoding="utf-8") as fh:
            fh.write(metin)
        print("Yazıldı: {} ({} bayt; Claude {}, Codex {}, Antigravity {}; hukuk atlandı {}; sinyal {})".format(
            a.cikti, len(metin.encode("utf-8")), len(claude), len(codex), len(agy),
            sayac["codex_hukuk"] + sayac["agy_hukuk"], len(sinyaller)))
    else:
        sys.stdout.write(metin)

    if not a.kuru:
        iz_yaz(iz_yeni)
    return 0


if __name__ == "__main__":
    sys.exit(main())
