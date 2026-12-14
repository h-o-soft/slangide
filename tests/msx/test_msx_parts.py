"""The MSX parts (VDP, PSG, sprites, the trigger buttons) in COMs of the
command-line compiler (host msx), against slangc -E msx2 on openMSX.

The model (tests/msx/msxmachine.c) has no BIOS, VDP or PSG, so a program that
uses them is run here: the same source made into a COM by slangc and by
SLANG.COM (compiled on the model), each run on openMSX (C-BIOS MSX2+ and
Nextor), and what the machine has at the same moments compared: VRAM, the
VDP's registers and palette, the PSG's registers, the text screen, the
interrupt hook. The runtime's pieces are the same source in both; what can
differ is the link (which pieces, where, how they are joined: the msx2
trampolines in page 3 for H.TIMI, @init_code, the exit's restore), so each
kind of link is run at least once. Things that move with the interrupt are
looked at a number of interrupts after an event both programs show
(Session.mark, wait_ticks), not after a number of seconds: the two COMs load
and start in different times.

Each test also checks something of its own (the mode, a colour, a sound, a
sprite moved), so that two runs that did nothing alike would not pass.

Skipped without openMSX (docs/msx-emulator.md), slangc, or a runtime with
MSX2's VDP (SLANG-compiler 7e19ea6).
"""
from pathlib import Path
import re
import sys
import tempfile
import unittest

from . import harness_msx as msx
from . import harness_msxcli as cli

sys.path.insert(0, str(msx.ROOT / "tools/msx"))
import make_pic  # noqa: E402

WHO = ("slangc", "ours")

# Part 2: the VDP functions MSX2VDP.SL does not use, on SCREEN 5 then 8. Each
# stage ends by setting palette 15 to a colour of its own, not the one it has
# at the start (R7 G7 B7; the test waits for it); the values VDP_POINT gave
# are shown on the text screen at the end.
VDPREST = r"""
ARRAY BYTE IMG[31];
ARRAY R[11];
VAR I;

KEY()
{
    WHILE INKEY(0) == 0 DO { }
}

MAIN()
{
    MSX_SCREEN(5);
    VDP_CLS(0, 4);
    VDP_CLS(1, 0);
    VDP_PSET(10, 10, 7);
    VDP_PSET(11, 10, 9);
    VDP_LOGOP(3);
    VDP_PSET(10, 10, 5);
    VDP_LOGOP(0);
    VDP_CIRCLE(128, 106, 50, 11);
    VDP_CIRCLE(128, 106, 0, 12);
    VDP_CIRCLE(250, 10, 30, 13);
    FOR I = 0 TO 31 { IMG[I] = I * 17; }
    VDP_PUT(40, 150, 8, 8, &IMG[0]);
    VDP_LOGOP(2);
    VDP_BFILL(60, 60, 90, 80, 1);
    VDP_LOGOP(1);
    VDP_BFILL(70, 70, 100, 90, 14);
    VDP_LOGOP(4);
    VDP_BFILL(200, 150, 220, 170, 6);
    VDP_LOGOP(0);
    VDP_BFILL(0, 256 + 10, 40, 256 + 40, 9);
    VDP_LINE(0, 256, 255, 256 + 211, 3);
    VDP_DISPPAGE(1);
    VDP_HSCROLL(13);
    VDP_VSCROLL(5);
    VDP_PALETTE(3, 1, 2, 3);
    VDP_WAIT();
    R[0] = VDP_POINT(10, 10);
    R[1] = VDP_POINT(11, 10);
    R[2] = VDP_POINT(128, 56);
    R[3] = VDP_POINT(300, 10);
    R[4] = VDP_POINT(41, 150);
    R[5] = VDP_POINT(20, 256 + 20);
    R[6] = VDP_POINT(65, 65);
    VDP_PALETTE(15, 1, 2, 3);
    KEY();

    VDP_WAIT();
    MSX_SCREEN(8);
    VDP_CLS(0, $1C);
    VDP_PSET(5, 5, $E3);
    VDP_LINE(0, 0, 255, 211, $FF);
    VDP_BOX(20, 20, 120, 90, $03);
    VDP_COPY(0, 0, 32, 32, 100, 100);
    VDP_CIRCLE(200, 150, 40, $E0);
    VDP_PALINIT();
    VDP_WAIT();
    R[7] = VDP_POINT(5, 5);
    R[8] = VDP_POINT(105, 105);
    R[9] = VDP_POINT(20, 50);
    VDP_PALETTE(15, 2, 5, 6);
    KEY();

    VDP_WAIT();
    MSX_SCREEN(0);
    PRINT("R");
    FOR I = 0 TO 9 { PRINT(" ", R[I]); }
    PRINT(/, "VDP DONE", /);
    KEY();
}
"""

# Part 4: the PSG driver (msx2: H.TIMI through the trampoline in page 3). One
# tone on channel A (as M4), paused, resumed, an effect over it, stopped and
# the hook given back. Track data: 217, 2 = mixing, tone on; 215 = volume
# 15; 36 = a tone, 30 = its frames; $FE = again from the start, $FF = the end.
# The waits count JIFFY (FC9EH); VSYNC() is called too (a stub on the MSX).
PSG = r"""
ARRAY BYTE TRACK[5], BYTE SONG[6], BYTE EFFECT[5], BYTE SFX[6];
VAR T;

TICKS(N)
{
    T = MEMW[$FC9E];
    WHILE MEMW[$FC9E] - T < N DO { }
}

MAIN()
VAR I;
{
    TRACK[0] = 217; TRACK[1] = 2; TRACK[2] = 215; TRACK[3] = 36; TRACK[4] = 30; TRACK[5] = $FE;
    EFFECT[0] = 217; EFFECT[1] = 2; EFFECT[2] = 212; EFFECT[3] = 20; EFFECT[4] = 20; EFFECT[5] = $FF;
    FOR I = 0 TO 6 { SONG[I] = 0; SFX[I] = 0; }
    MEMW[&SONG[1]] = &TRACK[0];
    SFX[0] = 1;
    MEMW[&SFX[1]] = &EFFECT[0];
    PSG_INIT();
    PSG_PLAY(&SONG[0]);
    PRINT("PLAYING", /);
    TICKS(60);
    PSG_PAUSE();
    TICKS(30);
    PSG_RESUME();
    TICKS(30);
    PSG_SFX(&SFX[0]);
    TICKS(60);
    VSYNC();
    PSG_STOP();
    PSG_END();
    PRINT("PSG DONE", /);
}
"""

# Part 6: the trigger buttons, the stick and a key: a line each time they change;
# Q ends it.
INPUT = r"""
MAIN()
VAR S, L, K;
{
    L = -1;
    K = 0;
    WHILE K <> 'Q' DO {
        S = STRIG(0) + STRIG(1) * 2 + STRIG(2) * 4 + STRIG(3) * 8 + STRIG(4) * 16 + STICK2(0) * 32;
        IF S <> L THEN { PRINT("S=", S, /); L = S; }
        K = INKEY(0);
    }
    PRINT("INPUT DONE", /);
}
"""


def example(name):
    """slang's examples/NAME (the SLANG-compiler of $SLANG_HOME)."""
    return (Path(msx.libpack.slang_home()) / "examples" / name).read_text(encoding="latin-1")


def include(name):
    return (Path(msx.libpack.slang_home()) / "include" / name).read_text(encoding="latin-1")


class Parts(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        msx.require()
        cli.setup()
        cls.temp = tempfile.TemporaryDirectory(prefix="slangide-msx-parts-")
        cls.addClassCleanup(cls.temp.cleanup)

    def coms(self, source, includes=()):
        """The source (with #INCLUDE files: names in include/) as COMs:
        {"slangc": slangc -E msx2's, "ours": SLANG.COM's}."""
        work = Path(self.temp.name) / self.id().rsplit(".", 1)[-1]
        theirs = msx.compile_com(source, "msx2", work,
                                 includes=[Path(msx.libpack.slang_home()) / "include" / n for n in includes])
        ours = cli.compile_com({"T.SL": source, **{n: include(n) for n in includes}}, "T")
        return {"slangc": theirs, "ours": ours}

    def run_both(self, coms, steps, files=None):
        """Each COM as T.COM (with files) on its own openMSX: steps(session)
        adds what to do and read -> {"slangc": values+screens, "ours": ...}."""
        results = {}
        for who in WHO:
            session = msx.Session({"T.COM": coms[who], **(files or {})})
            steps(session)
            result = session.run(timeout=300)
            results[who] = {**{k: bytes(v) if isinstance(v, list) else v for k, v in result.values.items()},
                            **{f"screen:{k}": v for k, v in result.screens.items() if k != "_last"}}
        return results

    def assert_same(self, results, *names):
        for name in names:
            a, b = results["slangc"][name], results["ours"][name]
            if a != b and isinstance(a, bytes):
                at = next(i for i in range(min(len(a), len(b))) if a[i] != b[i]) if len(a) == len(b) else None
                self.fail(f"{name}: differs" + (f" first at {at:05X}H: slangc {a[max(0, at - 4):at + 8].hex()}"
                                                f" ours {b[max(0, at - 4):at + 8].hex()}" if at is not None
                                                else f" in length ({len(a)}, {len(b)})"))
            self.assertEqual(a, b, name)

    # --- Part 1: slang's MSX2VDP.SL -------------------------------------------
    def test_p1_vdp_example(self):
        """examples/MSX2VDP.SL: frames, lines, a pattern copied with TIMP,
        the vertical scroll. 30 interrupts after the scroll starts, VRAM (all
        128K), the VDP's registers and palette are the same; a key ends it
        and the screen is the DOS's again (the exit's restore)."""
        coms = self.coms(example("MSX2VDP.SL"))

        def steps(s):
            s.start("T")
            s.mark("scroll", "[debug read {VDP regs} 23] != 0")
            s.wait_ticks("scroll", 30)
            s.read_block("vram", "VRAM", 0, 0x20000)
            s.read_bytes("regs", "VDP regs", 0, 32)
            s.read_bytes("palette", "VDP palette", 0, 32)
            s.type(" ")
            s.finish()
            s.read_bytes("regs_after", "VDP regs", 0, 32)
            s.screen("after")
            s.command("DIR /W")
            s.screen("dir")
        results = self.run_both(coms, steps)
        self.assert_same(results, "vram", "regs", "palette", "regs_after")
        ours = results["ours"]
        self.assertEqual(ours["regs"][0] & 0x0E, 0x06, "SCREEN 5")
        self.assertNotEqual(ours["regs"][23], 0, "scrolled")
        self.assertEqual(ours["palette"][4:6], bytes([0x70, 0x01]), "palette 2: R7 G1 B0")
        self.assertGreater(len(set(ours["vram"][:0x6A00])), 8, "drawn in many colours")
        self.assertEqual(ours["regs_after"][0] & 0x0E, 0x00, "back to the text screen")
        self.assertEqual(ours["regs_after"][23], 0)
        self.assertIn("T       .COM", ours["screen:dir"])

    # --- Part 2: the rest of the VDP functions --------------------------------
    def test_p2_vdp_functions(self):
        """VDP_PSET (and XOR), VDP_CIRCLE (clipped, r = 0), VDP_PUT,
        VDP_BFILL with OR, AND, NOT, VDP_DISPPAGE, VDP_HSCROLL, VDP_VSCROLL,
        VDP_PALETTE on SCREEN 5; VDP_LINE, VDP_BOX, VDP_COPY, VDP_CIRCLE,
        VDP_PALINIT on SCREEN 8; VDP_POINT's values shown. The same VRAM,
        registers and palette at each stage, the same values; and the values
        are the colours drawn."""
        coms = self.coms(VDPREST)

        def steps(s):
            s.start("T")
            for stage, (rb, g) in (("s5", (0x13, 2)), ("s8", (0x26, 5))):
                s.mark(stage, f"[debug read {{VDP palette}} 30] == {rb} && [debug read {{VDP palette}} 31] == {g}")
                s.wait_ticks(stage, 10)
                s.read_block(f"vram_{stage}", "VRAM", 0, 0x20000)
                s.read_bytes(f"regs_{stage}", "VDP regs", 0, 32)
                s.read_bytes(f"palette_{stage}", "VDP palette", 0, 32)
                s.type(" ")
            s.mark("text", "[string match {*VDP DONE*} [screen]]")
            s.screen("values")
            s.type(" ")
            s.finish()
        results = self.run_both(coms, steps)
        self.assert_same(results, "vram_s5", "regs_s5", "palette_s5", "vram_s8", "regs_s8", "palette_s8",
                         "screen:values")
        ours = results["ours"]
        line = next(l.strip() for l in ours["screen:values"].splitlines() if l.strip().startswith("R "))
        values = [int(v) for v in line.split()[1:]]
        # XOR 7 ^ 5, 9, the circle's top, outside, IMG[0]'s left dot (0),
        # page 1's fill, OR 4 | 1; SCREEN 8: E3, the copy of (5,5), the box
        self.assertEqual(values, [2, 9, 11, 0, 0, 9, 5, 0xE3, 0xE3, 3])
        self.assertEqual(ours["regs_s5"][0] & 0x0E, 0x06, "SCREEN 5")
        self.assertEqual(ours["regs_s8"][0] & 0x0E, 0x0E, "SCREEN 8")
        self.assertEqual(ours["regs_s5"][2] & 0x60, 0x20, "page 1 shown")
        # VDP_VSCROLL(5): R#23; VDP_HSCROLL(13): R#26 = (13 + 7) / 8, R#27 = -13 & 7
        self.assertEqual((ours["regs_s5"][23], ours["regs_s5"][26], ours["regs_s5"][27]), (5, 2, 3), "scrolled")

    # --- Part 3: slang's MSX2PIC.SL and VDP_BLOAD ---------------------------------
    def test_p3_picture_file(self):
        """examples/MSX2PIC.SL with PIC.SC5 (tools/msx/make_pic.py): page 0
        is the file's bytes, the same in both. Without the file, with a file
        not of BSAVE's form, and with one cut short, the error number shown
        is 1, 2, 3 in both."""
        coms = self.coms(example("MSX2PIC.SL"))
        picture = make_pic.sc5()

        def steps(s):
            s.start("T")
            s.mark("loaded", f"[debug read VRAM 0x69FF] == {picture[-1]}")
            s.wait_ticks("loaded", 10)
            s.read_block("page0", "VRAM", 0, 0x6A00)
            s.read_bytes("regs", "VDP regs", 0, 32)
            s.type(" ")
            s.finish()
        results = self.run_both(coms, steps, {"PIC.SC5": picture})
        self.assert_same(results, "page0", "regs")
        self.assertEqual(results["ours"]["page0"], picture[7:])
        self.assertEqual(results["ours"]["regs"][0] & 0x0E, 0x06, "SCREEN 5")
        for number, files in ((1, {}), (2, {"PIC.SC5": b"\x00" + picture[1:]}),
                              (3, {"PIC.SC5": picture[:0x3000]})):
            with self.subTest(error=number):
                def steps(s):
                    s.command("T")
                    s.screen("after")
                results = self.run_both(coms, steps, files)
                self.assert_same(results, "screen:after")
                self.assertIn(f"PIC.SC5 ERROR {number}", results["ours"]["screen:after"])

    # --- Part 4: the PSG driver ---------------------------------------------------
    def test_p4_psg_driver(self):
        """libmsx_psg on H.TIMI (msx2's trampoline in page 3): the PSG's
        registers at the same interrupts after the tone starts, while it
        plays, paused, resumed, under the effect and after PSG_END; the hook
        (FD9FH) given back; the next command works."""
        coms = self.coms(PSG)
        at = {"playing": 20, "paused": 75, "resumed": 105, "effect": 130}

        def steps(s):
            s.read_bytes("hook_before", "memory", 0xFD9F, 5)
            s.start("T")
            s.mark("tone", "([debug read {PSG regs} 8] & 0x0F) == 15")
            for name, ticks in at.items():
                s.wait_ticks("tone", ticks)
                s.read_bytes(name, "PSG regs", 0, 14)
            s.finish()
            s.read_bytes("stopped", "PSG regs", 0, 14)
            s.read_bytes("hook_after", "memory", 0xFD9F, 5)
            s.screen("after")
            s.command("DIR /W")
            s.screen("dir")
        results = self.run_both(coms, steps)
        self.assert_same(results, *at, "stopped", "hook_after")
        ours = results["ours"]
        self.assertEqual(ours["playing"][7] & 0x01, 0, "tone A on")
        self.assertEqual(ours["playing"][8] & 0x0F, 15)
        self.assertNotEqual(ours["playing"][0] | ours["playing"][1] << 8, 0)
        self.assertEqual(ours["paused"][8] & 0x0F, 0, "paused: silent")
        self.assertEqual(ours["resumed"][8] & 0x0F, 15)
        self.assertEqual(ours["effect"][8] & 0x0F, 12, "the effect's volume")
        self.assertEqual(ours["stopped"][8] & 0x0F, 0)
        self.assertEqual(ours["hook_after"], ours["hook_before"])
        self.assertIn("PSG DONE", ours["screen:after"])
        self.assertIn("T       .COM", ours["screen:dir"])

    # --- Part 5: the sprite drivers -------------------------------------------
    def test_p5_sprite_driver(self):
        """examples/MSXSPDRV.SL (MSXGRP.LIB, SPDRV_; it never ends). Its loop
        moves the sprites and flips the sprite table (SPDRV_UPDATE,
        SPDRV_FLIP: R#5 36H / 37H) once every 2 interrupts (WAIT_VSYNC(2)).
        That is the program's loop, not the interrupt: the two compilers'
        code takes different times in it, so the frame a change is seen in
        can differ (R#5 did: openMSX showed the same tables at the same
        frames, the flip a frame apart now and then). What must be the same
        is the order of the tables (1B00H-1BFFH) frame by frame from the
        first flip, repeats taken out, the first 15; R#5 takes both values
        in each. Then RIGHT held for 30 frames moves the player (its three
        sprites' X) from 10 to the right in both, by the same number of
        turns of the loop give or take one; the other sprites stay where
        they are, the same in both."""
        coms = self.coms(example("MSXSPDRV.SL"), includes=["MSXGRP.LIB"])
        frames = 40

        def steps(s):
            s.start("T")
            s.mark("large", "([debug read {VDP regs} 1] & 0x02) != 0")
            s.mark("flip", "[debug read {VDP regs} 5] == 0x37")
            for tick in range(frames):
                s.wait_ticks("flip", tick)
                s.read_block(f"sat{tick}", "VRAM", 0x1B00, 0x100)
                s.read_bytes(f"r5_{tick}", "VDP regs", 5, 1)
            s.key(8, 0x80, True)
            s.wait_ticks("flip", frames + 30)
            s.key(8, 0x80, False)
            s.wait_ticks("flip", frames + 34)
            s.read_block("sat_moved", "VRAM", 0x1B00, 0x100)
            s.read_bytes("r5_moved", "VDP regs", 5, 1)
            s.read_bytes("regs", "VDP regs", 0, 32)
        results = self.run_both(coms, steps)
        orders = {}
        for who in WHO:
            r, order = results[who], []
            for tick in range(frames):
                if not order or order[-1] != r[f"sat{tick}"]:
                    order.append(r[f"sat{tick}"])
            self.assertGreaterEqual(len(order), 15, f"{who}: the loop turns")
            orders[who] = order[:15]
            self.assertEqual({r[f"r5_{t}"] for t in range(frames)}, {b"\x36", b"\x37"}, f"{who}: flipped")
        self.assertEqual(orders["slangc"], orders["ours"])
        self.assertEqual(results["ours"]["regs"][0] & 0x0E, 0x02, "SCREEN 2 (graphic 2: M3)")

        def sprites(r, sat, r5):        # the table shown (R#5): (Y, X, pattern, colour) of those in use
            table = r[sat][0x80:] if r[r5] == b"\x37" else r[sat][:0x80]
            return [tuple(table[i:i + 4]) for i in range(0, 0x80, 4) if table[i] != 0xD0]

        def player_x(entries):         # the player: three sprites in one place, colours 1, 9 (and 15)
            xs = {x for y, x, _, colour in entries if colour in (1, 9)}
            self.assertEqual(len(xs), 1, entries)
            return xs.pop()
        moved = {}
        for who in WHO:
            before = sprites(results[who], f"sat{frames - 1}", f"r5_{frames - 1}")
            after = sprites(results[who], "sat_moved", "r5_moved")
            self.assertEqual(player_x(before), 10, f"{who}: the player starts at X 10")
            moved[who] = player_x(after)
            self.assertGreater(moved[who], 20, f"{who}: RIGHT moved the player")
            others = sorted(e for e in after if e[3] == 15 and e[1] != moved[who])
            moved[who + " others"] = others
        # one X a turn of the loop; RIGHT held for 30 frames is about 15 turns,
        # one more or less as the frames fall (the code's speed)
        self.assertLessEqual(abs(moved["slangc"] - moved["ours"]), 1, moved)
        self.assertEqual(moved["slangc others"], moved["ours others"])

    def test_p5_sprite_driver_2(self):
        """examples/MSXSPDRV2.SL as it is (SPDRV2_; 0b binary numbers in its
        #ASM; it never ends): SPDRV2_UPDATE copies, for each sprite, 16 bytes
        of the program's #ASM table sprite_color_table to the sprite colour
        table (LD DE,!sprite_color_table: the linker joins the runtime to the
        program's #ASM label). Both COMs run in SCREEN 5. In each, every
        sprite shown has one 16-byte row of the program's table as its
        colours. The sprites' places and patterns, the two sprite tables
        (7200H and 7600H) taken as one set, are the same in both. Which
        colours are chosen is not compared: RND, seeded from R, may choose
        others from run to run."""
        source = example("MSXSPDRV2.SL")
        rows = self.table_rows(source, "sprite_color_table")
        self.assertGreaterEqual(len(rows), 4)
        coms = self.coms(source, includes=["MSXGRP.LIB"])

        def steps(s):
            s.start("T")
            s.mark("screen5", "([debug read {VDP regs} 0] & 0x0E) == 0x06")
            s.wait_ticks("screen5", 60)
            for name, at in (("colour1", 0x7000), ("sat1", 0x7200), ("colour2", 0x7400), ("sat2", 0x7600)):
                s.read_block(name, "VRAM", at, 0x200 if name.startswith("colour") else 0x80)
        results = self.run_both(coms, steps)
        shown = {}
        for who in WHO:
            r, entries = results[who], set()
            for table in ("1", "2"):
                sat, colour = r["sat" + table], r["colour" + table]
                for plane in range(32):
                    y, x, pattern = sat[plane * 4:plane * 4 + 3]
                    if y in (0xD8, 0xD9):           # (216: SPDRV2's hidden; 217: none after)
                        continue
                    entries.add((y, x, pattern))
                    self.assertIn(colour[plane * 16:plane * 16 + 16], rows,
                                  f"{who}: plane {plane} of table {table}: not a row of sprite_color_table")
            self.assertGreaterEqual(len(entries), 7, f"{who}: the sprites")
            shown[who] = sorted(entries)
        self.assertEqual(shown["slangc"], shown["ours"])

    @staticmethod
    def table_rows(source, label):
        """The 16-byte rows of a #ASM table of "db 0xNN" lines after label:."""
        lines = source.replace("\r\n", "\n").split("\n")
        at = next(i for i, line in enumerate(lines) if line.strip() == label + ":")
        data = []
        for line in lines[at + 1:]:
            match = re.match(r"\s*db\s+0x([0-9A-Fa-f]{2})", line)
            if not match:
                if line.strip() and not line.strip().startswith(";"):
                    break
                continue
            data.append(int(match.group(1), 16))
        return {bytes(data[i:i + 16]) for i in range(0, len(data) - 15, 16)}

    # --- Part 6: STRIG, STICK2, INKEY ------------------------------------------
    def test_p6_trigger_stick_keys(self):
        """STRIG(0..4), STICK2(0) and INKEY(0): SPACE held, then RIGHT held,
        then Q. The same lines in both: SPACE is STRIG(0), RIGHT is STICK2's 2."""
        coms = self.coms(INPUT)

        def steps(s):
            s.start("T")
            s.mark("ready", "[string match {*S=0*} [screen]]")
            s.wait_ticks("ready", 10)
            s.key(8, 0x01, True)
            s.wait_ticks("ready", 30)
            s.key(8, 0x01, False)
            s.wait_ticks("ready", 50)
            s.key(8, 0x80, True)
            s.wait_ticks("ready", 70)
            s.key(8, 0x80, False)
            s.wait_ticks("ready", 90)
            s.type("Q")
            s.finish()
            s.screen("after")
        results = self.run_both(coms, steps)
        self.assert_same(results, "screen:after")
        lines = [l.strip() for l in results["ours"]["screen:after"].splitlines()]
        seen = [l for l in lines if l.startswith("S=")]
        self.assertEqual(seen[:5], ["S=0", "S=1", "S=0", "S=64", "S=0"])   # (STICK2: RIGHT is 2)
        self.assertIn("INPUT DONE", lines)

    # --- every MSX part is used somewhere -------------------------------------
    def test_every_msx_function_is_run(self):
        """The functions of libmsx_vdp (@param_count), the PSG driver (not
        PSG_BASE, PSG_PROC), the sprite drivers' SPDRV_ and SPDRV2_ (not
        their _WORK, _INCLUDE), STRIG, STICK2 and VDP_BLOAD are called in the
        sources that parts 1-6 run (with MSXGRP.LIB): a function slang adds fails this
        until a test runs it."""
        runtime = Path(msx.libpack.slang_home()) / "runtime"
        names = set()
        vdp = (runtime / "libmsx_vdp.asm").read_text(encoding="utf-8")
        for block in re.split(r"(?m)^; @name ", vdp)[1:]:
            if "\n; @param_count" in block:
                names.add(block.split()[0])
        for file, prefix in (("libmsx_psg.asm", "PSG_"), ("libmsx_spdrv.asm", "SPDRV_"),
                             ("libmsx_spdrv.asm", "SPDRV2_")):
            for name in re.findall(r"(?m)^; @name (\S+)", (runtime / file).read_text(encoding="utf-8")):
                if name.startswith(prefix) and name not in ("PSG_BASE", "PSG_PROC") \
                        and not name.endswith(("_WORK", "_INCLUDE")):
                    names.add(name)
        names |= {"STRIG", "STICK2", "VDP_BLOAD", "VSYNC"}
        self.assertGreaterEqual(len(names), 30)
        corpus = "\n".join([example("MSX2VDP.SL"), VDPREST, example("MSX2PIC.SL"), PSG,
                            example("MSXSPDRV.SL"), example("MSXSPDRV2.SL"), include("MSXGRP.LIB"), INPUT])
        missing = sorted(n for n in names if not re.search(rf"\b{n}\s*\(", corpus))
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
