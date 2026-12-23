"""Prepare external-source tests for an empty slash working directory."""
import argparse
from pathlib import Path


def cases():
    # Text is BSD, except for VALUE.BIN (BRD). Include across the first
    # pool page and keep the resulting program identical to DIRECT.SL.
    main = b'MAIN()\r\nBEGIN\r\n PRINT("INCLUDE PASS",/);\r\n RETURN 0;\r\nEND;\r\n'
    yield "DIRECT.SL", main
    yield "REAL.LIB", main
    yield "NEST.LIB", b"//" + (b"x" * 40 + b"\r\n//") * 210 + b"\r\n#INCLUDE REAL.LIB\r\n"
    yield "NEST.SL", b'#INCLUDE "NEST.LIB"\r\n'
    yield "CHAIN.SL", b"#CHAIN REAL.LIB\r\nTHIS IS NOT CODE\r\n"
    yield "MISS.SL", b'#INCLUDE "NONE.LIB"\r\n'
    yield "LOOP.SL", b'#INCLUDE "LOOP.SL"\r\n'
    yield "BIGINC.SL", b'#INCLUDE "BIGINC.LIB"\r\n'
    yield "BIGINC.LIB", (b"//" + b"x" * 45 + b"\r\n") * 825 + b"\r\n#INCLUDE REAL.LIB\r\n"
    yield "MIX.SL", b'#include "MYMOD.LIB"\r\n'
    yield "MYMOD.LIB", (Path(__file__).resolve().parents[1] / "samples-mz2500/MZMOD.SL").read_bytes()
    yield "VALUE.BIN", bytes.fromhex("21 34 12 C9")  # LD HL,1234H / RET
    yield "BINT.SL", b"""MACHINE VALUE(0):PROBE;
MAIN()
BEGIN
 IF VALUE()!=4660 THEN RETURN 1;
 PRINT("BINARY PASS",/);
 RETURN 0;
END;
#ASM
PROBE:
 INCLUDE "VALUE.BIN",B
#END
""".replace(b"\n", b"\r\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in cases():
        with (directory / name).open("xb") as stream:
            stream.write(data)
