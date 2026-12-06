"""x1 host: EXTEND R runs the program and comes back. The
program runs as LSX runs a COM; the gate (src/x1/kernel/RUNGATE.ASM) waits
for a key on the program's screen and brings the IDE back to the editor."""
from pathlib import Path
import unittest

from x1.harness_x1 import DOWN, EMM_512K, NONE, TPA_TOP, setup
from x1.test_x1_compiler import COMPILE_STEPS, RUN_STEPS, X1Compiler, crlf, slangc_com


def setUpModule():
    setup()


class X1Run(X1Compiler):

    def vram(self):
        rows = [bytes(self.m.x1_tvram(r * 80 + c) for c in range(80)).decode("latin-1") for r in range(25)]
        return [r.replace("\0", " ").rstrip() for r in rows]

    def to_gate(self, steps=COMPILE_STEPS + RUN_STEPS):
        """Run until the IDE, back, waits for a key on the program's screen
        (K_RETURN_WAIT; the gate has been: G_REASON, the program may run at
        that address too) -> the text screen then."""
        address = self.ksym["K_RETURN_WAIT"]
        self.m.x1_break_at(address)
        try:
            while True:
                result = self.m.x1_run(steps)
                if result != 3 or self.m.x1_peek(self.ksym["G_REASON"]) != 0xFF:
                    break
                self.m.x1_break_at(65536)
                self.m.x1_run(1)
                self.m.x1_break_at(address)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"the IDE does not wait (PC {self.m.x1_reg(0):04X})")
        return self.vram()

    def to_readback(self, steps=COMPILE_STEPS + RUN_STEPS):
        """Run until the gate reads the IDE back (the close done)."""
        self.m.x1_break_at(self.ksym["G_READBACK"])
        try:
            result = self.m.x1_run(steps)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"the gate does not read back (PC {self.m.x1_reg(0):04X})")

    def run_ide(self, source, setup_run=None):
        """EXTEND R on the source -> the program's screen at the gate's wait."""
        self.start(source)
        page0 = bytes(self.m.x1_peek(a) for a in range(8))
        self.cmd("R")
        if setup_run:
            setup_run()
        screen = self.to_gate()
        here = bytes(self.m.x1_peek(a) for a in range(8))       # LSX's again, but the warm
        self.assertEqual(here[:1] + here[3:], page0[:1] + page0[3:])   #  boot the kernel's
        self.assertEqual(here[1] | here[2] << 8, self.ksym["K_RETURN_LSX"])   # 
        return screen

    def back(self):
        """A key at the gate: the IDE again -> the editor's message row."""
        self.m.x1_key(DOWN, ord(" "))
        self.m.x1_break_at(self.ksym["K_RETURN_UP"])
        try:
            result = self.m.x1_run(RUN_STEPS)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"not back in the kernel (PC {self.m.x1_reg(0):04X})")
        self.m.x1_key(NONE, 0)
        self.wait_editor(COMPILE_STEPS)
        return self.screen()[23].rstrip()

    def to_return_up(self):
        """Stopped by BREAK: run, no key pressed, to K_RETURN_UP (the IDE's
        screen again, the keys let go): it does not wait."""
        self.m.x1_key(NONE, 0)
        self.m.x1_break_at(self.ksym["K_RETURN_UP"])
        try:
            result = self.m.x1_run(COMPILE_STEPS + RUN_STEPS)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"the IDE waits after BREAK (PC {self.m.x1_reg(0):04X})")

    def to_kernel_return(self, steps=COMPILE_STEPS + RUN_STEPS):
        """Run until the IDE is back in the kernel (K_RETURN): the program's
        screen then -> the text screen."""
        self.m.x1_break_at(self.ksym["K_RETURN"])
        try:
            result = self.m.x1_run(steps)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"not back in the kernel (PC {self.m.x1_reg(0):04X})")
        return self.vram()

    def finish_back(self):
        """At K_RETURN_UP: the keys let go -> the editor's message row."""
        self.m.x1_break_key(0)
        self.m.x1_key(NONE, 0)
        self.wait_editor(COMPILE_STEPS)
        return self.screen()[23].rstrip()

    def back_by_itself(self):
        """Stopped by BREAK: the IDE again with no key, BREAK let
        go -> the editor's message row."""
        self.to_return_up()
        return self.finish_back()

    def lastrun(self):
        at = self.ksym["T_RUNINFO"]
        return bytes(self.m.x1_peek(at + i) for i in range(8))


class Ends(X1Run):

    def test_end(self):
        # the program's last output stays until a key; then the editor
        # at the same place with "Run ended: END"
        source = crlf('MAIN()\nBEGIN\n  PRINT("HEL", "LO X1", /);\nEND;\n')
        screen = self.run_ide(source)
        self.assertTrue(any("HELLO X1" in r for r in screen))     # (not in the source)
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0)   # (every part whole)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.lastrun()[:2], bytes([0, 0]))
        self.assertEqual(self.status()["len"], len(source))

    def test_large_arrays_run_too(self):
        # FURUI (10,000 bytes of arrays, WORK after the code) runs in
        # the IDE too: the primes, then END
        from harness import SLANG_HOME
        screen = self.run_ide((SLANG_HOME / "examples" / "FURUI.SL").read_bytes())
        self.assertTrue(any("9973" in r for r in screen), screen)     # (the last prime below 10,000)
        self.assertEqual(self.back(), "Run ended: END")

    def test_stop(self):
        self.run_ide(crlf('MAIN()\nBEGIN\n  PRINT("A");\n  STOP();\n  PRINT("B");\nEND;\n'))
        self.assertEqual(self.back(), "Run ended: STOP")

    def test_break_in_an_inkey_loop(self):
        # SHIFT+BREAK (1A01H bit0) seen by INKEY (__RTBRK)
        source = crlf("MAIN()\nBEGIN\n  WHILE INKEY(0) == 0 [ ];\nEND;\n")
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(0x0100)                          # the program starts
        self.m.x1_run(COMPILE_STEPS)
        self.m.x1_break_at(65536)
        self.m.x1_run(200_000)                              # it loops
        self.m.x1_break_key(1)
        self.assertEqual(self.back_by_itself(), "Run ended: BREAK")   # (no key)

    def test_ctrl_c_is_lsxs_warm_boot(self):
        # a ^C in the type-ahead when LSX writes: LSX's warm boot -> BREAK
        source = crlf('MAIN()\nBEGIN\n  WHILE 1 [ PRINT("X", /); ];\nEND;\n')
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.m.x1_run(COMPILE_STEPS)
        self.m.x1_break_at(65536)
        self.m.x1_typeahead(b"\x03")
        self.to_gate()                                      # (a warm boot: it waits)
        self.assertEqual(self.back(), "Run ended: BREAK")
        self.assertEqual(self.lastrun()[0], self.lay["RR_WBOOT"])

    def test_frame_overflow(self):
        # a recursion past the IY area: __IYCHK stops it before it is used
        source = crlf("MAIN()\nBEGIN\n  F(1);\nEND;\nF(N)\nBEGIN\n  VAR A, B, C;\n  F(N + 1);\nEND;\n")
        self.run_ide(source)
        self.assertEqual(self.back(), "Run ended: FRAME")

    def test_a_broken_stack_guard(self):
        # no frame overflow, the guard (C900H) written: "stack overflow"
        self.run_ide(crlf("MAIN()\nBEGIN\n  MEM[$C900] = 0;\nEND;\n"))
        self.assertEqual(self.back(), "Run ended: END; stack overflow")
        self.assertTrue(self.lastrun()[1] & self.lay["RF_STACK"])


class WarmBoots(X1Run):

    def test_jp_0(self):
        # the program's JP 0: LSX's warm boot, through (0001H) to the gate
        self.run_ide(crlf("MAIN()\nBEGIN\n#ASM\n JP 0\n#END\nEND;\n"))
        self.assertEqual(self.back(), "Run ended: BREAK")

    def test_inside_a_file_function(self):
        # a warm boot while RT_CRIT is 1 (LSX's "Error!" in a file function):
        # recorded (slang's (d)), the close still called
        self.run_ide(crlf('MAIN()\nBEGIN\n  FOPEN(0, "OUT.TXT", 3);\n  FPUTC(0, $41);\n'
                          "#ASM\n LD A,1\n LD (0CD06H),A\n JP 0\n#END\nEND;\n"))
        self.assertEqual(self.back(), "Run ended: BREAK; in a file call; files may be open")
        self.assertEqual(self.lastrun()[2], 0)
        self.assertEqual((self.home / "OUT.TXT").read_bytes()[:1], b"A")

    def test_ctrl_c_in_line_input(self):
        # GETL with a ^C waiting: back with BREAK (slang's sGETL)
        source = crlf("ARRAY BYTE LB[81];\nVAR R;\nMAIN()\nBEGIN\n  R = GETL(LB);\n"
                      '  PRINT("NOT", "HERE");\nEND;\n')
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.m.x1_run(COMPILE_STEPS)
        self.m.x1_break_at(65536)
        bdos = self.m.x1_peek(6) | self.m.x1_peek(7) << 8   # (RT_BDOS: JP the BDOS)
        bdos = self.m.x1_peek(bdos + 1) | self.m.x1_peek(bdos + 2) << 8
        self.m.x1_break_at(bdos)
        while True:                                     # to LSX's line input (0AH)
            self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
            if self.m.x1_reg(3) & 0xFF == 0x0A:
                break
            self.m.x1_break_at(65536)
            self.m.x1_run(1)
            self.m.x1_break_at(bdos)
        self.m.x1_break_at(65536)
        self.m.x1_typeahead(b"\x03")
        screen = self.to_kernel_return()
        self.assertFalse(any("NOTHERE" in r for r in screen))   # (the source is on the screen too)
        self.assertEqual(self.back_by_itself(), "Run ended: BREAK")   # (no key)


class Files(X1Run):

    def test_a_file_left_open_is_closed(self):
        # FOPEN without FCLOSE: the gate calls __RTCLOSE (RT_CLOSEHOOK)
        source = crlf('MAIN()\nBEGIN\n  FOPEN(0, "OUT.TXT", 3);\n'
                      '  FPUTC(0, $41);\n  FPUTC(0, $42);\nEND;\n')
        self.run_ide(source)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.lastrun()[2], 0)              # RT_FILES after the close
        self.assertEqual((self.home / "OUT.TXT").read_bytes()[:2], b"AB")


    def test_a_close_cut_off_by_a_warm_boot(self):
        # LSX's "Error!" inside the close (__RTCLOSE clears the bit first):
        # still "files may be open"
        source = crlf('MAIN()\nBEGIN\n  FOPEN(0, "OUT.TXT", 3);\n  FPUTC(0, $41);\nEND;\n')
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_wboot(0x10, 1, 1)                    # the first close
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END; files may be open")
        self.assertGreaterEqual(self.m.x1_peek(self.ksym["G_HOOKS"]), 2)

    def at_start(self, source):
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)

    def test_a_flush_that_always_warm_boots(self):
        # __RTCLOSE's first flush (5FH) warm boots every time: the gate calls
        # it G_HOOKMAX times, then goes on: "files may be open"
        self.at_start(crlf('MAIN()\nBEGIN\n  FOPEN(0, "OUT.TXT", 3);\nEND;\n'))
        self.m.x1_bdos_wboot(0x5F, 1, 1000)
        self.to_readback()
        self.assertEqual(self.m.x1_peek(self.ksym["G_HOOKS"]), 16)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1)       # still failing: the kernel's
                                                            #  own 5FH after the run
        self.assertIn("LSX stopped after the run", self.m.x1_console().decode("latin-1"))

    def test_a_flush_that_warm_boots_in_the_close_only(self):
        # the same, the flush working again once the gate goes on
        self.at_start(crlf('MAIN()\nBEGIN\n  FOPEN(0, "OUT.TXT", 3);\nEND;\n'))
        self.m.x1_bdos_wboot(0x5F, 1, 1000)
        self.to_readback()
        self.m.x1_bdos_wboot(0x5F, 0, 0)
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END; files may be open")   # (the first reason)

    def test_a_warm_boot_in_the_close_of_a_second_fopen(self):
        # FOPEN on an open fnum closes it first (its bit cleared): a warm boot
        # there is inside a file function: "files may be open"
        self.at_start(crlf('MAIN()\nBEGIN\n  FOPEN(0, "A.TXT", 3);\n  FOPEN(0, "B.TXT", 3);\nEND;\n'))
        self.m.x1_bdos_wboot(0x10, 1, 1)
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: BREAK; in a file call; files may be open")

    def test_break_then_a_warm_boot_in_the_close(self):
        # stopped by BREAK, the close of the file it left
        # open warm boots (LSX's "Error!"): the IDE waits as before, the
        # error on the screen to be read
        self.at_start(crlf('MAIN()\nBEGIN\n  FOPEN(0, "A.TXT", 3);\n  WHILE INKEY(0) == 0 [ ];\nEND;\n'))
        self.m.x1_run(500_000)
        self.m.x1_bdos_wboot(0x10, 1, 1)
        self.m.x1_break_key(1)
        self.m.x1_run(300_000)
        self.m.x1_break_key(0)
        self.to_gate()
        self.assertGreaterEqual(self.m.x1_peek(self.ksym["G_HOOKS"]), 2)
        self.assertEqual(self.lastrun()[0], self.lay["RR_BREAK"])      # (the first reason kept)
        self.assertTrue(self.back().startswith("Run ended: BREAK"))

    def test_a_file_the_close_cannot_close(self):
        # RT_FILES with a bit the close leaves (fnum 1 never opened): "files
        # may be open", whatever the reason
        self.run_ide(crlf('MAIN()\nBEGIN\n  FOPEN(0, "OUT.TXT", 3);\n'
                          "#ASM\n LD A,(0CD0AH)\n OR 2\n LD (0CD0AH),A\n#END\nEND;\n"))
        self.assertEqual(self.back(), "Run ended: END; files may be open")
        self.assertEqual(self.lastrun()[2], 2)

    def test_the_same_fnum_again_after_fread(self):
        # FREAD and FWRITE leave FCB+14-15 at the record size 1, which an open
        # reads as the folder to search (cluster + 1; 0 the current one): 1 is
        # the root's. FOPEN clears it (SLANG-compiler 768821d): after a FREAD,
        # the same fnum opens and makes files in the IDE's folder, not the root
        (self.home / "A.DAT").write_bytes(b"A1")
        (self.home / "B.DAT").write_bytes(b"B2")
        (self.disk / "A" / "B.DAT").write_bytes(b"RT")    # (one in the root too)
        screen = self.run_ide(crlf(
            "ARRAY BYTE D[2];\nVAR R1, R2, R3;\nMAIN()\nBEGIN\n"
            '  FOPEN(0, "A.DAT", 1); R1 = FREAD(0, D, 2); FCLOSE(0);\n'
            '  FOPEN(0, "B.DAT", 1); R2 = FREAD(0, D, 2); FCLOSE(0);\n'
            '  FOPEN(0, "W.DAT", 3); R3 = FWRITE(0, D, 2); FCLOSE(0);\n'
            '  PRINT("R ", R1, " ", R2, " ", R3, " ", D[0], " ", D[1], /);\nEND;\n'))
        # (FWRITE on LSX: 0 = written) B2: the IDE folder's
        self.assertIn("R 2 2 0 66 50", [r.strip() for r in screen])
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual((self.home / "W.DAT").read_bytes(), b"B2")
        self.assertFalse((self.disk / "A" / "W.DAT").exists())


class Machine(X1Run):

    def test_page0_and_the_fcbs_as_the_program_sees_them(self):
        # (0006H) at RT_BDOS, the warm boot at the gate, no command line, the
        # default FCBs with no name; nothing of the NMI's at 0066H
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        peek = self.m.x1_peek
        self.assertEqual(peek(6) | peek(7) << 8, self.lay["RT_BASE"])
        self.assertEqual(peek(1) | peek(2) << 8, self.ksym["G_WBOOT"])
        self.assertEqual(peek(0x80), 0)
        self.assertEqual(self.m.x1_dta(), 0x80)             # (the IDE's is K_XFER)
        self.assertEqual(bytes(peek(0x5C + i) for i in range(12)), b"\0" + b" " * 11)
        self.assertEqual(bytes(peek(0x6C + i) for i in range(12)), b"\0" + b" " * 11)
        self.assertEqual(self.m.x1_reg(1), self.lay["RT_BASE"] - 2)    # SP, 0000H on it
        self.assertEqual(self.m.x1_reg(8), 1)               # EI
        self.assertEqual(self.m.x1_reg(10), 0xEE)
        guard = bytes(peek(self.lay["USER_LIMIT"] + i) for i in range(16))
        self.assertEqual(guard, bytes((0xA5 + 3 * i) & 0xFF for i in range(16)))
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")

    def test_ctc_channel_1_stopped(self):
        # the program's own IM 2 entry for CTC channel 1: stopped, LSX's back,
        # the PSG quiet (slang's (c))
        self.start(crlf("MAIN()\nBEGIN\n  MEM[$EEC2] = $34;\n  MEM[$EEC3] = $12;\nEND;\n"))
        before = self.m.x1_peek(0xEEC2) | self.m.x1_peek(0xEEC3) << 8
        self.cmd("R")
        self.to_gate()
        self.assertEqual(self.m.x1_peek(0xEEC2) | self.m.x1_peek(0xEEC3) << 8, before)
        self.assertEqual(self.m.x1_ctc1(), 3)
        self.assertEqual([self.m.x1_psg(r) for r in (8, 9, 10)], [0, 0, 0])
        self.assertEqual(self.back(), "Run ended: END")

    def test_the_psg_quiet_after_any_run(self):
        # a program that leaves the PSG sounding without CTC channel 1 (a
        # driver called once a frame, stopped by a BREAK): quiet again too
        self.start(crlf("MAIN()\nBEGIN\n  PORT[$1C00] = 8; PORT[$1B00] = 15;\n"
                        "  PORT[$1C00] = 9; PORT[$1B00] = 12;\n  PORT[$1C00] = 10; PORT[$1B00] = 10;\n"
                        "  PORT[$1C00] = 7; PORT[$1B00] = $B8;\nEND;\n"))
        before = self.m.x1_peek(0xEEC2) | self.m.x1_peek(0xEEC3) << 8
        self.cmd("R")
        self.m.x1_break_at(self.lay["RT_RETURN"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual([self.m.x1_psg(r) for r in (7, 8, 9, 10)], [0xB8, 15, 12, 10])   # (as the program left it)
        self.to_gate()
        self.assertEqual(self.m.x1_peek(0xEEC2) | self.m.x1_peek(0xEEC3) << 8, before)
        self.assertEqual([self.m.x1_psg(r) for r in (7, 8, 9, 10)], [0x3F, 0, 0, 0])   # (ports A, B input)
        self.assertEqual(self.back(), "Run ended: END")

    def test_the_kept_ide_damaged(self):
        # the program wrote the EMM where the IDE is kept: the gate says so and
        # goes back to LSX, page 0 as LSX gave it
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("X");\nEND;\n'))
        page0 = self.page0                                  # (as LSX gave it: the IDE's own
        self.cmd("R")                                       #  warm boot while it runs)
        self.to_readback()
        at = self.m.x1_peek(self.ksym["G_EMMSAVE"]) | self.m.x1_peek(self.ksym["G_EMMSAVE"] + 1) << 8 | \
            self.m.x1_peek(self.ksym["G_EMMSAVE"] + 2) << 16
        self.m.x1_emm_poke(at + 0x1000, self.m.x1_emm_peek(at + 0x1000) ^ 0xFF)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1)       # LSX's warm boot
        self.assertIn("SLANGIDE lost", self.m.x1_console().decode("latin-1"))
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), page0)


    def test_a_damaged_part_of_the_ide_is_read_again(self):
        # the program wrote the EMM where the editor's code page is: back in
        # the editor all the same (K_RUNCOMP reads SLANGIDE.DAT again)
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_EDIT0"]
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.cmd("R")
        self.to_gate()
        for i in range(8):
            self.m.x1_emm_poke(at + i, 0xFF)
        self.assertEqual(self.back(), "Run ended: END")


    def test_page_0066_as_it_was(self):
        # the default FCB covers 0066H-0068H while the program runs; then they
        # are as LSX left them
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        for i, b in enumerate((0x11, 0x22, 0x33)):
            self.m.x1_poke(self.ksym["K_PAGE0"] + 8 + i, b)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(bytes(self.m.x1_peek(0x66 + i) for i in range(3)), b"  \0")
        self.to_gate()
        self.assertEqual(bytes(self.m.x1_peek(0x66 + i) for i in range(3)), b"\x11\x22\x33")
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(bytes(self.m.x1_peek(0x66 + i) for i in range(3)), b"\x11\x22\x33")

    def crtc_r1(self):
        n = self.m.x1_crtc_count()
        return next((self.m.x1_crtc(i, 1) for i in reversed(range(n)) if self.m.x1_crtc(i, 0) == 1), None)

    def test_the_program_has_lsxs_screen_mode(self):
        # LSX in 40 columns (an earlier WIDTH(40)): the program starts in it,
        # the IDE is 80 columns again after
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.m.x1_poke(0xEEB1, 0x28)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(self.crtc_r1(), 0x28)
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.crtc_r1(), 0x50)

    def test_the_program_starts_on_a_clear_screen(self):
        # CSCP: the output went over the editor's screen, from LSX's cursor
        # (lower at each run); now LSX's 0CH first: blank, the cursor at the
        # top left, the same at the second run
        source = crlf("// THE EDITOR'S TEXT\nMAIN()\nBEGIN\n  PRINT(\"AB\");\nEND;\n")
        for _ in range(2):
            screen = self.run_ide(source) if _ == 0 else self.again()
            self.assertTrue(screen[0].startswith("AB"), screen[:3])
            self.assertEqual([r for r in screen[1:24] if r.strip()], [])
            self.assertEqual(self.back(), "Run ended: END")

    def again(self):
        self.cmd("R")
        return self.to_gate()

    def to_check(self, source, at="K_CHECKPARTS"):
        """ESC R; the program ends; the IDE back at the parts' check (or at
        the label AT on the way)."""
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(self.ksym[at])
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS + RUN_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)

    def test_a_key_pressed_while_the_parts_are_checked(self):
        # CSCP: a key pressed and let go during the check (6 s) was lost,
        # and the next key went back instead (an ESC R then typed "R"): now
        # that key is the key back, and the editor comes without another
        self.to_check(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'))
        self.m.x1_run(1_000_000)                            # into the check
        self.m.x1_key(DOWN, ord("x"))
        self.m.x1_run(1_000_000)
        self.m.x1_key(0, 0)
        self.m.x1_break_at(self.ksym["K_RETURN_PRESSED"])   # (not K_RETURN_WAIT)
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_peek(self.ksym["K_RETSTATE"]), 2)
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.screen()[23].rstrip(), "Run ended: END")
        self.assertNotIn("x", self.screen()[0])

    def test_a_key_down_when_the_check_ends(self):
        # none down while checked, a key pressed after
        # the last look and down when the check ends: that key goes back
        self.to_check(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'), "K_RETURN_CHECKED")
        self.assertEqual(self.m.x1_peek(self.ksym["K_RETSTATE"]), 1)
        self.m.x1_key(DOWN, ord("x"))
        self.m.x1_break_at(self.ksym["K_RETURN_UP"])
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        self.m.x1_key(0, 0)
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.screen()[23].rstrip(), "Run ended: END")

    def test_a_key_held_from_the_program_does_not_count(self):
        # the key down when the check begins (the program's BREAK) and let go
        # after it: the IDE still waits for a key
        self.to_check(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'), "K_REHOME")
        self.m.x1_key(DOWN, ord("x"))
        self.m.x1_break_at(self.ksym["K_RETURN_UP0"])
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        self.m.x1_key(0, 0)
        self.to_gate()                                      # (K_RETURN_WAIT)
        self.assertEqual(self.back(), "Run ended: END")

    def test_width_through_the_runtime(self):
        # the program's WIDTH(40) (the runtime's: LSX's CRTCD and _HEIGHT at
        # LSXWORK+B0H, +97H, LSXWORK EE00H from lib/x1_ide.asm's SLANGINIT,
        # not from 0001H, which is the gate's): the CRTC and LSX's table in
        # 40 columns, back as usual (the gate not written over) with the IDE
        # in 80 columns
        self.start(crlf("MAIN()\nBEGIN\n  WIDTH(40);\n  PRINT(\"W40\");\nEND;\n"))
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.to_gate()
        self.assertEqual(self.crtc_r1(), 0x28)
        self.assertEqual(self.m.x1_peek(0xEEB1), 0x28)
        self.assertEqual(self.m.x1_peek(0xEE97), 25)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.crtc_r1(), 0x50)

    def test_the_drive_cannot_be_had_again(self):
        # the program moved to B:; LSX does not take A: again: the IDE cannot
        # go on in the wrong place
        source = crlf("MAIN()\nBEGIN\n#ASM\n LD E,1\n LD C,0EH\n CALL 5\n#END\nEND;\n")
        self.start(source)
        self.cmd("R")
        self.to_readback()
        self.m.x1_bdos_fail(0x0E, 1, 1)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1)
        self.assertIn("folder is not there", self.m.x1_console().decode("latin-1"))

    def test_the_drive_and_folder_back(self):
        # the program moves A: to its root and the current drive to B: the
        # IDE's again after, and a save goes to its folder
        source = crlf("MAIN()\nBEGIN\n#ASM\n LD DE,XROOTP\n LD C,5AH\n CALL 5\n LD E,1\n LD C,0EH\n"
                      " CALL 5\n JR XDONE\nXROOTP:\n DB 5CH,0\nXDONE:\n#END\nEND;\n")
        self.start(source)
        self.cmd("R")
        self.to_readback()
        self.assertEqual(self.m.x1_cur_drive(), 1)
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.m.x1_cur_drive(), 0)
        self.assertEqual(self.m.x1_cwd(0), b"SLANGIDE")
        self.ed_type("X")
        self.assertEqual(self.save(), b"X" + source)

    def kept(self):
        e = self.ksym["G_EMMSAVE"] + 3
        return self.m.x1_peek(e) | self.m.x1_peek(e + 1) << 8 | self.m.x1_peek(e + 2) << 16

    def lost(self):
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1)
        self.assertIn("SLANGIDE lost", self.m.x1_console().decode("latin-1"))

    def test_one_byte_00_made_ff(self):
        # a single byte 00H -> FFH (a sum mod 255 would not see it)
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.to_readback()
        at = self.kept()
        data = self.emm_bytes(at, 0x2000)
        i = data.index(0, 16)
        self.m.x1_emm_poke(at + i, 0xFF)
        self.lost()

    def test_two_bytes_255_apart_exchanged(self):
        # bytes of the same weight in a sum mod 255
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.to_readback()
        at = self.kept()
        data = self.emm_bytes(at, 0x2000)
        i = next(i for i in range(16, 0x1E00) if data[i] != data[i + 255])
        self.m.x1_emm_poke(at + i, data[i + 255])
        self.m.x1_emm_poke(at + i + 255, data[i])
        self.lost()

    def test_sectors_of_the_kept_ide_exchanged(self):
        # two 512-byte sectors of the kept IDE swapped: the sum is not the same
        #
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.cmd("R")
        self.to_readback()
        at = self.kept()
        one, two = self.emm_bytes(at, 512), self.emm_bytes(at + 512, 512)
        self.assertNotEqual(one, two)
        for i in range(512):
            self.m.x1_emm_poke(at + i, two[i])
            self.m.x1_emm_poke(at + 512 + i, one[i])
        self.lost()

    def damaged_pairs(self, table, pairs, size=0xA000):
        """The SLB in the storage given these (X, X__V) pairs at offset table,
        its size as said -> ESC C: "Runtime library damaged"."""
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'))
        def page(n):
            pt = self.ksym["EM_PT"] + 3 * n
            return self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        if table < 0xA000:
            where = page(self.lay["PG_SLB0"] + table // 0x2000) + table % 0x2000
            for i, (x, v) in enumerate(pairs):
                for j, b in enumerate((x & 0xFF, x >> 8, v & 0xFF, v >> 8, 4)):
                    self.m.x1_emm_poke(where + 5 * i + j, b)
        head = page(self.lay["PG_SLB0"])
        for j, b in enumerate((size & 0xFF, size >> 8, 0, 0, table & 0xFF, table >> 8, len(pairs))):
            self.m.x1_emm_poke(head + 25 + j, b)
        self.cmd("C")
        self.to_key_wait(COMPILE_STEPS)
        self.assertIn("Runtime library damaged", "\n".join(self.screen()))

    def slb_header(self, offset, value):
        """The SLB in the storage with a header word changed -> ESC C's screen."""
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'))
        for i, byte in enumerate((value & 0xFF, value >> 8)):
            pt = self.ksym["EM_PT"] + 3 * (self.lay["PG_SLB0"] + (offset + i) // 0x2000)
            page = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
            self.m.x1_emm_poke(page + (offset + i) % 0x2000, byte)
        self.cmd("C")
        self.to_key_wait(COMPILE_STEPS)
        return "\n".join(self.screen())

    def test_more_pieces_than_the_link_holds(self):
        # 513 pieces or 129 @works in the header: refused
        self.assertIn("Runtime library damaged", self.slb_header(4, 513))
        self.assertIn("Runtime library damaged", self.slb_header(10, 129))

    def test_a_piece_number_past_the_slb(self):
        # the header right, a name's piece past its
        # count (here MPRNT's, the one PRINT uses): refused at once
        import struct as _s
        import sys
        from pathlib import Path
        from x1.harness_x1 import BUILD
        data = (BUILD / "SLANGX1.SLB").read_bytes()
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
        import libpack
        image = libpack.Slb(data)
        entries_at = _s.unpack_from("<H", data, 15)[0]
        n = _s.unpack_from("<H", data, 6)[0]
        at = next(entries_at + 10 * i for i in range(n)
                  if image.string(_s.unpack_from("<H", data, entries_at + 10 * i + 2)[0]) == "MPRNT")
        self.assertIn("Runtime library damaged", self.slb_header(at + 4, 0x1FF))

    def test_more_variant_pairs_than_cx1_holds(self):
        # an SLB with more stand-alone pairs than X_VMAX (not one the build
        # makes): "Runtime library damaged"
        self.damaged_pairs(0x9600, [(i, i) for i in range(40)])

    def test_variant_pairs_past_the_slb(self):
        # the table's end past the SLB's size
        self.damaged_pairs(0xFF00, [(1, 2)])

    def test_variant_pairs_in_the_kept_ide(self):
        # a size past the SLB's pages: the table in the page after them (the
        # kept IDE's) is not read
        self.damaged_pairs(0xA000, [(1, 2)], size=0xC000)

    def test_editor_code_damaged_inside(self):
        # one byte inside the editor's code (its entry and marks as they
        # were): read from SLANGIDE.DAT again
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_EDIT0"]
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.cmd("R")
        self.to_readback()
        was = self.m.x1_emm_peek(at + 0x1000)
        self.m.x1_emm_poke(at + 0x1000, was ^ 0xFF)
        self.to_gate()
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0xFF)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.m.x1_emm_peek(at + 0x1000), was)

    def test_compiler_code_damaged_inside(self):
        # the same in an overlay of the compiler (PG_COMP2, the back end): its
        # page read again before the next compile
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'))
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_COMP2"]
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.cmd("R")
        self.to_readback()
        was = self.m.x1_emm_peek(at + 0x400)
        self.m.x1_emm_poke(at + 0x400, was ^ 0xFF)
        self.to_gate()
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0xFF)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.m.x1_emm_peek(at + 0x400), was)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Compiled. No errors.", self.screen()[23])

    def test_a_runtime_fragment_damaged_inside(self):
        # a byte inside SLANGX1.SLB's pieces: its page read again before the
        # next compile
        source = crlf('MAIN()\nBEGIN\n  PRINT("HI", /);\nEND;\n')
        self.start(source)
        pt = self.ksym["EM_PT"] + 3 * (self.lay["PG_SLB0"] + 1)
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.cmd("R")
        self.to_readback()
        was = self.m.x1_emm_peek(at + 0x800)
        self.m.x1_emm_poke(at + 0x800, was ^ 0xFF)
        self.to_gate()
        self.assertEqual(self.m.x1_peek(self.ksym["K_PARTSBAD"]), 0xFF)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.m.x1_emm_peek(at + 0x800), was)

    def test_a_warm_boot_while_the_ide_is_read_again(self):
        # LSX warm boots while SLANGIDE.DAT is read again: said once, then
        # LSX
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_EDIT0"]
        at = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.cmd("R")
        self.to_readback()
        self.m.x1_emm_poke(at + 0x1000, self.m.x1_emm_peek(at + 0x1000) ^ 0xFF)
        self.to_gate()
        self.m.x1_bdos_wboot(0x27, 1, 1000)
        self.m.x1_key(DOWN, ord(" "))
        self.m.x1_break_at(self.ksym["K_RETURN_UP"])
        self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_key(NONE, 0)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1)
        self.assertEqual(self.m.x1_console().decode("latin-1").count("LSX stopped after the run"), 1)

    def test_lsxs_interrupts_before_the_gate_calls_lsx(self):
        # the program left I and IM changed: LSX's again before the gate's first
        # call of LSX
        self.start(crlf("MAIN()\nBEGIN\n#ASM\n LD A,0\n LD I,A\n IM 1\n#END\nEND;\n"))
        self.cmd("R")
        self.m.x1_break_at(self.ksym["G_AGAIN"])
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS + RUN_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual((self.m.x1_reg(10), self.m.x1_reg(9)), (0xEE, 2))
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")

    def slb_head(self):
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_SLB0"]
        return self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16

    def test_variant_triples_made_zero(self):
        # the SLB's own table, a triple's bit 0: not the build's
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'))
        head = self.slb_head()
        table = self.m.x1_emm_peek(head + 29) | self.m.x1_emm_peek(head + 30) << 8
        pt = self.ksym["EM_PT"] + 3 * (self.lay["PG_SLB0"] + (table + 4) // 0x2000)   # (its page: the
        page = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16  #  SLB is 8)
        self.m.x1_emm_poke(page + (table + 4) % 0x2000, 0)
        self.cmd("C")
        self.to_key_wait(COMPILE_STEPS)
        self.assertIn("Runtime library damaged", "\n".join(self.screen()))

    def test_variant_table_moved_into_the_padding(self):
        # the header points at zeros past the SLB, as many triples
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'))
        head = self.slb_head()
        self.m.x1_emm_poke(head + 29, 0x00)
        self.m.x1_emm_poke(head + 30, 0x9F)
        self.cmd("C")
        self.to_key_wait(COMPILE_STEPS)
        self.assertIn("Runtime library damaged", "\n".join(self.screen()))

    def test_a_variant_pair_with_no_such_piece(self):
        # the build's table where it is, one X__V past the pieces: X_VPIECE
        #
        self.start(crlf('MAIN()\nBEGIN\n  PRINT("A");\nEND;\n'))
        head = self.slb_head()
        table = self.m.x1_emm_peek(head + 29) | self.m.x1_emm_peek(head + 30) << 8
        self.m.x1_emm_poke(head + table + 2, 0xFF)
        self.m.x1_emm_poke(head + table + 3, 0x7F)
        self.cmd("C")
        self.to_key_wait(COMPILE_STEPS)
        self.assertIn("Runtime library damaged", "\n".join(self.screen()))


class OnTheSwapFile(X1Run):
    """E: formatted: the pages are in E:SLANGIDE.SWP."""

    def setUp(self):
        super().setUp()
        self.emm(EMM_512K, edisk=True)

    def test_run_and_back(self):
        screen = self.run_ide(crlf('MAIN()\nBEGIN\n  PRINT("ON ", "SWP", /);\nEND;\n'))
        self.assertTrue(any("ON SWP" in r for r in screen))
        self.assertEqual(self.back(), "Run ended: END")
        # ESC R again on the same text: not compiled again (the SWP form
        # writes the text's record as the EMM's form does)
        self.cmd("R")
        screen = self.to_gate()
        self.assertIn("The text is the same", "\n".join(self.copy()))
        self.assertTrue(any("ON SWP" in r for r in screen))
        self.assertEqual(self.back(), "Run ended: END")


class OnTheSwapFileFailing(X1Run):
    """E: formatted, its writes failing for good after the run."""

    def setUp(self):
        super().setUp()
        self.emm(EMM_512K, edisk=True)

    def test_a_flush_that_always_warm_boots(self):
        # the kernel's 5FH after the run, and K_ABORT's own (SW_DONE): said
        # once, then LSX
        self.start(crlf("MAIN()\nBEGIN\nEND;\n"))
        page0 = self.page0                                  # (as LSX gave it)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_wboot(0x5F, 1, 1000)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1)
        self.assertEqual(self.m.x1_console().decode("latin-1").count("LSX stopped after the run"), 1)
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), page0)


    def test_the_drive_lsx_had_after_two_warm_boots(self):
        # the IDE started on B: from A:; LSX warm boots after the run: LSX
        # gets A: back (the swap file is kept now, so
        # its removal no longer warm boots a second time)
        home = self.disk / "B" / "SLANGIDE"
        home.mkdir()
        (home / "SLANGIDE.DAT").write_bytes(setup()["editor_dat"])
        (home / "SOURCE.SL").write_bytes(crlf("MAIN()\nBEGIN\nEND;\n"))
        self.start(cmdline="B:\\SLANGIDE")
        self.wait_editor()
        self.load("SOURCE.SL")
        self.wait_editor()
        self.assertEqual(self.m.x1_cur_drive(), 1)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_bdos_wboot(0x5F, 1, 1000)
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1)
        self.assertEqual(self.m.x1_console().decode("latin-1").count("LSX stopped after the run"), 1)
        self.assertEqual(self.m.x1_peek(self.ksym["K_LSXSEEN"]), 1)
        self.assertEqual(self.m.x1_cur_drive(), 0)
        self.assertIsNotNone(self.efile("SLANGIDE.SWP"))


class Links(X1Run):
    """ESC C and ESC W link stand-alone (the x1 runtime's own fragments);
    ESC R with lib/x1_ide.asm's. The COM written after either runs in LSX
    with no IDE as slangc's does."""

    SOURCE = crlf('MAIN()\nBEGIN\n  VAR I;\n  FOR I = 1 TO 3 [ PRINT(I, " "); ];\n  PRINT(/, "DONE");\nEND;\n')

    def com_after(self, first):
        self.start(self.SOURCE)
        self.cmd(first)
        if first == "R":
            self.to_gate()
            self.back()
        else:
            self.wait_editor(COMPILE_STEPS)
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Wrote SOURCE.COM", self.screen()[23])
        return (self.home / "SOURCE.COM").read_bytes()

    def test_after_esc_c_and_after_esc_r(self):
        jp_return = bytes([0xC3, self.lay["RT_RETURN"] & 0xFF, self.lay["RT_RETURN"] >> 8])
        theirs = slangc_com(self.SOURCE)
        after_c = self.com_after("C")
        (self.home / "SOURCE.COM").unlink()
        after_r = self.com_after("R")
        self.assertEqual(after_c, after_r)
        self.assertNotIn(jp_return, after_c)
        (screen, _), (their_screen, _) = self.run_both(after_c, theirs)
        self.assertEqual(screen, their_screen)

    def test_esc_w_after_esc_r_compiles_again(self):
        self.start(self.SOURCE)
        self.cmd("R")
        self.to_gate()
        self.back()
        self.assertEqual(self.ide()[self.lay["IDE_LINKMODE"]], 0)
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.ide()[self.lay["IDE_LINKMODE"]], 0xFF)


class Again(X1Run):
    """ESC R again on the same text runs the last ESC R's output
    without a compile (the text, the program and the other files unchanged,
    the output's CRC the same); anything else compiles as before."""

    SOURCE = crlf('VAR G = 5;\nMAIN()\nBEGIN\n  PRINT("G", G, /);\n  G = G + 1;\nEND;\n')

    def page_at(self, page):
        pt = self.ksym["EM_PT"] + 3 * page
        return self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16

    def run_r(self):
        """ESC R -> (the program's screen at the wait, whether the last output
        ran again: the compiler's line in the IDE's screen copy)."""
        self.cmd("R")
        screen = self.to_gate()
        again = "The text is the same" in "\n".join(self.copy())
        return screen, again

    def to_start(self):
        """ESC R -> the seconds (4MHz) to the program's start (0100H)."""
        c0 = self.m.x1_cycles()
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        return (self.m.x1_cycles() - c0) / 4e6

    def test_the_same_text_runs_the_last_output(self):
        self.start(self.SOURCE)
        first = self.to_start()
        screen = self.to_gate()
        self.assertNotIn("The text is the same", "\n".join(self.copy()))
        self.assertEqual(self.back(), "Run ended: END")
        second = self.to_start()
        screen2 = self.to_gate()
        self.assertIn("The text is the same", "\n".join(self.copy()))
        for s in (screen, screen2):                       # (G from its first value again)
            self.assertTrue(any(r.startswith("G5") for r in s), s)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertLess(second, first / 2)
        print(f"\n[x1] ESC R to the program's start: {first:.2f} s, again on the same text: {second:.2f} s at 4MHz")

    def test_what_compiles_again(self):
        for name in ("a change", "ESC C", "the output changed", "the map not written"):
            with self.subTest(name=name):
                self.start(self.SOURCE)
                if name == "the map not written":            # (16H fails once)
                    self.m.x1_bdos_fail(0x16, 1, 1)
                self.run_r()
                self.back()
                if name == "a change":
                    self.ed_keys("ENTER")
                elif name == "ESC C":
                    self.cmd("C")
                    self.wait_editor(COMPILE_STEPS)
                elif name == "the output changed":           # (a program that wrote the EMM)
                    at = self.page_at(self.lay["PG_OUT0"]) + 0x0100
                    self.m.x1_emm_poke(at, self.m.x1_emm_peek(at) ^ 0xFF)
                screen, again = self.run_r()
                self.assertFalse(again)
                self.assertTrue(any(r.startswith("G5") for r in screen), screen)
                self.back()

    def test_a_map_not_written_after_a_reusable_one(self):
        # (2nd session): ESC R (its CRC kept), ESC C, ESC R with
        # SOURCE.MAP not written (the same output, the same CRC): the next
        # ESC R compiles (the guard 0: not 0004H), writes the map, and runs
        self.start(self.SOURCE)
        self.run_r()
        self.back()
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.m.x1_bdos_fail(0x16, 1, 1)
        self.assertFalse(self.run_r()[1])
        self.back()
        self.assertEqual(self.ide()[self.lay["IDE_RUNGUARD"]:self.lay["IDE_RUNGUARD"] + 2], b"\0\0")
        (self.home / "SOURCE.MAP").unlink(missing_ok=True)
        screen, again = self.run_r()
        self.assertFalse(again)
        self.assertTrue(any(r.startswith("G5") for r in screen), screen)
        self.assertTrue((self.home / "SOURCE.MAP").exists())
        self.assertEqual(self.back(), "Run ended: END")

    def test_an_include_is_taken_as_it_was(self):
        # the text alone decides (an #INCLUDE file changed outside
        # the IDE is not seen: ESC C once)
        (self.home / "LIB.SL").write_bytes(crlf("CONST K = 5;\n"))
        self.start(crlf('#INCLUDE "LIB.SL"\nMAIN()\nBEGIN\n  PRINT("G", K, /);\nEND;\n'))
        self.assertFalse(self.run_r()[1])
        self.back()
        (self.home / "LIB.SL").write_bytes(crlf("CONST K = 7;\n"))
        screen, again = self.run_r()
        self.assertTrue(again)
        self.assertTrue(any(r.startswith("G5") for r in screen), screen)
        self.back()
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        screen, again = self.run_r()
        self.assertFalse(again)
        self.assertTrue(any(r.startswith("G7") for r in screen), screen)
        self.back()

    def test_a_built_library_again(self):
        # #INCLUDE TILELIB.LIB (the built library, as TILETEST):
        # ESC R again on the same text, much sooner, the last compile's output
        import build
        from x1.harness_x1 import BUILD
        from x1.test_x1_libbin import INCLUDE                # (where the build took it)
        (self.home / "TILELIB.LIB").write_bytes((INCLUDE / "TILELIB.LIB").read_bytes())
        self.start(crlf('#INCLUDE "TILELIB.LIB"\nMAIN()\nBEGIN\n  PRINT("T", /);\nEND;\n'))
        csym = build.symbols(BUILD / "COMP.sym")
        c0 = self.m.x1_cycles()
        self.cmd("R")
        self.m.x1_break_at(csym["C_RESULT"])
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_peek(csym["X_LIBANY"]), 1)   # (the built library taken)
        self.m.x1_break_at(0x0100)
        try:
            self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        finally:
            self.m.x1_break_at(65536)
        first = (self.m.x1_cycles() - c0) / 4e6
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")
        second = self.to_start()
        self.to_gate()
        self.assertIn("The text is the same", "\n".join(self.copy()))
        self.assertEqual(self.back(), "Run ended: END")
        self.assertLess(second, first / 3)
        print(f"\n[x1] #INCLUDE TILELIB.LIB: ESC R to the start {first:.2f} s, again {second:.2f} s at 4MHz")

    def test_an_error_compiles_again(self):
        self.start(crlf("MAIN()\nBEGIN\n  X = 1;\nEND;\n"))
        for _ in range(2):
            self.cmd("R")
            with self.assertRaises(AssertionError):         # ("Compile failed. Press a key.")
                self.wait_editor(COMPILE_STEPS)
            self.assertIn("Line 3: Undefined name", "\n".join(self.copy()))
            self.assertNotIn("The text is the same", "\n".join(self.copy()))
            self.key(ord(" "))
            self.wait_editor(COMPILE_STEPS)

    def test_break_then_end(self):
        # the first run stopped by BREAK, the second (the last
        # output again) ends: its own reason
        self.start(crlf('MAIN()\nBEGIN\n  WHILE INKEY(0) == 0 [ ];\n  PRINT("E");\nEND;\n'))
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.m.x1_run(COMPILE_STEPS)
        self.m.x1_break_at(65536)
        self.m.x1_run(200_000)
        self.m.x1_break_key(1)
        self.assertEqual(self.back_by_itself(), "Run ended: BREAK")
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertIn("The text is the same", "\n".join(self.copy()))
        self.m.x1_run(500_000)
        self.m.x1_key(DOWN, ord("a"))
        self.m.x1_run(300_000)
        self.m.x1_key(NONE, 0)
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")

    def test_esc_w_after_compiles_stand_alone(self):
        # ESC R, ESC R (again), ESC W: a stand-alone compile, a
        # COM that runs in LSX
        self.start(self.SOURCE)
        self.run_r()
        self.back()
        self.assertTrue(self.run_r()[1])
        self.back()
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Wrote SOURCE.COM", self.screen()[23])
        self.assertEqual(self.ide()[self.lay["IDE_LINKMODE"]], 0xFF)
        rows = self.run_com((self.home / "SOURCE.COM").read_bytes())
        self.assertTrue(any(r.startswith("G5") for r in rows), rows)


class MusicSample(X1Run):
    """samples-x1/MUSIC.SL with its files: the Arkos player at 8000H, the
    song, the effects. The model's PSG keeps what was written last."""
    SAMPLES = Path(__file__).resolve().parents[2] / "samples-x1"
    DATA = ("PSGAKM.BIN", "BGM.AKM", "SE.AKX")

    def put_data(self, folder):
        for name in self.DATA:
            (folder / name).write_bytes((self.SAMPLES / name).read_bytes())

    def volumes(self):
        return [self.m.x1_psg(r) for r in (8, 9, 10)]

    def quiet(self):
        """The volumes 0 and the mixer 3FH (no tone, no noise, both joystick ports input)."""
        self.assertEqual([self.m.x1_psg(r) for r in (7, 8, 9, 10)], [0x3F, 0, 0, 0])

    def play(self, frames=40):
        """Into the loop, then FRAMES more times round it (the player's
        once-a-frame entry, 8018H): the song has set a volume."""
        self.m.x1_vsync(1)
        for frame in range(frames + 1):
            self.m.x1_break_at(0x8018)
            result = self.m.x1_run(COMPILE_STEPS if frame == 0 else 200_000)
            self.m.x1_break_at(65536)
            self.assertEqual(result, 3, f"not playing (frame {frame}, PC {self.m.x1_reg(0):04X})")
            self.m.x1_run(1)
        self.assertEqual(self.m.x1_psg(7) & 0xC0, 0)                      # (joystick ports input)
        volumes = self.volumes()                                          # (written: 0-15, the
        self.assertTrue(all(v <= 15 for v in volumes) and any(volumes), volumes)   #  model starts at FFH)

    def test_space_ends_it(self):
        self.put_data(self.home)
        self.start((self.SAMPLES / "MUSIC.SL").read_bytes(), name="MUSIC.SL")
        self.cmd("R")
        self.play()
        # 2: the effect, channel B (H = 1, L = 1); P: the pause with interrupts off
        for key, entry, check in ((ord("2"), 0x8012, lambda: self.m.x1_reg(5) == 0x0101),
                                  (ord("P"), 0x8009, lambda: self.m.x1_reg(8) == 0)):
            self.m.x1_key(DOWN, key)
            self.m.x1_break_at(entry)
            self.assertEqual(self.m.x1_run(2_000_000), 3, f"no call of {entry:04X}")
            self.m.x1_break_at(65536)
            self.assertTrue(check(), f"{entry:04X}: HL {self.m.x1_reg(5):04X}, IFF1 {self.m.x1_reg(8)}")
            self.m.x1_key(NONE, 0)
            self.m.x1_run(300_000)
        self.assertIn("PAUSED", self.vram())
        self.assertEqual(self.m.x1_psg(7), 0x3F)                          # (paused: both ports input)
        self.m.x1_key(DOWN, ord(" "))                                     # (let go a few
        self.m.x1_run(300_000)                                            #  frames later)
        self.m.x1_key(NONE, 0)
        screen = self.to_gate()
        self.assertIn("ARKOS TRACKER MUSIC", screen)
        self.quiet()
        self.assertEqual(self.back(), "Run ended: END")

    def test_break_ends_it_quiet(self):
        # BREAK while it plays (the runtime sees it in VSYNC and INKEY): the
        # program does not call the player's end, the gate makes the PSG quiet
        self.put_data(self.home)
        self.start((self.SAMPLES / "MUSIC.SL").read_bytes(), name="MUSIC.SL")
        self.cmd("R")
        self.play()
        self.m.x1_break_key(1)
        self.assertEqual(self.back_by_itself(), "Run ended: BREAK")   # (no key)
        self.quiet()

    def test_without_its_files(self):
        self.start((self.SAMPLES / "MUSIC.SL").read_bytes(), name="MUSIC.SL")
        self.cmd("R")
        screen = self.to_gate()
        self.assertIn("PSGAKM.BIN, BGM.AKM AND SE.AKX MUST BE IN THIS FOLDER.", screen)
        self.assertEqual(self.back(), "Run ended: END")

    def test_the_com_from_lsx_ends_quiet(self):
        # ESC W's COM run from LSX (no IDE to make the PSG quiet after it):
        # SPACE ends it and the player itself leaves the volumes 0
        self.start((self.SAMPLES / "MUSIC.SL").read_bytes(), name="MUSIC.SL")
        self.cmd("W")
        self.wait_editor(COMPILE_STEPS)
        self.assertIn("Wrote MUSIC.COM", self.screen()[23])
        com = (self.home / "MUSIC.COM").read_bytes()
        self.put_data(self.home)
        self.m.x1_init(TPA_TOP, 1)
        self.m.x1_disk(str(self.disk).encode())
        self.m.x1_set_cwd(0, b"SLANGIDE")                                 # (run there, as a person does)
        self.m.x1_load(0x0100, com, len(com))
        self.m.x1_cmdline(b"")
        self.play()
        self.m.x1_key(DOWN, ord(" "))
        self.assertEqual(self.m.x1_run(RUN_STEPS), 1, f"not back in LSX (PC {self.m.x1_reg(0):04X})")
        self.m.x1_key(NONE, 0)
        self.quiet()                                                      # (MUSIC.SL's own end)


class MapTests:
    """ESC M right after a start: "No map yet" (KSTART.ASM KS_NOMAP). The
    storage keeps its pages from start to start and the start's D_LOAD
    clears only SLANGIDE.DAT's: the last session's map was shown (or, under
    a new E:SLANGIDE.SWP, the EMM's old bytes as a map), 0.2.0 too. A
    compile's map stays within the start, a run and back included."""
    NOMAP = "No map yet: compile first (ESC C)."
    SOURCE = crlf('MAIN()\nBEGIN\n  PRINT("M", /);\nEND;\n')

    def map_shown(self):
        """ESC M -> (its first row, the message row); BREAK back."""
        self.cmd("M")
        self.wait_editor()
        rows = self.screen()
        self.ed_keys("BREAK")
        self.wait_editor()
        return rows[0].rstrip(), rows[23].rstrip()

    def compiled_then_quit(self):
        self.start(self.SOURCE)
        self.assertEqual(self.map_shown()[1], self.NOMAP)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.map_shown()[0], "SLANG map")
        self.cmd("Q")
        self.run_to_lsx(COMPILE_STEPS)

    def test_no_map_on_a_second_start(self):
        self.compiled_then_quit()
        self.start(self.SOURCE)
        self.assertEqual(self.map_shown()[1], self.NOMAP)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(self.map_shown()[0], "SLANG map")

    def test_the_map_within_a_start(self):
        self.start(self.SOURCE)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        first, message = self.map_shown()
        self.assertEqual(first, "SLANG map")
        self.assertTrue(message.startswith("Map. 1 as written"), message)
        self.cmd("R")
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.map_shown()[0], "SLANG map")


class MapAtStart(MapTests, X1Run):
    """The EMM as it is (E: not formatted)."""

    def test_old_bytes_under_a_new_swap_file(self):
        # used as it is and a map there, then FORMAT E: (the bytes stay): the
        # new E:SLANGIDE.SWP's map page holds the EMM's old bytes
        self.compiled_then_quit()
        self.m.x1_edisk(1, 0x200)
        self.start()
        self.assertIsNotNone(self.efile("SLANGIDE.SWP"))
        self.assertEqual(self.map_shown()[1], self.NOMAP)


class SwpMapAtStart(MapTests, X1Run):
    """E:SLANGIDE.SWP (E: formatted)."""

    def setUp(self):
        super().setUp()
        self.emm(EMM_512K, edisk=True)


if __name__ == "__main__":
    unittest.main()
