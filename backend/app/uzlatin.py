"""Har qanday o'zbekcha yozuvni (kirill, yangi lotin) amaldagi lotinga keltiradi: o‘, g‘, sh, ch."""
import re
import unicodedata

CYR = dict(zip("абвгджзийклмнопрстуфхқҳэыі", "abvgdjziyklmnoprstufxqheii"))
CYR.update({"ё": "yo", "ю": "yu", "я": "ya", "ч": "ch", "ш": "sh", "щ": "sh", "ў": "o‘", "ғ": "g‘", "ь": "", "ъ": "’"})
NEW = {"ş": "sh", "ș": "sh", "ç": "ch", "ğ": "g‘", "ḡ": "g‘", "ǵ": "g‘",
       "õ": "o‘", "ö": "o‘", "ŏ": "o‘", "ō": "o‘", "ó": "o‘"}
MAP = {**CYR, **NEW}
VOWELS = "аеёиоуўэюяыaeiou"


def _convert(m: re.Match) -> str:
    word = m.group(0)
    low = word.lower()
    if len(low) != len(word):  # İ kabi harflar uzunlikni o'zgartiradi
        return word
    out = []
    for i, ch in enumerate(low):
        prev, nxt = low[i - 1:i], low[i + 1:i + 2]
        if ch == "е":
            new = "ye" if not prev or prev in VOWELS + "ъь" else "e"
        elif ch == "ц":
            new = "ts" if prev and prev in VOWELS and nxt and nxt in VOWELS else "s"
        elif ch == "ъ" and nxt == "е":  # объект -> obyekt
            new = ""
        elif ch == "я" and prev == "т" and low[i:i + 3] == "ябр":  # сентябрь -> sentabr
            new = "a"
        elif ch == "ҳ" and prev == "с":  # Исҳоқ -> Is’hoq
            new = "’h"
        else:
            new = MAP.get(ch)
        if new is None:
            out.append(word[i])
        elif word[i].isupper():
            caps = word[i + 1:i + 2].isupper() or (not nxt and word[i - 1:i].isupper())
            out.append(new.upper() if caps else new[:1].upper() + new[1:])
        else:
            out.append(new)
    return "".join(out)


def to_latin(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text or ""))
    text = re.sub(r"[^\W\d_]+", _convert, text)
    text = re.sub(r"(?<=[oOgG])['`´‘’ʻʼ]", "‘", text)
    return re.sub(r"(?<=[^\W\d_])['`´‘ʻʼ](?=[^\W\d_])",
                  lambda m: "‘" if text[m.start() - 1] in "oOgG" else "’", text)
