#!/usr/bin/env python3
"""The #ASM instruction table (docs/asm.md): src/common/compiler/ASMTAB.inc.

One row per instruction form: mnemonic, operand patterns, prefix, opcode and
where each operand's code goes. The assembler (src/common/compiler/ASM.ASM) takes
the first row of the mnemonic whose patterns match the operands. The same
rows give the test (tests/test_asm.py) one sample of every form, which it
compares with AILZ80ASM (Z80) or with the documented encodings (Z80N).

Usage: python3 tools/asmtable.py  (rewrites src/common/compiler/ASMTAB.inc)
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Operand patterns (P_*): what an operand must be. The assembler's operand
# classes (A_C* in ASM.ASM) are matched against these.
PATTERNS = [
    "NONE", "R", "RM", "IND", "MHL", "A", "B", "D", "E", "RR", "RRAF", "HL", "HL0",
    "BC", "DE", "SP", "AF", "AFX", "MBC", "MDE", "MSP", "MC", "I", "RREG", "F",
    "N8", "N16", "NBE", "REL", "MEM16", "MEM8", "CC", "CC4", "BIT", "IM", "RST", "N0",
]
P = {name: i for i, name in enumerate(PATTERNS)}

# Where an operand's code goes in the opcode.
PLACE = {"": 0, "<<3": 1, "+0": 2, "<<4": 3}
PREFIX = {"": 0, "ED": 1, "CB": 2}

# (mnemonic, op1, op2, prefix, opcode, place1, place2, z80n)
ROWS = []


def row(mn, op1="NONE", op2="NONE", prefix="", opcode=0, place1="", place2="", z80n=False):
    ROWS.append((mn, op1, op2, prefix, opcode, place1, place2, z80n))


def simple(mn, opcode, prefix="", z80n=False):
    row(mn, prefix=prefix, opcode=opcode, z80n=z80n)


# --- loads -------------------------------------------------------------------
row("LD", "R", "RM", "", 0x40, "<<3", "+0")
row("LD", "IND", "R", "", 0x40, "<<3", "+0")
row("LD", "R", "N8", "", 0x06, "<<3")
row("LD", "IND", "N8", "", 0x36)
row("LD", "A", "MBC", "", 0x0A)
row("LD", "A", "MDE", "", 0x1A)
row("LD", "A", "MEM16", "", 0x3A)
row("LD", "MBC", "A", "", 0x02)
row("LD", "MDE", "A", "", 0x12)
row("LD", "MEM16", "A", "", 0x32)
row("LD", "A", "I", "ED", 0x57)
row("LD", "A", "RREG", "ED", 0x5F)
row("LD", "I", "A", "ED", 0x47)
row("LD", "RREG", "A", "ED", 0x4F)
row("LD", "HL", "MEM16", "", 0x2A)
row("LD", "RR", "MEM16", "ED", 0x4B, "<<4")
row("LD", "MEM16", "HL", "", 0x22)
row("LD", "MEM16", "RR", "ED", 0x43, "", "<<4")
row("LD", "SP", "HL", "", 0xF9)
row("LD", "RR", "N16", "", 0x01, "<<4")
row("PUSH", "RRAF", "NONE", "", 0xC5, "<<4")
row("POP", "RRAF", "NONE", "", 0xC1, "<<4")
row("EX", "DE", "HL0", "", 0xEB)
row("EX", "AF", "AFX", "", 0x08)
row("EX", "MSP", "HL", "", 0xE3)
simple("EXX", 0xD9)
for mn, op in (("LDI", 0xA0), ("LDIR", 0xB0), ("LDD", 0xA8), ("LDDR", 0xB8),
               ("CPI", 0xA1), ("CPIR", 0xB1), ("CPD", 0xA9), ("CPDR", 0xB9)):
    simple(mn, op, "ED")
# --- arithmetic --------------------------------------------------------------
for mn, base, imm in (("ADD", 0x80, 0xC6), ("ADC", 0x88, 0xCE), ("SBC", 0x98, 0xDE)):
    row(mn, "A", "RM", "", base, "", "+0")
    row(mn, "A", "N8", "", imm)
for mn, base, imm in (("SUB", 0x90, 0xD6), ("AND", 0xA0, 0xE6), ("XOR", 0xA8, 0xEE),
                      ("OR", 0xB0, 0xF6), ("CP", 0xB8, 0xFE)):
    row(mn, "RM", "NONE", "", base, "+0")
    row(mn, "N8", "NONE", "", imm)
    if mn == "SUB":                     # AILZ80ASM takes SUB A,r (not AND A,r)
        row(mn, "A", "RM", "", base, "", "+0")
        row(mn, "A", "N8", "", imm)
row("INC", "RM", "NONE", "", 0x04, "<<3")
row("DEC", "RM", "NONE", "", 0x05, "<<3")
row("INC", "RR", "NONE", "", 0x03, "<<4")
row("DEC", "RR", "NONE", "", 0x0B, "<<4")
row("ADD", "HL", "RR", "", 0x09, "", "<<4")
row("ADC", "HL0", "RR", "ED", 0x4A, "", "<<4")
row("SBC", "HL0", "RR", "ED", 0x42, "", "<<4")
for mn, op in (("DAA", 0x27), ("CPL", 0x2F), ("CCF", 0x3F), ("SCF", 0x37), ("NOP", 0x00),
               ("HALT", 0x76), ("DI", 0xF3), ("EI", 0xFB), ("RLCA", 0x07), ("RLA", 0x17),
               ("RRCA", 0x0F), ("RRA", 0x1F), ("RET", 0xC9)):
    simple(mn, op)
for mn, op in (("NEG", 0x44), ("RLD", 0x6F), ("RRD", 0x67), ("RETI", 0x4D), ("RETN", 0x45),
               ("INI", 0xA2), ("INIR", 0xB2), ("IND", 0xAA), ("INDR", 0xBA),
               ("OUTI", 0xA3), ("OTIR", 0xB3), ("OUTD", 0xAB), ("OTDR", 0xBB)):
    simple(mn, op, "ED")
row("IM", "IM", "NONE", "ED", 0x46, "<<3")
# --- rotate, shift, bits -------------------------------------------------------
for mn, base in (("RLC", 0x00), ("RRC", 0x08), ("RL", 0x10), ("RR", 0x18),
                 ("SLA", 0x20), ("SRA", 0x28), ("SLL", 0x30), ("SRL", 0x38)):
    row(mn, "RM", "NONE", "CB", base, "+0")
for mn, base in (("BIT", 0x40), ("RES", 0x80), ("SET", 0xC0)):
    row(mn, "BIT", "RM", "CB", base, "<<3", "+0")
# --- jumps, calls ----------------------------------------------------------------
row("JP", "MHL", "NONE", "", 0xE9)
row("JP", "CC", "N16", "", 0xC2, "<<3")
row("JP", "N16", "NONE", "", 0xC3)
row("JR", "CC4", "REL", "", 0x20, "<<3")
row("JR", "REL", "NONE", "", 0x18)
row("DJNZ", "REL", "NONE", "", 0x10)
row("CALL", "CC", "N16", "", 0xC4, "<<3")
row("CALL", "N16", "NONE", "", 0xCD)
row("RET", "CC", "NONE", "", 0xC0, "<<3")
row("RST", "RST", "NONE", "", 0xC7, "<<3")
# --- input, output -------------------------------------------------------------
row("IN", "A", "MEM8", "", 0xDB)
row("IN", "R", "MC", "ED", 0x40, "<<3")
row("IN", "F", "MC", "ED", 0x70)
row("IN", "MC", "NONE", "ED", 0x70)
row("OUT", "MEM8", "A", "", 0xD3)
row("OUT", "MC", "R", "ED", 0x41, "", "<<3")
row("OUT", "MC", "N0", "ED", 0x71)
# --- Z80N (ZX Spectrum Next) ------------------------------------------------------
for mn, op in (("SWAPNIB", 0x23), ("OUTINB", 0x90), ("PIXELDN", 0x93), ("PIXELAD", 0x94),
               ("SETAE", 0x95), ("LDIX", 0xA4), ("LDWS", 0xA5), ("LDDX", 0xAC),
               ("LDIRX", 0xB4), ("LDPIRX", 0xB7), ("LDDRX", 0xBC)):
    simple(mn, op, "ED", z80n=True)
row("MIRROR", "A", "NONE", "ED", 0x24, z80n=True)
row("TEST", "N8", "NONE", "ED", 0x27, z80n=True)
for mn, op in (("BSLA", 0x28), ("BSRA", 0x29), ("BSRL", 0x2A), ("BSRF", 0x2B), ("BRLC", 0x2C)):
    row(mn, "DE", "B", "ED", op, z80n=True)
row("MUL", "D", "E", "ED", 0x30, z80n=True)
row("ADD", "HL0", "A", "ED", 0x31, z80n=True)
row("ADD", "DE", "A", "ED", 0x32, z80n=True)
row("ADD", "BC", "A", "ED", 0x33, z80n=True)
row("ADD", "HL0", "N16", "ED", 0x34, z80n=True)
row("ADD", "DE", "N16", "ED", 0x35, z80n=True)
row("ADD", "BC", "N16", "ED", 0x36, z80n=True)
row("PUSH", "NBE", "NONE", "ED", 0x8A, z80n=True)
row("NEXTREG", "N8", "N8", "ED", 0x91, z80n=True)
row("NEXTREG", "N8", "A", "ED", 0x92, z80n=True)
row("JP", "MC", "NONE", "ED", 0x98, z80n=True)


def mnemonics():
    """Mnemonics in first-seen order, each with its rows in order."""
    out = {}
    for r in ROWS:
        out.setdefault(r[0], []).append(r)
    return out


def write_inc(path=ROOT / "src/common/compiler/ASMTAB.inc"):
    lines = ["; Generated by tools/asmtable.py: the #ASM instruction table. Do not edit.",
             "; Per mnemonic: length, name, rows; per row: pattern 1, pattern 2,",
             "; flags (bits 0-1 prefix 1=ED 2=CB, 2-3 where operand 1's code goes,",
             "; 4-5 where operand 2's: 1 <<3, 2 +0, 3 <<4, 6 Z80N), opcode. 0 ends.", ""]
    for i, name in enumerate(PATTERNS):
        lines.append(f"AP_{name:<6} EQU {i}")
    lines += ["", "A_MNEMONICS:"]
    for mn, rows in mnemonics().items():
        lines.append(f' DB {len(mn)},"{mn}",{len(rows)}')
        for _, op1, op2, prefix, opcode, place1, place2, z80n in rows:
            flags = PREFIX[prefix] | PLACE[place1] << 2 | PLACE[place2] << 4 | z80n << 6
            lines.append(f" DB AP_{op1},AP_{op2},{flags:03X}H,{opcode:03X}H")
    lines += [" DB 0", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


# Sample operands for each pattern (for the tests): (text, encodes as).
SAMPLES = {
    "R": ["B", "C", "D", "E", "H", "L", "A"],
    "RM": ["B", "C", "D", "E", "H", "L", "(HL)", "A", "(IX+5)", "(IY-3)"],
    "IND": ["(HL)", "(IX+127)", "(IY-128)"],
    "MHL": ["(HL)", "(IX)", "(IY)"],
    "A": ["A"], "B": ["B"], "D": ["D"], "E": ["E"],
    "RR": ["BC", "DE", "HL", "SP", "IX", "IY"],
    "RRAF": ["BC", "DE", "HL", "AF", "IX", "IY"],
    "HL": ["HL", "IX", "IY"], "HL0": ["HL"], "BC": ["BC"], "DE": ["DE"], "SP": ["SP"],
    "AF": ["AF"], "AFX": ["AF'"], "MBC": ["(BC)"], "MDE": ["(DE)"], "MSP": ["(SP)"],
    "MC": ["(C)"], "I": ["I"], "RREG": ["R"], "F": ["F"],
    "N8": ["12H", "0FFH"], "N16": ["1234H"], "NBE": ["1234H"], "REL": ["$+2", "$-126", "$+129"],
    "MEM16": ["(1234H)"], "MEM8": ["(0FEH)"],
    "CC": ["NZ", "Z", "NC", "C", "PO", "PE", "P", "M"], "CC4": ["NZ", "Z", "NC", "C"],
    "BIT": ["0", "7"], "IM": ["0", "1", "2"], "RST": ["0", "8", "38H"], "N0": ["0"],
}


# Valid forms AILZ80ASM 1.0.31 refuses: the test checks them by their bytes.
NOT_AILZ80ASM = {"ADD IX,IX": "DD29", "ADD IY,IY": "FD29"}


def samples(z80n=False):
    """One line per operand combination of every row (Z80 rows, or Z80N rows)."""
    seen = set()
    for mn, op1, op2, *_rest in ROWS:
        if _rest[-1] != z80n:
            continue
        for a in SAMPLES.get(op1, [""]):
            for b in SAMPLES.get(op2, [""]):
                # IX/IY with HL in the other operand is not an instruction
                ix = any(x in a + b for x in ("IX", "IY"))
                if ix and (a in ("HL", "(HL)") or b in ("HL", "(HL)")):
                    continue
                if ix and ("IX" in a and "IY" in b or "IY" in a and "IX" in b):
                    continue
                text = f"{mn} {a}" + (f",{b}" if b else "") if a else mn
                if text in NOT_AILZ80ASM:
                    continue
                if text not in seen:
                    seen.add(text)
                    yield text


if __name__ == "__main__":
    write_inc()
    print(f"{len(ROWS)} rows, {len(mnemonics())} mnemonics")
