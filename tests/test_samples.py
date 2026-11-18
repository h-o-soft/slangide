"""Samples (samples/*.SL): each one compiles in the IDE and EXTEND W writes
its NEX. What they show on the screen is checked in CSpect
(docs/emulator-check.md) or on the machine; the model has no ROM font.
"""
import re
import unittest

from harness import ROOT, setup
from test_nex import NexBase, source


def setUpModule():
    setup()


SAMPLES = sorted((ROOT / "samples").glob("*.SL"))


class Samples(NexBase):
    def test_every_sample_writes_its_nex(self):
        self.assertTrue(SAMPLES)
        for path in SAMPLES:
            with self.subTest(sample=path.name):
                self.tearDown()
                self.setUp()
                for name in path.parent.iterdir():
                    if name.suffix.upper() != ".SL":              # the data files (//#PAGE)
                        (self.root / name.name).write_bytes(name.read_bytes())
                nex = path.stem + ".NEX"
                message = self.write(path.read_bytes(), path.name)
                self.assertTrue(message.startswith("Wrote " + nex), message)
                self.assertEqual(self.nex(nex)[:8], b"NextV1.2")

    def test_manual_programs_compile(self):
        # Whole programs shown in the rewritten manual pages (a block with
        # MAIN() and no "..." standing for left-out lines) compile and write
        # their NEX as they stand. README.en.md shows README.md's block
        # (tools/dist.py stops otherwise).
        from test_manual import DONE
        programs = []
        for name in DONE:
            text = (ROOT / "manual" / name).read_text(encoding="utf-8")
            programs += [b for b in re.findall(r"^```\n(.*?)^```$", text, re.M | re.S)
                         if "MAIN()" in b and "..." not in b]
        self.assertTrue(programs)
        for program in programs:
            with self.subTest(program=program[:40]):
                self.tearDown()
                self.setUp()
                data = program.replace("\n", "\r\n").encode("utf-8")   # comments may be Japanese
                message = self.write(data, "HELLO.SL")
                self.assertTrue(message.startswith("Wrote HELLO.NEX ("), message)

    def test_chr_prints_no_zero_byte(self):
        # FMANDEL's PRINT(CHR$(48+I)): the zxn PCHR also drew the 0 high byte.
        # GETLOCADR is LOCY * 32 + LOCX on row 0.
        def column_to(address):
            return b"#ASM\r\n CALL GETLOCADR\r\n LD A,L\r\n LD (0%XH),A\r\n#END\r\n" % address
        body = (b"  LOCATE(0, 0); PRINT(CHR$(65));\r\n" + column_to(0xC000) +
                b"  PRINT(CHR$($4142));\r\n" + column_to(0xC001) +
                b"  PRINT(CHR$(0));\r\n" + column_to(0xC002))
        self.assertEqual(self.write(source(body)), "Wrote HELLO.NEX (2 banks of 16K).")
        self.boot_nex(self.nex())
        self.assertEqual([self.m.nx_phys(0, i) for i in range(3)], [1, 3, 3])

    def test_sound_writes_the_ay(self):
        # what SOUND.SL writes to the first AY in its first frame (its NEX,
        # with frame interrupts). The model keeps the registers and makes no
        # sound; INKEY needs the ROM's key scan, which the model does not
        # have, so the effects and the end are heard on the Next.
        path = ROOT / "samples/SOUND.SL"
        self.assertTrue(self.write(path.read_bytes(), path.name).startswith("Wrote SOUND.NEX"))
        self.boot_nex(self.nex("SOUND.NEX"), run=False)
        self.m.nx_natural_frames(1)
        self.m.nx_run(2_000_000, 0)
        ay = [self.m.nx_ay(0, r) for r in range(11)]
        self.assertEqual(ay[7], 0x38)                                   # tones on, no noise
        self.assertEqual((ay[0] | ay[1] << 8, ay[8]), (209 << 1, 13))   # A: C4, loud
        self.assertEqual((ay[2] | ay[3] << 8, ay[9]), (209 << 2, 8))    # B: C3, quiet
        self.assertEqual(ay[10], 0)                                     # C: no effect


    def test_music_runs_the_arkos_player(self):
        # MUSIC.SL copies the Arkos player (built by slang for E000H) and
        # the song to their addresses and calls PSG_PROC; after a frame the
        # player has written the AY. (It changes its own code as it plays, so
        # only its jump table is compared; INKEY stops the run in the model.)
        for name in ("PSGAKM.BIN", "BGM.AKM", "SE.AKX"):
            (self.root / name).write_bytes((ROOT / "samples" / name).read_bytes())
        path = ROOT / "samples/MUSIC.SL"
        self.assertTrue(self.write(path.read_bytes(), path.name).startswith("Wrote MUSIC.NEX"))
        self.boot_nex(self.nex("MUSIC.NEX"), run=False)
        self.m.nx_natural_frames(1)
        self.m.nx_run(3_000_000, 0)
        player = (ROOT / "samples/PSGAKM.BIN").read_bytes()
        self.assertEqual(bytes(self.m.nx_peek(0xE000 + i) for i in range(0x1E)), player[:0x1E])
        song = (ROOT / "samples/BGM.AKM").read_bytes()
        self.assertEqual(bytes(self.m.nx_peek(0xB000 + i) for i in range(len(song))), song)
        ay = [self.m.nx_ay(0, r) for r in range(11)]
        self.assertEqual(ay[7], 0x38)                       # tones on, no noise
        self.assertTrue(all(ay[r] for r in (8, 9, 10)), ay)   # all three channels sound


if __name__ == "__main__":
    unittest.main()
