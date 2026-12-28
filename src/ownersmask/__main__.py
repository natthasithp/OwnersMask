"""ownersmask setup FOLDER · ownersmask run SETTINGS --out FOLDER DUMP… · ownersmask check SETTINGS --before DUMP… --after DUMP…"""
import argparse
import json
import os
import secrets
import sys

from .check import STRICT, Check, table
from .dump import DumpError
from .learn import SettingsError, mask_from, settings
from .run import mask_files

FIRST = {"presets": ["erpnext"], "key_file": "key", "own": {"names": [], "domains": [], "mails": [], "phones": [], "numbers": [], "everyday": []}, "names": [], "fields": {}}


def write(path, data):
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as fh:
        fh.write(data)


def setup(folder):
    os.makedirs(folder, mode=0o700, exist_ok=True)
    for name, data in (("key", secrets.token_bytes(32)), ("settings.json", (json.dumps(FIRST, indent=2) + "\n").encode())):
        path = os.path.join(folder, name)
        if os.path.exists(path):
            print("kept    ", path)
        else:
            write(path, data)
            print("written ", path)
    return 0


def judge(chk, before, after, show):
    print(table(before, after))
    bad = [k for k in STRICT if after[k][0]]
    names = chk.named(after)
    if show:
        write(show, (json.dumps({**{k: sorted(after[k][0]) for k in bad}, **{k: sorted(v) for k, v in names.items()}}, ensure_ascii=False, indent=1) + "\n").encode())
        print("the real values still there are in %s: keep that file to yourself" % show)
    n = sum(map(len, names.values()))
    if n:
        print("%d names still stand in the copy. Look at them (--show FILE): an everyday word goes in own.everyday, a real one in names." % n)
    if bad:
        print("NOT CLEAN: %s" % ", ".join(bad))
    return 1 if bad else 0


def run(a):
    st = settings(a.settings)
    os.makedirs(a.out, mode=0o700, exist_ok=True)
    if len({os.path.basename(f) for f in a.dumps}) < len(a.dumps):
        raise SettingsError("two dumps have the same file name")
    targets = [os.path.join(a.out, os.path.basename(f)) for f in a.dumps]
    if any(os.path.exists(t) and os.path.samefile(t, f) for t, f in zip(targets, a.dumps, strict=True)):
        raise SettingsError("--out is the folder of the dump itself")
    mask, known, trouble = mask_from(a.dumps, st)
    if trouble:
        raise SettingsError("; ".join(trouble))
    print("read: " + ", ".join("%d %s" % (len(v), k) for k, v in known.items() if v))
    parts = mask_files(a.dumps, a.out, mask, st)
    chk = Check(a.dumps, st)
    rc = judge(chk, chk.count(a.dumps), chk.count(parts), a.show)
    if rc:
        print("the copies keep the ending .part")
        return rc
    for p, t in zip(parts, targets, strict=True):
        os.replace(p, t)
        print("clean   ", t)
    return 0


def check(a):
    chk = Check(a.before, settings(a.settings))
    return judge(chk, chk.count(a.before), chk.count(a.after), a.show)


def main(argv=None):
    p = argparse.ArgumentParser(prog="ownersmask", description="A copy of a database dump with made-up people in it.")
    sub = p.add_subparsers(dest="what", required=True)
    s = sub.add_parser("setup", help="write a first settings.json and a key")
    s.add_argument("folder")
    r = sub.add_parser("run", help="mask dumps that belong together, then check the result")
    r.add_argument("settings")
    r.add_argument("dumps", nargs="+")
    r.add_argument("--out", required=True)
    c = sub.add_parser("check", help="count the real values before and after")
    c.add_argument("settings")
    c.add_argument("--before", nargs="+", required=True)
    c.add_argument("--after", nargs="+", required=True)
    for x in (r, c):
        x.add_argument("--show", metavar="FILE", help="write the real values that are left to this file")
    a = p.parse_args(argv)
    try:
        return setup(a.folder) if a.what == "setup" else run(a) if a.what == "run" else check(a)
    except (SettingsError, DumpError, OSError, ValueError, ImportError) as e:
        print("ownersmask: %s" % (e if isinstance(e, (SettingsError, DumpError, OSError, ImportError)) else type(e).__name__), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
