"""x1 host: SLANGIDE.DAT into the storage, and switching to a component."""
import struct
import unittest

from x1.harness_x1 import X1Machine, build, setup


def setUpModule():
    setup()


def dat_items(data):
    """A DAT's entries -> [(page, offset, contents)] (build.make_dat's items)."""
    items = []
    for k in range(data[12]):
        e = data[32 + 16 * k:48 + 16 * k]
        length, place = e[3] | e[4] << 8, e[5] | e[6] << 8 | e[7] << 16
        items.append((e[0], e[1] | e[2] << 8, data[place:place + length]))
    return items


def dat(entries, contents, count=None, version=None, magic=build.DAT_MAGIC, table_crc=None):
    """A DAT with entries (page, offset, length, place, crc) as given (any,
    even wrong ones), the table's CRC right unless table_crc."""
    table = b"".join(struct.pack("<BHH", p, o, n) + place.to_bytes(3, "little") + struct.pack("<H", crc) + bytes(6)
                     for p, o, n, place, crc in entries)
    v = (version or build.version()).encode()[:8].ljust(8, b"\0")
    head = magic + v + bytes((len(entries) if count is None else count,)) + \
        struct.pack("<H", build.crc16(table) if table_crc is None else table_crc)
    return head.ljust(32, b"\0") + table + contents


class Dat(X1Machine):

    def page_bytes(self, page, offset, count):
        pt = self.ksym["EM_PT"] + 3 * page
        address = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        return self.emm_bytes(address + offset, count)

    def refused(self, data, message):
        (self.home / "SLANGIDE.DAT").write_bytes(data)
        self.start()
        self.run_to_lsx()
        self.assertIn(message, self.console())

    def test_a_com_of_the_form_before(self):
        # a COM that takes "SLD0" (0.1.0: the
        # compiler's stack in its data page) refuses this DAT at start-up
        self.start()
        for i, ch in enumerate(b"SLD0"):
            self.m.x1_poke(self.ksym["D_MAGIC"] + i, ch)
        self.run_to_lsx()
        self.assertIn("not in the right form", self.console())

    def test_the_demo_in_its_page(self):
        self.to_key_wait()
        demo = (self.home / "SLANGIDE.DAT").read_bytes()[48:]
        self.assertEqual(self.page_bytes(self.lay["PG_DEMO"], 0, len(demo)), demo)
        self.assertEqual(bytes(self.m.x1_peek(0x4000 + i) for i in range(len(demo))), demo)

    def test_entries_in_several_pages(self):
        a, b, c = b"A" * 300, b"B" * 0x1000, b"C" * 7
        demo = (self.home / "SLANGIDE.DAT").read_bytes()[48:]
        slb0, slb1 = self.lay["PG_SLB0"], self.lay["PG_SLB0"] + 1     # (pages any entry may write;
        data = build.make_dat([(self.lay["PG_DEMO"], 0, demo), (slb0, 0x1F00, a[:256]),  # a compiler
                               (slb1, 0, b), (slb0, 0x0100, c)], build.version())   # page only from 0)
        (self.home / "SLANGIDE.DAT").write_bytes(data)
        self.start()
        self.to_key_wait()
        self.assertEqual(self.page_bytes(slb0, 0x1F00, 256), a[:256])
        self.assertEqual(self.page_bytes(slb1, 0, 0x1000), b)

    def test_damaged_or_missing(self):
        good = (self.home / "SLANGIDE.DAT").read_bytes()
        bad = bytearray(good)
        bad[60] ^= 1                                          # the demo's contents
        self.refused(bytes(bad), "is damaged")
        bad = bytearray(good)
        bad[33] ^= 1                                          # the table (its CRC no more right)
        self.refused(bytes(bad), "is damaged")
        self.refused(good[:100], "not in the right form")         # an entry past the file's end
        self.refused(good[:20], "ends too early")                 # not even the header
        self.refused(dat([], b"", version="9.9.9"), "of another version")
        self.refused(b"SLD0" + good[4:], "not in the right form")   # the form before (0.1.0)
        (self.home / "SLANGIDE.DAT").unlink()
        self.start()
        self.run_to_lsx()
        self.assertIn("not in the IDE's folder", self.console())

    def test_a_hard_error_while_reading(self):
        # 27H fails and leaves HL as asked: refused
        for nth in (1, 2, 3):
            with self.subTest(nth=nth):
                self.start()
                self.m.x1_bdos_fail_keep_hl(1)
                self.m.x1_bdos_fail(0x27, nth, 1)
                self.run_to_lsx()
                self.assertIn("SLANGIDE.DAT", self.console())

    def test_a_failed_close_frees_the_handle(self):
        # the DAT is open to read: its handle is freed
        # even when 10H fails, and all four are there afterwards
        self.start()
        self.m.x1_bdos_fail(0x10, 1, 1)
        self.to_key_wait()
        for i in range(4):
            name = b"F%d.TXT" % i
            (self.home / name.decode()).write_bytes(b"x")
            self.m.x1_load(0xC100, name + b"\0", len(name) + 1)
            self.assertEqual(self.call("K_FOPEN", bc=0x0100, hl=0xC100)[1], 0)

    def test_the_editor_needs_its_helper(self):
        # a DAT with the editor but not its helper EX1
        # (or a shorter one): refused, not an EX1 left in the storage used
        items = dat_items(setup()["editor_dat"])
        ex1 = self.lay["PG_EX1"]
        for name, change in (("none", lambda i: [x for x in i if x[0] != ex1]),
                             ("short", lambda i: [(p, o, c[:-1] if p == ex1 else c) for p, o, c in i]),
                             ("another build", lambda i: [(p, o, c[:-1] + bytes((c[-1] ^ 1,)) if p == ex1 else c)
                                                          for p, o, c in i])):     # (its CRC right)
            with self.subTest(name):
                self.refused(build.make_dat(change(items), build.version()), "not in the right form")

    def test_the_editor_needs_both_its_pages(self):
        # the editor's first page alone (its second page
        # missing or not from offset 0): not the right form
        first = {p: d for p, _, d in dat_items(setup()["editor_dat"])}[self.lay["PG_EDIT0"]]
        self.assertEqual(len(first), 0x2000)
        self.refused(dat([(self.lay["PG_EDIT0"], 0, len(first), 32 + 16, build.crc16(first))], first),
                     "not in the right form")
        self.refused(dat([(self.lay["PG_EDIT0"], 0, 0x1000, 32 + 16, build.crc16(first[:0x1000]))],
                         first[:0x1000]), "not in the right form")

    def test_the_editors_second_page_whole_and_code_only(self):
        # PG_EDIT1's entry is all of the editor's second code
        # part (its end mark where the entry ends) and never into its data
        # (with EX1 as built: only PG_EDIT1's entry differs)
        parts = {p: d for p, _, d in dat_items(setup()["editor_dat"])}
        first, second = parts[self.lay["PG_EDIT0"]], parts[self.lay["PG_EDIT1"]]
        ex1 = parts[self.lay["PG_EX1"]]
        def two(second_part, length=None):
            return build.make_dat([(self.lay["PG_EDIT0"], 0, first), (self.lay["PG_EDIT1"], 0, second_part),
                                   (self.lay["PG_EX1"], 0, ex1)], build.version())
        (self.home / "SLANGIDE.DAT").write_bytes(two(second))              # (the control: it starts)
        self.start()
        self.m.x1_run(30_000_000)
        self.assertNotIn("not in the right form", self.console())
        self.assertEqual(self.m.x1_peek(self.ksym["K_RUNNING"]), self.lay["COMP_EDITOR"])
        self.refused(two(second[:1]), "not in the right form")              # one byte
        self.refused(two(second[:100] + second[-4:]), "not in the right form")   # short, ends in SLE1
        self.refused(two(second + bytes(0x1000 - len(second) + 1)), "not in the right form")  # into the data

    def test_the_compiler_whole_or_not_at_all(self):
        # with PG_COMP0, every compiler page and the SLB's,
        # each as long as the build made it (a DAT without the compiler:
        # test_x1_compiler.Edges)
        items = dat_items(setup()["editor_dat"])
        lay = self.lay
        def without(page):
            return build.make_dat([i for i in items if i[0] != page], build.version())
        def shorter(page):
            return build.make_dat([(p, o, d[:-1] if p == page else d) for p, o, d in items], build.version())
        extra = [i for i in items] + [(lay["PG_COMP2"], 0x1F00, b"\x55" * 16)]   # (in its tail)
        for name, data in (("an entry in PG_COMP2's tail", build.make_dat(extra, build.version())),
                           ("no PG_COMP2", without(lay["PG_COMP2"])),
                           ("no PG_COMPX", without(lay["PG_COMPX"])),
                           ("no SLB page 4", without(lay["PG_SLB0"] + 4)),
                           ("PG_COMP3 short", shorter(lay["PG_COMP3"])),
                           ("the SLB's page 1 short", shorter(lay["PG_SLB0"] + 1))):
            with self.subTest(name):
                self.refused(data, "not in the right form")

    def demo(self):
        return (self.home / "SLANGIDE.DAT").read_bytes()[48:]

    def with_demo(self, extra, body, **kw):
        """A DAT whose first entry is the good demo; extra(bp) gives the other
        entries, bp being where body starts in the file."""
        demo = self.demo()
        n = 1 + len(extra(0))
        dp = 32 + 16 * n
        entries = [(self.lay["PG_DEMO"], 0, len(demo), dp, build.crc16(demo))] + extra(dp + len(demo))
        return dat(entries, demo + body, **kw)

    def test_right_crcs_wrong_form(self):
        # each case has the good demo too, so only the check
        # it is about can refuse it
        body = bytes(range(64))
        crc = build.crc16(body)
        text = self.lay["PG_COMP0"]                       # (a component's page)
        cases = {
            "no such page": lambda bp: [(self.lay["PG_USCREEN"], 0, 64, bp, crc)],
            "the text's page": lambda bp: [(self.lay["PG_TEXT"], 0, 64, bp, crc)],
            "the data page": lambda bp: [(self.lay["PG_DATA"], 0, 64, bp, crc)],
            "past the page's end": lambda bp: [(text, 0x1FF0, 64, bp, crc)],
            "past the file's end": lambda bp: [(text, 0, 64, bp + 1, crc)],
            "length 0": lambda bp: [(text, 0, 0, bp, crc)],
            "over each other": lambda bp: [(text, 0, 64, bp, crc), (text, 63, 64, bp, crc)],
            "over the demo": lambda bp: [(self.lay["PG_DEMO"], 8, 64, bp, crc)],
        }
        for name, extra in cases.items():
            with self.subTest(name):
                self.emm(0x80000, header=True)
                for page in (0, 2, 3):                        # raw EMM: the demo's and the compiler's pages
                    for i in range(0, 0x2000, 7):
                        self.m.x1_emm_poke(0x600 + page * 0x2000 + i, 0xA5)   #
                self.refused(self.with_demo(extra, body), "not in the right form")
                for page in (0, 2, 3):
                    self.assertEqual(self.m.x1_emm_peek(0x600 + page * 0x2000 + 7 * 9), 0xA5, "nothing changed")
        for name, data in (("no entries", dat([], body, count=0)),
                           ("33 entries", self.with_demo(lambda bp: [(text, 0, 64, bp, crc)], body, count=33)),
                           ("a wrong magic", self.with_demo(lambda bp: [(text, 0, 64, bp, crc)], body, magic=b"SLDX"))):
            with self.subTest(name):
                self.refused(data, "not in the right form")

    def test_read_once(self):
        # the contents are read once, 8K at a time: 27H for the header, the
        # table and each entry's 8K pieces, nothing more
        before = self.m.x1_bdos_count(0x27)
        self.to_key_wait()
        items = dat_items((self.home / "SLANGIDE.DAT").read_bytes())
        reads = 2 + sum((len(c) + 0x1FFF) // 0x2000 for _, _, c in items)
        self.assertEqual(self.m.x1_bdos_count(0x27) - before, reads)

    def test_a_wrong_crc_stops_it_and_the_text_stays(self):
        # a late entry with a wrong CRC: the start stops ("is damaged"); the
        # DAT is read once, so the entries before it are written, but never
        # the text's pages
        self.to_key_wait()
        self.key(ord("Q"))
        self.run_to_lsx()
        pages = (self.lay["PG_DEMO"], self.lay["PG_TEXT"], self.lay["PG_TEXT"] + self.lay["PG_TEXTN"] - 1)
        places = []
        for page in pages:
            pt = self.ksym["EM_PT"] + 3 * page
            places.append(self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16)
        for place in places:
            for i in range(0x2000):
                self.m.x1_emm_poke(place + i, 0x77)
        body = bytes(range(64))
        demo = self.demo()
        self.refused(self.with_demo(lambda bp: [(self.lay["PG_COMP1"], 0, 64, bp, build.crc16(body) ^ 1)], body),
                     "is damaged")
        self.assertEqual(self.emm_bytes(places[0], len(demo)), demo)    # written before the wrong one
        for place in places[1:]:
            self.assertEqual(set(self.emm_bytes(place, 0x2000)), {0x77})

    def test_the_entry_jump(self):
        # a JP, into what this DAT gave
        demo = bytearray(self.demo())
        for name, change in (("not a JP", lambda d: d.__setitem__(0, 0)),
                             ("past the demo", lambda d: d.__setitem__(slice(1, 3), (0x4000 + len(d) + 16).to_bytes(2, "little"))),
                             ("into its mark", lambda d: d.__setitem__(slice(1, 3), (0x4003).to_bytes(2, "little")))):
            with self.subTest(name):
                bad = bytearray(demo)
                change(bad)
                self.refused(build.make_dat([(self.lay["PG_DEMO"], 0, bytes(bad))], build.version()),
                             "a part of the IDE is damaged")

    def test_a_range_past_24_bits(self):
        # an entry whose end goes past FFFFFFH: refused before any copy
        demo = (self.home / "SLANGIDE.DAT").read_bytes()[48:]
        body = demo + bytes(range(64))
        first = (self.lay["PG_DEMO"], 0, len(demo), 64, build.crc16(demo))
        wraps = (self.lay["PG_COMP0"], 0, 0x200, 0xFFFF00, build.crc16(bytes(0x200)))
        self.emm(0x80000, header=True)
        self.refused(dat([first, wraps], body), "not in the right form")
        self.assertEqual(set(self.page_bytes(self.lay["PG_DEMO"], 0, len(demo))), {0}, "nothing copied")

    def test_the_demo_must_come_from_this_dat(self):
        # an old demo in the EMM (it keeps its contents) does not run
        # when this DAT gives none
        self.to_key_wait()
        self.key(ord("Q"))
        self.run_to_lsx()
        body = bytes(range(64))
        self.refused(dat([(self.lay["PG_COMP0"], 0, 64, 48, build.crc16(body))], body), "not in the right form")

    def test_pages_are_cleared_before_copying(self):
        self.to_key_wait()
        self.key(ord("Q"))
        self.run_to_lsx()
        for i in range(0x1000, 0x2000):                      # (raw EMM: page 0 at 600H)
            self.m.x1_emm_poke(0x600 + i, 0x55)
        self.start()
        self.to_key_wait()
        tail = self.page_bytes(self.lay["PG_DEMO"], 0x1000, 0x1000)
        self.assertEqual(set(tail), {0})                     # past the demo: 0, not what was there


class Component(X1Machine):

    def test_a_damaged_component_is_read_again(self):
        # its mark wrong in the storage: SLANGIDE.DAT is read again, once
        self.m.x1_break_at(self.ksym["K_RUNCOMP_READ"])
        self.assertEqual(self.m.x1_run(20_000_000), 3)
        self.m.x1_break_at(65536)
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_DEMO"]
        address = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.m.x1_emm_poke(address + 3, ord("X"))
        self.to_key_wait()
        self.assertEqual(self.m.x1_bdos_count(0x0F), 2 + 0)   # SLANGIDE.DAT opened twice

    def test_read_again_from_the_ides_folder(self):
        # the editor's folder elsewhere (a file named
        # SLANGIDE.DAT there too): the IDE's own DAT is read again
        (self.disk / "A" / "WORK").mkdir()
        (self.disk / "A" / "WORK" / "SLANGIDE.DAT").write_bytes(b"not a DAT")
        self.m.x1_break_at(self.ksym["K_RUNCOMP_READ"])
        self.assertEqual(self.m.x1_run(20_000_000), 3)
        self.m.x1_break_at(65536)
        self.m.x1_load(self.ksym["K_CWD"], b"/WORK\0", 6)
        self.m.x1_set_cwd(0, b"WORK")               # LSX's folder too
        pt = self.ksym["EM_PT"] + 3 * self.lay["PG_DEMO"]
        address = self.m.x1_peek(pt) | self.m.x1_peek(pt + 1) << 8 | self.m.x1_peek(pt + 2) << 16
        self.m.x1_emm_poke(address + 3, ord("X"))
        self.to_key_wait()
        self.assertEqual(self.m.x1_bdos_count(0x0F), 2 + 0)

    def test_a_component_damaged_in_the_dat(self):
        data = bytearray((self.home / "SLANGIDE.DAT").read_bytes())
        data[48 + 3] = ord("X")                               # its mark, with its CRC put right
        entry = 32
        crc = build.crc16(bytes(data[48:]))
        data[entry + 8:entry + 10] = struct.pack("<H", crc)
        data[13:15] = struct.pack("<H", build.crc16(bytes(data[32:48])))
        (self.home / "SLANGIDE.DAT").write_bytes(bytes(data))
        self.start()
        self.run_to_lsx()
        self.assertIn("a part of the IDE is damaged", self.console())


if __name__ == "__main__":
    unittest.main()
