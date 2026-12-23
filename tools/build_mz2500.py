"""Build slc, the MZ-2500 slash4000 standalone compiler (docs/mz2500.md).
The release package is tools/dist.py --host mz2500."""
import argparse
import os
from pathlib import Path

import build
import libpack
import targets


def pack(data):
    """LZSS groups of eight tokens, 12-bit distance and 4-bit length minus three."""
    out = bytearray()
    seen = {}
    i = 0
    while i < len(data):
        flag = len(out)
        out.append(0)
        for bit in range(8):
            if i >= len(data):
                break
            key = data[i:i + 3]
            match = 0
            for at in reversed(seen.get(key, [])):
                if i - at > 4095:
                    break
                n = 3
                while n < 18 and i + n < len(data) and (data[at + n] == data[i + n]):
                    n += 1
                if n > match:
                    match = n
                    dist = i - at
                if n == 18:
                    break
            if match:
                out[flag] |= 1 << bit
                out.extend((dist & 255, dist >> 8 | match - 3 << 4))
            else:
                out.append(data[i])
                match = 1
            for j in range(i, i + match):
                seen.setdefault(data[j:j + 3], []).append(j)
            i += match
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=build.ROOT / "build/mz2500")
    parser.add_argument("--assembler")
    parser.add_argument("--slash", type=Path, default=os.getenv("SLASH_HOME"))
    parser.add_argument("--runtime", type=Path,
                        help="default: $SLANG_RUNTIME, else $SLANG_HOME/runtime")
    args = parser.parse_args()
    if not args.slash:
        parser.error("set SLASH_HOME or pass --slash")
    sdk = args.slash.resolve() / "src/sdk/native"
    if not (sdk / "MZ_GUARD.INC").is_file():
        parser.error(f"missing MZ_GUARD.INC in {sdk}")
    asm = build.find_assembler(args.assembler)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    includes = [build.ROOT / "src/mz2500", sdk]
    runtime = (args.runtime or libpack.runtime_dir()).resolve()
    library = libpack.pack_cached(out / "cache", runtime=runtime, assembler=asm, env="mz25slash")
    slb = libpack.write_slb(library)
    info = libpack.Slb(slb)
    targets.write(out, "mz2500")
    (out / "slbinfo.inc").write_text(
        f"X_SLBVTAB EQU {info.variants_at}\nX_SLBVN EQU {len(info.variants)}\n")
    code, sym = build.assemble(asm, "src/common/compiler/COMP.ASM", out, includes, "x1cli")
    for key, end in [("C_RES_END", 0x6000), ("C_FRONT_END", 0x8000),
                     ("C_BACK_END", 0x8000), ("X_CODE_END", 0xc900),
                     ("MZ25_FILE_END", sym["MZ25_FILE_BUF"])]:
        if sym[key] > end:
            raise ValueError(f"{key} exceeds {end:04X}")
    pages = [(sym[f"PG_COMP{i}"], code[i*8192:(i+1)*8192]) for i in range(5)]
    pages.extend((sym["PG_SLB0"] + i//8192, slb[i:i+8192])
                 for i in range(0, len(slb), 8192))
    pages.append((sym["PG_COMPX"], code[40960:]))
    blob = bytearray()
    for page, data in pages:
        if len(data) > 8192:
            raise ValueError("oversized page")
        start = 0x4003 + len(blob)
        blob.append(page)
        blob.extend(pack(data.ljust(8192, bytes(1))))
        if start + 1 < 0x6000 and len(blob) + 0x4003 > 0xc000:
            raise ValueError("compressed data overlaps unpack window")
    blob.append(255)
    if len(blob) > 0x9ffd:
        raise ValueError("compressed data overlaps kernel")
    (out / "data.bin").write_bytes(blob)
    # The loader follows the linked code at a 1 KiB boundary. Only high
    # bytes of absolute in-image addresses need adjustment on the Z80.
    def loader(origin):
        (out / "loaderorg.inc").write_text(f" ORG {origin}\n")
        return build.assemble(asm, "src/mz2500/MODLOAD.ASM", out, includes, "x1cli")

    shifted, _ = loader(0x4100)
    original, labels = loader(0x4000)
    if labels["Switch"] != 0x4000 + 5 + 114:
        raise ValueError("MZ_MODULE switch entry moved")
    if len(original) != len(shifted) or len(original) > 1024:
        raise ValueError("invalid module loader size")
    lines = ['LoaderImage: INCLUDE "MODLOAD.bin",B', 'LoaderEnd:']
    for name in ("MainCall", "Names", "Checksums", "Blocks"):
        lines.append(f"L_{name} EQU LoaderImage+{labels[name]-0x4000}")
    lines.append("Relocs:")
    for i, (a, b) in enumerate(zip(original, shifted)):
        if a != b:
            if b != a + 1:
                raise ValueError(f"unexpected relocation at {i}")
            lines.append(f" DW LoaderImage+{i}")
    (out / "loader.inc").write_text("\n".join(lines + [" DW 0", ""]))
    image, sym = build.assemble(asm, "src/mz2500/KERNEL.ASM", out, includes, "x1cli")
    if sym["KernelEnd"] > sym["Stage"] or sym["Stage"] + 1024 > sym["Buffer"] or len(image) != 49152:
        raise ValueError("invalid slash4000 layout")
    for entry in ("PUTDEC", "STOPPED", "IDEBLOCK", "SETRAW", "SREAD"):
        if sym["Before_" + entry] > sym["K_" + entry]:
            raise ValueError(f"MZ progress display overlaps K_{entry}")
    if (sym["Before_IDEBLOCK"] > sym["MZ25_FILE_ACTIVE"]
            or sym["MZ25_FILE_ACTIVE"] + 1 > sym["K_IDEBLOCK"]
            or sym["ExtraEnd"] > sym["CSTK_LOW"] or sym["Buffer"] + 256 > sym["ExtraStart"]
            or sym["BeforeStartup"] > sym["MZ25_FILE_CTX"]
            or sym["StartupEnd"] < sym["MZ25_FILE_CTX"] + 256
            or sym["Handover"] + sym["IDE_SIZE"] > 0xe000
            or sym["ArgsEnd"] > sym["Buffer"]
            or sym["Stored"] + 32 > sym["SavedIndex"]):
        raise ValueError("MZ startup scratch overlaps live memory")
    (out / "slc").write_bytes(image)
    print(out / "slc")


if __name__ == "__main__":
    main()
