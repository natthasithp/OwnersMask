"""Counts the real values before and after. On purpose it shares no list and no pattern with the masker (words.py, mask.py): a counter built on the same
matching says 0 wherever the masker is blind. It reads the real values itself, from the untouched dumps."""
import collections
import re

from . import dump
from .learn import own_of, split

STRICT = ("address with a house number", "mobile of a contact", "landline of a contact", "tax or bank number", "mail of a contact", "id")
FORM = re.compile(r"บริษัท|จำกัด|\(?มหาชน\)?|ห้างหุ้นส่วน(?:สามัญ)?|หจก\.?|บจก\.?|สำนักงานใหญ่|\(\s*\)|\b(?:co|ltd|limited|company|inc|corp|corporation|llc|gmbh|bv|pte|plc)\b\.?,?"
                  r"|^(?:นางสาว|นาย|นาง|คุณ|น\.ส\.|พี่|mr|mrs|ms)\.?\s*", re.I)
MAIL = re.compile(r"[a-z0-9][a-z0-9._+-]*@[a-z0-9-]+(?:\.[a-z0-9-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+?66|0)(?:[ .()–-]{0,2}\d){8,10}(?!\d)")
NUMBER = re.compile(r"(?<!\d)\d(?:[ -]?\d){9,19}(?!\d)")
GROUPS = {"name": ("firm", "person", "sender", "name"), "first name": ("first",), "address with a house number": ("address", "place"), "phone": ("phone",),
          "tax or bank number": ("number",), "mail of a contact": ("mail",)}


def flat(t):
    """as one reads it: written-out letters and line breaks opened, one blank between words, small letters"""
    t = re.sub(r"\\+u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), t)
    t = re.sub("[\u00ad\u200c-\u200f\u2060\ufeff]", "", t)
    return re.sub(r"[\s\u200b]+", " ", re.sub(r"\\+[nrt]", " ", t)).lower()


def core(v):
    return flat(FORM.sub(" ", v)).strip(" ,.()-\"'")


def bare_digits(s):
    return re.sub(r"\D", "", s)


def national(s):
    d = bare_digits(s)
    return (d[2:] if d.startswith("66") and len(d) >= 10 else d).lstrip("0")


def is_letter(c):
    return c.isascii() and c.isalpha()


def standing(word, text):
    """does it stand in the text, and not only inside a longer foreign word"""
    i = text.find(word)
    while i >= 0:
        j = i + len(word)
        if not (is_letter(word[0]) and i and is_letter(text[i - 1]) or is_letter(word[-1]) and is_letter(text[j:j + 1])):
            return True
        i = text.find(word, j)
    return False


class Check:
    def __init__(self, files, st):
        """files = the untouched dumps"""
        want = collections.defaultdict(list)
        for kind, fields in st["fields"].items():
            for f in fields:
                want[split(f)[0]].append((split(f)[1], kind))
        raw, ours, held = collections.defaultdict(set), collections.defaultdict(set), []
        rows_of = st.get("own_rows", {})
        links = {split(r["in"])[0] for r in rows_of.values()}
        for path in files:
            for line, table, columns, rows, copy in dump.lines(path, lambda t: t in want or t in links):
                for row in rows or ():
                    rec = {c: dump.value(line[slice(*s)], copy) for (c, _), s in zip(columns, row, strict=True)}
                    for t, r in rows_of.items():
                        if split(r["in"])[0] == table and all(rec.get(k) == v for k, v in r["where"].items()):
                            ours[t].add(rec[split(r["in"])[1]])
                    held += [(table, k, rec[c], rec.get(rows_of[table]["key"]) if table in rows_of else None) for c, k in want.get(table, ()) if rec.get(c)]
        for table, kind, v, key in held:
            raw["own_address" if key in ours[table] and kind in ("address", "place") else kind].add(v)
        raw["name"] |= set(st.get("names", ()))
        own = own_of(st, raw)
        own_name = re.compile("|".join(re.escape(x) for x in own.get("names", ())) or r"(?!)", re.I)
        own_mail = {x.lower() for x in own.get("mails", ())}
        own_num = {national(x) for x in (*own.get("numbers", ()), *own.get("phones", ()))}
        got = {g: {v for k in ks for v in raw[k] if not own_name.search(v)} for g, ks in GROUPS.items()}
        home = {flat(v).strip() for v in raw["own_address"]}
        phones = {national(p) for v in got["phone"] for p in re.split(r"[,/;]|ต่อ|ext", v)} - own_num
        phones = {x for x in phones if 8 <= len(x) <= 11}
        mobiles = {x for x in phones if len(x) == 9 and x[0] in "689"}
        names = {x for x in map(core, got["name"]) if len(x) >= 6 and "@" not in x}
        self.text_kinds = {"name": names, "first name": {x for x in map(core, got["first name"]) if len(x) >= 5} - names,
                           "address with a house number": {x for x in (flat(v).strip() for v in got["address with a house number"])
                                                           if len(x) >= 8 and re.search(r"\d", x) and re.search(r"[a-zก-๙]", x)} - home}
        self.found_kinds = {"mobile of a contact": (PHONE, national, mobiles), "landline of a contact": (PHONE, national, phones - mobiles),
                            "tax or bank number": (NUMBER, bare_digits, {x for x in map(bare_digits, got["tax or bank number"]) if len(x) >= 9 and national(x) not in own_num}),
                            "mail of a contact": (MAIL, str, {m for v in got["mail of a contact"] for m in MAIL.findall(v.lower())
                                                              if m not in own_mail and not m.partition("@")[2].endswith(tuple(own.get("domains", ())) or "\0")})}
        self.id = re.compile("|".join([r"(?<![0-9a-zA-Z])[UCR][0-9a-f]{32}(?![0-9a-f])", *own.get("id_patterns", ())]))
        self.ids = None                                # every id in the untouched dumps
        self.quiet = {x.lower() for x in (*own.get("everyday", ()), *own.get("services", ()), *own.get("common_words", ()))}

    def count(self, files):
        """{kind: (the real values still there, lines with one)}; the first call must be the untouched dumps"""
        found, n, ids = collections.defaultdict(set), collections.Counter(), set()
        left = {k: set(v) for k, v in self.text_kinds.items()}
        for path in files:
            with open(path, encoding="utf-8", errors="replace") as fh:
                block = []
                for line in fh:
                    seen = {m.group() for m in self.id.finditer(line)}
                    ids |= seen
                    seen &= self.ids if self.ids is not None else seen
                    if seen:
                        found["id"] |= seen
                        n["id"] += 1
                    line = flat(line)
                    for k, (rx, norm, real) in self.found_kinds.items():
                        here = {norm(x) for x in rx.findall(line)} & real
                        if here:
                            found[k] |= here
                            n[k] += 1
                    block.append(line)
                    if len(block) == 3000:
                        self._texts(block, left, found, n)
                        block = []
                self._texts(block, left, found, n)
        if self.ids is None:
            self.ids = ids
        return {k: (found[k], n[k]) for k in (*self.text_kinds, *self.found_kinds, "id")}

    @staticmethod
    def _texts(block, left, found, n):
        whole = "\n".join(block)
        for k, values in left.items():
            hit = {v for v in values if v in whole}
            if hit:
                for line in block:
                    here = {v for v in hit if standing(v, line)}
                    if here:
                        found[k] |= here
                        n[k] += 1

    def named(self, found):
        """names left that you did not call everyday words"""
        return {k: {x for x in v[0] if x not in self.quiet} for k, v in found.items() if k in ("name", "first name")}


def table(before, after):
    out = ["%-30s %18s %18s" % ("real values (lines with one)", "before", "after")]
    for k in before:
        out.append("%-30s %18s %18s" % (k, *("%d (%d)" % (len(x[k][0]), x[k][1]) for x in (before, after))))
    return "\n".join(out)
