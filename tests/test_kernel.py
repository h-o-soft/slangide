"""Running a user program and coming back to the IDE (docs/memory-map.md).

The tests are numbered R1-R12 (test_r1_..., the comments). User programs are
hand-written test binaries in tests/programs/ linked with lib/zxn_ide.asm.
"""
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

from harness import BUILD, NEX, USER_PAGES, Machine, build, crc16, program, setup

FONT = build.font_bytes()
# The text the kernel starts with (K_SAMPLE in src/zxn/kernel/SESSION.ASM):
# its first line (the demo shows it as "Text: ..."), and where its word SLANG
# is: tests write a marker there to see the text kept through a run.
FIRST_LINE = "// SLANG IDE: EXTEND R runs this program,"
MARK_AT = FIRST_LINE.index("SLANG")


def marked(word):
    return "Text: " + FIRST_LINE[:MARK_AT] + word + FIRST_LINE[MARK_AT + 5:]


def setUpModule():
    setup()


class RunMachine(Machine):
    """Helpers for loading RUN.BIN and reading the results."""

    def fresh_directory(self):
        self.temp = tempfile.TemporaryDirectory(prefix="slangide-")
        self.addCleanup(self.temp.cleanup)
        self.card = Path(self.temp.name)
        self.root = self.card / "C" / "SLANGIDE"
        self.droot = self.card / "D"
        self.root.mkdir(parents=True)
        self.droot.mkdir()
        shutil.copyfile(BUILD / "sd/SLANGIDE" / NEX, self.root / NEX)
        self.power_on()
        self._booted = False

    def put_program(self, name, params=b""):
        data, sym = program(name)
        image = bytearray(data)
        image[0x10:0x10 + len(params)] = params
        (self.root / "RUN.BIN").write_bytes(bytes(image))
        return sym

    def start(self, name, params=b""):
        """Boot (if needed), write RUN.BIN and press R. Returns the symbols."""
        sym = self.put_program(name, params)
        if not getattr(self, "_booted", False):
            self.boot()
            self._booted = True
        self.press("R")
        return sym

    def run_program(self, name, params=b""):
        sym = self.start(name, params)
        self.wait_key()
        return sym

    def runinfo(self):
        base = self.k("K_RUNINFO")
        return [self.m.nx_peek(base + i) for i in range(self.lay["RI_SIZE"])]

    def page(self, logical):
        return self.pages()[self.lay[logical]]

    def user_byte(self, address):
        """Byte of the last user image (U pages keep it after the run)."""
        index = (address - 0x8000) >> 13
        logical = ("PG_U4", "PG_U5", "PG_U6", "PG_U7")[index]
        return self.m.nx_phys(self.page(logical), address & 0x1FFF)

    def records(self):
        """Valid session records in the directory: {slot: (gen, state, slot, len, crc)}."""
        result = {}
        for slot in (0, 1):
            path = self.root / f"SESS{slot}.DAT"
            if not path.exists():
                continue
            data = path.read_bytes()
            if len(data) != 32 or data[:4] != b"SLS1" or crc16(data[:30]) != struct.unpack_from("<H", data, 30)[0]:
                continue
            gen, = struct.unpack_from("<H", data, 4)
            state, auto, length, crc = data[8], data[9], *struct.unpack_from("<HH", data, 10)
            result[slot] = (gen, state, auto, length, crc)
        return result

    def newest(self):
        records = self.records()
        self.assertTrue(records, "no valid session record")
        return max(records.values())

    def assert_newest_points_at_intact_autosave(self):
        gen, state, auto, length, crc = self.newest()
        data = (self.root / f"AUTO{auto}.SL").read_bytes()
        self.assertEqual(len(data), length)
        self.assertEqual(crc16(data), crc)
        return gen, state, data

    def text_page(self, size):
        return self.phys_bytes(self.page("PG_TEXT"), 0, size)

    def set_text(self, offset, data):
        page = self.page("PG_TEXT")
        for i, byte in enumerate(data):
            self.m.nx_phys_poke(page, offset + i, byte)

    def assert_ide_state(self, synced=True):
        """Display, map and handles the IDE needs after any return."""
        pages = self.pages()
        host = [255, 255, 10, 11, 4, 5, 0, 1]
        self.assertEqual([self.m.nx_nextreg(0x50 + i) for i in (0, 1, 2)], host[:3])
        self.assertEqual(self.m.nx_nextreg(0x53), pages[self.lay["PG_KERNEL"]])
        self.assertEqual(self.m.nx_nextreg(0x54), pages[self.lay["PG_DEMO"]])
        self.assertEqual([self.m.nx_nextreg(0x50 + i) for i in (5, 6, 7)], host[5:])
        self.assertEqual(self.m.nx_nextreg(0x6B), 0xC9)
        self.assertEqual(self.m.nx_nextreg(0x07), 3)
        self.assertEqual(self.phys_bytes(10, 0, 2048), FONT)
        self.assertEqual(self.m.nx_open_handles(), 1, "only the NEX handle")
        self.assertEqual(self.m.nx_allocated(), self.lay["PG_COUNT"] + USER_PAGES)
        self.assertEqual((self.m.nx_latch(0), self.m.nx_latch(1)), (0x10, 4))
        if synced:
            self.assertEqual(self.m.nx_unsynced_kernel_closes(), 0, "every file the IDE wrote was synced")

    def hold_break(self):
        self.m.nx_keys(0, 0xFE)        # CAPS SHIFT
        self.m.nx_key_add(7, 0xFE)     # SPACE

    def leave_after_break(self):
        """Keys are held: run until the IDE waits for their release, then let go."""
        self.assertEqual(self.run_to(self.k("K_KEY_RELEASE"), 80_000_000), 3,
                         f"no return: PC={self.m.nx_reg(0):04x}")
        self.m.nx_keys(8, 0)
        self.wait_key()


class ReturnTests(RunMachine):
    def test_r1_main_returns_and_stop_returns(self):
        for name, reason, word in (("END", 0, "END"), ("STOP", 1, "STOP")):
            with self.subTest(name):
                self.run_program(name)
                info = self.runinfo()
                self.assertEqual(info[0], reason)
                self.assertEqual(info[1], 0, "no repair needed")
                self.assertIn(f"Last run: {word}, files closed 0", self.screen())
                self.assertIn("Text: " + FIRST_LINE, self.screen())
                self.assert_ide_state()
                gen, state, data = self.assert_newest_points_at_intact_autosave()
                self.assertEqual(state, self.lay["STATE_CLEAN"])
                self.assertTrue(data.startswith(FIRST_LINE.encode() + b"\r\n"))
        self.assertEqual(self.user_byte(0xD000), 0, "STOP run cleared the END marker page")

    def test_r1_end_marker_and_reserved_area(self):
        self.run_program("END")
        self.assertEqual(self.user_byte(0xD000), 0x5A)
        reserved = setup()["syms"]["RESERVED"]
        template = (BUILD / "RESERVED.bin").read_bytes()
        u7 = self.page("PG_U7")
        installed = self.phys_bytes(u7, 0x1D00, 256)
        self.assertEqual(installed[:3], template[:3])
        self.assertEqual(installed[0x30:0xB0], template[0x30:0xB0])
        self.assertEqual(installed[0x10], self.page("PG_KERNEL"))
        self.assertEqual(installed[0x11:0x15], bytes((255, 255, 10, 11)))
        self.assertEqual(self.phys_bytes(u7, 0x1E00, 257), bytes([0xFD]) * 257)
        self.assertEqual(reserved["RT_HANDLER"] < 0xFDFD, True)

    def test_r2_r3_display_speed_interrupts_and_mmu0_6(self):
        self.run_program("MESS")
        self.assertEqual(self.runinfo()[0], 1)
        self.assert_ide_state()
        expected = {0x69: 0, 0x15: 0, 0x62: 0, 0x4C: 0x0F, 0x22: 0, 0xC4: 0x81, 0xC0: 0, 0x14: 1, 0x68: 0x90}
        for reg, value in expected.items():
            self.assertEqual(self.m.nx_nextreg(reg), value, f"NextReg {reg:02X}")
        # tilemap palette: pairs of (paper 0, ink colour), as LSX-Dodgers Next
        inks = [0, 3, 0xE0, 0xE3, 0x1C, 0x1F, 0xFC, 0xFF]
        expected_palette = [x for v in inks for x in (0, v * 2 + (1 if v & 3 else 0))]
        self.assertEqual([self.m.nx_palette(3, i) for i in range(16)], expected_palette)

    def test_r3b_mmu7_change_is_outside_the_guarantee(self):
        # A program that repages MMU7 loses the reserved area: no return,
        # recovery after a reset is the only way back (R6 path).
        self.boot()
        self._booted = True
        self.set_text(MARK_AT, b"MMU7!")
        self.put_program("MMU7")
        self.press("R")
        result = self.run_to(self.k("K_KEY_IDLE"), 5_000_000)
        self.assertNotEqual(result, 3, "returned although MMU7 was repaged")
        self.power_on()
        self.wait_key()
        self.assertIn("The last run did not return to the IDE.", self.screen())
        self.press("Y")
        self.wait_key()
        self.assertIn("Restored.", self.screen())
        self.press("A")
        self.wait_key()
        self.assertIn(marked("MMU7!"), self.screen())

    def test_copper_and_dma_are_stopped_before_restoring(self):
        sym = self.start("ENGINE")
        self.assertEqual(self.run_to(self.lay["RT_RETURN"]), 3)
        kernel = self.page("PG_KERNEL")
        before = self.phys_bytes(kernel, 0, 0x100)
        # an engine event lands shortly after the program has left
        self.m.nx_copper_arm(400, 0x53, 32)
        self.m.nx_dma_arm(400, kernel, 0x10, 0xEE)
        self.wait_key()
        self.assertEqual(self.runinfo()[0], 1)
        self.assertEqual(self.phys_bytes(kernel, 0, 0x100), before)
        self.assertEqual(self.m.nx_nextreg(0x62) & 0xC0, 0)
        self.assertEqual(self.m.nx_dma_enabled(), 0)
        self.assert_ide_state()
        del sym

    def test_sprites_are_hidden_on_return(self):
        # a program that showed sprites: the next run must not see them
        self.start("ENGINE")
        self.assertEqual(self.run_to(self.lay["RT_RETURN"]), 3)
        for n in (0, 1, 64, 127):
            self.m.nx_sprite_show(n)
        self.wait_key()
        self.assertEqual(self.runinfo()[0], 1)
        self.assertEqual(self.m.nx_sprites_visible(), 0)
        self.assert_ide_state()

    def test_r4_own_interrupt_setup(self):
        self.run_program("IM2")
        self.assertEqual(self.runinfo()[0], 1)
        self.assert_ide_state()
        self.assertEqual(self.newest()[1], self.lay["STATE_CLEAN"], "gate calls work after return")

    def test_r5_break_keys(self):
        sym = self.start("LOOP")
        self.assertEqual(self.run_to(sym["LOOP_FOREVER"]), 3)
        self.hold_break()
        self.leave_after_break()
        self.assertEqual(self.runinfo()[0], 2)
        self.assertIn("Last run: BREAK, files closed 0", self.screen())
        self.assert_ide_state()

    def test_r5_short_press_does_not_break(self):
        sym = self.start("LOOP")
        self.assertEqual(self.run_to(sym["LOOP_FOREVER"]), 3)
        self.hold_break()
        frames = self.m.nx_frames_raised()
        while self.m.nx_frames_raised() < frames + self.lay["RT_BREAK_FRAMES"] - 5:
            self.m.nx_run(10000, 0)
        self.m.nx_keys(8, 0)
        self.m.nx_run(3_000_000, 0)
        pc = self.m.nx_reg(0)
        self.assertTrue(sym["LOOP_FOREVER"] <= pc < sym["LOOP_FOREVER"] + 2, f"PC={pc:04x}")


class RecoveryTests(RunMachine):
    def hang_with_text(self, marker):
        self.boot()
        self._booted = True
        self.set_text(MARK_AT, marker)
        sym = self.start("HANG")
        self.m.nx_run(3_000_000, 0)
        pc = self.m.nx_reg(0)
        self.assertTrue(sym["HANG_FOREVER"] <= pc < sym["HANG_FOREVER"] + 2, f"PC={pc:04x}")
        self.assertEqual(self.newest()[1], self.lay["STATE_RUNNING"])
        self.power_on()
        self.wait_key()
        self.assertIn("The last run did not return to the IDE.", self.screen())

    def test_r6_reset_after_hang_restores_text(self):
        self.hang_with_text(b"HELLO")
        self.press("Y")
        self.wait_key()
        self.assertIn("Restored.", self.screen())
        self.press("A")
        self.wait_key()
        self.assertIn(marked("HELLO"), self.screen())
        self.assertEqual(self.newest()[1], self.lay["STATE_CLEAN"])

    def test_r6_declining_keeps_the_autosave(self):
        self.hang_with_text(b"HELLO")
        autosaves = {p.name: p.read_bytes() for p in self.root.glob("AUTO*.SL")}
        self.press("N")
        self.wait_key()
        self.assertIn("Not restored. The autosave files are kept.", self.screen())
        self.press("A")
        self.wait_key()
        self.assertIn("Text: " + FIRST_LINE, self.screen())
        self.assertEqual({p.name: p.read_bytes() for p in self.root.glob("AUTO*.SL")}, autosaves)
        self.assertEqual(self.newest()[1], self.lay["STATE_CLEAN"])

    def test_r6_comma_alone_declines_as_symbol_n(self):
        # the Next's , alone is SYMBOL + N to the kernel's key wait: N
        self.hang_with_text(b"HELLO")
        self.press_ext(",")
        self.wait_key()
        self.assertIn("Not restored. The autosave files are kept.", self.screen())

    def test_r6_down_alone_leaves_the_question(self):
        # DOWN alone is CAPS + 6: "6", neither Y nor N; Y after it restores
        self.hang_with_text(b"HELLO")
        self.ext_down("DOWN")
        try:
            self.assertEqual(self.run_to(self.k("K_KEY_GOT")), 3)
            self.assertEqual(self.m.nx_reg(2) >> 8, ord("6"))          #
        finally:
            self.ext_up()
        self.wait_key()
        self.assertNotIn("Restored.", self.screen())
        self.assertNotIn("Not restored.", self.screen())
        self.press("Y")
        self.wait_key()
        self.assertIn("Restored.", self.screen())

    def write_record(self, slot, gen, state, auto, data):
        record = bytearray(32)
        record[:4] = b"SLS1"
        struct.pack_into("<HBBHH", record, 4, gen, 0, 0, 0, 0)
        record[8], record[9] = state, auto
        struct.pack_into("<HH", record, 10, len(data), crc16(data))
        struct.pack_into("<H", record, 30, crc16(bytes(record[:30])))
        (self.root / f"SESS{slot}.DAT").write_bytes(bytes(record))
        (self.root / f"AUTO{auto}.SL").write_bytes(data)

    def test_r9b_record_selection(self):
        old, new = b"10 REM OLD GENERATION\r", b"10 REM NEW GENERATION\r"
        cases = {
            "newer slot 1 wins": ([(0, 3, 1, 0, old), (1, 4, 1, 1, new)], "Text: 10 REM NEW GENERATION"),
            "newer slot 0 wins": ([(1, 6, 1, 1, old), (0, 7, 1, 0, new)], "Text: 10 REM NEW GENERATION"),
        }
        for label, (records, expected) in cases.items():
            with self.subTest(label):
                for path in list(self.root.glob("SESS*")) + list(self.root.glob("AUTO*")):
                    path.unlink()
                for record in records:
                    self.write_record(*record)
                self.power_on()
                self.wait_key()
                self.press("Y")
                self.wait_key()
                self.press("A")
                self.wait_key()
                self.assertIn(expected, self.screen())

    def test_r9b_damaged_records_and_autosave(self):
        good = b"10 REM GOOD\r"
        # one record damaged: the other one is used
        self.write_record(0, 5, 1, 0, good)
        self.write_record(1, 9, 1, 1, b"10 REM DAMAGED\r")
        damaged = bytearray((self.root / "SESS1.DAT").read_bytes())
        damaged[12] ^= 0xFF
        (self.root / "SESS1.DAT").write_bytes(bytes(damaged))
        self.power_on()
        self.wait_key()
        self.press("Y")
        self.wait_key()
        self.press("A")
        self.wait_key()
        self.assertIn("Text: 10 REM GOOD", self.screen())
        # autosave does not match its record: restore fails, sample text stays
        self.write_record(0, 20, 1, 0, good)
        (self.root / "AUTO0.SL").write_bytes(b"10 REM TAMPERED\r")
        self.power_on()
        self.wait_key()
        self.press("Y")
        self.wait_key()
        self.assertIn("Restore failed. The autosave files are kept.", self.screen())
        self.press("A")
        self.wait_key()
        self.assertIn("Text: " + FIRST_LINE, self.screen())
        self.assertEqual((self.root / "AUTO0.SL").read_bytes(), b"10 REM TAMPERED\r")
        # no valid record at all: no prompt
        for path in self.root.glob("SESS*"):
            path.write_bytes(b"garbage")
        self.power_on()
        self.wait_key()
        self.assertNotIn("The last run did not return to the IDE.", self.screen())

    def test_r9b_generation_wraps_from_ffff_to_0(self):
        for newer_slot in (0, 1):
            with self.subTest(newer_slot=newer_slot):
                for path in list(self.root.glob("SESS*")) + list(self.root.glob("AUTO*")):
                    path.unlink()
                self.write_record(1 - newer_slot, 0xFFFF, 1, 1 - newer_slot, b"10 REM GENERATION FFFF\r")
                self.write_record(newer_slot, 0x0000, 1, newer_slot, b"10 REM GENERATION 0000\r")
                self.power_on()
                self.wait_key()
                self.press("Y")
                self.wait_key()
                self.press("A")
                self.wait_key()
                self.assertIn("Text: 10 REM GENERATION 0000", self.screen())
                self.assertEqual(self.newest()[0], 1, "the next generation after 0")

    def test_r9_record_readback_close_failure_refuses_the_run(self):
        self.boot()
        self._booted = True
        # closes during a run: RUN.BIN, AUTO write, AUTO read back, SESS write,
        # SESS read back (5th). The kernel retries once, so fail two in a row.
        self.put_program("END")
        self.m.nx_fail_hook_n(0x9B, 5, 0, 2)
        self.press("R")
        self.wait_key()
        info = self.runinfo()
        self.assertEqual((info[0], chr(info[3])), (0xFE, "C"))
        self.assertEqual(self.user_byte(0xD000), 0, "the program did not run")
        # (A) was dropped on purpose: a handle that cannot be closed even after the
        # retry is reported and left open.

    def test_r9_every_autosave_step_failure_refuses_the_run(self):
        cases = [(0x9A, n, 0) for n in range(1, 6)] + [(0x9E, n, m) for n in (1, 2) for m in (0, 1)] + \
                [(0x9B, n, 0) for n in range(1, 6)] + [(0x9D, n, m) for n in range(1, 4) for m in (0, 1)] + \
                [(0x9C, n, 0) for n in (1, 2)]
        refused = []
        for hook, nth, mode in cases:
            with self.subTest(hook=hex(hook), nth=nth, mode=mode):
                self.fresh_directory()
                self.run_program("END")                      # generation of reference files
                before = {p.name: p.read_bytes() for p in self.root.iterdir() if p.suffix in (".SL", ".DAT")}
                old_gen = self.newest()[0]
                self.m.nx_fail_hook(hook, nth, mode)
                self.press("R")
                self.wait_key()
                info = self.runinfo()
                self.assertEqual(self.m.nx_open_handles(), 1, "no leaked handle")
                gen, state, _ = self.assert_newest_points_at_intact_autosave()
                if info[0] == 0xFE:
                    refused.append((hook, nth, mode))
                    self.assertTrue(any(line.startswith("Run refused at step ") for line in self.screen()))
                    self.assertEqual(self.user_byte(0xD000), 0, "the program did not run")
                    self.assertGreaterEqual(gen, old_gen)
                    # files the newest record does not point at are never touched by a refused run
                    for name, data in before.items():
                        if name.startswith("AUTO") and int(name[4]) != self.newest()[2]:
                            self.assertEqual((self.root / name).read_bytes(), data, name)
                else:
                    self.assertEqual(info[0], 0)
                    self.assertEqual(self.user_byte(0xD000), 0x5A)
                self.assert_ide_state(synced=hook != 0x9C)       # a failed sync leaves one unsynced close
        # Every failed open and write refuses the run; a single failed close does
        # not, because the kernel retries a close once (K_FCLOSE).
        for case in [(0x9A, n, 0) for n in range(1, 6)] + [(0x9E, n, m) for n in (1, 2) for m in (0, 1)] + \
                [(0x9C, n, 0) for n in (1, 2)]:
            self.assertIn(case, refused)
        self.assertFalse([c for c in refused if c[0] == 0x9B])

    def test_r9_changed_readback_refuses_the_run(self):
        # the autosave reads back with the same length but a changed byte
        self.run_program("END")
        old_gen = self.newest()[0]
        self.m.nx_fail_hook(0x9D, 2, 2)                      # the 2nd read: the readback
        self.press("R")
        self.wait_key()
        info = self.runinfo()
        self.assertEqual((info[0], chr(info[3])), (0xFE, "V"))
        self.assertEqual(self.user_byte(0xD000), 0, "the program did not run")
        self.assertGreaterEqual(self.newest()[0], old_gen)
        self.assert_newest_points_at_intact_autosave()

    def test_r9_refusal_keeps_the_previous_generation(self):
        self.run_program("END")
        reference = self.newest()
        files = {p.name: p.read_bytes() for p in self.root.iterdir() if p.suffix in (".SL", ".DAT")}
        self.m.nx_fail_hook(0x9A, 2, 0)                      # creating the new autosave fails
        self.press("R")
        self.wait_key()
        self.assertEqual(self.runinfo()[0], 0xFE)
        self.assertIn("Run refused at step A code 6", self.screen())
        self.assertEqual(self.newest(), reference)
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir() if p.suffix in (".SL", ".DAT")}, files)

    def test_r9c_clean_record_failure(self):
        self.boot()
        self._booted = True
        self.set_text(MARK_AT, b"CLEAN")
        sym = self.start("END")
        self.assertEqual(self.run_to(sym["MAIN"]), 3)
        self.m.nx_fail_hook(0x9A, 1, 0)                      # the CLEAN record cannot be created
        self.wait_key()
        self.assertIn("SESSION-NOT-SAVED", self.text())
        self.assertEqual(self.newest()[1], self.lay["STATE_RUNNING"])
        self.power_on()
        self.wait_key()
        self.assertIn("The last run did not return to the IDE.", self.screen())
        self.press("Y")
        self.wait_key()
        self.press("A")
        self.wait_key()
        self.assertIn(marked("CLEAN"), self.screen())


class DamageTests(RunMachine):
    def smash(self, mask, text=None):
        self.boot()
        self._booted = True
        if text:
            self.set_text(MARK_AT, text)
        pages = self.pages()
        gate = self.m.nx_peek(self.lay["KD_GATEPAGE"])
        params = bytes((gate, pages[self.lay["PG_RES"]], pages[self.lay["PG_DEMO"]],
                        pages[self.lay["PG_TEXT"]], mask))
        self.run_program("SMASH", params)
        return self.runinfo()

    def test_r7_all_ide_pages(self):
        info = self.smash(0x0F, b"SMASH")
        flags = info[1]
        for flag in ("RF_GATE", "RF_RES", "RF_DEMO", "RF_TEXT"):
            self.assertTrue(flags & self.lay[flag], flag)
        self.assertEqual(info[5], 0)
        self.assert_ide_state()
        nex = (self.root / NEX).read_bytes()
        gate = self.m.nx_peek(self.lay["KD_GATEPAGE"])
        gate_code = setup()["syms"]["GATE"]["GATE_CODE_END"] - 0x8000
        # code equals the copy taken before the run (variables and stack are in use again)
        self.assertEqual(self.phys_bytes(gate, 0, gate_code), self.phys_bytes(self.page("PG_GSAVE"), 0, gate_code))
        self.assertEqual(self.phys_bytes(gate, 0, 0x60), nex[512:512 + 0x60], "gate entry code intact")
        self.assertNotIn(b"\xee" * 64, self.phys_bytes(gate, 0, gate_code))
        demo_code = self.syms["DEMO"]["OLD_SPEED"] - 0x8000
        self.assertEqual(self.phys_bytes(self.page("PG_DEMO"), 0, demo_code),
                         nex[self.lay["OFF_DEMO"]:self.lay["OFF_DEMO"] + demo_code])
        self.assertIn(marked("SMASH"), self.screen())
        self.assertIn("GATE-RESTORED", self.text())
        self.assertIn("TEXT-RELOADED", "".join(self.screen()))   # the line wraps at 80

    def test_r7_untouched_pages_are_not_reloaded(self):
        reads = None
        info = self.smash(0x00)
        self.assertEqual(info[1] & 0x0F, 0)
        del reads

    def test_r7_reload_failure_is_fatal_but_clean(self):
        self.boot()
        self._booted = True
        pages = self.pages()
        gate = self.m.nx_peek(self.lay["KD_GATEPAGE"])
        params = bytes((gate, pages[self.lay["PG_RES"]], pages[self.lay["PG_DEMO"]],
                        pages[self.lay["PG_TEXT"]], 0x04, 1))         # and leave S1.TMP open
        sym = self.start("SMASH", params)
        self.assertEqual(self.run_to(sym["MAIN"]), 3)
        self.m.nx_fail_hook(0x9D, 1, 0)                      # reloading the component fails
        self.wait_key()
        self.assertIn("The program damaged the IDE and it could not be reloaded.", self.screen())
        self.press("A")
        self.assertEqual(self.m.nx_run(2_000_000, 1), 2, "soft reset")
        self.assertEqual(self.m.nx_allocated(), 0)
        self.assertEqual(self.m.nx_open_handles(), 0, "the user file was closed too")
        self.assertEqual((self.root / "S1.TMP").read_bytes(), b"\x5a" * 20)

    def test_r8_sysvars_and_paging_latch(self):
        self.boot()
        self._booted = True
        sysvars = self.phys_bytes(10, 0x1B00, self.lay["SYS_SAVE_LEN"])
        self.run_program("SYSV")
        self.assertEqual(self.runinfo()[0], 1)
        self.assertEqual(self.phys_bytes(10, 0x1B00, self.lay["SYS_SAVE_LEN"]), sysvars)
        self.assert_ide_state()
        self.assertEqual(self.newest()[1], self.lay["STATE_CLEAN"])  # strict host calls passed


class FileTests(RunMachine):
    def test_r10_files_left_open_are_closed(self):
        for mode, closed in ((0, 2), (1, 2), (2, 2), (3, 0)):
            with self.subTest(mode=mode):
                for path in self.root.glob("U?.TMP"):
                    path.unlink()
                sym = self.start("FILES", bytes((mode,)))
                if mode == 2:
                    self.assertEqual(self.run_to(sym["FILES_LOOP"]), 3)
                    self.hold_break()
                    self.leave_after_break()
                else:
                    self.wait_key()
                info = self.runinfo()
                self.assertNotEqual(self.user_byte(0xD000), 0xEE)
                self.assertEqual(info[2], closed)
                self.assertEqual(info[1] & (self.lay["RF_CLOSEERR"] | self.lay["RF_HOVER"]), 0)
                self.assert_ide_state()
                self.assertEqual((self.root / "U1.TMP").read_bytes(), b"\x42" * 100)
                self.assertEqual((self.root / "U2.TMP").read_bytes(), b"\x42" * 50)

    def test_r10_thirty_runs_do_not_exhaust_handles(self):
        for _ in range(30):
            self.run_program("FILES", b"\x00")
            self.assertNotEqual(self.user_byte(0xD000), 0xEE, "FOPEN failed: handles exhausted")
            self.assertEqual(self.m.nx_open_handles(), 1)

    def test_r10_ninth_open_is_refused_and_nothing_leaks(self):
        for _ in range(3):
            self.run_program("FILES9")
            self.assertEqual((self.user_byte(0xD000), self.user_byte(0xD001)), (ord("9"), 0xE7))
            info = self.runinfo()
            self.assertEqual(info[2], 8, "eight recorded handles closed")
            self.assertTrue(info[1] & self.lay["RF_HOVER"])
            self.assertEqual(self.m.nx_open_handles(), 1)
            self.assertFalse((self.root / "G9.TMP").exists(), "the ninth file was never opened")
        self.press("Q")
        self.assertEqual(self.m.nx_run(2_000_000, 1), 2)
        self.assertEqual(self.m.nx_open_handles(), 0)

    def test_r11_frame_boundaries(self):
        cases = {0: (0, 1), 1: (3, 0), 2: (3, 0), 3: (3, 0)}
        for case, (reason, marker) in cases.items():
            with self.subTest(case=case):
                self.run_program("FRAME", bytes((case,)))
                info = self.runinfo()
                self.assertEqual(info[0], reason)
                self.assertEqual(self.user_byte(0xD000), marker)
                self.assertEqual(bytes(self.user_byte(0xD200 + i) for i in range(16)), b"\x99" * 16,
                                 "nothing written above __IYEND")
                if reason == 3:
                    self.assertIn("Last run: FRAME-OVERFLOW", self.text())
                self.assert_ide_state()

    def test_r11_stack_guard(self):
        self.run_program("FRAME", b"\x04")
        info = self.runinfo()
        self.assertEqual(info[0], 0)
        self.assertTrue(info[1] & self.lay["RF_STACK"])
        self.assertIn("STACK-GUARD", self.text())

    def test_r12_break_at_every_instruction_of_the_file_calls(self):
        data, sym = program("CRIT")
        start, end = sym["__RTEXIT"], sym["NR"]
        # Reference run without a break: which instructions are executed?
        # Traced from the launch only: the gate and the kernel's run steps
        # use the same 8000H addresses in their own pages.
        self.start("CRIT")
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"]), 3)
        self.m.nx_trace(1)
        self.assertEqual(self.run_to(sym["CRIT_LOOP"]), 3)
        self.m.nx_trace(0)
        points = [a for a in range(start, end) if self.m.nx_hit(a)]
        named = {
            "right after FOPEN succeeded": sym["FOPEN.slot"] + 7,  # JR C,.done after CALL FOPEN__ORIG
            "inside F_OPEN": sym["FOPEN__ORIG"] + 8,             # RST 8
            "right after F_CLOSE": sym["FCLOSE__ORIG"] + 3,      # LD L,A after RST 8 + hook
            "inside FREAD": sym["FREAD"] + 5,                    # CALL FREAD__ORIG
            "inside F_READ": sym["FREAD__ORIG"] + 6,             # RST 8
        }
        for label, address in named.items():
            self.assertIn(address, points, label)
        self.assertGreater(len(points), 40)
        for address in points:
            with self.subTest(address=f"{address:04X}"):
                self.fresh_directory()
                self.put_program("CRIT")
                self.boot()
                self._booted = True
                self.press("R")
                self.assertEqual(self.run_to(self.lay["RT_LAUNCH"]), 3)
                self.m.nx_poke(self.lay["RT_BRKCNT"], self.lay["RT_BREAK_FRAMES"] - 1)
                self.m.nx_natural_frames(0)
                self.hold_break()
                self.m.nx_interrupt_at(address)
                self.leave_after_break()
                info = self.runinfo()
                self.assertEqual(info[0], 2)
                self.assertEqual(info[1] & (self.lay["RF_CLOSEERR"] | self.lay["RF_HOVER"]), 0)
                self.assert_ide_state()


if __name__ == "__main__":
    unittest.main()
