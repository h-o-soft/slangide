#!/usr/bin/env python3
"""Pack the SLANG zxn runtime fragments into SLANGZXN.SLB (docs/slb-format.md).

Usage: python3 tools/libpack.py [--assembler PATH] [--runtime DIR] [--output FILE]
           [--report FILE]

The fragments (; @name ...) are grouped into blocks: a fragment that does not
end in an unconditional RET/JP/JR/RETI/RETN falls through into the next one,
and a JR/DJNZ into another fragment pulls in every fragment in between. Each
block is assembled on its own and every 16-bit "symbol +- constant" word is
found twice, independently:
  1. by difference: ORG 0000H against 1234H, and each external symbol moved
     by 1111H one at a time;
  2. by scanning the source operands, with symbol classes taken from a whole
     library assembled at two origins.
Both must agree on every position. Any other use of a relocatable symbol
(HIGH/LOW, DB, two symbols, JR out of the block, ...) is refused. Standard
library only; the assembler is AILZ80ASM 1.0.31.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from build import find_assembler, layout, symbols  # noqa: E402


def slang_home():
    """The SLANG-compiler tree (read only), $SLANG_HOME, as an absolute path:
    the same tree as the slangc the tests compare with. Nothing is guessed:
    unset, it stops."""
    value = os.environ.get("SLANG_HOME")
    if not value:
        raise SystemExit("SLANG_HOME is not set: point it at a SLANG-compiler checkout "
                         "(docs/development.md)")
    if not Path(value).is_dir():
        raise SystemExit(f"SLANG_HOME is not a directory: {value}")
    return Path(value).resolve()


def runtime_dir():
    """The runtime fragments: $SLANG_RUNTIME, else $SLANG_HOME/runtime
    (--runtime of the tools comes before both)."""
    value = os.environ.get("SLANG_RUNTIME")
    path = Path(value).resolve() if value else slang_home() / "runtime"
    if not path.is_dir():
        raise SystemExit(f"{'SLANG_RUNTIME' if value else 'SLANG_HOME'}: no runtime at {path}")
    return path


# Load order of the zxn environment (runtime/env/zxn.env; runtime.yml is core.asm).
LIBRARY_FILES = ("core.asm", "libfloat.asm", "libzxn_base.asm", "libzxn_print.asm",
                 "libzxn_input.asm", "libzxn_file.asm", "libzxn_nextdaw.asm",
                 "libzxn_norom.asm")
# The other targets' libraries (tools/targets.py, targets/targets.json): the
# SLANG env's files that go into the IDE's SLB, in the env's order (all of
# them but libx1_sgl_lsx, which does not fit the 64K the compiler reads and is
# not wanted in the IDE).
ENV_FILES = {
    "x1": ("core.asm", "libfloat.asm", "liblsx_base.asm", "libx1_base.asm", "libx1_grp.asm",
           "liblsx_input.asm", "libx1_print.asm", "liblsx_file.asm", "libx1_pcg.asm",
           "libmag.asm", "libm8a.asm", "libx1_psg.asm", "libcompress.asm", "libsoroban.asm",
           "libx1_magic.asm", "libx1_arkos.asm", "libx1_banjo.asm"),
    # slang's runtime/env/msx2.env: MSX-DOS 2 / Nextor (the command-line compiler, host msx)
    "msx2": ("core.asm", "libfloat.asm", "libmsx2_base.asm", "liblsx_input.asm", "liblsx_print.asm",
             "libmsx2_file.asm", "libmsx_psg.asm", "libmsx_iot.asm", "libcompress.asm",
             "libsoroban.asm", "libmsx_grp.asm", "libmsx_spdrv.asm", "libmsx_vdp.asm"),
    "mz25slash": ("core.asm", "libfloat.asm", "libmz25iocs_print.asm", "libmz25iocs_input.asm", "libmz25slash_app_init.asm"),
}
# The IDE's own fragments for an env's SLB (as OVERRIDE_FILE for zxn).
KEEP_ORIGINALS = {"x1"}   # hosts whose stand-alone link takes NAME__ORIG (load_library)
ENV_OVERRIDES = {"x1": ROOT / "lib/x1_ide.asm", "msx2": ROOT / "lib/msx_cli.asm", "mz25slash": ROOT / "lib/mz25slash.asm"}
# The IDE host whose layout an env's SLB is made for (src/<host>/layout.inc): the env's name
# when they are the same.
ENV_HOSTS = {"msx2": "msx", "mz25slash": "mz2500"}


def env_values(runtime, env):
    """{ENV_TYPE, OS_TYPE} of runtime/env/<env>.env (for #IF)."""
    text = (runtime / "env" / f"{env}.env").read_text(encoding="utf-8")
    values = {}
    for key in ("env_type", "os_type"):
        m = re.search(rf"^{key}:\s*(\d+)", text, re.M)
        if not m:
            raise PackError(f"{env}.env: no {key}")
        values[key.upper()] = int(m.group(1))
    return values


# X__NOROM stands in for X when the source has CONST __NOROM = 1 (zxn.env
# norom), then X__LOWRAM for CONST __LOWRAM = page (zxn.env lowram). The
# number is the variant's bit in the SLB pairs and in the compiler's CV_VARIANTS.
VARIANTS = (("__NOROM", 1), ("__LOWRAM", 2))
ALONE_VARIANT = ("__ORIG", 4)   # KEEP_ORIGINALS hosts: the stand-alone link (ESC C, ESC W)
OVERRIDE_FILE = ROOT / "lib/zxn_ide.asm"
# Symbols the on-target linker defines (docs/slb-format.md).
# _BC.._SP are the system register works the compiler places in WORK.
LINKER_SYMBOLS = ("__WORK__", "__WORKEND__", "__IYWORK", "__IYEND", "MAIN", "RUNTIME_INIT",
                  "_BC", "_DE", "_HL", "_IX", "_IY", "_AF", "_CARRY", "_ZERO", "_SP", "__STACKTOP",
                  "__LOWRAM", "__MODTBL", "__WORKSIZE__")

# What a replacement fragment inherits from the one it replaces.
INHERITED = ("param_count", "function_type", "stack_cleanup", "result_type")

DIFF_ORG = 0x1234
EXT_SHIFT = 0x1111
EXT_BASE = 0x4000            # external k is EXT_BASE + 16 * k in the base images

REGISTERS = {"A", "B", "C", "D", "E", "H", "L", "I", "R", "F", "AF", "AF'", "BC", "DE", "HL",
             "SP", "IX", "IY", "IXH", "IXL", "IYH", "IYL", "NZ", "Z", "NC", "PO", "PE",
             "P", "M"}
WORD_REGS = {"BC", "DE", "HL", "SP", "IX", "IY"}
MNEMONICS = set("""ADC ADD AND BIT CALL CCF CP CPD CPDR CPI CPIR CPL DAA DEC DI DJNZ EI EX EXX
HALT IM IN INC IND INDR INI INIR JP JR LD LDD LDDR LDI LDIR NEG NOP OR OTDR OTIR OUT OUTD OUTI
POP PUSH RES RET RETI RETN RL RLA RLC RLCA RLD RR RRA RRC RRCA RRD RST SBC SCF SET SLA SRA SRL
SUB XOR SLL SL1 LDIX LDWS LDIRX LDDX LDDRX LDPIRX OUTINB MUL SWAPNIB MIRROR NEXTREG PIXELDN
PIXELAD SETAE TEST BSLA BSRA BSRL BSRF BRLC DB DW DS DEFB DEFW DEFS DEFM""".split())
FUNCTIONS = {"HIGH", "LOW"}
TOKEN = re.compile(r"""
    (?P<str>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
  | (?P<num>\$[0-9A-Fa-f]+|0[xX][0-9A-Fa-f]+|%[01]+|[0-9][0-9A-Fa-f]*[Hh]\b|[01]+[Bb]\b|[0-9]+)
  | (?P<id>\.?[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?'?)
  | (?P<op><<|>>|[-+*/%&|^~()!<>=,$])
  | (?P<ws>\s+)
""", re.X)


class PackError(Exception):
    pass


# --------------------------------------------------------------------------
# Fragments

@dataclass
class Fragment:
    name: str
    file: str
    order: int
    meta: dict = field(default_factory=dict)
    code: list = field(default_factory=list)       # source lines (preprocessed)
    init: list = field(default_factory=list)
    exists: list = field(default_factory=list)     # #if exists X -> depends on X
    user: set = field(default_factory=set)         # !NAME references
    label: str = ""                                # label emitted for the entry


def directive_of(line):
    return line.strip().split(";")[0].strip()


def else_defines(lines, start, name):
    """True when the #else part of the #if at lines[start] defines label `name`."""
    depth, in_else = 0, False
    for line in lines[start + 1:]:
        d = directive_of(line)
        if re.match(r"#if\b", d, re.I):
            depth += 1
        elif re.match(r"#endif\b", d, re.I):
            if depth == 0:
                return False
            depth -= 1
        elif re.match(r"#else\b", d, re.I) and depth == 0:
            in_else = True
        elif in_else and depth == 0 and (parse_line(line).label or "").upper() == name.upper():
            return True
    return False


IF_TOKEN = re.compile(r"\s*(\$[0-9A-Fa-f]+|0[xX][0-9A-Fa-f]+|[0-9][0-9A-Fa-f]*[hH]\b|[01]+[bB]\b|[0-9]+|"
                      r"[A-Za-z_][\w.]*|==|!=|<>|<=|>=|<<|>>|&&|\|\||[-+*/%&|^~!<>()])")
IF_BINARY = re.compile(r"\s*%([01]+)\b")   # %1010 where a value comes (else % is the remainder)
IF_ROUNDS = 256           # file_values / load_library: rounds to settle (a cycle stops sooner)
# Binary operators by level, loosest first (C's order; <> is !=).
IF_LEVELS = (("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!=", "<>"),
             ("<", "<=", ">", ">="), ("<<", ">>"), ("+", "-"), ("*", "/", "%"))


def if_value(expr, values, fragment):
    """#IF expr (#ELIF): the number it is. Names: values (the env's OS_TYPE,
    ENV_TYPE, defines; the file's EQUs), NAME_SPACE_DEFAULT.X as X. A name
    not there stops. Read by a grammar of its own:
    numbers and names, ( ), unary - + ~ !, the binary operators of
    IF_LEVELS; anything else (two operands in a row, an operator alone)
    stops too."""
    def fail(why):
        raise PackError(f"{fragment.name}: #IF {expr!r}: {why}")
    tokens, at = [], 0
    text = expr.strip()
    while at < len(text):
        binary_at = IF_BINARY.match(text, at)
        if binary_at and (not tokens or (isinstance(tokens[-1], str) and tokens[-1] != ")")):
            tokens.append(int(binary_at.group(1), 2))
            at = binary_at.end()
            continue
        m = IF_TOKEN.match(text, at)
        if not m:
            raise PackError(f"{fragment.name}: cannot read #IF {expr!r}")
        tok, at = m.group(1), m.end()
        if tok[0] == "$":
            tokens.append(int(tok[1:], 16))
        elif tok[:2].lower() == "0x":
            tokens.append(int(tok, 16))
        elif tok[0].isdigit():
            tokens.append(int(tok[:-1], 16) if tok[-1] in "hH" else
                          int(tok[:-1], 2) if tok[-1] in "bB" else int(tok))
        elif tok[0].isalpha() or tok[0] == "_":
            name = tok.upper()
            lib = (getattr(fragment, "meta", {}).get("lib") or "").upper()
            if name.startswith("NAME_SPACE_DEFAULT."):     # the default's
                name = name[len("NAME_SPACE_DEFAULT."):]
            elif "." not in name and lib and f"{lib}.{name}" in values:
                name = f"{lib}.{name}"                     # its namespace's, else the default's
            if name in values:
                tokens.append(int(values[name]))
            elif LETTER_HEX.fullmatch(tok):             # EEC0H: a number (no name of it)
                tokens.append(int(tok[:-1], 16))
            else:
                fail(f"{tok} is not known")
        else:
            tokens.append(tok)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def unary():
        tok = peek()
        if isinstance(tok, int):
            return take()
        if tok == "(":
            take()
            value = binary(0)
            if peek() != ")":
                fail("')' expected")
            take()
            return value
        if tok in ("-", "+", "~", "!"):
            take()
            value = unary()
            return {"-": -value, "+": value, "~": ~value, "!": int(not value)}[tok]
        fail("a number or a name expected" if tok is None else f"{tok!r} where a value is expected")

    def binary(level):
        if level == len(IF_LEVELS):
            return unary()
        left = binary(level + 1)
        while peek() in IF_LEVELS[level]:
            op = take()
            right = binary(level + 1)
            if op in ("/", "%") and right == 0:
                fail("division by 0")
            left = {"||": lambda: int(bool(left) or bool(right)), "&&": lambda: int(bool(left) and bool(right)),
                    "|": lambda: left | right, "^": lambda: left ^ right, "&": lambda: left & right,
                    "==": lambda: int(left == right), "!=": lambda: int(left != right),
                    "<>": lambda: int(left != right), "<": lambda: int(left < right),
                    "<=": lambda: int(left <= right), ">": lambda: int(left > right),
                    ">=": lambda: int(left >= right), "<<": lambda: left << right,
                    ">>": lambda: left >> right, "+": lambda: left + right, "-": lambda: left - right,
                    "*": lambda: left * right, "/": lambda: left // right,
                    "%": lambda: left % right}[op]()
        return left

    value = binary(0)
    if pos != len(tokens):
        fail(f"{tokens[pos]!r} after the value")
    return value


def label_key(fragment, label):
    """How #if exists knows a label: NAME, or NS.NAME for a label of a
    '; @lib NS' fragment that is not one of its entries."""
    lib = (getattr(fragment, "meta", {}).get("lib") or "").upper()
    entries = {fragment.label.upper(), *(a.upper() for a in getattr(fragment, "meta", {}).get("alias", []))}
    return f"{lib}.{label.upper()}" if lib and label.upper() not in entries else label.upper()


def exists_lookup(name, fragment, everywhere):
    """#if exists NAME in FRAGMENT -> (the key found in everywhere, the name
    it has once flattened), or None: NS.X in NS only, NAME_SPACE_DEFAULT.X
    outside any namespace, a bare X in the fragment's namespace and then
    outside (as flatten_names reads names)."""
    n = name.upper()
    lib = (getattr(fragment, "meta", {}).get("lib") or "").upper()
    if n.startswith("NAME_SPACE_DEFAULT."):
        keys = [n[len("NAME_SPACE_DEFAULT."):]]
    elif "." in n:
        keys = [n]
    else:
        keys = ([f"{lib}.{n}"] if lib else []) + [n]
    for key in keys:
        if key in everywhere:
            return key, key.replace(".", "__")
    return None


def equ_key(fragment, name):
    """Where an EQU's value is kept for #IF: NAME, or NS.NAME in a '; @lib NS'
    fragment."""
    lib = (getattr(fragment, "meta", {}).get("lib") or "").upper()
    return f"{lib}.{name.upper()}" if lib else name.upper()


def file_values(fragments, env=None, everywhere=None):
    """The EQUs of each file that are numbers (from numbers and earlier ones),
    in the branches #if / #elif / #else take: {file: {NAME: value}} for #IF.
    A branch's choice may use an EQU defined later in the file, so this starts
    from every EQU and goes again until the values stay (two
    branches defining one name give the taken one's value). "#if exists X"
    is decided as preprocess decides it (everywhere: the names defined; the
    #else part that defines X itself is taken). Also returns the
    labels each file defines in the branches taken: {file: {NAME}}."""
    files = {}
    for fragment in fragments:
        files.setdefault(fragment.file, []).append(fragment)
    equ = re.compile(r"\s*([A-Za-z_]\w*)\s*:?\s+EQU\s+([^;]+)", re.I)
    out, out_labels = {}, {}
    for name, members in files.items():
        values, labels, seen = None, set(), []
        for _ in range(IF_ROUNDS):
            found, labels = {}, set()
            known = {**(env or {}), **(values if values is not None else {})}
            for fragment in members:
                for lines in (fragment.code, fragment.init):
                    stack, taken = [], []
                    for i, line in enumerate(lines):
                        d = directive_of(line)
                        exists = re.match(r"#if\s+exists\s+(\S+)\s*$", d, re.I)
                        expr = None if exists else re.match(r"#(if|elif)\s+(.+)$", d, re.I)
                        active = all(s is not False for s in stack)
                        if exists:
                            name_x = exists.group(1)
                            present = False if else_defines(lines, i, name_x) else \
                                exists_lookup(name_x, fragment, everywhere or set()) is not None
                            stack.append(present if active else False)
                            taken.append(present)
                        elif expr and expr.group(1).lower() == "if":
                            value = False
                            if active:
                                try:
                                    value = bool(if_value(expr.group(2), {**known, **found}, fragment))
                                except PackError:
                                    value = None
                            stack.append(value)
                            taken.append(value)
                        elif expr and stack:
                            outer = all(s is not False for s in stack[:-1])
                            if taken[-1] is True or not outer:
                                stack[-1] = False
                            elif taken[-1] is None:
                                stack[-1] = None
                            else:
                                try:
                                    stack[-1] = bool(if_value(expr.group(2), {**known, **found}, fragment))
                                except PackError:
                                    stack[-1] = None
                                taken[-1] = stack[-1]
                        elif re.match(r"#else\b", d, re.I) and stack:
                            stack[-1] = None if taken[-1] is None else (not taken[-1])
                            taken[-1] = True if taken[-1] is not None else None
                        elif re.match(r"#endif\b", d, re.I) and stack:
                            stack.pop()
                            taken.pop()
                        elif active and not d.startswith("#"):
                            label = parse_line(line).label
                            if label and not label.startswith("."):
                                labels.add(label_key(fragment, label))
                            m = equ.match(line)
                            if m:
                                try:
                                    found[equ_key(fragment, m.group(1))] = if_value(
                                        m.group(2), {**known, **found}, fragment)
                                except PackError:
                                    pass
            if values is None:                       # the first round: every EQU, as before
                values = {}
                for fragment in members:
                    for line in fragment.code + fragment.init:
                        m = equ.match(line)
                        if m:
                            try:
                                values[equ_key(fragment, m.group(1))] = if_value(m.group(2), values, fragment)
                            except PackError:
                                pass
                continue
            if found == values:
                break
            if found in seen:
                raise PackError(f"{name}: #IF values go round without settling: "
                                + ", ".join(sorted(k for k in found if found.get(k) != values.get(k))))
            seen.append(values)
            values = found
        else:                                        # (N EQU N + 1: never the same)
            raise PackError(f"{name}: #IF values do not settle in {IF_ROUNDS} rounds: "
                            + ", ".join(sorted(k for k in found if found.get(k) != (seen[-1] if seen else {}).get(k))))
        out[name], out_labels[name] = values, labels
    return out, out_labels


def preprocess(lines, fragment, defined, everywhere, values=None):
    """#if exists X ... #else ... #endif and !NAME -> NAME.

    When the #else part defines X itself (libfloat: f24add and f24mul both
    carry a return_CDE there), the #else part is used: the fragment stays
    self-contained and needs no other block. A second copy of X is renamed
    X__<fragment>. Otherwise X exists when some fragment defines it, and the
    fragment then depends on that one. `defined` collects the labels kept."""
    out, stack, rename, taken = [], [], {}, []
    values = values or {}
    for i, line in enumerate(lines):
        directive = directive_of(line)
        match = re.match(r"#if\s+exists\s+(\S+)\s*$", directive, re.I)
        expr = None if match else re.match(r"#(if|elif)\s+(.+)$", directive, re.I)
        if expr and expr.group(1).lower() == "if":
            value = bool(if_value(expr.group(2), values, fragment)) if all(stack) else False
            stack.append(value)
            taken.append(value)
            continue
        if expr:                                             # #ELIF
            if not stack:
                raise PackError(f"{fragment.name}: #elif without #if")
            outer = all(stack[:-1])
            value = (not taken[-1]) and outer and bool(if_value(expr.group(2), values, fragment))
            stack[-1] = value
            taken[-1] = taken[-1] or value
            continue
        if match:
            name = match.group(1)
            if else_defines(lines, i, name):
                present = False
                if name.upper() in defined and all(stack):
                    rename[name.upper()] = f"{name}__{fragment.name}"
            else:
                found = exists_lookup(name, fragment, everywhere)
                present = found is not None
                if present and all(stack):
                    fragment.exists.append(found[1])    # (the name flattened: NS__X)
            stack.append(present)
            taken.append(present)
            continue
        if re.match(r"#else\b", directive, re.I):
            if not stack:
                raise PackError(f"{fragment.name}: #else without #if")
            stack[-1] = not taken[-1]
            taken[-1] = True
            continue
        if re.match(r"#endif\b", directive, re.I):
            if not stack:
                raise PackError(f"{fragment.name}: #endif without #if")
            stack.pop()
            taken.pop()
            continue
        if directive.startswith("#"):
            raise PackError(f"{fragment.name}: unsupported directive {directive!r}")
        if not all(stack):
            continue
        for old, new in rename.items():
            line = re.sub(rf"(?<![\w.]){re.escape(old)}(?!\w)", new, line, flags=re.I)
        label = parse_line(line).label
        if label and not label.startswith("."):
            defined.add(label.upper())
        for user in re.findall(r"!\s*(\w+)", strip_comment(line)):
            fragment.user.add(user)
        out.append(re.sub(r"!\s*(\w+)", r"\1", line) if "!" in strip_comment(line) else line)
    if stack:
        raise PackError(f"{fragment.name}: #if without #endif")
    return out


def parse_fragments(text, file, start):
    """Same rules as SLANG-compiler RuntimeParser: '; @key value' lines."""
    fragments, current, in_init = [], None, False
    for raw in text.split("\n"):
        line = raw.rstrip("\r")
        if line.lstrip().startswith("; @"):
            meta = line.lstrip()[3:]
            key, _, value = meta.partition(" ")
            key, value = key.strip().lower(), value.strip()
            if key == "name":
                current = Fragment(value, file, start + len(fragments))
                fragments.append(current)
                in_init = False
            elif current is None:
                continue
            elif key == "init_code":
                in_init = True
            elif key == "end_init":
                in_init = False
            elif key in ("calls", "works", "alias"):
                current.meta.setdefault(key, []).extend(
                    item.strip() for item in value.split(",") if item.strip())
            else:
                current.meta[key] = value
            continue
        if current is not None:
            (current.init if in_init else current.code).append(line)
    for fragment in fragments:
        fragment.code, fragment.init = trim(fragment.code), trim(fragment.init)
    return fragments


def trim(lines):
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def variant_base(name, alone=False):
    """(X, bit) for X__NOROM or X__LOWRAM (and X__ORIG when alone), else (None, 0)."""
    name = name.upper()
    for suffix, bit in VARIANTS + ((ALONE_VARIANT,) if alone else ()):
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[:-len(suffix)], bit
    return None, 0


def load_library(runtime_dir, files=LIBRARY_FILES, override=OVERRIDE_FILE, env=None,
                 keep_originals=False):
    """All fragments in load order. A fragment of lib/zxn_ide.asm replaces the
    one of the same name; the original stays as NAME__ORIG when it is called.
    keep_originals (x1): every original stays as NAME__ORIG, the variant a
    stand-alone link reads in NAME's place (ALONE_VARIANT, variant_pairs)."""
    fragments = []
    for file in files:
        fragments += parse_fragments((runtime_dir / file).read_text(encoding="utf-8"),
                                     file, len(fragments))
    if env is not None:              # slangc's placeholder: the linker's RUNTIME_INIT (as zxn_ide.asm);
        for f in fragments:          #  the work's size: one linker symbol (__WORKSIZE__)
            f.code = [re.sub(r"__WORKEND__\s*-\s*__WORK__", "__WORKSIZE__",
                             re.sub(r"<<CALLINITIALIZER>>", "CALL RUNTIME_INIT", l)) for l in f.code]
    # The same name in a later file wins, as slangc's (x1: VTOS in core.asm
    # and libx1_print.asm, SASC in core.asm and liblsx_base.asm). Within
    # one file it is a mistake.
    by_name = {}
    for fragment in fragments:
        earlier = by_name.get(fragment.name.upper())
        if earlier is not None and earlier.file == fragment.file:
            raise PackError(f"duplicate fragment {fragment.name}")
        by_name[fragment.name.upper()] = fragment
        fragment.label = fragment.name
    fragments = [f for f in fragments if by_name[f.name.upper()] is f]
    overrides = parse_fragments(override.read_text(encoding="utf-8"), override.name,
                                len(fragments)) if override else []
    called = {c.upper() for o in overrides for c in o.meta.get("calls", [])}
    dropped = set()
    for new in overrides:
        old = by_name.get(new.name.upper())
        new.label = new.name
        if old is None:
            continue
        # The replacement keeps the public face of the original: its aliases
        # and its signature (@param_count, @function_type, @stack_cleanup,
        # @result_type) unless it gives its own.
        for key in INHERITED:
            if key in old.meta and key not in new.meta:
                new.meta[key] = old.meta[key]
        for alias in old.meta.get("alias", []):
            new.meta.setdefault("alias", []).append(alias)
        orig = new.name + "__ORIG"
        new.replaces = True             # (KEEP_ORIGINALS: its original must stay: pack)
        if keep_originals and old.meta.get("alias"):
            raise PackError(f"{old.name}: a stand-alone link would take the IDE's for its alias")
        if keep_originals or orig.upper() in called:
            old.name = old.label = orig
            old.meta.pop("alias", None)
        else:
            dropped.add(old.name.upper())
    if keep_originals:                  # a JR from an original to a replaced name: a JP,
        replaced_names = {o.name.upper() for o in overrides}   # to the piece in X's place
        for old in (by_name[n] for n in replaced_names if n in by_name):   # (x1: PCHR's JR PRT)
            for part in ("code", "init"):
                lines = []
                for raw in getattr(old, part):
                    line = parse_line(raw)
                    if line.mnemonic in ("JR", "DJNZ") and line.operands[-1].upper() in replaced_names:
                        if line.mnemonic == "DJNZ":
                            raise PackError(f"{old.name}: DJNZ to {line.operands[-1]}, which is replaced")
                        raw = re.sub(r"\bJR\b", "JP", raw, count=1, flags=re.IGNORECASE)
                    lines.append(raw)
                setattr(old, part, lines)
        for before, after in zip(fragments, fragments[1:]):           # a fallthrough into a
            base = after.name.upper().removesuffix("__ORIG")            #  replaced one: a JP to
            if after.name.upper().endswith("__ORIG") and base in replaced_names \
                    and before.file == after.file and fragment_falls(before):   # it, too (x1:
                before.code.append(f"JP {after.name[:-len('__ORIG')]}")      #  PHEX into PRT)
    # The IDE's own X wins over the runtime's X__NOROM and X__LOWRAM (its
    # SLANGINIT keeps the IDE's IM 2); lib/zxn_ide.asm gives its own variants.
    replaced = {o.name.upper() for o in overrides}
    for fragment in fragments:
        base, _ = variant_base(fragment.name)
        if base is None:
            continue
        if base not in by_name:
            raise PackError(f"{fragment.name} has no {base} to replace")
        if base in replaced:
            dropped.add(fragment.name.upper())
    for fragment in overrides:
        base, _ = variant_base(fragment.name)
        if base is not None and base not in by_name and base not in replaced:
            raise PackError(f"{fragment.name} has no {base} to replace")
    fragments = [f for f in fragments if f.name.upper() not in dropped] + overrides
    everywhere = {f.label.upper() for f in fragments}
    for fragment in fragments:
        for line in fragment.code + fragment.init:
            label = parse_line(line).label if not line.strip().startswith("#") else ""
            if label and not label.startswith("."):
                everywhere.add(label_key(fragment, label))
    seen = []                           # the labels of the branches taken, to
    for _ in range(IF_ROUNDS):          #  where they stay
        per_file, labels = file_values(fragments, env, everywhere)
        taken = {f.label.upper() for f in fragments}.union(*labels.values())
        if taken == everywhere:
            break
        if taken in seen:
            raise PackError("#if exists: the labels taken go round without settling: "
                            + ", ".join(sorted(taken ^ everywhere)))
        seen.append(everywhere)
        everywhere = taken
    else:
        raise PackError(f"#if exists: the labels taken do not settle in {IF_ROUNDS} rounds")
    defined = set()
    for index, fragment in enumerate(fragments):
        fragment.order = index
        defined.add(fragment.label.upper())
        values = {**(env or {}), **per_file.get(fragment.file, {})}
        fragment.code = preprocess(fragment.code, fragment, defined, everywhere, values)
        if fragment.init:
            defined.add(fragment.label.upper() + "_INITIALIZE")
        fragment.init = preprocess(fragment.init, fragment, defined, everywhere, values)
        expand_macros(fragment)         # (after #IF: the taken branch's MACRO)
    flatten_names(fragments)
    return fragments


QUALIFIED = re.compile(r"(?<![\w.$])([A-Za-z_]\w*)\.([A-Za-z_]\w*)")
WORD = re.compile(r"(?<![\w.$\x01])(\.?[A-Za-z_]\w*)(?![\w.])")
LETTER_HEX = re.compile(r"[A-Fa-f][0-9A-Fa-f]*[Hh]")


def map_code(line, fn):
    """fn applied to the code of a line (not its comment, not its strings)."""
    code = strip_comment(line)
    rest = line[len(code):] if line.startswith(code) else ""
    parts = re.split(r"(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')", code)
    for i in range(0, len(parts), 2):
        parts[i] = fn(parts[i])
    return "".join(parts) + rest


def flatten_names(fragments):
    """AILZ80ASM's names as slangc writes them, made plain names libpack and the
    SLB can hold (x1 and x1native):
    - NAME_SPACE_DEFAULT.X is X;
    - the fragments of '; @lib NS' are in namespace NS: their entries (the
      fragment's name, its aliases) keep their names, their other labels
      become NS__X, also NS.X written elsewhere; their @works keep their
      plain names, and NS.W written anywhere is W;
    - a local label .L of label G written G.L elsewhere becomes G__L, and so
      do the other locals of G (a global label in their midst would start a
      new scope for the ones after it); other locals stay;
    - a hex number written with a letter first (EEC0H) is 0EEC0H.
    Nothing changes for a library without these (zxn)."""
    namespaces = {}                                  # NS -> {LABEL: new name}
    works_of = set()                                 # (NS, W): NS's @works
    for f in fragments:
        ns = f.meta.get("lib")
        if not ns:
            continue
        names = namespaces.setdefault(ns.upper(), {})
        own = {f.label.upper(), *(a.upper() for a in f.meta.get("alias", []))}
        kept = []
        for raw in f.code:
            alias = re.match(r"\s*(\w+)\s*:?\s+EQU\s+NAME_SPACE_DEFAULT\.(\w+)\s*(;.*)?$", raw, re.I)
            if alias:                                # (NS's X standing for the default's X)
                names[alias.group(1).upper()] = alias.group(2)
                continue
            kept.append(raw)
        f.code = kept
        for raw in f.code + f.init:
            label = parse_line(raw).label
            if label and not label.startswith(".") and label.upper() not in own and label.upper() not in names:
                names[label.upper()] = f"{ns}__{label}"
        for name in own:                             # (its entries keep their names)
            names[name] = name if name != f.label.upper() else f.label
        for item in f.meta.get("works", []):         # (its @works: NS.W is W; a work
            work = item.partition(":")[0].strip()    #  keeps its plain name, as before)
            names.setdefault(work.upper(), work)
            works_of.add((ns.upper(), work.upper()))
    # locals written G.L somewhere
    wanted = set()
    for f in fragments:
        for raw in f.code + f.init:
            for g, l in QUALIFIED.findall(strip_comment(raw)):
                if g.upper() != "NAME_SPACE_DEFAULT" and g.upper() not in namespaces:
                    wanted.add((g.upper(), l.upper()))
    locals_of = {}                                   # G -> its locals
    for f in fragments:
        for part, scope in ((f.code, f.label), (f.init, f.label + "_INITIALIZE")):
            for raw in part:
                label = parse_line(raw).label
                if label and not label.startswith("."):
                    scope = label
                elif label:
                    locals_of.setdefault(scope.upper(), set()).add(label[1:].upper())
    for g in {g for g, _ in wanted}:
        wanted |= {(g, l) for l in locals_of.get(g, ())}
    labels = set()
    for f in fragments:
        labels.add(f.label.upper())
        for raw in f.code + f.init:
            label = parse_line(raw).label
            if label:
                labels.add(label.upper())

    default_labels = set()                           # the labels outside any @lib
    for f in fragments:
        if not f.meta.get("lib"):
            default_labels.add(f.label.upper())
            for raw in f.code + f.init:
                label = parse_line(raw).label
                if label and not label.startswith("."):
                    default_labels.add(label.upper())

    works_written = []                               # NS.W met: (W, NS.W as written)

    def flat_global(g, ns):
        """G's name as flattened: in the namespace NS of the fragment that
        writes it, else the default namespace's G, else the one namespace
        that has it, else G (a local promoted is G__L of that
        name)."""
        if g.upper() in ns:
            return ns[g.upper()]
        if g.upper() in default_labels:
            return g
        found = {names[g.upper()] for names in namespaces.values() if g.upper() in names}
        return found.pop() if len(found) == 1 else g

    for f in fragments:
        ns = namespaces.get((f.meta.get("lib") or "").upper(), {})

        def qualified(m, ns=ns):
            g, l = m.group(1), m.group(2)
            if g.upper() == "NAME_SPACE_DEFAULT":
                return "\x01" + l                   # (not the namespace's: kept as it is)
            if g.upper() in namespaces and l.upper() in namespaces[g.upper()]:
                if (g.upper(), l.upper()) in works_of:      # (decided once every name is
                    works_written.append((namespaces[g.upper()][l.upper()], m.group(0)))
                    return f"\x02{len(works_written) - 1}\x03"  #  flattened: see below)
                return namespaces[g.upper()][l.upper()]
            if (g.upper(), l.upper()) in wanted:
                return f"{flat_global(g, ns)}__{l}"
            return m.group(0)

        for part in ("code", "init"):                # (@init_code: its own scope, as
            out = []                                 #  the assembler sees it)
            scope = f.label if part == "code" else f.label + "_INITIALIZE"
            for raw in getattr(f, part):
                label = parse_line(raw).label
                if label and not label.startswith("."):
                    scope = label

                def word(m, scope=scope):
                    w = m.group(1)
                    if w.startswith("."):
                        if (scope.upper(), w[1:].upper()) in wanted:
                            return f"{flat_global(scope, ns)}__{w[1:]}"
                        return w
                    if w.upper() in ns:
                        return ns[w.upper()]
                    if LETTER_HEX.fullmatch(w) and w.upper() not in labels:
                        return "0" + w
                    return w

                line = map_code(raw, lambda code, q=qualified: WORD.sub(word, QUALIFIED.sub(q, code)).replace("\x01", ""))
                if label and label.startswith(".") and (scope.upper(), label[1:].upper()) in wanted:
                    line = re.sub(r"^(\s*\w+)(?!\w|:)", r"\1:", line, count=1)   # (a global label now)
                out.append(line)
            setattr(f, part, out)
        if (f.label.upper()) in ns:
            f.label = ns[f.label.upper()]
    if not works_written:
        return
    # NS.W is the work W unless the assembler will see a label W too (any
    # fragment's label as flattened, entry, alias or initializer): then it is
    # left as written, not resolved, and the fragment is refused
    seen = set()
    for f in fragments:
        seen.add(f.label.upper())
        seen.update(a.upper() for a in f.meta.get("alias", []))
        if f.init:
            seen.add(f.label.upper() + "_INITIALIZE")
        for raw in f.code + f.init:
            label = parse_line(raw).label
            if label and not label.startswith("."):
                seen.add(label.upper())

    def work(m):
        w, written = works_written[int(m.group(1))]
        return written if w.upper() in seen else w

    for f in fragments:
        f.code = [re.sub(r"\x02(\d+)\x03", work, raw) for raw in f.code]
        f.init = [re.sub(r"\x02(\d+)\x03", work, raw) for raw in f.init]


# --------------------------------------------------------------------------
# Lines

def strip_comment(line):
    out, quote = [], None
    for ch in line:
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            # AF' is a register, not a quote
            if ch == "'" and "".join(out).upper().endswith("AF"):
                out.append(ch)
                continue
            quote = ch
        elif ch == ";":
            break
        out.append(ch)
    return "".join(out).rstrip()


@dataclass
class Line:
    text: str            # without comment
    label: str = ""      # label defined on this line ('.x' for a local)
    equ: str = ""        # EQU expression
    mnemonic: str = ""
    operands: list = field(default_factory=list)


def split_operands(text):
    parts, depth, current, quote = [], 0, "", None
    for ch in text:
        if quote:
            current += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'" and not current.strip().upper().endswith("AF"):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(current.strip())
            current = ""
            continue
        current += ch
    if current.strip():
        parts.append(current.strip())
    return parts


MACRO_START = re.compile(r"^\s*([A-Za-z_]\w*)\s+MACRO\s*$", re.I)
MACRO_END = re.compile(r"^\s*ENDM\s*$", re.I)


def expand_macros(fragment):
    """A fragment's MACROs (without parameters: libx1_sgl_lsx's) taken out
    of its code and each use put in their place, as the assembler would."""
    for part in ("code", "init"):
        macros, kept, name, body = {}, [], None, []
        for raw in getattr(fragment, part):
            text = strip_comment(raw)
            if name is None:
                match = MACRO_START.match(text)
                if match:
                    name, body = match.group(1).upper(), []
                else:
                    kept.append(raw)
            elif MACRO_END.match(text):
                macros[name], name = body, None
            else:
                label = parse_line(raw).label
                if label and not label.startswith("."):      # (#if exists would see it
                    raise PackError(f"{fragment.name}: a label in MACRO {name}")   #  used or not)
                body.append(raw)
        if name is not None:
            raise PackError(f"{fragment.name}: MACRO {name} has no ENDM")
        if not macros:
            continue

        def expand(lines, depth):
            out = []
            for raw in lines:
                line = parse_line(raw)
                if line.mnemonic in macros and not line.operands:
                    if depth > 8:
                        raise PackError(f"{fragment.name}: MACRO {line.mnemonic} calls itself")
                    if line.label:
                        out.append(f"{line.label}:")
                    out += expand(macros[line.mnemonic], depth + 1)
                else:
                    out.append(raw)
            return out
        setattr(fragment, part, expand(kept, 0))


def parse_line(raw):
    text = strip_comment(raw)
    line = Line(text.strip())
    rest = text
    match = re.match(r"^(\.?[A-Za-z_][\w.]*)\s+EQU\s+(.+)$", text.strip(), re.I)
    if match:
        line.label, line.equ = match.group(1), match.group(2).strip()
        return line
    match = re.match(r"^\s*(\.?[A-Za-z_][\w.]*):(.*)$", text) or \
        re.match(r"^\s*(\.[A-Za-z_]\w*)(\s.*|)$", text)
    if match:
        line.label, rest = match.group(1), match.group(2)
    rest = rest.strip()
    if rest:
        mnemonic, _, operands = rest.partition(" ")
        if "\t" in mnemonic:
            mnemonic, _, more = mnemonic.partition("\t")
            operands = more + " " + operands
        line.mnemonic = mnemonic.upper()
        line.operands = split_operands(operands.strip())
    return line


def tokens(expression):
    pos, out = 0, []
    while pos < len(expression):
        match = TOKEN.match(expression, pos)
        if not match:
            raise PackError(f"cannot read {expression!r}")
        pos = match.end()
        kind = match.lastgroup
        if kind != "ws":
            out.append((kind, match.group()))
    return out


def identifiers(expression):
    return [value for kind, value in tokens(expression)
            if kind == "id" and value.upper() not in REGISTERS and value.upper() not in FUNCTIONS]


def ends_flow(line):
    """True for an unconditional RET, JP, JR, RETI or RETN."""
    if line.mnemonic in ("RET", "RETI", "RETN"):
        return not line.operands
    if line.mnemonic in ("JP", "JR"):
        return len(line.operands) == 1
    return False


# --------------------------------------------------------------------------
# Assembling

class Assembler:
    def __init__(self, path, workdir):
        self.path, self.workdir, self.count = path, Path(workdir), 0
        self.lock = threading.Lock()

    def run(self, source, defines):
        """Assemble `source` (text); returns (bytes, symbols, listing lines).
        Safe to call from several threads: each call gets its own file stem."""
        with self.lock:
            self.count += 1
            stem = self.workdir / f"a{self.count}"
        Path(str(stem) + ".asm").write_text(source, encoding="utf-8")
        command = [self.path, "-i", str(stem) + ".asm", "-bin", str(stem) + ".bin",
                   "-sym", str(stem) + ".sym", "-lst", str(stem) + ".lst", "-f", "-gap", "0"]
        if defines:
            command += ["-dl", *(f"{k}={v}" for k, v in defines.items())]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode or not re.search(r"^0 error\(s\)", result.stdout, re.M):
            errors = [l for l in result.stdout.splitlines() if re.search(r"E\d{4}", l)]
            raise PackError("assembly failed: " + ("; ".join(errors) or result.stdout[-400:]))
        listing = Path(str(stem) + ".lst").read_text(encoding="utf-8-sig").splitlines()
        return Path(str(stem) + ".bin").read_bytes(), symbols(Path(str(stem) + ".sym")), listing


def line_offsets(listing):
    """Listing marker ';@n' -> byte offset of that source line."""
    offsets = {}
    for text in listing:
        match = re.search(r";@(\d+)\s*$", text)
        if match and re.match(r"^[0-9A-F]{6} ", text):
            offsets[int(match.group(1))] = int(text[:6], 16)
    return offsets


# --------------------------------------------------------------------------
# Blocks

@dataclass
class Block:
    index: int
    fragments: list
    init_of: object = None                       # Fragment whose @init_code this is
    lines: list = field(default_factory=list)    # (Line, fragment) in emit order
    labels: dict = field(default_factory=dict)   # global label -> offset
    code: bytes = b""
    relocs: list = field(default_factory=list)   # offsets of internal words
    externs: list = field(default_factory=list)  # (offset, kind, name, addend)
    deps: set = field(default_factory=set)       # names this block needs
    works: list = field(default_factory=list)    # (label, size, align)
    high_at: dict = field(default_factory=dict)  # one-byte own references: offset ->
                                                 #  (the label, its offset, added)

    @property
    def name(self):
        if self.init_of is not None:
            return self.init_of.label + "_INITIALIZE"
        return self.fragments[0].label


BLOCK_END = "__LIBPACK_BLOCK_END__"


def emit(block):
    """Assembly source of one block; every line carries a ';@n' marker."""
    out = [" ORG __ORG__"]
    block.lines = []
    pieces = ([(block.init_of, block.name, [block.name + ":"] + block.init_of.init)]
              if block.init_of is not None else
              [(f, f.label, [f.label + ":"] + f.code) for f in block.fragments])
    for fragment, base, lines in pieces:
        for raw in lines:
            line = parse_line(raw)
            n = len(block.lines)
            block.lines.append((line, fragment))
            if not line.text:
                continue
            if line.equ:
                out.append(f"{line.label} EQU {line.equ} ;@{n}")
                continue
            out.append(f"{render(line, base)} ;@{n}")
    out.append(f"{BLOCK_END}:")             # (where it ends: a DS at the end is not
    return "\n".join(out) + "\n"           #  in the assembler's binary)


def fragment_falls(fragment):
    """True when the fragment runs on into the next one. An empty fragment
    that only holds EQU constants or @works (ZXNCALLS, ZXNWORK) is never run.
    An empty one without them is an extra entry (NOTHL) and runs into the
    next fragment."""
    code = [l for l in (parse_line(x) for x in fragment.code) if l.mnemonic]
    while code and code[-1].mnemonic == "ALIGN":     # (padding: what is before it
        code.pop()                                   #  decides)
    last = code[-1] if code else None
    holder = not code and (fragment.meta.get("works") or
                           any(parse_line(l).equ for l in fragment.code))
    return not holder and not (last and (ends_flow(last) or last.mnemonic in
                                         ("DB", "DW", "DS", "DEFB", "DEFW", "DEFS", "DEFM")))


def group_blocks(fragments, labels_of):
    """Blocks are the units assembled and checked on the PC: fragments joined
    by a fallthrough or a JR/DJNZ between them (same file)."""
    owner = {}
    for fragment in fragments:
        for label in labels_of[fragment.order]:
            owner[label.upper()] = fragment
    parent = list(range(len(fragments)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(a, b):
        # Members keep their load order inside the block; the fragments in
        # between need not come along, as a JR only gets shorter without them.
        if a.file != b.file:
            raise PackError(f"{a.name} and {b.name} would join across files")
        parent[find(b.order)] = find(a.order)

    falls = {}
    for fragment in fragments:
        code = [l for l in (parse_line(x) for x in fragment.code) if l.mnemonic]
        falls[fragment.order] = fragment_falls(fragment)
        for line in code:
            if line.mnemonic in ("JR", "DJNZ"):
                target = line.operands[-1]
                if not target.startswith(".") and target.upper() in owner:
                    other = owner[target.upper()]
                    if other is not fragment:
                        join(fragment, other)
    for fragment in fragments:
        if falls[fragment.order]:
            nxt = fragment.order + 1
            if nxt >= len(fragments) or fragments[nxt].file != fragment.file:
                raise PackError(f"{fragment.name} falls through past the end of {fragment.file}")
            join(fragment, fragments[nxt])
    groups = {}
    for fragment in fragments:
        groups.setdefault(find(fragment.order), []).append(fragment)
    return [sorted(g, key=lambda f: f.order) for g in groups.values()], falls


@dataclass
class Library:
    fragments: list
    blocks: list
    names: dict                   # NAME -> (block index, offset, Fragment or None)
    works: list                   # [(label, size, align)] in load order, unique
    absolutes: dict               # NAME -> value
    falls: dict
    refused: list
    warnings: list
    assemblies: int = 0
    variants: list = field(default_factory=list)   # [(piece X, piece X__V, bit)]
    data: set = field(default_factory=set)          # the data labels (write_slb keeps them)


def broken_fragments(fragments, refused=None, host="zxn"):
    """Fragments with a name nothing defines (as classify sees them), the ones
    libpack refused ({name: why}), and the ones that call those (@calls):
    {name: why}. slangc fails only when such a fragment is used; libpack (env
    packs) leaves them out and says so. host: whose layout.inc names count."""
    lay = layout(host)
    work_names = {item.partition(":")[0].strip().upper()
                  for f in fragments for item in f.meta.get("works", [])}
    defined = set()
    for f in fragments:
        defined.add(f.label.upper())
        if f.init:
            defined.add(f.label.upper() + "_INITIALIZE")
        for raw in f.code + f.init:
            label = parse_line(raw).label
            if label and not label.startswith("."):
                defined.add(label.upper())
    user = {u.upper() for f in fragments for u in f.user}
    bad = dict(refused or {})
    for f in fragments:
        for raw in f.code + f.init:
            line = parse_line(raw)
            if line.mnemonic.upper() == "ALIGN":         # (a piece's start is
                try:                                      #  aligned; its ALIGN pads from it)
                    align_of(f)
                except PackError as error:
                    bad.setdefault(f.name, str(error))
            for expr in line.operands + ([line.equ] if line.equ else []):
                for ident in identifiers(expr):
                    key = ident.upper()
                    if not (ident.startswith(".") or key in defined or key in work_names or key in user
                            or key in LINKER_SYMBOLS or ident in lay):
                        bad.setdefault(f.name, f"{ident} is not defined")
    owners = {}                         # a name -> the fragments that give it: their
    def give(name, f):                  #  labels, @works and initializers
        owners.setdefault(name.upper(), set()).add(f.name)
    for f in fragments:
        give(f.label, f)
        if f.init:
            give(f.label + "_INITIALIZE", f)
        for item in f.meta.get("works", []):
            give(item.partition(":")[0].strip(), f)
        for raw in f.code + f.init:
            label = parse_line(raw).label
            if label and not label.startswith("."):
                give(label, f)
    refs = {}                           # what each one names: operands, #if exists
    for f in fragments:
        names = {e.upper() for e in f.exists}
        for raw in f.code + f.init:
            line = parse_line(raw)
            for expr in line.operands + ([line.equ] if line.equ else []):
                names.update(i.upper() for i in identifiers(expr))
        refs[f.name] = sorted(names)
    while True:
        changed = True
        while changed:
            changed = False
            for f in fragments:
                if f.name in bad:
                    continue
                hit = next((r for r in refs[f.name] if f.name not in owners.get(r, {f.name})
                            and owners[r] <= set(bad)), None)    # (every one that gives it goes)
                if hit:
                    bad[f.name] = f"uses {hit}"
                    changed = True
                    continue
                for c in f.meta.get("calls", []):
                    if c in bad or c.upper() in {b.upper() for b in bad}:
                        bad[f.name] = f"calls {c}"
                        changed = True
                        break
            for a, b in zip(fragments, fragments[1:]):        # (in the file's order, before any
                if a.name not in bad and b.name in bad and a.file == b.file and fragment_falls(a):
                    bad[a.name] = f"falls into {b.name}"    #  is left out)
                    changed = True
        # A label two of the fragments that stay define (as flattened: SPDRV's
        # and SPDRV2's EQUs of one name in one namespace): the later one cannot
        # be assembled with the earlier, and goes too; then again what that
        # takes with it. (Among the ones that stay: one left out for its own
        # reason does not keep a name from another.)
        first, again = {}, False
        for f in fragments:
            if f.name in bad:
                continue
            labels = [label for label in (parse_line(raw).label for raw in f.code + f.init)
                      if label and not label.startswith(".")]
            clash = next((label for label in labels if first.get(label.upper(), f.name) != f.name), None)
            if clash:                   # (left out: none of its labels is kept for it)
                bad[f.name] = f"{clash} is also defined by {first[clash.upper()]}"
                again = True
                continue
            for label in labels:
                first.setdefault(label.upper(), f.name)
        if not again:
            return bad


def work_size_warnings(fragments):
    """A @works name declared by two fragments with different sizes (or
    alignments): classify keeps the largest; say so."""
    sizes = {}
    for fragment in fragments:
        align = int(fragment.meta.get("works_align", "0") or 0)
        for i, item in enumerate(fragment.meta.get("works", [])):
            label, _, size = item.partition(":")
            sizes.setdefault(label.strip().upper(), {}).setdefault(
                (int(size), align if i == 0 else 0), []).append(fragment.name)
    return [f"@works {name}: " + ", ".join(f"{size}" + (f" (aligned {a})" if a else "")
                                            + f" in {'/'.join(names)}"
                                            for (size, a), names in sorted(declared.items()))
            + "; the largest is kept"
            for name, declared in sorted(sizes.items()) if len(declared) > 1]


def classify(asm, fragments, host="zxn"):
    """Assemble the whole library at two origins: every symbol is absolute
    (same value) or relocatable. Also returns the externals that are needed.
    host: the layout.inc that gives the IDE's names (RT_*, RR_*)."""
    lay = layout(host)
    works = []
    seen = {}                                        # NAME -> its index in works
    for fragment in fragments:
        items = fragment.meta.get("works", [])
        align = int(fragment.meta.get("works_align", "0") or 0)
        if align and (align > 256 or align & (align - 1)):          #
            raise PackError(f"{fragment.name}: @works_align {align}: not a power of 2 up to 256")
        for i, item in enumerate(items):
            label, _, size = item.partition(":")
            this = (label.strip(), int(size), align if i == 0 else 0)
            if label.upper() not in seen:
                seen[label.upper()] = len(works)
                works.append(this)
            else:                                    # (declared again: the largest,
                at = seen[label.upper()]             #  as either fragment may use it)
                kept = works[at]
                works[at] = (kept[0], max(kept[1], this[1]), max(kept[2], this[2]))
    defined = set()
    labels_of = {}
    for fragment in fragments:
        names = [fragment.label]
        if fragment.init:
            names.append(fragment.label + "_INITIALIZE")
        for raw in fragment.code + fragment.init:
            line = parse_line(raw)
            if line.label and not line.label.startswith("."):
                names.append(line.label)
        labels_of[fragment.order] = names
        defined.update(n.upper() for n in names)
    user = {u.upper(): u for f in fragments for u in f.user}
    work_names = {w[0].upper() for w in works}
    needed, unknown = {}, set()
    for fragment in fragments:
        for raw in fragment.code + fragment.init:
            line = parse_line(raw)
            exprs = line.operands + ([line.equ] if line.equ else [])
            for expr in exprs:
                for ident in identifiers(expr):
                    key = ident.upper()
                    if ident.startswith(".") or key in defined:
                        continue
                    if key in work_names:
                        needed[key] = ("work", ident)
                    elif key in user:
                        needed[key] = ("user", ident)
                    elif key in LINKER_SYMBOLS:
                        needed[key] = ("linker", ident)
                    elif ident in lay:
                        needed[key] = ("abs", ident)
                    else:
                        unknown.add(f"{fragment.name}: {ident}")
    if unknown:
        raise PackError("unresolved symbols: " + ", ".join(sorted(unknown)))
    source = [" ORG __ORG__"]
    for fragment in fragments:
        source.append(f"{fragment.label}:")
        for raw in fragment.code:
            source.append(render(parse_line(raw), fragment.label))
        if fragment.init:
            source.append(f"{fragment.label}_INITIALIZE:")
            source += [render(parse_line(raw), fragment.label + "_INITIALIZE") for raw in fragment.init]
    text = "\n".join(source) + "\n"
    defines = {}
    for k, (kind, ident) in needed.items():
        defines[ident] = lay[ident] if kind == "abs" else EXT_BASE
    _, sym0, _ = asm.run(text, {"__ORG__": 0, **defines})
    _, sym1, _ = asm.run(text, {"__ORG__": DIFF_ORG, **defines})
    absolutes = {}
    relocatable = set()
    for name, value in sym0.items():
        if name == "__ORG__" or name in defines:
            continue
        if sym1.get(name) == value:
            absolutes[name.upper()] = value
        elif sym1.get(name) == (value + DIFF_ORG) & 0xFFFF:
            relocatable.add(name.upper())
        else:
            raise PackError(f"symbol {name} moves by an odd amount")
    for k, (kind, ident) in needed.items():
        if kind == "abs":
            absolutes[k] = lay[ident]
    return works, needed, absolutes, relocatable, labels_of


def render(line, base=None):
    """One line for the assembler. base: the piece's start label: an ALIGN n
    there pads from it (DS), not from the origin, so the piece's bytes are the
    same at any origin that is a multiple of its alignment (align_of: where the
    linker puts it)."""
    if not line.text:
        return ""
    if line.equ:
        return f"{line.label} EQU {line.equ}"
    head = f"{line.label}:" if line.label and not line.label.startswith(".") else line.label
    if line.mnemonic.upper() == "ALIGN" and base is not None:
        return f"{head} DS (-($-{base})) & {align_number(line.operands[0]) - 1}"
    body = f" {line.mnemonic} {', '.join(line.operands)}" if line.mnemonic else ""
    return head + body


def align_number(text):
    """An ALIGN's operand: a power of 2, 1-256."""
    t = text.strip()
    try:
        value = (int(t[1:], 16) if t[0] == "$" else int(t, 16) if t[:2].lower() == "0x" else
                 int(t[:-1], 16) if t[-1] in "hH" else int(t))
    except (ValueError, IndexError):
        raise PackError(f"ALIGN {text}: not a number") from None
    if not 1 <= value <= 256 or value & (value - 1):
        raise PackError(f"ALIGN {text}: not a power of 2 up to 256")
    return value


def align_of(fragment, part=None):
    """The alignment a fragment's piece needs: its largest ALIGN (1: none).
    part: "code" (its piece) or "init" (its @init_code's piece: its
    own); both when not given (whether it has one at all)."""
    n = 1
    lines = fragment.code + fragment.init if part is None else getattr(fragment, part)
    for raw in lines:
        line = parse_line(raw)
        if line.mnemonic.upper() == "ALIGN":
            n = max(n, align_number(line.operands[0]))
    return n


# --------------------------------------------------------------------------
# Scanning (method 2)

def scan_block(block, absolutes, local_abs, owner_block, needed):
    """Expected relocation words from the source. Returns ({line n: [(item, kind,
    name)]}, refusals, [(line n, label)] of JR/DJNZ to a global label).
    kind: 'internal' or an external kind."""
    expected, refusals, jumps = {}, [], []
    scope = ""
    for n, (line, fragment) in enumerate(block.lines):
        if line.label and not line.label.startswith(".") and not line.equ:
            scope = line.label
        if not line.mnemonic:
            continue
        items = line.operands if line.mnemonic in ("DW", "DEFW") else [None]
        for item_index, item in enumerate(items):
            exprs = [item] if item is not None else line.operands
            found = []
            for expr in exprs:
                for ident in identifiers(expr) + (["$"] if re.search(r"(?<![\w'\"])\$(?![0-9A-Fa-f])", expr) else []):
                    cls = symbol_class(ident, scope, block, absolutes, local_abs, owner_block, needed)
                    if cls is not None:
                        found.append((expr, ident, cls))
            if not found:
                continue
            where = f"{block.name}: {line.text}"
            if line.mnemonic in ("JR", "DJNZ"):
                ident, cls = found[0][1], found[0][2]
                if cls[0] != "internal" or len(found) != 1:
                    refusals.append(f"{where}: JR/DJNZ out of the block")
                elif not ident.startswith(".") and ident != "$" and "." not in ident:
                    jumps.append((n, ident))
                continue
            if len(found) != 1:
                refusals.append(f"{where}: more than one relocatable symbol")
                continue
            expr, ident, cls = found[0]
            pair = PAIR_FORM.fullmatch(expr)
            if pair and (f"{scope}{ident}" if ident.startswith(".") else ident).upper() in equ_names(block):
                refusals.append(f"{where}: {ident}: an EQU in two high bytes (a label only)")
                continue
            if pair and cls[0] == "internal" and pair.group("label").upper() == ident.upper() \
                    and ident != "$" and word_form(line, expr):
                full = f"{scope}{ident}" if ident.startswith(".") else ident
                expected.setdefault(n, []).append(
                    (item_index, ("inthi2", full, number(pair.group("add")) * 256 & 0xFFFF)))
                continue                                 # (two bytes, each a high byte)
            high = re.fullmatch(
                rf"\s*(?:HIGH\s*\(?\s*{re.escape(ident)}\s*\)?|{re.escape(ident)}\s*/\s*256)\s*", expr, re.I)
            if cls[0] == "work" and high:
                expected.setdefault(n, []).append((item_index, ("workhi", cls[1])))   # (one byte)
                continue
            low = re.fullmatch(rf"\s*LOW\s*\(?\s*{re.escape(ident)}\s*\)?\s*", expr, re.I) or (
                line.mnemonic in ("DB", "DEFB") and len(line.operands) == 1 and simple_offset(expr, ident))
            if cls[0] == "internal" and (high or low) and ident != "$" and not ident.startswith("."):
                expected.setdefault(n, []).append((item_index, ("inthi" if high else "intlo", ident)))
                continue                                                         # (one byte)
            if not word_form(line, expr):
                refusals.append(f"{where}: {ident} is not used as a 16-bit word")
                continue
            if not simple_offset(expr, ident):
                refusals.append(f"{where}: only 'symbol +- constant' is allowed")
                continue
            expected.setdefault(n, []).append((item_index, cls))
    return expected, refusals, jumps


def symbol_class(ident, scope, block, absolutes, local_abs, owner_block, needed):
    """None for an absolute value, else ('internal', name) or (kind, name)."""
    if ident == "$":
        return ("internal", "$")
    key = ident.upper()
    if ident.startswith("."):
        full = f"{scope}{ident}".upper()
        return None if full in local_abs else ("internal", ident)
    if "." in ident:
        return None if key in local_abs else ("internal", ident)
    if key in absolutes:
        return None
    if key in needed:
        kind = needed[key][0]
        return None if kind == "abs" else (kind, needed[key][1])
    if key in block.labels:
        return ("internal", ident)
    if key in owner_block:
        return ("block", ident)
    raise PackError(f"{block.name}: unknown symbol {ident}")


# a word whose two bytes are both the high byte of an own label
# plus a constant: STICK's mark, $0101 * (((.STICK_LDAI >> 8) + $80) & $FF).
# Exactly this form: each byte is HIGH(label + c * 256), as SLB kind 6.
PAIR_FORM = re.compile(r"\s*\$0101\s*\*\s*\(\s*\(\s*\(\s*(?P<label>\.?[A-Za-z_][\w.]*)\s*>>\s*8\s*\)"
                       r"\s*\+\s*(?P<add>\$[0-9A-Fa-f]+|[0-9]+)\s*\)\s*&\s*\$FF\s*\)\s*", re.I)


def equ_names(block):
    """The block's EQU names, upper case (a local one after its scope's name)."""
    names, scope = set(), ""
    for line, _ in block.lines:
        if line.label and not line.label.startswith(".") and not line.equ:
            scope = line.label
        if line.label and line.equ:
            names.add((f"{scope}{line.label}" if line.label.startswith(".") else line.label).upper())
    return names


def number(text):
    return int(text[1:], 16) if text.startswith("$") else int(text)


def word_form(line, expr):
    m, ops = line.mnemonic, line.operands
    if m in ("DW", "DEFW", "CALL", "JP"):
        return not (m == "JP" and expr.strip().startswith("("))
    if m == "LD" and len(ops) == 2:
        dest, src = ops[0].upper().replace(" ", ""), ops[1].upper().replace(" ", "")
        memory = expr.strip().startswith("(") and not re.match(r"\((IX|IY)\b", expr.strip().upper())
        if expr is ops[1] and dest in WORD_REGS:
            return True
        return memory
    return False


def simple_offset(expr, ident):
    """The symbol, added (not under any other operator), plus or minus a
    constant: the other terms are absolute (the scan found one relocatable
    symbol), so they may be any arithmetic of EQUs and numbers (SOROBAN's
    SYM + SORO_BYTE*2). Nothing below + in precedence at the top."""
    toks = tokens(expr.strip())
    if toks and toks[0] == ("op", "(") and toks[-1] == ("op", ")"):
        toks = toks[1:-1]
    if any(v.upper() in FUNCTIONS for _, v in toks):
        return False
    low = {"<<", ">>", "&", "|", "^", "~", "!", "<", ">", "=", "<=", ">=", "==", "!=", "&&", "||"}
    depth = 0
    for i, (kind, value) in enumerate(toks):
        if kind == "op" and value == "(":
            depth += 1
            continue
        if kind == "op" and value == ")":
            depth -= 1
            continue
        if depth == 0 and kind == "op" and value in low:
            return False
        if value == ident or (ident == "$" and value == "$"):
            before = toks[i - 1] if i > 0 else None
            after = toks[i + 1] if i + 1 < len(toks) else None
            if depth or before not in (None, ("op", "+")) or after not in (None, ("op", "+"), ("op", "-")):
                return False
    return True


# --------------------------------------------------------------------------
# Packing

@dataclass
class Piece:
    """The unit of linking: one fragment (or one @init_code). Pieces are placed
    in index order, which is the load order, so a fallthrough lands on the
    next piece and a JR between pieces only gets shorter."""
    index: int
    name: str
    fragment: object = None
    init_of: object = None
    code: bytes = b""
    relocs: list = field(default_factory=list)   # offsets of words + piece base
    externs: list = field(default_factory=list)  # (offset, kind, target, addend)
    deps: set = field(default_factory=set)       # piece indices
    works: list = field(default_factory=list)    # (label, size, align)
    init: int = 0xFFFF
    align: int = 1                               # its start: a multiple of this (ALIGN)
    added: dict = field(default_factory=dict)    # extern offset -> a constant on top of
                                                 #  its addend (c * 256; the addend
                                                 #  stays the label's place, for variants)


def pack(runtime=None, assembler=None, files=LIBRARY_FILES, override=OVERRIDE_FILE,
         jobs=None, env=None, _refused=None, host="zxn"):
    assembler = find_assembler(assembler)
    fragments = load_library(runtime or runtime_dir(), files, override, env,
                             keep_originals=host in KEEP_ORIGINALS)
    aliased = inline_work_aliases(fragments)         # (before the closure: a caller of
    if aliased and env is None:                      #  one it refuses goes too)
        raise PackError("refused:\n  " + "\n  ".join(f"{k}: {v}" for k, v in sorted(aliased.items())))
    if env is not None:                              # (an env's pack: zxn's stays strict)
        bad = broken_fragments(fragments, {**(_refused or {}), **aliased}, host)
        for name, why in sorted(bad.items()):
            print(f"libpack: {name} left out: {why}", file=sys.stderr)
        fragments = [f for f in fragments if f.name not in bad]
        for index, fragment in enumerate(fragments):
            fragment.order = index
    with tempfile.TemporaryDirectory() as tmp:
        asm = Assembler(assembler, tmp)
        works, needed, absolutes, relocatable, labels_of = classify(asm, fragments, host)
        groups, falls = group_blocks(fragments, labels_of)
        groups.sort(key=lambda g: g[0].order)
        blocks = [Block(i, g) for i, g in enumerate(groups)]
        for fragment in fragments:
            if fragment.init:
                # RUNTIME_INIT CALLs each (as slangc): RET, or a JP on to a routine
                # that returns (slang's VDPWORK ends in JP VDPEXITHOOK)
                last = parse_line(fragment.init[-1])
                if not (last.mnemonic == "RET" and not last.operands
                        or last.mnemonic == "JP" and len(last.operands) == 1
                        and not last.operands[0].startswith("(")):
                    raise PackError(f"{fragment.name}: @init_code must end in RET or JP to a label")
                blocks.append(Block(len(blocks), [], init_of=fragment))
        owner_block, owner_fragment = {}, {}
        for block in blocks:
            if block.init_of is not None:
                pairs = [(block.name, None)]
            else:
                pairs = [(n, f) for f in block.fragments for n in labels_of[f.order]
                         if not n.upper().endswith("_INITIALIZE") or n == f.label]
            for name, fragment in pairs:
                block.labels[name.upper()] = None
                owner_block[name.upper()] = block
                owner_fragment[name.upper()] = fragment
        local_abs = {k for k in absolutes if "." in k}
        refused, warnings = [], work_size_warnings(fragments)
        results = list(ThreadPoolExecutor(max_workers=jobs or os.cpu_count() or 2).map(
            lambda b: pack_block(asm, b, absolutes, local_abs, owner_block, needed), blocks))
        for problems in results:
            refused += problems
        for block in blocks:                         # an aligned piece is placed with a gap
            for f in block.fragments[1:]:            #  before it: not inside a block (a JR
                if align_of(f, "code") > 1:          #  or a fallthrough into it)
                    refused.append(f"{f.name}: ALIGN in a piece that is not the first of its block")
        if refused and env is not None:              # an env's pack: those left out, packed again
            more = {}
            for problem in refused:
                name, _, why = problem.partition(":")
                more.setdefault(name, "refused: " + why.strip())
            known = {f.name for f in fragments}
            if set(more) <= known and not set(more) & set(_refused or {}):
                return pack(runtime, assembler, files, override, jobs, env, {**(_refused or {}), **more}, host)
        if refused:
            raise PackError("refused:\n  " + "\n  ".join(refused))
        pieces = [Piece(f.order, f.label, fragment=f, align=align_of(f, "code")) for f in fragments]
        for block in blocks:
            if block.init_of is not None:
                block.piece = Piece(len(pieces), block.name, init_of=block.init_of,
                                    align=align_of(block.init_of, "init"))
                pieces.append(block.piece)
        names = {}
        for block in blocks:
            refused += split_block(block, pieces, absolutes, owner_fragment, owner_block,
                                   needed, names)
        if refused:
            raise PackError("refused:\n  " + "\n  ".join(refused))
        for fragment in fragments:
            for alias in fragment.meta.get("alias", []):
                names[alias.upper()] = names[fragment.label.upper()]
        for piece in pieces:
            resolve_deps(piece, pieces, names, works, warnings, falls)
        check_falls(fragments, falls, warnings)
        variants = variant_pairs(fragments, blocks, pieces, names, host in KEEP_ORIGINALS)
        # a JR to another piece: no gap may come between them (an aligned
        # piece after the first of the two, up to the second, its variants
        # too). A variant's JR is from X's place.
        align, slot = {p.index: p.align for p in pieces}, {}
        for x, v, _ in variants:
            align[x] = max(align[x], pieces[v].align)
            slot[v] = x
        for block in blocks:                         # a variant's ALIGN inside a block too
            for f in block.fragments[1:]:            #  (a fallthrough into it)
                if align[f.order] > 1:
                    raise PackError(f"{f.name}: aligned (a variant) inside a block")
        for piece in pieces:
            for _, kind, target, _ in piece.externs:
                if kind == "rel8":
                    low, high = sorted((slot.get(piece.index, piece.index), slot.get(target, target)))
                    if any(align[k] > 1 for k in range(low + 1, high + 1)):
                        raise PackError(f"{piece.name}: a JR over an aligned piece")
        if host in KEEP_ORIGINALS:      # an IDE fragment whose original was left out: a
            paired = {x for x, _, _ in variants}    #  stand-alone link would take the IDE's
            lost = [f.name for f in fragments       #  (STOP's JP RT_RETURN): stop
                    if getattr(f, "replaces", False) and f.order not in paired]
            if lost:
                raise PackError("the stand-alone original is left out for " + ", ".join(sorted(lost)))
        library = Library(fragments, blocks, names, works, absolutes, falls, refused, warnings,
                          asm.count, variants)
        library.pieces = pieces
        library.data = data_labels(fragments)
    return library


WORK_ALIAS = re.compile(r"\s*([A-Za-z_]\w*)\s*(?:([+-])\s*(\$[0-9A-Fa-f]+|[0-9]+))?\s*")


def inline_work_aliases(fragments):
    """ NAME EQU W [+- n], W one of the @works: the fragment's
    uses of NAME are W [+- n] (SOROBAN's SORO_HEIHOUKON EQU SORO_VAR_Y), the
    EQU goes. With an n, NAME must stand where W + n means the same: after
    nothing, ',', '(' or '+', before nothing, ',', ')', '+' or '-'; elsewhere
    (2 * NAME, NAME * 2) the fragment is refused. Another fragment's use of
    NAME is an unknown symbol then (refused as before). -> {fragment: why}
    of the refused ones."""
    bad = {}
    works = {item.partition(":")[0].strip().upper() for f in fragments for item in f.meta.get("works", [])}
    for f in fragments:
        aliases = {}
        for raw in f.code + f.init:
            line = parse_line(raw)
            m = WORK_ALIAS.fullmatch(line.equ) if line.equ and not line.label.startswith(".") else None
            if m and m.group(1).upper() in works:
                aliases[line.label.upper()] = [m.group(1)] + ([m.group(2), m.group(3)] if m.group(2) else [])
        clash = sorted(set(aliases) & REGISTERS)         # (A EQU W: LD A,1 is the register)
        if clash:
            bad[f.name] = f"EQU of a work named as a register or condition: {', '.join(clash)}"
            continue
        if not aliases:
            continue
        try:
            inline_aliases(f, aliases)
        except PackError as error:
            bad[f.name] = str(error)
    return bad


def inline_aliases(f, aliases):
    """inline_work_aliases for one fragment (PackError when it is refused)."""
    for part in ("code", "init"):
        out = []
        for raw in getattr(f, part):
            line = parse_line(raw)
            if line.equ and line.label.upper() in aliases:
                continue                # (#if exists NAME was read before)
            if not any(v.upper() in aliases for op in line.operands for k, v in tokens(op) if k == "id"):
                out.append(raw)
                continue
            operands = []
            for op in line.operands:
                toks = tokens(op)
                new = []
                for i, (kind, value) in enumerate(toks):
                    if kind != "id" or value.upper() not in aliases:
                        new.append(value)
                        continue
                    value_toks = aliases[value.upper()]
                    before = toks[i - 1][1] if i else None
                    after = toks[i + 1][1] if i + 1 < len(toks) else None
                    if len(value_toks) > 1 and (before not in (None, "(", "+")
                                                or after not in (None, ")", "+", "-")):
                        raise PackError(f"{f.name}: {line.text}: {value} (EQU of a work + a number) "
                                        "where the number would not just be added")
                    new += value_toks
                operands.append(" ".join(new))
            line.operands = operands
            out.append(render(line))
        setattr(f, part, out)


DATA_MNEMONICS = {"DB", "DW", "DS", "DEFB", "DEFW", "DEFS", "DEFM"}


def data_labels(fragments):
    """ The global labels of data, upper case: the label's line,
    or the next line with an instruction before another global label, is
    DB DW DS (DEFB DEFW DEFS DEFM). The SLB keeps these besides the entries:
    a program may place an array there (MAGIC^DISP_BUF); a code label that is
    no entry is no name for a program (#ASM and calls take entries only)."""
    found = set()
    for f in fragments:
        for part in (f.code, f.init):
            lines = [parse_line(raw) for raw in part]
            for i, line in enumerate(lines):
                if not line.label or line.label.startswith(".") or line.equ:
                    continue
                mnemonic = line.mnemonic
                for after in lines[i + 1:]:
                    if mnemonic or (after.label and not after.label.startswith(".")):
                        break
                    mnemonic = after.mnemonic
                if mnemonic.upper() in DATA_MNEMONICS:
                    found.add(line.label.upper())
    return found


def pack_cached(cache_dir, runtime=None, assembler=None, files=LIBRARY_FILES,
                override=OVERRIDE_FILE, env=None):
    """pack(), kept in cache_dir under a hash of every input (about 90 s saved).
    env: another target's name (ENV_FILES; its files, no override)."""
    import hashlib
    import pickle
    digest = hashlib.sha256()
    runtime = runtime or runtime_dir()
    values = None
    if env is not None:
        files, override, values = ENV_FILES[env], ENV_OVERRIDES[env], env_values(runtime, env)
    host = ENV_HOSTS.get(env, env) if env else "zxn"
    inputs = [Path(__file__), ROOT / "src" / host / "layout.inc"] + [runtime / f for f in files] + \
        ([override] if override else [])
    for path in inputs:
        digest.update(path.read_bytes())
    digest.update(str(find_assembler(assembler)).encode())
    digest.update(repr(sorted(values.items()) if values else None).encode())
    prefix = f"libpack-{env}-" if env else "libpack-"
    cache = Path(cache_dir) / f"{prefix}{digest.hexdigest()[:16]}.pickle"
    try:                                # (another build may be removing or writing it, or
        return pickle.loads(cache.read_bytes())     # it is not one this code reads: pack again)
    except Exception:
        pass
    library = pack(runtime, assembler, files, override, env=values, host=host)
    cache.parent.mkdir(parents=True, exist_ok=True)
    for old in cache.parent.glob(f"{prefix}*.pickle"):
        if old != cache and (env or not old.name.startswith(tuple(f"libpack-{e}-" for e in ENV_FILES))):
            old.unlink(missing_ok=True)
    part = cache.with_name(f"{cache.name}.{os.getpid()}.part")
    part.write_bytes(pickle.dumps(library))
    os.replace(part, cache)             # whole or not there
    return library


def word_at(line, start, end, item_index):
    """Where a word operand is: DW's item, else the instruction's last two bytes."""
    return start + 2 * item_index if line.mnemonic in ("DW", "DEFW") else end - 2


def code_byte(image, at):
    return image[at] if 0 <= at < len(image) else None


def pack_block(asm, block, absolutes, local_abs, owner_block, needed):
    """Assemble one block at the origins, diff, scan and cross-check."""
    source = emit(block)
    externals = sorted({cls[1] for line, _ in block.lines if line.mnemonic
                        for expr in line.operands for ident in identifiers(expr)
                        if not ident.startswith(".") and "." not in ident
                        for cls in [classify_ext(ident, block, absolutes, needed, owner_block)]
                        if cls})
    base = {name: EXT_BASE + 16 * k for k, name in enumerate(externals)}
    fixed = {}
    for name in {i for line, _ in block.lines if line.mnemonic or line.equ
                 for expr in line.operands + ([line.equ] if line.equ else [])
                 for i in identifiers(expr)}:
        key = name.upper()
        if not name.startswith(".") and key in absolutes and key not in block.labels:
            fixed[name] = absolutes[key]
    try:
        img0, sym0, listing = asm.run(source, {"__ORG__": 0, **fixed, **base})
        img1, _, _ = asm.run(source, {"__ORG__": DIFF_ORG, **fixed, **base})
        shifted = {}
        for name in externals:
            moved = dict(base, **{name: base[name] + EXT_SHIFT})
            shifted[name] = asm.run(source, {"__ORG__": 0, **fixed, **moved})[0]
    except PackError as error:
        return [f"{block.name}: {error}"]
    end = {k.upper(): v for k, v in sym0.items()}.get(BLOCK_END)
    if end is not None and end > len(img0):      # a trailing DS (FPUTC's .fputbuf): its
        pad = bytes(end - len(img0))              #  bytes are the block's too
        img0, img1 = img0 + pad, img1 + pad
        shifted = {name: image + pad for name, image in shifted.items()}
    problems = []
    upper = {k.upper(): v for k, v in sym0.items()}
    for label in block.labels:
        if label not in upper:
            problems.append(f"{block.name}: label {label} not in the symbol table")
        block.labels[label] = upper.get(label)
    # the bytes the source says are one-byte references to own labels (a
    # LOW and a HIGH side by side move like a word)
    expected, refusals, jumps = scan_block(block, absolutes, local_abs, owner_block, needed)
    offsets = line_offsets(listing)
    ends = sorted(set(offsets.values()) | {len(img0)})
    one_byte = set()
    for n, items in expected.items():
        if n in offsets and any(cls[0] in ("inthi", "intlo") for _, cls in items):
            one_byte.add(next(e for e in ends if e > offsets[n]) - 1)
        for item_index, cls in items:
            if n in offsets and cls[0] == "inthi2":
                at = word_at(block.lines[n][0], offsets[n], next(e for e in ends if e > offsets[n]),
                             item_index)
                one_byte |= {at, at + 1}
    # method 1: difference
    found = {}
    for kind_name, image, delta in [(("internal", None), img1, DIFF_ORG)] + \
            [(("ext", n), shifted[n], EXT_SHIFT) for n in externals]:
        if len(image) != len(img0):
            problems.append(f"{block.name}: size changes with {kind_name[1] or 'ORG'}")
            continue
        p = 0
        while p < len(img0):
            if image[p] == img0[p]:
                p += 1
                continue
            if kind_name[0] == "internal" and p in one_byte:
                found[p] = ("int8", None)
                p += 1
                continue
            word0 = img0[p] | (img0[p + 1] << 8) if p + 1 < len(img0) else None
            word1 = image[p] | (image[p + 1] << 8) if p + 1 < len(img0) else None
            if word0 is not None and (word1 - word0) & 0xFFFF == delta and image[p + 1] != img0[p + 1]:
                if p in found:
                    problems.append(f"{block.name}: offset {p:04X} moves with two symbols")
                found[p] = kind_name
                p += 2
            elif kind_name[0] == "ext" and needed.get(kind_name[1].upper(), ("",))[0] == "work" \
                    and img0[p] == (base[kind_name[1]] >> 8) & 0xFF \
                    and image[p] == ((base[kind_name[1]] + EXT_SHIFT) >> 8) & 0xFF:
                found[p] = ("exthi", kind_name[1])     # a work symbol's high byte
                p += 1
            elif kind_name[0] == "internal":           # an own label's high or low byte: the
                found[p] = ("int8", None)              #  scan must name it, its value is
                p += 1                                 #  checked then
            else:
                problems.append(f"{block.name}: 8-bit reference at offset {p:04X}"
                                f" ({kind_name[1] or 'ORG'})")
                p += 1
    # method 2: source scan
    problems += refusals
    scanned = {}
    for n, items in expected.items():
        line = block.lines[n][0]
        start = offsets.get(n)
        if start is None:
            problems.append(f"{block.name}: no listing offset for {line.text}")
            continue
        end = next(e for e in ends if e > start)
        for item_index, cls in items:
            if cls[0] == "inthi2":                    # two high bytes of label + c * 256
                at = word_at(line, start, end, item_index)
                offset = {k.upper(): v for k, v in sym0.items()}.get(cls[1].upper())
                want = None if offset is None else [(o + cls[2]) >> 8 & 0xFF for o in (offset, offset + DIFF_ORG)]
                if want is None or any(code_byte(image, at + k) != w for image, w in zip((img0, img1), want)
                                       for k in (0, 1)):
                    problems.append(f"{block.name}: {line.text}: not two high bytes of {cls[1]}")
                    continue
                for k in (0, 1):
                    scanned[at + k] = (("inthi", None), cls[1], block.lines[n][1])
                    block.high_at[at + k] = (cls[1], offset, cls[2])
                    if found.get(at + k) == ("int8", None):
                        found[at + k] = ("inthi", None)
                continue
            if cls[0] == "workhi":                    # the last byte of the instruction
                scanned[end - 1] = (("exthi", cls[1]), cls[1], block.lines[n][1])
                continue
            if cls[0] in ("inthi", "intlo"):
                offset = {k.upper(): v for k, v in sym0.items()}.get(cls[1].upper())
                b0, b1 = code_byte(img0, end - 1), code_byte(img1, end - 1)
                if cls[0] == "inthi":           # exactly the label's high byte
                    good = offset is not None and b0 == offset >> 8 & 0xFF \
                        and b1 == (offset + DIFF_ORG) >> 8 & 0xFF
                else:                           # a low byte: label (+- constant)'s
                    good = b0 is not None and b1 == (b0 + DIFF_ORG) & 0xFF
                if not good:
                    problems.append(f"{block.name}: {line.text}: not a byte of {cls[1]}")
                    continue
                scanned[end - 1] = ((cls[0], None), cls[1], block.lines[n][1])
                if found.get(end - 1) == ("int8", None):
                    found[end - 1] = (cls[0], None)
                continue
            pos = word_at(line, start, end, item_index)
            scanned[pos] = (("internal", None) if cls[0] == "internal" else ("ext", cls[1]),
                            cls[1], block.lines[n][1])
    if not problems and set(found) != set(scanned):
        diff = sorted(set(found) ^ set(scanned))
        problems.append(f"{block.name}: difference and source scan disagree at "
                        + ", ".join(f"{p:04X}" for p in diff))
    if not problems:
        for p in sorted(found):
            if found[p] != scanned[p][0]:
                problems.append(f"{block.name}: offset {p:04X} is {found[p]} by difference"
                                f" but {scanned[p][0]} by scan")
    block.jumps = []
    for n, ident in jumps:
        start = offsets.get(n)
        end = next(e for e in ends if e > start)
        block.jumps.append((end - 1, ident, block.lines[n][1]))
    block.code, block.base, block.scanned = img0, base, scanned
    block.found = found
    return problems


def split_block(block, pieces, absolutes, owner_fragment, owner_block, needed, names):
    """Cut an assembled block into its pieces and turn every reference that
    crosses a piece into an external. Returns problems."""
    problems = []
    code = block.code
    if block.init_of is not None:
        bounds = [(block.piece, 0, len(code))]
    else:
        starts = [(block.labels[f.label.upper()], pieces[f.order]) for f in block.fragments]
        bounds = [(piece, start, starts[i + 1][0] if i + 1 < len(starts) else len(code))
                  for i, (start, piece) in enumerate(starts)]

    def piece_at(pos):
        return next((pc, st, en) for pc, st, en in bounds if st <= pos < en)

    def piece_of_label(name):
        key = name.upper()
        block_ = owner_block[key]
        fragment = owner_fragment[key]
        piece = block_.piece if fragment is None else pieces[fragment.order]
        start = 0 if fragment is None else block_.labels[fragment.label.upper()]
        return piece, block_.labels[key] - start

    for label in block.labels:
        if label in absolutes:
            continue                                 # EQU constants stay out
        piece, offset = piece_of_label(label)
        frag = owner_fragment[label]
        names[label] = (piece.index, offset,
                        frag if frag is not None and frag.label.upper() == label else None)
    images = {pc.index: bytearray(code[st:en]) for pc, st, en in bounds}
    for pos in sorted(block.found):
        (kind, name), ident, fragment = block.found[pos], block.scanned[pos][1], block.scanned[pos][2]
        piece, start, end = piece_at(pos)
        if kind == "exthi":                           # one byte: the linker writes the high byte
            piece.externs.append((pos - start, "workhi", name, 0))
            images[piece.index][pos - start] = 0
            continue
        if kind in ("inthi", "intlo"):                # one byte: a label's high or low byte
            if pos in block.high_at:                  # (a local label too, + c * 256)
                label, at, added = block.high_at[pos]  #  the piece that defines the label (a
                owner = label.partition(".")[0]       #  local one: its scope's)
                if not owner or owner.upper() not in block.labels:
                    problems.append(f"{block.name}: {label}: no global label owns it")
                    continue
                target, owner_at = piece_of_label(owner)
                offset = at - (block.labels[owner.upper()] - owner_at)
                piece.externs.append((pos - start, "piecehi", 0xFFFF if target is piece else target.index,
                                      offset))
                if added:                             # (kept apart for the variant check)
                    piece.added[pos - start] = added
                images[piece.index][pos - start] = 0
                continue
            target, offset = piece_of_label(ident)    #  in its block; a low byte
            if kind == "intlo":                       #  as the code has it (label + constant)
                target_start = next(st for pc, st, en in bounds if pc is target)
                offset = (code[pos] - target_start) & 0xFF
            piece.externs.append((pos - start, "piecehi" if kind == "inthi" else "piecelo",
                                  0xFFFF if target is piece else target.index, offset))
                                                      # (FFFFH: its own, wherever its record
                                                      #  is put: a variant's in X's place)
            images[piece.index][pos - start] = 0
            continue
        if pos + 1 >= end:
            problems.append(f"{block.name}: word at {pos:04X} crosses a piece")
            continue
        image, rel = images[piece.index], pos - start
        value = code[pos] | (code[pos + 1] << 8)
        if kind == "internal":
            if ident == "$" or ident.startswith("."):
                target, target_start = piece, start
            else:
                owner = ident.split(".")[0] if "." in ident else ident
                target, _ = piece_of_label(owner)
                target_start = next(st for pc, st, en in bounds if pc is target)
            if target is piece:
                piece.relocs.append(rel)
                struct.pack_into("<H", image, rel, (value - start) & 0xFFFF)
            else:
                addend = (value - target_start) & 0xFFFF
                piece.externs.append((rel, "piece", target.index, addend))
                struct.pack_into("<H", image, rel, addend)
            continue
        addend = (value - block.base[name]) & 0xFFFF
        ext_kind = classify_ext(name, block, absolutes, needed, owner_block)[0]
        if ext_kind == "block":
            target, offset = piece_of_label(name)
            piece.externs.append((rel, "piece", target.index, (addend + offset) & 0xFFFF))
        else:
            piece.externs.append((rel, ext_kind, name, addend))
        struct.pack_into("<H", image, rel, addend)
    for pos, ident, fragment in block.jumps:
        piece, start, end = piece_at(pos)
        target, offset = piece_of_label(ident)
        if target is piece:
            continue
        displacement = code[pos] - 256 if code[pos] > 127 else code[pos]
        if block.labels[ident.upper()] != pos + 1 + displacement:
            problems.append(f"{block.name}: JR at {pos:04X} does not reach {ident}")
        piece.externs.append((pos - start, "rel8", target.index, offset))
    for piece, start, end in bounds:
        piece.code = bytes(images[piece.index])
    return problems


def classify_ext(ident, block, absolutes, needed, owner_block):
    key = ident.upper()
    if key in block.labels or key in absolutes:
        return None
    if key in needed:
        kind = needed[key][0]
        return None if kind == "abs" else (kind, needed[key][1])
    if key in owner_block:
        return ("block", ident)
    return None


def resolve_deps(piece, pieces, names, works, warnings, falls):
    deps = {target for _, kind, target, _ in piece.externs
            if kind in ("piece", "rel8", "piecehi", "piecelo") and target != 0xFFFF}
    fragment = piece.fragment
    if fragment is not None:
        for call in fragment.meta.get("calls", []):
            if call.upper() not in names:
                # The cross compiler ignores these too (RuntimeManager.MarkUsed).
                warnings.append(f"{fragment.name}: @calls {call} is not in the library")
                continue
            deps.add(names[call.upper()][0])
        for exists in fragment.exists:          # (an EQU's name has no piece to bring:
            if exists.upper() in names:           #  a work's alias)
                deps.add(names[exists.upper()][0])
        if falls.get(fragment.order):
            deps.add(fragment.order + 1)
        if fragment.init:
            piece.init = names[(fragment.label + "_INITIALIZE").upper()][0]
            deps.add(piece.init)
        work_index = {w[0].upper(): w for w in works}
        for item in fragment.meta.get("works", []):
            work = work_index[item.partition(":")[0].strip().upper()]
            if work not in piece.works:
                piece.works.append(work)
    deps.discard(piece.index)
    piece.deps = deps


def variant_pairs(fragments, blocks, pieces, names, standalone=False):
    """(X, X__V, bit) piece triples, the __NOROM ones first. With the CONST
    of V the linker reads the record of X__V wherever it reads X's (a later
    triple wins: __LOWRAM after __NOROM, as slangc): X keeps its name and its
    place in the order (a fallthrough or JR into X lands on the new code), as
    slangc does. So X__V must be a block of its own without @init_code,
    nothing may point inside X, and the two must be called the same way.
    standalone: X__ORIG too (ALONE_VARIANT), after them."""
    by_label = {f.label.upper(): f for f in fragments}
    alone = {b.fragments[0].order for b in blocks if b.init_of is None and len(b.fragments) == 1}
    pairs, refused = [], []
    for v in sorted(fragments, key=lambda f: variant_base(f.label, standalone)[1]):
        base, bit = variant_base(v.label, standalone)
        if base is None:
            continue
        x = by_label[base]
        if v.order not in alone or v.init:
            refused.append(f"{v.name}: not a block of its own (or has @init_code)")
        if any(x.meta.get(k, "") != v.meta.get(k, "") for k in INHERITED):
            refused.append(f"{v.name}: called differently from {x.name}")
        for name, (index, offset, _) in names.items():
            if index == x.order and offset:
                refused.append(f"{name} points inside {x.name}")
        for piece in pieces:
            for _, kind, target, addend in piece.externs:
                if kind in ("piece", "rel8", "piecehi", "piecelo") and target == x.order and addend:
                    refused.append(f"{piece.name} points inside {x.name}")
        pairs.append((x.order, v.order, bit))
    if refused:
        raise PackError("refused:\n  " + "\n  ".join(refused))
    return pairs


def check_falls(fragments, falls, warnings):
    """A fragment that falls through should name the next one in @calls."""
    for fragment in fragments:
        if falls.get(fragment.order):
            nxt = fragments[fragment.order + 1]
            calls = {c.upper() for c in fragment.meta.get("calls", [])}
            if nxt.name.upper() not in calls and nxt.label.upper() not in calls:
                warnings.append(f"{fragment.name} falls through into {nxt.name}"
                                " without @calls")


# --------------------------------------------------------------------------
# SLB file (docs/slb-format.md)

KIND_CODES = {"piece": 0, "work": 1, "linker": 2, "user": 3, "rel8": 4, "workhi": 5, "piecehi": 6, "piecelo": 7}
FLAG_FLOAT, FLAG_CALLEE, FLAG_MACHINE, FLAG_ENTRY = 1, 2, 4, 8
HASH_SIZE = 64
HEADER = "<4sHHHHBHHHHHHIHB"


def slb_hash(name):
    """8-bit rotate-left-and-XOR over the upper-case name, low 6 bits."""
    h = 0
    for ch in name.upper().encode("ascii"):
        h = ((h << 1) | (h >> 7)) & 0xFF
        h ^= ch
    return h & (HASH_SIZE - 1)


def write_slb(library):
    """Serialise the library. Offsets inside the file are 24-bit."""
    strings = bytearray()
    string_at = {}

    def string(text):
        key = text.upper()
        if key not in string_at:
            string_at[key] = len(strings)
            strings.extend(bytes((len(key),)) + key.encode("ascii"))
        return string_at[key]

    pieces = library.pieces
    symbol_names = sorted({target.upper() for p in pieces for _, kind, target, _ in p.externs
                           if kind in ("linker", "user")})
    work_ids = {w[0].upper(): i for i, w in enumerate(library.works)}
    records = []
    for piece in pieces:
        rec = bytearray(struct.pack("<H", len(piece.code)) + b"\0\0\0")
        rec += struct.pack(f"<H{len(piece.relocs)}H", len(piece.relocs), *piece.relocs)
        rec += struct.pack("<H", len(piece.externs))
        for pos, kind, target, addend in piece.externs:
            if kind in ("work", "workhi"):
                ident = work_ids[target.upper()]
            elif kind in ("linker", "user"):
                ident = symbol_names.index(target.upper())
            else:
                ident = target
            addend = (addend + piece.added.get(pos, 0)) & 0xFFFF
            rec += struct.pack("<HBHH", pos, KIND_CODES[kind], ident, addend)
        deps = sorted(piece.deps)
        rec += struct.pack(f"<B{len(deps)}H", len(deps), *deps)
        rec += struct.pack(f"<B{len(piece.works)}H", len(piece.works),
                           *(work_ids[w[0].upper()] for w in piece.works))
        rec += struct.pack("<HB", piece.init, piece.align.bit_length() - 1)
        records.append(rec)
    entries = []
    for name, (index, offset, fragment) in sorted(library.names.items()):
        if fragment is None and name.upper() not in library.data:
            continue                    # (a code label that is no entry)
        flags, params = 0, 0
        if fragment is not None:
            flags |= FLAG_ENTRY
            meta = fragment.meta
            params = int(meta.get("param_count", "0") or 0)
            if meta.get("result_type", "").lower() == "float":
                flags |= FLAG_FLOAT
            if meta.get("stack_cleanup", "").lower() == "callee":
                flags |= FLAG_CALLEE
            if meta.get("function_type", "").lower() == "machine":
                flags |= FLAG_MACHINE
        entries.append((name, index, offset, flags, params))
    heads = [0xFFFF] * HASH_SIZE
    chained = []
    for i, (name, index, offset, flags, params) in enumerate(entries):
        h = slb_hash(name)
        chained.append((heads[h], string(name), index, offset, flags, params))
        heads[h] = i
    for name in symbol_names:
        string(name)
    for work in library.works:
        string(work[0])
    out = bytearray(struct.calcsize(HEADER))
    hash_at = len(out)
    out += struct.pack(f"<{HASH_SIZE}H", *heads)
    entries_at = len(out)
    for entry in chained:
        out += struct.pack("<HHHHBB", *entry)
    symbols_at = len(out)
    for name in symbol_names:
        out += struct.pack("<H", string_at[name])
    works_at = len(out)
    for label, size, align in library.works:              # (the alignment as 2 to the
        out += struct.pack("<HHB", string_at[label.upper()], size,   #  power of this byte: 256 is 8)
                           align.bit_length() - 1 if align else 0)
    variants_at = len(out)
    for triple in library.variants:
        out += struct.pack("<HHB", *triple)
    dir_at = len(out)
    out += bytes(3 * len(pieces))
    strings_at = len(out)
    out += strings
    for i, rec in enumerate(records):
        out[dir_at + 3 * i: dir_at + 3 * i + 3] = len(out).to_bytes(3, "little")
        out += rec
    for i, piece in enumerate(pieces):
        rec_at = int.from_bytes(out[dir_at + 3 * i: dir_at + 3 * i + 3], "little")
        out[rec_at + 2: rec_at + 5] = len(out).to_bytes(3, "little")
        out += piece.code
    struct.pack_into(HEADER, out, 0, b"SLB2", len(pieces), len(entries), len(symbol_names),
                     len(library.works), HASH_SIZE, hash_at, entries_at, symbols_at, works_at,
                     dir_at, strings_at, len(out), variants_at, len(library.variants))
    return bytes(out)


# --------------------------------------------------------------------------
# Reading back and linking on the PC (the reference for the Z80 linker)

class Slb:
    def __init__(self, data):
        self.data = data
        (magic, self.npieces, self.nentries, self.nsymbols, self.nworks, self.hash_size,
         self.hash_at, self.entries_at, self.symbols_at, self.works_at, self.dir_at,
         self.strings_at, self.size, variants_at, nvariants) = struct.unpack_from(HEADER, data, 0)
        self.variants_at = variants_at
        self.variants = [struct.unpack_from("<HHB", data, variants_at + 5 * k)
                         for k in range(nvariants)]
        if magic != b"SLB2" or self.size != len(data):
            raise PackError("not an SLB2 file")

    def string(self, offset):
        at = self.strings_at + offset
        return self.data[at + 1: at + 1 + self.data[at]].decode("ascii")

    def lookup(self, name):
        """name -> (piece, offset, flags, params) through the hash chains."""
        i = struct.unpack_from("<H", self.data, self.hash_at + 2 * slb_hash(name))[0]
        while i != 0xFFFF:
            nxt, s, piece, offset, flags, params = struct.unpack_from(
                "<HHHHBB", self.data, self.entries_at + 10 * i)
            if self.string(s) == name.upper():
                return piece, offset, flags, params
            i = nxt
        return None

    def names(self):
        """Every entry's name."""
        return [self.string(struct.unpack_from("<H", self.data, self.entries_at + 10 * i + 2)[0])
                for i in range(self.nentries)]

    def symbol(self, i):
        return self.string(struct.unpack_from("<H", self.data, self.symbols_at + 2 * i)[0])

    def work(self, i):
        s, size, power = struct.unpack_from("<HHB", self.data, self.works_at + 5 * i)
        if power > 8:
            raise PackError(f"@works {i}: alignment 2^{power}")
        return self.string(s), size, 1 << power if power else 0

    def piece(self, i):
        at = int.from_bytes(self.data[self.dir_at + 3 * i: self.dir_at + 3 * i + 3], "little")
        size = struct.unpack_from("<H", self.data, at)[0]
        code_at = int.from_bytes(self.data[at + 2: at + 5], "little")
        at += 5
        nrel = struct.unpack_from("<H", self.data, at)[0]
        relocs = struct.unpack_from(f"<{nrel}H", self.data, at + 2)
        at += 2 + 2 * nrel
        next_ = struct.unpack_from("<H", self.data, at)[0]
        externs = [struct.unpack_from("<HBHH", self.data, at + 2 + 7 * k) for k in range(next_)]
        at += 2 + 7 * next_
        ndeps = self.data[at]
        deps = struct.unpack_from(f"<{ndeps}H", self.data, at + 1)
        at += 1 + 2 * ndeps
        nworks = self.data[at]
        works = struct.unpack_from(f"<{nworks}H", self.data, at + 1)
        at += 1 + 2 * nworks
        init, power = struct.unpack_from("<HB", self.data, at)
        if power > 8:
            raise PackError(f"piece {i}: alignment 2^{power}")
        return {"code": self.data[code_at: code_at + size], "relocs": relocs,
                "externs": externs, "deps": deps, "works": works, "init": init, "align": 1 << power}


def link(slb, used, base, work_base, linker, user, variants=0):
    """Place the pieces needed by `used` (names) from `base`, in index order;
    @works from `work_base`. linker/user: name -> value. variants: the bits
    of VARIANTS that are on; piece X is read from the record of its last X__V
    (in X's place). Returns (code, {piece: address}, {work label: address},
    [init entry addresses], work end)."""
    read = {}
    for x, v, bit in slb.variants:
        if variants & bit:
            read[x] = v

    def record(i):
        return slb.piece(read.get(i, i))

    seen, pending = set(), []
    for name in used:
        entry = slb.lookup(name)
        if entry is None:
            raise PackError(f"{name} is not in the library")
        pending.append(entry[0])
    while pending:
        i = pending.pop()
        if i not in seen:
            seen.add(i)
            pending += list(record(i)["deps"])
    order = sorted(seen)
    place, at, pads = {}, base, {}
    for i in order:
        align = record(i)["align"]
        start = (at + align - 1) // align * align
        pads[i] = start - at
        place[i] = at = start
        at += len(record(i)["code"])
    work_at, works = work_base, {}
    for i in order:
        for w in record(i)["works"]:
            label, size, align = slb.work(w)
            if label in works:
                continue
            if align:
                work_at = (work_at + align - 1) // align * align
            works[label] = work_at
            work_at += size
    out, inits = bytearray(), []
    for i in order:
        piece = record(i)
        code = bytearray(piece["code"])
        for p in piece["relocs"]:
            struct.pack_into("<H", code, p, (struct.unpack_from("<H", code, p)[0] + place[i]) & 0xFFFF)
        for p, kind, ident, addend in piece["externs"]:
            if kind == KIND_CODES["rel8"]:
                displacement = place[ident] + addend - (place[i] + p + 1)
                if not -128 <= displacement <= 127:
                    raise PackError(f"JR out of range in piece {i}")
                code[p] = displacement & 0xFF
                continue
            if kind == KIND_CODES["piece"]:
                value = place[ident] + addend
            elif kind == KIND_CODES["workhi"]:
                code[p] = ((works[slb.work(ident)[0]] + addend) >> 8) & 0xFF
                continue
            elif kind in (KIND_CODES["piecehi"], KIND_CODES["piecelo"]):
                at_ = (place[i] if ident == 0xFFFF else place[ident]) + addend
                code[p] = (at_ >> 8 if kind == KIND_CODES["piecehi"] else at_) & 0xFF
                continue
            elif kind == KIND_CODES["work"]:
                value = works[slb.work(ident)[0]] + addend
            else:
                name = slb.symbol(ident)
                table = linker if kind == KIND_CODES["linker"] else user
                if name not in table:
                    what = "linker symbol" if table is linker else "function needed by the runtime"
                    raise PackError(f"undefined {what} {name}")
                value = table[name] + addend
            struct.pack_into("<H", code, p, value & 0xFFFF)
        if piece["init"] != 0xFFFF:
            inits.append(place[piece["init"]])
        out += bytes(pads[i]) + code
    return bytes(out), place, works, inits, work_at


# --------------------------------------------------------------------------

def report(library, slb):
    pieces = library.pieces
    lines = [f"fragments {len(library.fragments)}, blocks {len(library.blocks)},"
             f" pieces {len(pieces)}, code {sum(len(p.code) for p in pieces)} bytes,"
             f" SLB {len(slb)} bytes, assemblies {library.assemblies}"]
    for block in library.blocks:
        members = ([library.pieces[f.order] for f in block.fragments] if block.init_of is None
                   else [block.piece])
        lines.append(f"block {block.index:3d} " + " ".join(
            f"{p.name}({len(p.code)},r{len(p.relocs)},x{len(p.externs)})" for p in members))
    lines += ["warning: " + w for w in library.warnings]
    return "\n".join(lines) + "\n"


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--assembler")
    parser.add_argument("--runtime", type=Path, help="default: $SLANG_RUNTIME, else $SLANG_HOME/runtime")
    parser.add_argument("--output", type=Path, help="default: build/SLANGZXN.SLB, build/SLANGX1.SLB for --env x1")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--cache", type=Path, help="keep the result here for the same inputs")
    parser.add_argument("--env", choices=sorted(ENV_FILES), help="another target's SLB (default: zxn)")
    args = parser.parse_args(argv)
    try:
        if args.env and args.cache:
            library = pack_cached(args.cache, args.runtime, args.assembler, env=args.env)
        elif args.env:
            runtime = args.runtime or runtime_dir()
            library = pack(runtime, args.assembler, ENV_FILES[args.env], ENV_OVERRIDES[args.env],
                           env=env_values(runtime, args.env), host=ENV_HOSTS.get(args.env, args.env))
        else:
            library = (pack_cached(args.cache, args.runtime, args.assembler) if args.cache else
                       pack(args.runtime, args.assembler))
    except PackError as error:
        print(f"libpack: {error}", file=sys.stderr)
        return 1
    slb = write_slb(library)
    args.output = args.output or ROOT / "build" / f"SLANG{(args.env or 'zxn').upper()}.SLB"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(slb)
    text = report(library, slb)
    if args.report:
        args.report.write_text(text, encoding="utf-8")
    print(text.splitlines()[0])
    for warning in library.warnings:
        print("warning:", warning)
    return 0


if __name__ == "__main__":
    # through the module itself: a cache written here holds libpack.Library,
    # as tools/build.py reads it (not __main__.Library)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import libpack
    sys.exit(libpack.main(sys.argv[1:]))
