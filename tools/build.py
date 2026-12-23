#!/usr/bin/env python3
"""Build SLANGIDE.NEX with AILZ80ASM 1.0.31. Standard library only.

Usage: python3 tools/build.py [--host zxn|x1] [--assembler PATH] [--output DIR] [--runtime DIR]
           [--include DIR]
The x1 host (docs/x1.md) makes SLANGIDE.COM and SLANGIDE.DAT in build/x1.
The assembler is taken from --assembler, then $AILZ80ASM, then PATH. The
SLANG runtime fragments (for SLANGZXN.SLB) from --runtime, $SLANG_RUNTIME or
$SLANG_HOME/runtime (a SLANG-compiler checkout); with none of them it stops.
"""

import argparse
import hashlib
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
import targets  # noqa: E402

COMPONENTS = (
    # name, source, origin (a number, or a name in layout.inc), image size, code-end symbol
    ("RESERVED", "src/zxn/kernel/RESERVED.ASM", 0xFD00, 0x100, "RT_CODE_END"),
    ("GATE", "src/zxn/boot/GATE.ASM", 0x8000, 0x4000, "GATE_CODE_END"),
    ("KERNEL", "src/zxn/kernel/KERNEL.ASM", 0x6000, 0x2000, "K_VARS_END"),
    ("DEMO", "src/zxn/demo/DEMO.ASM", "COMP_BASE", 0x2000, "DEMO_END"),
    ("COMPILER", "src/common/compiler/COMP.ASM", "COMP_BASE", 0xA000, "C_CODE_END"),
    ("EDITOR", "src/common/editor/EDITOR.ASM", "COMP_BASE", 0x4000, "E_CODE_END"),
)


X1_COMPONENTS = (
    # name, source, origin, image size (the most the part may use), code-end symbol
    ("KERNEL", "src/x1/kernel/KERNEL.ASM", "K_BASE", "K_CODE_MAX", "K_END"),
    ("DEMO", "src/x1/demo/DEMO.ASM", "COMP_BASE", 0x2000, "DEMO_END"),
    ("EDITOR", "src/common/editor/EDITOR.ASM", "COMP_BASE", 0x3000, "E_CODE_END"),
)
DAT_MAGIC = b"SLD1"             # (SLD0 before the compiler's stack moved: a COM and DAT of the two refuse each other)
DAT_ENTRIES_MAX = 32


def crc16(data, crc=0xFFFF):
    """CRC-16/CCITT (poly 1021H, MSB first), as the kernels compute it."""
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def version():
    """The version string of src/version.inc (DB "n.n.n")."""
    m = re.search(r'DB\s+"([^"]+)"', (ROOT / "src/version.inc").read_text(encoding="utf-8"))
    return m.group(1)


def make_dat(items, version_text):
    """SLANGIDE.DAT (docs/x1.md): a 32-byte header ("SLD1", the version in 8
    bytes, the number of entries, the table's CRC16), 16-byte entries (page,
    offset in the page, length, place in the file (3 bytes), CRC16 of the
    contents), then the contents. items: (page, offset, data); each within
    its page."""
    if not 1 <= len(items) <= DAT_ENTRIES_MAX:
        raise ValueError("SLANGIDE.DAT: 1 to 32 entries")
    table, body = bytearray(), bytearray()
    at = 32 + 16 * len(items)
    for page, offset, data in items:
        if not data or offset + len(data) > 0x2000:
            raise ValueError(f"SLANGIDE.DAT: page {page}: not within one page")
        table += struct.pack("<BHH", page, offset, len(data)) + (at + len(body)).to_bytes(3, "little") + \
            struct.pack("<H", crc16(data)) + bytes(6)
        body += data
    v = version_text.encode()[:8].ljust(8, b"\0")
    header = DAT_MAGIC + v + bytes((len(items),)) + struct.pack("<H", crc16(table))
    return header.ljust(32, b"\0") + table + body


def layout(host="zxn"):
    """EQU values from src/<host>/layout.inc: numbers (decimal or nnnnH), names and +/-."""
    values = {}

    def term(text):
        if text in values:
            return values[text]
        if text.upper().endswith("H"):
            return int(text[:-1], 16)
        return int(text)

    for line in (ROOT / "src" / host / "layout.inc").read_text(encoding="utf-8").splitlines():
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


def assemble(assembler, source, output, includes=(), host="zxn"):
    """Assemble one source; generated binaries in `output` can be INCLUDEd."""
    stem = output / Path(source).stem
    command = [assembler, "-i", str(ROOT / source), "-bin", str(stem) + ".bin",
               "-sym", str(stem) + ".sym", "-lst", str(stem) + ".lst", "-f", "-gap", "0",
               "-ips", str(output), *map(str, includes), str(ROOT / "src" / host), str(ROOT / "src")]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode or not re.search(r"^0 error\(s\)", result.stdout, re.M):
        raise RuntimeError(f"assembly failed: {source}\n{result.stdout}{result.stderr}")
    return Path(str(stem) + ".bin").read_bytes(), symbols(Path(str(stem) + ".sym"))


def check_windows(lay):
    """The windows are on 8K boundaries (the components make addresses with OR
    WIN_HI); TWIN6 only where the host has it."""
    for key in ("WIN_BASE", "OVL_BASE", "CDATA_BASE", "TWIN6_BASE"):
        if key in lay and lay[key] & 0x1FFF:
            raise ValueError(f"layout.inc {key}={lay[key]:04X} is not on an 8K boundary")
    if lay["WIN_HI"] != lay["WIN_BASE"] >> 8 or ("TWIN6_BASE" in lay and lay["TWIN6_HI"] != lay["TWIN6_BASE"] >> 8):
        raise ValueError("layout.inc: WIN_HI / TWIN6_HI do not match their bases")
    if lay["PG_INC"] + lay["PG_INCN"] - 1 != lay["PG_FILER"]:            # (the filer's page is
        raise ValueError("layout.inc: PG_FILER is not the #INCLUDE pool's last page")   #  the pool's last)


def kapi_entries(host):
    """Kernel entries: name -> offset from K_BASE (src/kapi.inc and the host's
    host/kapi_host.inc)."""
    entries = {}
    for path in (ROOT / "src/kapi.inc", ROOT / "src" / host / "host/kapi_host.inc"):
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"(K_\w+)\s+EQU\s+K_BASE\+0*([0-9A-F]+)H", line.split(";")[0].strip())
            if m:
                entries[m.group(1)] = int(m.group(2), 16)
    return entries


def check_jump_table(image, sym, entries, unsupported="K_UNSUPPORTED"):
    """Every entry is a JP at its offset to the routine of that name (or, not
    made yet / another host's, to K_UNSUPPORTED); the code starts after it."""
    for name, offset in entries.items():
        if image[offset] != 0xC3:
            raise ValueError(f"kernel: no JP at {name} (+{offset:03X}H)")
        target = image[offset + 1] | image[offset + 2] << 8
        if target != sym.get(name, sym[unsupported]):
            raise ValueError(f"kernel: {name} (+{offset:03X}H) jumps to {target:04X}H")
    if sym["K_TABLE_END"] - sym["K_BASE"] < max(entries.values()) + 3:
        raise ValueError("kernel: the code starts inside the jump table")


X1_VARIANTS_MAX = 32      # CX1's X_VMAX: the x1's stand-alone link's pairs
SLB_PIECES_MAX = 512       # the compiler's link: CD_PLACE, CD_USED (CVARS.inc SLB_PIECES)
SLB_WORKS_MAX = 128        #  and CD_WORKS (SLB_WORKS)


def check_slb_limits(slb, name):
    """The SLB within what the compiler's link can hold (it refuses others too)."""
    pieces, works = struct.unpack_from("<H", slb, 4)[0], struct.unpack_from("<H", slb, 10)[0]
    if not 0 < pieces <= SLB_PIECES_MAX or works > SLB_WORKS_MAX:
        raise ValueError(f"{name}: {pieces} pieces and {works} @works; the link holds "
                         f"{SLB_PIECES_MAX} and {SLB_WORKS_MAX}")


def check_x1_gate(image, kernel, lay):
    """The reserved area (src/x1/kernel/RUNGATE.ASM at RT_BASE): the runtime's
    names where lib/x1_ide.asm has them, the gate below its stack, the loader
    (RUNLOAD.ASM) between the stack guard and RT_BASE, the gate's working
    stack (GATE_STACK, in the program's) with room above the guard, the way
    back at K_RETURN_JP."""
    names = {"G_BDOS": "RT_BDOS", "G_RET": "RT_RETURN", "G_CRIT": "RT_CRIT", "G_PEND": "RT_PEND",
             "G_HOOK": "RT_CLOSEHOOK", "G_FILES": "RT_FILES"}
    for label, name in names.items():
        if kernel[label] != lay[name]:
            raise ValueError(f"kernel: {label} is at {kernel[label]:04X}H, not {name}")
    if kernel["G_END"] > lay["RT_STACK"]:
        raise ValueError(f"kernel: the gate ends at {kernel['G_END']:04X}H, over its stack")
    if not lay["USER_LIMIT"] + lay["GUARD_SIZE"] <= lay["LOAD_AT"] <= kernel["G_LOAD_END"] <= lay["RT_BASE"]:
        raise ValueError("kernel: the loader is not between the stack guard and RT_BASE")
    if lay["GATE_STACK"] - (lay["USER_LIMIT"] + lay["GUARD_SIZE"]) < 0x80:
        raise ValueError("kernel: the gate's stack (GATE_STACK) has less than 128 bytes above the guard")
    at = lay["K_RETURN_JP"] - lay["K_BASE"]
    if image[at] != 0xC3 or image[at + 1] | image[at + 2] << 8 != kernel["K_RETURN"]:
        raise ValueError("kernel: K_RETURN_JP is not JP K_RETURN")
    check_x1_hdd(image, kernel, lay)
    at = kernel["EM_PAGES"] - lay["K_BASE"]                  # the storage's pages: each once
    pages = image[at:at + kernel["EM_NPAGES"]]
    if len(set(pages)) != len(pages) or max(pages) >= lay["PG_MAX"]:
        raise ValueError("kernel: EM_PAGES has a page twice, or one past PG_MAX")


def check_x1_hdd(image, kernel, lay):
    """The hard disk's storage (src/x1/kernel/HDDRV.ASM at HD_BASE):
    all of it (code, FCB, table, fields) below HD_LIMIT; the heads it is put
    on (a JP: EM_READ, EM_WRITE, EM_FILL, SW_DONE, F_SWAPNAME, the gate's G_MOVE) whole
    3-byte instructions; HD_GMOVE tells G_MOVE's loops by IY's high byte: the
    kernel's K_MOVEOUT below 4000H, the loader's L_MOVEIN in LOAD_AT's 256,
    the gate's G_MOVEIN in neither. The SWP form's start (KSTART.ASM
    SW_SETUP_READY) puts RET on SW_DONE and LD A,1 / NOP on F_SWAPNAME: both
    start with LD A,(SW_OWN), F_SWAPNAME's then OR A / RET Z."""
    if not (lay["HD_BASE"] == lay["RT_END"] and kernel["HD_END"] <= lay["HD_LIMIT"]):
        raise ValueError(f"kernel: HDDRV.ASM is {kernel['HD_END'] - lay['HD_BASE']} bytes, "
                         f"more than {lay['HD_LIMIT'] - lay['HD_BASE']} (HD_BASE-HD_LIMIT)")
    heads = {"EM_READ": 0xCD, "EM_WRITE": 0xCD, "EM_FILL": 0xCD, "SW_DONE": 0x3A, "F_SWAPNAME": 0x3A}
    for label, opcode in heads.items():
        if image[kernel[label] - lay["K_BASE"]] != opcode:
            raise ValueError(f"kernel: {label} does not start with a 3-byte instruction (HDDRV.ASM's JP)")
    own = bytes((0x3A, kernel["SW_OWN"] & 255, kernel["SW_OWN"] >> 8))    # LD A,(SW_OWN)
    at = kernel["F_SWAPNAME"] - lay["K_BASE"]
    if image[kernel["SW_DONE"] - lay["K_BASE"]:][:3] != own or image[at:at + 5] != own + bytes((0xB7, 0xC8)):
        raise ValueError("kernel: SW_DONE does not start with LD A,(SW_OWN), or F_SWAPNAME with LD A,(SW_OWN) / "
                         "OR A / RET Z (the SWP form's start puts RET, LD A,1 / NOP there)")
    at = kernel["K_GATE"] + kernel["G_MOVE"] - lay["RT_BASE"] - lay["K_BASE"]
    if image[at:at + 3] != bytes((0x7A, 0xB3, 0xC8)):           # LD A,D / OR E / RET Z
        raise ValueError("kernel: G_MOVE does not start with LD A,D / OR E / RET Z (HDDRV.ASM's JP)")
    load = lay["LOAD_AT"] >> 8
    if not (kernel["K_MOVEOUT"] < 0x4000 and kernel["L_MOVEIN"] >> 8 == load
            and kernel["G_MOVEIN"] >= 0x4000 and kernel["G_MOVEIN"] >> 8 != load):
        raise ValueError("kernel: HD_GMOVE cannot tell G_MOVE's loops by IY's high byte")


def build_x1_compiler(assembler, output, lay, runtime, host="x1"):
    """The compiler for x1: its five 8K pages (COMP0 resident, COMP1-4 the
    overlays) and CX1 (C000H), as one assembly; SLANGX1.SLB in PG_SLBN pages.
    host: x1, or x1cli (the command-line compiler: the same layout, its own
    host files)."""
    import libpack  # libpack imports this module
    targets.write(output, "x1")         # targets.inc, INCLUDEd by the compiler
    for row in targets.rows():          # the area checks see the stack [RT_BASE-1K, RT_BASE)
        if row["host"] == "x1" and "org" in row and \
                (int(row["limit"], 16), int(row["stacktop"], 16)) != (lay["RT_BASE"],) * 2:
            raise ValueError(f"targets.json: {row['name']}: an x1 target's limit and stack top are RT_BASE")
    slb = libpack.write_slb(libpack.pack_cached(ROOT / "build/cache", runtime,
                                                assembler=assembler, env="x1"))
    check_slb_limits(slb, "SLANGX1.SLB")
    packed = libpack.Slb(slb)
    if len(packed.variants) > X1_VARIANTS_MAX:
        raise ValueError(f"SLANGX1.SLB: more than {X1_VARIANTS_MAX} variant triples (CX1 X_VMAX)")
    if any(bit != 4 for _, _, bit in packed.variants):
        raise ValueError("SLANGX1.SLB: a variant triple that is not the stand-alone one (bit 4)")
    if len(slb) > lay["PG_SLBN"] * 0x2000:
        raise ValueError(f"SLANGX1.SLB is {len(slb)} bytes, more than {lay['PG_SLBN']} pages")
    (output / "slbinfo.inc").write_text(            # (CX1 checks the SLB's header by them)
        "; SLANGX1.SLB as the build made it (tools/build.py): its stand-alone triples\n"
        f"X_SLBVTAB EQU {packed.variants_at}\nX_SLBVN EQU {len(packed.variants)}\n")
    data, sym = assemble(assembler, "src/common/compiler/COMP.ASM", output, host=host)
    code, overlay, cdata = lay["COMP_BASE"], lay["OVL_BASE"], lay["CDATA_BASE"]
    cx1_used = sym["X_CODE_END"] - 0xC000
    checks = {
        "compiler magic": data[3:7] == b"SLC0",
        "compiler resident part fits": sym["C_RES_END"] <= overlay,
        "compiler front end fits": sym["C_FRONT_END"] <= cdata,
        "compiler back end fits": sym["C_BACK_END"] <= cdata,
        "compiler assembler fits": sym["C_ASM_END"] <= cdata,
        "compiler FLOAT part fits": sym["C_FLOAT_END"] <= cdata,
        "CX1 below its copies": 0 < cx1_used and sym["X_CODE_END"] <= sym["X_OUTBUF"],
        "CX1 copies below RT_BASE": sym["X_END"] <= lay["RT_BASE"],
        "CX1 end mark": data[0xA000 + cx1_used - 4:0xA000 + cx1_used] == b"SLX1",
        # the compiler's stack in the screen copy's rows below C_ROWS, its
        # symbols up to CD_NEXOUT / CD_NEXNAME (40) at the data page's end
        "compiler stack below the copy's rows in use":
            sym["CD_STACK_LOW"] >= lay["SCR_SHADOW"] + lay["C_ROWS"] * lay["SCR_COLS"] * 2,
        "compiler stack below the kernel's":
            sym["CD_STACK_TOP"] <= lay["K_STACK_TOP"] - 0x100
            and sym["CD_STACK_TOP"] <= lay["SCR_SHADOW"] + lay["SCR_ROWS"] * lay["SCR_COLS"] * 2,
        "compiler stack deeper than its margin":
            sym["CD_STACK_LOW"] + sym["STACK_MARGIN"] < sym["CD_STACK_TOP"],
        "compiler symbols in its data page":
            cdata + 0xA00 < sym["CD_SYMEND"] and sym["CD_NEXNAME"] + 40 <= cdata + 0x2000,
    }
    for label, ok in checks.items():
        if not ok:
            raise ValueError(f"layout check failed: {label}")
    pages = [(data + bytes(0xA000))[i * 0x2000:(i + 1) * 0x2000] for i in range(5)]
    pages = [page.rstrip(b"\0") or page[:1] for page in pages]   # (the rest: 0 in the DAT's copy)
    cx1 = data[0xA000:0xA000 + cx1_used]
    (output / "SLANGX1.SLB").write_bytes(slb)
    report = {"origin": code, "used": len(data), "parts": {
        "resident": sym["C_RES_END"] - code, "front": sym["C_FRONT_END"] - overlay,
        "back": sym["C_BACK_END"] - overlay, "asm": sym["C_ASM_END"] - overlay,
        "float": sym["C_FLOAT_END"] - overlay, "cx1": cx1_used}}
    return pages, cx1, slb, sym, report


def check_x1_startpart():
    """The labels of the kernel's start-up part (KSTART.ASM, at
    KS_BASE: the components' place once the IDE has started) are used by no
    other kernel source, but for the COM's entry (KERNEL.ASM K_COLD: JP KS_COLD)."""
    kdir = ROOT / "src/x1/kernel"
    start = (kdir / "KSTART.ASM").read_text(encoding="utf-8")
    labels = set(re.findall(r"^([A-Z][A-Z0-9_]*):", start, re.M))
    pattern = re.compile(r"\b(" + "|".join(sorted(labels, key=len, reverse=True)) + r")\b")
    for path in sorted(kdir.glob("*.ASM")):
        if path.name == "KSTART.ASM":
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split(";")[0]
            if re.match(r"\s*[A-Z][A-Z0-9_]*:", code) and not code.startswith(" "):
                code = code.split(":", 1)[1]
            for m in pattern.finditer(code):
                if not (path.name == "KERNEL.ASM" and m.group(1) == "KS_COLD" and "JP KS_COLD" in code):
                    raise ValueError(f"{path.name}:{number}: {m.group(1)} is in the start-up part (KSTART.ASM)")


X1_LIBRARIES = ("TILELIB.LIB", "SPRLIB.LIB", "CHIPLIB.LIB", "UILIB.LIB")   # built libraries
# the .LIB files that go with the X1 IDE (the release: x1_shipped): the built ones and the
# others from the same include/ (TILESPR reads TILELIB and SPRLIB; GRAPH and
# GRAPHF call MAGIC, SOROBAN calls SOROBAN: both in SLANGX1.SLB)
X1_SHIPPED = X1_LIBRARIES + ("TILESPR.LIB", "SOROBAN.LIB", "GRAPH.LIB", "GRAPHF.LIB")


def x1_include(runtime, include=None):
    """SLANG's include/ for the built libraries: --include, else
    $SLANG_INCLUDE, else beside the runtime tree used (--runtime,
    $SLANG_RUNTIME or $SLANG_HOME/runtime) when it has them, else
    $SLANG_HOME/include. Every one of X1_LIBRARIES is checked there before
    anything is written; the rest of X1_SHIPPED is
    then read from the same folder by x1_shipped (a missing one raises)."""
    import libpack  # libpack imports this module
    tried = []
    given = include or os.environ.get("SLANG_INCLUDE")

    def candidates():                   # ($SLANG_HOME only when the others have not them:
        if given:                       #  a stale one does not stop a good runtime)
            yield Path(given)
            return
        yield Path(runtime).resolve().parent / "include"
        if os.environ.get("SLANG_HOME"):
            yield libpack.slang_home() / "include"
    for path in candidates():
        path = path.resolve()
        tried.append(str(path))
        if all((path / name).is_file() for name in X1_LIBRARIES):
            return path
    raise SystemExit(f"the built libraries ({', '.join(X1_LIBRARIES)}) are not in {' nor '.join(tried)}"
                     " (--include, $SLANG_INCLUDE)")


def build_x1_libraries(assembler, slb, lay, include):
    """The built libraries (tools/libbin.py, docs/libbin.md) from SLANG's
    include/, for PG_LIBB: the runtime names are SLANGX1.SLB's."""
    import libbin
    import libpack  # libpack imports this module
    runtime_names = {n.upper() for n in libpack.Slb(slb).names()}
    data, items = libbin.make_cached(ROOT / "build/cache", X1_LIBRARIES, include,
                                     find_assembler(assembler), runtime_names)
    if len(data) > lay["PG_LIBBN"] * 0x2000:
        raise ValueError(f"built libraries: {len(data)} bytes, more than PG_LIBBN pages")
    return data, items


def x1_shipped(libb, include, names=X1_SHIPPED):
    """names (X1_SHIPPED) read from include/ -> {name: bytes}, for the release
    to put beside the IDE; a missing one raises. A built one must be the very .LIB in the bundle's catalog
    (its size, CRC and second check: docs/libbin.md), else the IDE would
    compile it from source; any difference raises. build_x1 calls it with
    X1_LIBRARIES (the ones it builds) before it writes the COM, DAT
    and hashes (the compiler's SLANGX1.SLB and COMP.sym come before); the release calls it with x1_dat_libraries of the
    DAT it packs, so the .LIB files it takes are the ones that DAT was built
    from. Nothing is written."""
    import libbin
    n = libb[4] if len(libb) >= 9 else 0
    directory = libb[9:9 + 24 * n]
    if len(libb) < 9 or libb[:4] != libbin.MAGIC or len(directory) != 24 * n \
            or struct.unpack_from("<HH", libb, 5) != (len(libb), crc16(directory)):
        raise ValueError("built libraries: the bundle not in the right form")
    catalog = {}
    for k in range(n):
        entry = directory[24 * k:24 * (k + 1)]
        size, crc, at, length, item_crc, check = struct.unpack_from("<HHHHHH", entry, 12)
        item = libb[at:at + length] if at >= 9 + 24 * n else b""
        name = entry[:12].rstrip(b"\0").decode("ascii")
        if len(item) != length or crc16(item) != item_crc or length < libbin.ITEM_HEAD or name in catalog:
            raise ValueError(f"built libraries: item {k} out of the bundle, short, not its CRC, or twice")
        catalog[name] = (size, crc, check)
    if set(catalog) != set(X1_LIBRARIES):
        raise ValueError(f"built libraries: the catalog has {sorted(catalog)}")
    shipped = {}
    for name in names:
        data = (include / name).read_bytes()
        if name in catalog and catalog[name] != (len(data), crc16(data), libbin.fletcher(data)):
            raise ValueError(f"{include / name} is not the one the built libraries were made from")
        shipped[name] = data
    return shipped


def x1_dat_libraries(dat):
    """The built libraries' bundle in a built SLANGIDE.DAT (its PG_LIBB
    pages, in order), for x1_shipped when the release takes the .LIB files.
    The DAT is one build_x1 made (make_dat from the layout; tests/x1 starts
    the IDE on it): the checks here catch damage and a DAT that is not one
    (the form, lengths, CRCs, places), not a second copy of the IDE's loader
    (which pages it takes is the layout's and the kernel's)."""
    lay = layout("x1")
    pages = range(lay["PG_LIBB"], lay["PG_LIBB"] + lay["PG_LIBBN"])
    n = dat[12] if len(dat) >= 32 else 0
    table = dat[32:32 + 16 * n]
    if dat[:4] != DAT_MAGIC or dat[4:12] != version().encode()[:8].ljust(8, b"\0") \
            or not 1 <= n <= DAT_ENTRIES_MAX or len(table) != 16 * n \
            or struct.unpack_from("<H", dat, 13)[0] != crc16(table):
        raise ValueError("SLANGIDE.DAT: not in the right form")
    parts, spans = {}, []
    for k in range(n):
        e = table[16 * k:16 * k + 16]
        offset, length, place = e[1] | e[2] << 8, e[3] | e[4] << 8, e[5] | e[6] << 8 | e[7] << 16
        data = dat[place:place + length]
        if len(data) != length or struct.unpack_from("<H", e, 8)[0] != crc16(data):
            raise ValueError(f"SLANGIDE.DAT: entry {k} cut short or not its CRC")
        if not 0 < length <= 0x2000 - offset:
            raise ValueError(f"SLANGIDE.DAT: entry {k} not within its page")
        spans.append((e[0], offset, offset + length))
        if e[0] in pages:
            if offset:
                raise ValueError("SLANGIDE.DAT: a built libraries' page not from offset 0")
            parts[e[0]] = data
    spans.sort()
    if any(a[0] == b[0] and b[1] < a[2] for a, b in zip(spans, spans[1:])):    # (the IDE's loader refuses it)
        raise ValueError("SLANGIDE.DAT: two entries on the same place")
    found = sorted(parts)
    if not found or found != list(pages[:len(found)]):
        raise ValueError("SLANGIDE.DAT: no built libraries, or their pages not in a row")
    if any(len(parts[page]) != 0x2000 for page in found[:-1]):     # (the compiler maps them 8K apart)
        raise ValueError("SLANGIDE.DAT: a built libraries' page short before the last")
    return b"".join(parts[page] for page in found)


# The x1 runtime's FOPEN puts FCB+12 and +14-15 (the folder an open searches)
# to 0, first in SLANG-compiler 768821d (docs/development.md): before it, a
# file number opened again after FREAD searched the drive's root folder.
X1_FOPEN_CLEARS = ["LD HL,(LSXFCB)", "LD BC,12", "ADD HL,BC", "LD (HL),0", "INC HL", "INC HL",
                   "LD (HL),0", "INC HL", "LD (HL),0"]
# It reads LSX-Dodgers' work area (the key held, the cursor, WIDTH's CRTC
# table, the CTC) from LSXWORK, which its SLANGINIT takes once from the warm
# boot address at 0001H, and INKEY(0)'s first call (GETKY_DOINIT) keeps the
# read of the key held (LSXWORK+92H) on any LSX-Dodgers, whatever its
# version: first in SLANG-compiler 7ca81a4. Before it, the read was kept for
# the versions it knew (1.62c and 1.63) and a key held came once on 1.64.
# The IDE's SLANGINIT puts LSXWORK itself (0001H is its gate while a program
# runs: lib/x1_ide.asm), so no other piece the IDE takes may read 0001H.
X1_GETKY_ANY = ["LD A,(LSXWORK+1)", "LD (GETKY_PATCH+2),A"]
X1_READS_0001 = re.compile(r"LD (?:A|BC|DE|HL|IX|IY|SP),\((?:\$0*1|0*1H)\)")


def check_x1_runtime(runtime):
    """FOPEN and GETKY_DOINIT as the X1 pack takes them (libpack.load_library:
    the env's files and overrides, #IF taken, macros expanded; NAME__ORIG when
    the IDE's replaces it): their instructions, spaces collapsed, hold the fixes.
    And no piece a program run in the IDE takes (not an original the IDE
    replaces, not the IDE's own) reads 0001H."""
    import libpack  # libpack imports this module
    runtime = Path(runtime)
    fragments = libpack.load_library(runtime, libpack.ENV_FILES["x1"], libpack.ENV_OVERRIDES["x1"],
                                     libpack.env_values(runtime, "x1"), keep_originals=True)
    by_name = {f.name.upper(): f for f in fragments}

    def normal(line):
        line = " ".join(line.split(";")[0].upper().split())
        return re.sub(r" ?, ?", ",", re.sub(r"\( | \)", lambda m: m.group(0).strip(), line))

    def holds(name, run):
        fragment = by_name.get(name + "__ORIG") or by_name.get(name)
        lines = [normal(line) for line in (fragment.code if fragment else [])]
        lines = [line for line in lines if line]
        return any(lines[i:i + len(run)] == run for i in range(len(lines)))

    if not holds("FOPEN", X1_FOPEN_CLEARS):
        raise ValueError(f"{runtime / 'liblsx_file.asm'}: FOPEN leaves FCB+14-15: the runtime is older"
                         " than SLANG-compiler 768821d (docs/development.md)")
    if not holds("GETKY_DOINIT", X1_GETKY_ANY):
        raise ValueError(f"{runtime / 'liblsx_base.asm'}: INKEY(0) does not read a key held through LSXWORK on"
                         " every LSX-Dodgers: the runtime is older than SLANG-compiler 7ca81a4 (docs/development.md)")
    check_getreg(runtime)
    for fragment in fragments:
        if fragment.name.upper().endswith("__ORIG") or fragment.file == libpack.ENV_OVERRIDES["x1"].name:
            continue
        for line in fragment.code:
            if X1_READS_0001.fullmatch(normal(line)):
                raise ValueError(f"{runtime / fragment.file}: {fragment.name} reads 0001H, which is the IDE's"
                                 " gate while a program runs (lib/x1_ide.asm)")


def build_x1(assembler, output, runtime=None, include=None):
    """SLANGIDE.COM (the kernel from K_BASE = 0100H) and SLANGIDE.DAT (docs/x1.md)."""
    import libpack  # libpack imports this module
    runtime = runtime or libpack.runtime_dir()     # stops before anything is written
    check_x1_runtime(runtime)
    include = x1_include(runtime, include)         # (and so does this)
    lay = layout("x1")
    output.mkdir(parents=True, exist_ok=True)
    check_windows(lay)
    images, syms, report = {}, {}, {}
    comp_pages, cx1, slb, syms["COMPILER"], report["COMPILER"] = \
        build_x1_compiler(assembler, output, lay, runtime)
    report["SLB"] = {"image": lay["PG_SLBN"] * 0x2000, "used": len(slb)}
    libb, libb_items = build_x1_libraries(assembler, slb, lay, include)     #
    report["LIBB"] = {"image": lay["PG_LIBBN"] * 0x2000, "used": len(libb),
                      "items": {name: {"lib": lib, "item": item, "unit": unit}
                                for name, lib, item, unit in libb_items}}
    x1_shipped(libb, include, X1_LIBRARIES)       # (the bundle sound, made from these: nothing written)
    ex1, ex1_sym = assemble(assembler, "src/x1/editor/EX1.ASM", output, host="x1")   #
    ex1 = ex1[:ex1_sym["X_CODE_END"] - lay["EX1_BASE"]]
    if not 0 < len(ex1) <= lay["EX1_MAX"] or ex1[9:13] != b"SLE2":
        raise ValueError(f"EX1: {len(ex1)} bytes (at most {lay['EX1_MAX']}), or no mark")
    report["EX1"] = {"origin": lay["EX1_BASE"], "image": lay["EX1_MAX"], "used": len(ex1)}
    # the editor first: the kernel is told how long its second page's code is
    # (edsize.inc in the output folder, on the include path), apart from the
    # DAT; and how long CX1 is
    for name, source, origin, size, end in sorted(X1_COMPONENTS, key=lambda c: c[0] != "EDITOR"):
        origin = lay[origin]
        size = lay[size] if isinstance(size, str) else size
        data, sym = assemble(assembler, source, output, host="x1")
        used = sym[end] - origin
        if used > size:
            raise ValueError(f"{name}: {used} bytes, more than {size}")
        images[name], syms[name] = (data + bytes(used))[:used], sym   # (trailing DS: zeros)
        if name == "KERNEL":                                      # the COM: the resident part,
            whole = used + sym["KS_END"] - sym["KS_START"]        #  then the start-up part
            kernel_com = (data + bytes(whole))[:whole]            # 
        report[name] = {"origin": origin, "image": size, "used": used}
        if name == "EDITOR":
            if not 0x2000 < used <= 0x2000 + lay["EDIT_CODE1"]:
                raise ValueError("EDITOR: its code must reach its second page and stay below its data")
            (output / "edsize.inc").write_text(
                f"; the editor's code in its second page, CX1's length and the SLB's in\n"
                f"; each of its pages (tools/build.py; the DAT gives them so)\n"
                f"K_EDIT1_LEN EQU {used - 0x2000}\nK_COMPX_LEN EQU {len(cx1)}\n" +
                f"K_EDIT0_CRC EQU {crc16(images['EDITOR'][:0x2000])}\n"        # (after a run: the
                f"K_EDIT1_CRC EQU {crc16(images['EDITOR'][0x2000:used])}\n"    #  code checked whole,
                f"K_COMPX_CRC EQU {crc16(cx1)}\n" +                            #  the compiler's pages
                f"K_EX1_LEN EQU {len(ex1)}\nK_EX1_CRC EQU {crc16(ex1)}\n" +
                "".join(f"K_COMP{i}_CRC EQU {crc16(page + bytes(0x2000 - len(page)))}\n"   # as 8K)
                        for i, page in enumerate(comp_pages)) +
                "".join(f"K_COMP{i}_LEN EQU {len(page)}\n" for i, page in enumerate(comp_pages)) +
                "".join(f"K_SLB{i}_LEN EQU {max(0, min(0x2000, len(slb) - 0x2000 * i))}\n"
                        for i in range(lay["PG_SLBN"])) +
                "".join(f"K_SLB{i}_CRC EQU {crc16(slb[0x2000 * i:0x2000 * (i + 1)])}\n"
                        for i in range(lay["PG_SLBN"])))
    kernel = syms["KERNEL"]
    check_jump_table(images["KERNEL"], {**kernel, "K_BASE": lay["K_BASE"]}, kapi_entries("x1"))
    if images["KERNEL"][0x60:0x64] != b"SLK0":
        raise ValueError("kernel magic")
    check_x1_gate(images["KERNEL"], kernel, lay)
    if kernel["SW_ADDRS"] + 3 * kernel["SW_SECTORS"] > lay["CDATA_BASE"]:
        raise ValueError("SW_ADDRS (start-up, at OVL_BASE) does not fit below CDATA_BASE")
    if not lay["KS_BASE"] == kernel["KS_START"] <= kernel["KS_END"] <= kernel["SW_ADDRS"]:
        raise ValueError("the kernel's start-up part (KS_START..KS_END) does not fit below SW_ADDRS")
    check_x1_startpart()
    if images["DEMO"][3:7] != b"SLC0" or images["EDITOR"][3:7] != b"SLC0":
        raise ValueError("component magic")
    editor = syms["EDITOR"]
    data_end = editor["E_DATATAB"] + 16 * 36                     # (EVARS: the last common data)
    if not editor["E_DATAEND"] <= editor["E_DATATAB"] or data_end > editor["E_RDBUF"] \
            or editor["E_X1END"] > lay["OVL_BASE"] + 0x2000 \
            or editor["E_CODE_END"] > lay["OVL_BASE"] + lay["EDIT_CODE1"]:
        raise ValueError("editor: x1's own data (src/x1/host/ehost.inc) overlaps or does not fit")
    com = kernel_com                                              # (the resident part, then
    (output / "SLANGIDE.COM").write_bytes(com)                     #  the start-up part at KS_BASE)
    report["COM"] = {"bytes": len(com)}
    ed = images["EDITOR"]                                         # code: PG_EDIT0, then PG_EDIT1
    comp = [(lay[f"PG_COMP{i}"], 0, page) for i, page in enumerate(comp_pages)]   # (D_COMPNEED's lengths)
    comp += [(lay["PG_COMPX"], 0, cx1)]
    comp += [(lay["PG_SLB0"] + i, 0, slb[at:at + 0x2000]) for i, at in enumerate(range(0, len(slb), 0x2000))]
    comp += [(lay["PG_LIBB"] + i, 0, libb[at:at + 0x2000]) for i, at in enumerate(range(0, len(libb), 0x2000))]
    dat = make_dat([(lay["PG_EDIT0"], 0, ed[:0x2000]), (lay["PG_EDIT1"], 0, ed[0x2000:]),
                    (lay["PG_EX1"], 0, ex1)] + comp, version())
    (output / "SLANGIDE.DAT").write_bytes(dat)
    report["DAT"] = {"bytes": len(dat)}
    demo_dat = make_dat([(lay["PG_DEMO"], 0, images["DEMO"])], version())    # (the tests' part)
    (output / "DEMO.DAT").write_bytes(demo_dat)
    (output / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in images.items()}
    hashes["COMPILER"] = hashlib.sha256(b"".join(comp_pages) + cx1).hexdigest()
    hashes["SLB"] = hashlib.sha256(slb).hexdigest()
    hashes["LIBB"] = hashlib.sha256(libb).hexdigest()
    hashes["COM"] = hashlib.sha256(com).hexdigest()
    hashes["DAT"] = hashlib.sha256(dat).hexdigest()
    (output / "hashes.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")
    for name, info in report.items():
        print(f"{name:7s} {info}")
    print(f"Wrote {output / 'SLANGIDE.COM'}")
    return report


def nex_header():
    header = bytearray(512)
    header[:8] = b"NextV1.2"
    header[9] = 1                                  # one 16K bank in the file
    struct.pack_into("<HH", header, 12, 0x9FE0, 0x8000)  # SP, PC
    header[18 + 2] = 1                             # bank 2 present
    header[135:138] = bytes((3, 1, 10))            # core 3.1.10 or later
    struct.pack_into("<H", header, 140, 1)         # keep the NEX open, handle in C
    return bytes(header)


# Fragments the bundled samples and the manual need, with the SLANG-compiler commit
# each is first in (docs/development.md): an older runtime stops the build.
# INPUT.SL and SPR16.SL: CLS, SPR_UPDATE, line input (da649ac); DMA.SL: DMA_COPY (07d3d78);
# L2DRAW.SL: the Layer 2 drawing functions (52528d1); PAGELOAD.SL: FREADPAGE (350a159);
# PCM.SL: the PCM functions (39dd8c9). INKEY(1)'s key repeat (one press gives one key; the
# manual describes the repeat), which counts the frames with ZXN_FRAMETICK (6505f0f).
ZXN_RUNTIME_NEEDS = (("libzxn_print.asm", "CLS", "da649ac"), ("libzxn_base.asm", "SPR_UPDATE", "da649ac"),
                     ("libzxn_input.asm", "ZXN_GETLINE", "da649ac"), ("libzxn_base.asm", "DMA_COPY", "07d3d78"),
                     ("libzxn_base.asm", "L2_LINE", "52528d1"), ("libzxn_file.asm", "FREADPAGE", "350a159"),
                     ("libzxn_base.asm", "PCM_UPDATE", "39dd8c9"), ("libzxn_input.asm", "ZXN_FRAMETICK", "6505f0f"))

# The compiler places _AF as 3 bytes, F, A and 0 (src/common/compiler/SYM.ASM),
# so ^A is A alone. GETREG puts the 0 back (a value over 255 written to ^A
# leaves its high byte there): first in SLANG-compiler 8b4ddaf, on every host.
GETREG_CLEARS = "LD (_AF+2),HL"


def check_getreg(runtime):
    path = Path(runtime) / "core.asm"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    m = re.search(r"^; @name GETREG\s*$(.*?)(?=^; @name |\Z)", text, re.M | re.S)
    lines = ["".join(line.split(";")[0].upper().split()) for line in (m.group(1) if m else "").splitlines()]
    if GETREG_CLEARS.replace(" ", "") not in lines:
        raise ValueError(f"{path}: GETREG leaves the high byte of ^A: the runtime is older than"
                         " SLANG-compiler 8b4ddaf (docs/development.md)")


def check_zxn_runtime(runtime):
    for file, name, commit in ZXN_RUNTIME_NEEDS:
        path = Path(runtime) / file
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        if not re.search(rf"^; @name {name}\s*$", text, re.M):
            raise ValueError(f"{path}: no {name}: the runtime is older than SLANG-compiler {commit}"
                             " (docs/development.md)")
    check_getreg(runtime)


def build(assembler, output, runtime=None):
    import libpack  # libpack imports this module
    runtime = runtime or libpack.runtime_dir()     # stops before anything is written
    check_zxn_runtime(runtime)
    lay = layout()
    output.mkdir(parents=True, exist_ok=True)
    targets.write(output, "zxn")        # targets.inc, INCLUDEd by the compiler
    for row in targets.rows():          # a zxn program's output is U4..U7 below RT_BASE (C_WINADDR)
        if row["host"] == "zxn" and (int(row["org"], 16), int(row["limit"], 16)) != (0x8000, lay["RT_BASE"]):
            raise ValueError(f"targets.json: {row['name']}: a zxn target is ORG 8000H, limit {lay['RT_BASE']:04X}H")
    images, syms, report = {}, {}, {}
    code, overlay, cdata, window = (lay[k] for k in ("COMP_BASE", "OVL_BASE", "CDATA_BASE", "WIN_BASE"))
    for name, source, origin, size, end in COMPONENTS:
        origin = lay[origin] if isinstance(origin, str) else origin
        data, sym = assemble(assembler, source, output)
        if len(data) > size:
            raise ValueError(f"{name}: {len(data)} bytes exceed the {size}-byte image")
        used = sym[end] - origin
        images[name] = data + bytes(size - len(data))
        syms[name] = sym
        report[name] = {"origin": origin, "image": size, "used": used}
        if name == "COMPILER":    # five 8K pages: resident, front end, back end, assembler, FLOAT
            report[name]["parts"] = {"resident": sym["C_RES_END"] - code,
                                     "front": sym["C_FRONT_END"] - overlay,
                                     "back": sym["C_BACK_END"] - overlay,
                                     "asm": sym["C_ASM_END"] - overlay,
                                     "float": sym["C_FLOAT_END"] - overlay}
    gate, kernel, reserved = syms["GATE"], syms["KERNEL"], syms["RESERVED"]
    if lay["PG_USER_FIRST"] % 2 or lay["PG_USER_LAST"] % 2 == 0:
        raise ValueError("the user's pages must be whole 16K banks")
    check_windows(lay)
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
        "demo fits MMU4": (syms["DEMO"]["DEMO_END"] <= overlay, True),
        "compiler magic": (images["COMPILER"][3:7] == b"SLC0", True),
        "compiler resident part fits MMU4": (syms["COMPILER"]["C_RES_END"] <= overlay, True),
        "compiler front end fits MMU5": (syms["COMPILER"]["C_FRONT_END"] <= cdata, True),
        "compiler back end fits MMU5": (syms["COMPILER"]["C_BACK_END"] <= cdata, True),
        "compiler assembler fits MMU5": (syms["COMPILER"]["C_ASM_END"] <= cdata, True),
        "compiler FLOAT part fits MMU5": (syms["COMPILER"]["C_FLOAT_END"] <= cdata, True),
        "editor magic": (images["EDITOR"][3:7] == b"SLC0", True),
        "editor code below its data": (syms["EDITOR"]["E_CODE_END"] <= overlay + lay["EDIT_CODE1"], True),
    }
    for label, (actual, expected) in checks.items():
        if actual != expected:
            raise ValueError(f"layout check failed: {label}")
    font = font_bytes()
    slb = libpack.write_slb(libpack.pack_cached(ROOT / "build/cache", runtime,
                                                assembler=assembler))
    check_slb_limits(slb, "SLANGZXN.SLB")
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
    # what a reorganisation must not change (docs/development.md)
    hashes = {name: hashlib.sha256(images[name]).hexdigest() for name in images}
    hashes.update(FONT=hashlib.sha256(font).hexdigest(), SLB=hashlib.sha256(slb).hexdigest(),
                  NEX=hashlib.sha256(nex).hexdigest())
    (output / "hashes.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")
    for name, info in report.items():
        print(f"{name:7s} {info}")
    print(f"Wrote {package / 'SLANGIDE.NEX'}")
    return report


MSX_WINDOW_PAGES = ("PG_DATA", "PG_MAP", "PG_ASMFIX", "PG_INC")   # the compiler's C_WIN pages


def check_msx_runtime(runtime):
    """slang's msx2 env with its image at 0100H, as SLANG-compiler 113ceb1 made
    it (#329): before, SLANGINIT copied the image to 4000H (run_org in
    msx2.env), which this linker cannot lay out. And MSX2's VDP functions
    (libmsx_vdp, VDP_BLOAD: 7e19ea6, #331-#337), whose exit puts R#8 back as
    the program found it (VDPR8: 10259ca, #339). And MSX2RESTORE, which both
    MSX2EXIT and MSX2ABORT call, emptying the BIOS's key buffer (d0a2b10,
    #354): STICK and STRIG read the keyboard itself and leave the keys in the
    buffer, and with an older runtime COMMAND2 read them after the program."""
    runtime = Path(runtime)
    env = (runtime / "env/msx2.env").read_text(encoding="utf-8")
    base = runtime / "libmsx2_base.asm"
    if re.search(r"^\s*run_org\s*:", env, re.M) or not base.is_file() \
            or "@name M2TRAMPT" not in base.read_text(encoding="utf-8"):
        raise SystemExit("msx2 runs its image at 4000H: the runtime is older than SLANG-compiler 113ceb1")
    vdp = runtime / "libmsx_vdp.asm"         # MSX2's VDP (the samples MSX2VDP.SL, MSX2PIC.SL)
    if not vdp.is_file() or "@name VDP_CIRCLE" not in vdp.read_text(encoding="utf-8") \
            or "@name VDP_BLOAD" not in (runtime / "libmsx2_file.asm").read_text(encoding="utf-8"):
        raise SystemExit("no VDP_CIRCLE: the runtime is older than SLANG-compiler 7e19ea6")
    if "VDPR8" not in vdp.read_text(encoding="utf-8"):   # the exit puts R#8 back (samples-msx/MSX2VDP.SL)
        raise SystemExit("no VDPR8: the runtime is older than SLANG-compiler 10259ca")
    restore = re.search(r"; @name MSX2RESTORE\n(.*?)(?=; @name |\Z)", base.read_text(encoding="utf-8"), re.S)
    if not restore or not re.search(r"^[ \t]*LD[ \t]*\([ \t]*\$F3FA[ \t]*\)[ \t]*,[ \t]*HL\b",
                                    restore.group(1), re.M | re.I):   # GETPNT = PUTPNT
        raise SystemExit("MSX2RESTORE leaves the key buffer: the runtime is older than SLANG-compiler d0a2b10")


def build_msx(assembler, output, runtime=None):
    """The command-line compiler for MSX-DOS 2 / Nextor (docs/msx.md):
    SLANG.COM (the kernel, src/msx/kernel) and SLANG.DAT (the compiler's five
    pages, its helper CMX, SLANGMSX2.SLB), in the X1's DAT form."""
    import libpack  # libpack imports this module
    runtime = Path(runtime or libpack.runtime_dir())
    check_msx_runtime(runtime)
    output.mkdir(parents=True, exist_ok=True)
    lay = layout("msx")
    check_windows(lay)
    for name in MSX_WINDOW_PAGES:
        if lay[name] & 1:
            raise ValueError(f"layout.inc: {name} is odd: the window shows an even page at WIN_BASE")
    if lay["PG_MAX"] > 2 * 32:
        raise ValueError("layout.inc: PG_MAX too big")
    targets.write(output, "msx")
    slb = libpack.write_slb(libpack.pack_cached(ROOT / "build/cache", runtime,
                                                assembler=assembler, env="msx2"))
    check_slb_limits(slb, "SLANGMSX2.SLB")
    if len(slb) > lay["PG_SLBN"] * 0x2000:
        raise ValueError(f"SLANGMSX2.SLB is {len(slb)} bytes, more than {lay['PG_SLBN']} pages")
    data, sym = assemble(assembler, "src/common/compiler/COMP.ASM", output, host="msx")
    code, overlay, cdata = lay["COMP_BASE"], lay["OVL_BASE"], lay["CDATA_BASE"]
    top = overlay + 0x2000
    cmx_used = sym["X_CODE_END"] - lay["CMX_BASE"]
    checks = {
        "compiler magic": data[3:7] == b"SLC0",
        "compiler resident part fits": sym["C_RES_END"] <= overlay,
        "compiler front end fits": sym["C_FRONT_END"] <= top,
        "compiler back end fits": sym["C_BACK_END"] <= top,
        "compiler assembler fits": sym["C_ASM_END"] <= top,
        "compiler FLOAT part fits": sym["C_FLOAT_END"] <= top,
        "CMX below its copies": 0 < cmx_used and sym["X_CODE_END"] <= lay["CMX_BUFS"],
        "CMX copies by CMX_END": sym["X_END"] == lay["CMX_END"] and lay["CMX_END"] <= lay["TPA_MIN"],
        "CMX end mark": data[0xA000 + cmx_used - 4:0xA000 + cmx_used] == b"SLM1",
        "compiler stack where layout.inc has it, in page 3 above CMX's copies, below the kernel's":
            (sym["CD_STACK_LOW"], sym["CD_STACK_TOP"]) == (lay["CSTK_LOW"], lay["CSTK_TOP"])
            and lay["CMX_END"] <= lay["CSTK_LOW"] and lay["CSTK_TOP"] <= lay["K_STACK_TOP"] - lay["K_STACK_SIZE"]
            and lay["K_STACK_TOP"] <= lay["TPA_MIN"],
        "compiler stack deeper than its margin":
            sym["CD_STACK_LOW"] + sym["STACK_MARGIN"] < sym["CD_STACK_TOP"],
        "compiler symbols in its data page":
            cdata + 0xA00 < sym["CD_SYMEND"] and sym["CD_NEXNAME"] + 40 <= cdata + 0x2000,
        "nothing kept in page 2": cdata + 0x2000 <= code and lay["CMX_BASE"] >= 0xC000
            and lay["K_XFER"] + lay["K_XFER_SIZE"] <= cdata,
        "the CRC table on 256, between the kernel and K_XFER":
            lay["D_CRCTAB"] & 0xFF == 0 and lay["K_BASE"] + lay["K_CODE_MAX"] <= lay["D_CRCTAB"]
            and lay["D_CRCTAB"] + 0x200 <= lay["K_XFER"],
    }
    for label, ok in checks.items():
        if not ok:
            raise ValueError(f"layout check failed: {label}")
    pages = [(data + bytes(0xA000))[i * 0x2000:(i + 1) * 0x2000] for i in range(5)]
    pages = [page.rstrip(b"\0") or page[:1] for page in pages]   # (the rest: 0 in a new segment)
    cmx = data[0xA000:0xA000 + cmx_used]
    (output / "SLANGMSX2.SLB").write_bytes(slb)
    (output / "edsize.inc").write_text(
        "; Made by tools/build.py (msx): CMX's length in SLANG.DAT\n" f"K_COMPX_LEN EQU {len(cmx)}\n",
        encoding="utf-8")
    image, ksym = assemble(assembler, "src/msx/kernel/KERNEL.ASM", output, host="msx")
    check_jump_table(image, ksym, kapi_entries("msx"))
    if ksym["K_END"] > lay["K_BASE"] + lay["K_CODE_MAX"]:
        raise ValueError(f"kernel: ends at {ksym['K_END']:04X}H, past K_BASE+K_CODE_MAX")
    com = image[:ksym["K_END"] - lay["K_BASE"]]
    (output / "SLANG.COM").write_bytes(com)
    items = [(lay[f"PG_COMP{i}"], 0, page) for i, page in enumerate(pages)]
    items += [(lay["PG_COMPX"], 0, cmx)]
    items += [(lay["PG_SLB0"] + i, 0, slb[at:at + 0x2000]) for i, at in enumerate(range(0, len(slb), 0x2000))]
    dat = make_dat(items, version())
    (output / "SLANG.DAT").write_bytes(dat)
    report = {"COM": {"bytes": len(com)}, "DAT": {"bytes": len(dat)}, "SLB": {"bytes": len(slb)},
              "compiler": {"resident": sym["C_RES_END"] - code, "front": sym["C_FRONT_END"] - overlay,
                           "back": sym["C_BACK_END"] - overlay, "asm": sym["C_ASM_END"] - overlay,
                           "float": sym["C_FLOAT_END"] - overlay, "cmx": cmx_used}}
    (output / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    hashes = {"COM": hashlib.sha256(com).hexdigest(), "DAT": hashlib.sha256(dat).hexdigest(),
              "SLB": hashlib.sha256(slb).hexdigest(),
              "COMPILER": hashlib.sha256(b"".join(pages) + cmx).hexdigest()}
    (output / "hashes.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")
    for name, info in report.items():
        print(f"{name:8s} {info}")
    print(f"Wrote {output / 'SLANG.COM'} and SLANG.DAT")
    return report


# The command-line compiler for the X1 (docs/x1cli.md): the EMM's 8K slots
# (slot 0 the header, page n of EM_PAGES in slot n + 1) fit this (320KB).
X1CLI_EMM = 0x50000
# A RAM disk's marks at a 64K's start (src/x1/kernel/KSTART.ASM EM_DISKMARKS):
# (offset, byte).
RAMDISK_MARKS = ((0x000, 0xEB), (0x200, 0xEB), (0x200, 0xFE), (0x400, 0xFE))


def x1cli_pages(lay, slbn):
    """The pages the command-line compiler's storage must have (no more):
    the compiler's work, the text, #INCLUDE, the output, its overlays, the SLB's
    slbn pages and the built libraries."""
    need = [lay[k] for k in ("PG_DATA", "PG_LINES", "PG_MAP", "PG_ASMFIX", "PG_FILER")]
    need += [lay["PG_INC"] + i for i in range(lay["PG_INCN"] - 1)]
    need += [lay["PG_TEXT"] + i for i in range(lay["PG_TEXTN"])]
    need += [lay["PG_OUT0"] + i for i in range(lay["PG_OUTN"])]
    need += [lay[f"PG_COMP{i}"] for i in range(1, 5)]
    need += [lay["PG_SLB0"] + i for i in range(slbn)]
    need += [lay["PG_LIBB"] + i for i in range(lay["PG_LIBBN"])]
    return need


def check_x1cli_storage(pages, fixed, lay, slbn):
    """EM_PAGES (src/x1cli/host/kpages.inc) as the kernel has it: every page
    the compiler uses once (x1cli_pages), the slots within X1CLI_EMM, and each
    slot that starts a 64K holding a page SLANG.DAT gives (fixed: page ->
    its bytes, the rest 0) whose bytes there are not a RAM disk's marks."""
    need = x1cli_pages(lay, slbn)
    if len(set(pages)) != len(pages) or sorted(pages) != sorted(need):
        raise ValueError("x1cli: EM_PAGES is not each page the compiler uses once "
                         f"(missing {sorted(set(need) - set(pages))}, more {sorted(set(pages) - set(need))})")
    if (len(pages) + 1) * 0x2000 > X1CLI_EMM:
        raise ValueError(f"x1cli: {len(pages)} pages and the header are more than {X1CLI_EMM // 1024}KB")
    for n, page in enumerate(pages):
        if (n + 1) * 0x2000 % 0x10000:
            continue
        if page not in fixed:
            raise ValueError(f"x1cli: slot {n + 1} (a 64K's start) holds page {page}, not one SLANG.DAT gives")
        data = fixed[page] + bytes(0x2000)
        for at, mark in RAMDISK_MARKS:
            if data[at] == mark:
                raise ValueError(f"x1cli: slot {n + 1} (page {page}) has a RAM disk's mark {mark:02X}H at {at:03X}H")


def build_x1cli(assembler, output, runtime=None, include=None):
    """The command-line compiler for LSX-Dodgers on the X1 (docs/x1cli.md):
    SLANG.COM (the kernel, src/x1cli/kernel, with the X1 IDE's storage, file
    and folder parts) and SLANG.DAT (the compiler's five pages, CX1,
    SLANGX1.SLB, the built libraries), in the X1's DAT form. The compiler is
    the X1 IDE's (the same layout, SLB and built libraries) with the host
    files of a command line (src/x1cli/host)."""
    import libpack  # libpack imports this module
    runtime = runtime or libpack.runtime_dir()     # stops before anything is written
    check_x1_runtime(runtime)
    include = x1_include(runtime, include)
    lay = layout("x1cli")
    output.mkdir(parents=True, exist_ok=True)
    check_windows(lay)
    comp_pages, cx1, slb, _, creport = build_x1_compiler(assembler, output, lay, runtime, host="x1cli")
    libb, _ = build_x1_libraries(assembler, slb, lay, include)
    x1_shipped(libb, include, X1_LIBRARIES)
    slbn = (len(slb) + 0x1FFF) // 0x2000
    (output / "edsize.inc").write_text(
        "; Made by tools/build.py (x1cli): CX1's length and the SLB's pages in SLANG.DAT\n"
        f"K_COMPX_LEN EQU {len(cx1)}\nK_SLBN EQU {slbn}\n", encoding="utf-8")
    image, ksym = assemble(assembler, "src/x1cli/kernel/KERNEL.ASM", output, host="x1cli")
    check_jump_table(image, {**ksym, "K_FOPEN": ksym["C_FOPEN"], "K_FCLOSE": ksym["C_FCLOSE"],
                             "K_FREAD": ksym["C_FREAD"], "K_SREAD": ksym["C_SREAD"],
                             "K_SWRITE": ksym["C_SWRITE"], "K_SMAP": ksym["C_SMAP"]},
                     kapi_entries("x1cli"))
    if image[0x60:0x64] != b"SLK0":
        raise ValueError("kernel magic")
    if ksym["K_END"] > lay["K_XFER"]:
        raise ValueError(f"x1cli kernel: ends at {ksym['K_END']:04X}H, past K_XFER")
    if not lay["K_XFER"] + lay["K_XFER_SIZE"] <= ksym["K_LOW"] <= ksym["K_LOW_END"] <= ksym["CSTK_LOW"]:
        raise ValueError(f"x1cli kernel: its buffers (K_LOW-K_LOW_END) are not below the compiler's stack")
    com = image[:ksym["K_END"] - lay["K_BASE"]]
    slb_pages = [slb[at:at + 0x2000] for at in range(0, len(slb), 0x2000)]
    libb_pages = [libb[at:at + 0x2000] for at in range(0, len(libb), 0x2000)]
    fixed = {lay[f"PG_COMP{i}"]: comp_pages[i] for i in range(1, 5)}
    fixed.update({lay["PG_SLB0"] + i: page for i, page in enumerate(slb_pages)})
    fixed.update({lay["PG_LIBB"] + i: page for i, page in enumerate(libb_pages)})
    at = ksym["EM_PAGES"] - lay["K_BASE"]
    check_x1cli_storage(list(image[at:at + ksym["EM_NPAGES"]]), fixed, lay, slbn)
    items = [(lay["PG_COMP0"], 0, comp_pages[0])]
    items += [(page, 0, data) for page, data in fixed.items()]
    items += [(lay["PG_COMPX"], 0, cx1)]
    dat = make_dat(items, version())
    (output / "SLANG.COM").write_bytes(com)
    (output / "SLANG.DAT").write_bytes(dat)
    (output / "SLANGX1.SLB").write_bytes(slb)
    report = {"COM": {"bytes": len(com)}, "DAT": {"bytes": len(dat)}, "SLB": {"bytes": len(slb), "pages": slbn},
              "LIBB": {"bytes": len(libb)}, "storage": {"pages": ksym["EM_NPAGES"],
                                                        "bytes": (ksym["EM_NPAGES"] + 1) * 0x2000},
              "compiler": creport["parts"]}
    (output / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    hashes = {"COM": hashlib.sha256(com).hexdigest(), "DAT": hashlib.sha256(dat).hexdigest(),
              "SLB": hashlib.sha256(slb).hexdigest(), "LIBB": hashlib.sha256(libb).hexdigest(),
              "COMPILER": hashlib.sha256(b"".join(comp_pages) + cx1).hexdigest()}
    (output / "hashes.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")
    for name, info in report.items():
        print(f"{name:8s} {info}")
    print(f"Wrote {output / 'SLANG.COM'} and SLANG.DAT")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=("zxn", "x1", "x1cli", "msx"), default="zxn")
    parser.add_argument("--assembler")
    parser.add_argument("--output", help="default: build (zxn), build/x1 (x1), build/x1cli (x1cli), build/msx (msx)")
    parser.add_argument("--include", type=Path,
                        help="x1, x1cli: SLANG's include/ for the built libraries (default: $SLANG_INCLUDE, else "
                             "beside the runtime, else $SLANG_HOME/include)")
    parser.add_argument("--runtime", type=Path,
                        help="SLANG-compiler runtime directory (default: $SLANG_RUNTIME, else $SLANG_HOME/runtime)")
    args = parser.parse_args(argv)
    if args.host == "msx":
        build_msx(find_assembler(args.assembler), Path(args.output or ROOT / "build/msx").resolve(), args.runtime)
    elif args.host == "x1cli":
        build_x1cli(find_assembler(args.assembler), Path(args.output or ROOT / "build/x1cli").resolve(), args.runtime,
                    args.include)
    elif args.host == "x1":
        build_x1(find_assembler(args.assembler), Path(args.output or ROOT / "build/x1").resolve(), args.runtime,
                 args.include)
    else:
        build(find_assembler(args.assembler), Path(args.output or ROOT / "build").resolve(), args.runtime)


if __name__ == "__main__":
    main()
