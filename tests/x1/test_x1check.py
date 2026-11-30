"""tools/x1check/X1CHECK.ASM (the real machine's check, version 2) runs to
its end on the model, and counts the keys pressed in each step."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from x1.harness_x1 import BUILD, DOWN, NONE, ROOT, TPA_TOP, X1Machine, build, setup
from x1.test_x1_compiler import RUN_STEPS
from x1.test_x1_turbo import TURBO


def setUpModule():
    setup()


class X1Check(X1Machine):

    def com(self):
        # one assembly into a fresh folder: the COM and its symbols together
        #; BUILD/x1check gets a copy (to hand on)
        temp = tempfile.TemporaryDirectory(prefix="x1check-")
        self.addCleanup(temp.cleanup)
        out = Path(temp.name)
        assembler = build.find_assembler(None)
        result = subprocess.run([assembler, "-i", str(ROOT / "tools/x1check/X1CHECK.ASM"),
                                 "-bin", str(out / "X1CHECK.COM"), "-sym", str(out / "X1CHECK.sym"),
                                 "-f", "-gap", "0"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r"(?m)^0 error\(s\)")
        com = (out / "X1CHECK.COM").read_bytes()
        self.sym = build.symbols(out / "X1CHECK.sym")
        (BUILD / "x1check").mkdir(parents=True, exist_ok=True)
        (BUILD / "x1check" / "X1CHECK.COM").write_bytes(com)
        self.assertLess(len(com) + 0x100, 0x2300)            # (below its buffers)
        return com

    def start_check(self, turbo):
        com = self.com()
        self.m.x1_init(TPA_TOP, 1)
        if turbo:
            self.m.x1_turbo(TURBO, 1, 0, 0)
        self.m.x1_vsync(1)
        self.m.x1_vram_fill(0x20, 0x07)
        self.m.x1_disk(str(self.disk).encode())
        self.m.x1_load(0x0100, com, len(com))
        self.m.x1_cmdline(b"")

    def out(self):
        return self.m.x1_console().decode("latin-1")

    def wait_for(self, done, what, steps=200_000_000):
        """Run until done(console output), at most so many steps."""
        while not done(self.out()):
            self.assertGreater(steps, 0, f"no {what} (PC {self.m.x1_reg(0):04X}):\n{self.out()}")
            self.assertEqual(self.m.x1_run(50_000), 0, self.out())
            steps -= 50_000

    def to_go(self, step):
        """Run until that step's window is open."""
        def opened(out):
            at = out.find("\n" + step + " ")
            return at >= 0 and "  GO" in out[at:]
        self.wait_for(opened, f"GO in {step}")

    def finish(self):
        self.assertEqual(self.m.x1_run(RUN_STEPS * 4), 1, f"not back in LSX (PC {self.m.x1_reg(0):04X})")
        out = self.out()
        print("\n" + out)
        self.assertTrue(out.rstrip().endswith("END (PHOTO 2)"))
        return out

    def test_without_keys(self):
        for turbo in (False, True):
            with self.subTest(turbo=turbo):
                self.start_check(turbo)
                out = self.finish()
                self.assertRegex(out, r"2 VSYNC=\d\d\d\r\n")
                self.assertRegex(out, r"3 DI E6 \(NO KEYS\)\r\n  P=\d+ W=0 C=0 R=0 G=-\r\n  K=0\r\n  AN: FF00\r\n")
                self.assertIn("4 EMM SKIP" if not turbo else "4 EMM CPU2=0 DMA=0", out)
                self.assertRegex(out, r"5 CTC0 SKIP" if not turbo else r"5 CTC0 TICKS=1[12]\d FRAMES=120")
                self.assertIn("  GO 5 4 3 2 1 STOP", out)            # (the countdown)

    def test_keys(self):
        # A three times in each step from 6, the model's sub CPU as the
        # machine's (LSX's key interrupt, vector C8H): by E6H in 6 and 7 (the
        # interrupt off), by LSX's handler in 8, in 9 what the sub CPU sends
        # as an interrupt (vector, flags, ASCII) read by IN
        self.start_check(False)
        for step in ("6", "7", "8", "9"):
            self.to_go(step)
            for _ in range(3):
                self.m.x1_key(DOWN, ord("A"))
                self.m.x1_run(150_000)
                self.m.x1_key(NONE, 0)
                self.m.x1_run(150_000)
        out = self.finish()
        for step in ("6 E4 OFF, E6 1/FRAME", "7 E4 OFF, E6 NO PAUSE"):
            self.assertRegex(out, step + r": PRESS A 3\r\n  OFF=01\r\n  GO 5([ *\d]*) STOP\r\n"
                             r"  P=\d+ W=0 C=0 R=0 G=-\r\n  K=3 41 41 41\r\n  AN: FF00 BF41\r\n")
            line = out[out.index(step):].split("\r\n")[2]
            self.assertEqual((line.count("*"), "".join(c for c in line if c.isdigit())), (3, "54321"))   # (live)
        self.assertRegex(out, r"8 E4 ON, BDOS06: PRESS A 3\r\n  ON=01\r\n  GO 5[ AAA\d]* STOP\r\n  K=3 41 41 41\r\n")
        self.assertRegex(out, r"9 E4 ON, DI, READ: PRESS A 3\r\n  ON=01\r\n  \(MAY STOP HERE\)\r\n  GO STOP\r\n"
                         r"  3B=6 C8 BF 41 C8 FF 00\r\n")        # (3 presses, 3 releases;
                                                                      #  the machine: C8 B7 41 C8 F7 00)
        self.assertIn("  ON=01\r\nEND (PHOTO 2)", out)

    def test_off_not_taken(self):
        # the sub CPU takes the E4H, then
        # nothing: no window in 7 (an E6H would be its vector), and when it
        # takes bytes again the C8H alone goes
        self.start_check(False)
        self.wait_for(lambda out: "-- PHOTO 1" in out, "PHOTO 1")   # (before 7's E4H)
        self.m.x1_sub_stuck_after_e4(1)
        self.m.x1_break_at(self.sym["KEYSON"])
        self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_sub_stuck_after_e4(0)
        self.m.x1_sub_stuck(0)
        out = self.finish()
        self.assertRegex(out, r"7 E4 OFF, E6 NO PAUSE: PRESS A 3\r\n  OFF=00\r\n  ON=01\r\n8 ")
        self.assertEqual(self.m.x1_sub_vec(), 0xC8)

    def run_to_keyson(self):
        self.m.x1_break_at(self.sym["KEYSON"])
        self.assertEqual(self.m.x1_run(RUN_STEPS), 3, self.out())
        self.m.x1_break_at(65536)
        self.m.x1_run(1)                                        # (past it)

    def test_the_vector_after_a_restore_not_taken(self):
        # 7's E4H taken, then nothing (its
        # restore not taken either: ON=00); when the sub CPU takes bytes
        # again, 8 sends the vector alone, not a new E4H
        self.start_check(False)
        self.wait_for(lambda out: "-- PHOTO 1" in out, "PHOTO 1")
        self.m.x1_sub_stuck_after_e4(1)
        self.run_to_keyson()                                    # (7's restore: stuck still)
        self.run_to_keyson()                                    # (8's)
        self.m.x1_sub_stuck_after_e4(0)
        self.m.x1_sub_stuck(0)
        out = self.finish()
        self.assertRegex(out, r"7 E4 OFF, E6 NO PAUSE: PRESS A 3\r\n  OFF=00\r\n  ON=00\r\n"
                              r"8 E4 ON, BDOS06: PRESS A 3\r\n  ON=01\r\n")
        self.assertEqual(self.m.x1_sub_vec(), 0xC8)

    def test_no_e6h_after_an_e4h_left_half(self):
        # 8's E4H taken, then nothing: 9 sends
        # no E6H (it would be the vector), the step is skipped
        self.start_check(False)
        self.run_to_keyson()                                    # (8's: the first)
        self.m.x1_sub_stuck_after_e4(1)
        out = self.finish()
        self.assertRegex(out, r"8 E4 ON, BDOS06: PRESS A 3\r\n  ON=00\r\n  SKIP \(SUB CPU\)\r\n9 ")
        self.assertRegex(out, r"9 E4 ON, DI, READ: PRESS A 3\r\n  ON=00\r\n  SKIP \(SUB CPU\)\r\nEND")

    def test_c8h_not_written_in_8(self):
        # the sub CPU takes nothing from 8's
        # E4H on: 8 measures nothing, 9 neither
        self.start_check(False)
        self.run_to_keyson()                                    # (8's: the first)
        self.m.x1_sub_stuck(1)
        out = self.finish()
        self.assertRegex(out, r"8 E4 ON, BDOS06: PRESS A 3\r\n  ON=00\r\n  SKIP \(SUB CPU\)\r\n9 ")
        self.assertRegex(out, r"9 E4 ON, DI, READ: PRESS A 3\r\n  ON=00\r\n  SKIP \(SUB CPU\)\r\nEND")

    def test_c8h_written_but_not_taken_in_8(self):
        # 8's C8H stays in the sub CPU's latch:
        # ON=00, no measuring in 8 or 9
        self.start_check(False)
        self.run_to_keyson()
        self.m.x1_sub_hold_after_e4(1)
        out = self.finish()
        self.assertRegex(out, r"8 E4 ON, BDOS06: PRESS A 3\r\n  ON=00\r\n  SKIP \(SUB CPU\)\r\n9 ")
        self.assertRegex(out, r"9 E4 ON, DI, READ: PRESS A 3\r\n  ON=00\r\n  SKIP \(SUB CPU\)\r\nEND")

    def test_a_vector_written_but_not_taken(self):
        # the 00H stays in the sub CPU's latch:
        # OFF=00, not OFF=01
        self.start_check(False)
        self.wait_for(lambda out: "-- PHOTO 1" in out, "PHOTO 1")
        self.m.x1_sub_hold_after_e4(1)
        out = self.finish()
        self.assertRegex(out, r"7 E4 OFF, E6 NO PAUSE: PRESS A 3\r\n  OFF=00\r\n  ON=00\r\n")

    def test_a_key_as_9_writes_its_e6h(self):
        # the key sent just as 9 writes an E6H:
        # the E6H waits behind the sub CPU's own three bytes, its answer comes
        # after them and is read as an answer, not as the next three
        self.start_check(False)
        self.to_go("9")
        at = self.sym["POLL"] + 13                              # (its OUT (C),A of the E6H)
        self.assertEqual((self.m.x1_peek(at), self.m.x1_peek(at + 1)), (0xED, 0x79))
        self.m.x1_break_at(at)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_key(DOWN, ord("A"))
        self.m.x1_run(300_000)
        self.m.x1_key(NONE, 0)
        out = self.finish()
        self.assertRegex(out, r"  3B=2 C8 BF 41 C8 FF 00\r\n")

if __name__ == "__main__":
    unittest.main()
