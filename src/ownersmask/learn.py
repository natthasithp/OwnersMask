"""The settings, and the real values read out of the dumps themselves."""
import collections
import json
import os
import re
from importlib import resources

from . import dump, words
from .mask import KINDS, Mask

FIELDS = (*KINDS, "own")
LISTS = ("empty_tables", "empty_columns", "remove_text", "names", "id_fields")


class SettingsError(Exception):
    pass


def settings(path):
    """settings.json with its presets under it: lists are joined, single values of yours win"""
    with open(path, encoding="utf-8") as fh:
        mine = json.load(fh)
    out = {"fields": {}, "own": {}}
    known = {"presets", "key_file", "fields", "own", "names", "own_rows", "empty_tables", "empty_columns", "empty_columns_like", "remove_text",
             "empty_when", "set_columns", "secrets", "workers"}
    parts = [json.loads(resources.files("ownersmask").joinpath("presets/%s.json" % p).read_text("utf-8")) for p in mine.get("presets", ())] + [mine]
    for part in parts:
        for k, v in part.items():
            if k not in known:
                raise SettingsError("settings.json: %r is not a setting" % k)
            if isinstance(v, list):
                out[k] = [*out.get(k, []), *v]
            elif isinstance(v, dict):
                for a, b in v.items():
                    old = out.setdefault(k, {}).get(a)
                    out[k][a] = [*old, *b] if isinstance(old, list) and isinstance(b, list) else b
            else:
                out[k] = v
    if set(out["fields"]) - set(FIELDS):
        raise SettingsError("settings.json: fields has a kind it does not know: %s" % ", ".join(sorted(set(out["fields"]) - set(FIELDS))))
    out["must"] = {f for fs in mine.get("fields", {}).values() for f in fs}
    out["folder"] = os.path.dirname(os.path.abspath(path))
    return out


def key_of(st):
    path = os.path.join(st["folder"], os.path.expanduser(st.get("key_file", "key")))
    with open(path, "rb") as fh:
        key = fh.read()
    if len(key) < 32:
        raise SettingsError("the key file must hold 32 bytes or more")
    return key


def split(field):
    """"tabContact.first_name" → (table, column)"""
    return tuple(field.rsplit(".", 1))


class Rules:
    """what happens to a row before the masking: whole tables empty, columns empty, columns set"""

    def __init__(self, st):
        self.tables = [re.compile(x.replace("*", ".*") + r"\Z") for x in st.get("empty_tables", ())]
        self.empty, self.remove = {split(x) for x in st.get("empty_columns", ())}, {split(x) for x in st.get("remove_text", ())}
        self.when = {split(k): re.compile(v) for k, v in st.get("empty_when", {}).items()}
        self.set = {split(k): v for k, v in st.get("set_columns", {}).items()}
        self.like = [(re.compile(t), re.compile(c)) for t, c in st.get("empty_columns_like", {}).items()]
        self.named = {t for t, _ in (*self.empty, *self.remove, *self.when, *self.set)}
        self.seen = {}

    def drops(self, table):
        return any(p.match(table) for p in self.tables)

    def touches(self, table):
        return table in self.named or any(t.search(table) for t, _ in self.like)

    def _plan(self, table, columns):
        plan = []
        for i, (c, kind) in enumerate(columns):
            f, text = (table, c), re.match(r"(?i)(?:tiny|medium|long)?text|(?:var)?char|character|json", kind)
            if f in self.set:
                plan.append((i, kind, "set", self.set[f]))
            elif f in self.remove:
                plan.append((i, kind, "remove", None))
            elif f in self.empty or text and any(t.search(table) and p.search(c) for t, p in self.like):
                plan.append((i, kind, "empty", None))
            elif f in self.when:
                plan.append((i, kind, "when", self.when[f]))
        return plan

    def change(self, line, table, columns, rows, copy):
        if table not in self.seen:
            self.seen[table] = self._plan(table, columns)
        out = []
        for row in rows if self.seen[table] else ():
            if len(row) != len(columns):
                raise dump.DumpError("table %s: a row does not have the columns of its table" % table)
            for i, kind, what, x in self.seen[table]:
                raw = line[slice(*row[i])]
                if what == "set":
                    new = str(x) if copy or isinstance(x, (int, float)) else dump.quoted(str(x), False)
                elif what == "when" and not x.search(raw):
                    continue
                else:
                    new = dump.nothing(raw, kind, copy, "(removed)" if what == "remove" else "")
                out.append((row[i], new))
        return dump.put(line, out) if out else line


def learn(files, st):
    """→ {kind: set of real values}, and what is wrong with the settings"""
    rules, want = Rules(st), collections.defaultdict(list)
    dropped = {}
    for kind, fields in st["fields"].items():
        for f in fields:
            want[split(f)[0]].append((split(f)[1], kind))
    known, seen, tables = {k: set() for k in FIELDS}, set(), set()
    ids = re.compile("|".join([words.LINE_ID, *st["own"].get("id_patterns", ())]))
    own_rows = st.get("own_rows", {})
    links = {split(r["in"])[0] for r in own_rows.values()}
    own_keys, held = collections.defaultdict(set), []
    for path in files:
        for line, table, columns, rows, copy in dump.lines(path, lambda t: t in want or t in links):
            if table not in dropped:
                dropped[table] = rules.drops(table)
            if dropped[table]:
                continue
            if "@" in line:
                for m in words.MAIL.finditer(line):
                    known["mail"].add(m.group()[words.glued(line, m.start()):].lower().rstrip("."))
            known["id"].update(m.group() for m in ids.finditer(line))
            if table:
                tables.add(table)
            for row in rows or ():
                rec = {c: dump.value(line[slice(*s)], copy) for (c, _), s in zip(columns, row, strict=True)}
                seen.update((table, c) for c in rec)
                for r in own_rows.values():
                    t, c = split(r["in"])
                    if t == table and all(rec.get(k) == v for k, v in r["where"].items()):
                        own_keys[r["in"]].add(rec[c])
                for c, kind in want.get(table, ()):
                    v = (rec.get(c) or "").strip()
                    if v:
                        held.append((table, kind, v, rec.get(own_rows[table]["key"]) if table in own_rows else None))
    for table, kind, v, key in held:                   # after everything is read: only now it is known which rows are your own
        ours = key is not None and key in own_keys[own_rows[table]["in"]]
        if ours and kind in ("address", "place"):
            known["own_address"].add(v)
            continue
        if kind == "mail":
            found = {m.group().lower().rstrip(".") for m in words.MAIL.finditer(v)}
            known["contact_mail"] |= found
        known[kind].add(v)
    known["name"].update(st.get("names", ()))
    trouble = ["%s is in no dump, or its table has no rows" % f for f in sorted(st["must"]) if split(f) not in seen]
    if not (known["firm"] | known["person"] | known["name"] | known["sender"]):
        trouble.append("not one name was found: do the fields fit this database?")
    return known, trouble


def own_of(st, known):
    """your own details: from settings.json and from the fields of the kind "own" (your company's own record)"""
    own = {k: list(v) if isinstance(v, list) else v for k, v in st["own"].items()}
    for v in known.get("own", ()):
        k = "mails" if "@" in v else "names" if not re.search(r"\d", v) else "numbers" if len(words.digits(v)) == 13 else "phones"
        own.setdefault(k, []).append(v.lower() if k == "mails" else v)
    return own


def mask_from(files, st):
    """→ (Mask, known, trouble)"""
    known, trouble = learn(files, st)
    secrets = None
    if st.get("secrets"):                              # optional: a folder of OwnersSecret, for passwords and keys
        from ownerssecret import Masker
        secrets = Masker(os.path.expanduser(st["secrets"]))
    return Mask(known, own_of(st, known), key_of(st), secrets), known, trouble
