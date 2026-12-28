"""Dumps in, masked dumps out: in parallel, in blocks, and stopped when a block does not come back in one piece."""
import collections
import concurrent.futures as cf
import multiprocessing
import os
import re

from . import dump
from .learn import Rules

BREAK = re.compile(r"\\+[^\\u0-9]")                    # what a dump's line or cell hangs on: \n, \t, \., \"
LINES, SIZE = 1500, 4_000_000
MASK = None


def _start(mask):
    global MASK
    MASK = mask


def _block(lines):
    out = MASK.text("\n".join(lines)).split("\n")
    if len(out) != len(lines) or any(BREAK.findall(a) != BREAK.findall(b) or a.count("\t") != b.count("\t") for a, b in zip(lines, out, strict=False)):
        raise dump.DumpError("masking broke a line")
    return out


def _blocks(path, rules):
    block, size = [], 0
    for line, table, columns, rows, copy in dump.lines(path, rules.touches):
        if table and rules.drops(table):
            continue
        if rows:
            line = rules.change(line, table, columns, rows, copy)
        block.append(line)
        size += len(line)
        if len(block) >= LINES or size > SIZE:
            yield block
            block, size = [], 0
    if block:
        yield block


def mask_files(files, out, mask, st):
    """each file → out/<its name>.part; the caller gives it its real name after the check"""
    workers = int(st.get("workers") or min(3, os.cpu_count() or 1))
    done = []
    with cf.ProcessPoolExecutor(workers, multiprocessing.get_context("fork"), _start, (mask,)) as pool:
        for path in files:
            to = os.path.join(out, os.path.basename(path) + ".part")
            fd = os.open(to, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with open(fd, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as fh:
                waiting = collections.deque()
                for block in _blocks(path, Rules(st)):
                    waiting.append(pool.submit(_block, block))
                    if len(waiting) > workers * 2:     # so many blocks in memory, however big the dump is
                        fh.write("".join(x + "\n" for x in waiting.popleft().result()))
                while waiting:
                    fh.write("".join(x + "\n" for x in waiting.popleft().result()))
            done.append(to)
    return done
