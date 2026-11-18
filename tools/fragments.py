#!/usr/bin/env python3
"""Read SLANG runtime fragments (; @name ... format) and emit plain assembly.

The tests use this to assemble test programs with lib/zxn_ide.asm. The
fragment reader is also the starting point for libpack. Standard library only.
"""

from pathlib import Path
import re
import sys


def parse(text):
    """Return [(name, meta dict, body lines)] in file order."""
    fragments, current = [], None
    for line in text.splitlines():
        match = re.match(r";\s*@(\w+)\s*(.*)", line.strip())
        if match:
            key, value = match.group(1), match.group(2).strip()
            if key == "name":
                current = (value, {}, [])
                fragments.append(current)
            elif current is not None:
                current[1].setdefault(key, []).append(value)
            continue
        if current is not None:
            current[2].append(line)
    return fragments


def to_asm(fragments, only=None):
    """Assembly with a global label per fragment, in file order."""
    out = []
    for name, _meta, body in fragments:
        if only is not None and name not in only:
            continue
        out.append(f"{name}:")
        for line in body:
            stripped = line.strip()
            if not stripped or stripped.startswith(";"):
                out.append(line)
            elif stripped.startswith("."):
                out.append(stripped)          # local label
            else:
                out.append(" " + stripped)
    return "\n".join(out) + "\n"


def main(argv):
    source, target = Path(argv[1]), Path(argv[2])
    target.write_text(to_asm(parse(source.read_text(encoding="utf-8"))), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv)
