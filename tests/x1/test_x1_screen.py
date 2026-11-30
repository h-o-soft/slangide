"""x1 host: the screen copy and K_PRESENT, the sub CPU's keys, start and
end; the kernel's console loop."""
import unittest

from x1.harness_x1 import DOWN, NONE, X1Machine, setup


def setUpModule():
    setup()


class Console(X1Machine):
    def text_row(self, row):
        return bytes(self.m.x1_tvram(row * 80 + c) for c in range(80)).decode("latin-1").rstrip()

    def attr_row(self, row):
        return [self.m.x1_avram(row * 80 + c) for c in range(80)]

    def test_title_and_the_unused_row(self):
        self.m.x1_vram_fill(ord("#"), 0x0F)              # what LSX left on the screen
        self.to_key_wait()
        self.assertEqual(self.text_row(0), "SLANG IDE for X1 - stage 1")   # the demo component
        self.assertEqual(self.text_row(1), "storage: ok")
        self.assertEqual(self.attr_row(0), [7] * 80)     # CON_ATTR (0EH) -> white
        for row in range(2, 25):
            self.assertEqual(self.text_row(row), "", row)
        self.assertEqual(self.attr_row(24), [7] * 80)

    def test_keys_and_only_changed_rows(self):
        self.to_key_wait()
        self.m.x1_row_writes_reset()
        self.key(ord("a"))
        self.to_key_wait()
        self.assertEqual(self.text_row(2), "97")
        self.assertEqual([self.m.x1_row_writes(r) for r in range(25)],
                         [0, 0, 160] + [0] * 22)         # only row 2: 80 characters + 80 attributes
        for code, expected in ((0x1C, 9), (0x1D, 8), (0x1E, 11), (0x1F, 10), (0x1B, 0x1C), (0x0D, 13)):
            self.key(code)
        self.to_key_wait()
        self.assertEqual(self.text_row(2), "97 9 8 11 10 28 13")   # the demo prints the codes

    def test_function_keys_and_controls(self):
        # F1-F5 (bit7 of the flags 0, 71H-75H) are EK_F1-
        # EK_F5 (1-5); the same codes without it are q-u; the keypad's keys
        # (bit7 0 too) are their characters; F6 and control codes: nothing
        for flags, code in ((DOWN & 0x7F, 0x71), (DOWN & 0x7F, 0x75), (DOWN, 0x72), (DOWN & 0x7F, 0x76),
                            (DOWN, 0x03), (DOWN & 0x7F, ord("5"))):
            self.key(code, flags=flags)
        self.to_key_wait()
        self.assertEqual(self.text_row(2), "1 5 114 27 53")              # (03H: BREAK)

    def test_quit_restores_the_screen_and_interrupts(self):
        for iff in (1, 0):
            with self.subTest(iff=iff):
                self.start(iff=iff)
                self.m.x1_vram_fill(ord("#"), 0x0F)
                self.key(ord("Q"))
                self.run_to_lsx()
                for row in range(25):
                    self.assertEqual(self.text_row(row), "", row)
                    self.assertEqual(self.attr_row(row), [7] * 80, row)

    def test_a_silent_sub_cpu_does_not_hang(self):
        self.m.x1_sub_mute(1)
        self.m.x1_key(DOWN, ord("a"))
        self.assertEqual(self.m.x1_run(3_000_000), 0)    # still waiting for a key...
        self.assertGreater(self.m.x1_sub_commands(), 3)  # ...but asking again and again


class Locate(X1Machine):
    def test_off_the_screen(self):
        # as the Next's, a place off the screen changes nothing
        self.to_key_wait()
        cursor = self.ksym["S_CURSOR"]
        before = (self.m.x1_peek(cursor), self.m.x1_peek(cursor + 1))
        for hl in (0x1800, 0x0050, 0xFFFF):
            self.call("K_LOCATE", hl=hl)
            self.assertEqual((self.m.x1_peek(cursor), self.m.x1_peek(cursor + 1)), before)
        self.call("K_PUTC", af=ord("Z") << 8)            # where the cursor was, in the copy
        column, row = before
        self.assertEqual(self.m.x1_peek(self.lay["SCR_SHADOW"] + (row * 80 + column) * 2), ord("Z"))


class Width(X1Machine):
    """LSX keeps its CRTC table at EEB0H and sets the CRTC from it at
    the warm boot. The IDE goes to 80 x 25 only when LSX is in another width
    and never writes the table."""
    def crtc(self):
        return [(self.m.x1_crtc(i, 0), self.m.x1_crtc(i, 1)) for i in range(self.m.x1_crtc_count())]

    def run_and_quit(self):
        table = bytes(self.m.x1_peek(0xEEB0 + i) for i in range(16))
        self.key(ord("Q"))
        self.run_to_lsx()
        self.assertEqual(bytes(self.m.x1_peek(0xEEB0 + i) for i in range(16)), table)

    def test_80_columns_already(self):
        self.run_and_quit()
        self.assertEqual(self.crtc(), [])

    def test_40_columns_x1_and_turbo(self):
        for switch, regs, mode in ((0xFF, [0x6F, 0x50, 0x59, 0x38, 0x1F, 0x02, 0x19, 0x1C, 0x00, 0x07, 0x30, 0xF8], 0x20),
                                   (0xFE, [0x6B, 0x50, 0x59, 0x88, 0x1B, 0x00, 0x19, 0x1A, 0x00, 0x0F, 0x30, 0xF8], 0x23)):
            with self.subTest(switch=switch):
                self.start()
                self.m.x1_poke(0xEEB1, 40)                # WIDTH 40
                self.m.x1_crt_switch(switch)
                self.run_and_quit()
                self.assertEqual(self.crtc(), list(enumerate(regs)))
                self.assertEqual((self.m.x1_ppi_c(), self.m.x1_crt_mode()), (0x0C, mode))


class Start(X1Machine):
    def test_too_little_tpa(self):
        for iff in (1, 0):
            with self.subTest(iff=iff):
                self.start(tpa_top=0xCE00, iff=iff)
                self.run_to_lsx()
                self.assertIn("too much is resident", self.console())
                self.assertEqual(self.m.x1_wboot_iff(), iff)
                self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), self.page0)

    def test_too_little_tpa_for_the_start_up_part(self):
        # the BDOS below where the start-up part would
        # be copied: said before anything is copied there (just above the COM:
        # it reaches past KS_BASE + 100H since the hard disk's start)
        top = max(self.lay["KS_BASE"], 0x100 + len(setup()["com"])) + 0x100
        self.start(tpa_top=top)
        before = bytes(self.m.x1_peek(a) for a in range(self.lay["KS_BASE"], top + 0x40))
        self.run_to_lsx()
        self.assertIn("too much is resident", self.console())
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(self.lay["KS_BASE"], top + 0x40)), before)


if __name__ == "__main__":
    unittest.main()
