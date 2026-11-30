#!/usr/bin/env python3
"""Built libraries for the X1 IDE (docs/libbin.md): the #ASM of SLANG's
include/*.LIB assembled on the PC, so that the IDE puts the machine code in
place of assembling it.

Usage: python3 tools/libbin.py [--assembler PATH] [--include DIR] [--slb FILE]
           --output FILE  NAME.LIB ...

For one .LIB:
- The text: every line kept (the same line numbers), the lines between #ASM
  and #END emptied, and so are comment lines. The IDE reads this text in place
  of the .LIB.
- The unit: all the top-level #ASM blocks joined in order (the code block
  points at the work block). The IDE puts the whole unit at the first #ASM;
  the other #ASM put nothing. That gives the same bytes as assembling the
  source only when nothing between the blocks makes code: outside #ASM the
  .LIB may have only comments, MACHINE, CONST and #IF/#ELSE/#ENDIF lines.
- Segments: the unit split at each ALIGN n (the IDE fills with FFH up to a
  multiple of n, as ALIGN does).
- Relocations: assembled with each segment moved on its own; a word that moves
  with segment j is "segment j + k". A byte that moves alone is HIGH or LOW of
  a name in that segment: its line's expression must say which name and what
  is added (HIGH x, HIGH (x+c), LOW x, LOW (x+c)), else it is refused.
- Externals: names the unit does not define. A CONST of the .LIB is put in
  as its value; a runtime name (in the SLB) is kept as a word reference; any
  other name is refused.
- Names: every label (global, Name.local) and EQU, with its segment and
  offset, or its value.
- Assumptions: names used in the .LIB's #IF lines that the .LIB does not
  define before: they were 0 (not known) when it was built.
The result is checked: placed at other addresses (low bytes 00H, FEH, FFH),
it must be byte for byte what AILZ80ASM makes there, and every name's value
what the assembler gives it.
"""

import argparse
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import crc16, find_assembler, symbols  # noqa: E402

MAGIC = b"SLL1"
ITEM_HEAD = 26                  # (an item's fixed head: encode_item)
DIR_ENTRY = 24
NAME_MAX = 32                   # the IDE's names (L_NAME)
LINE_MAX = 255                  # the IDE's lines
BUCKETS = 128
BLOOM_BITS = 512
FILL_MIN = 16                   # a run this long or longer is kept as a fill
SEGS_MAX = 4                    # the IDE's (CX1 XL_SEGS)
LOCAL_MAX = NAME_MAX - 3        # a local label's name: the IDE keeps ".", 2 bytes and it
ITEMS_MAX = 8                   # (CX1 XL_ITEMS)

REGISTERS = {"A", "B", "C", "D", "E", "H", "L", "I", "R", "F", "AF", "BC", "DE", "HL", "SP", "IX", "IY",
             "NZ", "Z", "NC", "PO", "PE", "P", "M", "AF'", "IXH", "IXL", "IYH", "IYL"}
OPERATORS = {"HIGH", "LOW", "MOD", "AND", "OR", "XOR", "NOT", "SHL", "SHR"}


class LibError(Exception):
    pass


def fletcher(data):
    """A second check of a .LIB beside its CRC-16 (both must match: a
    same-length change matching both is far less likely):
    s1 = s1 + byte, s2 = s2 + s1, each 8 bits -> s2 * 256 + s1."""
    s1 = s2 = 0
    for b in data:
        s1 = (s1 + b) & 0xFF
        s2 = (s2 + s1) & 0xFF
    return (s2 << 8) | s1


def name_hash(name):
    """The IDE's hash (C_HASHNAME): rotate left, XOR each character."""
    h = 0
    for ch in name.encode("latin-1"):
        h = ((h << 1) | (h >> 7)) & 255
        h ^= ch
    return h


def bloom_index(name):
    """A 9-bit index: the hash, and the low bit of the last character."""
    return name_hash(name) | ((name.encode("latin-1")[-1] & 1) << 8)


# --------------------------------------------------------------------------
# The .LIB text

def strip_slang_comment(line):
    """A SLANG line without its // comment (not inside a string)."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif line.startswith("//", i):
            return line[:i]
    return line


def directive(line):
    m = re.match(r"\s*#(\w+)", line)
    return m.group(1).upper() if m else None


class Expr:
    """#IF and CONST expressions of the .LIB, as the IDE reads them: 16-bit
    words, + - * / (unsigned) and ( ); in #IF, one comparison (== <> != <
    > <= >=, unsigned) at the top (a single = is not one of the IDE's). Names not known are 0 and are noted. What
    the IDE would read otherwise (AND, OR, XOR, a comparison inside, ENV_TYPE
    and OS_TYPE whose values are the target's) is refused."""

    TOKEN = re.compile(r"\s*(\$[0-9A-Fa-f]+|%[01]+|[0-9][0-9A-Fa-f]*[Hh]?|[A-Za-z_@^][\w@^]*|<>|<=|>=|==|!=|.)")
    COMPARE = {"==": lambda a, b: a == b, "<>": lambda a, b: a != b,
               "!=": lambda a, b: a != b, "<": lambda a, b: a < b, ">": lambda a, b: a > b,
               "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b}

    def __init__(self, text, values, unknown):
        self.tokens = [t for t in self.TOKEN.findall(text) if t.strip()]
        self.at, self.values, self.unknown = 0, values, unknown

    def peek(self):
        return self.tokens[self.at].upper() if self.at < len(self.tokens) else None

    def take(self):
        if self.at >= len(self.tokens):
            raise LibError("expression: it ends too soon")
        self.at += 1
        return self.tokens[self.at - 1]

    def parse(self, condition=False):
        """-> its value (a condition: 1 or 0)."""
        if condition and self.peek() == "(" and self.closing(0) == len(self.tokens) - 1:
            self.tokens = self.tokens[1:-1]     # (#IF (a != 1): the parentheses around it)
        v = self.sum()
        if condition and self.peek() in self.COMPARE:
            v = int(self.COMPARE[self.take()](v, self.sum()))
        if self.peek() is not None:
            raise LibError(f"expression not taken in a built library: {' '.join(self.tokens)}")
        return v

    def closing(self, at):
        depth = 0
        for i in range(at, len(self.tokens)):
            depth += {"(": 1, ")": -1}.get(self.tokens[i], 0)
            if depth == 0:
                return i
        return None

    def sum(self):
        v = self.product()
        while self.peek() in ("+", "-"):
            v = (v + self.product()) & 0xFFFF if self.take() == "+" else (v - self.product()) & 0xFFFF
        return v

    def product(self):
        v = self.unary()
        while self.peek() in ("*", "/"):
            op = self.take()
            w = self.unary()
            if op == "/" and w == 0:
                raise LibError("expression: / 0")
            v = (v * w) & 0xFFFF if op == "*" else v // w
        return v

    def unary(self):
        if self.peek() == "-":
            self.take()
            return -self.unary() & 0xFFFF
        if self.peek() == "(":
            self.take()
            v = self.sum()
            if self.take() != ")":
                raise LibError("expression: ')' expected")
            return v
        t = self.take()
        if t.startswith("$"):
            return int(t[1:], 16) & 0xFFFF
        if t.startswith("%"):
            return int(t[1:], 2) & 0xFFFF
        if t[0].isdigit():
            return (int(t[:-1], 16) if t[-1] in "Hh" else int(t)) & 0xFFFF
        if re.match(r"[A-Za-z_@^]", t):
            name = t.upper()
            if name in ("ENV_TYPE", "OS_TYPE", "AND", "OR", "XOR", "MOD", "NOT"):
                raise LibError(f"expression not taken in a built library: {name}")
            if name in self.values:
                return self.values[name]
            self.unknown.add(name)
            return 0
        raise LibError(f"expression not taken in a built library: {t!r}")


def read_lib(data):
    """-> (lines with their ends, the blocks [(first line number, lines)],
    CONST values, assumptions {name: 0}) of a .LIB (bytes)."""
    text = data.decode("latin-1")
    if re.search("\r(?!\n)", text):     # the IDE ends a line at a lone CR too
        raise LibError("a CR without LF (a line end the IDE reads differently)")
    lines = text.split("\n")             # (not splitlines: 85H and 1CH are not line ends here)
    lines = [l + "\n" for l in lines[:-1]] + ([lines[-1]] if lines[-1] else [])
    blocks, inside, depth, taken = [], None, [], [True]
    values, asm_values, assumed = {}, {}, {}    # (#IF sees CONST, not CONST ASM: as slangc)
    for number, raw in enumerate(lines, 1):
        line = raw.rstrip("\r\n")
        if len(line) > LINE_MAX:
            raise LibError(f"line {number}: longer than {LINE_MAX}")
        word = directive(line)
        if inside is not None:
            if word in ("END", "ENDIF"):
                blocks.append(inside)
                inside = None
            else:
                inside[1].append(line)
            continue
        code = strip_slang_comment(line).strip()
        if word == "ASM":
            if depth:
                raise LibError(f"line {number}: #ASM inside #IF")
            inside = (number, [])
            continue
        if word == "IF":
            unknown = set()
            value = Expr(code[3:], values, unknown).parse(condition=True)
            for name in unknown:
                if len(name) > NAME_MAX:
                    raise LibError(f"line {number}: {name}: longer than {NAME_MAX}")
                assumed.setdefault(name, 0)
            depth.append(value)
            taken.append(taken[-1] and bool(value))
            continue
        if word == "ELSE":
            if not depth:
                raise LibError(f"line {number}: #ELSE without #IF")
            taken[-1] = taken[-2] and not depth[-1]
            continue
        if word in ("ENDIF", "END"):
            if not depth:
                raise LibError(f"line {number}: #{word} outside #IF and #ASM")
            depth.pop()
            taken.pop()
            continue
        if word is not None:
            raise LibError(f"line {number}: #{word} is not taken in a built library")
        if not code:
            continue
        m = re.match(r"(?i)CONST\s+(.*);\s*$", code)
        if m:
            for item in m.group(1).split(","):
                mm = re.match(r"(?i)\s*(ASM\s+)?([A-Za-z_][\w]*)\s*=\s*(.+)$", item)
                if not mm:
                    raise LibError(f"line {number}: CONST not read")
                if taken[-1]:
                    unknown = set()
                    v = Expr(mm.group(3), {**values, **asm_values}, unknown).parse()
                    if unknown:
                        raise LibError(f"line {number}: CONST uses names not known: {sorted(unknown)}")
                    (asm_values if mm.group(1) else values)[mm.group(2).upper()] = v & 0xFFFF
            continue
        if re.match(r"(?i)MACHINE\s+[A-Za-z_]\w*\s*\(\s*\d+\s*\)\s*:\s*[A-Za-z_][\w.]*\s*;\s*$", code):
            continue
        raise LibError(f"line {number}: only comments, MACHINE, CONST and #IF may be outside #ASM: {code[:40]!r}")
    if inside is not None:
        raise LibError("#END missing")
    if depth:
        raise LibError("#IF not closed")
    if not blocks:
        raise LibError("no #ASM")
    return lines, blocks, {**values, **asm_values}, assumed


def item_text(lines, blocks):
    """The text the IDE reads: #ASM bodies emptied; a comment line kept as
    "//" (the compiler counts a statement's line from where it started to
    read, a comment line included: the same error lines as the source)."""
    body = set()
    for first, block_lines in blocks:
        body.update(range(first + 1, first + 1 + len(block_lines)))
    out = []
    for number, raw in enumerate(lines, 1):
        end = raw[len(raw.rstrip("\r\n")):]
        line = raw.rstrip("\r\n")
        if number in body:
            line = ""
        elif line.lstrip().startswith("//"):
            line = "//"
        out.append(line + end)
    return "".join(out).encode("latin-1")


# --------------------------------------------------------------------------
# The unit: assembled at several places

def asm_code(line):
    """An #ASM line without its ; comment (quotes kept)."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'" and not (ch == "'" and line[max(0, i - 2):i].upper() == "AF"):
            quote = ch
        elif ch == ";":
            return line[:i]
    return line


ALIGN = re.compile(r"^\s+ALIGN\s+(\S+)\s*$|^ALIGN\s+(\S+)\s*$", re.I)


def number(text):
    t = text.strip()
    if t.startswith("$"):
        return int(t[1:], 16)
    if t[-1] in "Hh":
        return int(t[:-1], 16)
    return int(t)


def segments_of(lines):
    """-> [(align, lines)] split at the ALIGN lines (an ALIGN with a label is refused)."""
    segs, cur, align = [], [], 1
    for line in lines:
        code = asm_code(line)
        if re.search(r"(?i)\bALIGN\b", code):
            m = ALIGN.match(code.rstrip())
            if not m:
                raise LibError(f"ALIGN not taken: {line.strip()!r}")
            n = number(m.group(1) or m.group(2))
            if n & (n - 1) or not 1 < n <= 256:
                raise LibError(f"ALIGN {n}: a power of 2 up to 256")
            segs.append((align, cur))
            cur, align = [], n
            continue
        cur.append(line)
    segs.append((align, cur))
    return segs


class Unit:
    def __init__(self, assembler, workdir, segs, consts, externals):
        self.assembler, self.workdir = assembler, Path(workdir)
        self.segs, self.consts, self.externals = segs, consts, externals
        self.runs = 0

    def source(self, bases, ext_values):
        out = [f"{n} EQU {v}" for n, v in sorted(self.consts.items())]   # (first: DS n needs n before)
        out += [f"{n} EQU {v}" for n, v in sorted(ext_values.items())]
        out += [f" ORG {bases[0] - 1}", " DB 0"]  # (the image starts here: a DS first is written out)
        for k, (align, lines) in enumerate(self.segs):
            out.append(f" ORG {bases[k]}")
            out.append(marker(k))
            out += lines
            out.append(marker(k, end=True))
            out.append(" DB 0")                 # (a DS at the end is written out)
        return "\n".join(out) + "\n"

    def run(self, bases, ext_values=None):
        """-> (segment images, symbols) assembled with the segments at bases."""
        ext_values = ext_values or {n: 0xE000 + 0x10 * i for i, n in enumerate(sorted(self.externals))}
        self.runs += 1
        stem = self.workdir / f"u{self.runs}"
        Path(str(stem) + ".asm").write_text(self.source(bases, ext_values), encoding="utf-8")
        result = subprocess.run([self.assembler, "-i", str(stem) + ".asm", "-bin", str(stem) + ".bin",
                                 "-sym", str(stem) + ".sym", "-f", "-gap", "255"], capture_output=True, text=True)
        if result.returncode or not re.search(r"^0 error\(s\)", result.stdout, re.M):
            errors = [l for l in result.stdout.splitlines() if re.search(r"E\d{4}", l)]
            raise LibError("assembly failed: " + ("; ".join(errors[:8]) or result.stdout[-400:]))
        image = Path(str(stem) + ".bin").read_bytes()
        syms = symbols(Path(str(stem) + ".sym"))
        out = []
        for k in range(len(self.segs)):
            s, e = marker_at(syms, k), marker_at(syms, k, end=True)
            out.append(image[s - bases[0] + 1:e - bases[0] + 1])    # (DS and gaps: FFH, as the IDE's DS)
        return out, {n: v for n, v in syms.items() if "__SEG" not in n}


def marker(k, end=False):
    """A segment's start or end mark: a global label only at the unit's start;
    the others are local labels, so that a local label after ALIGN stays in
    the scope of the global label before it, as the IDE's #ASM keeps it
   ."""
    name = f"__SEG{k}_END__" if end else f"__SEG{k}__"
    return f"{name}:" if k == 0 and not end else f".{name}:"


def marker_at(syms, k, end=False):
    name = f"__SEG{k}_END__" if end else f"__SEG{k}__"
    found = [v for n, v in syms.items() if n == name or n.endswith("." + name)]
    if len(found) != 1:
        raise LibError(f"{name}: not found once")
    return found[0]


def find_externals(assembler, workdir, segs, consts):
    """Names the unit uses but does not define (from the assembler's errors)."""
    found = set()
    for _ in range(64):
        unit = Unit(assembler, workdir, segs, consts, found)
        try:
            unit.run([0x4000 + 0x4000 * k for k in range(len(segs))])
            return found
        except LibError as e:
            names = set(re.findall(r"未定義:([A-Za-z_@][\w.@]*)", str(e)))
            names |= set(re.findall(r"undefined[^:]*:\s*([A-Za-z_@][\w.@]*)", str(e), re.I))
            if not names - found:
                raise
            found |= names
    raise LibError("too many undefined names")


def bases_for(segs, start, gap=0x200):
    """Each segment placed after the one before (with its align), from start."""
    bases, at = [], start
    for align, lines in segs:
        at = (at + align - 1) // align * align
        bases.append(at)
        at += 0x1800 + gap
    return bases


NUM = r"(\$[0-9A-Fa-f]+|\d[0-9A-Fa-f]*[Hh]?)"
NAME_RE = r"([A-Za-z_.][\w.]*)"
OPERAND_END = re.compile(r"\s*(,|$)")


def byte_reference(line, offsets, seg_of, j):
    """HIGH x, HIGH (x+c), LOW x or LOW (x+c) as a whole operand of this line:
    -> (kind, k) for segment j (1 HIGH, 2 LOW). HIGH and LOW bind before +
    (AILZ80ASM): HIGH x+1 is (HIGH x)+1 and is refused, as is any other form;
    so is x/256 (the IDE's / is signed: another byte from 8000H)."""
    code = asm_code(line)
    target = rf"(?:\(\s*{NAME_RE}\s*(?:([+-])\s*{NUM})?\s*\)|{NAME_RE})"
    refs = []
    for m in re.finditer(rf"(?i)(?:^|,|\s)(HIGH|LOW)\s*{target}", code):
        if OPERAND_END.match(code, m.end()):
            refs.append((1 if m.group(1).upper() == "HIGH" else 2, m.group(2) or m.group(5), m.group(3), m.group(4)))
    refs = [r for r in refs if r[1].upper() in offsets and seg_of[r[1].upper()] == j]
    if len(refs) != 1:
        raise LibError(f"a byte that moves with a label, not read as one HIGH/LOW: {line.strip()!r}")
    kind, name, sign, add = refs[0]
    k = offsets[name.upper()] + ((number(add) if sign == "+" else -number(add)) if add else 0)
    return kind, k


def line_ranges(assembler, workdir, unit, bases):
    """Offset of each source line of each segment (from a listing)."""
    unit.runs += 1
    stem = Path(workdir) / f"l{unit.runs}"
    ext_values = {n: 0xE000 + 0x10 * i for i, n in enumerate(sorted(unit.externals))}
    src = [f"{n} EQU {v}" for n, v in sorted(unit.consts.items())]
    src += [f"{n} EQU {v}" for n, v in sorted(ext_values.items())]
    for k, (align, lines) in enumerate(unit.segs):
        src.append(f" ORG {bases[k]}")
        src.append(marker(k))
        for n, line in enumerate(lines):
            code = asm_code(line).rstrip()
            src.append(f"{code} ;@{k}:{n}")
        src.append(marker(k, end=True))
        src.append(" DB 0")
    Path(str(stem) + ".asm").write_text("\n".join(src) + "\n", encoding="utf-8")
    subprocess.run([assembler, "-i", str(stem) + ".asm", "-bin", str(stem) + ".bin", "-lst", str(stem) + ".lst",
                    "-f", "-gap", "255"], capture_output=True, text=True, check=True)
    where = {}
    for text in Path(str(stem) + ".lst").read_text(encoding="utf-8-sig").splitlines():
        m = re.search(r";@(\d+):(\d+)\s*$", text)
        a = re.match(r"^[0-9A-F]{6} ([0-9A-F]{4}) ", text)     # (file offset, address)
        if m and a:
            k, n = int(m.group(1)), int(m.group(2))
            where.setdefault((k, n), int(a.group(1), 16) - bases[k])
    return where


def build_unit(assembler, workdir, blocks, consts, runtime_names):
    lines = [line for first, block in blocks for line in block]
    words = keywords()
    for line in lines:
        if signed_ops(line):                    # (fixed bytes too)
            raise LibError(f"/ % or >> (signed in the IDE): {line.strip()!r}")
        rest = label_of(asm_code(line), words)[1].split(None, 1)
        if rest and rest[0].upper() == "INCLUDE":   # (its file the build's, not the compile's)
            raise LibError(f"INCLUDE in a built library: {line.strip()!r}")
        if rest and rest[0].upper() in ("ORG", "MACRO", "ENDM", "REPT", "ENDR", "IF", "ENDIF", "ELSE", "DEFL"):
            raise LibError(f"{rest[0].upper()}: not in the IDE's #ASM: {line.strip()!r}")   #
    segs = segments_of(lines)
    if len(segs) > SEGS_MAX:
        raise LibError(f"more than {SEGS_MAX} segments (ALIGN)")
    externals = find_externals(assembler, workdir, segs, consts)
    for name in externals:
        if name.upper() not in runtime_names:
            raise LibError(f"{name}: not defined in the library, nor a runtime name")
        if len(name) > NAME_MAX:
            raise LibError(f"{name}: longer than {NAME_MAX}")
    unit = Unit(assembler, workdir, segs, consts, externals)
    base = bases_for(segs, 0x4000)
    images, syms = unit.run(base)
    # which segment each name is in, and its offset (or a value)
    names = {n: v for n, v in syms.items() if n.upper() not in consts and n not in externals}
    moved = []
    deltas = []
    for j, (align, _) in enumerate(segs):
        d = 0x0101 if align == 1 else max(align, (0x0101 + align - 1) // align * align)
        b = list(base)
        for i in range(j, len(segs)):
            b[i] += d                           # (the later ones too: they stay in order)
        moved.append(unit.run(b))
        deltas.append(d)
    seg_of, offsets, values = {}, {}, {}
    for n, v in names.items():
        key = n.upper()
        if len(key) > NAME_MAX:
            raise LibError(f"{n}: longer than {NAME_MAX}")
        if "." in key and len(key.split(".", 1)[1]) > LOCAL_MAX:
            raise LibError(f"{n}: a local name longer than {LOCAL_MAX} (the IDE's .x: 3 + it)")
        # moving segment j moves the later ones too: a label of segment k
        # moves in the runs j <= k; a value (EQU of numbers) never moves
        shift = [moved[j][1][n] - v for j in range(len(segs))]
        if all(s == 0 for s in shift):
            values[key] = v & 0xFFFF
            continue
        owner = max(j for j in range(len(segs)) if shift[j])
        if any(shift[j] != (deltas[j] if j <= owner else 0) for j in range(len(segs))):
            raise LibError(f"{n}: does not move as a label")
        seg_of[key] = owner
        offsets[key] = v - base[owner]
    if len(names) != len({n.upper() for n in names}):
        raise LibError("two names differ only in case")
    check_later_names(lines, {n.upper() for n in names}, set(offsets), externals)
    # relocations: positions that move when segment j alone moves
    where = line_ranges(assembler, workdir, unit, base)
    relocs = []
    for j in range(len(segs)):
        b = list(base)
        b[j] += deltas[j]
        if j + 1 < len(segs) and b[j] + len(images[j]) >= b[j + 1]:
            raise LibError("segments too close")
        imgs_j, _ = unit.run(b)
        aligned = deltas[j] & 0xFF == 0         # (a 256-aligned segment: low bytes do not move)
        for k, (img0, img1) in enumerate(zip(images, imgs_j)):
            if len(img0) != len(img1):
                raise LibError("a segment's length depends on where it is")
            p = 0
            while p < len(img0):
                if img0[p] == img1[p]:
                    p += 1
                    continue
                if signed_ops(line_at(where, k, p, segs)):
                    raise LibError(f"a label with / % or >> (signed in the IDE): "
                                   f"{line_at(where, k, p, segs).strip()!r}")
                if not aligned and p + 1 < len(img0):
                    w0, w1 = img0[p] | (img0[p + 1] << 8), img1[p] | (img1[p + 1] << 8)
                    if (w1 - w0) & 0xFFFF == deltas[j]:
                        relocs.append((k, p, 0, j, (w0 - base[j]) & 0xFFFF))
                        p += 2
                        continue
                line = line_at(where, k, p, segs)
                if aligned and not re.search(r"(?i)\bHIGH\b|/\s*256", asm_code(line)):
                    if p == 0:
                        raise LibError(f"a moving byte not read: {line.strip()!r}")
                    w0 = img0[p - 1] | (img0[p] << 8)   # a word: its high byte moved
                    relocs.append((k, p - 1, 0, j, (w0 - base[j]) & 0xFFFF))
                else:
                    kind, kk = byte_reference(line, offsets, seg_of, j)
                    relocs.append((k, p, kind, j, kk & 0xFFFF))
                p += 1
    relocs = sorted(set(relocs))
    # the last global label (or EQU name) of the unit, in its order: a source
    # #ASM block after it goes on in its scope (A_SCOPE)
    last = None
    for seg_lines in (l for _, l in segs):
        for line in seg_lines:
            code = asm_code(line)
            m = re.match(r"\s*([A-Za-z_][\w]*)\s*:", code) or re.match(r"([A-Za-z_][\w]*)(\s|$)", code)
            if m and m.group(1).upper() in {n.upper() for n in names}:
                last = m.group(1).upper()
    # externals: words that move with the name's made-up value
    exts = []
    for name in sorted(externals):
        vals = {n: 0xE000 + 0x10 * i for i, n in enumerate(sorted(externals))}
        vals[name] += 0x0101
        imgs_e, _ = unit.run(base, vals)
        for k, (img0, img1) in enumerate(zip(images, imgs_e)):
            p = 0
            while p < len(img0):
                if img0[p] == img1[p]:
                    p += 1
                    continue
                w0 = img0[p] | (img0[p + 1] << 8)
                w1 = img1[p] | (img1[p + 1] << 8)
                if (w1 - w0) & 0xFFFF != 0x0101:
                    raise LibError(f"{name}: used other than as a word")
                ext0 = 0xE000 + 0x10 * sorted(externals).index(name)
                exts.append((k, p, name.upper(), (w0 - ext0) & 0xFFFF))
                p += 2
    exts.sort(key=lambda e: (e[0], e[1]))     # (the IDE takes them in the order it writes)
    for line in lines:                          # a local label before the first global one: its
        code = asm_code(line)                   #  scope would be the program's
        m = LABEL_DEF.match(code)
        word = (m.group(1) or m.group(2)) if m else None
        if word and (m.group(1) or not code[:1].isspace()):
            if word.startswith("."):
                raise LibError(f"a local label before the first global one: {line.strip()!r}")
            if word.upper() in {n.upper() for n in names}:
                break
    return {"segs": segs, "images": images, "relocs": relocs, "exts": exts, "seg_of": seg_of,
            "offsets": offsets, "values": values, "unit": unit, "last": last}


def keywords():
    """The IDE #ASM's mnemonics and directives (tools/asmtable.py, A_DIRS)."""
    import asmtable
    return {m.upper() for m in asmtable.mnemonics()} | {
        "DB", "DEFB", "DW", "DEFW", "DS", "DEFS", "ALIGN", "EQU", "INCLUDE", "ORG", "MACRO", "ENDM",
        "REPT", "ENDR", "IF", "ENDIF", "ELSE", "DEFL"}


def label_of(code, words):
    """An #ASM line's label: "name:" anywhere, or a name in its first column
    that is not a mnemonic or directive -> (name, the rest)."""
    m = re.match(r"\s*([A-Za-z_.][\w.]*)\s*:", code)
    if m:
        return m.group(1), code[m.end():]
    m = re.match(r"([A-Za-z_.][\w.]*)(?=\s|$)", code)
    if m and m.group(1).upper() not in words:
        return m.group(1), code[m.end():]
    return None, code


LABEL_DEF = re.compile(r"\s*([A-Za-z_.][\w.]*)\s*:|([A-Za-z_.][\w.]*)(?=\s|$)")
WORD_RE = re.compile(r"[A-Za-z_.][\w.]*")
FORMS_KNOWN_ONLY = {"EQU", "DS", "DEFS", "ALIGN"}


def operands(code):
    """The comma-separated operands of an #ASM line's code (after its
    mnemonic or directive), at the top level (parentheses, quotes)."""
    out, depth, quote, cur = [], 0, None, ""
    for ch in code:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
            continue
        cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def check_later_names(lines, names, moving=None, outside=()):
    """How the unit's labels are used, as the IDE's #ASM reads them
    (docs/asm.md), and as the bundle can keep them:
    - a label after its line (local labels by their scope): only "name +-
      known" with that name once (known + name), or HIGH / LOW of it as a
      byte operand; never in EQU, DS or ALIGN;
    - any label: only those forms, or the difference of two labels (a
      constant); no other operator on a label, as HIGH (Q & 0800H), whose
      byte may change with the place in a way the sampled places do not
      show;
    - no INCLUDE (its file would be the build's, not the compile's).
    The rest is refused."""
    words = keywords()
    scope, defined_at, keys = None, {}, []
    for name in outside:                        # runtime names: known, and moving
        defined_at[(None, name.upper())] = -1   #  (no other operator on them)
    defined_at[(None, "__HERE__")] = -1         # $: this line's place
    for i, line in enumerate(lines):          # where each one is defined
        word, rest = label_of(asm_code(line), words)
        if word:
            key = word.upper()
            if not key.startswith("."):
                if key in names:
                    scope = key
                    defined_at.setdefault((None, key), i)
            else:
                defined_at.setdefault((scope, key[1:]), i)
        keys.append(scope)

    def key_of(word, scope):
        w = word.upper()
        if w.startswith("."):
            return (scope, w[1:])
        if "." in w:
            head, local = w.split(".", 1)
            return (head, local)
        return (None, w)

    def is_label(word, scope):
        return key_of(word, scope) in defined_at

    def moves(word, scope):                     # (an EQU of numbers does not)
        if moving is None or word.upper() == "__HERE__" or word.upper() in outside_up:
            return True
        head, local = key_of(word, scope)
        return (f"{head}.{local}" if head else local) in moving
    outside_up = {n.upper() for n in outside}
    simple = r"[^+\-*/%&|^<>~!()$]+"           # a known value: no operator in it
    for i, line in enumerate(lines):
        word, rest = label_of(asm_code(line), words)
        parts = rest.split(None, 1)
        if not parts:
            continue
        op = parts[0].upper()
        if op == "INCLUDE":
            raise LibError(f"INCLUDE in a built library: {line.strip()!r}")
        args = parts[1] if len(parts) > 1 else ""
        for operand in operands(args):
            operand = re.sub(r"\$(?![0-9A-Fa-f])", "__HERE__", operand)
            plain = re.sub(r"'[^']*'|\"[^\"]*\"", "", operand)
            named = [w for w in WORD_RE.findall(plain)
                     if w.upper() not in ("HIGH", "LOW") and is_label(w, keys[i])]
            later = [w for w in named if defined_at[key_of(w, keys[i])] > i]
            labels = [w for w in named if w in later or moves(w, keys[i])]
            if not labels:
                continue
            if later and op in FORMS_KNOWN_ONLY:
                raise LibError(f"a later label in {op}: {line.strip()!r}")
            if later and op in ("BIT", "SET", "RES", "IM", "RST"):    # (a field of the opcode)
                raise LibError(f"a later label in {op}'s number: {line.strip()!r}")
            runtime = [w for w in labels if w.upper() in outside_up]
            if runtime and (len(labels) != 1 or op in ("DB", "DEFB") or
                            re.match(r"(?i)(HIGH|LOW)(?![\w.])", operand)):
                raise LibError(f"a runtime name not as a word name +- known: {line.strip()!r}")   #
            form = operand
            hm = re.match(r"(?i)(HIGH|LOW)(?![\w.])\s*(.*)$", form)
            if hm:
                form = hm.group(2).strip()
                if not (re.fullmatch(r"[A-Za-z_.][\w.]*", form) or
                        form.startswith("(") and Expr_closing(form) == len(form) - 1):
                    # HIGH x+1 is (HIGH x)+1: refused whether or not the byte moves
                    raise LibError(f"HIGH / LOW of more than a name without ( ), "
                                   f"not read as one HIGH/LOW: {line.strip()!r}")
                others = [o.upper() for o in operands(args) if o is not operand]
                if later and (op in ("DW", "DEFW", "JP", "CALL", "JR", "DJNZ") or operand.startswith("(") or
                              any(o in ("BC", "DE", "HL", "SP", "IX", "IY", "AF") for o in others)):
                    raise LibError(f"HIGH / LOW of a later label not as a byte: {line.strip()!r}")
            if form.startswith("(") and form.endswith(")") and Expr_closing(form) == len(form) - 1:
                form = form[1:-1].strip()
            one = rf"(?:{simple}\+\s*)?(?P<n>[A-Za-z_.][\w.]*)(?:\s*[+-]\s*{simple})*"
            m = re.fullmatch(one, form, re.I)
            if m and len(labels) == 1 and m.group("n").upper() == labels[0].upper():
                continue                         # name +- known, its HIGH / LOW
            two = rf"(?P<a>[A-Za-z_.][\w.]*)\s*-\s*(?P<b>[A-Za-z_.][\w.]*)(?:\s*[+-]\s*{simple})*"
            m = re.fullmatch(two, form, re.I)
            if m and not hm and not later and len(labels) == 2:
                continue                         # the difference of two labels before it
            if later:
                raise LibError(f"a later label not as the IDE's #ASM takes it: {line.strip()!r}")
            raise LibError(f"a label in a form the bundle does not keep: {line.strip()!r}")


def Expr_closing(text):
    depth = 0
    for i, ch in enumerate(text):
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if depth == 0:
            return i
    return -1


def signed_ops(line):
    """The line uses / % or >> (outside strings; %0101 is a number): their
    16-bit meaning in the IDE (signed / and %) differs from AILZ80ASM's from
    8000H on."""
    code = re.sub(r"'[^']*'|\"[^\"]*\"", "", asm_code(line))
    code = re.sub(r"%[01]+\b", "", code)
    return re.search(r"/|%|>>", code) is not None


def line_at(where, k, p, segs):
    best = None
    for (kk, n), off in where.items():
        if kk == k and off <= p and (best is None or off >= best[0]):
            best = (off, n)
    if best is None:
        raise LibError("a position outside the lines")
    return segs[k][1][best[1]]


def place(built, bases, ext_values):
    """The unit's bytes with the segments at bases (Python, as the IDE does)."""
    out = []
    for k, img in enumerate(built["images"]):
        out.append(bytearray(img))
    for (k, p, kind, j, kk) in built["relocs"]:
        v = (bases[j] + kk) & 0xFFFF
        if kind == 0:
            out[k][p:p + 2] = struct.pack("<H", v)
        elif kind == 1:
            out[k][p] = v >> 8
        else:
            out[k][p] = v & 0xFF
    for (k, p, name, add) in built["exts"]:
        out[k][p:p + 2] = struct.pack("<H", (ext_values[name] + add) & 0xFFFF)
    return [bytes(b) for b in out]


def check(built):
    """Placed at other addresses (low bytes 00H, FEH, FFH), the bytes and the
    names' values are what the assembler gives there."""
    unit, segs = built["unit"], built["segs"]
    externals = sorted(unit.externals)
    for start in (0x5000, 0x50FE, 0x70FF, 0x91FE):
        bases = bases_for(segs, start, gap=0x333)
        vals = {n: 0xC000 + 0x111 * i + (start & 0xFF) for i, n in enumerate(externals)}
        images, syms = unit.run(bases, vals)
        mine = place(built, bases, {n.upper(): v for n, v in vals.items()})
        if mine != images:
            for k, (a, b) in enumerate(zip(mine, images)):
                for i, (x, y) in enumerate(zip(a, b)):
                    if x != y:
                        raise LibError(f"placed at {bases[0]:04X}: segment {k} byte {i:04X}: {x:02X}, assembler {y:02X}")
            raise LibError("placed: lengths differ")
        for n, v in syms.items():
            key = n.upper()
            if key in built["values"]:
                ok = built["values"][key] == v & 0xFFFF
            elif key in built["offsets"]:
                ok = bases[built["seg_of"][key]] + built["offsets"][key] == v
            else:
                continue
            if not ok:
                raise LibError(f"{n}: {v:04X} at {bases[0]:04X}, not what the library says")


# --------------------------------------------------------------------------
# The bundle (docs/libbin.md)

def chunks(img):
    """Bytes and fills: a run of FILL_MIN or more of one value is a fill."""
    out, i, raw = [], 0, bytearray()
    while i < len(img):
        j = i
        while j < len(img) and img[j] == img[i]:
            j += 1
        if j - i >= FILL_MIN:
            if raw:
                out.append((1, bytes(raw)))
                raw = bytearray()
            out.append((2, j - i, img[i]))
        else:
            raw += img[i:j]
        i = j
    if raw:
        out.append((1, bytes(raw)))
    return out


def encode_item(text, first_line, built, assumed):
    """One library's item (offsets from the item's start)."""
    segs, images = built["segs"], built["images"]
    reloc_at = {(k, p) for (k, p, *_ ) in built["relocs"]} | {(k, p + 1) for (k, p, kind, *_ ) in built["relocs"] if kind == 0}
    reloc_at |= {(k, p) for (k, p, *_ ) in built["exts"]} | {(k, p + 1) for (k, p, *_ ) in built["exts"]}
    HEAD = ITEM_HEAD
    body = bytearray()

    def at():
        return HEAD + len(body)

    text_off = at()
    body += text
    seg_table = bytearray()
    seg_chunks = []
    for k, ((align, _), img) in enumerate(zip(segs, images)):
        cs = chunks(img)
        pos = 0
        for c in cs:                         # a fill never holds a place to fill in
            n = len(c[1]) if c[0] == 1 else c[1]
            if c[0] == 2 and any((k, q) in reloc_at for q in range(pos, pos + n)):
                raise LibError("a fill over a relocation")
            pos += n
        seg_chunks.append(cs)
    chunk_offs = []
    for cs in seg_chunks:
        chunk_offs.append(at())
        for c in cs:
            if c[0] == 1:
                body += bytes((1,)) + struct.pack("<H", len(c[1])) + c[1]
            else:
                body += bytes((2,)) + struct.pack("<H", c[1]) + bytes((c[2],))
        body += b"\0"
    seg_off = at()
    for k, ((align, _), img) in enumerate(zip(segs, images)):
        body += bytes((align.bit_length() - 1,)) + struct.pack("<HH", len(img), chunk_offs[k])
    reloc_off = at()
    for (k, p, kind, j, kk) in built["relocs"]:
        body += bytes((k,)) + struct.pack("<H", p) + bytes((kind, j)) + struct.pack("<H", kk)
    ext_off = at()
    for (k, p, name, add) in built["exts"]:
        body += bytes((k,)) + struct.pack("<HH", p, add) + bytes((len(name),)) + name.encode("latin-1")
    # names: 128 buckets of chains, newest first
    entries = [(n, 1, 0, v) for n, v in built["values"].items()] + \
              [(n, 0, built["seg_of"][n], built["offsets"][n]) for n in built["offsets"]]
    entries.sort()
    bucket_off = at()
    body += bytes(2 * BUCKETS)
    heads = [0] * BUCKETS
    for name, kind, seg, value in entries:
        b = name_hash(name) & (BUCKETS - 1)
        here = at()
        body += struct.pack("<H", heads[b]) + bytes((kind, seg)) + struct.pack("<H", value & 0xFFFF)
        body += bytes((len(name),)) + name.encode("latin-1")
        heads[b] = here
    for b, h in enumerate(heads):
        body[bucket_off - HEAD + 2 * b:bucket_off - HEAD + 2 * b + 2] = struct.pack("<H", h)
    bloom = bytearray(BLOOM_BITS // 8)
    for name, *_ in entries:
        i = bloom_index(name)
        bloom[i >> 3] |= 1 << (i & 7)
    bloom_off = at()
    body += bloom
    assume_off = at()
    for name, v in sorted(assumed.items()):
        body += bytes((len(name),)) + name.encode("latin-1") + struct.pack("<H", v)
    last_off = 0
    if built["last"]:
        last_off = at()
        body += bytes((len(built["last"]),)) + built["last"].encode("latin-1")
    head = struct.pack("<HHHB", text_off, len(text), first_line, len(segs)) + struct.pack(
        "<HHHHHHHBH", seg_off, len(built["relocs"]), reloc_off, len(built["exts"]), ext_off,
        bucket_off, bloom_off, len(assumed), assume_off) + struct.pack("<H", last_off)
    head = head + bytes(HEAD - len(head))
    assert len(head) == HEAD, len(head)
    item = head + bytes(body)
    if len(item) > 0xFFFF:
        raise LibError("item over 64K")
    return item


def build_item(assembler, workdir, data, runtime_names):
    lines, blocks, consts, assumed = read_lib(data)
    built = build_unit(assembler, workdir, blocks, consts, runtime_names)
    check(built)
    text = item_text(lines, blocks)
    return encode_item(text, blocks[0][0], built, assumed), built


def bundle(items):
    """items: [(file name, .LIB bytes, item bytes, built)] -> the bundle."""
    seen = {}
    for name, _, _, built in items:
        for n in list(built["values"]) + list(built["offsets"]):
            if n in seen:
                raise LibError(f"{n}: in both {seen[n]} and {name}")
            seen[n] = name
    n = len(items)
    if not 1 <= n <= ITEMS_MAX:
        raise LibError(f"1 to {ITEMS_MAX} libraries")
    head = 9 + DIR_ENTRY * n
    directory, body, at = bytearray(), bytearray(), head
    for name, data, item, _ in items:
        fname = name.upper().encode("latin-1")
        if len(fname) > 12 or not re.match(rb"^[A-Z0-9_]{1,8}\.[A-Z0-9_]{1,3}$", fname):
            raise LibError(f"{name}: not an 8.3 name")
        directory += fname.ljust(12, b"\0") + struct.pack("<HHHHHH", len(data), crc16(data), at, len(item),
                                                          crc16(item), fletcher(data))
        body += item
        at += len(item)
    if at > 0xFFFF:
        raise LibError("bundle over 64K")
    return MAGIC + bytes((n,)) + struct.pack("<HH", at, crc16(bytes(directory))) + bytes(directory) + bytes(body)


def make(names, include_dir, assembler, runtime_names, workdir=None, sources=None):
    items = []
    with tempfile.TemporaryDirectory(prefix="libbin-") as tmp:
        for name in names:
            data = sources[name] if sources else (Path(include_dir) / name).read_bytes()
            if len(data) > 40192:
                raise LibError(f"{name}: bigger than the #INCLUDE pool")
            sub = Path(workdir or tmp) / Path(name).stem
            sub.mkdir(parents=True, exist_ok=True)
            try:
                item, built = build_item(assembler, sub, data, runtime_names)
            except LibError as e:
                raise LibError(f"{name}: {e}") from None
            items.append((name, data, item, built))
        return bundle(items), items


def make_cached(cache_dir, names, include_dir, assembler, runtime_names):
    """make(), kept in cache_dir under a hash of every input (about 30 s saved).
    -> (bundle, [(name, .LIB size, item size, unit size)])."""
    import hashlib
    import json
    import os
    digest = hashlib.sha256(Path(__file__).read_bytes())
    sources = {name: (Path(include_dir) / name).read_bytes() for name in names}   # (one read)
    for name in names:
        digest.update(name.encode() + b"\0" + sources[name])
    digest.update("\n".join(sorted(runtime_names)).encode())
    digest.update(str(assembler).encode())
    resolved = Path(assembler).resolve()             # (and its bytes: one replaced at
    digest.update(resolved.read_bytes())             #  the same path is another)
    for dll in sorted(resolved.parent.glob(resolved.stem + "*.dll")):
        digest.update(dll.name.encode() + dll.read_bytes())
    cache = Path(cache_dir) / f"libbin-{digest.hexdigest()[:16]}"
    try:
        info = json.loads(cache.with_suffix(".json").read_text())
        data = cache.with_suffix(".bin").read_bytes()
        if len(data) == info["bytes"]:
            return data, [tuple(x) for x in info["items"]]
    except Exception:
        pass
    data, items = make(names, include_dir, assembler, runtime_names, sources=sources)
    summary = [(name, len(lib), len(item), sum(map(len, built["images"]))) for name, lib, item, built in items]
    cache.parent.mkdir(parents=True, exist_ok=True)
    for old in cache.parent.glob("libbin-*"):      # (others' finished entries only: a build
        if re.fullmatch(r"libbin-[0-9a-f]{16}\.(bin|json)", old.name) and \
                not old.name.startswith(cache.name):    #  writing its own .part stays)
            old.unlink(missing_ok=True)
    for suffix, content in ((".bin", data), (".json", json.dumps({"bytes": len(data), "items": summary}).encode())):
        part = cache.with_name(f"{cache.name}{suffix}.{os.getpid()}.part")
        part.write_bytes(content)
        os.replace(part, cache.with_suffix(suffix))
    return data, summary


def main(argv=None):
    import libpack
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--assembler")
    ap.add_argument("--include", help="the .LIB folder (default: $SLANG_HOME/include)")
    ap.add_argument("--slb", required=True, help="the SLB whose names are runtime names")
    ap.add_argument("--output", required=True)
    ap.add_argument("names", nargs="+")
    args = ap.parse_args(argv)
    include = Path(args.include) if args.include else libpack.slang_home() / "include"
    runtime = {n.upper() for n in libpack.Slb(Path(args.slb).read_bytes()).names()}
    data, items = make(args.names, include, find_assembler(args.assembler), runtime)
    Path(args.output).write_bytes(data)
    for name, lib, item, built in items:
        print(f"{name}: {len(lib)} -> item {len(item)} (unit {sum(map(len, built['images']))} bytes, "
              f"{len(built['relocs'])} relocations, {len(built['exts'])} externals, "
              f"{len(built['offsets']) + len(built['values'])} names)")
    print(f"bundle: {len(data)} bytes")


if __name__ == "__main__":
    try:
        main()
    except LibError as e:
        sys.exit(f"libbin: {e}")
