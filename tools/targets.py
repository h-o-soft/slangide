#!/usr/bin/env python3
"""The target table: targets/targets.json -> targets.inc for one host.

Usage: python3 tools/targets.py [--host zxn] [--output DIR]  (build.py runs it)

targets.inc has, for every row, the name and whether it is for this host,
and for this host's rows the values the compiler takes from it (TG_*). The
first row of the host is its default (no // target: line). Standard
library only.
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "targets/targets.json"
FEATURES = ("module", "page", "lowram", "norom", "ram2mb", "z80n", "stacktop")
NAME_MAX = 15
NAME_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789_")   # what TARGET.ASM reads
# a row: length, name (NAME_MAX), this host, ORG, limit, WORK, IY size,
# __STACKTOP, ENV_TYPE, OS_TYPE, features
ROW = (("TG_LEN", 1), ("TG_NAME", NAME_MAX), ("TG_HOST", 1), ("TG_ORG", 2), ("TG_LIMIT", 2),
       ("TG_WORK", 2), ("TG_IYSIZE", 2), ("TG_STACKTOP", 2), ("TG_ENVTYPE", 2), ("TG_OSTYPE", 2),
       ("TG_FEATURES", 1))


def rows(table=TABLE):
    data = json.loads(Path(table).read_text(encoding="utf-8"))["targets"]
    names = [row["name"] for row in data]
    if len(set(names)) != len(names):
        raise ValueError("targets.json: a name is used twice")
    for row in data:
        name = row["name"]
        if not name or len(name) > NAME_MAX or not all(c in NAME_CHARS for c in name):
            raise ValueError(f"targets.json: bad name {name!r} (a-z, 0-9, _; up to {NAME_MAX})")
        features = row.get("features", [])
        for feature in features:
            if feature not in FEATURES:
                raise ValueError(f"targets.json: {name}: unknown feature {feature}")
        if len(set(features)) != len(features):
            raise ValueError(f"targets.json: {name}: a feature is named twice")
        for key in ("org", "limit"):      # the compiler compares their high bytes
            if key in row and int(row[key], 16) & 0xFF:
                raise ValueError(f"targets.json: {name}: {key} must be a multiple of 100H")
    return data


def inc_text(host, table=TABLE):
    data = rows(table)
    mine = [row for row in data if row["host"] == host and "org" in row]
    if not mine:
        raise ValueError(f"targets.json: no target for the host {host}")
    lines = [f"; Made by tools/targets.py from targets/targets.json for the host {host}. Do not edit.",
             "; A row: " + ", ".join(f"{name} ({size})" for name, size in ROW) + "."]
    offset = 0
    for name, size in ROW:
        lines.append(f"{name:<15} EQU {offset}")
        offset += size
    lines.append(f"TG_SIZE         EQU {offset}")
    for i, feature in enumerate(FEATURES):
        lines.append(f"TGF_{feature.upper():<11} EQU {1 << i:03X}H")
    lines.append("C_TARGETS:")
    for row in data:
        name = row["name"]
        if row["host"] != host and row.get("elsewhere", True) is False:
            continue                                    # (not known to the other hosts)
        lines.append(f" DB {len(name)},\"{name}\"" + (f",{','.join(['0'] * (NAME_MAX - len(name)))}" if len(name) < NAME_MAX else ""))
        if row["host"] != host or "org" not in row:     # (another host's, or not usable yet)
            lines.append(" DB 0")
            lines.append(f" DS {offset - 2 - NAME_MAX}")
            continue
        features = sum(1 << FEATURES.index(f) for f in row.get("features", ()))
        words = [int(row[k], 16) for k in ("org", "limit", "work", "iysize", "stacktop")]
        lines.append(" DB 1")
        lines.append(" DW " + ",".join(f"0{w:04X}H" for w in words + [row["env_type"], row["os_type"]]))
        lines.append(f" DB 0{features:02X}H")
    lines.append(" DB 0")
    return "\n".join(lines) + "\n"


def write(output, host="zxn", table=TABLE):
    path = Path(output) / "targets.inc"
    path.write_text(inc_text(host, table), encoding="utf-8")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="zxn")
    parser.add_argument("--output", default=str(ROOT / "build"))
    args = parser.parse_args(argv)
    print(f"Wrote {write(args.output, args.host)}")


if __name__ == "__main__":
    main()
