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
# X__NOROM stands in for X when the source has CONST __NOROM = 1 (zxn.env
# norom), then X__LOWRAM for CONST __LOWRAM = page (zxn.env lowram). The
# number is the variant's bit in the SLB pairs and in the compiler's CV_VARIANTS.
VARIANTS = (("__NOROM", 1), ("__LOWRAM", 2))
OVERRIDE_FILE = ROOT / "lib/zxn_ide.asm"
# Symbols the on-target linker defines (docs/slb-format.md).
# _BC.._SP are the system register works the compiler places in WORK.
LINKER_SYMBOLS = ("__WORK__", "__WORKEND__", "__IYWORK", "__IYEND", "MAIN", "RUNTIME_INIT",
                  "_BC", "_DE", "_HL", "_IX", "_IY", "_AF", "_CARRY", "_ZERO", "_SP", "__STACKTOP",
                  "__LOWRAM", "__MODTBL")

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


def preprocess(lines, fragment, defined, everywhere):
    """#if exists X ... #else ... #endif and !NAME -> NAME.

    When the #else part defines X itself (libfloat: f24add and f24mul both
    carry a return_CDE there), the #else part is used: the fragment stays
    self-contained and needs no other block. A second copy of X is renamed
    X__<fragment>. Otherwise X exists when some fragment defines it, and the
    fragment then depends on that one. `defined` collects the labels kept."""
    out, stack, rename = [], [], {}
    for i, line in enumerate(lines):
        directive = directive_of(line)
        match = re.match(r"#if\s+exists\s+(\S+)\s*$", directive, re.I)
        if match:
            name = match.group(1)
            if else_defines(lines, i, name):
                present = False
                if name.upper() in defined and all(stack):
                    rename[name.upper()] = f"{name}__{fragment.name}"
            else:
                present = name.upper() in everywhere
                if present and all(stack):
                    fragment.exists.append(name)
            stack.append(present)
            continue
        if re.match(r"#else\b", directive, re.I):
            if not stack:
                raise PackError(f"{fragment.name}: #else without #if")
            stack[-1] = not stack[-1]
            continue
        if re.match(r"#endif\b", directive, re.I):
            if not stack:
                raise PackError(f"{fragment.name}: #endif without #if")
            stack.pop()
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


def variant_base(name):
    """(X, bit) for X__NOROM or X__LOWRAM, else (None, 0)."""
    name = name.upper()
    for suffix, bit in VARIANTS:
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[:-len(suffix)], bit
    return None, 0


def load_library(runtime_dir, files=LIBRARY_FILES, override=OVERRIDE_FILE):
    """All fragments in load order. A fragment of lib/zxn_ide.asm replaces the
    one of the same name; the original stays as NAME__ORIG when it is called."""
    fragments = []
    for file in files:
        fragments += parse_fragments((runtime_dir / file).read_text(encoding="utf-8"),
                                     file, len(fragments))
    by_name = {}
    for fragment in fragments:
        if fragment.name.upper() in by_name:
            raise PackError(f"duplicate fragment {fragment.name}")
        by_name[fragment.name.upper()] = fragment
        fragment.label = fragment.name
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
        if orig.upper() in called:
            old.name = old.label = orig
            old.meta.pop("alias", None)
        else:
            dropped.add(old.name.upper())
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
                everywhere.add(label.upper())
    defined = set()
    for index, fragment in enumerate(fragments):
        fragment.order = index
        defined.add(fragment.label.upper())
        fragment.code = preprocess(fragment.code, fragment, defined, everywhere)
        if fragment.init:
            defined.add(fragment.label.upper() + "_INITIALIZE")
        fragment.init = preprocess(fragment.init, fragment, defined, everywhere)
    return fragments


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

    @property
    def name(self):
        if self.init_of is not None:
            return self.init_of.label + "_INITIALIZE"
        return self.fragments[0].label


def emit(block):
    """Assembly source of one block; every line carries a ';@n' marker."""
    out = [" ORG __ORG__"]
    block.lines = []
    pieces = ([(block.init_of, [block.name + ":"] + block.init_of.init)]
              if block.init_of is not None else
              [(f, [f.label + ":"] + f.code) for f in block.fragments])
    for fragment, lines in pieces:
        for raw in lines:
            line = parse_line(raw)
            n = len(block.lines)
            block.lines.append((line, fragment))
            if not line.text:
                continue
            if line.equ:
                out.append(f"{line.label} EQU {line.equ} ;@{n}")
                continue
            head = f"{line.label}:" if line.label and not line.label.startswith(".") else line.label
            body = f" {line.mnemonic} {', '.join(line.operands)}" if line.mnemonic else ""
            out.append(f"{head}{body} ;@{n}")
    return "\n".join(out) + "\n"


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
        code = [parse_line(l) for l in fragment.code]
        code = [l for l in code if l.mnemonic]
        last = code[-1] if code else None
        # An empty fragment that only holds EQU constants or @works (ZXNCALLS,
        # ZXNWORK) is never run. An empty one without them is an extra entry
        # (NOTHL) and runs into the next fragment.
        holder = not code and (fragment.meta.get("works") or
                               any(parse_line(l).equ for l in fragment.code))
        falls[fragment.order] = not holder and not (last and (ends_flow(last) or last.mnemonic in
                                               ("DB", "DW", "DS", "DEFB", "DEFW", "DEFS", "DEFM")))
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


def classify(asm, fragments):
    """Assemble the whole library at two origins: every symbol is absolute
    (same value) or relocatable. Also returns the externals that are needed."""
    lay = layout()
    works = []
    seen = set()
    for fragment in fragments:
        items = fragment.meta.get("works", [])
        align = int(fragment.meta.get("works_align", "0") or 0)
        for i, item in enumerate(items):
            label, _, size = item.partition(":")
            if label.upper() not in seen:
                seen.add(label.upper())
                works.append((label.strip(), int(size), align if i == 0 else 0))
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
            source.append(render(parse_line(raw)))
        if fragment.init:
            source.append(f"{fragment.label}_INITIALIZE:")
            source += [render(parse_line(raw)) for raw in fragment.init]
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


def render(line):
    if not line.text:
        return ""
    if line.equ:
        return f"{line.label} EQU {line.equ}"
    head = f"{line.label}:" if line.label and not line.label.startswith(".") else line.label
    body = f" {line.mnemonic} {', '.join(line.operands)}" if line.mnemonic else ""
    return head + body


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
    toks = tokens(expr.strip())
    if toks and toks[0] == ("op", "(") and toks[-1] == ("op", ")"):
        toks = toks[1:-1]
    if any(v.upper() in FUNCTIONS for _, v in toks):
        return False
    bad = {"<<", ">>", "*", "/", "%", "&", "|", "^", "~", "!", "(", ")", "<", ">", "="}
    if any(kind == "op" and v in bad for kind, v in toks):
        return False
    for i, (kind, value) in enumerate(toks):
        if value == ident or (ident == "$" and value == "$"):
            if i > 0 and toks[i - 1] == ("op", "-"):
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


def pack(runtime=None, assembler=None, files=LIBRARY_FILES, override=OVERRIDE_FILE,
         jobs=None):
    assembler = find_assembler(assembler)
    fragments = load_library(runtime or runtime_dir(), files, override)
    with tempfile.TemporaryDirectory() as tmp:
        asm = Assembler(assembler, tmp)
        works, needed, absolutes, relocatable, labels_of = classify(asm, fragments)
        groups, falls = group_blocks(fragments, labels_of)
        groups.sort(key=lambda g: g[0].order)
        blocks = [Block(i, g) for i, g in enumerate(groups)]
        for fragment in fragments:
            if fragment.init:
                if parse_line(fragment.init[-1]).mnemonic != "RET":
                    raise PackError(f"{fragment.name}: @init_code must end in RET")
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
        refused, warnings = [], []
        results = list(ThreadPoolExecutor(max_workers=jobs or os.cpu_count() or 2).map(
            lambda b: pack_block(asm, b, absolutes, local_abs, owner_block, needed), blocks))
        for problems in results:
            refused += problems
        if refused:
            raise PackError("refused:\n  " + "\n  ".join(refused))
        pieces = [Piece(f.order, f.label, fragment=f) for f in fragments]
        for block in blocks:
            if block.init_of is not None:
                block.piece = Piece(len(pieces), block.name, init_of=block.init_of)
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
        variants = variant_pairs(fragments, blocks, pieces, names)
        library = Library(fragments, blocks, names, works, absolutes, falls, refused, warnings,
                          asm.count, variants)
        library.pieces = pieces
    return library


def pack_cached(cache_dir, runtime=None, assembler=None, files=LIBRARY_FILES,
                override=OVERRIDE_FILE):
    """pack(), kept in cache_dir under a hash of every input (about 90 s saved)."""
    import hashlib
    import pickle
    digest = hashlib.sha256()
    runtime = runtime or runtime_dir()
    inputs = [Path(__file__), ROOT / "src/layout.inc"] + [runtime / f for f in files] + \
        ([override] if override else [])
    for path in inputs:
        digest.update(path.read_bytes())
    digest.update(str(find_assembler(assembler)).encode())
    cache = Path(cache_dir) / f"libpack-{digest.hexdigest()[:16]}.pickle"
    if cache.is_file():
        return pickle.loads(cache.read_bytes())
    library = pack(runtime, assembler, files, override)
    cache.parent.mkdir(parents=True, exist_ok=True)
    for old in cache.parent.glob("libpack-*.pickle"):
        old.unlink()
    cache.write_bytes(pickle.dumps(library))
    return library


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
    problems = []
    upper = {k.upper(): v for k, v in sym0.items()}
    for label in block.labels:
        if label not in upper:
            problems.append(f"{block.name}: label {label} not in the symbol table")
        block.labels[label] = upper.get(label)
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
            word0 = img0[p] | (img0[p + 1] << 8) if p + 1 < len(img0) else None
            word1 = image[p] | (image[p + 1] << 8) if p + 1 < len(img0) else None
            if word0 is not None and (word1 - word0) & 0xFFFF == delta and image[p + 1] != img0[p + 1]:
                if p in found:
                    problems.append(f"{block.name}: offset {p:04X} moves with two symbols")
                found[p] = kind_name
                p += 2
            else:
                problems.append(f"{block.name}: 8-bit reference at offset {p:04X}"
                                f" ({kind_name[1] or 'ORG'})")
                p += 1
    # method 2: source scan
    expected, refusals, jumps = scan_block(block, absolutes, local_abs, owner_block, needed)
    problems += refusals
    offsets = line_offsets(listing)
    ends = sorted(set(offsets.values()) | {len(img0)})
    scanned = {}
    for n, items in expected.items():
        line = block.lines[n][0]
        start = offsets.get(n)
        if start is None:
            problems.append(f"{block.name}: no listing offset for {line.text}")
            continue
        end = next(e for e in ends if e > start)
        for item_index, cls in items:
            pos = start + 2 * item_index if line.mnemonic in ("DW", "DEFW") else end - 2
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
    deps = {target for _, kind, target, _ in piece.externs if kind in ("piece", "rel8")}
    fragment = piece.fragment
    if fragment is not None:
        for call in fragment.meta.get("calls", []):
            if call.upper() not in names:
                # The cross compiler ignores these too (RuntimeManager.MarkUsed).
                warnings.append(f"{fragment.name}: @calls {call} is not in the library")
                continue
            deps.add(names[call.upper()][0])
        for exists in fragment.exists:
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


def variant_pairs(fragments, blocks, pieces, names):
    """(X, X__V, bit) piece triples, the __NOROM ones first. With the CONST
    of V the linker reads the record of X__V wherever it reads X's (a later
    triple wins: __LOWRAM after __NOROM, as slangc): X keeps its name and its
    place in the order (a fallthrough or JR into X lands on the new code), as
    slangc does. So X__V must be a block of its own without @init_code,
    nothing may point inside X, and the two must be called the same way."""
    by_label = {f.label.upper(): f for f in fragments}
    alone = {b.fragments[0].order for b in blocks if b.init_of is None and len(b.fragments) == 1}
    pairs, refused = [], []
    for v in sorted(fragments, key=lambda f: variant_base(f.label)[1]):
        base, bit = variant_base(v.label)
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
                if kind in ("piece", "rel8") and target == x.order and addend:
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

KIND_CODES = {"piece": 0, "work": 1, "linker": 2, "user": 3, "rel8": 4}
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
            if kind == "work":
                ident = work_ids[target.upper()]
            elif kind in ("linker", "user"):
                ident = symbol_names.index(target.upper())
            else:
                ident = target
            rec += struct.pack("<HBHH", pos, KIND_CODES[kind], ident, addend)
        deps = sorted(piece.deps)
        rec += struct.pack(f"<B{len(deps)}H", len(deps), *deps)
        rec += struct.pack(f"<B{len(piece.works)}H", len(piece.works),
                           *(work_ids[w[0].upper()] for w in piece.works))
        rec += struct.pack("<H", piece.init)
        records.append(rec)
    entries = []
    for name, (index, offset, fragment) in sorted(library.names.items()):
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
    for label, size, align in library.works:
        out += struct.pack("<HHB", string_at[label.upper()], size, align)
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
    struct.pack_into(HEADER, out, 0, b"SLB1", len(pieces), len(entries), len(symbol_names),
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
        self.variants = [struct.unpack_from("<HHB", data, variants_at + 5 * k)
                         for k in range(nvariants)]
        if magic != b"SLB1" or self.size != len(data):
            raise PackError("not an SLB1 file")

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

    def symbol(self, i):
        return self.string(struct.unpack_from("<H", self.data, self.symbols_at + 2 * i)[0])

    def work(self, i):
        s, size, align = struct.unpack_from("<HHB", self.data, self.works_at + 5 * i)
        return self.string(s), size, align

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
        init = struct.unpack_from("<H", self.data, at)[0]
        return {"code": self.data[code_at: code_at + size], "relocs": relocs,
                "externs": externs, "deps": deps, "works": works, "init": init}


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
    place, at = {}, base
    for i in order:
        place[i] = at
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
        out += code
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
    parser.add_argument("--output", type=Path, default=ROOT / "build/SLANGZXN.SLB")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--cache", type=Path, help="keep the result here for the same inputs")
    args = parser.parse_args(argv)
    try:
        library = (pack_cached(args.cache, args.runtime, args.assembler) if args.cache else
                   pack(args.runtime, args.assembler))
    except PackError as error:
        print(f"libpack: {error}", file=sys.stderr)
        return 1
    slb = write_slb(library)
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
    sys.exit(main(sys.argv[1:]))
