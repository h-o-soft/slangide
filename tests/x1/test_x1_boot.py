"""x1 host: the COM starts on LSX-Dodgers and comes back."""
import unittest

from x1.harness_x1 import X1Machine, setup


def setUpModule():
    setup()


class Boot(X1Machine):
    def test_jump_table_says_not_here(self):
        # an entry this kernel does not have yet (K_FRAMES, +02DH: the
        # run), and the Next's own (K_BANK, +07FH): CF = 1, A = 0FFH
        self.assertEqual(self.m.x1_peek(0x0100), 0xC3)
        for address in (0x012D, 0x017F):
            self.assertEqual(self.m.x1_peek(address), 0xC3)
            self.assertEqual(self.ksym["K_UNSUPPORTED"], self.m.x1_peek(address + 1) | self.m.x1_peek(address + 2) << 8)

    def refused(self):
        self.run_to_lsx()
        self.assertIn("needs LSX-Dodgers 1.62c or later for the X1", self.console())
        self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), self.page0)
        calls = {f: self.m.x1_bdos_count(f) for f in range(256) if self.m.x1_bdos_count(f)}
        self.assertEqual(calls, {0x6F: 1, 0x09: 1})
        self.assertEqual(self.m.x1_sub_commands(), 0)              # (the keys untouched)

    def test_another_lsx_refused(self):
        # LSX-Dodgers for the X1 (its 6FH: BC 011DH, HL 0), 1.62c or later (DE
        # 0162H up): another version, or another machine's build, is said and
        # left before anything of LSX's is used or changed
        for bc, de, hl in ((0x011D, 0x0161, 0), (0x011D, 0x0100, 0), (0x011D, 0x0063, 0),
                           (0x011D, 0x0000, 0), (0x001D, 0x0162, 0), (0x011D, 0x0163, 0x0100),
                           (0x011D, 0x0164, 0x0001), (0x0000, 0x0000, 0)):
            with self.subTest(bc=hex(bc), de=hex(de), hl=hex(hl)):
                self.start()
                self.m.x1_lsx_version(bc, de, hl)
                self.refused()

    def test_its_work_area_elsewhere_refused(self):
        # the warm boot (0001H) in LSX's work area: page EEH from 1.62c to
        # 1.64, where the IDE reads it; elsewhere (another LSX): refused
        for page in (0xED, 0xEF, 0xD7):
            with self.subTest(page=hex(page)):
                self.start()
                self.m.x1_wboot_page(page)
                self.page0 = bytes(self.m.x1_peek(a) for a in range(8))
                self.refused()

    def test_another_lsx_and_a_ctrl_c(self):
        # a ^C typed: LSX's 09H warm boots; interrupts as LSX
        # started the COM all the same
        for iff in (1, 0):
            with self.subTest(iff=iff):
                self.start(iff=iff)
                self.m.x1_lsx_version(0x011D, 0x0161, 0)
                self.m.x1_typeahead(b"\x03")
                self.run_to_lsx()
                self.assertEqual(self.m.x1_wboot_iff(), iff)
                self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), self.page0)

    def test_lsx_1_62c_and_later_for_the_x1_start(self):
        # 1.63 and 1.64 have LSX's places the IDE uses where 1.62c has them;
        # a later version is let in (no upper bound)
        for de in (0x0162, 0x0163, 0x0164, 0x0165, 0x0170, 0x0200):
            with self.subTest(de=hex(de)):
                self.start()
                self.m.x1_lsx_version(0x011D, de, 0)
                self.to_key_wait()
                self.assertEqual(self.m.x1_bdos_count(0x6F), 1)
                self.assertEqual(self.m.x1_peek(1) | self.m.x1_peek(2) << 8, self.ksym["K_WBOOT"])

if __name__ == "__main__":
    unittest.main()
