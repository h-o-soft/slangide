"""Generate slash4000 page boundary cases from MZCHECK.SL and check extracted OBJs."""
from pathlib import Path
import argparse

ROOT = Path(__file__).resolve().parents[1]
FOOTER = b"slashAPP\x01\x00\x00\x40\x00\x00\x00\x00"


def cases(source):
    # MZCHECK with this runtime emits 1874 bytes plus the 16-byte footer.
    # Emit the padding before DOUBLE_HL, so the program must call across pages.
    def padded(count):
        label = b"DOUBLE_HL:"
        if source.count(label) != 1:
            raise ValueError("expected one DOUBLE_HL label")
        return source.replace(label, f"  DS {count},05AH\r\n".encode() + label)

    yield "WIDE", (b"//" + b"x"*120 + b"\r\n")*134 + padded(14494), 16384, 14494
    for size in (8192, 8200, 8208, 16384, 40960, 40961):
        count = size - 1890
        yield f"O{size}", padded(count), size if size <= 40960 else None, count
    for size in (65535, 65536):
        lines, spaces = divmod(size - len(source), 126)
        prefix = (b"//" + b"a"*122 + b"\r\n")*lines + b" "*spaces
        yield f"S{size}", prefix + source, 1890 if size == 65535 else None, 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true", help="check extracted OBJ files")
    args = parser.parse_args()
    source = (ROOT / "samples-mz2500/MZCHECK.SL").read_bytes()
    args.directory.mkdir(parents=True, exist_ok=True)
    for name, text, size, count in cases(source):
        if not args.check:
            (args.directory / (name + ".SL")).write_bytes(text)
            continue
        obj = args.directory / (name + ".OBJ")
        if size is None:
            if obj.exists():
                raise ValueError(f"{obj} should have been rejected")
            continue
        data = obj.read_bytes()
        if len(data) != size or not data.endswith(FOOTER) or b"Z"*count not in data:
            raise ValueError(f"{obj}: unexpected size, footer or DS contents")
        print(obj, len(data))


if __name__ == "__main__":
    main()
