#!/usr/bin/python3
# PreToolUse/Bash kancasi: tekrarlayan kabuk hatalarini komut calismadan durdurur.
# Beklenmeyen her durumda sessizce gecer; kanca hicbir zaman isi kilitlememeli.
import glob
import json
import os
import re
import subprocess
import sys

ISARET = "bolum-commit-yasak"


def dirnaksiz(komut):
    """Tirnak ici metni ve heredoc govdesini atar; kalan, kabugun acacagi kisimdir."""
    govde = re.split(r"<<-?\s*['\"]?\w+", komut, maxsplit=1)[0]
    cikti = []
    durum = None
    i = 0
    while i < len(govde):
        c = govde[i]
        if durum:
            if c == "\\" and durum == '"':
                i += 2
                continue
            if c == durum:
                durum = None
            i += 1
            continue
        if c == "\\":
            i += 2
            continue
        if c in "'\"":
            durum = c
            cikti.append("Q")
            i += 1
            continue
        cikti.append(c)
        i += 1
    return "".join(cikti)


def cipla_python(komut, cwd):
    if not re.search(r"(^|[\s;&|(])python3(\.\d+)?\s", komut):
        return None
    if re.search(r"\b(fitz|cv2)\b", komut):
        return "fitz/cv2"
    m = re.search(r"(^|[\s;&|(])python3(\.\d+)?\s+([^\s;&|]+\.py)\b", komut)
    if m:
        yol = os.path.join(cwd or "", os.path.expanduser(m.group(3).strip("'\"")))
        try:
            with open(yol, encoding="utf-8", errors="ignore") as f:
                if re.search(r"^\s*(import|from)\s+(fitz|cv2)\b", f.read(200000), re.M):
                    return "betik fitz/cv2 kullaniyor"
        except OSError:
            return None
    return None


def joker_hatasi(acik, cwd):
    if re.search(r"(^|[\s;&|(])echo\s+=", acik):
        return "`echo =====` zsh'ta dusuyor; ayirici icin `echo '-----'` yaz."
    m = re.search(r"--(include|exclude|exclude-dir)=[^\s]*[*?\[]", acik)
    if m:
        return "`--%s=` degerindeki joker tirnaksiz; `--%s=\"*.ts\"` gibi tirnakla." % (
            m.group(1),
            m.group(1),
        )
    if re.search(r"https?:[^\s]*[?*]", acik):
        return "Tirnaksiz URL icindeki `?` zsh'ta joker sayiliyor; adresi tirnakla."
    # cd varsa kelimeler baska dizine gore acilir, o zaman tahmin yurutme.
    if re.search(r"(^|[\s;&|(])(cd|pushd)\s", acik) or not cwd or not os.path.isdir(cwd):
        return None
    if re.search(r"(^|[\s;&|(])(setopt|set|noglob)\s", acik):
        return None
    for kelime in re.split(r"[\s;&|()<>]+", acik):
        if not re.search(r"[*?]", kelime):
            continue
        if re.search(r"[=$`{}\\Q]|\*\*", kelime) or kelime.startswith("-"):
            continue
        desen = os.path.expanduser(kelime)
        if not os.path.isabs(desen):
            desen = os.path.join(glob.escape(cwd), desen)
        if not glob.glob(desen):
            return (
                "`%s` hicbir dosyayla eslesmiyor; zsh komutu `no matches found` ile "
                "dusurur. Yolu dogrula ya da `find` kullan ya da deseni tirnakla." % kelime
            )
    return None


EV = os.path.expanduser("~").rstrip("/")
_EV_HEDEF = r"[\"']?(?:\$HOME|\$\{HOME\}|~|" + re.escape(EV) + r")[\"']?/?(?:\*|\.\*)?[\"']?(?=\s|;|&|\||\)|`|$)"
EV_RM = re.compile(r"(^|[\s;&|(`])rm\s+(?:-[A-Za-z]+\s+)*(?:--\s+)?" + _EV_HEDEF)
EV_FIND = re.compile(r"(^|[\s;&|(`])find\s+" + _EV_HEDEF + r"[^|;&]*\s-delete\b")
HOME_ATAMA = re.compile(r"(^|[\s;&|(`])(?:export\s+|env\s+|local\s+|declare\s+(?:-\w+\s+)*|typeset\s+(?:-\w+\s+)*)?HOME=")


def ev_dizini_tehlikesi(komut, acik):
    """22.11.2026 olayi: `HOME=$(mktemp -d) export ... HOME` + `rm -rf "$HOME"` ev dizinini sildi."""
    if EV_RM.search(komut) or EV_FIND.search(komut):
        return (
            "bu komut ev dizininin KENDISINI silmeyi hedefliyor (rm/find hedefi $HOME ya da ~). "
            "Asla kosulmaz. Gecici klasoru ayri adli degiskende tut, silmeden once onekini dogrula."
        )
    if HOME_ATAMA.search(acik):
        return (
            "HOME yeniden atanamaz (22.11.2026: `HOME=$(mktemp -d) export ... HOME` satirindan sonra "
            "`rm -rf \"$HOME\"` gercek ev dizinini sildi). Yalitim icin urun kodu yolu acik bir degiskenden "
            "okusun ya da gecici klasoru baska adli degiskende tut."
        )
    return None


def commit_yasak(acik, cwd):
    if not re.search(r"(^|[\s;&|(])git(\s+-\S+(\s+\S+)?)*\s+commit\b", acik) or not cwd:
        return False
    try:
        cikti = subprocess.check_output(
            ["git", "-C", cwd, "rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
            universal_newlines=True,
            timeout=3,
        ).split("\n")
    except (OSError, subprocess.SubprocessError):
        return False
    if len(cikti) < 2:
        return False
    ana = os.path.dirname(cikti[0].rstrip("/"))
    agac = cikti[1]
    if os.path.realpath(ana) == os.path.realpath(agac):
        return False
    return os.path.exists(os.path.join(ana, ".claude", ISARET))


def main():
    veri = json.load(sys.stdin)
    if veri.get("tool_name") != "Bash":
        return
    komut = (veri.get("tool_input") or {}).get("command") or ""
    cwd = veri.get("cwd") or ""
    acik = dirnaksiz(komut)
    sebep = None
    bulgu = cipla_python(komut, cwd)
    if bulgu:
        sebep = "Ciplak `python3` bu makinede %s bulamiyor; tam yol kullan: `/usr/bin/python3`." % bulgu
    if not sebep:
        sebep = ev_dizini_tehlikesi(komut, acik)
    if not sebep:
        sebep = joker_hatasi(acik, cwd)
    if not sebep and commit_yasak(acik, cwd):
        sebep = "Bu projede bolum oturumu commit atmaz; isi bitince ENTEGRASYON'a bildir ve bekle."
    if sebep:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from tenetbrain_ortak import kuyruga_yaz
            kuyruga_yaz("bash-denetim", sebep)
        except Exception:
            pass
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": "bash-denetim kancasi: " + sebep,
                    }
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
