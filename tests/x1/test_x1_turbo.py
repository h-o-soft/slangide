"""x1 host: the turbo's DMA for the EMM (src/x1/kernel/EMM.ASM
EM_DMA, KSTART.ASM KS_DMAPROBE) and its CTC watching BREAK while a program
runs (RUNGATE.ASM)."""
import ctypes
import unittest

from x1.harness_x1 import X1Machine, setup
from x1.test_x1_compiler import COMPILE_STEPS, crlf
from x1.test_x1_run import X1Run

TURBO = 0x1FA2


def setUpModule():
    setup()


class Dma(X1Machine):

    def turbo(self, ctc=TURBO, dma=1, loadboth=0, exact=0):
        """A fresh start on that machine, to the key wait."""
        self.start()
        self.m.x1_turbo(ctc, dma, loadboth, exact)
        win = self.lay["WIN_BASE"]
        self.m.x1_poke(win + 0x200, 0x5A)                        # (past the probe's pattern: the mark)
        pattern = bytes((((win + i) >> 8) + (win + i) + 1) & 255 for i in range(0x200))
        self.m.x1_load(win + 0x800, pattern, 0x200)             # (where it reads to: the pattern already)
        for i, b in enumerate(pattern):                         # (and in the EMM, as a start before left it:
            self.m.x1_emm_poke(0x600 + i, b)                    #  PG_DEMO at 600H)
        self.to_key_wait()
        return self.m.x1_peek(self.ksym["EM_DMAON"])

    def test_used_on_a_turbo(self):
        self.assertEqual(self.turbo(), 1)
        self.assertGreater(self.m.x1_dma_transfers(), 2)        # (the probe's 2, then the DAT)

    def test_not_used_elsewhere(self):
        # a plain X1 (no CTC, or an FM board's): the DMA's and CTC's ports not
        # touched; a turbo whose EMM does not answer the DMA, or a
        # DMA that moves N bytes for N (not N + 1): found at the start
        for name, args in (("plain", (0, 0)), ("FM board", (0x0706, 1)), ("EMM not answering", (TURBO, 2)),
                           ("N bytes", (TURBO, 1, 0, 1)), ("N + 2 bytes", (TURBO, 1, 0, 2)),
                           ("a RAM write lost", (TURBO, 1, 0, 3)), ("an EMM write lost", (TURBO, 1, 0, 4))):
            with self.subTest(name):
                self.assertEqual(self.turbo(*args), 0)
                if name in ("plain", "FM board"):
                    self.assertEqual((self.m.x1_ctc0(5), self.m.x1_ctc0(6)), (0, 0))   # (no write at all)
                self.assertEqual(self.m.x1_violation(), 0)

    def test_reads_and_writes_where_meant(self):
        # LOAD of the source's address only (and of both): reads to two RAM
        # places in a row, writes from them, the bytes around untouched
        for loadboth in (0, 1):
            with self.subTest(loadboth=loadboth):
                self.assertEqual(self.turbo(loadboth=loadboth), 1)
                page = self.lay["PG_DATA"]
                data = bytes((i * 7 + 3) & 255 for i in range(0x800))
                self.m.x1_load(0xC000, data, len(data))
                self.assertEqual(self.call("K_SWRITE", af=page << 8, hl=0, de=0xC000, bc=0x800)[1], 0)
                for at in (0xC900, 0xD200):
                    self.m.x1_load(at - 16, b"\xA5" * (0x800 + 32), 0x800 + 32)
                    before = self.m.x1_dma_transfers()
                    self.assertEqual(self.call("K_SREAD", af=page << 8, hl=0, de=at, bc=0x800)[1], 0)
                    self.assertEqual(self.m.x1_dma_transfers(), before + 1)
                    got = bytes(self.m.x1_peek(at - 16 + i) for i in range(0x800 + 32))
                    self.assertEqual(got, b"\xA5" * 16 + data + b"\xA5" * 16)

    def test_short_copies_by_the_cpu(self):
        self.assertEqual(self.turbo(), 1)
        page = self.lay["PG_DATA"]
        for call in ("K_SREAD", "K_SWRITE"):                    # (writes too)
            for count, by_dma in ((255, 0), (256, 1), (0x2000, 1)):   # (from 256)
                for ram in (0xC000, 0xC100):
                    with self.subTest(call=call, count=count, ram=ram):
                        before = self.m.x1_dma_transfers()
                        self.assertEqual(self.call(call, af=page << 8, hl=0, de=ram, bc=count)[1], 0)
                        self.assertEqual(self.m.x1_dma_transfers() - before, by_dma)

    def copies(self, count, by_dma):
        """count bytes written to PG_DATA and read back, each way with guards
        that differ on the two sides: the payload and the byte after it."""
        page = self.lay["PG_DATA"]
        data = bytes((i * 29 + count) & 255 for i in range(count))
        self.m.x1_load(0xC000, b"\x5A" * 0x2000, 0x2000)          # the EMM: 5A
        self.call("K_SWRITE", af=page << 8, hl=0, de=0xC000, bc=0x2000)
        self.m.x1_load(0xC000, data + b"\xC3" * 16, count + 16)    # RAM after the payload: C3
        before = self.m.x1_dma_transfers()
        self.assertEqual(self.call("K_SWRITE", af=page << 8, hl=0, de=0xC000, bc=count)[1], 0)
        self.m.x1_load(0xC000, b"\xA5" * 0x2010, 0x2010)          # RAM to read into: A5
        self.assertEqual(self.call("K_SREAD", af=page << 8, hl=0, de=0xC000, bc=count)[1], 0)
        self.assertEqual(self.m.x1_dma_transfers() - before, 2 * by_dma)
        got = bytes(self.m.x1_peek(0xC000 + i) for i in range(count + 1))
        self.assertEqual(got, data + b"\xA5")                     # the read: nothing past count
        if count < 0x2000:
            self.assertEqual(self.call("K_SREAD", af=page << 8, hl=count, de=0xC000, bc=1)[1], 0)
            self.assertEqual(self.m.x1_peek(0xC000), 0x5A)          # the write: nothing past count

    def test_256_by_the_dma_exactly(self):
        # 256 bytes by the DMA, each way
        self.assertEqual(self.turbo(), 1)
        for count in (256, 257, 511):
            with self.subTest(count=count):
                self.copies(count, 1)

    def test_cpu_copies_of_any_count(self):
        # the CPU's loops count 256 at a time:
        # reads and writes of each count, around 256
        self.assertEqual(self.turbo(dma=0), 0)
        for count in (1, 2, 255, 256, 257, 511, 512, 513, 0x1FFF, 0x2000):
            with self.subTest(count=count):
                self.copies(count, 0)

    def test_speed(self):
        page = self.lay["PG_DATA"]
        times = {}
        for dma in (0, 1):
            self.turbo(dma=dma)
            self.m.x1_called_cycles.restype = ctypes.c_ulonglong
            before = self.m.x1_cycles()
            self.call("K_SREAD", af=page << 8, hl=0, de=0xC000, bc=0x2000)
            times[dma] = (self.m.x1_called_cycles() - before) / 4000
        print(f"\n[x1] 8K from the EMM: CPU {times[0]:.1f} ms, DMA {times[1]:.1f} ms")
        self.assertLess(times[1] * 4, times[0])


HANG = crlf("MAIN()\nBEGIN\n  WHILE 1 [ ];\nEND;\n")
DONE = crlf("MAIN()\nBEGIN\n  PRINT(\"OK\");\nEND;\n")


class CtcBreak(X1Run):
    """The CTC's channel 0 looks at BREAK while a program runs."""

    MACHINE = (TURBO, 1, 0, 0)

    def start(self, text=None, name="SOURCE.SL", **kw):
        if kw or text is None and not hasattr(self, "esym"):
            X1Machine.start(self, **kw)
            self.m.x1_turbo(*self.MACHINE)
            return
        if text is not None:
            (self.home / name).write_bytes(text)
        X1Machine.start(self)
        self.m.x1_turbo(*self.MACHINE)
        self.wait_editor()
        if text is not None:
            self.load(name)

    def running(self, source, steps=3_000_000):
        """ESC R: the program started and run a while."""
        self.start(source)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_run(steps), 0)
        self.assertEqual(self.m.x1_peek(self.ksym["G_REASON"]), 0xFF)          # (still running)

    def lsx_entry(self):
        return self.m.x1_peek(0xEEC0) | self.m.x1_peek(0xEEC1) << 8

    def test_ticks_without_break_change_nothing(self):
        # T5-1: many ticks, no BREAK: RT_PEND stays 0, the program runs
        self.running(HANG, 20_000_000)
        self.assertGreater(self.m.x1_ctc0(2), 50)
        self.assertEqual((self.m.x1_ctc0(3), self.m.x1_ctc0(4)), (0xA5, 256))     # (timer, by 256, 256)
        self.assertEqual(self.m.x1_peek(self.lay["RT_PEND"]), 0)
        self.assertEqual(self.lsx_entry(), self.ksym["G_TICK"])

    def test_a_loop_stopped_by_break(self):
        # a loop that calls no runtime: BREAK brings it back; channel 0
        # stopped, LSX's entry back, the CTC not left "in service" (RETI)
        self.running(HANG)
        self.m.x1_break_key(1)
        self.assertEqual(self.back_by_itself(), "Run ended: BREAK")
        self.assertEqual((self.m.x1_ctc0(0), self.m.x1_ctc0(1)), (0, 0))
        self.assertEqual(self.lsx_entry(), 0xDF79)
        # again: started again, LSX's entry kept right
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_run(2_000_000), 0)
        self.assertEqual(self.m.x1_ctc0(0), 1)
        self.assertEqual(self.m.x1_peek(self.ksym["G_CTC0V"]) | self.m.x1_peek(self.ksym["G_CTC0V"] + 1) << 8,
                         0xDF79)

    def test_ret_instead_of_reti_is_seen(self):
        # the test above is sensitive to the RETI: with RET there
        # the CTC stays in service
        self.running(HANG)
        at = self.ksym["G_TICK"]
        for i in range(80):
            if self.m.x1_peek(at + i) == 0xED and self.m.x1_peek(at + i + 1) == 0x4D:
                self.m.x1_poke(at + i, 0xC9)
                self.m.x1_poke(at + i + 1, 0x00)
        self.m.x1_break_key(1)
        self.to_return_up()                                 # (no key after BREAK)
        self.m.x1_break_key(0)
        self.assertEqual(self.m.x1_ctc0(1), 1)

    def test_break_inside_a_deferred_section(self):
        # RT_CRIT: only RT_PEND; out of the section, the next tick goes back
        self.running(HANG)
        self.m.x1_poke(self.lay["RT_CRIT"], 1)
        self.m.x1_break_key(1)
        self.assertEqual(self.m.x1_run(1_000_000), 0)
        self.m.x1_break_key(0)
        self.assertEqual(self.m.x1_peek(self.lay["RT_PEND"]), 1)
        self.assertEqual(self.m.x1_peek(self.ksym["G_REASON"]), 0xFF)
        self.m.x1_poke(self.lay["RT_CRIT"], 0)
        self.assertEqual(self.back_by_itself(), "Run ended: BREAK")

    def test_break_deferred_by_a_file_call(self):
        # a tick with BREAK down inside FOPEN's BDOS call
        # (the runtime's deferred-break section), BREAK up before the section
        # ends: RT_PEND, and the section's exit (__RTEXIT) goes back with BREAK
        self.start(crlf('MAIN()\nBEGIN\n  FOPEN(0, "OUT.TXT", 3);\n  MEM[$C800] = 1;\n  WHILE 1 [ ];\nEND;\n'))
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_poke(0xC800, 0)                         # (FOPEN's exit takes it: never
                                                          #  past it)
        ints = self.m.x1_ctc0(2)
        self.m.x1_tick_on_bdos(0x16)
        self.to_return_up()
        self.assertGreater(self.m.x1_ctc0(2), ints)
        self.assertEqual(self.m.x1_peek(self.ksym["G_INCRIT"]), 0)          # (out of the section by then)
        self.assertEqual(self.m.x1_peek(0xC800), 0)
        self.assertTrue(self.finish_back().startswith("Run ended: BREAK"))
        self.assertTrue((self.home / "OUT.TXT").exists())

    def test_the_hardware_check_samples(self):
        # docs/x1-hw-manual-check.md's three samples as it runs them (ESC R):
        # HELLO to its end, LOOP and FILE (after CLOSED) stopped by BREAK
        import re
        from pathlib import Path
        doc = Path(__file__).resolve().parents[2] / "docs/x1-hw-manual-check.md"
        if not doc.exists():
            self.skipTest("the machine check's guide is not in this checkout")
        text = doc.read_text(encoding="utf-8")
        hello, loop, file = (crlf(b) for b in re.findall(r"```\n(.*?)```", text, re.S) if "MAIN()" in b)
        self.assertTrue(any("HELLO, X1" in r for r in self.run_ide(hello)))
        self.assertEqual(self.back(), "Run ended: END")
        for source in (loop, file):
            with self.subTest(source=source.splitlines()[2]):
                (self.home / "OUT.TXT").unlink(missing_ok=True)
                if source is file:
                    self.m.x1_bdos_di(0x10, 1)                  # (the close back with interrupts off, as on an HDD)
                self.running(source, 20_000_000)
                self.m.x1_bdos_di(0x10, 0)
                if source is file:
                    self.assertTrue(any(r.startswith("CLOSED") for r in self.vram()))
                self.m.x1_break_key(1)
                self.assertEqual(self.back_by_itself(), "Run ended: BREAK")
        self.assertEqual((self.home / "OUT.TXT").read_bytes()[:1], b"A")

    def test_bdos_back_with_interrupts(self):
        # B3: a call LSX leaves with interrupts off: through 0005H (RT_BDOS)
        # they are on again while the CTC watches, when they were on as it was
        # called (off: left off); straight to LSX's otherwise
        self.running(HANG)
        self.m.x1_bdos_di(0x19, 1)
        self.assertEqual(self.m.x1_peek(self.lay["RT_BDOS"] + 1) | self.m.x1_peek(self.lay["RT_BDOS"] + 2) << 8,
                         self.ksym["G_BDOSEI"])
        for iff in (1, 0):
            with self.subTest(iff=iff):
                self.m.x1_set_iff(iff)
                self.assertEqual(self.m.x1_call(0x0005, 0, 0x0019, 0, 0, 0xC800, 0xFFF0, 100_000), 3)
                self.assertEqual(self.m.x1_called_reg(8), iff)
        # a tick taken as the first LD A,I ends (IFF2 read as 0
        # on an NMOS Z80): still back with interrupts on
        self.m.x1_set_iff(1)
        self.m.x1_tick_at(self.ksym["G_BDOSEI"])
        ints = self.m.x1_ctc0(2)
        self.assertEqual(self.m.x1_call(0x0005, 0, 0x0019, 0, 0, 0xC800, 0xFFF0, 100_000), 3)
        self.assertEqual(self.m.x1_ctc0(2), ints + 1)
        self.assertEqual(self.m.x1_called_reg(8), 1)
        self.m.x1_bdos_di(0x19, 0)


class NoCtc(CtcBreak):
    """A plain X1 (no CTC): nothing of the CTC is touched, RT_BDOS straight
    to LSX's, BREAK only where the runtime looks."""

    MACHINE = (0, 0, 0, 0)
    test_ticks_without_break_change_nothing = test_a_loop_stopped_by_break = None
    test_ret_instead_of_reti_is_seen = test_break_inside_a_deferred_section = None
    test_break_deferred_by_a_file_call = test_the_hardware_check_samples = None

    def test_ports_not_touched_by_a_run(self):
        # a run on a plain X1 and on one with an FM board's CTC:
        # no write to the CTC's channel 0 or the DMA, LSX's entry kept
        self.running(HANG)
        self.assertEqual((self.m.x1_ctc0(5), self.m.x1_ctc0(6)), (0, 0))
        self.assertEqual(self.m.x1_peek(0xEEC0) | self.m.x1_peek(0xEEC1) << 8, 0xDF79 if self.MACHINE[0] else 0)

    def test_bdos_back_with_interrupts(self):
        self.running(HANG)
        self.assertNotEqual(self.m.x1_peek(self.lay["RT_BDOS"] + 1) | self.m.x1_peek(self.lay["RT_BDOS"] + 2) << 8,
                            self.ksym["G_BDOSEI"])
        self.m.x1_bdos_di(0x19, 1)
        self.assertEqual(self.m.x1_call(self.lay["RT_BDOS"], 0, 0x0019, 0, 0, 0xC800, 0xFFF0, 100_000), 3)
        self.assertEqual(self.m.x1_called_reg(8), 0)
        self.m.x1_bdos_di(0x19, 0)
        self.assertEqual((self.m.x1_ctc0(2), self.m.x1_ctc0(3)), (0, 0))


class FmBoard(NoCtc):
    """A plain X1 with an FM board's CTC (LSX's _CTC 0706H): not a turbo."""

    MACHINE = (0x0706, 0, 0, 0)


if __name__ == "__main__":
    unittest.main()
