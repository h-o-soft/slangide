"""INKEY(n) on the Next (runtime/libzxn_input.asm), in a program the IDE
compiled and ran.

INKEY(1) and up wait for a key and give it; a key held on gives it again
25 frames (about 0.5 s) later, then every 3 frames (about 0.06 s), so one
short press gives it once. The frames are counted from the screen line
(NextReg 1EH and 1FH: ZXN_FRAMETICK), the line going back to the top, while
INKEY(1) waits. INKEY(0) does not wait: it gives the key held now (0 for
none), the same key on every call while it is held.

The model (tests/machine.c) gives the screen line from the time (311 lines
a frame; 264 with nx_frame_lines) and holds the keys at the times planned
with nx_key_plan, through stand-ins for the ROM's key scan. The hook sees
each call of INKEY: a call comes right after the one before it gave its
key (the PRINT between them takes far less than a frame), so the times of
the calls are the times INKEY gave its keys (UNTIL_Q calls INKEY(0) once
more after the last)."""
import ctypes
import unittest

from harness import setup
from test_pcm import PcmMachine

FRAME = 560_000          # T-states of a frame in the model (28MHz)
X, Y, Q = ord("x"), ord("y"), ord("q")

UNTIL_Q = """VAR K;
MAIN()
BEGIN
  REPEAT BEGIN K = INKEY({n}); PRINT(K, " "); END UNTIL K == 'q';
  K = INKEY(0);
END;
"""


def setUpModule():
    lib = setup()["lib"]
    lib.nx_key_plan.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_uint]
    lib.nx_frame_length.argtypes = [ctypes.c_ulong]


class Inkey(PcmMachine):
    def run_plan(self, source, plan, frame=FRAME, lines=None):
        """Run source with the keys held as planned ((key, from frame, for
        frames), the frames counted from the program's start). Returns the
        numbers it printed and the frames (from its start) at which INKEY
        was called."""
        calls = []

        def at_inkey(n):
            calls.append((self.m.nx_cycles() - self.start) / frame)

        def keys(map_):
            self.start = self.m.nx_cycles()
            for key, at, frames in plan:
                self.m.nx_key_plan(self.start + int(at * frame), self.start + int((at + frames) * frame), key)

        self.hook = ("INKEY", at_inkey)
        if frame != FRAME:
            self.m.nx_frame_length(frame)
        if lines:
            self.m.nx_frame_lines(lines)
        run = self.run_ok(source, on_launch=self.put(then=keys))
        self.m.nx_key_plan_clear()
        return [int(v) for v in run.text.split()], calls

    def held_key_repeats(self, n, frame=FRAME, lines=None, late=0.1):
        # x from frame 10 to 110, then (after it is let go) q at frame 130. A call comes up
        # to `late` frames after the key was given (the PRINT between: ~0.015 at 28MHz, ~0.13 at 3.5MHz)
        got, calls = self.run_plan(UNTIL_Q.format(n=n), ((X, 10, 100), (Q, 130, 5)), frame, lines)
        self.assertEqual(got[-1], Q)
        self.assertEqual(set(got[:-1]), {X})
        times = calls[1:]                                  # when INKEY gave each key
        self.assertTrue(10 <= times[0] < 10 + late, times[0])  # x as it is pressed
        self.assertTrue(130 <= times[-1] < 130 + late, times[-1])  # (nothing while no key: q next)
        repeats = times[1:-1]
        # the second x 25 frames after the first, then one every 3 frames; none after x was let go
        self.assertTrue(24 < repeats[0] - times[0] <= 25 + late, repeats[0] - times[0])
        for a, b in zip(repeats, repeats[1:]):
            self.assertTrue(2 < b - a <= 3 + late, (a, b))
        self.assertLess(repeats[-1], 110 + late)
        self.assertIn(len(repeats), range(24, 28))        # 1 + (100 - 25) / 3 or so

    def test_held_key_repeats_after_25_frames_then_every_3(self):
        for n in (1, 2):
            with self.subTest(n=n):
                self.held_key_repeats(n)

    def test_held_key_repeats_the_same_at_3_5mhz_and_60hz(self):
        # the frames are counted from the screen line, not the CPU's speed:
        # 3.5MHz (a frame of 70,000 T-states) with 264 lines a frame (60Hz)
        self.held_key_repeats(1, frame=70_000, lines=264, late=0.2)

    def test_one_short_press_gives_one_key(self):
        # a press of 0.1 s (5 frames): the next INKEY(1) waits for the next press
        got, calls = self.run_plan(UNTIL_Q.format(n=1), ((X, 2, 5), (Q, 40, 5)))
        self.assertEqual(got, [X, Q])
        self.assertTrue(2 <= calls[1] < 2.1, calls[1])
        self.assertTrue(40 <= calls[2] < 40.1, calls[2])

    def test_inkey0_gives_the_held_key_on_every_call_without_waiting(self):
        # INKEY(0) as before: x on every call while x is held, at once; 0 once it is let go
        source = """VAR K, N;
MAIN()
BEGIN
  FOR N = 1 TO 10 BEGIN PRINT(INKEY(0), " "); END;
  REPEAT K = INKEY(0); UNTIL K == 0;
  PRINT(INKEY(0));
END;
"""
        got, calls = self.run_plan(source, ((X, 0, 3),))
        self.assertEqual(got, [X] * 10 + [0])
        self.assertLess(calls[9] - calls[0], 0.5)          # the ten calls: no waiting (each PRINT is ~0.015)
        self.assertTrue(2.99 < calls[-2] < 3.1, calls[-2])  # 0 as x is let go
        self.assertLess(calls[-1] - calls[-2], 0.1)

    def test_inkey0_after_inkey1_repeated(self):
        # INKEY(0) right after INKEY(1) gave a held key twice (the second a repeat):
        # INKEY(0) still gives the held key at once on every call
        source = """VAR N;
MAIN()
BEGIN
  PRINT(INKEY(1), " ", INKEY(1), " ");
  FOR N = 1 TO 5 BEGIN PRINT(INKEY(0), " "); END;
  WHILE INKEY(0) != 0 BEGIN END;
END;
"""
        got, calls = self.run_plan(source, ((X, 1, 60),))
        self.assertEqual(got, [X] * 7)
        self.assertTrue(1 <= calls[1] < 1.1, calls[1])
        self.assertTrue(24 < calls[2] - calls[1] <= 25.1, calls[2] - calls[1])
        self.assertLess(calls[7] - calls[2], 0.5)           # the five INKEY(0): no waiting

    def test_a_key_let_go_inside_the_rom_stand_ins_waits_for_the_next_key_scan(self):
        # the planned keys are read as KEY_SCAN (028EH) is entered: a key let go
        # between its XOR A and RET does not change the stand-ins under the CPU
        # (the RET at 028FH made LD (DE),A would write to memory and run on)
        source = "VAR K;\nMAIN()\nBEGIN\n  K = INKEY(0);\n  PRINT(K);\nEND;\n"
        seen = {}

        def at_getc(n):
            if n != 1:
                return
            self.m.nx_break_also(0x028F)                   # after KEY_SCAN's XOR A
            self.assertEqual(self.m.nx_run(100_000, 0), 3)
            self.assertEqual(self.m.nx_reg(0), 0x028F)
            self.m.nx_key_plan_clear()                     # x let go now
            self.m.nx_key_plan(self.start, self.m.nx_cycles(), X)
            self.m.nx_break_also(65536)
            self.m.nx_run(1, 0)
            seen["pc"], seen["ret"] = self.m.nx_reg(0), self.m.nx_peek(0x028F)

        def keys(map_):
            self.start = self.m.nx_cycles()
            self.m.nx_key_plan(self.start, self.start + 100 * FRAME, X)

        self.hook = ("GETC", at_getc)
        run = self.run_ok(source, on_launch=self.put(then=keys))
        self.m.nx_key_plan_clear()
        self.assertEqual(seen["ret"], 0xC9)                # still RET
        self.assertNotEqual(seen["pc"], 0x0290)            # it returned
        self.assertEqual(run.text.split(), [str(X)])       # x, as KEY_SCAN was entered


if __name__ == "__main__":
    unittest.main()
