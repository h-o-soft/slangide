"""Prepare negative slash4000 tests or check extracted MZMOD, MZBIG, MZMAX or MZLIM files."""
import argparse
from binascii import crc_hqx
from pathlib import Path

from mz2500_pages import FOOTER, ROOT


def negatives(source):
    # Each array fits on its own. Together they collide with the stack.
    large = source
    for name in (b"COUNT", b"OTHER"):
        decl = b"VAR " + name + b";"
        large = large.replace(decl, decl + b" ARRAY WORD BUF[1800];")
    yield "BIGWORK", large
    # Each case should be rejected before the compiler creates an OBJ.
    for name, old, new in [
        ("BADPAGE", "PAGE 0", "PAGE 32"),
        ("BADWIN", "$C000", "$8000"),
        ("DUPPAGE", "PAGE 1", "PAGE 0"),
        ("SWITCH", "COUNT++;", "MZ_MODULE(1);"),
        ("CROSS", "COUNT++;", "COUNT = SECOND(2);"),
        ("BADWORK", "VAR TOTAL", "WORK $C000;\r\nVAR TOTAL"),
    ]:
        if old.encode() not in source:
            raise ValueError(f"{name}: sample no longer contains {old}")
        yield name, source.replace(old.encode(), new.encode())


def check(directory, cases, output=None):
    for name, _ in cases:
        if (directory / (name + ".OBJ")).exists():
            raise ValueError(f"unexpected output for {name}")
    main, (first, second) = read_program(directory, "MZMOD", 2, output)
    # TOTAL, R and K take six bytes before the two private words.
    for page, address in ((first, 0xE006), (second, 0xE008)):
        for op in (0x2A, 0x22):
            if bytes([op]) + address.to_bytes(2, "little") not in page:
                raise ValueError("missing read/write of fixed private WORK")
    if main.count(bytes.fromhex("CD 00 C0")) < 3:
        raise ValueError("expected calls to the shared C000H entry point")


def read_program(directory, stem, count, output=None):
    if output is None:
        output = f"{stem}.OBJ"
    else:
        stem = Path(output).stem
    obj = (directory / output).read_bytes()
    if not obj.endswith(FOOTER) or obj[0] != 0xC3:
        raise ValueError("invalid slashAPP entry or footer")
    offset = int.from_bytes(obj[1:3], "little") - 0x4000
    if not 0 < offset < len(obj) <= 32768 or offset % 1024:
        raise ValueError("invalid loader position")
    main = obj[:offset]
    loader = obj[offset:-len(FOOTER)]
    flags = bytes([128])*count + bytes(32-count)
    if loader[3:37] != b"MZ" + flags:
        raise ValueError("invalid loader table")
    name = loader[101:119].split(b"\0")[0]
    if name != f"{stem}.M{count-1:02}".encode():
        raise ValueError("invalid module filename template")
    pages = []
    for i in range(count):
        expected = f"{stem}.M{i:02}"
        page = (directory / expected).read_bytes()
        if len(page) != 8192:
            raise ValueError("wrong module size")
        if loader[37+2*i:39+2*i] != crc_hqx(page, 65535).to_bytes(2, "little"):
            raise ValueError(f"{expected}: module checksum mismatch")
        pages.append(page)
    return main, pages


def check_big(directory, output=None):
    main, pages = read_program(directory, "MZBIG", 8, output)
    for value, data in enumerate([main, *pages], 1):
        if bytes([value]) * 8000 not in data:
            raise ValueError(f"missing 8000-byte table {value}")


def check_no_scratch(directory):
    # Check a clean test volume copied out in full, including any leftovers.
    for i in range(32):
        scratch = directory / f"SLC{i:02}.TMP"
        if scratch.exists():
            raise ValueError(f"unexpected temporary file: {scratch.name}")


def prepare_limit(directory):
    source = (ROOT / "samples-mz2500/MZLIM.SL").read_bytes()
    (directory / "MZLIM.SL").write_bytes(source)
    # Keep the other region small so the first size error is unambiguous.
    for name, old, new, other in [
        ("BODYOV", b"29679", b"29680", b"8187"),
        ("PAGEOV", b"8187", b"8188", b"29679"),
    ]:
        marker = b"DS " + old + b","
        if marker not in source:
            raise ValueError(f"{name}: missing DS in MZLIM.SL")
        test = source.replace(other, b"16").replace(marker, b"DS " + new + b",", 1)
        test = test.replace(old, new if name == "BODYOV" else b"16")
        (directory / f"{name}.SL").write_bytes(test)


def check_limit(directory, output=None):
    check_no_scratch(directory)
    main, pages = read_program(directory, "MZLIM", 32, output)
    if len(main) != 31 * 1024 or main[-1] != 0xC9 or bytes([33]) * 29679 not in main:
        raise ValueError("expected the full 31 KiB main region and BODY_DATA")
    for i, page in enumerate(pages):
        # LD HL,C004H / RET, table, then the compiler's function epilogue.
        expected = bytes.fromhex("21 04 C0 C9") + bytes([i+1])*8187 + b"\xc9"
        if page != expected:
            raise ValueError(f"incorrect full-size module {i}")


def check_max(directory, output=None):
    check_no_scratch(directory)
    _, pages = read_program(directory, "MZMAX", 32, output)
    for i, page in enumerate(pages):
        # K and TOTAL precede the per-page counters in WORK.
        address = (0xE004 + 2*i).to_bytes(2, "little")
        if not page.startswith(b"\x2a" + address + b"\x23\x22" + address):
            raise ValueError(f"invalid private counter on page {i}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--check-big", action="store_true")
    parser.add_argument("--check-max", action="store_true")
    parser.add_argument("--check-limit", action="store_true")
    parser.add_argument("--prepare-limit", action="store_true")
    parser.add_argument("--output", help="main filename passed to slc -o for the selected check")
    args = parser.parse_args()
    if args.output is not None:
        if args.prepare_limit or not any((args.check, args.check_big, args.check_limit, args.check_max)):
            parser.error("--output requires a check")
        if not args.output or Path(args.output).name != args.output or args.output == "..":
            parser.error("--output requires a filename")
    sample = (ROOT / "samples-mz2500/MZMOD.SL").read_bytes()
    args.directory.mkdir(parents=True, exist_ok=True)
    if args.prepare_limit:
        prepare_limit(args.directory)
    elif args.check_limit:
        check_limit(args.directory, args.output)
    elif args.check_max:
        check_max(args.directory, args.output)
    elif args.check_big:
        check_big(args.directory, args.output)
    elif args.check:
        check(args.directory, negatives(sample), args.output)
    else:
        (args.directory / "MZMOD.SL").write_bytes(sample)
        for stem, text in negatives(sample):
            (args.directory / (stem + ".SL")).write_bytes(text)
