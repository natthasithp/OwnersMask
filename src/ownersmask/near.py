"""A listed name with one slip in it, and a short name behind a title. Both look like ordinary words too, so a list of Thai words decides."""
import functools
import gzip
import re
from importlib import resources

from . import words as w

LEAST = 7                                              # letters: a shorter name is one slip away from too many words
LONG = 12                                              # a name this long does not come out of ordinary words by one slip
FAR = 12                                               # how far beyond a find the words around it are read
STARTS = ("คุณ", "พี่", "น้อง", "นาย", "นาง", "น.ส.", "เฮีย", "เจ๊", "เจ้", "ป้า", "ลุง", "khun", "k.", "mr", "ms", "miss")      # looked for first: much faster
TITLE = (r"(?:(?<!ขอบ)(?<!บุญ)(?<!พระ)คุณ|พี่|น้อง|นางสาว|น\.ส\.|นาย|นาง|เฮีย|เจ๊|เจ้|(?<!เ)ป้า|ลุง"
         r"|(?:(?<![A-Za-z])|(?<=\\[nrt]))(?:K\.|(?:Khun|Mrs?|Ms|Miss)(?![A-Za-z])\.?))")
SAME = ("ศษส", "ณน", "ฑทธฒ", "ญย", "ใไ", "ภพผ", "คฆข", "ลร", "ฉชซ", "aeiouy", "ck", "sz", "vw")      # first letters that sound the same
# parts of Thai place names in English letters that are one slip away from family names
PLACES = frozenset("thammarat ratchasima ratchathani sawankhalok suphan songkhram mukdahan sakaeo phetchabun phetchaburi chanthaburi chachoengsao".split())


@functools.lru_cache(maxsize=1)
def ordinary_words():
    """62,000 Thai words of three letters and more, from PyThaiNLP (words_th.txt, CC0), and the names of the provinces, districts and subdistricts"""
    return frozenset(gzip.decompress(resources.files("ownersmask").joinpath("thai_words.txt.gz").read_bytes()).decode().split("\n"))


def ordinary(t, a, b):
    """do whole Thai words, one behind the other, cover this place"""
    have, low = ordinary_words(), max(0, a - FAR)
    ends = set(range(low, a + 1))
    for i in range(low + 1, min(len(t), b + FAR) + 1):
        if any(j in ends and t[j:i] in have for j in range(max(low, i - 25), i)):
            if i >= b:
                return True
            ends.add(i)
    return False


def longest(t, a):
    """the end of the longest Thai word that begins here"""
    return max((i for i in range(a + 3, min(len(t), a + 25) + 1) if t[a:i] in ordinary_words()), default=a)


def one_slip(s, letter, start=False):
    """pattern: s with one letter wrong, missing, too many, or two changed over. As the first letter of the name (start), and anywhere in a
    foreign name, only a letter that sounds the same counts as wrong: another place or firm is often one letter away"""
    q = [re.escape(c) for c in s]
    out = []
    for i in range(len(q)):
        a, b = "".join(q[:i]), "".join(q[i + 1:])
        if i or not start:
            out += [a + b, a + letter + q[i] + b]
        if s[i] >= "ก" and (i or not start):
            out.append(a + letter + b)
        else:
            out += [a + "[%s]%s" % (g, b) for g in SAME if s[i] in g]
        if i + 1 < len(q):
            out.append(a + q[i + 1] + q[i] + "".join(q[i + 2:]))
        if s[i + 1:i + 2] == "์":                       # a silent letter goes with its mark
            out.append(a + "".join(q[i + 2:]))
    return "(?:%s)" % "|".join(out)


def slips(name):
    """→ (first half, second half, pattern, pattern): with one slip, one of the halves is still right"""
    thai, k = bool(w.THAI.search(name)), (len(name) + 1) // 2
    letter, a, b = "[ก-๎]" if thai else "[a-z]", name[:k], name[k:]
    p = "%s" if thai else r"(?:(?<![A-Za-z])|(?<=\\[nrt]))%s(?![A-Za-z])"
    return a, b, p % (re.escape(a) + one_slip(b, letter)), p % (one_slip(a, letter, True) + re.escape(b))


def with_slip(t, low, a, b, first, second):
    """every find of the two patterns, tried only where a right half stands; low = t in small letters, as long as t"""
    for half, p, back in ((a, first, (0,)), (b, second, (len(a) + 1, len(a), len(a) - 1, len(a) - 2))):
        at = low.find(half)
        while at >= 0:
            m = next((m for m in (p(t, at - n) for n in back if at >= n) if m), None)
            if m:
                yield m
            at = low.find(half, at + 1)


def titled(names):
    """a pattern for these names, title in front, the name = group 1"""
    names = sorted({re.escape(x) for x in names}, key=lambda x: (-len(x), x))
    return re.compile(TITLE + r"\s{0,2}(%s)(?![A-Za-zะ-ฺ็-๎])" % "|".join(names), re.I) if names else None


def behind_titles(p, t, low):
    """every find of titled() in t; low = t in small letters, as long as t"""
    for start in STARTS:
        at = low.find(start)
        while at >= 0:
            m = p.match(t, at)
            if m:
                yield m
            at = low.find(start, at + 1)
