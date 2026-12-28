"""Reads a dump line by line: PostgreSQL (pg_dump, plain, COPY) and MariaDB / MySQL (mariadb-dump, mysqldump; one or many rows a line)."""
import json
import re

COPY = re.compile(r"^COPY (\S+|(?:\"[^\"]+\"\.?)+) \((.*)\) FROM stdin;$")
CREATE = re.compile(r"^CREATE (?:UNLOGGED )?TABLE (?:IF NOT EXISTS )?(.+?) \($")
COLUMN = re.compile(r"^\s+(`[^`]+`|\"[^\"]+\"|\w+) (.+?),?$")
INSERT = re.compile(r"^INSERT (?:IGNORE )?INTO (`[^`]+`)(?: \(([^)]*)\))? VALUES\s*")
CELL = re.compile(r"(?:_\w+ )?'[^'\\]*(?:(?:\\.|'')[^'\\]*)*'|[^,()']+", re.S)
BACK = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "b": "\b", "f": "\f", "v": "\v", "Z": "\x1a"}


class DumpError(Exception):
    pass


def bare(name):
    """public."My Table" → My Table; another schema stays in front: sales.orders"""
    name = name.replace('"', "").replace("`", "")
    return name[7:] if name.startswith("public.") else name


def cells(line, at=0):
    """the rows of an INSERT line as [[(start, end), …], …]"""
    rows = []
    while at < len(line) and line[at] == "(":
        row, at = [], at + 1
        while True:
            m = CELL.match(line, at)
            if not m:
                raise DumpError("a row that cannot be read")
            row.append(m.span())
            at = m.end()
            if line[at] == ")":
                break
            if line[at] != ",":
                raise DumpError("a row that cannot be read")
            at += 1
        rows.append(row)
        at += 1
        while at < len(line) and line[at] in ", ":
            at += 1
    if line[at:].strip() not in ("", ";"):
        raise DumpError("a row that cannot be read")
    return rows


def value(raw, copy):
    """a cell as the text it stands for; None = NULL"""
    if copy:
        return None if raw == r"\N" else re.sub(r"\\(.)", lambda m: BACK.get(m[1], m[1]), raw, flags=re.S)
    if raw == "NULL":
        return None
    raw = raw[raw.index("'") + 1:-1] if raw.endswith("'") else raw
    return re.sub(r"\\(.)|''", lambda m: BACK.get(m[1], m[1]) if m[1] else "'", raw, flags=re.S)


def lines(path, wanted=lambda table: False):
    """→ (line, table, columns, rows, copy): rows = where the cells are, read only for a wanted table; table = "" outside the rows of a table"""
    types, making, table, columns, copy = {}, None, "", [], False
    with open(path, encoding="utf-8", errors="surrogateescape", newline="\n") as fh:
        for n, line in enumerate(fh, 1):
            line = line.removesuffix("\n")
            rows = None
            if table and copy:
                if line == r"\.":
                    table = ""
                elif wanted(table):
                    at, row = 0, []
                    for x in line.split("\t"):
                        row.append((at, at + len(x)))
                        at += len(x) + 1
                    rows = [row]
            elif table or line.startswith("INSERT "):
                start = 0
                if not table:
                    m = INSERT.match(line)
                    if not m:
                        raise DumpError("%s, line %d: an INSERT of a kind it does not know" % (path, n))
                    table, start, copy = bare(m[1]), m.end(), False
                    columns = [(c, types.get(table, {}).get(c, "")) for c in map(bare, m[2].split(", "))] if m[2] else list(types.get(table, {}).items())
                if wanted(table):
                    try:
                        rows = cells(line, start)
                    except (DumpError, IndexError):
                        raise DumpError("%s, line %d: a row that cannot be read" % (path, n)) from None
                yield line, table, columns, rows, False
                if line.endswith(";"):                 # a line break inside a value is written \n, so this is the end of the statement
                    table = ""
                continue
            elif making is not None:
                m = COLUMN.match(line)
                if line.startswith(")"):
                    making = None
                elif m and (m[1][0] in "`\"" or not m[1].isupper()):
                    types[making][bare(m[1])] = m[2]
            elif line.startswith("COPY "):
                m = COPY.match(line)
                if not m:
                    raise DumpError("%s, line %d: a COPY of a kind it does not know" % (path, n))
                name, copy = bare(m[1]), True
                columns = [(c, types.get(name, {}).get(c, "")) for c in map(bare, m[2].split(", "))]
                yield line, "", [], None, True
                table = name
                continue
            elif line.startswith("CREATE "):
                m = CREATE.match(line)
                if m:
                    making = bare(m[1])
                    types[making] = {}
            yield line, table, columns, rows, copy
    if table:
        raise DumpError("%s ends in the middle of a table" % path)


def put(line, changes):
    """changes = [((start, end), new cell), …]"""
    for (a, b), new in sorted(changes, reverse=True):
        line = line[:a] + new + line[b:]
    return line


def quoted(new, copy):
    if copy:
        return new.replace("\\", r"\\")
    return "'%s'" % new.replace("\\", r"\\").replace("'", r"\'")


def nothing(raw, kind, copy, text=""):
    """an emptied cell that still loads: JSON stays JSON, an empty column that must have a value gets ''; text = what stands there instead"""
    v = value(raw, copy)
    if v is None:
        return raw
    if v[:1] in ("{", "["):
        try:
            return quoted("[]" if isinstance(json.loads(v), list) else "{}", copy)
        except ValueError:
            pass
    if "json" in kind.lower():
        return quoted("{}", copy)
    if not text and "NOT NULL" not in kind:
        return r"\N" if copy else "NULL"
    return quoted(text, copy)
