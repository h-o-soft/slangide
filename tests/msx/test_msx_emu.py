"""COM files from slangc on openMSX + C-BIOS + Nextor (tests/msx/harness_msx.py):
the ground the MSX command-line compiler will stand on. These check the
machine and the slang runtimes as they are; no IDE code runs here yet.

Skipped without openMSX or the files of tools/msx/setup.py
(docs/msx-emulator.md).
"""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from . import harness_msx as msx

TPA_TOP = 0xD906        # the BDOS entry ((0006H)) on both C-BIOS machines with Nextor

HELLO = r'''
MAIN()
{
    PRINT("TPA ", MEMW[6], /);
}
'''

# Write 16 bytes to a file in a folder (MSX-DOS 2 path), read them back.
FILES = r'''
ARRAY BYTE OUT[15], BYTE BACK[15];
MAIN()
VAR I, N;
{
    FOR I = 0 TO 15 OUT[I] = 'A' + I;
    FOPEN(0, "SUB\\T.DAT", 3);
    FWRITE(0, &OUT[0], 16);
    FCLOSE(0);
    FOPEN(0, "SUB\\T.DAT", 1);
    N = FREAD(0, &BACK[0], 16);
    FCLOSE(0);
    FOR I = 0 TO 15 IF BACK[I] <> OUT[I] THEN { PRINT("DIFF ", I, /); RETURN; }
    PRINT("FILES OK", /);
}
'''

# The PSG driver of libmsx_psg: one tone on channel A for two seconds, then
# stop and give H.TIMI back. Track data: 217, 2 = the mixing (tone on: the
# driver starts a track with tone and noise off, so without it nothing
# sounds), 215 = volume 15, 36 = a tone, 30 = its length in frames, $FE = loop. Header: per channel a priority and
# the track's address (0: none). The wait counts JIFFY (FC9EH, one per
# interrupt): VSYNC() is an empty stub in the MSX runtime. MSXROMADR = $4000
# (as slang's MSX samples have it) puts the code at 4000H: H.TIMI is called
# with the BIOS in page 0, so a driver below 4000H is not there to jump to.
PSG = r'''
CONST ASM MSXROMADR = $4000;
ARRAY BYTE TRACK[5], BYTE SONG[8];
MAIN()
VAR I, T;
{
    TRACK[0] = 217; TRACK[1] = 2;
    TRACK[2] = 215; TRACK[3] = 36; TRACK[4] = 30; TRACK[5] = $FE;
    FOR I = 0 TO 8 SONG[I] = 0;
    MEMW[&SONG[1]] = &TRACK[0];
    PSG_INIT();
    PSG_PLAY(&SONG[0]);
    PRINT("PLAYING", /);
    T = MEMW[$FC9E];
    WHILE MEMW[$FC9E] - T < 120 DO { }
    PSG_STOP();
    PSG_END();
    PRINT("PSG DONE", /);
}
'''


class Programs(unittest.TestCase):
    """Built once for the class; the openMSX runs are per test."""

    @classmethod
    def setUpClass(cls):
        msx.require()
        cls.temp = tempfile.TemporaryDirectory(prefix="slangide-msx-build-")
        cls.addClassCleanup(cls.temp.cleanup)

    def build(self, name, source, env):
        return msx.compile_com(source, env, f"{self.temp.name}/{name}")


class Boot(Programs):
    def test_m1_nextor_boots_on_cbios(self):
        """M1: no real-machine ROM: C-BIOS starts Nextor from the floppy and
        COMMAND2.COM gives the prompt, on the MSX2+ and the turbo R."""
        for machine in (msx.MSX2P, msx.TURBOR):
            with self.subTest(machine=machine):
                session = msx.Session(machine=machine)
                session.screen("boot")
                screen = session.run().screens["boot"]
                self.assertIn("NEXTOR.SYS version 2.13", screen)
                self.assertRegex(screen, r"(?m)^\s*A:.>\s*$")

    def test_m2_msx2_com_and_tpa(self):
        """M2: a COM of slang's msx2 env runs on plain Nextor and returns to
        the prompt; the TPA ends at D905H (the BDOS entry D906H)."""
        com = self.build("hello", HELLO, "msx2")
        for machine in (msx.MSX2P, msx.TURBOR):
            with self.subTest(machine=machine):
                session = msx.Session({"HELLO.COM": com}, machine=machine)
                session.command("HELLO")
                session.screen("after")
                self.assertIn(f"TPA {TPA_TOP}", session.run().screens["after"])

    def test_m3_msx2_files_in_a_folder(self):
        """M3: the msx2 env's file calls (MSX-DOS 2 handles) write and read
        back a file in a folder; the disk has it afterwards."""
        com = self.build("files", FILES, "msx2")
        session = msx.Session({"FILES.COM": com}, folders=["SUB"])
        session.command("FILES")
        session.screen("after")
        result = session.run()
        self.assertIn("FILES OK", result.screens["after"])
        self.assertEqual(result.files["SUB/T.DAT"], bytes(range(ord("A"), ord("A") + 16)))


class Sound(Programs):
    def test_m4_psg_driver_on_nextor(self):
        """M4: libmsx_psg (msxlsx env) plays through H.TIMI under Nextor: the
        mixer turns tone A on, the volume and tone of channel A are set while
        it plays and the volume is 0 after PSG_STOP; PSG_END gives H.TIMI
        back, so the prompt and the next command work. Needs SLANG-compiler
        fba9d20 or later (the driver writes the PSG ports itself and names
        PSG_PROC in @calls); older runtimes, where WRTPSG is the BIOS's 0093H,
        skip it."""
        psg = (Path(msx.libpack.slang_home()) / "runtime/libmsx_psg.asm").read_text(encoding="utf-8", errors="replace")
        if re.search(r"^\s*WRTPSG\s*:?\s+EQU\b", psg, re.I | re.M):
            self.skipTest("the PSG driver of this runtime calls the BIOS (older than SLANG-compiler fba9d20)")
        com = self.build("psg", PSG, "msxlsx")
        session = msx.Session({"PSG.COM": com})
        session.read_bytes("hook_before", "memory", 0xFD9F, 5)
        session.start("PSG")
        session.wait(1)
        session.read_bytes("playing", "PSG regs", 0, 11)
        session.finish(limit=10)
        session.screen("after")
        session.read_bytes("stopped", "PSG regs", 0, 11)
        session.read_bytes("hook_after", "memory", 0xFD9F, 5)
        session.command("DIR /W")
        session.screen("dir")
        result = session.run()
        playing, stopped = result.values["playing"], result.values["stopped"]
        self.assertEqual(playing[7] & 0x01, 0, playing)               # tone A on
        self.assertEqual(playing[8] & 0x0F, 15, playing)              # volume A
        self.assertNotEqual(playing[0] | (playing[1] << 8), 0, playing)   # tone A
        self.assertEqual(stopped[8] & 0x0F, 0, stopped)
        self.assertIn("PSG DONE", result.screens["after"])
        self.assertEqual(result.values["hook_after"], result.values["hook_before"])
        self.assertIn("PSG     .COM", result.screens["dir"])


class Graphics(Programs):
    def test_m5_sprite_driver_sample(self):
        """M5: slang's MSXSPDRV.SL sample (msxlsx env, libmsx_spdrv and
        MSXGRP.LIB) on Nextor: screen 2 with the display on, and the sprite
        attribute table rotated by the driver from one frame to the next."""
        source = (Path(msx.libpack.slang_home()) / "examples/MSXSPDRV.SL").read_text(encoding="latin-1")
        com = self.build("spdrv", source, "msxlsx")
        session = msx.Session({"SPDRV.COM": com})
        session.start("SPDRV")
        session.wait_until("([debug read {VDP regs} 0] & 0x0E) == 2")
        session.wait(1)
        session.read_bytes("vdp", "VDP regs", 0, 2)
        session.read_bytes("sat1", "VRAM", 0x1B00, 20)
        session.wait(0.1)
        session.read_bytes("sat2", "VRAM", 0x1B00, 20)
        result = session.run()
        vdp = result.values["vdp"]
        self.assertEqual(vdp[0] & 0x0E, 0x02, vdp)            # M3: graphic 2
        self.assertEqual(vdp[1] & 0x58, 0x40, vdp)            # display on, not text / multicolour
        self.assertNotEqual(result.values["sat1"], result.values["sat2"])
        self.assertTrue(any(y != 0xD0 for y in result.values["sat1"][::4]), result.values["sat1"])


class Dos2(Programs):
    def probe(self):
        """tests/msx/dos2probe.asm assembled (AILZ80ASM)."""
        work = Path(self.temp.name) / "probe"
        work.mkdir(exist_ok=True)
        shutil.copyfile(Path(__file__).with_name("dos2probe.asm"), work / "P.ASM")
        assembler = str(Path(msx.build.find_assembler(None)).resolve())
        result = subprocess.run([assembler, "-i", "P.ASM", "-bin", "P.COM", "-f"],
                                cwd=work, capture_output=True, text=True)
        if result.returncode or not (work / "P.COM").is_file():
            raise AssertionError("AILZ80ASM: " + result.stdout + result.stderr)
        return (work / "P.COM").read_bytes()

    def test_m6_what_the_command_line_compiler_uses(self):
        """M6: the DOS 2 calls the command-line compiler stands on, on the real
        Nextor: the mapper support through EXTBIO; a user segment put in page
        2 with PUT_P2, _READ into it and _WRITE from it (16K, the bytes kept),
        page 2 given back; PROGRAM names the running COM; _TERM 1 to 31 make
        COMMAND2 say nothing, 32 to 63 say "User error"."""
        data = bytes((i * 7 + (i >> 8)) & 255 for i in range(0x4000))
        for machine in (msx.MSX2P, msx.TURBOR):
            with self.subTest(machine=machine):
                session = msx.Session({"PROBE.COM": self.probe(), "IN.DAT": data}, machine=machine)
                session.command("PROBE")
                session.screen("probe")
                session.command("CLS")
                session.command("PROBE 1")
                session.command("PROBE 31")
                session.command("PROBE 32")
                session.screen("codes")
                result = session.run()
                lines = {}
                for line in result.screens["probe"].splitlines():
                    for item in line.split():
                        if "=" in item:
                            key, _, value = item.partition("=")
                            lines[key] = value
                self.assertNotIn("ERR", lines, result.screens["probe"])
                self.assertGreaterEqual(int(lines["DOS"], 16), 0x0200)
                self.assertGreater(int(lines["FREE"], 16), 0)
                self.assertEqual(lines["READ"], "4000")
                self.assertEqual(lines["WRITE"], "4000")
                self.assertEqual(lines["BACK"], lines["PG2"])
                self.assertNotEqual(lines["SEG"], lines["PG2"])
                self.assertEqual(lines["PROGRAM"].replace("\u00a5", "\\"), "A:\\PROBE.COM")
                self.assertIn("END", result.screens["probe"])
                self.assertEqual(result.files["OUT.DAT"], data)
                codes = result.screens["codes"]
                self.assertNotIn("error 1", codes)
                self.assertNotIn("error 31", codes)
                self.assertIn("User error 32", codes)


class CommandLine(unittest.TestCase):
    """M7: the command-line compiler (host msx, docs/msx.md) on the real DOS:
    SLANG.COM and SLANG.DAT on the disk, SLANG run at the prompt. Its COM is
    the one the MSX-DOS 2 model makes, byte for byte, and runs; an error is
    said and ends at the prompt; a source in a folder with an #INCLUDE there;
    SLANG.COM in another folder, found on the PATH (PROGRAM: SLANG.DAT beside
    it). Skipped as tests/msx/test_msx_cli.py is when the build cannot be made."""

    HELLO = 'MAIN()\r\n{\r\n  PRINT("HELLO MSX", /);\r\n}\r\n'
    MAIN = '#INCLUDE "PART.SL"\r\nMAIN()\r\n{\r\n  SHOW();\r\n}\r\n'
    PART = 'SHOW()\r\n{\r\n  PRINT("FROM PART", /);\r\n}\r\n'
    BAD = 'MAIN()\r\n{\r\n  PRINT(Q);\r\n}\r\n'

    def model_com(self, files, args, name):
        """The COM the model's SLANG makes of the same files."""
        from msx import harness_msxcli
        state = harness_msxcli.setup()
        with tempfile.TemporaryDirectory(prefix="slangide-msx-model-") as disk:
            disk = Path(disk)
            for path, data in files.items():
                (disk / path).parent.mkdir(parents=True, exist_ok=True)
                (disk / path).write_bytes(data.encode("latin-1"))
            (disk / "SLANG.COM").write_bytes(state["com"])
            (disk / "SLANG.DAT").write_bytes(state["dat"])
            m = state["lib"]
            m.msx_init(harness_msxcli.TPA_TOP, harness_msxcli.SEGMENTS, harness_msxcli.FREE)
            m.msx_root(str(disk).encode())
            m.msx_program(b"A:\\SLANG.COM")
            m.msx_load(0x100, state["com"], len(state["com"]))
            m.msx_cmdline(args.encode())
            self.assertEqual(m.msx_run(harness_msxcli.STEPS), 1)
            return (disk / name).read_bytes()

    def test_m7_slang_on_nextor(self):
        msx.require()
        from msx import harness_msxcli
        state = harness_msxcli.setup()
        sources = {"HELLO.SL": self.HELLO, "BAD.SL": self.BAD,
                   "WORK/MAIN.SL": self.MAIN, "WORK/PART.SL": self.PART}
        hello = self.model_com(sources, "HELLO", "HELLO.COM")
        main = self.model_com(sources, "WORK\\MAIN", "WORK/MAIN.COM")
        for machine in (msx.MSX2P, msx.TURBOR):
            with self.subTest(machine=machine):
                files = {name: data.encode("latin-1") for name, data in sources.items()}
                files.update({"SLANG.COM": state["com"], "SLANG.DAT": state["dat"],
                              "BIN/SLANG.COM": state["com"], "BIN/SLANG.DAT": state["dat"]})
                session = msx.Session(files, machine=machine)
                session.command("SLANG HELLO", limit=120)
                session.command("HELLO")
                session.screen("hello")
                session.command("SLANG BAD", limit=120)
                session.screen("bad")
                session.command("SLANG WORK\\MAIN", limit=120)
                session.command("WORK\\MAIN")
                session.screen("folder")
                session.command("DEL SLANG.*")
                session.command("PATH A:\\BIN")
                session.command("SLANG HELLO", limit=120)
                session.screen("path")
                result = session.run(timeout=600)
                self.assertEqual(result.files["HELLO.COM"], hello)
                self.assertEqual(result.files["WORK/MAIN.COM"], main)
                self.assertIn(f"HELLO.COM: {len(hello)} bytes", result.screens["hello"])
                self.assertIn("HELLO MSX", result.screens["hello"])
                self.assertIn("Line 3: Undefined name", result.screens["bad"])
                self.assertIn("Compile failed: 1 error(s).", result.screens["bad"])
                self.assertNotIn("BAD.COM", result.files)
                self.assertIn("FROM PART", result.screens["folder"])
                self.assertIn(f"HELLO.COM: {len(hello)} bytes", result.screens["path"])

    @staticmethod
    def prompt_again(session):
        """After a stop: the keys were still held when DOS took the keyboard
        again (a "c" or ^C typed at the prompt, as on a real MSX): Enter, and
        the prompt."""
        session.wait(1)
        session.start("")
        session.finish(limit=30)

    def test_m8_ctrl_c_stops_a_compile(self):
        """CTRL+C (or CTRL+STOP) held on the keyboard's matrix stops SLANG in
        the middle of a compile: it ends with DOS's own codes for them, and
        COMMAND2 says "*** Ctrl-C pressed" or "*** Ctrl-STOP pressed" (as
        when DOS finds the keys itself); no NAME.COM or NAME.MAP, the last ones left as they were,
        and everything given back (SLANG compiles again and again after
        it). The compiler runs with interrupts off: DOS and the BIOS read no
        key while it works (docs/msx.md). C-BIOS does not turn CTRL+C into
        ^C, so here it is always the compiler that finds the keys. COMMAND2
        prints its message once it has read itself in again from the floppy
        (SLANG used all of the TPA): about 140 frames after the key press
        (2026-12-14), at most 240 here. The model test
        Stop.test_stops_in_each_stage checks that the compile stops within
        0.35 s. A compile not stopped goes on for half a minute and prints
        "BIG.COM: ..."."""
        msx.require()
        from msx import harness_msxcli
        from msx.test_msx_cli import big_source
        state = harness_msxcli.setup()
        hello_map = self.model_com({"HELLO.SL": self.HELLO}, "/M HELLO", "HELLO.MAP")
        hello = self.model_com({"HELLO.SL": self.HELLO}, "HELLO", "HELLO.COM")
        files = {"SLANG.COM": state["com"], "SLANG.DAT": state["dat"],
                 "HELLO.SL": self.HELLO.encode("latin-1"), "BIG.SL": big_source().encode("latin-1")}
        session = msx.Session(files)
        title = '[string first "SLANG compiler" [screen]] >= 0'
        says = {(3, 0x01): "*** Ctrl-C pressed", (7, 0x10): "*** Ctrl-STOP pressed"}
        # (row, bits) held, the frames after the title: the prescan, the
        # code; then HELLO /M made whole, and stopped: it stays as it was
        stops = [("big1", "SLANG /M BIG", (3, 0x01), 180), ("big2", "SLANG /M BIG", (3, 0x01), 720),
                 ("big3", "SLANG /M BIG", (7, 0x10), 900)]
        for name, command, key, frames in stops:
            session.command("CLS")
            session.start(command)
            session.mark(name + "t", title, limit=30)
            session.wait_ticks(name + "t", frames, limit=60)
            session.key(6, 0x02, True)
            session.key(*key, True)
            session.mark(name + "p", "1")
            session.mark(name + "s", f'[string first "{says[key]}" [screen]] >= 0', limit=10)
            session.key(*key, False)
            session.key(6, 0x02, False)
            session.frame_of(name + "p")
            session.frame_of(name + "s")
            session.screen(name)
            self.prompt_again(session)
        session.command("SLANG /M HELLO", limit=120)
        session.command("CLS")
        session.start("SLANG /M HELLO")
        session.mark("hellot", title, limit=30)
        session.wait_ticks("hellot", 30, limit=30)
        session.key(6, 0x02, True)
        session.key(3, 0x01, True)
        session.mark("hellos", f'[string first "{says[3, 0x01]}" [screen]] >= 0', limit=10)
        session.key(3, 0x01, False)
        session.key(6, 0x02, False)
        session.screen("hellostop")
        self.prompt_again(session)
        session.command("COPY HELLO.COM KEPT.COM")
        session.command("COPY HELLO.MAP KEPT.MAP")
        for i in range(3):
            session.command("SLANG HELLO", limit=120)
        session.command("HELLO")
        session.screen("again")
        result = session.run(timeout=900)
        print("\n[msx] frames from key press to COMMAND2 message:",
              [result.values[name + "s"] - result.values[name + "p"] for name, _, _, _ in stops])
        for name, _, key, _ in stops:
            with self.subTest(name=name):
                self.assertIn(says[key], result.screens[name])
                self.assertNotIn("Compile stopped", result.screens[name])
                self.assertNotIn("BIG.COM:", result.screens[name])
                self.assertLessEqual(result.values[name + "s"] - result.values[name + "p"], 240)
        self.assertNotIn("BIG.COM", result.files)
        self.assertNotIn("BIG.MAP", result.files)
        self.assertIn("*** Ctrl-C pressed", result.screens["hellostop"])
        self.assertEqual(result.files["KEPT.MAP"], hello_map)    # as they were right after the stop
        self.assertEqual(result.files["KEPT.COM"], hello)
        self.assertIn(f"HELLO.COM: {len(hello)} bytes", result.screens["again"])
        self.assertIn("HELLO MSX", result.screens["again"])

    def test_m9_names_not_8_3_refused(self):
        """MSX-DOS cuts a name off at 8.3 without a word: SLANG MSXSPDRV2 with
        only MSXSPDRV.SL there would compile it into MSXSPDRV.COM (and say
        MSXSPDRV2.COM). SLANG refuses the name before it opens anything;
        SLANG MSXSPDRV then compiles (docs/msx.md)."""
        msx.require()
        from msx import harness_msxcli
        state = harness_msxcli.setup()
        session = msx.Session({"SLANG.COM": state["com"], "SLANG.DAT": state["dat"],
                               "MSXSPDRV.SL": self.HELLO.encode("latin-1")})
        session.command("SLANG MSXSPDRV2", limit=120)
        session.screen("long")
        session.command("DIR MSXSPDRV.*")
        session.screen("dir")
        session.command("SLANG MSXSPDRV", limit=120)
        session.screen("short")
        result = session.run(timeout=300)
        flat = "".join(line[1:].rstrip() for line in result.screens["long"].split("\n"))   # (40 columns: wrapped)
        self.assertIn("SLANG: not an MSX-DOS name (8.3): MSXSPDRV2.SL", flat)
        self.assertNotIn("MSXSPDRV COM", result.screens["dir"])
        self.assertIn("MSXSPDRV.COM:", result.screens["short"])
        self.assertIn("MSXSPDRV.COM", result.files)


if __name__ == "__main__":
    unittest.main()
