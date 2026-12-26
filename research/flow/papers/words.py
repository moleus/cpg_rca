"""Java code and reports as lists of words, the way the three text methods of this folder describe it: keywords and stop words out, compound names split, Porter stems.

Stop words: the English list of NLTK (named by Pathidea; BugLocator does not name its list; BLUiR used the list of Indri).
Stemmer: M. F. Porter, An algorithm for suffix stripping, Program 14(3), 1980, with the two later changes of the author's own program (bli, logi). BLUiR used Krovetz
and reports no significant difference to Porter (its Table III).
"""

import re
from functools import lru_cache

KEYWORDS = frozenset("""abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for goto if implements import
instanceof int interface long native new package private protected public return short static strictfp super switch synchronized this throw throws transient try void volatile while
true false null""".split())
STOP = frozenset("""i me my myself we our ours ourselves you your yours yourself yourselves he him his himself she her hers herself it its itself they them their theirs themselves
what which who whom this that these those am is are was were be been being have has had having do does did doing a an the and but if or because as until while of at by for with
about against between into through during before after above below to from up down in out on off over under again further then once here there when where why how all any both each
few more most other some such no nor not only own same so than too very s t can will just don should now d ll m o re ve y ain aren couldn didn doesn hadn hasn haven isn ma mightn
mustn needn shan shouldn wasn weren won wouldn""".split())
LEXEMES = re.compile(r"""(?P<comment>//[^\n]*|/\*.*?\*/)|(?P<string>\"\"\".*?\"\"\"|"(?:\\.|[^"\\\n])*")|(?P<char>'(?:\\.|[^'\\\n])+')|(?P<name>[A-Za-z_$][\w$]*)|\d[\w.]*""", re.S)
PART = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
NAME = re.compile(r"[A-Za-z_$][\w$]*")


def lex(code):
    """Names, texts of the literals, comments. Keywords are left out."""
    names, strings, comments = [], [], []
    for m in LEXEMES.finditer(code):
        if m.lastgroup == "name":
            if m.group() not in KEYWORDS:
                names.append(m.group())
        elif m.lastgroup == "string":
            strings.append(re.sub(r"\\[a-z\"\\]", " ", m.group()))
        elif m.lastgroup == "comment":
            comments.append(m.group())
    return names, strings, comments


@lru_cache(None)
def split(name, whole=False):
    """Stems of the parts of a name; with whole also the name as it is, when it has several parts."""
    parts = PART.findall(name)
    out = [stem(p.lower()) for p in parts if len(p) > 1 and p.lower() not in STOP]
    return out + [stem(name.lower())] if whole and len(parts) > 1 else out


def of_text(text, whole=False):
    return [w for n in NAME.findall(text) for w in split(n, whole)]


def of_code(code):
    """Every word of a piece of code: names, literals, comments."""
    names, strings, comments = lex(code)
    return [w for n in names for w in split(n)] + [w for t in strings + comments for w in of_text(t)]


# ---------- Porter ----------
def _consonant(w, i):
    return w[i] not in "aeiou" and (w[i] != "y" or i == 0 or not _consonant(w, i - 1))


def _measure(w):
    kinds = "".join("c" if _consonant(w, i) else "v" for i in range(len(w)))
    return len(re.findall(r"v+c+", kinds))


def _vowel(w):
    return any(not _consonant(w, i) for i in range(len(w)))


def _double(w):
    return len(w) > 1 and w[-1] == w[-2] and _consonant(w, len(w) - 1)


def _cvc(w):
    return len(w) > 2 and _consonant(w, len(w) - 3) and not _consonant(w, len(w) - 2) and _consonant(w, len(w) - 1) and w[-1] not in "wxy"


STEP2 = [x.split(":") for x in """ational:ate tional:tion enci:ence anci:ance izer:ize bli:ble alli:al entli:ent eli:e ousli:ous ization:ize ation:ate ator:ate alism:al iveness:ive
fulness:ful ousness:ous aliti:al iviti:ive biliti:ble logi:log""".split()]
STEP3 = [x.split(":") for x in "icate:ic ative: alize:al iciti:ic ical:ic ful: ness:".split()]
STEP4 = "al ance ence er ic able ible ant ement ment ent ion ou ism ate iti ous ive ize".split()
MEMO = {}


def _replace(w, rules):
    for end, new in sorted(rules, key=lambda r: -len(r[0])):
        if w.endswith(end):
            return w[:-len(end)] + new if _measure(w[:-len(end)]) > 0 else w
    return w


def stem(w):
    if w not in MEMO:
        MEMO[w] = _stem(w)
    return MEMO[w]


def _stem(w):
    if len(w) < 3 or not w.isascii():
        return w
    if w.endswith("sses") or w.endswith("ies"):
        w = w[:-2]
    elif w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    if w.endswith("eed"):
        w = w[:-1] if _measure(w[:-3]) > 0 else w
    else:
        cut = 2 if w.endswith("ed") else 3 if w.endswith("ing") else 0
        if cut and _vowel(w[:-cut]):
            w = w[:-cut]
            if w.endswith(("at", "bl", "iz")):
                w += "e"
            elif _double(w) and w[-1] not in "lsz":
                w = w[:-1]
            elif _measure(w) == 1 and _cvc(w):
                w += "e"
    if w.endswith("y") and _vowel(w[:-1]):
        w = w[:-1] + "i"
    w = _replace(_replace(w, STEP2), STEP3)
    for end in sorted(STEP4, key=len, reverse=True):
        if w.endswith(end):
            base = w[:-len(end)]
            if _measure(base) > 1 and (end != "ion" or base[-1:] in ("s", "t")):
                w = base
            break
    if w.endswith("e") and (_measure(w[:-1]) > 1 or _measure(w[:-1]) == 1 and not _cvc(w[:-1])):
        w = w[:-1]
    return w[:-1] if _double(w) and w[-1] == "l" and _measure(w) > 1 else w
