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

    def test_another_lsx_refused(self):
        # LSX-Dodgers 1.62 or 1.63 for the X1 only (its 6FH: BC 011DH, DE 0162H
        # or 0163H, HL 0): another version, or another machine's build, is
        # said and left before anything of LSX's is used or changed
        for bc, de, hl in ((0x011D, 0x0161, 0), (0x011D, 0x0164, 0), (0x011D, 0x0063, 0),
                           (0x011D, 0x0262, 0), (0x001D, 0x0162, 0), (0x011D, 0x0163, 0x0100),
                           (0x0000, 0x0000, 0)):
            with self.subTest(bc=hex(bc), de=hex(de), hl=hex(hl)):
                self.start()
                self.m.x1_lsx_version(bc, de, hl)
                self.run_to_lsx()
                self.assertIn("needs LSX-Dodgers 1.62c or 1.63 for the X1", self.console())
                self.assertEqual(bytes(self.m.x1_peek(a) for a in range(8)), self.page0)
                calls = {f: self.m.x1_bdos_count(f) for f in range(256) if self.m.x1_bdos_count(f)}
                self.assertEqual(calls, {0x6F: 1, 0x09: 1})
                self.assertEqual(self.m.x1_sub_commands(), 0)              # (the keys untouched)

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

    def test_lsx_1_62_for_the_x1_starts(self):
        self.start()
        self.to_key_wait()
        self.assertEqual(self.m.x1_bdos_count(0x6F), 1)

    def test_lsx_1_63_for_the_x1_starts(self):
        # 1.63 has LSX's places the IDE uses where 1.62c has them
        self.start()
        self.m.x1_lsx_version(0x011D, 0x0163, 0)
        self.to_key_wait()
        self.assertEqual(self.m.x1_bdos_count(0x6F), 1)


if __name__ == "__main__":
    unittest.main()
