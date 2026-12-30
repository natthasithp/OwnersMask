"""Text in, the same text with made-up names, addresses and numbers out. The same real value always gives the same made-up one."""
import functools
import hashlib
import hmac
import json
import re
from urllib.parse import quote, unquote_plus

from . import near
from . import words as w

KINDS = ("firm", "person", "first", "nick", "sender", "name", "place", "address", "own_address", "mail", "contact_mail", "phone", "number", "id")
SENDER = 2                                             # exact, and only with its words apart: a trade site writes to you too, and its name stands in addresses
PERCENT = re.compile(r"(?<![^\s\"'<>\\])[^\s\"'<>\\]*%[0-9A-Fa-f]{2}[^\s\"'<>\\]*")      # only from where a stretch begins: from every letter of a packed picture it took minutes


def runs(t):
    """the stretches of written-out letters → (start, end, the text they stand for, their backslashes)"""
    done = 0
    for m in w.ESCAPED.finditer(t):
        a = max(done, m.start() - 30)                  # the plain letters in front belong to it too: Somsak \\u0e17...
        a += re.search(w.BEFORE % re.escape(m.group(1)), t[a:m.start()]).start(1)
        s, done = t[a:m.end()].replace(m.group(1), "\\"), m.end()
        yield a, done, json.loads('"%s"' % re.sub(r"(\\[nrt])", r"\\\1", s)), m.group(1)      # a line break stays the two characters \\n


@functools.lru_cache(maxsize=None)
def pattern(source, flags):
    """built only when its first word is in a text: a check of a small change does not wait for all of them"""
    return re.compile(source, flags)


def closed(t, slashes):
    """… and back; a quote or a line break that came as a code goes back as a code, or it would end the value it stands in"""
    def code(m):
        return slashes + m.group(1) if m.group(1) else "".join(slashes + "u%04x" % int.from_bytes(b, "big") for b in _pairs(m.group()))
    return re.sub(r'\\([nrt])|[^ -~]|["\\]', code, t)


def _pairs(c):
    """a character as the one or two codes that JSON writes for it"""
    b = c.encode("utf-16-be", "surrogatepass")
    return b[:2], *([b[2:]] if b[2:] else [])


class Mask:
    """known = lists of real values by kind (KINDS) · own = the "own" part of settings.json · key = 32 or more secret bytes
    secrets = an object whose text() hides passwords and keys, such as ownerssecret's Masker"""

    def __init__(self, known, own=None, key=b"", secrets=None):
        if len(key) < 32:
            raise ValueError("the key must be 32 bytes or longer")
        known, own = {**dict.fromkeys(KINDS, ()), **known}, own or {}
        self.secrets = secrets
        self.key = hashlib.sha256(b"ownersmask" + key).digest()
        self.common = w.COMMON | {x.lower() for x in own.get("common_words", ())}
        self.everyday = frozenset(own.get("everyday", ()))
        self.public = (*w.PUBLIC, *own.get("public_starts", ()))
        self.lead = (*w.LEAD, *own.get("leading_words", ()))
        self.services = frozenset(x.lower() for x in own.get("services", ()))
        self.nobody = re.compile("|".join([w.NOBODY.pattern, *own.get("nobody_patterns", ())]), re.I)
        self.own_name = re.compile("|".join(re.escape(x) for x in own.get("names", ())) or r"(?!)", re.I)
        self.keep_mail = frozenset(x.lower() for x in own.get("mails", ()))
        self.own_domain = tuple(x.lower() for x in own.get("domains", ()))
        self.machine = re.compile("|".join([w.MACHINE.pattern, *(r"^%s\b" % re.escape(x) for x in own.get("machine_senders", ()))]), re.I)
        self.shared = re.compile("|".join([w.SHARED.pattern, *(r"(?:^|\.)%s$" % re.escape(x) for x in own.get("shared_domains", ()))]))
        self.own_digits = frozenset(w.digits(x) for x in own.get("numbers", ())) | {w.digits(x)[-9:] for x in own.get("phones", ())}
        self.own_number = re.compile("|".join(own.get("number_patterns", ())) or r"(?!)")
        self.keep_last = int(own.get("keep_account_digits", 0))
        self.listed_only = bool(own.get("listed_numbers_only"))      # for source code: a sample number in a test stays
        self.mails = frozenset(m for m in (x.lower().rstrip(".") for x in known["mail"]) if self.outside(m))
        self.ids = frozenset(known["id"])
        self.id_shape = re.compile("|".join([w.LINE_ID, *own.get("id_patterns", ())]))
        self.words = self._words(known, own.get("names", ()))
        self._names()
        self.slips, self.titled = [], None
        if not own.get("exact_names_only"):
            self._near(known)
        self._streets(known)
        nums = {w.digits(str(x)) for x in known["number"]} - self.own_digits
        self.numbers = self._digits(sorted((x for x in nums if len(x) >= 9), key=len, reverse=True))
        other = {w.digits(p) for x in known["phone"] for p in re.split(r"[,/;]", str(x))}
        other = {"0" + d[2:] if d.startswith("66") and len(d) >= 10 else d for d in other}
        self.phones = self._digits(sorted(d for d in other if 8 <= len(d) <= 12 and not re.fullmatch(r"0[689]\d{8}", d) and d[-9:] not in self.own_digits))

    # ---- the lists
    def outside(self, m):
        dom = m.rpartition("@")[2]
        return m not in self.keep_mail and not any(dom == d or dom.endswith("." + d) for d in self.own_domain) and not w.NOT_A_MAIL.search(m) and not self.machine.search(m)

    @staticmethod
    def _digits(values):
        values = list(values)                          # the look ahead costs little and spares the list at every other place
        return re.compile(r"(?<!\d)(?=\d(?:[ .()\u00a0\u2010-\u2015\u2212-]{0,3}\d){%d})(?:%s)(?!\d)" % (min(map(len, values)) - 1, "|".join(r"[ .()\u00a0\u2010-\u2015\u2212-]{0,3}".join(x) for x in values)) if values else r"(?!)")

    def core(self, name):
        """a name without the words at its end that name nobody; too little left = as it was"""
        x = w.FORM.sub(" ", name).split()
        while len(x) > 2 and x[-1].strip(".,").lower() in self.common:
            x.pop()
        s = " ".join(x)
        return s if len(x) > 1 and len(s) >= 7 or w.CJK.search(s) else name

    def _words(self, known, own_names):
        """names as they are stored → {word: exact?}; exact = only the whole word, else its first five letters are enough"""
        out = {str(x): True for x in known["name"] if x}
        self.of_places = set()
        self.short = set()                             # firms' names too short to be looked for alone
        for v in known["first"]:                       # a rare first name says who it is; a short one is an everyday word
            v = str(v).strip()
            if re.fullmatch(r"[ก-๙]{7,}|[A-Za-z]{7,}", v) and v.lower() not in self.common and not self.own_name.search(v):
                out[v] = True
        for v in known["sender"]:                      # who wrote: the whole name of a person or a firm, never its single words
            whole = " ".join(w.HONORIFIC.sub("", str(v)).strip(" \"'").split())
            least = 6 if " " not in whole else 2 if w.CJK.search(whole) else 7
            if least <= len(whole) <= 60 and "@" not in whole and "_" not in whole and whole.lower() not in self.services | self.common \
                    and not (self.nobody.search(whole) or self.own_name.search(whole) or whole.startswith(self.public)):
                out.setdefault(self.core(whole), SENDER)
        places = [v for v in known["place"] if v and not re.search(r"\d", str(v))]
        mine = {" ".join(w.FORM.sub(" ", x).lower().split()) for x in own_names}
        for kind, values in (("firm", known["firm"]), ("person", known["person"]), ("place", places)):
            for v in map(str, values):
                if " ".join(w.FORM.sub(" ", v).lower().split()) in mine:
                    continue
                person, named = kind == "person" or bool(w.TITLE.match(v)), False
                for x in re.split(r"[\s,()/+&\"“”'’]+", w.TITLE.sub("", v)):
                    x = x.strip(".-—")
                    for lead in self.lead:
                        x = x[len(lead):] if x.startswith(lead) and len(x) > len(lead) + 4 else x
                    thai = bool(w.THAI.search(x))
                    if len(x) < (5 if thai else 4) or x.lower() in self.common or not re.search(r"[A-Za-zก-๙]", x) or self.own_name.search(x):
                        continue
                    if kind == "place" and x not in out:
                        self.of_places.add(x)
                    out[x] = not thai or person or x.startswith(self.public) or len(x) < 6
                    named = True
                whole = " ".join(w.FORM.sub(" ", v).split())       # every word short or common: then the name as a whole
                if kind == "firm" and not named and len(whole) >= 6 and " " in whole and not whole.startswith(self.public) and not self.own_name.search(whole):
                    out[whole] = True
                elif kind != "place" and " " in self.core(whole) and not w.THAI.search(whole) and not self.own_name.search(whole) and not self.nobody.search(whole):
                    out[self.core(whole)] = True
                elif kind == "firm" and not named and len(whole) >= 2 and re.search(r"[A-Za-zก-ฮ]", whole) and not whole.startswith(self.public) \
                        and not self.own_name.search(whole) and not all(x.lower() in self.common for x in whole.split()):
                    self.short.add(whole)
        for m in known["mail"]:                        # the firm's name as its mail domain has it
            label = str(m).lower().rpartition("@")[2].split(".")[0]
            if m in known["contact_mail"] and len(label) > 3 and self.outside(str(m).lower()) and not self.shared.search(str(m).lower().rpartition("@")[2]):
                out.setdefault(label, True)
        return out

    def _names(self):
        self.names = []                                # (first word to look for, without tone marks, (pattern, flags), first word as it is written)
        for x, exact in sorted(self.words.items(), key=lambda i: (-len(i[0]), i[0])):
            first = x.split()[0]
            if w.THAI.search(x):
                first = first if exact else x[:5].split()[0]
                p = (w.loose(x, True, exact != SENDER) if exact else w.begins(x), re.I)
            elif " " in x or w.CJK.search(x):
                p = (w.loose(x, joined=exact != SENDER), re.I)
            else:                                      # a short foreign name is also an everyday word (Rose / rose): as a name it has a capital
                one = w.loose(x) if len(x) > 5 else r"%s|%s|%s(?=\.[a-z])" % (w.loose(x.title()), w.loose(x.upper()), w.loose(x.lower()))
                p = (r"(?:(?<![A-Za-z])|(?<=\\[nrt]))(?:%s)(?:(?![A-Za-z])|(?=(?-i:[A-Z][a-z])))" % one, re.I if len(x) > 5 else 0)
            self.names.append((w.folded(first), p, first.lower()))
        for x in sorted(self.short - set(self.words)):
            first = x.split()[0]
            self.names.append((w.folded(first), (w.beside_form(x), 0), first.lower()))

    def _near(self, known):
        """what is no exact find: a name with one slip in it, and a first name or nickname behind a title, which alone may be an ordinary word"""
        for x, how in self.words.items():              # a part of an address has a place name one slip away
            if how != SENDER and x not in self.of_places and len(x) >= near.LEAST and not self.is_everyday(x) and not re.search(r"\s", x) and not w.CJK.search(x):
                self.slips.append(near.slips(x.lower()))
        short = {w.HONORIFIC.sub("", str(v)).strip(" .,()").split(" ")[0] for k in ("first", "nick") for v in known[k] if str(v).strip()}
        self.titled = near.titled(x for x in short if re.fullmatch(r"[ก-๎]{2,}|[A-Za-z]{3,}", x) and x.lower() not in self.common and not self.is_everyday(x)
                                  and not self.own_name.search(x))

    def _streets(self, known):
        ours = {" ".join(str(x).split()) for x in known["own_address"]}
        lines = {" ".join(str(x).split()) for x in known["address"]} - ours
        self.streets = [(w.folded(s.split()[0]), (r"(?:(?<![0-9A-Za-z/])|(?<=\\[nrt]))" + w.GAP.join(re.escape(x) for x in s.split()) + r"(?![0-9])", re.I), s.split()[0].lower())
                        for s in sorted(lines, key=lambda x: (-len(x), x)) if len(s) >= 8 and re.search(r"\d", s) and re.search(r"[A-Za-zก-๙]", s)]

    # ---- the made-up values
    def _hash(self, s):
        return hmac.new(self.key, s.encode("utf-8", "surrogatepass"), hashlib.sha256)

    def _number(self, d, n):
        return str(int(self._hash(d).hexdigest(), 16))[-n:]

    @functools.lru_cache(maxsize=None)                 # noqa: B019 — one object for a run
    def shape(self, s):
        """same length, same kind of letter; the letter at place i depends on the word's start and i, so a short form stays a short form"""
        low, out = s.lower(), []
        if len(low) != len(s):
            low = s
        for i, c in enumerate(s):
            pool = "กขคงจชดตถทนบปผพมยรลวสหอ" if "ก" <= c <= "ฮ" else "0123456789" if c.isascii() and c.isdigit() else \
                "山川田中林森木石花月星空海風雪竹" if w.CJK.match(c) else "" if not (c.isascii() and c.isalpha()) else \
                "aeiou" if low[i] in "aeiou" else "bcdfghklmnprstvw"
            pool = pool.replace(low[i], "")
            n = pool[self._hash("%s|%d|%s" % (low[:4], i, low[i])).digest()[0] % len(pool)] if pool else c
            out.append(n.upper() if c.isupper() else n)
        return "".join(out)

    def is_everyday(self, s):
        """also with the first letter of the next word behind it: Thai has no blank between words"""
        return s in self.everyday or s[:-1] in self.everyday and s[-1] >= "ก"

    def _name(self, m):
        """each word on its own; the blanks and the everyday words between them stay"""
        if self.is_everyday(m.group()):
            return m.group()
        x = w.GAPS.split(re.sub(w.INV, "", m.group()))    # without the unseen, or the made-up name would differ from the usual one
        common = [p.lower().strip(".,") in self.common for p in x[::2]]
        keep = not all(common)                         # a name of everyday words only has nothing else to change
        return "".join(p if n % 2 or keep and common[n // 2] else self.shape(p) for n, p in enumerate(x))

    def _near_finds(self, t):
        """→ (start, end) of names with a slip and of names behind a title"""
        low, out = t.lower(), []
        if len(low) != len(t):                         # a rare letter that is two in small: only the plain ones are made small
            low = re.sub("[A-Z]+", lambda m: m.group().lower(), t)
        for a, b, p, q in self.slips:
            if a in low or b in low:
                for m in near.with_slip(t, low, a, b, pattern(p, re.I).match, pattern(q, re.I).match):
                    s = m.group()
                    if not (s.lower() in self.common or s.lower() in near.PLACES or self.is_everyday(s) or self.own_name.search(s)
                            or w.THAI.search(s) and (len(s) < near.LONG or s.startswith(self.public)) and near.ordinary(t, m.start(), m.end())):
                        out.append(m.span())
        for m in near.behind_titles(self.titled, t, low) if self.titled else ():
            if not (near.longest(t, m.start()) >= m.end() or near.longest(t, m.start(1)) > m.end()):
                out.append(m.span(1))
        return sorted(out)

    def _near_names(self, t):
        out, done = [], 0
        for a, b in self._near_finds(t):
            if a >= done:
                out += t[done:a], self.shape(t[a:b])
                done = b
        return "".join(out) + t[done:] if out else t

    def _street(self, m):
        return "".join(p if n % 2 or w.ADDRESS_WORD.fullmatch(p) else self.shape(p) for n, p in enumerate(w.GAPS.split(m.group())))

    @functools.lru_cache(maxsize=None)                 # noqa: B019
    def mail(self, m):
        if m.lower().rstrip(".") not in self.mails:
            return m
        local, _, dom = m.partition("@")
        if self.shared.search(dom.lower()) or local.lower() not in w.ROLE:
            local = self.shape(local)
        if not self.shared.search(dom.lower()):
            label, _, rest = dom.partition(".")
            dom = self.shape(label) + "." + rest
        return local + "@" + dom

    def _mail(self, m):
        """an address right behind a written-out line break or letter was read with a piece of it: the piece stays, the address goes"""
        a, n = m.group(), w.glued(m.string, m.start())
        return a[:n] + self.mail(a[n:])

    @staticmethod
    def _put(s, new):
        it = iter(new)
        return "".join(next(it) if c.isdigit() else c for c in s)

    def _mobile(self, m):
        """08x-xxx-xxxx → 080-000-xxxx, however it is written; 000 in the middle marks it as made up"""
        s = m.group()
        d = w.digits(s)[-9:]
        if d in self.own_digits or d[2:5] == "000" or d[1:] == "12345678" or len(re.findall(r"[ .()\u00a0–-]+", s.strip("("))) > 4:
            return s                                   # more gaps = a row of figures
        return self._put(s, w.digits(s)[:-9] + d[0] + "0000" + self._number(d, 4))

    def _digit_run(self, m):
        """a listed number, or one shaped like an account or an ID: the right check digit where there is one; 1000000…, 09999… and 999… = made up"""
        s = m.group()
        d = w.digits(s)
        if d in self.own_digits or self.own_number.match(d) or re.match(r"1000000\d{6}$|09999\d{8}$|999\d{6,}$|1234567890$", d):
            return s
        if len(d) == 13:
            b = "09999" + self._number(d, 7) if d[0] == "0" else "1000000" + self._number(d, 5)
            return self._put(s, b + w.check_digit(b))
        if self.keep_last:                             # "keep_account_digits": a bank slip shows the last ones, and tests compare them
            return self._put(s, "99900".ljust(len(d), "0")[:len(d) - self.keep_last] + d[-self.keep_last:])
        return self._put(s, "999" + self._number(d, len(d) - 3))

    def _phone(self, m):
        d = w.digits(m.group())
        return self._put(m.group(), d[:2] + self._number(d, len(d) - 2))

    def _near_bank(self, m):
        d = w.digits(m.group(1))
        if re.match(r"0[2-9]\d{8}$", d) and not re.search(r"(?i)promptpay|พร้อมเพย์", m.group()) or re.match(r"(?:19|20)\d{8,10}$|1[78]\d{8,11}$", d):
            return m.group()                           # a phone number or a time stamp near a bank word
        a = m.start(1) - m.start()
        return m.group()[:a] + self._digit_run(w.ANY.match(m.group(1))) + m.group()[a + len(m.group(1)):]

    def _id(self, m):
        s = m.group()
        return s if s not in self.ids else s[0] + self._hash(s).hexdigest()[:len(s) - 1]

    # ---- the text
    @staticmethod
    def _here(patterns, t):
        """what can be in the text at all: a plain look for the first word is much faster than a search
        → (pattern, the first word, or "" when it also stands there with something unseen in it or without its tone mark)"""
        low, plain = t.lower(), w.folded(t)
        return [(pattern(*p), first if low.count(first) == plain.count(bare) else "") for bare, p, first in patterns if bare in plain]

    @staticmethod
    def _swap(x, new, t):
        """p.sub(new, t), but p is tried only where its first word stands: many times faster on a long text"""
        p, start = x
        low = t.lower()
        if not start or len(low) != len(t):
            return p.sub(new, t)
        out, done, at = [], 0, low.find(start)
        while at >= 0:
            m = p.match(t, at) if at >= done else None
            if m:
                out += t[done:at], new(m)
                done = m.end()
            at = low.find(start, max(at + 1, done))
        return "".join(out) + t[done:] if out else t

    def _plain(self, t):
        if self.secrets:
            t = self.secrets.text(t)
        for x in self._here(self.streets, t):      # before the names: a changed name in it would hide the line
            t = self._swap(x, self._street, t)
        if "@" in t:
            t = w.MAIL.sub(self._mail, t)
        for x in self._here(self.names, t):
            t = self._swap(x, self._name, t)
        t = self._near_names(t)
        t = self.numbers.sub(self._digit_run, t)
        if not self.listed_only:
            t = w.ACCOUNT.sub(self._digit_run, t)
            t = w.JOINED.sub(lambda m: m.group(1) + self._digit_run(w.ANY.match(m.group(2))), t)
            t = w.CARD.sub(lambda m: self._digit_run(m) if w.id_ok(w.digits(m.group())) else m.group(), t)
            t = w.NEAR_BANK.sub(self._near_bank, t)
        t = self.phones.sub(self._phone, w.MOBILE.sub(self._mobile, t))
        return self.id_shape.sub(self._id, t)

    def text(self, t):
        t = self._plain(t)
        if re.search(r"\\u[0-9a-fA-F]{4}", t):
            out, done = [], 0
            for a, b, d, slashes in runs(t):
                n = self._plain(d)
                if n != d:
                    out += t[done:a], closed(n, slashes)
                    done = b
            t = "".join(out) + t[done:]
        return PERCENT.sub(self._percent, t) if "%" in t else t

    def _percent(self, m):
        """a percent-encoded stretch is read decoded; one that holds nothing real stays exactly as it was"""
        d = unquote_plus(m.group())
        n = self._plain(d)
        return m.group() if n == d else quote(n, safe=":/?&=#,;+")

    def left(self, t):
        """kinds of real values still in a text (a source file, the text of a PDF); kinds only, never the value. Shares its matching with text():
        good as a gate, not as a proof. The proof is check.py."""
        if "\\u" in t:
            t += "\n" + "\n".join(x[2] for x in runs(t))
        if "%" in t:
            t += "\n" + "\n".join(unquote_plus(m.group()) for m in PERCENT.finditer(t))      # only what is encoded: the + of a time stamp is no blank
        flat = t.replace("ํา", "ำ").replace("ำ", "า")      # the text of a PDF often has า for ำ
        changed = lambda p, f: any(f(m) != m.group() for m in p.finditer(t))      # noqa: E731
        found = {"an id": any(x.group() in self.ids for x in self.id_shape.finditer(t)),
                 "a mail address": "@" in t and changed(w.MAIL, self._mail), "a mobile number": changed(w.MOBILE, self._mobile),
                 "a tax, bank or ID number": changed(self.numbers, self._digit_run), "a phone number": changed(self.phones, self._phone),
                 "a name": any(not self.is_everyday(m.group()) for p, _ in self._here(self.names, t) for m in p.finditer(t))
                 or any(x.replace("ำ", "า") in flat for x in self.words if "ำ" in x) or bool(self._near_finds(t)),
                 "a street address": any(p.search(t) for p, _ in self._here(self.streets, t))}
        return [k for k, v in found.items() if v]
