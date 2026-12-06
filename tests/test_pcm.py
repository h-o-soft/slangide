"""PCM_PLAY, PCM_LOOP, PCM_UPDATE and PCM_STOP (runtime/libzxn_base.asm).

The runtime copies the sound from its pages into a 1,024-byte ring in WORK
(PCM_BUF), and the zxnDMA sends the ring to the DAC (port FFDFH) over and
over: burst mode with a prescaler (875kHz / prescaler bytes a second) and
auto restart. PCM_UPDATE(), once a frame, reads where the DMA is and fills
what it has sent with what comes next (MMU2 borrowed, interrupts off), then
80H (silence) after the end; once a ring's worth of silence has been
written behind the DMA, the sound's last byte has gone, and it stops.
Stopping (PCM_STOP, the end, PCM_PLAY before its own sound) also puts the
DAC back to 80H with an OUT, and so does the IDE after a run. The model's
DMA (tests/machine.c) moves the bytes in time and keeps every byte that
reaches the DAC with its time and whether the DMA or an OUT wrote it: the
sound cannot be heard here, so the tests look at those bytes and times.

The sounds are put into their pages as the program starts. Their bytes
differ with the position and are never 80H, so each sound shows in the
DAC's bytes as one run between runs of silence."""
import ctypes
import re
import unittest

from harness import ROOT, setup
from test_compiler import CompilerMachine

STEPS = 400_000_000
FRAME = 560_000          # T-states of a frame in the model (28MHz)
RING = 1024
CAPS_HELD, SPACE_HELD = (0, 0xFE), (7, 0xFE)   # row, bits (0: held): BREAK


def setUpModule():
    lib = setup()["lib"]
    lib.nx_dac_time.restype = ctypes.c_ulonglong
    lib.nx_frame_length.argtypes = [ctypes.c_ulong]
    lib.nx_dma_writes.restype = ctypes.c_ulong


def sound(size, salt=0, avoid=b""):
    """Bytes that differ with their position and are never 80H (silence)
    nor any of `avoid`."""
    out = bytearray()
    for i in range(size):
        b = (i * 7 + (i >> 8) * 13 + (i >> 13) * 29 + salt + 1) & 255
        while b == 0x80 or b in avoid:
            b = (b + 1) & 255
        out.append(b)
    return bytes(out)


def prescaler(hz):
    return (875000 + hz // 2) // hz


def per_frame(hz, frame=FRAME):
    return frame / (prescaler(hz) * frame / 17500)


def runs(got):
    """The DAC's bytes as [(sound, silence after it)], and the silence before."""
    out, i = [], 0
    while i < len(got) and got[i] == 0x80:
        i += 1
    lead = i
    while i < len(got):
        j = i
        while j < len(got) and got[j] != 0x80:
            j += 1
        k = j
        while k < len(got) and got[k] == 0x80:
            k += 1
        out.append((got[i:j], k - j))
        i = k
    return out, lead


UNTIL_DONE = "  N = 0; WHILE PCM_UPDATE() BEGIN ZXN_VSYNC(); N = N + 1; END;\n"

IFF = """#ASM
 LD A,I
 LD HL,0
 JP PO,{label}
 INC HL
{label}:
 LD (_V_{var}),HL
#END
"""


def program(body, prints="", head=""):
    return f"""VAR N, R, R1, R2, R3, I, J, M1, M2, E1, E2, E3, E4, V, A, OLD;
{head}
MAIN()
BEGIN
{body}
  PRINT(N{prints}, /);
END;
"""


def frames(n, into="R"):
    """n frames, PCM_UPDATE() once in each: `into` sums what it gave."""
    return f"  FOR I = 1 TO {n} BEGIN {into} = {into} + PCM_UPDATE(); ZXN_VSYNC(); END;\n"


class PcmMachine(CompilerMachine):
    # (function, hook): hook(n) is called at the function's entry on its nth call (1, 2, ...)
    hook = None

    def run_to(self, address, steps=60_000_000):
        """As Machine.run_to, but a HALT (ZXN_VSYNC) does not stop the run
        of the program itself (the frame interrupt ends it), and the hook
        sees each call of its function."""
        if address != self.lay["RT_RETURN"]:
            return super().run_to(address, steps)
        self.m.nx_break_at(address)
        at = self.hook_at if self.hook else 65536
        calls, start = 0, self.m.nx_total_steps()
        while True:
            # (one budget for the whole run, however often the hook stops it)
            left = steps - (self.m.nx_total_steps() - start)
            if left <= 0:
                result = 0
                break
            self.m.nx_break_also(at)
            result = self.m.nx_run(left, 0)
            self.m.nx_break_also(65536)
            if result != 3 or self.m.nx_reg(0) != at:
                break
            calls += 1
            self.hook[1](calls)
            self.m.nx_run(1, 0)
        self.m.nx_break_at(65536)
        return result

    def put(self, *sounds, then=None):
        """(page, bytes) into the pages as the program starts."""
        def on_launch(map_):
            if self.hook:
                self.hook_at = map_["P"][self.hook[0]][0]
            for page, data in sounds:
                for i, b in enumerate(data):
                    self.m.nx_phys_poke(page + i // 8192, i % 8192, b)
            if then:
                then(map_)
        return on_launch

    def run_ok(self, source, on_launch=None):
        run = self.compile_run(source, on_launch=on_launch or self.put())
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END", run.screen)
        return run

    def dac(self):
        """The bytes the DMA sent to the DAC, and their times."""
        sent = [i for i in range(self.m.nx_dac_count()) if self.m.nx_dac_by_dma(i)]
        return bytes(self.m.nx_dac_value(i) for i in sent), [self.m.nx_dac_time(i) for i in sent]

    def writes(self):
        """Every write to the DAC: (value, time, 1 if the DMA made it, 0 if an OUT)."""
        return [(self.m.nx_dac_value(i), self.m.nx_dac_time(i), self.m.nx_dac_by_dma(i))
                for i in range(self.m.nx_dac_count())]

    def outs(self):
        """The values OUT wrote to the DAC (the runtime's stops, the IDE's after the run)."""
        return bytes(v for v, _, dma in self.writes() if not dma)

    def assert_sounds(self, want, hz=11025, frame=FRAME):
        """The DAC had the sounds in `want`, each whole and then silence,
        stopped within two frames after the end (the first PCM_UPDATE() that
        sees the last byte sent stops it)."""
        got, _ = self.dac()
        found, lead = runs(got)
        self.assertEqual(lead, 0)
        self.assertEqual([len(s) for s, _ in found], [len(w) for w in want])
        for (s, silence), w in zip(found, want):
            self.assertEqual(s, w)
            self.assertLessEqual(silence, 2 * per_frame(hz, frame), "it went on after the end")


class Order(PcmMachine):
    def test_lengths(self):
        # each length from its own pages, played to the end; the 3 pages of
        # 20000 bytes and the second page of 8193 too
        cases = [(1, 30), (1023, 31), (1024, 32), (1025, 33), (8191, 34), (8192, 35), (8193, 36),
                 (20000, 38)]
        sounds = [(page, sound(size, k)) for k, (size, page) in enumerate(cases)]
        body = "".join(f"  PCM_PLAY({page}, {size}, 11025);\n" + UNTIL_DONE + '  PRINT(N, " ");\n'
                       for size, page in cases)
        run = self.run_ok(program(body), self.put(*sounds))
        self.assert_sounds([s for _, s in sounds])
        counts = [int(n) for n in run.text.split()[:-1]]
        for (size, _), n in zip(cases, counts):
            self.assertLessEqual(n, (size + RING) / per_frame(11025) + 2, size)
        self.assertEqual(self.m.nx_dma_live(), 0)
        # 80H by OUT: as each PCM_PLAY stops what was before it, at each end,
        # and from the IDE after the run
        self.assertEqual(self.outs(), b"\x80" * (2 * len(cases) + 1))

    def test_two_from_one_page_after_another(self):
        # the second sound starts where its page starts, whatever the first left
        a, b = sound(5000, 1), sound(700, 2)
        body = "  PCM_PLAY(40, 5000, 8000);\n" + UNTIL_DONE + "  PCM_PLAY(41, 700, 8000);\n" + UNTIL_DONE
        self.run_ok(program(body), self.put((40, a), (41, b)))
        self.assert_sounds([a, b], 8000)


class Speed(PcmMachine):
    RATES = (3432, 8000, 11025, 22050, 31250)

    def check_rates(self, frame):
        sounds = [(30 + k, sound(3000, k)) for k in range(len(self.RATES))]
        body = "".join(f"  PCM_PLAY({30 + k}, 3000, {hz});\n" + UNTIL_DONE for k, hz in enumerate(self.RATES))
        then = (lambda map_: self.m.nx_frame_length(frame)) if frame != FRAME else None
        self.run_ok(program(body), self.put(*sounds, then=then))
        got, times = self.dac()
        found, _ = runs(got)
        self.assertEqual([s for s, _ in found], [s for _, s in sounds])
        start = 0
        for (s, silence), hz in zip(found, self.RATES):
            # the bytes of the sound, one prescaler's time apart (the CPU's
            # instruction ends make each a little late, never early on average)
            t = times[start:start + len(s)]
            want = prescaler(hz) * frame / 17500
            self.assertAlmostEqual((t[-1] - t[0]) / (len(t) - 1), want, delta=want * 0.002, msg=hz)
            start += len(s) + silence

    def test_rates_at_28mhz(self):
        self.assertEqual([prescaler(hz) for hz in self.RATES], [255, 109, 79, 40, 28])
        self.check_rates(FRAME)

    def test_rates_at_3_5mhz(self):
        # a frame of 70,000 T: the DMA's time unit is 4 T, and the CPU has an
        # eighth of the time for the copying
        self.check_rates(70_000)

    def test_rounding_boundaries(self):
        # (875000 + hz / 2) / hz just over a whole number: 30701 Hz is 29 and
        # 3438 Hz is 255 (a numerator 32 short gives 28 and 254)
        cases = ((30701, 29), (3438, 255))
        sounds = [(30 + k, sound(2000, 20 + k)) for k in range(len(cases))]
        body = "".join(f"  PCM_PLAY({30 + k}, 2000, {hz});\n" + UNTIL_DONE for k, (hz, _) in enumerate(cases))
        self.run_ok(program(body), self.put(*sounds))
        got, times = self.dac()
        found, _ = runs(got)
        self.assertEqual([s for s, _ in found], [s for _, s in sounds])
        start = 0
        for (s, silence), (hz, pre) in zip(found, cases):
            self.assertEqual(prescaler(hz), pre)
            t = times[start:start + len(s)]
            self.assertAlmostEqual((t[-1] - t[0]) / (len(t) - 1), pre * 32, delta=pre * 32 * 0.002, msg=hz)
            start += len(s) + silence

    def test_fastest_long_sound_at_3_5mhz(self):
        data = sound(20000, 3)
        self.run_ok(program("  PCM_PLAY(30, 20000, 31250);\n" + UNTIL_DONE),
                    self.put((30, data), then=lambda map_: self.m.nx_frame_length(70_000)))
        self.assert_sounds([data], 31250, 70_000)


class Loop(PcmMachine):
    def test_loop_until_stopped(self):
        # PCM_LOOP goes from the end to the head with no silence between,
        # PCM_UPDATE() gives 1 all the while. PCM_STOP() puts the DAC back to
        # 80H, and nothing more reaches it (the marker 55H by OUT, 5 frames
        # later, comes next); the prescaler is gone
        data = sound(3000, 4, avoid=b"\x55")
        body = ("  R = 0;\n  PCM_LOOP(40, 3000, 11025);\n" + frames(40) +
                "  R1 = PCM_STOP(); R2 = PCM_UPDATE();\n  V = ZXN_READ_REG(8);\n"
                "  FOR I = 1 TO 5 BEGIN ZXN_VSYNC(); END;\n  PORT[$FFDF] = $55;\n")
        run = self.run_ok(program(body, ', " ", R, " ", R1, " ", R2'), self.put((40, data)))
        self.assertEqual(run.text, "0 40 0 0\r")
        writes = self.writes()
        # (the first: PCM_LOOP stops what was before it; the last: the IDE's after the run)
        self.assertEqual([(v, dma) for v, _, dma in writes[:1] + writes[-3:]], [(0x80, 0), (0x80, 0), (0x55, 0), (0x80, 0)])
        played = bytes(v for v, _, _ in writes[1:-3])
        self.assertTrue(all(dma for _, _, dma in writes[1:-3]))
        self.assertGreater(len(played), 3000 * 2 + 1000)
        self.assertEqual(played, (data * 4)[:len(played)])
        self.assertLess(writes[-3][1] - writes[-4][1], FRAME // 4)     # the stop came at once
        self.assertGreater(writes[-2][1] - writes[-3][1], 4 * FRAME)   # and nothing in 5 frames
        self.assertEqual(self.m.nx_dma_prescaler(), 0)

    def test_long_loop_over_pages(self):
        # 9000 bytes over pages 40 and 41: after the first round the ring and
        # the page no more end together (the ring is 1,024 bytes, a page 8,192),
        # so the copy has to stop at the end of the page itself
        data = sound(9000, 18)
        body = "  R = 0;\n  PCM_LOOP(40, 9000, 22050);\n" + frames(70) + "  PCM_STOP();\n"
        run = self.run_ok(program(body, ', " ", R'), self.put((40, data)))
        self.assertEqual(run.text, "0 70\r")
        got, _ = self.dac()
        self.assertGreater(len(got), 9000 * 2 + 8192)
        self.assertEqual(got, (data * 4)[:len(got)])

    def test_shortest_loop_fastest_at_3_5mhz(self):
        # the shortest loop (256 bytes) at the fastest rate with the slow CPU:
        # every byte over 18 rounds of the ring in order (256 divides the
        # ring: the next test is the one that needs the copying)
        data = sound(256, 19)
        body = "  R = 0;\n  PCM_LOOP(40, 256, 31250);\n" + frames(32) + "  PCM_STOP();\n"
        run = self.run_ok(program(body, ', " ", R'),
                          self.put((40, data), then=lambda map_: self.m.nx_frame_length(70_000)))
        self.assertEqual(run.text, "0 32\r")
        got, _ = self.dac()
        self.assertGreater(len(got), 18 * RING)
        self.assertEqual(got, (data * (len(got) // 256 + 1))[:len(got)])

    def test_loop_not_dividing_the_ring_at_3_5mhz(self):
        # 257 bytes: the ring (1,024) holds no whole number of rounds, so the
        # bytes after the first ring are right only if the copying goes on
        # and keeps up
        data = sound(257, 21)
        body = "  R = 0;\n  PCM_LOOP(40, 257, 31250);\n" + frames(32) + "  PCM_STOP();\n"
        run = self.run_ok(program(body, ', " ", R'),
                          self.put((40, data), then=lambda map_: self.m.nx_frame_length(70_000)))
        self.assertEqual(run.text, "0 32\r")
        got, _ = self.dac()
        self.assertGreater(len(got), 18 * RING)
        self.assertEqual(got, (data * (len(got) // 257 + 1))[:len(got)])

    def test_short_loop(self):
        # shorter than the ring: the ring holds the sound several times over
        data = sound(300, 5)
        body = "  R = 0;\n  PCM_LOOP(40, 300, 8000);\n" + frames(10) + "  PCM_STOP();\n"
        run = self.run_ok(program(body, ', " ", R'), self.put((40, data)))
        self.assertEqual(run.text, "0 10\r")
        got, _ = self.dac()
        self.assertGreater(len(got), 1500)
        self.assertEqual(got, (data * (len(got) // 300 + 1))[:len(got)])


class NewSound(PcmMachine):
    def test_play_while_playing(self):
        # the second PCM_PLAY stops the first and plays its own from its head
        a, b = sound(9000, 6), sound(3000, 7)
        body = "  PCM_PLAY(40, 9000, 11025);\n" + frames(3) + "  PCM_PLAY(45, 3000, 11025);\n" + UNTIL_DONE
        self.run_ok(program(body), self.put((40, a), (45, b)))
        got, _ = self.dac()
        found, lead = runs(got)
        self.assertEqual((lead, len(found)), (0, 1))
        s = found[0][0]
        self.assertTrue(s.endswith(b))
        k = len(s) - len(b)
        # (3 frames from the first PCM_PLAY, the first of them part of one)
        self.assertGreater(k, 2 * per_frame(11025))
        self.assertLess(k, 3 * per_frame(11025) + 50)
        self.assertEqual(s[:k], a[:k])


INVALID = ["40, 0, 11025", "40, 1000, 3431", "40, 1000, 31251", "40, 1000, 0", "40, 1000, 65535",
           "256, 1000, 11025", "255, 8193, 11025", "254, 16385, 11025", "-1, 1000, 11025"]
# PCM_LOOP only: shorter than 256 bytes (each round would be copied in so
# small pieces that the copying falls behind the DMA at the faster rates)
LOOP_INVALID = ["40, 255, 11025", "40, 3, 31250", "40, 1, 3432"]


class Invalid(PcmMachine):
    def test_nothing_when_idle(self):
        # no DMA command at all (6BH not written), nothing to the DAC, and
        # PCM_UPDATE() is 0. The control: the same run with a good call
        # writes to 6BH
        calls = "".join(f"  PCM_PLAY({a});\n  PCM_LOOP({a});\n" for a in INVALID)
        calls += "".join(f"  PCM_LOOP({a});\n" for a in LOOP_INVALID)
        seen = {}

        def mark(map_):
            seen["writes"] = self.m.nx_dma_writes()

        run = self.run_ok(program(calls + "  N = PCM_UPDATE();\n"),
                          self.put(then=mark))
        self.assertEqual(run.text, "0\r")
        self.assertEqual(self.outs(), b"\x80")                  # the IDE's after the run, no more
        self.assertEqual(self.dac()[0], b"")
        ide_writes = self.m.nx_dma_writes() - seen["writes"]      # the IDE's DISABLE and RESET after the run
        self.power_on()
        self.run_ok(program("  PCM_PLAY(40, 1, 11025);\n  N = 0;\n"), self.put(then=mark))
        self.assertGreater(self.m.nx_dma_writes() - seen["writes"], ide_writes + 10)
        self.assertLessEqual(ide_writes, 3)

    def test_playing_goes_on(self):
        # checked before it stops anything: the sound playing goes on, and
        # PCM_UPDATE() still gives 1 after each
        data = sound(8000, 8)
        calls = "".join(f"  PCM_PLAY({a}); R = R + PCM_UPDATE();\n  PCM_LOOP({a}); R = R + PCM_UPDATE();\n"
                        for a in INVALID)
        calls += "".join(f"  PCM_LOOP({a}); R = R + PCM_UPDATE();\n" for a in LOOP_INVALID)
        body = "  R = 0;\n  PCM_PLAY(40, 8000, 11025);\n" + frames(2) + calls + UNTIL_DONE
        run = self.run_ok(program(body, ', " ", R'), self.put((40, data)))
        self.assertEqual(run.text.split()[1], str(2 + 2 * len(INVALID) + len(LOOP_INVALID)))
        self.assert_sounds([data])


class PageEdges(PcmMachine):
    def test_last_user_page(self):
        a = sound(8192, 9)
        self.run_ok(program("  PCM_PLAY(55, 8192, 11025);\n" + UNTIL_DONE), self.put((55, a)))
        self.assert_sounds([a])

    def test_page_after_page(self):
        b = sound(16384, 10)
        self.run_ok(program("  PCM_PLAY(54, 16384, 22050);\n" + UNTIL_DONE), self.put((54, b)))
        self.assert_sounds([b], 22050)

    def test_page_255_plays(self):
        # the last page there is: it plays (what the model has there is not looked at)
        run = self.run_ok(program("  PCM_PLAY(255, 8192, 11025);\n  ZXN_VSYNC();\n  N = PCM_UPDATE();\n"
                                  "  PCM_STOP();\n"))
        self.assertEqual(run.text, "1\r")
        self.assertGreater(self.m.nx_dac_count(), 10)

    def test_the_range_is_the_callers(self):
        # page 55 with 8193 bytes reads the first byte of page 56: not looked
        # at, as the manual says (as FREADPAGE)
        data = sound(8192, 11, avoid=b"\x42")

        def page56(map_):
            self.m.nx_phys_poke(56, 0, 0x42)

        self.run_ok(program("  PCM_PLAY(55, 8193, 11025);\n" + UNTIL_DONE), self.put((55, data), then=page56))
        self.assert_sounds([data + b"\x42"])


class Restored(PcmMachine):
    def test_mmu2_interrupts_and_nextreg_8(self):
        # MMU2 (another page here) and the interrupt state as they were, after
        # PCM_PLAY and PCM_UPDATE called with interrupts on and off; NextReg 08H
        # gets bit 3 (the DACs) and keeps the rest (bit 7 too); the sound whole
        data = sound(6000, 12)
        body = """  ZXN_SET_BANK_8K(2, 33);
#ASM
 EI
#END
  PCM_PLAY(40, 6000, 11025);
""" + IFF.format(label="PRE1", var="E1") + """  M1 = ZXN_READ_REG($52); V = ZXN_READ_REG(8);
  ZXN_SET_BANK_8K(2, 10); ZXN_VSYNC(); ZXN_VSYNC(); ZXN_SET_BANK_8K(2, 33);
#ASM
 DI
#END
  R = PCM_UPDATE();
""" + IFF.format(label="PRE2", var="E2") + """  M2 = ZXN_READ_REG($52);
#ASM
 EI
#END
  ZXN_SET_BANK_8K(2, 10); ZXN_VSYNC(); ZXN_VSYNC(); ZXN_SET_BANK_8K(2, 33);
  R = R + PCM_UPDATE();
""" + IFF.format(label="PRE3", var="E3") + """  M1 = M1 + ZXN_READ_REG($52);
  ZXN_SET_BANK_8K(2, 10);
  WHILE PCM_UPDATE() BEGIN ZXN_VSYNC(); END;
  PCM_STOP();
#ASM
 DI
#END
  PCM_PLAY(40, 6000, 11025);
""" + IFF.format(label="PRE4", var="E4") + """#ASM
 EI
#END
  PCM_STOP();
"""
        run = self.run_ok(program(body, ', " ", M1, " ", M2, " ", E1, E2, E3, E4, " ", V, " ", R'),
                          self.put((40, data), then=lambda map_: self.m.nx_set_nextreg(8, 0xD2)))
        self.assertEqual(run.text, "0 66 33 1010 218 2\r")
        got, _ = self.dac()
        found, _ = runs(got)
        self.assertEqual(found[0][0], data)

    def test_ld_a_i_read_again(self):
        # NMOS Z80: LD A,I that takes an interrupt reads P/V 0 with interrupts
        # on; the copy reads it again when it sees 0, so the first read missing
        # does not leave interrupts off. The control (no misread), and
        # interrupts off (a second 0 is right: they stay off)
        data = sound(2000, 13)
        for ei, misreads, want in (("EI", 0, 1), ("EI", 1, 1), ("DI", 1, 0)):
            with self.subTest(ints=ei, misreads=misreads):
                self.power_on()
                # the misread from PCM_PLAY's entry on (its LD A,I is the next one)
                self.hook = ("PCM_PLAY", lambda n, k=misreads: self.m.nx_lai_misread(k))
                body = (f"#ASM\n {ei}\n#END\n  PCM_PLAY(40, 2000, 11025);\n" + IFF.format(label="PRA", var="E1")
                        + "#ASM\n EI\n#END\n  PCM_STOP();\n")
                run = self.run_ok(program(body, ', " ", E1'), self.put((40, data)))
                self.assertEqual(run.text, f"0 {want}\r")
                self.hook = None

    def test_no_interrupt_while_copying(self):
        # an interrupt asked for at the copy (the LDIR from the page at MMU2)
        # is not taken there; one asked for at MAIN (the control) is. No HALT
        # here: the frame interrupts are off
        data = sound(4000, 14)
        body = ("  PCM_PLAY(40, 4000, 11025);\n"
                "  FOR I = 1 TO 4 BEGIN FOR J = 1 TO 3000 BEGIN END; R = PCM_UPDATE(); END;\n  PCM_STOP();\n")
        for at, taken in (("LDIR", 0), ("MAIN", 1)):
            with self.subTest(at=at):
                self.power_on()
                seen = {}

                def arm(map_, at=at):
                    self.m.nx_natural_frames(0)
                    seen["before"] = self.m.nx_frames_raised()
                    if at == "MAIN":
                        self.m.nx_interrupt_at(map_["F"]["MAIN"][0])
                        return
                    start = map_["P"]["PCM_CORE"][0]
                    # PUSH BC, LDIR: the copy (the other LDIR, in .rewind, has LD BC,5 before it)
                    ldir = next(a + 1 for a in range(start, start + 600)
                                if [self.m.nx_peek(a + i) for i in range(3)] == [0xC5, 0xED, 0xB0])
                    self.m.nx_interrupt_at(ldir)

                run = self.compile_run(program(body), on_launch=self.put((40, data), then=arm))
                self.assertIn("Last run: END", run.screen)
                self.assertEqual(self.m.nx_frames_raised() - seen["before"], taken)
                self.m.nx_interrupt_at(65536)
                self.m.nx_natural_frames(1)


class Taken(PcmMachine):
    """A = PCM_BUF (the ring), put there at the first PCM_UPDATE call from
    where the DMA's port A starts."""

    def setUp(self):
        super().setUp()

        def at_update(n):
            if n == 1:
                head = self.m.nx_dma_addr(2)
                self.m.nx_poke(self.var_a, head & 255)
                self.m.nx_poke(self.var_a + 1, head >> 8)
                self.seen["buf"] = head
            if n == 2:
                self.seen["a"], self.seen["b"] = self.m.nx_dma_addr(0), self.m.nx_dma_addr(1)

        self.hook, self.seen = ("PCM_UPDATE", at_update), {}

    def vars_(self, map_):
        self.var_a = map_["V"]["A"][0]

    def test_other_dma_users_stop_it(self):
        # DMA_COPY, DMA_FILL, L2_CLS and SPR_LOAD use the DMA: the PCM stops,
        # and the next PCM_UPDATE() is 0 (the DMA is no more the PCM's)
        data = sound(3000, 15)
        for call in ("DMA_COPY($A000, $A100, 16)", "DMA_FILL($A000, 0, 16)", "L2_CLS(0)",
                     "SPR_LOAD(0, $A000, 256)", "DMA_COPY($A000, A, 100)"):
            with self.subTest(call=call):
                self.power_on()
                body = ("  OLD = ZXN_SET_BANK_8K(5, 41);\n  PCM_LOOP(40, 3000, 11025);\n"
                        + frames(2, "R1") + f"  {call};\n  R2 = PCM_UPDATE(); R3 = PCM_UPDATE();\n"
                        "  ZXN_SET_BANK_8K(5, OLD);\n  N = R1;\n")
                run = self.run_ok(program(body, ', " ", R2, " ", R3'), self.put((40, data), then=self.vars_))
                self.assertEqual(run.text, "2 0 0\r")
                got, _ = self.dac()
                self.assertEqual(got, (data * 2)[:len(got)])

    def test_source_end_in_the_ring(self):
        # DMA_COPY from the ring: port A ends inside the ring, as the PCM's
        # would, but port B is not the DAC's: the PCM is seen to be stopped
        body = ("  PCM_LOOP(40, 3000, 11025);\n" + frames(1, "R1")
                + "  OLD = ZXN_SET_BANK_8K(5, 41);\n  DMA_COPY($A000, A + 10, 500);\n"
                "  ZXN_SET_BANK_8K(5, OLD);\n  R2 = PCM_UPDATE();\n  N = R1;\n")
        run = self.run_ok(program(body, ', " ", R2'), self.put((40, sound(3000)), then=self.vars_))
        self.assertEqual(run.text, "1 0\r")
        self.assertEqual(self.seen["a"], self.seen["buf"] + 510)       # inside the ring
        self.assertEqual(self.seen["b"], 0xA000 + 500)


class Reading(PcmMachine):
    """Port A's address is read a byte at a time (low, high, then port B's,
    then low and high again): the DMA may move between the INs. The model
    moves it one byte just before the nth IN of a PCM_UPDATE, once, at the
    places where a carry (low byte FFH to 00H) or the ring's end (back to its
    head) changes the high byte too."""

    def play_with_a_step(self, where, nth):
        data = sound(20000, 16)
        state = {"done": False}

        def at_update(calls):
            if state["done"] or calls < 3:
                return
            a, head = self.m.nx_dma_addr(0), self.m.nx_dma_addr(2)
            target = (a | 0xFF) if where == "carry" else head + RING - 1
            k = (target - a) % 65536
            if not 0 < k <= 300:
                return                          # not near enough yet (or there): the next frame
            self.m.nx_dma_advance(k)
            self.assertEqual(self.m.nx_dma_addr(0), target)
            self.m.nx_dma_step_before_in(nth)
            state["done"] = True

        self.hook = ("PCM_UPDATE", at_update)
        self.run_ok(program("  PCM_PLAY(30, 20000, 11025);\n" + UNTIL_DONE), self.put((30, data)))
        self.assertTrue(state["done"])
        self.assert_sounds([data])

    def test_a_step_between_the_ins(self):
        for where in ("carry", "ring end"):
            for nth in (1, 2, 3, 4, 5, 6, 7):
                with self.subTest(where=where, nth=nth):
                    self.power_on()
                    self.play_with_a_step(where, nth)


class SprLoad(PcmMachine):
    def test_quick_after_pcm(self):
        # SPR_LOAD after PCM_PLAY (not stopped): it resets the DMA first, so the
        # PCM's prescaler does not slow its continuous transfer (16K, between
        # the markers 11H and 22H by OUT); the PCM is stopped
        data = sound(3000, 17, avoid=b"\x11\x22")
        body = ("  PCM_PLAY(40, 3000, 11025);\n  ZXN_VSYNC();\n  PORT[$FFDF] = $11;\n"
                "  SPR_LOAD(0, $8000, 16384);\n  PORT[$FFDF] = $22;\n  N = PCM_UPDATE();\n")
        run = self.run_ok(program(body), self.put((40, data)))
        self.assertEqual(run.text, "0\r")
        writes = self.writes()
        start = next(i for i, (v, _, dma) in enumerate(writes) if (v, dma) == (0x11, 0))
        end = next(i for i, (v, _, dma) in enumerate(writes) if (v, dma) == (0x22, 0))
        # (the PCM's DMA may send a byte of the sound before SPR_LOAD resets it)
        self.assertLessEqual(end - start - 1, 2)
        self.assertTrue(all(dma and v != 0x80 for v, _, dma in writes[start + 1:end]))
        self.assertLess(writes[end][1] - writes[start][1], FRAME // 4)
        # then PCM_UPDATE() sees the DMA is not the PCM's, and stops (80H), and the IDE's
        self.assertEqual([(v, dma) for v, _, dma in writes[end + 1:]], [(0x80, 0), (0x80, 0)])
        self.assertEqual(self.m.nx_dma_prescaler(), 0)


class Linked(PcmMachine):
    def test_only_when_used(self):
        plain = self.run_ok('MAIN() BEGIN PRINT("A"); END;\n')
        self.assertFalse({p for p in plain.map.get("P", {}) if p.startswith("PCM")})
        # each alone (the PCM_BUF work comes with PCM_CORE): 0 when nothing plays
        for call in ("PCM_STOP()", "PCM_UPDATE()", "PCM_PLAY(40, 1, 11025)", "PCM_LOOP(40, 1, 11025)"):
            with self.subTest(call=call):
                self.power_on()
                run = self.run_ok(f"VAR N; MAIN() BEGIN N = {call}; PRINT(7); END;\n")
                self.assertEqual({p for p in run.map["P"] if p.startswith("PCM")}, {call.split("(")[0], "PCM_CORE"})
                self.assertEqual(run.text, "7")


class IdeStops(PcmMachine):
    """A program that ends (END, STOP, BREAK) with PCM_LOOP still going: the
    IDE stops the DMA, resets it (no prescaler left for the next run) and
    puts the DAC back to 80H."""

    def assert_stopped(self):
        self.assertEqual(self.m.nx_dma_live(), 0)
        self.assertEqual(self.m.nx_dma_prescaler(), 0)
        writes = self.writes()
        self.assertEqual((writes[-1][0], writes[-1][2]), (0x80, 0))
        self.assertTrue(writes[-2][2])                            # the sound's bytes until then
        count = self.m.nx_dac_count()
        self.m.nx_run(3 * FRAME // 4, 0)
        self.assertEqual(self.m.nx_dac_count(), count)

    def test_end_stops_it(self):
        self.run_ok(program("  PCM_LOOP(40, 3000, 11025);\n  ZXN_VSYNC();\n"), self.put((40, sound(3000))))
        self.assert_stopped()

    def test_break_stops_it(self):
        # as compile_run up to the start, then BREAK held while it plays
        (self.root / "SOURCE.SL").write_bytes(program(
            "  PCM_LOOP(40, 3000, 11025);\n  LOOP BEGIN ZXN_VSYNC(); PCM_UPDATE(); END;\n").encode("latin-1"))
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.assertEqual(super().run_to(self.lay["RT_LAUNCH"], STEPS), 3)
        data = sound(3000)
        for i, b in enumerate(data):
            self.m.nx_phys_poke(40 + i // 8192, i % 8192, b)
        self.m.nx_run(20 * FRAME // 8, 0)                       # (about 20 frames)
        self.assertEqual(self.m.nx_dma_live(), 1)
        self.m.nx_keys(*CAPS_HELD)
        self.m.nx_key_add(*SPACE_HELD)
        self.m.nx_break_at(self.k("K_KEY_RELEASE"))
        self.assertEqual(self.m.nx_run(80_000_000, 0), 3, "no return")     # (HALTs go on)
        self.m.nx_break_at(65536)
        self.m.nx_keys(8, 0)
        self.wait_key()
        self.assertIn("Last run: BREAK", self.text())
        got, _ = self.dac()
        self.assertGreater(len(got), 3000)
        self.assertEqual(got, (data * 3)[:len(got)])
        self.assert_stopped()


class Sample(PcmMachine):
    def test_pcm_sl(self):
        # samples/PCM.SL with its sounds (//#PAGE, made by tools/pcmsynth.py):
        # 1 plays the explosion (over pages 30 and 31) to its end, 4 starts
        # the engine loop, 5 the AY tone, SPACE quits (PCM_STOP)
        source = (ROOT / "samples/PCM.SL").read_text(encoding="latin-1")
        # (the demo's compile and run does not read //#PAGE, the editor's
        # EXTEND R does (test_data): the sounds go into the same pages here)
        pages = {name: int(page) for page, name in re.findall(r"^//#PAGE (\d+) (\S+)", source, re.M)}
        self.assertEqual(pages, {"BOOM.PCM": 30, "LASER.PCM": 32, "COIN.PCM": 33, "ENGINE.PCM": 34})
        sounds = {name: (ROOT / "samples" / name).read_bytes() for name in pages}
        script = {3: "1", 8: None, 90: "4", 95: None, 100: "5", 105: None, 140: " "}
        seen = {}

        def key(ch):
            # INKEY(0) goes through the ROM's KEY_SCAN, KEY_TEST and KEY_CODE,
            # which the model has not: stand-ins that give ch (None: no key),
            # as test_runtime's
            if ch is None:
                code = ((0x028E, b"\x26\x12\xF6\x01\xC9"),)                  # LD H,12H; OR 1; RET
            else:
                c = ord(ch)
                code = ((0x028E, b"\xAF\xC9"),                                 # XOR A; RET
                        (0x031E, bytes([0x3E, c, 0x37, 0xC9])),                # LD A,c; SCF; RET
                        (0x0333, bytes([0x21, c, 0x02, 0x7D, 0xC9])))          # LD HL,02ccH; LD A,L; RET
            for address, data in code:
                for i, b in enumerate(data):
                    self.m.nx_rom_poke(address + i, b)

        def at_update(n):
            if n in script:
                key(script[n])
            if n == 120:
                seen["ay"] = self.m.nx_ay(0, 8)

        self.hook = ("PCM_UPDATE", at_update)
        self.run_ok(source, self.put(*((pages[name], data) for name, data in sounds.items()),
                                     then=lambda map_: key(None)))
        self.assertEqual(seen["ay"], 10)
        got, _ = self.dac()
        boom, engine = sounds["BOOM.PCM"], sounds["ENGINE.PCM"]
        self.assertEqual(got[:len(boom)], boom)
        at = got.index(engine[:64], len(boom))
        self.assertEqual(set(got[len(boom):at]), {0x80})           # silence between
        played = got[at:]
        self.assertGreater(len(played), 4000 + 2000)                 # around the loop and on
        self.assertEqual(played, (engine * 3)[:len(played)])
        self.assertEqual(self.m.nx_dma_live(), 0)


class Sounds(unittest.TestCase):
    def test_tools_pcmsynth_makes_them(self):
        # the sample's sounds are what tools/pcmsynth.py makes (unsigned, 80H at rest)
        import pcmsynth
        for name, make in pcmsynth.SOUNDS.items():
            with self.subTest(name=name):
                self.assertEqual(make(), (ROOT / "samples" / name).read_bytes())


class SameAsSlangc(PcmMachine):
    def test_values(self):
        # what the functions give, the same with slangc (no HALT: its run stops at one)
        source = """VAR J, R, S;
MAIN()
BEGIN
  PCM_PLAY(40, 0, 11025); PRINT(PCM_UPDATE(), " ");
  PCM_PLAY(40, 2000, 11025); PRINT(PCM_UPDATE(), " ");
  S = 0;
  WHILE PCM_UPDATE() BEGIN S = S + 1; FOR J = 1 TO 300 BEGIN END; END;
  PRINT(S > 10, " ", PCM_UPDATE(), /);
  PCM_LOOP(40, 2000, 11025); PRINT(PCM_UPDATE(), " ", PCM_STOP(), " ", PCM_UPDATE(), /);
END;
"""
        ours = self.same_as_slangc(source)
        self.assertEqual(ours.text, "0 1 1 0\r1 0 0\r")


if __name__ == "__main__":
    unittest.main()
