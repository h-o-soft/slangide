"""FREADPAGE(f, page, n) (runtime/libzxn_file.asm): up to n bytes of an open
file placed from the head of 8K page `page` on, into the next pages past 8K.

The runtime reads 512 bytes at a time into a WORK buffer through FREAD (MMU2
must be page 10 during file calls), then maps the page at MMU2 with
interrupts off and copies, and gives MMU2 and the interrupt state back. The
value is the bytes placed; a failure is CF with A = the error, the value the
bytes placed before it (a failed read's bytes are not placed).

Every program first fills the user pages 30-55 with a pattern (page p:
p*3), and after the run all of them are compared byte for byte with a
Python model, so a byte placed anywhere it should not be (past n, past the
end of the file, a failed read's) is seen. The file's bytes differ with
their position (and from one 256-byte block to the next)."""
import unittest

from harness import ROOT, setup
from test_compiler import CompilerMachine


def setUpModule():
    setup()


BLOCK = 512                     # the runtime's buffer (FRP_BUF): one F_READ each


def fill(p):
    return (p * 3) & 255


def data(size, salt=0):
    return bytes((i * 7 + (i >> 8) * 13 + salt + 1) & 255 for i in range(size))


def program(body, prints="", head=""):
    return f"""VAR I, F, V, C, E, M, E1, E2, V2;
ARRAY POS[1];
{head}
MAIN()
BEGIN
  FOR I = 30 TO 55 BEGIN ZXN_SET_BANK_8K(2, I); DMA_FILL($4000, I * 3, $2000); END;
  ZXN_SET_BANK_8K(2, 10);
{body}
  M = ZXN_READ_REG($52);
  PRINT(M{prints}, /);
END;
"""


# F_READs and open handles of the IDE's own after a run (a program that reads
# nothing and closes its file leaves these)
IDE_READS, IDE_HANDLES = 1, 1


def read(var, f, page, n):
    """V = FREADPAGE(...) and its carry (C) and A (E, 0 without the carry).
    ^A is A alone (_AF is F, A, 0): 6, not 6 + 256 with the carry's byte."""
    return (f"  {var} = FREADPAGE({f}, {page}, {n}); GETREG();\n"
            f"  IF ^CARRY THEN BEGIN C = 1; E = ^A; END ELSE BEGIN C = 0; E = 0; END;\n")


IFF = """#ASM
 LD A,I
 LD HL,0
 JP PO,{label}
 INC HL
{label}:
 LD (_V_{var}),HL
#END
"""


class Pages:
    """The user pages 30-55 as the program leaves them."""

    def __init__(self):
        self.pages = {p: bytearray([fill(p)]) * 8192 for p in range(30, 56)}

    def place(self, page, data_):
        for i, b in enumerate(data_):
            self.pages[page + i // 8192][i % 8192] = b


class PageMachine(CompilerMachine):
    def run_ok(self, source, on_launch=None):
        run = self.compile_run(source, on_launch=on_launch)
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END", run.screen)
        return run

    def assert_pages(self, model):
        for page, want in model.pages.items():
            got = self.phys_bytes(page, 0, 8192)
            if got != bytes(want):
                at = next(i for i in range(8192) if got[i] != want[i])
                self.fail(f"page {page} offset {at:04X}: {got[at]:02X}, wanted {want[at]:02X}")


class Lengths(PageMachine):
    def test_file_lengths(self):
        # each file read whole (n = its length) into its own pages
        cases = [(0, 44), (1, 30), (255, 31), (256, 32), (257, 33), (511, 46), (512, 47), (513, 48),
                 (8191, 34), (8192, 35), (8193, 36),
                 (49152, 38)]
        model, body, prints = Pages(), "", ""
        for k, (size, page) in enumerate(cases):
            name = f"L{k}.BIN"
            (self.root / name).write_bytes(data(size, k))
            model.place(page, data(size, k))
            body += f'  F = FOPEN("{name}", 1);\n' + read("V", "F", page, size) + "  FCLOSE(F);\n"
            body += '  PRINT(V, " ", C, " ");\n'
        run = self.run_ok(program(body))
        self.assertEqual(run.text, "".join(f"{size} 0 " for size, _ in cases) + "10\r")
        self.assert_pages(model)

    def test_n_against_the_file(self):
        # n shorter than the file (not a multiple of 512: the rest of the page
        # as it was), longer (stops at the end), 0 (no read at all), 65535
        (self.root / "A.BIN").write_bytes(data(10000))
        (self.root / "B.BIN").write_bytes(data(1000, 1))
        (self.root / "C.BIN").write_bytes(data(70000, 2))
        model = Pages()
        model.place(50, data(5000))
        model.place(52, data(1000, 1))
        model.place(30, data(65535, 2))
        model.place(38, data(70000, 2)[65535:65535 + 300])
        body = ('  F = FOPEN("A.BIN", 1);\n' + read("V", "F", 50, 5000) + '  PRINT(V, " ", C, " ");\n'
                + read("V", "F", 51, 0) + '  PRINT(V, " ", C, " ");\n  FCLOSE(F);\n'
                + '  F = FOPEN("B.BIN", 1);\n' + read("V", "F", 52, 9000) + '  PRINT(V, " ", C, " ");\n'
                + "  FCLOSE(F);\n"
                + '  F = FOPEN("C.BIN", 1);\n' + read("V", "F", 30, 65535) + '  PRINT(V, " ", C, " ");\n'
                + read("V", "F", 38, 300) + '  PRINT(V, " ", C, " ");\n  FCLOSE(F);\n')
        reads = {}
        run = self.run_ok(program(body), on_launch=lambda map_: reads.update(at=self.m.nx_api_hook(0x9D)))
        self.assertEqual(run.text, "5000 0 0 0 1000 0 65535 0 300 0 10\r")
        self.assert_pages(model)
        # F_READs: A 10 (5000 = 9 x 512 + 392), none for n = 0; B 2 (the
        # second returns 488 of 512: the end); C 128 (65535 = 127 x 512 + 511) + 1
        self.assertEqual(self.m.nx_api_hook(0x9D) - reads["at"], 10 + 2 + 129 + IDE_READS)

    def test_after_fseek_and_twice(self):
        # from the middle of the file (FSEEK), then on into the next page
        (self.root / "S.BIN").write_bytes(data(20000, 3))
        model = Pages()
        model.place(40, data(20000, 3)[1000:1000 + 8192])
        model.place(41, data(20000, 3)[9192:9192 + 700])
        body = ('  POS[0] = 1000; POS[1] = 0;\n  F = FOPEN("S.BIN", 1);\n  FSEEK(F, POS, 0);\n'
                + read("V", "F", 40, 8192) + read("V2", "F", 41, 700) + "  FCLOSE(F);\n")
        run = self.run_ok(program(body, ', " ", V, " ", V2, " ", C'))
        self.assertEqual(run.text, "10 8192 700 0\r")
        self.assert_pages(model)


class Failures(PageMachine):
    def failing(self, nth, mode, size=3000):
        (self.root / "E.BIN").write_bytes(data(size, 4))
        body = '  F = FOPEN("E.BIN", 1);\n' + read("V", "F", 45, size) + "  FCLOSE(F);\n"
        self.reads = {}

        def arm(map_):
            self.reads["at"] = self.m.nx_api_hook(0x9D)
            self.m.nx_fail_hook(0x9D, nth, mode)
        return self.run_ok(program(body, ', " ", V, " ", C, " ", E'), on_launch=arm)

    def test_a_read_fails(self):
        # the third read fails (no bytes): two blocks placed, CF and A = 6
        run = self.failing(3, 0)
        self.assertEqual(run.text, f"10 {2 * BLOCK} 1 6\r")
        model = Pages()
        model.place(45, data(3000, 4)[:2 * BLOCK])
        self.assert_pages(model)

    def test_part_read_then_fails(self):
        # the second read places half a block (256 bytes) in the buffer and fails: they are
        # not placed (the value is the first block only), CF and A = 6; and
        # the first read failing so: nothing at all
        for nth, placed in ((2, BLOCK), (1, 0)):
            with self.subTest(nth=nth):
                self.power_on()
                run = self.failing(nth, 3)
                self.assertEqual(run.text, f"10 {placed} 1 6\r")
                model = Pages()
                model.place(45, data(3000, 4)[:placed])
                self.assert_pages(model)

    def test_a_short_read_ends_it(self):
        # the second read gives back half (256): placed, and no more read
        # (the next block would start in the middle of one), no carry
        run = self.failing(2, 1)
        self.assertEqual(run.text, f"10 {BLOCK + BLOCK // 2} 0 0\r")
        model = Pages()
        model.place(45, data(3000, 4)[:BLOCK + BLOCK // 2])
        self.assert_pages(model)
        self.assertEqual(self.m.nx_api_hook(0x9D) - self.reads["at"], 2 + IDE_READS)


class Restored(PageMachine):
    def body(self):
        (self.root / "R.BIN").write_bytes(data(600, 5))
        return '  F = FOPEN("R.BIN", 1);\n' + read("V", "F", 47, 600) + "  FCLOSE(F);\n"

    def test_interrupts_as_they_were(self):
        body = self.body()
        both = ("#ASM\n EI\n#END\n" + body + IFF.format(label="FRIE", var="E1")
                + "#ASM\n DI\n#END\n" + body + IFF.format(label="FRID", var="E2")
                + "#ASM\n EI\n#END\n")
        run = self.run_ok(program(both, ', " ", V, " ", E1, " ", E2'))
        self.assertEqual(run.text, "10 600 1 0\r")
        model = Pages()
        model.place(47, data(600, 5))
        self.assert_pages(model)

    def test_ld_a_i_read_again(self):
        # NMOS Z80: LD A,I that takes an interrupt reads P/V 0 with interrupts
        # on; FREADPAGE reads again when it sees 0, so the first read missing
        # does not leave interrupts off. The control (no misread), and
        # interrupts off (a second 0 is right: they stay off)
        for ei, misreads, want in (("EI", 0, 1), ("EI", 1, 1), ("DI", 1, 0)):
            with self.subTest(ints=ei, misreads=misreads):
                self.power_on()
                body = f"#ASM\n {ei}\n#END\n" + self.body() + IFF.format(label="FRRA", var="E1") \
                    + "#ASM\n EI\n#END\n"
                run = self.run_ok(program(body, ', " ", V, " ", E1'),
                                  on_launch=lambda map_, n=misreads: self.m.nx_lai_misread(n))
                self.assertEqual(run.text, f"10 600 {want}\r")

    def test_no_interrupt_while_copying(self):
        # an interrupt asked for at the copy (the LDIR in FREADPAGE, the page
        # at MMU2) is not taken there; one asked for at MAIN (the control) is
        source = program(self.body())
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
                    start = map_["P"]["FREADPAGE"][0]
                    ldir = next(a for a in range(start, start + 256)
                                if self.m.nx_peek(a) == 0xED and self.m.nx_peek(a + 1) == 0xB0)
                    self.m.nx_interrupt_at(ldir)

                run = self.compile_run(source, on_launch=arm)
                self.assertIn("Last run: END", run.screen)
                self.assertEqual(self.m.nx_frames_raised() - seen["before"], taken)
                self.m.nx_interrupt_at(65536)
                self.m.nx_natural_frames(1)


class Linked(PageMachine):
    def test_only_when_used(self):
        plain = self.run_ok('MAIN() BEGIN PRINT("A"); END;\n')
        self.assertNotIn("FREADPAGE", plain.map.get("P", {}))
        self.power_on()
        (self.root / "U.BIN").write_bytes(data(10))
        used = self.run_ok('VAR F; MAIN() BEGIN F = FOPEN("U.BIN", 1); FREADPAGE(F, 30, 10); FCLOSE(F); END;\n')
        # the read is the IDE's FREAD (the handle table, BREAK held off), which calls the runtime's
        self.assertTrue({"FREADPAGE", "FREAD", "FREAD__ORIG"} <= set(used.map["P"]))

    def test_the_ide_closes_it(self):
        # not closed by the program: the IDE closes it after the run
        (self.root / "U.BIN").write_bytes(data(300))
        model = Pages()
        model.place(31, data(300))
        run = self.run_ok(program('  F = FOPEN("U.BIN", 1);\n' + read("V", "F", 31, 300), ', " ", V'))
        self.assertEqual(run.text, "10 300\r")
        self.assertIn("Last run: END, files closed 1", run.screen)
        self.assertEqual(self.m.nx_open_handles(), IDE_HANDLES)
        self.assert_pages(model)


class SameAsSlangc(PageMachine):
    def test_bytes_read_back(self):
        (self.root / "Q.BIN").write_bytes(data(9000, 6))
        source = """VAR I, F, V, P;
MAIN()
BEGIN
  F = FOPEN("Q.BIN", 1);
  V = FREADPAGE(F, 40, 9000);
  FCLOSE(F);
  PRINT(V, /);
  P = ZXN_SET_BANK_8K(2, 40);
  FOR I = 0 TO 15 BEGIN PRINT(MEM[$4000 + I * 511], " "); END;
  ZXN_SET_BANK_8K(2, 41);
  PRINT(MEM[$4000], " ", MEM[$4000 + 807], /);
  ZXN_SET_BANK_8K(2, P);
END;
"""
        ours = self.same_as_slangc(source)
        d = data(9000, 6)
        self.assertEqual(ours.text, "9000\r" + "".join(f"{d[i * 511]} " for i in range(16))
                         + f"{d[8192]} {d[8999]}\r")



class Sample(PageMachine):
    """samples/PAGELOAD.SL: the picture into pages 32-37 a page at a time,
    and what it says when the file is short or not there. The model has no
    ROM to read the keys with (INKEY(1) waits for ever): SPACE stands in."""

    def run_sample(self, nxi):
        (self.root / "ZXNEXT.NXP").write_bytes((ROOT / "samples/ZXNEXT.NXP").read_bytes())
        if nxi is not None:
            (self.root / "ZXNEXT.NXI").write_bytes(nxi)
        source = (ROOT / "samples/PAGELOAD.SL").read_text()
        self.assertEqual(source.count("INKEY(1)"), 2)
        run = self.compile_run(source.replace("INKEY(1)", "' '"))
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END, files closed 0", run.screen)
        return run

    def test_the_picture(self):
        picture = (ROOT / "samples/ZXNEXT.NXI").read_bytes()
        run = self.run_sample(picture)
        self.assertEqual(run.text, "LOADING ZXNEXT.NXI ******")
        self.assertEqual(b"".join(self.phys_bytes(p, 0, 8192) for p in range(32, 38)), picture)

    def test_a_short_file(self):
        run = self.run_sample(data(10000))
        self.assertEqual(run.text, "LOADING ZXNEXT.NXI *\rTHE FILE IS SHORT\rPRESS A KEY")

    def test_no_file(self):
        run = self.run_sample(None)
        self.assertEqual(run.text, "LOADING ZXNEXT.NXI \rCANNOT OPEN ZXNEXT.NXI\rPRESS A KEY")


if __name__ == "__main__":
    unittest.main()
