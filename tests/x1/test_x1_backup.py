"""x1 host: the run's backup record. Before ESC R the editor (its
helper part EX1) writes a record of the text (EMM form: in PG_SAVE0's first
128 bytes; the SWP form has none); after
the run it checks the text against it; at the first start after a run that
never came back (an IPL reset: the model's start() again keeps the EMM and
E:) it offers the text back."""
import struct
import unittest

from x1.harness_x1 import BUILD, DOWN, EMM_512K, NONE, X1Machine, build, setup
from x1.test_x1_compiler import COMPILE_STEPS, crlf
from x1.test_x1_run import RUN_STEPS, X1Run

HANG = crlf("MAIN()\nBEGIN\n  WHILE 1 [ ];\nEND;\n")
DONE = crlf("MAIN()\nBEGIN\n  PRINT(\"OK\");\nEND;\n")


def setUpModule():
    setup()


def record(state=1, length=0, crc=0, nl=3, dirty=0, cursor=0, name=b"SOURCE.SL", magic=b"SLB1",
           folder=b"A:/SLANGIDE"):
    """A record as EX1 writes it (layout.inc BK_*, 128 bytes), its own CRC
    right."""
    body = magic + bytes((state,)) + struct.pack("<HHBBH", length, crc, nl, dirty, cursor) + \
        name.ljust(40, b"\0")[:40] + folder.ljust(64, b"\0")[:64]
    body = body.ljust(126, b"\0")
    return body + struct.pack("<H", build.crc16(body))


class Backup(X1Run):

    def page_at(self, page):
        pt = self.ksym["EM_PT"] + 3 * page
        return self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16

    def emm_record(self):
        return self.emm_bytes(self.page_at(self.lay["PG_SAVE0"]), 128)

    def folder(self):
        """The editor's folder (E_DIR) as the record has it."""
        at = self.esym["E_DIR"]
        return bytes(self.m.x1_peek(at + i) for i in range(64)).split(b"\0")[0]

    def run_and_hang(self, source, moves=()):
        """The source, the cursor moved, ESC R: the program starts and loops;
        then an IPL reset (memory cleared, the EMM and the disks kept)."""
        self.start(source)
        for key in moves:
            self.ed_keys(key)
        status = self.status()
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.assertEqual(self.m.x1_run(300_000), 0)         # it loops:
        self.assertEqual(self.m.x1_peek(self.ksym["G_REASON"]), 0xFF)   # not back
        X1Machine.start(self)
        return status

    def asked(self):
        """The start after the reset: the question on the screen."""
        self.to_key_wait(60_000_000)
        return "\n".join(self.vram())

    def answer_key(self, letter):
        self.key(ord(letter))
        self.wait_editor()

    def text_shown(self):
        return [r.rstrip() for r in self.screen()[:4]]


    def backup_time(self, limit):
        """A 30KB text: from the backup's start to the compiler's (the CRC,
        the record, in the SWP form the text to E:) -> ms."""
        text = crlf("MAIN()\nBEGIN\nEND;\n") + b"".join(b"// %05d the text to back up\r\n" % i
                                                       for i in range(1000))
        self.start(text)
        self.cmd("R")
        self.m.x1_break_at(self.esym["X_BKRUN"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        before = self.m.x1_cycles()
        self.m.x1_break_at(self.ksym["K_RUNCOMP"])
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        ms = (self.m.x1_cycles() - before) / 4000
        print(f"\n[x1] the backup before a run ({len(text)} bytes, {type(self).__name__}): {ms:.0f} ms")
        self.assertLess(ms, limit)
        return text


class InTheEmm(Backup):
    """The EMM form: the text pages stay; the record in PG_SAVE0."""

    SOURCE = crlf("MAIN()\nBEGIN\n  WHILE 1 [ ];\nEND;\n")

    def test_the_text_back_after_an_ipl_reset(self):
        status = self.run_and_hang(self.SOURCE, ["DOWN", "DOWN", "RIGHT", "RIGHT"])
        screen = self.asked()
        self.assertIn("The IDE stopped while a program ran.", screen)
        self.assertIn("Get its text back (SOURCE.SL)? (Y/N)", screen)
        self.answer_key("Y")
        back = self.status()
        self.assertEqual((back["line"], back["col"], back["len"]), (status["line"], status["col"], status["len"]))
        self.assertTrue(back["dirty"])
        self.assertEqual(self.screen()[23].rstrip(),
                         "The text is back: save it with EXTEND A (SOURCE.SL in %s)." % self.folder().decode())
        self.assertEqual(self.m.x1_peek(self.esym["E_NAME"]), 0)     # (ESC S asks)
        self.assertEqual(self.text_shown()[:2], ["MAIN()", "BEGIN"])
        self.assertEqual(self.emm_record()[4], 2)            # done: not asked again
        X1Machine.start(self)
        self.wait_editor()

    def test_no_gives_an_empty_text(self):
        self.run_and_hang(self.SOURCE)
        self.asked()
        self.answer_key("N")
        self.assertEqual(self.status()["len"], 0)
        X1Machine.start(self)
        self.wait_editor()                                  # not asked again
        self.assertEqual(self.status()["len"], 0)

    def test_a_run_that_came_back_is_not_asked(self):
        self.run_ide(DONE)
        self.assertEqual(self.back(), "Run ended: END")
        self.assertEqual(self.emm_record()[4], 2)
        X1Machine.start(self)
        self.wait_editor()

    def test_esc_c_writes_no_record(self):
        self.start(DONE)
        at = self.page_at(self.lay["PG_SAVE0"])
        for i in range(128):
            self.m.x1_emm_poke(at + i, 0x5A)
        self.cmd("C")
        self.wait_editor(COMPILE_STEPS)
        self.assertEqual(set(self.emm_record()), {0x5A})

    def test_the_text_changed_by_the_program(self):
        # the program writes the text's page (here the test, as it runs):
        # told after the run; not offered at the next start
        self.start(DONE)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        text = self.page_at(self.lay["PG_TEXT"])
        self.m.x1_emm_poke(text + 2, ord("X"))
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END; the text was changed by the program")
        self.assertEqual(self.emm_record()[4], 2)
        self.assertTrue(self.status()["dirty"])                         #
        self.assertEqual(self.m.x1_peek(self.ksym["K_IDEBLK"] + self.lay["IDE_LINESOK"]), 0)
        X1Machine.start(self)
        self.wait_editor()

    def test_the_record_written_over_by_the_program(self):
        # the program wrote the record (and the text): the text
        # cannot be checked, so it is taken as changed
        self.start(DONE)
        self.cmd("R")
        self.m.x1_break_at(0x0100)
        self.assertEqual(self.m.x1_run(COMPILE_STEPS), 3)
        self.m.x1_break_at(65536)
        self.m.x1_emm_poke(self.page_at(self.lay["PG_SAVE0"]), ord("X"))          # its mark
        self.m.x1_emm_poke(self.page_at(self.lay["PG_TEXT"]) + 2, ord("X"))
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END; the text may have been changed")
        self.assertTrue(self.status()["dirty"])
        self.assertEqual(self.m.x1_peek(self.ksym["K_IDEBLK"] + self.lay["IDE_LINESOK"]), 0)
        X1Machine.start(self)
        self.wait_editor()                                  # (nothing offered)

    def test_the_record_stays_where_it_was(self):
        # the storage's pages kept their places in
        # the EMM when the SLB grew: a record an earlier IDE left is found
        self.start(DONE)
        self.assertEqual(self.page_at(self.lay["PG_SAVE0"]), 5 * 0x10000 + 0x600 + 4 * 0x2000)

    def test_the_time_before(self):
        self.backup_time(1500)      # (the CRC: about 1 s for 30KB; its compile takes far longer)

    def put_record(self, rec, text=None):
        at = self.page_at(self.lay["PG_SAVE0"])
        for i, b in enumerate(rec):
            self.m.x1_emm_poke(at + i, b)
        if text is not None:
            base = self.page_at(self.lay["PG_TEXT"])
            for i, b in enumerate(text):
                self.m.x1_emm_poke(base + i, b)

    def test_records_not_used(self):
        # a record whose own CRC is right but a field is out of
        # its range; the text's CRC wrong; a record of state 2: not asked
        text = b"A\r\nB\r\n"
        crc = build.crc16(text)
        self.start()
        folder = self.folder()
        for name, rec in (("cursor past the end", record(length=len(text), crc=crc, cursor=len(text) + 1)),
                          ("no NUL in the name", record(length=len(text), crc=crc, name=b"N" * 40)),
                          ("new line 0", record(length=len(text), crc=crc, nl=0)),
                          ("new line 4", record(length=len(text), crc=crc, nl=4)),
                          ("state 2", record(state=2, length=len(text), crc=crc)),
                          ("the text's CRC", record(length=len(text), crc=crc ^ 1)),
                          ("its own CRC", record(length=len(text), crc=crc)[:126] +
                           bytes((record(length=len(text), crc=crc)[126] ^ 1,)) +
                           record(length=len(text), crc=crc)[127:]),
                          ("its mark", record(length=len(text), crc=crc, magic=b"SLB0")),
                          ("no NUL in the folder", record(length=len(text), crc=crc, folder=b"F" * 64)),
                          ("being written", record(state=3, length=len(text), crc=crc))):
            with self.subTest(name):
                self.put_record(rec, text)
                X1Machine.start(self)
                self.wait_editor()
                self.assertEqual(self.status()["len"], 0)
        self.put_record(record(length=len(text), crc=crc, cursor=3, name=b"MINE.SL", folder=folder), text)
        X1Machine.start(self)
        self.assertIn("(MINE.SL)", self.asked())                    # (the same, right)
        self.answer_key("Y")
        self.assertEqual(self.status()["len"], len(text))
        self.assertIn("(MINE.SL in ", self.screen()[23])

    def test_the_longest_text(self):
        # a 65,535-byte text (the most the text pages hold)
        text = (b"// " + b"x" * 60 + b"\r\n") * 1000
        text = (text + b"y" * 65535)[:65535]
        self.start()
        folder = self.folder()
        bases = [self.page_at(self.lay["PG_TEXT"] + n) for n in range(8)]   # (each page's own place)
        for i, b in enumerate(text):
            self.m.x1_emm_poke(bases[i >> 13] + (i & 0x1FFF), b)
        self.put_record(record(length=len(text), crc=build.crc16(text), folder=folder))
        X1Machine.start(self)
        self.asked()
        self.answer_key("Y")
        self.assertEqual(self.status()["len"], 65535)

    def test_no_name(self):
        # a record of a text with no name is a good one: asked
        # as "(no name)", given back
        text = b"A\r\nB\r\n"
        self.start()
        self.put_record(record(length=len(text), crc=build.crc16(text), name=b"",
                               folder=b"A:/ELSEWHERE"), text)
        X1Machine.start(self)
        self.assertIn("Get its text back (no name)? (Y/N)", self.asked())
        self.answer_key("Y")
        self.assertEqual(self.status()["len"], len(text))
        self.assertEqual(self.screen()[23].rstrip(),
                         "The text is back: save it with EXTEND A (no name in A:/ELSEWHERE).")
        self.assertEqual(self.emm_record()[4], 2)

    def test_its_new_lines_form(self):
        # the record's form (LF), not the one guessed from the
        # first line end (CR LF): Enter types an LF
        text = b"A\r\nB\nC\n"
        self.start()
        self.put_record(record(length=len(text), crc=build.crc16(text), nl=2, folder=self.folder()), text)
        X1Machine.start(self)
        self.asked()
        self.answer_key("Y")
        self.assertEqual(self.m.x1_peek(self.esym["E_NL"]), 2)

    def test_only_y_or_n(self):
        # another key leaves the question; Y then gives it back
        text = b"A\r\nB\r\n"
        self.start()
        self.put_record(record(length=len(text), crc=build.crc16(text), folder=self.folder()), text)
        X1Machine.start(self)
        self.asked()
        self.key(ord("x"))
        self.key(0x0D)
        self.assertIn("(Y/N)", self.asked())
        self.answer_key("Y")
        self.assertEqual(self.status()["len"], len(text))

    def test_a_long_text_unchanged_is_not_changed(self):
        # a text over half the buffer, the cursor at its start:
        # after the run the gap is at the cursor; the check follows the gap
        text = crlf("MAIN()\nBEGIN\nEND;\n") + b"".join(b"// %05d the text to back up\r\n" % i
                                                       for i in range(1150))
        self.start(text)
        self.cmd("R")
        self.to_gate()
        self.assertEqual(self.back(), "Run ended: END")


    def test_the_record_done_before_the_gap_moves(self):
        # back from the run, the record is done while the text
        # is still in one piece (an IPL reset while the gap moves to the
        # cursor then asks nothing); what it found still follows the message
        text = crlf("MAIN()\nBEGIN\nEND;\n") + b"".join(b"// %05d the text to back up\r\n" % i
                                                       for i in range(1150))
        self.start(text)
        self.cmd("R")
        self.to_gate()
        self.m.x1_key(DOWN, ord(" "))
        self.m.x1_break_at(self.ksym["K_RETURN_UP"])
        self.assertEqual(self.m.x1_run(RUN_STEPS), 3)
        self.m.x1_key(NONE, 0)
        self.assertEqual(self.run_editor_to("E_MOVEGAP", COMPILE_STEPS), 3)
        self.assertEqual(self.emm_record()[4], 2)
        self.wait_editor()
        self.assertEqual(self.screen()[23].rstrip(), "Run ended: END")


class OnTheSwapFile(Backup):
    """The SWP form (FORMAT E:): the file kept and used again, so the text
    back after an IPL reset as in the EMM's form (the record in PG_SAVE0's
    place in the file: EM_PT is the EMM address there)."""
    SOURCE = InTheEmm.SOURCE
    test_the_text_back_after_an_ipl_reset = InTheEmm.test_the_text_back_after_an_ipl_reset
    test_no_gives_an_empty_text = InTheEmm.test_no_gives_an_empty_text
    test_a_run_that_came_back_is_not_asked = InTheEmm.test_a_run_that_came_back_is_not_asked

    def setUp(self):
        super().setUp()
        self.emm(EMM_512K, edisk=True)

if __name__ == "__main__":
    unittest.main()
