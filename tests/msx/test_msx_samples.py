"""The MSX samples (samples-msx/, docs/msx.md) with the command-line compiler
(host msx). MSX editors show ASCII only, so the comments are in English and
the samples are ASCII with CR LF. The copies of slang's examples have slang's
code byte for byte, each sample compiles with SLANG.COM, and on openMSX
(C-BIOS MSX2+ and Nextor) they run, take their keys and end, DEMO.BAT
included, and the keys pressed in them stay out of the subsequent DOS prompt.

Skipped without openMSX (docs/msx-emulator.md), slangc, or a runtime accepted
by tools/build.py's check_msx_runtime (SLANG-compiler d0a2b10).
"""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # tests/ (sample_code), also as tests.msx...
from sample_code import code_only  # noqa: E402
from . import harness_msx as msx  # noqa: E402
from . import harness_msxcli as cli  # noqa: E402

SAMPLES = msx.ROOT / "samples-msx"
# Copies of SLANG-compiler d0a2b10's examples/ and include/, with CR LF and
# the comments in English (samples-msx/README.md names them): name ->
# (slang's path, sha256 of slang's file, sha256 of its code_only()).
# MSXSPDRV2.SL is MSXSPDR2.SL here: MSX-DOS truncates the characters after the
# eighth, which would make it MSXSPDRV.SL.
ORIGINALS = {
    "MSX2VDP.SL": ("examples/MSX2VDP.SL",
                   "13c14cb60e21a51b9ee283373ab658d91b2268ffc763db57b0749d97af72532c",
                   "163d0ba0d3354ebdd584ad6828cd59bee19f646d5e70ac540be83663a7f8785c"),
    "MSX2PIC.SL": ("examples/MSX2PIC.SL",
                   "eaf871b12c07f96c0bdecbebffcea36a6ac0ba91935525a8b7a80d56be5ca8a3",
                   "57d4b575ac8c452152083d24aee3f1784dc54dbdeda0332cec847232ab896849"),
    "MSXSPDRV.SL": ("examples/MSXSPDRV.SL",
                    "664633a2ba0d54a874e65163ff34c3795c06897287605339f048300114d73da1",
                    "4e9b572ad16369b19ce467caad0bcb1bd7bb1990b64298ef65326ca06d596b65"),
    "MSXSPDR2.SL": ("examples/MSXSPDRV2.SL",
                    "57421870de323dee4da1b7c961328ef14bada445bbc1a37dd2c5780ccbef1153",
                    "d94fca642bb223d43c4f7f52a6f61e3bc760234ad6eb1c93001871966b314f5b"),
    "MSXGRP.LIB": ("include/MSXGRP.LIB",
                   "6c9f18645dcbdbb09224e209e7c0fd195d8f5402bd49fe7cd5f87f551fe52916",
                   "012fb04303a4cb1f65e914495b143618a259759e39897389e15b942a1083373b"),
}
# The line added to MSXSPDRV.SL and MSXSPDR2.SL (slang's never end: SPACE
# ends them here), as code_only() gives it
EXIT = b"        IF STRIG(0) THEN EXIT;      //"
ADDED = {"MSXSPDRV.SL": EXIT, "MSXSPDR2.SL": EXIT}
SOURCES = ("MSX2VDP", "MSX2PIC", "MSXSPDRV", "MSX2SND", "MSXSPDR2")


def as_original(name, code):
    """code_only's bytes with the line ADDED to NAME taken out (it must be
    there once)."""
    lines = code.split(b"\n")
    if name in ADDED:
        hits = [i for i, line in enumerate(lines) if line == ADDED[name]]
        if len(hits) != 1:
            raise AssertionError(f"{name}: the added line found {len(hits)} times")
        del lines[hits[0]]
    return b"\n".join(lines)


def sample_files():
    """samples-msx/'s files: name -> bytes."""
    return {p.name: p.read_bytes() for p in sorted(SAMPLES.iterdir()) if p.is_file() and p.name != "README.md"}


class Samples(unittest.TestCase):

    def test_ascii_and_crlf(self):
        """Every byte of the sources, MSXGRP.LIB and DEMO.BAT is printable
        ASCII, TAB, CR or LF (the comments are in English); every line ends
        in CR LF and is no longer than the compiler's 255 bytes."""
        for path in sorted(SAMPLES.iterdir()):
            if path.suffix.upper() not in (".SL", ".LIB", ".BAT"):
                continue
            data = path.read_bytes()
            with self.subTest(path.name):
                bad = [i for i, b in enumerate(data) if not (32 <= b < 127 or b in (9, 10, 13))]
                self.assertEqual(bad, [], f"not ASCII at {bad[:5]}")
                self.assertTrue(data.endswith(b"\r\n"))
                self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
                self.assertEqual(data.count(b"\r"), data.count(b"\r\n"))
                long = [n for n, line in enumerate(data.split(b"\r\n"), 1) if len(line) > 255]
                self.assertEqual(long, [], "longer than the compiler's 255 bytes")

    def test_the_code_is_slangs(self):
        """With the comments taken away (code_only) and the added line taken
        out, each copy hashes to what slang's file did: the code is slang's,
        byte for byte (no SLANG checkout needed)."""
        for name, (_, _, code) in ORIGINALS.items():
            with self.subTest(name):
                self.assertEqual(hashlib.sha256(as_original(name, code_only((SAMPLES / name).read_bytes()))).hexdigest(),
                                 code)

    def test_a_changed_copy_is_seen(self):
        """The control: a character of code changed, or the added line not
        there, is seen."""
        data = (SAMPLES / "MSXSPDRV.SL").read_bytes()
        self.assertNotEqual(as_original("MSXSPDRV.SL", code_only(data.replace(b"SPATR[0]=100;", b"SPATR[0]=101;"))),
                            as_original("MSXSPDRV.SL", code_only(data)))
        with self.assertRaisesRegex(AssertionError, "found 0 times"):
            as_original("MSXSPDRV.SL", code_only(data.replace(b"IF STRIG(0) THEN EXIT;", b"")))

    def test_the_originals(self):
        """The README names each copy's original with its sha256; and when
        $SLANG_HOME is SLANG-compiler d0a2b10's (the base), its files are
        those."""
        readme = (SAMPLES / "README.md").read_text(encoding="utf-8")
        home = Path(msx.libpack.slang_home())
        for name, (path, whole, code) in ORIGINALS.items():
            with self.subTest(name):
                self.assertRegex(readme, rf"\| `{re.escape(name)}` \| `{re.escape(path)}` \| `{whole}` \|")
                theirs = home / path
                if theirs.is_file() and hashlib.sha256(theirs.read_bytes()).hexdigest() == whole:
                    self.assertEqual(hashlib.sha256(code_only(theirs.read_bytes())).hexdigest(), code)

    def test_git_keeps_the_bytes(self):
        """.gitattributes: Git never changes the samples' line ends."""
        for name in ("MSX2SND.SL", "MSXGRP.LIB", "DEMO.BAT"):
            out = subprocess.run(["git", "check-attr", "text", f"samples-msx/{name}"], cwd=msx.ROOT,
                                 capture_output=True, text=True)
            if out.returncode:
                self.skipTest("not a Git checkout")
            self.assertTrue(out.stdout.strip().endswith("text: unset"), out.stdout)

    def test_names_fit_msx_dos(self):
        """Every file's name is 8.3 (MSX-DOS cuts a longer one off: slang's
        MSXSPDRV2.SL would be MSXSPDRV.SL there)."""
        for path in SAMPLES.iterdir():
            if path.name != "README.md":
                base, _, ext = path.name.partition(".")
                self.assertTrue(len(base) <= 8 and len(ext) <= 3, path.name)

    def test_the_picture_is_a_screen5_bsave(self):
        """PIC.SC5 (tools/msx/make_pic.py's trial picture, or any other put in
        its place): BSAVE's form, FEH, start 0, an end in page 0 of SCREEN 5,
        the bytes up to it."""
        data = (SAMPLES / "PIC.SC5").read_bytes()
        start, end = int.from_bytes(data[1:3], "little"), int.from_bytes(data[3:5], "little")
        self.assertEqual((data[0], start), (0xFE, 0))
        self.assertLessEqual(end, 0x7FFF)
        self.assertGreaterEqual(len(data), 7 + end + 1 - start)

    def test_each_compiles(self):
        """Each sample, in a folder with the others (MSXGRP.LIB beside it),
        is made into a COM by SLANG.COM."""
        for name in SOURCES:
            with self.subTest(name):
                com = cli.compile_com(sample_files(), name)
                self.assertGreater(len(com), 1000)


class SamplesRun(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        msx.require()
        cli.setup()
        cls.temp = tempfile.TemporaryDirectory(prefix="slangide-msx-samples-")
        cls.addClassCleanup(cls.temp.cleanup)

    def test_sound_sample(self):
        """MSX2SND.SL: the scale at volume 12 on channel A; SPACE plays the
        effect (volume 15) over it; RETURN ends it, silent, H.TIMI (FD9FH)
        given back. The same PSG registers at the same frames with slangc's
        COM, but for the effect's note (when it starts is the program's
        loop's)."""
        source = (SAMPLES / "MSX2SND.SL").read_bytes().decode("utf-8")
        work = Path(self.temp.name) / "snd"
        coms = {"slangc": msx.compile_com(source.encode("utf-8").decode("latin-1"), "msx2", work),
                "ours": cli.compile_com(sample_files(), "MSX2SND")}
        results = {}
        for who, com in coms.items():
            s = msx.Session({"T.COM": com})
            s.read_bytes("hook_before", "memory", 0xFD9F, 5)
            s.start("T")
            s.mark("scale", "([debug read {PSG regs} 8] & 0x0F) == 12")
            s.wait_ticks("scale", 20)
            s.read_bytes("scale", "PSG regs", 0, 14)
            s.key(8, 0x01, True)
            s.wait_ticks("scale", 24)
            s.key(8, 0x01, False)
            s.wait_ticks("scale", 30)
            s.read_bytes("effect", "PSG regs", 0, 14)
            s.wait_ticks("scale", 90)
            s.read_bytes("after_effect", "PSG regs", 0, 14)
            s.type("\r")
            s.finish()
            s.read_bytes("stopped", "PSG regs", 0, 14)
            s.read_bytes("hook_after", "memory", 0xFD9F, 5)
            results[who] = {k: bytes(v) for k, v in s.run(timeout=300).values.items()}
        # the effect starts when the program's loop sees SPACE (STRIG(0)): the
        # two compilers' loops may see it a frame apart, so which of its notes
        # sounds at a frame can differ; the rest moves with the interrupt
        for name in ("scale", "after_effect", "stopped", "hook_after"):
            self.assertEqual(results["slangc"][name], results["ours"][name], name)
        for who in coms:
            self.assertEqual(results[who]["effect"][8] & 0x0F, 15, f"{who}: the effect")
            self.assertEqual(results[who]["effect"][7], results["slangc"]["scale"][7], f"{who}: the mixing")
        ours = results["ours"]
        self.assertEqual(ours["scale"][7] & 0x01, 0, "tone A on")
        self.assertEqual(ours["after_effect"][8] & 0x0F, 12, "the scale again")
        self.assertEqual(ours["stopped"][8] & 0x0F, 0)
        self.assertEqual(ours["hook_after"], ours["hook_before"])

    def test_sprites_after_the_vdp_sample(self):
        """MSX2VDP turns the sprites off (R#8's SPD) to draw; at its end the
        runtime puts R#8 and RG8SAV back as the program found them
        (SLANG-compiler 10259ca), so MSXSPDRV run after it in the same DOS
        shows its sprites."""
        coms = {name: cli.compile_com(sample_files(), name) for name in ("MSX2VDP", "MSXSPDRV")}
        s = msx.Session({"V.COM": coms["MSX2VDP"], "S.COM": coms["MSXSPDRV"]})
        s.read_bytes("r8_before", "VDP regs", 8, 1)
        s.start("V")
        s.mark("scroll", "[debug read {VDP regs} 23] != 0")
        s.wait_ticks("scroll", 10)
        s.read_bytes("r8_drawing", "VDP regs", 8, 1)
        s.type(" ")
        s.finish()
        s.read_bytes("r8_after", "VDP regs", 8, 1)
        s.peek16("rg8sav_after", 0xFFE7)
        s.start("S")
        s.mark("flip", "[debug read {VDP regs} 5] == 0x37")
        s.wait_ticks("flip", 20)
        s.read_bytes("r8_sprites", "VDP regs", 8, 1)
        r = s.run(timeout=300)
        v = r.values
        self.assertEqual(v["r8_drawing"][0] & 0x02, 0x02, "off while drawing")
        self.assertEqual(v["r8_after"][0] & 0x02, 0, "on again after it")
        self.assertEqual(v["rg8sav_after"] & 0x02, 0)
        self.assertEqual(v["r8_sprites"][0] & 0x02, 0, "MSXSPDRV's sprites shown")

    def test_keys_pressed_in_a_program_stay_there(self):
        """MSXSPDRV reads the keys with STICK and STRIG, from the keyboard
        itself; the BIOS's interrupt still puts each key in its key buffer.
        At the end the runtime empties the buffer (MSX2RESTORE, SLANG-compiler
        d0a2b10), so the up key pressed while it ran does not reach COMMAND2:
        the prompt after it is empty. Before, COMMAND2 read the keys left there
        and went back in its history (S or VER at the prompt). The control: the
        up key pressed at that prompt does go back in the history (S)."""
        com = cli.compile_com(sample_files(), "MSXSPDRV")
        s = msx.Session({"S.COM": com})
        s.command("VER")
        s.start("S")
        s.mark("flip", "[debug read {VDP regs} 5] == 0x37")
        for n in range(3):
            s.wait_ticks("flip", 30 + 20 * n)
            s.key(8, 0x20, True)
            s.wait_ticks("flip", 40 + 20 * n)
            s.key(8, 0x20, False)
        s.wait_ticks("flip", 100)
        s.peek16("left", 0xF3F8)                 # PUTPNT
        s.peek16("read", 0xF3FA)                 # GETPNT
        s.key(8, 0x01, True)                     # SPACE: STRIG(0)
        s.wait_ticks("flip", 106)
        s.key(8, 0x01, False)
        # back on the text screen with COMMAND2's prompt, then a second for
        # COMMAND2 to read what is in the buffer
        s.wait_until("([debug read {VDP regs} 0] & 0x0E) == 0 && [regexp {^[A-Z]:.*>} [last_line]]")
        s.wait(1)
        s.screen("after")
        s.key(8, 0x20, True)
        s.wait(0.2)
        s.key(8, 0x20, False)
        s.wait(1)
        s.screen("control")
        r = s.run(timeout=300)
        self.assertNotEqual(r.values["left"], r.values["read"], "the up keys are in the buffer while it runs")
        last = [line.strip() for line in r.screens["after"].split("\n") if line.strip()][-1]
        self.assertRegex(last, r"^[A-Z]:.*>$", "the prompt after the program is empty")
        last = [line.strip() for line in r.screens["control"].split("\n") if line.strip()][-1]
        self.assertRegex(last, r"^[A-Z]:.*>S$", "the up key at the prompt goes back in the history")

    def test_demo(self):
        """DEMO.BAT on Nextor: SLANG compiles each sample there and runs it;
        each takes its key (SPACE, RETURN, a key, a key, SPACE) and the batch ends
        with DEMO DONE at the prompt, on the text screen, H.TIMI given back.
        (MSX2VDP draws with the sprites off; that the runtime turns them on
        again at its end is test_sprites_after_the_vdp_sample's.)"""
        picture = (SAMPLES / "PIC.SC5").read_bytes()
        build = cli.setup()
        files = {**sample_files(), "SLANG.COM": build["com"], "SLANG.DAT": build["dat"]}
        s = msx.Session(files)
        s.read_bytes("hook_before", "memory", 0xFD9F, 5)
        s.start("DEMO")
        s.mark("spr", "[debug read {VDP regs} 5] == 0x37", limit=300)
        s.wait_ticks("spr", 30)
        s.read_bytes("spr_r8", "VDP regs", 8, 1)
        s.key(8, 0x01, True)
        s.wait_ticks("spr", 40)
        s.key(8, 0x01, False)
        s.mark("snd", "[string match {*RETURN: END*} [screen]]", limit=300)
        s.wait_ticks("snd", 60)
        s.read_bytes("snd_psg", "PSG regs", 0, 14)
        s.type("\r")
        s.mark("pic", f"[debug read VRAM 0x69FF] == {picture[7 + 0x69FF]} && ([debug read {{VDP regs}} 0] & 0x0E) == 6",
               limit=300)
        s.wait_ticks("pic", 30)
        s.read_block("pic_vram", "VRAM", 0, 0x6A00)
        s.type(" ")
        s.mark("vdp", "[debug read {VDP regs} 23] != 0", limit=300)
        s.wait_ticks("vdp", 30)
        s.read_bytes("vdp_regs", "VDP regs", 0, 32)
        s.type(" ")
        # MSXSPDR2: compiled (its line on the text screen), then in SCREEN 5
        s.mark("spr2c", "[string match {*MSXSPDR2.COM:*} [screen]]", limit=300)
        s.mark("spr2", "([debug read {VDP regs} 0] & 0x0E) == 0x06", limit=60)
        s.wait_ticks("spr2", 30)
        s.read_bytes("spr2_r8", "VDP regs", 8, 1)
        s.read_block("spr2_colour", "VRAM", 0x7000, 0x10)
        s.key(8, 0x01, True)
        s.wait_ticks("spr2", 40)
        s.key(8, 0x01, False)
        s.wait_until("[string match {*DEMO DONE*} [screen]]", limit=300)
        s.finish(limit=30)
        s.screen("end")
        s.read_bytes("regs_end", "VDP regs", 0, 32)
        s.read_bytes("hook_after", "memory", 0xFD9F, 5)
        r = s.run(timeout=900)
        v = {k: bytes(x) for k, x in r.values.items()}
        self.assertEqual(v["spr_r8"][0] & 0x02, 0, "MSXSPDRV: sprites shown (R#8's SPD off)")
        self.assertEqual(v["vdp_regs"][0] & 0x0E, 0x06, "MSX2VDP: SCREEN 5")
        self.assertEqual(v["pic_vram"], picture[7:7 + 0x6A00], "MSX2PIC: the picture")
        self.assertEqual(v["snd_psg"][8] & 0x0F, 12, "MSX2SND: the scale")
        self.assertEqual(v["spr2_r8"][0] & 0x02, 0, "MSXSPDR2: sprites shown")
        self.assertNotEqual(v["spr2_colour"], bytes(16), "MSXSPDR2: a colour row from sprite_color_table")
        self.assertIn("DEMO DONE", r.screens["end"])
        self.assertEqual(v["regs_end"][0] & 0x0E, 0, "the text screen")
        self.assertEqual(v["hook_after"], v["hook_before"])


if __name__ == "__main__":
    unittest.main()
