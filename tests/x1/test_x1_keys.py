"""x1 host: the sub CPU's key interrupt (src/x1/kernel/KEYS.ASM
K_KEYSOFF, K_KEYSON). The model's sub CPU is the machine's (x1machine.c):
LSX's vector C8H; with it, a change of the key waits as an interrupt and
the sub CPU takes no command until it is read. The IDE has it off (E4H
00H) while it runs, on (C8H) for a run and back in LSX."""
import unittest

from x1.harness_x1 import DOWN, NONE, TPA_TOP, X1Machine, setup
from x1.test_x1_compiler import COMPILE_STEPS, RUN_STEPS, crlf, slangc_com
from x1.test_x1_run import X1Run
from x1.test_x1_turbo import TURBO

LSX_KEYVEC = 0xC8
NOKEYS = "SLANGIDE: the keyboard (sub CPU) does not answer."
KEYSLOST = "SLANGIDE: LSX's keys could not be set again; turn the power off and on."
HANG = crlf("MAIN()\nBEGIN\n  WHILE 1 [ ];\nEND;\n")
HELLO = crlf('MAIN()\nBEGIN\n  PRINT("HELLO", /);\nEND;\n')
WAIT = crlf('MAIN()\nBEGIN\n  WHILE INKEY(0) == 0 [ ];\n  PRINT("GOT", /);\nEND;\n')


def setUpModule():
    setup()


class Start(X1Machine):

    def test_off_while_the_ide_runs(self):
        self.start()
        self.assertEqual(self.m.x1_sub_vec(), LSX_KEYVEC)      # (LSX's, as the model starts)
        self.to_key_wait()
        self.assertEqual(self.m.x1_sub_vec(), 0)

    def test_on_again_back_in_lsx(self):
        self.start()
        self.key(ord("Q"))
        self.run_to_lsx()
        self.assertEqual(self.m.x1_sub_vec(), LSX_KEYVEC)

    def test_a_change_the_sub_cpu_began_to_send(self):
        # a key let go as the IDE starts (its RETURN, say): the sub CPU sends
        # it as an interrupt while the IDE has interrupts off; K_KEYSOFF lets
        # LSX's handler take it, then the E4H goes
        self.start()
        self.m.x1_break_at(self.ksym["K_KEYSOFF"])
        self.assertEqual(self.m.x1_run(1_000_000), 3)
        self.m.x1_break_at(65536)
        ints = self.m.x1_sub_ints()
        self.m.x1_key(DOWN, 13)                                 # (interrupts off: it waits)
        self.assertEqual(self.m.x1_run(1), 0)
        self.assertEqual(self.m.x1_sub_ints(), ints)
        self.m.x1_key(NONE, 0)                                  # (let go: maybe one more)
        self.to_key_wait()
        self.assertGreater(self.m.x1_sub_ints(), ints)          # (taken by LSX's handler)
        self.assertEqual(self.m.x1_sub_vec(), 0)
        self.key(ord("a"))                                      # (and keys are read)
        self.to_key_wait()

    def test_a_key_just_before_the_e4h(self):
        # a change of the key the sub CPU sends
        # just as K_KEYSOFF writes the E4H: the E4H waits in its latch, LSX's
        # handler takes the key, then the sub CPU takes the E4H and the 00H
        self.start()
        at = self.ksym["KB_OUT"] + 10                           # (its OUT (C),A)
        self.assertEqual((self.m.x1_peek(at), self.m.x1_peek(at + 1)), (0xED, 0x79))
        self.m.x1_break_at(at)
        self.assertEqual(self.m.x1_run(1_000_000), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_reg(2) >> 8, 0xE4)          # (K_KEYSOFF's E4H)
        ints = self.m.x1_sub_ints()
        self.m.x1_key(DOWN, 13)
        self.assertEqual(self.m.x1_run(1), 0)                   # (the key sent; the E4H written)
        self.m.x1_key(NONE, 0)
        self.to_key_wait()
        self.assertGreater(self.m.x1_sub_ints(), ints)
        self.assertEqual(self.m.x1_sub_vec(), 0)
        self.key(ord("a"))
        self.to_key_wait()

    def test_a_sub_cpu_that_takes_nothing(self):
        self.start()
        self.m.x1_sub_stuck(1)
        self.run_to_lsx()
        self.assertIn(NOKEYS, self.console())
        self.assertNotIn(KEYSLOST, self.console())              # (nothing was changed)
        self.assertEqual(self.m.x1_sub_vec(), LSX_KEYVEC)

    def test_keys_not_given_back_on_quitting(self):
        # the sub CPU takes nothing as the IDE
        # ends (ESC Q): said, the vector still 00H
        self.start()
        self.to_key_wait()
        self.m.x1_key(DOWN, ord("Q"))
        self.m.x1_break_at(self.ksym["K_ABORT_RESTORE"])
        self.assertEqual(self.m.x1_run(20_000_000), 3)
        self.m.x1_break_at(65536)
        self.m.x1_key(NONE, 0)
        self.m.x1_sub_stuck(1)
        self.run_to_lsx()
        self.assertIn(KEYSLOST, self.console())
        self.assertEqual(self.m.x1_sub_vec(), 0)

    def test_stuck_between_the_e4h_and_its_vector(self):
        # E4H taken, then nothing until K_ABORT_RESTORE: there
        # the vector alone goes (an E4H would be read as the vector)
        self.start()
        self.m.x1_sub_stuck_after_e4(1)
        self.m.x1_break_at(self.ksym["K_ABORT_RESTORE"])
        self.assertEqual(self.m.x1_run(20_000_000), 3)
        self.m.x1_break_at(65536)
        self.m.x1_sub_stuck_after_e4(0)
        self.m.x1_sub_stuck(0)
        self.run_to_lsx()
        self.assertIn(NOKEYS, self.console())
        self.assertNotIn(KEYSLOST, self.console())              # (given back after all)
        self.assertEqual(self.m.x1_sub_vec(), LSX_KEYVEC)


class Run(X1Run):

    def started(self, source):
        """ESC R: the program at 0100H."""
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)

    def test_on_for_the_program_off_again_after(self):
        self.started(WAIT)
        self.assertEqual(self.m.x1_sub_vec(), LSX_KEYVEC)
        self.m.x1_run(500_000)
        self.m.x1_key(DOWN, ord("x"))                           # the program's INKEY (LSX's
        self.m.x1_run(300_000)                                  #  BDOS 06H): through LSX's
        self.m.x1_key(NONE, 0)                                  #  handler
        screen = self.to_gate()
        self.assertTrue(any("GOT" in r for r in screen))
        self.assertEqual(self.m.x1_sub_vec(), 0)                # (the wait for the key back)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.m.x1_sub_vec(), 0)

    def test_keys_one_after_another(self):
        # the first key, then more: without the interrupt the second was never read
        # (each taken, the text has them)
        self.start(crlf("\n"))
        self.ed_type("abc")
        self.assertEqual(self.status()["len"], 5)                # (all three in the text)
        self.assertEqual(self.save(), b"abc\r\n")
        self.assertEqual(self.m.x1_sub_vec(), 0)

    def test_hello_and_back(self):
        self.run_ide(HELLO)
        self.assertEqual(self.m.x1_sub_vec(), 0)
        self.assertEqual(self.back(), "Run ended: END")

    def test_stuck_before_the_program_starts(self):
        # C8H not taken: the program does not start
        self.start(HELLO)
        self.cmd("R")
        self.m.x1_break_at(self.ksym["K_KEYSON"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_sub_stuck(1)
        self.m.x1_break_at(0x0100)                              # (never there)
        result = self.m.x1_run(20_000_000)
        self.m.x1_break_at(65536)
        self.assertEqual(result, 1, f"not back in LSX (PC {self.m.x1_reg(0):04X})")
        self.assertIn(NOKEYS, self.console())

    def test_c8h_written_but_not_taken(self):
        # the sub CPU takes the E4H, then reads
        # nothing more: the C8H stays in its port, the program does not start
        self.start(HELLO)
        self.cmd("R")
        self.m.x1_break_at(self.ksym["K_KEYSON"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_sub_hold_after_e4(1)
        self.m.x1_break_at(0x0100)
        result = self.m.x1_run(20_000_000)
        self.m.x1_break_at(65536)
        self.assertEqual(result, 1, f"not back in LSX (PC {self.m.x1_reg(0):04X})")
        self.assertIn(NOKEYS, self.console())

    def test_keys_back_after_a_refused_run(self):
        # C8H not taken before the run, but the
        # sub CPU takes bytes again: the IDE's keys back, the run refused
        # (code 4), the edit not lost (on E:'s swap file there is no copy)
        self.emm(0x80000, edisk=True)
        self.start(HELLO)
        self.ed_type("\n")                                     # (an edit the compile takes)
        self.cmd("R")
        self.m.x1_break_at(self.ksym["K_KEYSON"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS * 4), 3, f"PC {self.m.x1_reg(0):04X}")   # (E:: slower)
        self.m.x1_sub_stuck(1)
        self.m.x1_break_at(self.ksym["K_KEYSOFF"])
        self.assertEqual(self.m.x1_run(20_000_000), 3)
        self.m.x1_sub_stuck(0)
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(5_000_000), 0)          # (never there)
        self.m.x1_break_at(65536)
        self.assertTrue(any("Not run (step R, code 4)" in r for r in self.screen()), self.screen())
        self.key(ord(" "))
        self.assertTrue(self.status()["dirty"])
        self.assertEqual(self.m.x1_sub_vec(), 0)
        self.assertEqual(self.save(), b"\r\n" + HELLO)

    def test_stuck_when_it_comes_back(self):
        self.started(HELLO)
        self.m.x1_break_at(self.ksym["K_KEYSOFF"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_sub_stuck(1)
        self.run_to_lsx()
        self.assertIn(NOKEYS, self.console())



class Turbo(Run):
    """The same with the CTC watching BREAK while the program runs."""

    def start(self, text=None, name="SOURCE.SL", **kw):
        if kw or text is None and not hasattr(self, "esym"):
            X1Machine.start(self, **kw)
            self.m.x1_turbo(TURBO, 1, 0, 0)
            return
        if text is not None:
            (self.home / name).write_bytes(text)
        X1Machine.start(self)
        self.m.x1_turbo(TURBO, 1, 0, 0)
        self.wait_editor()
        if text is not None:
            self.load(name)

    def test_a_key_as_the_break_tick_is_taken(self):
        # (the model): a key sent just as the
        # CTC's interrupt (BREAK down) is taken; the gate stops channel 0:
        # the key's request stays the sub CPU's, LSX's handler gets it when
        # the IDE comes back, and keys are read again
        self.started(HANG)
        self.m.x1_run(500_000)
        self.m.x1_break_key(1)
        for _ in range(2_000_000):
            self.m.x1_run(1)
            if self.m.x1_reg(0) == self.ksym["G_TICK"]:
                break
        else:
            self.fail("no tick taken")
        ints = self.m.x1_sub_ints()
        self.m.x1_key(DOWN, ord("x"))
        self.m.x1_run(200_000)
        self.m.x1_key(NONE, 0)                                  # (a key down as it comes back
        self.to_return_up()                                     #  is the program's: let go)
        self.assertTrue(self.finish_back().startswith("Run ended: BREAK"))
        self.assertGreater(self.m.x1_sub_ints(), ints)
        self.assertEqual(self.m.x1_sub_vec(), 0)

    def test_a_tick_as_the_key_is_taken(self):
        # (the model): a CTC tick due just as the
        # key's interrupt is taken: the handler still gets the flags and the
        # ASCII (the vector read by the acknowledge), the key reaches INKEY
        self.started(WAIT)
        self.m.x1_run(500_000)
        ints = self.m.x1_sub_ints()
        self.m.x1_key(DOWN, ord("x"))
        for _ in range(200_000):
            self.m.x1_run(1)
            if self.m.x1_reg(0) == 0xDF60:                     # (SUB_ISR: the model's LSX handler)
                break
        else:
            self.fail("the key's interrupt is not taken")
        self.m.x1_ctc0_due_now()
        self.m.x1_run(300_000)
        self.assertEqual(self.m.x1_sub_ints(), ints + 1)
        self.m.x1_key(NONE, 0)
        screen = self.to_gate()
        self.assertTrue(any("GOT" in r for r in screen))
        self.assertEqual(self.back(), "Run ended: END")


# The first INKEY(0) gets the key (LSX's 06H, once a press); the next 100
# count the times it is still there while held (the runtime reads LSX's
# _KEYD, its work area's +92H, when 06H has nothing).
HELD = crlf('VAR N, I;\nMAIN()\nBEGIN\n  WHILE INKEY(0) == 0 [ ];\n  N = 0;\n'
            '  FOR I = 1 TO 100 [ IF INKEY(0) == 120 THEN N = N + 1; ];\n  PRINT("HELD ", N, /);\nEND;\n')
# 6FH's answer (BC, DE): LSX-Dodgers for the X1 (BC 011DH) by version (DE);
# the IDE starts on 1.62c and later, a COM on any
LSX_161A, LSX_162C, LSX_163, LSX_164, LSX_LATER = ((0x011D, v) for v in (0x0161, 0x0162, 0x0163, 0x0164, 0x0170))
IDE_LSX = (LSX_162C, LSX_163, LSX_164, LSX_LATER)
COM_LSX = (LSX_161A,) + IDE_LSX
NOT_LSX = ((0x0222, 0x0000), (0x0000, 0x0000))    # (an MSX-DOS2's B 2 and up; a CP/M's C not 1DH)


class Held(X1Run):
    """A key held down: INKEY(0) gives it again and again on every
    LSX-Dodgers, whatever its version (the runtime's sGETKY: its first call
    asks 6FH whether this is LSX-Dodgers, not which version, and keeps the
    read of LSX's _KEYD at LSXWORK+92H). The model answers 6FH as 1.62c
    unless told; each version here, so a version is not left untried (on
    1.64 a key held once came only once: the read was kept for the versions
    the runtime knew). Not LSX-Dodgers: only the press. LSXWORK is the page
    of (0001H) for a COM (LSX's work area elsewhere: 1.61a's F400H), EE00H
    in the IDE (lib/x1_ide.asm: (0001H) is its gate)."""

    def held_ide(self, lsx, started=LSX_164):
        """EXTEND R on HELD, "x" held from the start of the program: the IDE
        started on LSX's 6FH answering started, the program on lsx -> N."""
        (self.home / "SOURCE.SL").write_bytes(HELD)
        X1Machine.start(self)
        self.m.x1_lsx_version(*started, 0)
        self.wait_editor()
        self.load("SOURCE.SL")
        self.wait_editor()
        self.assertEqual(self.m.x1_bdos_count(0x6F), 1)         # (the IDE's: the program's not yet)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_lsx_version(*lsx, 0)
        self.m.x1_key(DOWN, ord("x"))
        for _ in range(100):                                    # (the IDE, back, waits for the key
            if any("HELD " in r for r in self.vram()):          #  to be let go)
                break
            self.m.x1_run(1_000_000)
        self.m.x1_key(NONE, 0)
        screen = self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")
        return self.held_count(screen)

    def held_com(self, com, lsx, page=0xEE):
        """The COM from LSX (6FH: lsx; its work area on page), "x" held from
        the start -> N."""
        self.m.x1_init(TPA_TOP, 1)
        self.m.x1_vram_fill(0x20, 0x07)
        self.m.x1_disk(str(self.disk).encode())
        self.m.x1_lsx_version(*lsx, 0)
        self.m.x1_lsx_page(page)
        self.m.x1_load(0x0100, com, len(com))
        self.m.x1_cmdline(b"")
        self.m.x1_key(DOWN, ord("x"))
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1, f"not back in LSX (PC {self.m.x1_reg(0):04X})")
        return self.held_count(self.vram())

    def held_count(self, screen):
        rows = [r for r in screen if "HELD " in r]
        self.assertEqual(len(rows), 1, screen)
        return int(rows[0].split("HELD ")[1].split()[0])

    def test_in_the_ide(self):
        for lsx in IDE_LSX:
            with self.subTest(version=hex(lsx[1])):
                self.assertEqual(self.held_ide(lsx), 100)
        with self.subTest(lsx="not"):                           # (the IDE started on 1.64)
            self.assertEqual(self.held_ide(NOT_LSX[0]), 0)

    def test_the_com_written_and_slangcs(self):
        self.assertIn("Wrote SOURCE.COM", self.compile(HELD, "W"))
        coms = {"ours": (self.home / "SOURCE.COM").read_bytes(), "slangc": slangc_com(HELD)}
        for name, com in coms.items():
            for lsx, count in [(lsx, 100) for lsx in COM_LSX] + [(lsx, 0) for lsx in NOT_LSX]:
                with self.subTest(com=name, lsx=f"{lsx[0]:04X} {lsx[1]:04X}"):
                    self.assertEqual(self.held_com(com, lsx), count)

    def test_the_com_with_lsxs_work_elsewhere(self):
        # 1.61a's work area at F400H: the COM's read is there (the page EEH
        # is 0 in the model then: a read of EE92H would count none)
        self.assertIn("Wrote SOURCE.COM", self.compile(HELD, "W"))
        coms = {"ours": (self.home / "SOURCE.COM").read_bytes(), "slangc": slangc_com(HELD)}
        for name, com in coms.items():
            with self.subTest(com=name):
                self.assertEqual(self.held_com(com, LSX_161A, page=0xF4), 100)
                self.assertEqual(self.m.x1_lsx_work(), 0xF400)


if __name__ == "__main__":
    unittest.main()
