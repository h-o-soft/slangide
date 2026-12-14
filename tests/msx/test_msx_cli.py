"""The command-line compiler for MSX-DOS 2 / Nextor (host msx, docs/msx.md) on
the MSX-DOS 2 model (tests/msx/msxmachine.c): SLANG NAME makes NAME.COM; the
ways it refuses or fails leave nothing half written and give everything back;
its COMs do what slangc -E msx2's do (the Next's language tests' sources).

Skipped when the build cannot be made (tests/msx/harness_msxcli.py setup:
slang's msx2 env must have its image at 0100H).
"""
import ctypes
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from msx import harness_msxcli as h

HELLO = 'MAIN()\r\n{\r\n  PRINT("HELLO MSX", /);\r\n}\r\n'
BAD = 'MAIN()\r\n{\r\n  PRINT(Q);\r\n}\r\n'


def crlf(text):
    return text.replace("\r\n", "\n").replace("\n", "\r\n")


def big_source():
    """100 functions and 100 globals in more than 30K of text (lines of
    spaces between: five pages of PG_TEXT)."""
    parts = [f"VAR G{i};\r\n" for i in range(100)]
    parts += [f"F{i}(X)\r\n{{\r\n  G{i} = X + {i};\r\n{(" " * 70 + chr(13) + chr(10)) * 4}  RETURN G{i} * 2;\r\n}}\r\n" for i in range(100)]
    parts.append("MAIN()\r\nVAR S;\r\n{\r\n  S = 0;\r\n")
    parts += [f"  S = S + F{i}({i});\r\n" for i in range(0, 100, 7)]
    parts.append('  PRINT(S, /);\r\n}\r\n')
    return "".join(parts)


class Compile(h.MsxCli):

    def assert_clean(self):
        """After any end: no segment kept, page 2 as DOS gave it (the files
        the program has open DOS 2 closes)."""
        self.assertEqual(self.m.msx_segs_given(), 0)
        self.assertEqual(self.m.msx_page_seg(2), 1)

    def test_hello(self):
        self.write("HELLO.SL", HELLO)
        run = self.slang("HELLO")
        self.assert_ended(run, 0)
        self.assert_clean()
        com = run.file("HELLO.COM")
        self.assertEqual(run.console, f"SLANG compiler\nHELLO.COM: {len(com)} bytes (0100H-{0xFF + len(com):04X}H)\n")
        self.assertIsNone(run.file("HELLO.MAP"))
        program = self.run_com("HELLO.COM")
        self.assertEqual(program.console, "HELLO MSX\n")
        self.assertEqual(program.violation, 0)

    def test_the_extension_and_the_map(self):
        self.write("PROG.SL", HELLO)
        self.write("OTHER.TXT", HELLO)
        run = self.slang("/m prog")
        self.assert_ended(run, 0)
        map_text = run.file("PROG.MAP")
        self.assertIsNotNone(map_text)
        self.assertIn(b"SLANG map\r\n", map_text)
        self.assertIn(b"MAIN", map_text)
        self.assertNotIn(b"\n\r", map_text.replace(b"\r\n", b""))
        run = self.slang("OTHER.TXT")
        self.assert_ended(run, 0)
        self.assertIsNotNone(run.file("OTHER.COM"))

    def test_the_map_never_overwrites_a_file_read(self):
        # /M with an #INCLUDE of NAME.MAP (any case, in any folder): the map
        # is not written over it, and the warning names it
        for include in ("PROG.MAP", "prog.map", "SUB\\PROG.MAP"):
            with self.subTest(include=include):
                part = 'SHOW()\r\n{\r\n  PRINT("PART", /);\r\n}\r\n'
                self.write(include.replace("\\", "/"), part)
                self.write("PROG.SL", f'#INCLUDE "{include}"\r\nMAIN()\r\n{{\r\n  SHOW();\r\n}}\r\n')
                run = self.slang("/M PROG")
                self.assert_ended(run, 0)
                self.assertIn("Warning: PROG.MAP was not written.", run.console)
                self.assertEqual(run.file(include.replace("\\", "/")), part.encode())
                self.assertIsNotNone(run.file("PROG.COM"))
                (self.disk / include.replace("\\", "/")).unlink()

    def test_the_com_never_overwrites_a_file_read(self):
        # a file the compile reads named NAME.COM (#INCLUDE or INCLUDE "f",B;
        # any case, any folder): NAME.COM is not written, the file is as it
        # was, _TERM 1. The control: another .COM is read and NAME.COM made
        part = b'SHOW()\r\n{\r\n  PRINT("PART", /);\r\n}\r\n'
        binary = b"\x01\x02\x03"
        text = '#INCLUDE "{}"\r\nMAIN()\r\n{{\r\n  SHOW();\r\n}}\r\n'
        asm = 'MAIN()\r\n{{\r\n  PRINT("M", /);\r\n}}\r\n#ASM\r\nBIN: INCLUDE "{}",B\r\n#END\r\n'
        cases = (("PROG.COM", text, part), ("prog.com", text, part), ("SUB\\PROG.COM", text, part),
                 ("PROG.COM", asm, binary), ("OTHER.COM", text, part))
        for include, form, data in cases:
            with self.subTest(include=include, binary=form is asm):
                path = self.disk / include.replace("\\", "/")
                self.write(include.replace("\\", "/"), data)
                self.write("PROG.SL", form.format(include))
                run = self.slang("PROG")
                self.assertEqual(path.read_bytes(), data)
                if include == "OTHER.COM":
                    self.assert_ended(run, 0)
                    self.assertIsNotNone(run.file("PROG.COM"))
                    (self.disk / "PROG.COM").unlink()
                else:
                    self.assert_ended(run, 1)
                    self.assert_clean()
                    self.assertIn("PROG.COM was not written: the compile read a file of that name.",
                                  run.console)
                    if include.startswith("SUB"):
                        self.assertFalse((self.disk / "PROG.COM").is_file())
                path.unlink()

    def test_an_include_named_source_map_is_not_the_map(self):
        # SOURCE.MAP is the X1's and the Next's map: here it is only a file
        # read. /M: NAME.MAP is written; without /M: no warning
        part = 'SHOW()\r\n{\r\n  PRINT("PART", /);\r\n}\r\n'
        self.write("SOURCE.MAP", part)
        self.write("PROG.SL", '#INCLUDE "SOURCE.MAP"\r\nMAIN()\r\n{\r\n  SHOW();\r\n}\r\n')
        run = self.slang("/M PROG")
        self.assert_ended(run, 0)
        self.assertNotIn("Warning", run.console)
        self.assertTrue(run.file("PROG.MAP").startswith(b"SLANG map"))
        self.assertEqual(run.file("SOURCE.MAP"), part.encode())
        (self.disk / "PROG.MAP").unlink()
        run = self.slang("PROG")
        self.assert_ended(run, 0)
        self.assertNotIn("Warning", run.console)
        self.assertIsNone(run.file("PROG.MAP"))

    def test_a_folder_and_its_includes(self):
        # the source's folder is where its #INCLUDE files are (as slangc's);
        # NAME.COM and NAME.MAP go there too
        self.write("WORK/MAIN.SL", '#INCLUDE "PART.SL"\r\nMAIN()\r\n{\r\n  SHOW();\r\n}\r\n')
        self.write("WORK/PART.SL", 'SHOW()\r\n{\r\n  PRINT("FROM PART", /);\r\n}\r\n')
        run = self.slang("/M WORK\\MAIN")
        self.assert_ended(run, 0)
        self.assertIsNotNone(run.file("WORK/MAIN.COM"))
        self.assertIsNotNone(run.file("WORK/MAIN.MAP"))
        (self.disk / "MAIN.COM").write_bytes(run.file("WORK/MAIN.COM"))
        self.assertEqual(self.run_com("MAIN.COM").console, "FROM PART\n")
        run = self.slang("A:\\WORK\\MAIN.SL")
        self.assert_ended(run, 0)

    def test_slang_dat_from_the_program_folder(self):
        # PROGRAM names SLANG.COM in another folder (it was found on the PATH)
        (self.disk / "BIN").mkdir()
        (self.disk / "SLANG.DAT").rename(self.disk / "BIN" / "SLANG.DAT")
        self.write("HELLO.SL", HELLO)
        run = self.slang("HELLO", program="A:\\BIN\\SLANG.COM")
        self.assert_ended(run, 0)
        run = self.slang("HELLO")
        self.assert_ended(run, 1)
        self.assertIn("SLANG.DAT is not beside SLANG.COM", run.console)

    def test_errors(self):
        self.write("BAD.SL", BAD)
        self.write("BAD.COM", b"older")
        run = self.slang("BAD")
        self.assert_ended(run, 1)
        self.assert_clean()
        self.assertIn("Line 3: Undefined name", run.console)
        self.assertTrue(run.console.endswith("Compile failed: 1 error(s).\n"), run.console)
        self.assertEqual(run.file("BAD.COM"), b"older")        # (not touched)

    def test_refused_before_anything(self):
        cases = {
            "": "SLANG [/M] NAME[.SL]",
            "A B": "SLANG [/M] NAME[.SL]",
            "/X HELLO": "SLANG [/M] NAME[.SL]",
            "NONE": "the source is not there",
            "X.COM": "must not be a .COM or .MAP",
            "x.com": "must not be a .COM or .MAP",
            "/M X.MAP": "must not be a .COM or .MAP",
            "X.MAP": "must not be a .COM or .MAP",
        }
        self.write("X.COM", b"\xc9source")
        self.write("X.MAP", b"source map")
        for args, said in cases.items():
            with self.subTest(args=args):
                before = sorted(p.name for p in self.disk.iterdir())
                run = self.slang(args)
                self.assert_ended(run, 1)
                self.assert_clean()
                self.assertIn(said, run.console)
                self.assertEqual(sorted(p.name for p in self.disk.iterdir()), before)
        self.assertEqual((self.disk / "X.COM").read_bytes(), b"\xc9source")
        self.assertEqual((self.disk / "X.MAP").read_bytes(), b"source map")

    def test_the_machine_refused(self):
        self.write("HELLO.SL", HELLO)
        with self.subTest("MSX-DOS 1"):
            self.start(h.setup()["com"], "HELLO")
            self.m.msx_dos(0x0122, 1)
            run = self.finish()
            self.assertEqual((run.result, run.violation, run.code), (1, 0, -2))     # (its warm boot)
            self.assertIn("needs MSX-DOS 2 or Nextor", run.console)
        with self.subTest("no extended BIOS"):
            self.start(h.setup()["com"], "HELLO")
            self.m.msx_dos(0x0231, 0)
            run = self.finish()
            self.assert_ended(run, 1)
            self.assertIn("no mapper support", run.console)
        with self.subTest("the TPA too low"):
            run = self.slang("HELLO", tpa_top=self.lay["TPA_MIN"] - 0x100)
            self.assert_ended(run, 1)
            self.assertIn("not enough memory (the TPA", run.console)
        with self.subTest("too few segments"):
            run = self.slang("HELLO", free=3)
            self.assert_ended(run, 1)
            self.assert_clean()
            self.assertIn("not enough memory (the mapper)", run.console)
        self.assertIsNone((self.disk / "HELLO.COM").is_file() or None)

    def test_slang_dat_checked(self):
        self.write("HELLO.SL", HELLO)
        good = (self.disk / "SLANG.DAT").read_bytes()
        cases = {"the version": good[:4] + b"9.9.9\0\0\0" + good[12:],
                 "a byte of an entry": good[:-100] + bytes([good[-100] ^ 1]) + good[-99:],
                 "an entry's first byte": flip(good, int.from_bytes(good[37:40], "little")),
                 "the last byte": flip(good, len(good) - 1),
                 "short": good[:len(good) // 2],
                 # an entry's bounds, the table's CRC right: offset + length
                 # past its page, wrapping, or no length
                 "an entry past its page": entry(good, 0x1FFF, 2),
                 "an entry wrapping": entry(good, 0x6000, 1),
                 "an entry of no length": entry(good, 0, 0)}
        for what, data in cases.items():
            with self.subTest(what):
                (self.disk / "SLANG.DAT").write_bytes(data)
                run = self.slang("HELLO")
                self.assert_ended(run, 1)
                self.assert_clean()
                self.assertIn("SLANG.DAT is damaged or not of this SLANG.COM", run.console)
        self.assertFalse((self.disk / "HELLO.COM").is_file())

    def test_the_check_is_build_py_s_crc(self):
        # D_CRC (SLANG.DAT's check) gives tools/build.py crc16 for any length:
        # SLANG.COM's entry made a jump to a few bytes at 4000H that make the
        # table (D_CRCMAKE), take the CRC of the bytes at 6000H, put it at
        # 5000H and end
        crc, make = self.ksym["D_CRC"], self.ksym["D_CRCMAKE"]
        com = bytearray(h.setup()["com"])
        com[0:3] = b"\xC3\x00\x40"
        noise = bytes((i * 167 + (i >> 8) * 61 + 29) & 0xFF for i in range(8192))
        for length in (0, 1, 7, 8, 9, 15, 16, 17, 255, 256, 257, 511, 512, 513, 8191, 8192):
            for name, data in (("noise", noise[:length]), ("FFs", b"\xFF" * length)):
                with self.subTest(length=length, data=name):
                    self.start(bytes(com), "")
                    stub = (b"\xCD" + make.to_bytes(2, "little")
                            + b"\x21\x00\x60" + b"\x01" + length.to_bytes(2, "little")
                            + b"\xCD" + crc.to_bytes(2, "little")
                            + b"\xED\x53\x00\x50" + b"\xC3\x00\x00")
                    self.m.msx_load(0x4000, stub, len(stub))
                    if data:
                        self.m.msx_load(0x6000, data, len(data))
                    run = self.finish(20_000_000)
                    self.assertEqual((run.result, run.violation), (1, 0))
                    got = self.m.msx_peek(0x5000) | self.m.msx_peek(0x5001) << 8
                    self.assertEqual(got, h.build.crc16(data), f"{got:04X}")

    def test_the_rest_of_a_page_made_0(self):
        # D_ZEROREST (after each entry of SLANG.DAT): from HL to the end of
        # its 8K page 0, nothing else touched; none when HL is on a page's
        # start (the entry filled its page). Page 2 first all 0A5H
        zero = self.ksym["D_ZEROREST"]
        com = bytearray(h.setup()["com"])
        com[0:3] = b"\xC3\x00\x40"
        for at in (0x8000, 0xA000, 0x8001, 0x9FFF, 0x83F5, 0xA001, 0xA100, 0xBFFE, 0xBFFF):
            with self.subTest(f"{at:04X}"):
                self.start(bytes(com), "")
                stub = b"\x21" + at.to_bytes(2, "little") + b"\xCD" + zero.to_bytes(2, "little") + b"\xC3\x00\x00"
                self.m.msx_load(0x4000, stub, len(stub))
                self.m.msx_load(0x8000, b"\xA5" * 0x4000, 0x4000)
                run = self.finish(1_000_000)
                self.assertEqual((run.result, run.violation), (1, 0))
                end = at if at & 0x1FFF == 0 else (at | 0x1FFF) + 1
                got = bytes(self.m.msx_peek(a) for a in range(0x8000, 0xC000))
                want = b"\xA5" * (at - 0x8000) + bytes(end - at) + b"\xA5" * (0xC000 - end)
                self.assertEqual(got, want)

    def test_writing_fails(self):
        # every way the write can go wrong: NAME.COM removed, _TERM 1
        self.write("HELLO.SL", HELLO)
        cases = {"disk full": lambda: self.m.msx_fail_write(1, 0),
                 "a short write": lambda: self.m.msx_fail_write(1, 1),
                 "_ENSURE": lambda: self.m.msx_fail_ensure(1),
                 "_CLOSE": lambda: self.m.msx_fail_close(1)}
        for what, fail in cases.items():
            with self.subTest(what):
                self.start(h.setup()["com"], "HELLO")
                fail()
                run = self.finish()
                self.assert_ended(run, 1)
                self.assert_clean()
                self.assertIn("HELLO.COM was not written (error ", run.console)
                self.assertFalse((self.disk / "HELLO.COM").is_file())

    def test_speed(self):
        # the overlays (8K each) and the 256-byte blocks (X_CGET_LOAD) copied
        # in: how many, and the time at 3.58MHz, all and SLANG.DAT's check
        # (D_CRC, D_ZEROREST)
        overlay, block = self.csym["X_OVERLAY_READ"], self.csym["X_CGET_LOAD"]
        self.write("HELLO.SL", HELLO)
        run = self.slang("HELLO")
        self.assert_ended(run, 0)
        reads, seconds = self.m.msx_count_at(overlay), run.cycles / 3_579_545
        blocks = self.m.msx_count_at(block)
        at = (ctypes.c_ulonglong * 65536)()
        self.m.msx_cycles_at(at)
        k = self.ksym
        check = sum(at[a] for a in [*range(k["D_CRC"], k["D_CRCMAKE"]),
                                    *range(k["D_ZEROREST"], k["D_READ"])]) / 3_579_545
        per_byte = check * 3_579_545 / len(h.setup()["dat"])     # (the check is all of SLANG.DAT)
        print(f"\n[msx] HELLO: {reads} overlay reads, {blocks} blocks read, {seconds:.2f} s at 3.58MHz"
              f" (SLANG.DAT's check {check:.2f} s, {per_byte:.0f} T a byte)")
        # (2026-12-11, SLANG-compiler 113ceb1: 14 reads, 4.99 s; the check
        #  1.89 s a byte at a time (99 T a byte with the 0s), 1.12 s 8 at a
        #  time (59 T), 4.23 s in all; 606 blocks with one copy of the runtime
        #  library (597 of them its), 208 with four, 3.54 s. f5cc04b: SLANG.DAT
        #  67,949 -> 75,602 bytes (libmsx_vdp), the check 1.25 s, 199 blocks,
        #  3.68 s; 10259ca: 212 blocks, 3.71 s. 4.40 s with the runtime before 113ceb1: msx2's SLANGINIT of
        #  113ceb1 links more pieces, and its SLB is bigger)
        self.assertLessEqual(reads, 16)
        self.assertLessEqual(blocks, 230)
        self.assertLess(per_byte, 64)
        self.assertLess(seconds, 4.0)

    def test_a_large_source(self):
        # big_source: compiled, run, and the time it takes
        source = big_source()
        self.assertGreater(len(source), 30000)
        self.write("BIG.SL", source)
        run = self.slang("BIG")
        self.assert_ended(run, 0)
        self.assert_clean()
        blocks = self.m.msx_count_at(self.csym["X_CGET_LOAD"])
        expected = sum((i + i) * 2 for i in range(0, 100, 7)) & 0xFFFF
        self.assertEqual(self.run_com("BIG.COM").console, f"{expected}\n")
        print(f"\n[msx] {len(source)} bytes of text: {blocks} blocks read,"
              f" {run.cycles / 3_579_545:.1f} s at 3.58MHz")
        # (2026-12-11: 1,170 blocks, 24.0 s with one copy of the runtime
        #  library; 594, 23.0 s with four)
        self.assertLessEqual(blocks, 650)
        self.assertLess(run.cycles / 3_579_545, 60)


CLOCK = 3_579_545                       # the MSX's Z80, T-states a second
CTRL, C_KEY, STOP, SHIFT = (6, 0x02), (3, 0x01), (7, 0x10), (6, 0x01)   # (row, bit)
GAP_MAX = 0.35                          # seconds between two looks at the keys, at most


class Stop(h.MsxCli):
    """CTRL+C (or CTRL+STOP) held stops a compile: the compiler runs with
    interrupts off, so CMX's X_SPIN reads the keyboard's matrix before each
    block it reads in, and C_FLOATOP before each FLOAT operation; then
    _TERM 9EH for CTRL+C, 9FH for CTRL+STOP (the codes DOS ends a program
    with when it finds them itself: COMMAND2 says "*** Ctrl-C pressed" or
    "*** Ctrl-STOP pressed"), through the kernel's abort routine
    (docs/msx.md). The compiler prints no stop message."""

    # the compiler's labels in an overlay (OVL_BASE): the one in place then
    OVERLAYS = {"C_PROGRAM": "PG_COMP1", "C_LINK": "PG_COMP2", "C_MAP": "PG_COMP2"}

    def times(self, args, label, symbols=None):
        """SLANG args to its end -> the clock counts at which it reached label
        (an overlay's label: with that overlay in place, CV_OVL; another
        overlay's code is at the same addresses)."""
        self.start(h.setup()["com"], args)
        self.m.msx_watch((symbols or self.csym)[label])
        if label in self.OVERLAYS:
            self.m.msx_watch_if(self.csym["CV_OVL"], self.lay[self.OVERLAYS[label]])
        run = self.finish()
        self.assert_ended(run, 0)
        return self.watched()

    def hold(self, keys, at):
        """From clock count `at` on, keys ((row, bit), ...) held."""
        rows = {}
        for row, bit in keys:
            rows[row] = rows.get(row, 0) | bit
        for row, bits in rows.items():
            self.m.msx_key_from(at, row, bits)

    def stopped(self, args, keys, at):
        """SLANG args with keys held from `at` -> (the run, the clock count of
        the stop)."""
        self.start(h.setup()["com"], args)
        self.hold(keys, at)
        self.m.msx_watch(self.csym["X_SPIN_STOP"])
        run = self.finish()
        stops = self.watched()
        self.assertEqual(len(stops), 1, run.console)
        return run, stops[0]

    def assert_stopped(self, run, keys):
        self.assert_ended(run, 0x9E if C_KEY in keys else 0x9F)
        self.assertEqual(run.console, "SLANG compiler\n")
        self.assertEqual(self.m.msx_segs_given(), 0)
        self.assertEqual(self.m.msx_page_seg(2), 1)
        self.assertEqual(self.m.msx_open_handles(), 0)
        self.assertEqual(self.m.msx_aa() & 0xF0, 0x50, "port AAH's high bits as they were")

    def test_stops_in_each_stage(self):
        # the middle of each stage of SLANG /M BIG: the prescan, the code,
        # the link, the map's text (before NAME.MAP is opened)
        self.write("BIG.SL", big_source())
        marks = [self.times("/M BIG", label)[0] for label in ("C_MAIN", "C_PROGRAM", "C_LINK", "C_MAP")]
        marks.append(self.times("/M BIG", "X_MAPWRITE")[0])
        self.assertEqual(marks, sorted(set(marks)), "the stages in their order")
        for (first, after), keys in zip(zip(marks, marks[1:]), (
                (CTRL, C_KEY), (CTRL, C_KEY), (CTRL, STOP), (CTRL, C_KEY))):
            at = (first + after) // 2
            with self.subTest(at=at, keys=keys):
                for name in ("BIG.COM", "BIG.MAP"):
                    (self.disk / name).unlink(missing_ok=True)
                run, stop = self.stopped("/M BIG", keys, at)
                self.assert_stopped(run, keys)
                self.assertLessEqual(stop - at, GAP_MAX * CLOCK)
                self.assertIsNone(run.file("BIG.COM"))
                self.assertIsNone(run.file("BIG.MAP"))

    def test_the_code_for_each_key(self):
        # CTRL+C: .CTRLC (9EH); CTRL+STOP: .STOP (9FH); both: C is looked at
        # first
        self.write("HELLO.SL", HELLO)
        at = self.times("HELLO", "C_PROGRAM")[0]
        for keys, code in (((CTRL, C_KEY), 0x9E), ((CTRL, STOP), 0x9F), ((CTRL, C_KEY, STOP), 0x9E)):
            with self.subTest(keys=keys):
                (self.disk / "HELLO.COM").unlink(missing_ok=True)     # (made by times)
                run, _ = self.stopped("HELLO", keys, at)
                self.assert_ended(run, code)
                self.assertEqual(run.console, "SLANG compiler\n")
                self.assertIsNone(run.file("HELLO.COM"))

    def test_other_keys_do_not_stop(self):
        self.write("HELLO.SL", HELLO)
        run = self.slang("/M HELLO")
        self.assert_ended(run, 0)
        com, map_text = run.file("HELLO.COM"), run.file("HELLO.MAP")
        for keys in ((CTRL,), (C_KEY,), (STOP,), (SHIFT, C_KEY)):
            with self.subTest(keys=keys):
                self.start(h.setup()["com"], "/M HELLO")
                self.hold(keys, 0)
                run = self.finish()
                self.assert_ended(run, 0)
                self.assertEqual((run.file("HELLO.COM"), run.file("HELLO.MAP")), (com, map_text))

    def test_a_stop_leaves_the_last_outputs(self):
        # NAME.COM and NAME.MAP of a compile before: neither is opened by
        # the one stopped
        self.write("HELLO.SL", HELLO)
        at = self.times("/M HELLO", "C_PROGRAM")[0]
        self.write("HELLO.COM", b"\xC9 an older COM")
        self.write("HELLO.MAP", b"an older map\r\n")
        run, _ = self.stopped("/M HELLO", (CTRL, C_KEY), at)
        self.assert_stopped(run, (CTRL, C_KEY))
        self.assertEqual(run.file("HELLO.COM"), b"\xC9 an older COM")
        self.assertEqual(run.file("HELLO.MAP"), b"an older map\r\n")

    def test_no_look_once_the_map_is_written(self):
        # NAME.MAP is written in one go (X_MAPWRITE reads no block), NAME.COM
        # by the kernel after the compiler: no X_SPIN from the map's file on
        self.write("BIG.SL", big_source())
        looks = self.times("/M BIG", "X_SPIN")
        writing = self.times("/M BIG", "X_MAPWRITE")[0]
        self.assertGreater(len(looks), 300)
        self.assertEqual([t for t in looks if t >= writing], [])

    def test_the_longest_time_between_looks(self):
        # from the compiler's start to the kernel's K_FINISH: the prescan,
        # the code (FLOAT's exact constants: C_FLOATOP looks too), the
        # link, the map; 3.58MHz (2026-12-12: 306 ms the longest over the
        # Next's language tests' sources, /M)
        floats = dict((name, (source, extra)) for name, source, extra in next_sources())
        cases = [("HELLO.SL", HELLO, {}), ("BIG.SL", big_source(), {})]
        for name in ("F1Arithmetic.test_comparisons", "A2Names.test_high_and_low_of_a_later_label"):
            source, extra = floats[name]
            cases.append(("T.SL", crlf(source), extra))
        for file, source, extra in cases:
            with self.subTest(source=source[:40]):
                for extra_name, data in extra.items():
                    self.write(extra_name, data)
                self.write(file, source)
                args = "/M " + file[:-3]
                start = self.times(args, "C_MAIN")[0]
                end = self.times(args, "K_FINISH", self.ksym)[0]
                looks = [t for t in self.times(args, "X_SPIN") if start <= t <= end]
                points = [start] + looks + [end]
                longest = max(b - a for a, b in zip(points, points[1:]))
                self.assertLessEqual(longest, GAP_MAX * CLOCK, f"{longest / CLOCK:.3f} s")

    def test_dos_ending_the_run_while_writing(self):
        # DOS's own abort (CTRL+C in a DOS call) in a _WRITE or the _CLOSE
        # of NAME.MAP or of NAME.COM (also when the map's write was short and
        # the kernel closes it): neither left half written
        self.write("BIG.SL", big_source())
        self.slang("BIG")
        com_writes = self.m.msx_file_writes()
        run = self.slang("/M BIG")
        self.assert_ended(run, 0)
        writes = self.m.msx_file_writes()
        map_writes = writes - com_writes
        self.assertGreater(map_writes, 1)
        # (the n-th _WRITE, a short _WRITE first, the n-th _CLOSE of a file
        # written: the map's is the first, NAME.COM's the second) -> left
        cases = [(1, 0, 0, ()), (map_writes, 0, 0, ()), (writes, 0, 0, ("BIG.MAP",)),
                 (0, 0, 1, ()), (0, 1, 1, ()), (0, 0, 2, ("BIG.MAP",))]
        for nth, short, close, left in cases:
            with self.subTest(write=nth, short=short, close=close):
                for name in ("BIG.COM", "BIG.MAP"):
                    if (self.disk / name).exists():
                        (self.disk / name).unlink()
                self.start(h.setup()["com"], "/M BIG")
                self.m.msx_abort_write(nth)
                self.m.msx_abort_close(close)
                if short:
                    self.m.msx_fail_write(short, 1)
                run = self.finish()
                self.assertEqual((run.result, run.violation, run.code), (1, 0, 0x9E), run.console)
                self.assertEqual(self.m.msx_segs_given(), 0)
                self.assertEqual(self.m.msx_page_seg(2), 1)
                self.assertIsNone(run.file("BIG.COM"))
                self.assertEqual(tuple(n for n in ("BIG.MAP",) if run.file(n) is not None), left)


class Names83(h.MsxCli):
    """MSX-DOS keeps 8.3 of a name and cuts the rest off without a word:
    SLANG MSXSPDRV2 would compile MSXSPDRV.SL into MSXSPDRV.COM. A name, or
    a folder in it, not 8.3 is refused before anything is opened; so is an
    #INCLUDE's or INCLUDE "f",B's (docs/msx.md). The model's files are the
    host's, which keeps long names: a refusal here is the check's."""

    def opens(self):
        return self.m.msx_bdos_calls(0x43) + self.m.msx_bdos_calls(0x44)

    def assert_refused(self, args, shown):
        run = self.slang(args)
        self.assert_ended(run, 1)
        self.assertEqual(run.console, f"SLANG: not an MSX-DOS name (8.3): {shown}\n")
        self.assertEqual(self.opens(), 0, "nothing opened")
        self.assertEqual(self.m.msx_segs_given(), 0)

    def test_names_refused(self):
        for args, shown in (("MSXSPDRV2", "MSXSPDRV2.SL"), ("ABCDEFGHI.SL", "ABCDEFGHI.SL"),
                            ("X.SLAN", "X.SLAN"), ("A.B.SL", "A.B.SL"), ("/M WORKFOLDER\\MAIN", "WORKFOLDER\\MAIN.SL"),
                            ("AB:X", "AB:X.SL"), ("WORK\\", "WORK\\.SL"), ("...\\X", "...\\X.SL")):
            with self.subTest(args):
                if ":" not in shown and "..." not in shown and not shown.endswith("\\.SL"):
                    self.write(shown.replace("\\", "/"), HELLO)    # (there: the model would open it)
                self.assert_refused(args, shown)

    def test_names_taken(self):
        self.write("ABCDEFGH.SL", HELLO)
        self.write("ABCDEFGH.TXT", HELLO)
        self.write("X.S", HELLO)
        self.write("WORK/MAIN.SL", HELLO)
        self.write("HELLO.SL", HELLO)
        for args, com in (("ABCDEFGH", "ABCDEFGH.COM"), ("ABCDEFGH.TXT", "ABCDEFGH.COM"), ("X.S", "X.COM"),
                          ("A:\\WORK\\MAIN", "WORK/MAIN.COM"), ("\\WORK\\MAIN", "WORK/MAIN.COM"),
                          ("WORK\\..\\HELLO", "HELLO.COM"), ("/M .\\HELLO", "HELLO.COM")):
            with self.subTest(args):
                (self.disk / com).unlink(missing_ok=True)
                run = self.slang(args)
                self.assert_ended(run, 0)
                self.assertIsNotNone(run.file(com))

    def test_the_length_at_its_limit(self):
        # 63 characters at most (A_NAME_MAX), never cut off: 64 is refused
        # as it is copied, even when its first 63 would be 8.3
        folders = "\\".join(["ABCDEFGH"] * 6)              # 53 characters
        name63 = folders + "\\ABC\\X.TXT"                  # 63
        self.assertEqual(len(name63), 63)
        self.write(name63.replace("\\", "/"), HELLO)
        run = self.slang(name63)
        self.assert_ended(run, 0)
        self.assertIsNotNone(run.file(name63.replace("\\", "/")[:-4] + ".COM"))
        run = self.slang(name63 + "X")                       # X.TXTX: 64
        self.assert_ended(run, 1)
        self.assertTrue(run.console.startswith("SLANG [/M] NAME[.SL]"), run.console)
        self.assertEqual(self.opens(), 0)
        bare = folders + "\\ABCDEF\\XY"                    # 63, .SL added: 66
        self.assertEqual(len(bare), 63)
        self.write(bare.replace("\\", "/") + ".SL", HELLO)
        run = self.slang(bare)
        self.assert_ended(run, 0)
        self.assertIsNotNone(run.file(bare.replace("\\", "/") + ".COM"))

    def test_includes_refused(self):
        # (the opens: SLANG.DAT and T.SL, and nothing else)
        self.write("T.SL", 'SHOW() BEGIN END;\r\nMAIN() BEGIN SHOW(); END;\r\n')
        self.assert_ended(self.slang("T"), 0)
        alone = self.m.msx_bdos_calls(0x43)
        self.write("PARTPARTS.SL", 'SHOW() BEGIN END;\r\n')
        self.write("PARTS.SL", 'SHOW() BEGIN END;\r\n')
        self.write("DATADATA9.BIN", b"\x01\x02")
        self.write("T.SL", '#INCLUDE "PARTPARTS.SL"\r\nMAIN() BEGIN SHOW(); END;\r\n')
        run = self.slang("T")
        self.assert_ended(run, 1)
        self.assertIn("Line 1: #INCLUDE file not found, too big or nested too deeply", run.console)
        self.assertEqual(self.m.msx_bdos_calls(0x43), alone, "not opened")
        self.write("T.SL", 'MAIN()\r\nBEGIN\r\n#ASM\r\n INCLUDE "DATADATA9.BIN",B\r\n#END\r\nEND;\r\n')
        run = self.slang("T")
        self.assert_ended(run, 1)
        self.assertIn("Line 4: #ASM: the file cannot be included", run.console)
        self.assertEqual(self.m.msx_bdos_calls(0x43), alone, "not opened")
        self.write("T.SL", '#INCLUDE "PARTS.SL"\r\nMAIN() BEGIN SHOW(); END;\r\n')
        run = self.slang("T")
        self.assert_ended(run, 0)


class RuntimeToLabels(h.MsxCli):
    """A runtime piece may use the program's #ASM label (or EQU) by name, as
    slangc links it (!name in the runtime's source): slang's
    examples/MSXSPDRV2.SL, whose SPDRV2_UPDATE reads the program's colour
    table, sprite_color_table (LD DE,!sprite_color_table). Its #ASM writes
    binary numbers as 0b0101."""

    def example(self):
        home = Path(h.libpack.slang_home())
        source = (home / "examples/MSXSPDRV2.SL").read_bytes().decode("latin-1")
        self.write("MSXGRP.LIB", (home / "include/MSXGRP.LIB").read_bytes())
        return crlf(source)

    def test_spdrv2_update_reads_the_programs_table(self):
        self.write("T.SL", self.example())
        run = self.slang("/M T")
        self.assert_ended(run, 0)
        lines = run.file("T.MAP").decode("latin-1").splitlines()
        table = int(next(l.split()[1] for l in lines if l.startswith("L ") and l.endswith(" SPRITE_COLOR_TABLE")), 16)
        start, size = (int(x, 16) for x in next(l.split()[1:3] for l in lines
                                                  if l.startswith("P ") and l.endswith(" SPDRV2_UPDATE")))
        piece = run.file("T.COM")[start - 0x100:start - 0x100 + size]
        self.assertEqual(piece.count(bytes([0x11, table & 0xFF, table >> 8])), 1, f"LD DE,{table:04X}H")

    def test_other_names_are_not_linked(self):
        # the name not defined, or a VAR or a CONST of that name: the runtime
        # links only a function or a #ASM label (or EQU)
        source = self.example().replace("sprite_color_table:", "sprite_colour_table:")
        for name, extra in (("none", ""), ("VAR", "VAR sprite_color_table;\r\n"),
                            ("CONST", "CONST sprite_color_table = 0;\r\n")):
            with self.subTest(name):
                self.write("T.SL", extra + source)
                run = self.slang("T")
                self.assert_ended(run, 1)
                self.assertIn("The runtime needs a function that is not defined", run.console)
                self.assertIsNone(run.file("T.COM"))


def next_sources():
    """The Next's language tests' sources (tests/x1/test_x1_language.py's
    collector)."""
    from x1.test_x1_language import MANUAL, next_sources as collect
    sources = collect()
    sources += [(name, source, {n: d.encode("latin-1") for n, d in extra.items()})
                for name, items in MANUAL.items() for source, extra in items]
    return sources


# "Class.test_name": sources slangc -E msx2 does not build, that need what
# the model does not have (the BIOS), or whose result depends on where a
# label lands (the two layouts are not the same), with why.
NOT_MSX2 = {
    # CODE(<LBL>) runs LBL's address as two bytes of code: slangc's LBL at
    # 01C7H is RST 00H (the program ends at once), ours elsewhere is not
    "A5FromSlang.test_label_addresses_in_code_as_slangc": "the address run as code",
}


def slangc_msx2(source, extra):
    """The source through slangc -E msx2 and the assembler -> the COM."""
    from msx import harness_msx
    tool = harness_msx.slangc()
    if not tool or not tool.is_file():
        raise unittest.SkipTest("slangc not found in $SLANG_HOME")
    with tempfile.TemporaryDirectory(prefix="slangc-msx2-") as work:
        work = Path(work)
        (work / "T.SL").write_bytes(source)
        for name, data in extra.items():
            (work / name).write_bytes(data)
        env = dict(os.environ, DOTNET_ROOT=os.environ.get("DOTNET_ROOT", str(Path.home() / ".dotnet")))
        result = subprocess.run([str(tool), "-E", "msx2", "-o", "T.ASM", "T.SL"], cwd=work, env=env,
                                capture_output=True, text=True)
        if result.returncode:
            raise AssertionError("slangc: " + result.stdout + result.stderr)
        assembler = str(Path(h.build.find_assembler(None)).resolve())
        subprocess.run([assembler, "-i", "T.ASM", "-bin", "T.BIN", "-f"], cwd=work, check=True,
                       capture_output=True)
        return (work / "T.BIN").read_bytes()


def flip(dat, at):
    """dat with a bit of its byte at changed."""
    return dat[:at] + bytes([dat[at] ^ 0x80]) + dat[at + 1:]


def entry(dat, offset, length):
    """SLANG.DAT with its first entry's offset and length changed, and every
    CRC made right for them (the contents' for the bytes now read, the
    table's: tools/build.py make_dat): only the bounds are wrong."""
    data = bytearray(dat)
    data[33:37] = offset.to_bytes(2, "little") + length.to_bytes(2, "little")
    at = int.from_bytes(data[37:40], "little")
    data[40:42] = h.build.crc16(bytes(data[at:at + length])).to_bytes(2, "little")
    table = bytes(data[32:32 + 16 * data[12]])
    data[13:15] = h.build.crc16(table).to_bytes(2, "little")
    return bytes(data)


class SameAsSlangc(h.MsxCli):

    def run_in(self, folder, com, extra):
        """A COM in a fresh folder with the source's files: its console and
        what it left (the inputs and the COM taken away)."""
        folder.mkdir()
        for name, data in extra.items():
            (folder / name).write_bytes(data)
        (folder / "P.COM").write_bytes(com)
        saved, self.disk = self.disk, folder
        try:
            run = self.run_com("P.COM")
        finally:
            self.disk = saved
        files = {p.name: p.read_bytes() for p in folder.iterdir()
                 if p.name != "P.COM" and p.name not in extra}
        return run, files

    def test_the_next_tests_sources(self):
        sources = next_sources()
        passed, skipped = 0, 0
        for n, (name, source, extra) in enumerate(sources):
            with self.subTest(name):
                if name in NOT_MSX2:
                    skipped += 1
                    continue
                source = crlf(source).encode("latin-1")
                extra = {k: crlf(v.decode("latin-1")).encode("latin-1") for k, v in extra.items()}
                for k, data in extra.items():
                    (self.disk / k).write_bytes(data)
                (self.disk / "T.SL").write_bytes(source)
                run = self.slang("T")
                self.assert_ended(run, 0)
                theirs = slangc_msx2(source, extra)
                ours, our_files = self.run_in(self.disk / f"OURS{n}", run.file("T.COM"), extra)
                them, their_files = self.run_in(self.disk / f"THEIRS{n}", theirs, extra)
                # both ended (not out of steps, nothing the model refused)
                self.assertEqual((ours.result, ours.violation), (1, 0), ours.console)
                self.assertEqual((them.result, them.violation), (1, 0), them.console)
                self.assertEqual(ours.code, them.code)
                self.assertEqual(ours.console, them.console)
                self.assertEqual(our_files, their_files)
                passed += 1
        print(f"\n[msx] the Next's sources: {passed} the same as slangc -E msx2, {skipped} not msx2's")
        self.assertEqual(passed + skipped, len(sources))


if __name__ == "__main__":
    unittest.main()
