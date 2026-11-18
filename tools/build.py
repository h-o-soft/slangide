#!/usr/bin/env python3
"""Build SLANGIDE.NEX with AILZ80ASM 1.0.31. Standard library only.

Usage: python3 tools/build.py [--assembler PATH] [--output DIR] [--runtime DIR]
The assembler is taken from --assembler, then $AILZ80ASM, then PATH. The
SLANG runtime fragments (for SLANGZXN.SLB) from --runtime, $SLANG_RUNTIME or
$SLANG_HOME/runtime (a SLANG-compiler checkout); with none of them it stops.
"""

import argparse
import json
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from font import font_bytes  # noqa: E402

COMPONENTS = (
    # name, source, origin, image size, code-end symbol
    ("RESERVED", "src/kernel/RESERVED.ASM", 0xFD00, 0x100, "RT_CODE_END"),
    ("GATE", "src/boot/GATE.ASM", 0x8000, 0x4000, "GATE_CODE_END"),
    ("KERNEL", "src/kernel/KERNEL.ASM", 0x6000, 0x2000, "K_VARS_END"),
    ("DEMO", "src/demo/DEMO.ASM", 0x8000, 0x2000, "DEMO_END"),
    ("COMPILER", "src/compiler/COMP.ASM", 0x8000, 0xA000, "C_CODE_END"),
    ("EDITOR", "src/editor/EDITOR.ASM", 0x8000, 0x4000, "E_CODE_END"),
)


def layout():
    """EQU values from src/layout.inc: numbers (decimal or nnnnH), names and +/-."""
    values = {}

    def term(text):
        if text in values:
            return values[text]
        if text.upper().endswith("H"):
            return int(text[:-1], 16)
        return int(text)

    for line in (ROOT / "src/layout.inc").read_text(encoding="utf-8").splitlines():
        fields = line.split(";")[0].split()
        if len(fields) == 3 and fields[1] == "EQU":
            expression = re.split(r"([+-])", fields[2])
            try:
                total = term(expression[0])
                for op, operand in zip(expression[1::2], expression[2::2]):
                    total = total + term(operand) if op == "+" else total - term(operand)
            except (ValueError, KeyError):
                continue
            values[fields[0]] = total
    return values


def symbols(path):
    result = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        fields = line.split()
        if len(fields) == 2:
            try:
                result[fields[1]] = int(fields[0], 16)
            except ValueError:
                pass
    return result


def find_assembler(option):
    for candidate in (option, os.environ.get("AILZ80ASM"), shutil.which("AILZ80ASM")):
        if candidate and Path(candidate).is_file():
            return candidate
    raise SystemExit("AILZ80ASM not found: use --assembler or set AILZ80ASM")


def assemble(assembler, source, output, includes=()):
    """Assemble one source; generated binaries in `output` can be INCLUDEd."""
    stem = output / Path(source).stem
    command = [assembler, "-i", str(ROOT / source), "-bin", str(stem) + ".bin",
               "-sym", str(stem) + ".sym", "-lst", str(stem) + ".lst", "-f", "-gap", "0",
               "-ips", str(output), *map(str, includes)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode or not re.search(r"^0 error\(s\)", result.stdout, re.M):
        raise RuntimeError(f"assembly failed: {source}\n{result.stdout}{result.stderr}")
    return Path(str(stem) + ".bin").read_bytes(), symbols(Path(str(stem) + ".sym"))


def nex_header():
    header = bytearray(512)
    header[:8] = b"NextV1.2"
    header[9] = 1                                  # one 16K bank in the file
    struct.pack_into("<HH", header, 12, 0x9FE0, 0x8000)  # SP, PC
    header[18 + 2] = 1                             # bank 2 present
    header[135:138] = bytes((3, 1, 10))            # core 3.1.10 or later
    struct.pack_into("<H", header, 140, 1)         # keep the NEX open, handle in C
    return bytes(header)


def build(assembler, output, runtime=None):
    import libpack  # libpack imports this module
    runtime = runtime or libpack.runtime_dir()     # stops before anything is written
    lay = layout()
    output.mkdir(parents=True, exist_ok=True)
    images, syms, report = {}, {}, {}
    for name, source, origin, size, end in COMPONENTS:
        data, sym = assemble(assembler, source, output)
        if len(data) > size:
            raise ValueError(f"{name}: {len(data)} bytes exceed the {size}-byte image")
        used = sym[end] - origin
        images[name] = data + bytes(size - len(data))
        syms[name] = sym
        report[name] = {"origin": origin, "image": size, "used": used}
        if name == "COMPILER":    # five 8K pages: resident, front end, back end, assembler, FLOAT
            report[name]["parts"] = {"resident": sym["C_RES_END"] - 0x8000,
                                     "front": sym["C_FRONT_END"] - 0xA000,
                                     "back": sym["C_BACK_END"] - 0xA000,
                                     "asm": sym["C_ASM_END"] - 0xA000,
                                     "float": sym["C_FLOAT_END"] - 0xA000}
    gate, kernel, reserved = syms["GATE"], syms["KERNEL"], syms["RESERVED"]
    if lay["PG_USER_FIRST"] % 2 or lay["PG_USER_LAST"] % 2 == 0:
        raise ValueError("the user's pages must be whole 16K banks")
    # Fixed entry points and the layout contract between the parts.
    checks = {
        "gate entry": (gate["BOOT"] > 0x8008, True),
        "GATE_CALL": (gate["GATE_CALL_IMPL"] == images["GATE"][4] | images["GATE"][5] << 8, True),
        "GATE_EXIT": (gate["GATE_EXIT_IMPL"] == images["GATE"][7] | images["GATE"][8] << 8, True),
        "gate code below 9900H": (gate["GATE_CODE_END"] <= 0x9900, True),
        "gate vars below G_ARGS": (gate["G_VARS_END"] <= lay["G_ARGS"], True),
        "kernel vars below stack area": (kernel["K_VARS_END"] <= lay["K_STACK_TOP"] - lay["K_STACK_SIZE"], True),
        "kernel return vector": (kernel["K_RETURN"] == images["KERNEL"][0x4C] | images["KERNEL"][0x4D] << 8, True),
        "reserved area fits": (reserved["RT_CODE_END"] <= lay["RT_IM2_HANDLER"], True),
        "reserved handler": (images["RESERVED"][0xFD:0x100] == bytes((0xC3,)) + reserved["RT_HANDLER"].to_bytes(2, "little"), True),
        "reserved template in kernel": (images["RESERVED"] in images["KERNEL"], True),
        "kernel magic": (images["KERNEL"][0x60:0x64] == b"SLK0", True),
        "demo magic": (images["DEMO"][3:7] == b"SLC0", True),
        "demo fits MMU4": (syms["DEMO"]["DEMO_END"] <= 0xA000, True),
        "compiler magic": (images["COMPILER"][3:7] == b"SLC0", True),
        "compiler resident part fits MMU4": (syms["COMPILER"]["C_RES_END"] <= 0xA000, True),
        "compiler front end fits MMU5": (syms["COMPILER"]["C_FRONT_END"] <= 0xC000, True),
        "compiler back end fits MMU5": (syms["COMPILER"]["C_BACK_END"] <= 0xC000, True),
        "compiler assembler fits MMU5": (syms["COMPILER"]["C_ASM_END"] <= 0xC000, True),
        "compiler FLOAT part fits MMU5": (syms["COMPILER"]["C_FLOAT_END"] <= 0xC000, True),
        "editor magic": (images["EDITOR"][3:7] == b"SLC0", True),
        "editor code below its data": (syms["EDITOR"]["E_CODE_END"] <= 0xA000 + lay["EDIT_CODE1"], True),
    }
    for label, (actual, expected) in checks.items():
        if actual != expected:
            raise ValueError(f"layout check failed: {label}")
    font = font_bytes()
    slb = libpack.write_slb(libpack.pack_cached(ROOT / "build/cache", runtime,
                                                assembler=assembler))
    if len(slb) > lay["SIZE_SLB"]:
        raise ValueError(f"SLANGZXN.SLB is {len(slb)} bytes, more than SIZE_SLB")
    (output / "SLANGZXN.SLB").write_bytes(slb)
    report["SLB"] = {"image": lay["SIZE_SLB"], "used": len(slb)}
    payload = images["KERNEL"] + font + images["DEMO"]
    parts = [("OFF_KERNEL", images["KERNEL"]), ("OFF_FONT", font), ("OFF_DEMO", images["DEMO"]),
             ("OFF_COMP", images["COMPILER"]), ("OFF_SLB", slb + bytes(lay["SIZE_SLB"] - len(slb))),
             ("OFF_EDIT", images["EDITOR"])]
    payload = b"".join(data for _, data in parts)
    nex = nex_header() + images["GATE"] + payload
    offsets, at = {}, 512 + 0x4000
    for key, data in parts:
        offsets[key] = at
        at += len(data)
    offsets["OFF_END"] = len(nex)
    for key, value in offsets.items():
        if lay[key] != value:
            raise ValueError(f"layout.inc {key}={lay[key]:04X}, NEX has {value:04X}")
    package = output / "sd/SLANGIDE"
    package.mkdir(parents=True, exist_ok=True)
    (package / "SLANGIDE.NEX").write_bytes(nex)
    report["FONT"] = {"image": len(font), "used": len(font)}
    report["NEX"] = {"bytes": len(nex)}
    report["pages"] = {"allocated": lay["PG_COUNT"], "bytes": lay["PG_COUNT"] * 8192}
    (output / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, info in report.items():
        print(f"{name:7s} {info}")
    print(f"Wrote {package / 'SLANGIDE.NEX'}")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assembler")
    parser.add_argument("--output", default=str(ROOT / "build"))
    parser.add_argument("--runtime", type=Path,
                        help="SLANG-compiler runtime directory (default: $SLANG_RUNTIME, else $SLANG_HOME/runtime)")
    args = parser.parse_args(argv)
    build(find_assembler(args.assembler), Path(args.output).resolve(), args.runtime)


if __name__ == "__main__":
    main()
