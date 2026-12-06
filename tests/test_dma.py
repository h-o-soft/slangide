"""DMA_COPY and DMA_FILL (runtime/libzxn_base.asm: zxnDMA, port 6BH).

The model's zxnDMA (tests/machine.c) moves memory to memory at ENABLE, through
the MMU as the CPU sees it; nx_dma_runs() counts the transfers it made, so a
call that must do nothing is told apart from one that wrote the same bytes.
The bytes are checked against a Python model of the functions (memmove
order for DMA_COPY) and, with PRT's output, against slangc's run. The model
is written from the Next wiki's DMA page, as the runtime is: what the real
zxnDMA does is looked at in CSpect (samples/DMA.SL).

Page 40 at MMU5 (A000H): below the program's WORK (D000H) and above its code.
"""
import unittest

from harness import setup
from test_compiler import CompilerMachine

PAGE = 40


def setUpModule():
    setup()


SHOW = """SHOW(A, N)
VAR J;
BEGIN
  FOR J = 0 TO N - 1 BEGIN PRINT(MEM[A + J], " "); END;
  PRINT(/);
END;
"""

# the calls, in order, on A000H-A0FFH holding 1, 2, ... (I + 1) AND 255
CALLS = [
    ("FILL", 0xA010, 200, 0),       # length 0: nothing
    ("FILL", 0xA011, 201, 1),       # one byte
    ("FILL", 0xA014, 202, 2),
    ("COPY", 0xA020, 0xA030, 0),    # length 0: nothing
    ("COPY", 0xA040, 0xA048, 1),
    ("COPY", 0xA052, 0xA050, 10),   # overlapping, the destination after: from the back
    ("COPY", 0xA060, 0xA063, 10),   # overlapping, the destination before
    ("COPY", 0xA070, 0xA070, 5),    # onto itself
    ("COPY", 0xA080, 0xA0C0, 16),   # apart
    ("COPY", 0xA0C8, 0xA0C0, 8),    # touching: the destination right after the source's end
    ("FILL", 0xA100, 7, 768),       # A100H-A3FFH
]


def expected():
    mem = bytearray(0x500)
    for i in range(0x100):
        mem[i] = (i + 1) & 255
    for kind, a, b, n in CALLS:
        a -= 0xA000
        if kind == "FILL":
            mem[a:a + n] = bytes([b]) * n
        else:
            b -= 0xA000
            mem[a:a + n] = bytes(mem[b:b + n])     # memmove
    return mem


def program():
    lines = []
    for kind, a, b, n in CALLS:
        lines.append(f"  DMA_{kind}(${a:04X}, {'$%04X' % b if kind == 'COPY' else b}, {n});")
    return SHOW + f"""VAR I, OLD, C;
MAIN()
BEGIN
  OLD = ZXN_SET_BANK_8K(5, {PAGE});
  FOR I = 0 TO 1279 BEGIN MEM[$A000 + I] = 0; END;
  FOR I = 0 TO 255 BEGIN MEM[$A000 + I] = I + 1; END;
""" + "\n".join(lines) + """
  SHOW($A000, 256);
  C = 0;
  FOR I = 0 TO 767 BEGIN IF MEM[$A100 + I] == 7 THEN C = C + 1; END;
  PRINT(C, " ", MEM[$A0FF], " ", MEM[$A400], /);
  ZXN_SET_BANK_8K(5, OLD);
END;
"""


class DmaMachine(CompilerMachine):
    def run_ok(self, source):
        run = self.compile_run(source)
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END", run.screen)
        return run

    def page(self, offset, size):
        return self.phys_bytes(PAGE, offset, size)


class Results(DmaMachine):
    def test_the_bytes(self):
        run = self.run_ok(program())
        mem = expected()
        self.assertEqual(self.page(0, 0x500), bytes(mem))
        want = " ".join(str(b) for b in mem[:256]) + " \r" + f"768 {mem[0xFF]} 0\r"
        self.assertEqual(run.text, want)
        # one transfer for each call but the two of length 0
        self.assertEqual(self.m.nx_dma_runs(), len([c for c in CALLS if c[3]]))

    def test_same_as_slangc(self):
        ours = self.same_as_slangc(program())
        self.assertEqual(ours.text.split("\r")[1], "768 %d 0" % expected()[0xFF])


class Edges(DmaMachine):
    def runs_and_text(self, body):
        run = self.run_ok(SHOW + f"""VAR I, OLD, V;
MAIN()
BEGIN
  OLD = ZXN_SET_BANK_8K(5, {PAGE});
  FOR I = 0 TO 255 BEGIN MEM[$A000 + I] = I + 1; END;
{body}
  ZXN_SET_BANK_8K(5, OLD);
END;
""")
        return self.m.nx_dma_runs(), run.text

    def test_past_ffff_does_nothing(self):
        runs, text = self.runs_and_text("""  DMA_COPY($A000, $FFF8, 9);
  DMA_COPY($FFF8, $A000, 9);
  DMA_FILL($FFFF, 0, 2);
  DMA_FILL($FFF0, 0, 65535);
  DMA_COPY($A000, $0001, 65535);
  SHOW($A000, 4);""")
        self.assertEqual(runs, 0)
        self.assertEqual(text, "1 2 3 4 \r")
        self.assertEqual(self.page(0, 256), bytes((i + 1) & 255 for i in range(256)))

    def test_up_to_ffff(self):
        # the last byte of the range at FFFFH is still in it
        runs, text = self.runs_and_text("""  DMA_COPY($A000, $FFF8, 8);
  FOR I = 0 TO 7 BEGIN IF MEM[$A000 + I] != MEM[$FFF8 + I] THEN PRINT("NG", I, /); END;
  V = MEM[$FFFF];
  DMA_FILL($FFFF, V, 1);
  IF MEM[$FFFF] == V THEN PRINT("OK", /);""")
        self.assertEqual(runs, 2)
        self.assertEqual(text, "OK\r")

    def test_the_same_page_twice_is_not_seen(self):
        # page 40 at 4000H as well: 4001H and A000H are 1 byte apart in it, but
        # the addresses are far apart, so the copy goes from the front (the
        # manual's "do not": the first byte runs through the range)
        runs, text = self.runs_and_text("""  V = ZXN_SET_BANK_8K(2, 40);
  DMA_COPY($4001, $A000, 99);
  ZXN_SET_BANK_8K(2, V);
  SHOW($A000, 101);""")
        self.assertEqual(runs, 1)
        self.assertEqual(text, " ".join(["1"] * 100 + ["101"]) + " \r")

    def test_earlier_port_settings_do_not_matter(self):
        # port B left fixed with cycle length 4 and a prescaler, port A
        # decrementing: the call sets both again, and its reset takes the
        # prescaler away (left there, each byte would wait for it)
        runs, text = self.runs_and_text("""  PORT[$6B] = $83;
  PORT[$6B] = $60; PORT[$6B] = $20; PORT[$6B] = 200;
  PORT[$6B] = $44; PORT[$6B] = 0;
  DMA_COPY($A080, $A000, 4);
  SHOW($A080, 5);""")
        self.assertEqual(runs, 1)
        self.assertEqual(text, "1 2 3 4 133 \r")
        self.assertEqual(self.m.nx_dma_prescaler(), 0)

    def test_only_what_is_used_is_linked(self):
        plain = self.run_ok('MAIN() BEGIN PRINT("A"); END;\n')
        self.assertFalse({"DMA_COPY", "DMA_FILL", "ZXN_DMAGO"} & set(plain.map.get("P", {})))
        fill = self.run_ok('MAIN() BEGIN DMA_FILL($A000, 0, 1); END;\n')
        self.assertEqual({"DMA_COPY", "DMA_FILL", "ZXN_DMAGO"} & set(fill.map["P"]), {"DMA_FILL", "ZXN_DMAGO"})
        self.assertEqual(self.m.nx_dma_runs(), 1)


class ShortLengths(DmaMachine):
    def test_memset_and_memcpy_short(self):
        # MEMSET and MEMCPY (core.asm, SLANG-compiler 07d3d78): length 0 writes
        # nothing, MEMSET of 1 writes one byte (before it LDIR ran 64K for them)
        self.run_ok(f"""VAR I, OLD;
MAIN()
BEGIN
  OLD = ZXN_SET_BANK_8K(5, {PAGE});
  FOR I = 0 TO 63 BEGIN MEM[$A000 + I] = I + 1; END;
  MEMSET($A010, $EE, 0);
  MEMSET($A020, $DD, 1);
  MEMSET($A030, $CC, 2);
  MEMCPY($A001, $A000, 0);
  ZXN_SET_BANK_8K(5, OLD);
END;
""")
        want = bytearray(i + 1 for i in range(64))
        want[0x20] = 0xDD
        want[0x30:0x32] = b"\xCC\xCC"
        self.assertEqual(self.page(0, 64), bytes(want))
        self.assertEqual(self.m.nx_dma_runs(), 0)


if __name__ == "__main__":
    unittest.main()
