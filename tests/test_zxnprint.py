"""PRINT on the Next's text screen goes up a line past the bottom, COLOR
colours what PRINT writes, and GETL / GETLIN / LINPUT / INPUT read a line
(runtime/libzxn_print.asm, libzxn_norom.asm, libzxn_input.asm).

The model's ROM has no font and no key scan, so the text is checked with
CONST __NOROM = 1 (the program's own font, GETC__NOROM); the ROM versions
were looked at in CSpect. The screen is the one the IDE keeps after the run
(PG_USCREEN: 6144 bytes of dots, then 768 of colours).
"""
import sys
import unittest

from harness import KEYS, ROOT, setup
from test_compiler import STEPS, CompilerMachine, parse_map

sys.path.insert(0, str(ROOT / "tools"))
from font import font_bytes  # noqa: E402

FONT = font_bytes()
NOROM = "CONST __NOROM = 1;\n"
CAPS, SYM = (0, 0), (7, 1)
WHITE = 0x38                    # the IDE's text screen at the start: black on white


def setUpModule():
    setup()


def glyph(ch):
    return FONT[8 * ord(ch): 8 * ord(ch) + 8]


class Screen(CompilerMachine):
    def kept(self):
        return self.phys_bytes(self.pages()[self.lay["PG_USCREEN"]], 0, 0x1B00)

    def cell(self, row, column, kept=None):
        kept = kept or self.kept()
        at = (row & 0x18) << 8 | (row & 7) << 5 | column
        return bytes(kept[at + 0x100 * line] for line in range(8))

    def attr(self, row, column, kept=None):
        return (kept or self.kept())[0x1800 + 32 * row + column]

    def run_ok(self, source):
        run = self.compile_run(source)
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END", run.screen)
        return run


class Scroll(Screen):
    def test_thirty_lines(self):
        # line i is a letter; after 30 lines the bottom (23) is line 29 and
        # the top line 6 (the 30th line's CR waits: no scroll for it yet)
        self.run_ok(NOROM + "VAR I;\nMAIN() BEGIN FOR I = 0 TO 29 BEGIN PRINT(CHR$(65 + I MOD 26), /); END; END;\n")
        kept = self.kept()
        for row in range(24):
            self.assertEqual(self.cell(row, 0, kept), glyph(chr(65 + (row + 6) % 26)), row)
            self.assertEqual(self.cell(row, 1, kept), bytes(8), row)

    def test_bottom_right_waits(self):
        # the last cell does not scroll; the next character does, once
        source = NOROM + """MAIN()
BEGIN
  LOCATE(0, 1); PRINT("A");
  LOCATE(31, 23); PRINT("X");
  {}
END;
"""
        self.run_ok(source.format(""))
        kept = self.kept()
        self.assertEqual(self.cell(1, 0, kept), glyph("A"))
        self.assertEqual(self.cell(23, 31, kept), glyph("X"))
        self.run_ok(source.format('PRINT("Y");'))
        kept = self.kept()
        self.assertEqual(self.cell(0, 0, kept), glyph("A"))
        self.assertEqual(self.cell(22, 31, kept), glyph("X"))
        self.assertEqual(self.cell(23, 0, kept), glyph("Y"))
        self.assertEqual(self.cell(23, 31, kept), bytes(8))

    def test_far_below_scrolls_once(self):
        self.run_ok(NOROM + 'MAIN() BEGIN LOCATE(0, 1); PRINT("A"); LOCATE(0, 30); PRINT("Z"); END;\n')
        kept = self.kept()
        self.assertEqual(self.cell(0, 0, kept), glyph("A"))
        self.assertEqual(self.cell(23, 0, kept), glyph("Z"))

    def test_long_line_wraps_and_scrolls(self):
        # 70 characters from (0, 22): rows 22 and 23, then one scroll
        self.run_ok(NOROM + "VAR I;\nMAIN() BEGIN LOCATE(0, 22); "
                    "FOR I = 0 TO 69 BEGIN PRINT(CHR$(65 + I MOD 26)); END; END;\n")
        kept = self.kept()
        for i in range(70):
            row = 21 + i // 32
            self.assertEqual(self.cell(row, i % 32, kept), glyph(chr(65 + i % 26)), i)

    def test_rom_print_keeps_to_the_screen(self):
        # the ROM PRT (no font in the model): 40 lines no longer write over the
        # colours and NextZXOS's variables
        run = self.run_ok("VAR I;\nMAIN() BEGIN FOR I = 0 TO 39 BEGIN PRINT(I, /); END; END;\n")
        self.assertEqual(run.text, "".join(f"{i}\r" for i in range(40)))
        kept = self.kept()
        self.assertEqual(set(kept[0x1800:]), {WHITE})

    def test_rom_print_leaves_past_the_screen(self):
        # 5B00H-5FFFH (page 10, after the colours) as the program finds it and
        # as it leaves it, read at RT_RETURN before the IDE puts its saved
        # NextZXOS variables back
        (self.root / "SOURCE.SL").write_bytes(b"VAR I;\nMAIN() BEGIN FOR I = 0 TO 39 BEGIN PRINT(I, /); END; END;\n")
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.m.nx_break_also(self.k("K_KEY_IDLE"))
        self.assertEqual(self.run_to(self.k("K_RUNIMAGE"), STEPS), 3)
        self.m.nx_break_also(65536)
        self.assertEqual(self.m.nx_reg(0), self.k("K_RUNIMAGE"), self.text()[:300])
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3)
        before = self.phys_bytes(10, 0x1B00, 0x500)
        self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3, "the program did not return")
        self.assertEqual(self.phys_bytes(10, 0x1B00, 0x500), before)
        self.wait_key(STEPS)


class Colour(Screen):
    def test_no_colour_writes_no_colours(self):
        self.run_ok(NOROM + 'MAIN() BEGIN LOCATE(3, 5); PRINT("AB"); END;\n')
        self.assertEqual(set(self.kept()[0x1800:]), {WHITE})

    def test_colour_and_back(self):
        self.run_ok(NOROM + 'MAIN() BEGIN COLOR($47); PRINT("AB"); COLOR(0); PRINT("C"); END;\n')
        kept = self.kept()
        self.assertEqual([self.attr(0, c, kept) for c in range(4)], [0x47, 0x47, WHITE, WHITE])
        self.assertEqual(set(kept[0x1800 + 2:]), {WHITE})

    def test_rom_print_colours_too(self):
        self.run_ok('MAIN() BEGIN LOCATE(5, 2); COLOR($16); PRINT("AB"); END;\n')
        kept = self.kept()
        self.assertEqual([self.attr(2, c, kept) for c in range(4, 8)], [WHITE, 0x16, 0x16, WHITE])

    SCROLLED = NOROM + """VAR R;
MAIN()
BEGIN
  FOR R = 0 TO 23 BEGIN MEMSET($5800 + R * 32, R + 1, 32); END;
  LOCATE(0, 23); PRINT("A", /);
  {}PRINT("B");
END;
"""

    def test_colours_go_up(self):
        self.run_ok(self.SCROLLED.format(""))
        kept = self.kept()
        for row in range(23):
            self.assertEqual({self.attr(row, c, kept) for c in range(32)}, {row + 2}, row)
        self.assertEqual({self.attr(23, c, kept) for c in range(32)}, {24})   # kept as it was
        self.assertEqual(self.cell(22, 0, kept), glyph("A"))
        self.assertEqual(self.cell(23, 0, kept), glyph("B"))

    def test_the_new_bottom_line_takes_the_colour(self):
        self.run_ok(self.SCROLLED.format("COLOR($47); "))
        kept = self.kept()
        self.assertEqual({self.attr(22, c, kept) for c in range(32)}, {24})
        self.assertEqual({self.attr(23, c, kept) for c in range(32)}, {0x47})


class LineInput(Screen):
    """Keys are pressed and let go while the program runs (GETC__NOROM reads
    the key rows); the PRINT after the input shows what came back."""

    def run_typing(self, source, keys):
        (self.root / "SOURCE.SL").write_bytes(source.encode("latin-1"))
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.m.nx_break_also(self.k("K_KEY_IDLE"))
        self.assertEqual(self.run_to(self.k("K_RUNIMAGE"), STEPS), 3)
        self.m.nx_break_also(65536)
        self.assertEqual(self.m.nx_reg(0), self.k("K_RUNIMAGE"), self.text()[:300])
        map_text = (self.root / "SOURCE.MAP").read_bytes().decode("latin-1")
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3)
        self.m.nx_watch(parse_map(map_text)["P"]["PRT"][0])
        back = self.run_to(self.lay["RT_RETURN"], 300_000) == 3
        for key in keys:
            self.assertFalse(back, "the program returned before all the keys")
            self.m.nx_keys(8, 0)
            for name in key:                     # a shift first, as a person presses it (the
                row, bit = {"CAPS": CAPS, "SYM": SYM}.get(name) or KEYS[name]   # program may
                self.m.nx_key_add(row, 0xFF ^ (1 << bit))     # stop between reading the
                back = back or self.run_to(self.lay["RT_RETURN"], 100_000) == 3   # shift and the key)
            back = back or self.run_to(self.lay["RT_RETURN"], 300_000) == 3
            self.m.nx_keys(8, 0)
            back = back or self.run_to(self.lay["RT_RETURN"], 300_000) == 3
        if not back:
            self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3, "the program did not return")
        output = bytes(self.m.nx_watched(i) for i in range(self.m.nx_watch_len())).decode("latin-1")
        self.m.nx_watch(65536)
        self.wait_key(STEPS)
        return output

    GETL = NOROM + """ARRAY BYTE B[256];
VAR N;
MAIN() BEGIN N = {call}; PRINT("=", N, ":", B[0], ",", B[1], ",", B[2], ",", B[3]); END;
"""

    def shown(self, output):
        """What the input wrote (the mark _ and its rubbing out left out), and the result line."""
        typed, _, result = output.partition("=")
        return typed.replace("_", "").replace(" ", ""), result

    def test_two_characters(self):
        out = self.run_typing(self.GETL.format(call="GETL(&B)"), [["1"], ["2"], ["\r"]])
        typed, result = self.shown(out)
        self.assertEqual(typed, "12\r")
        self.assertEqual(result, "2:49,50,0,0")

    def test_delete(self):
        out = self.run_typing(self.GETL.format(call="GETL(&B)"),
                              [["CAPS", "0"], ["A"], ["B"], ["CAPS", "0"], ["C"], ["\r"]])
        self.assertEqual(self.shown(out)[1], "2:97,99,0,0")

    def test_the_most(self):
        out = self.run_typing(self.GETL.format(call="GETLIN(&B, 2)"), [["A"], ["B"], ["C"], ["\r"]])
        self.assertEqual(self.shown(out)[1], "2:97,98,0,0")
        out = self.run_typing(self.GETL.format(call="LINPUT(&B, 1)"), [["A"], ["B"], ["\r"]])
        self.assertEqual(self.shown(out)[1], "1:97,0,0,0")

    def test_edit_cancels(self):
        out = self.run_typing(self.GETL.format(call="GETL(&B)"), [["A"], ["CAPS", "1"]])
        self.assertEqual(self.shown(out)[1], "65535:27,0,0,0")

    def test_break_cancels(self):
        # CAPS SHIFT + SPACE (a short BREAK) cancels too: the key table gives a
        # space, and with CAPS SHIFT down it is BREAK (a long BREAK still stops
        # the program in the IDE)
        out = self.run_typing(self.GETL.format(call="GETL(&B)"), [["A"], ["CAPS", " "]])
        self.assertEqual(self.shown(out)[1], "65535:27,0,0,0")
        out = self.run_typing(self.GETL.format(call="GETL(&B)"), [[" "], ["\r"]])
        self.assertEqual(self.shown(out)[1], "1:32,0,0,0")      # a space alone is a space

    def test_held_key_is_one_character(self):
        # held over many polls: still one character (the next waits for the release)
        source = self.GETL.format(call="GETL(&B)")
        out = self.run_typing(source, [["A"], ["\r"]])
        self.assertEqual(self.shown(out)[1], "1:97,0,0,0")

    INPUT = NOROM + "VAR N;\nMAIN() BEGIN N = INPUT(); PRINT(\"=\", N, \":\", ^CARRY); END;\n"

    def test_input_numbers(self):
        sym = lambda ch: [["SYM", ch]]
        cases = [([["1"], ["2"], ["\r"]], "12:0"),
                 (sym("J") + [["1"], ["2"], ["\r"]], "65524:0"),             # -12 (SYMBOL SHIFT + J)
                 (sym("4") + [["1"], ["F"], ["\r"]], "31:0"),                # $1F
                 ([[" "], ["7"], ["\r"]], "7:0"),
                 ([["A"], ["B"], ["\r"]], "0:1"),
                 ([["1"], ["2"], ["A"], ["\r"]], "12:0"),                    # the number at the head
                 ([["\r"]], "0:1"),
                 ([["CAPS", "1"]], "0:1")]
        for keys, expected in cases:
            with self.subTest(expected=expected):
                out = self.run_typing(self.INPUT, keys)
                self.assertEqual(self.shown(out)[1], expected)
                self.tearDown()
                self.setUp()

    def test_bottom_right(self):
        # from (30, 23): the 2nd character goes past the bottom right; the
        # mark waits on the new bottom line; DELETE goes back over the scroll
        source = NOROM + """ARRAY BYTE B[256];
VAR N;
MAIN() BEGIN LOCATE(30, 23); N = GETL(&B); PRINT("=", N, ":", B[0], ",", B[1], ",", B[2]); END;
"""
        out = self.run_typing(source, [["A"], ["B"], ["CAPS", "0"], ["C"], ["\r"]])
        self.assertEqual(self.shown(out)[1], "2:97,99,0")
        kept = self.kept()
        # one scroll for the mark after B, C where B was (31, 22); ENTER's
        # line feed and the result line scroll once more
        self.assertEqual(self.cell(21, 30, kept), glyph("a"))
        self.assertEqual(self.cell(21, 31, kept), glyph("c"))
        self.assertEqual(self.cell(22, 0, kept), bytes(8))          # the mark rubbed out


class WorkAlone(Screen):
    def test_functions_alone(self):
        # these use ZXNWORK's works and now say @calls ZXNWORK: alone in a
        # program, the work is placed (it was 0000H before: SPR_SET wrote SP
        # there and read it back)
        for call in ("SPR_SET(1, 40, 50, 2)", "LOCATE(3, 4)", "SET_PAL(2, 1, 3)", "SET_PAL9(2, 1, 3)",
                     "LAYER_PRIORITY(1)", "ULA_VISIBLE(1)", "TILE_VISIBLE(0)",
                     "SPR_SET(0, 100, 80, $40); SPR_SCALE(0 + $8000, 0, 0)"):    # a 16-colour sprite
            with self.subTest(call=call):
                run = self.run_ok(f"MAIN() BEGIN {call}; END;\n")
                self.assertIn("ZXNWORK", run.map["P"])      # its works are placed
                self.tearDown()
                self.setUp()


class NewFunctions(Screen):
    """SPR_UPDATE, SPR_STATUS, MOUSE, CLS, BORDER and GETKEY(10). The model
    keeps what the program does up to RT_RETURN (the IDE then hides the
    sprites and sets the border back)."""

    def until_return(self, source, before=None):
        """Compile, start, run to RT_RETURN (before() at the start). Returns
        what PRINT wrote; the IDE is then left to finish the return."""
        (self.root / "SOURCE.SL").write_bytes(source.encode("latin-1"))
        self.boot()
        self.press("L")
        self.wait_key()
        self.hold("C")
        self.assertEqual(self.run_to(self.lay["RT_LAUNCH"], STEPS), 3, self.text()[:300])
        map_text = (self.root / "SOURCE.MAP").read_bytes().decode("latin-1")
        prt = parse_map(map_text).get("P", {}).get("PRT")
        self.m.nx_watch(prt[0] if prt else 65536)
        if before:
            before()
        self.assertEqual(self.run_to(self.lay["RT_RETURN"], STEPS), 3, "the program did not return")
        output = bytes(self.m.nx_watched(i) for i in range(self.m.nx_watch_len())).decode("latin-1")
        self.m.nx_watch(65536)
        return output

    def test_spr_update(self):
        # sprite 3: 4 bytes (no attribute 4), sprite 4: 5 bytes
        self.until_return("""ARRAY BYTE T[9];
MAIN()
BEGIN
  T[0] = 10; T[1] = 20; T[2] = 0; T[3] = $81;
  T[4] = 30; T[5] = 40; T[6] = $10; T[7] = $C2; T[8] = $80;
  SPR_UPDATE(3, &T, 9);
END;
""")
        self.assertEqual([self.m.nx_sprite_attr(3, i) for i in range(4)], [10, 20, 0, 0x81])
        self.assertEqual([self.m.nx_sprite_attr(4, i) for i in range(5)], [30, 40, 0x10, 0xC2, 0x80])
        self.assertEqual(self.m.nx_spr57_writes(), 9)

    def test_spr_update_lengths(self):
        for length in (0, 1, 256, 260):
            with self.subTest(length=length):
                self.until_return(f"ARRAY BYTE T[300];\nMAIN() BEGIN SPR_UPDATE(0, &T, {length}); END;\n")
                self.assertEqual(self.m.nx_spr57_writes(), length)
                self.tearDown()
                self.setUp()

    def test_spr_update_over_256_bytes(self):
        # 65 sprites of 4 bytes: the last two lie across the 256-byte step
        self.until_return("""ARRAY BYTE T[260];
VAR I;
MAIN()
BEGIN
  FOR I = 0 TO 64 BEGIN T[I * 4] = I; T[I * 4 + 1] = I + 100; T[I * 4 + 3] = $80; END;
  SPR_UPDATE(0, &T, 260);
END;
""")
        for s in (0, 62, 63, 64):
            self.assertEqual([self.m.nx_sprite_attr(s, i) for i in range(4)], [s, s + 100, 0, 0x80], s)

    def test_spr_update_nothing_keeps_the_sprite(self):
        # len 0 does not select first: the next 57H write is still sprite 7's
        self.until_return("""ARRAY BYTE T[4];
MAIN() BEGIN PORT[$303B] = 7; SPR_UPDATE(5, &T, 0); PORT[$57] = 99; END;
""")
        self.assertEqual((self.m.nx_sprite_attr(7, 0), self.m.nx_sprite_attr(5, 0)), (99, 0))

    def test_spr_status_and_mouse(self):
        def set_ports():
            self.m.nx_set_spr_status(3)
            for i, v in enumerate((12, 34, 0xFD)):
                self.m.nx_set_mouse(i, v)
        out = self.until_return('MAIN() BEGIN PRINT(SPR_STATUS(), " ", SPR_STATUS(), " ", '
                                'MOUSE(0), " ", MOUSE(1), " ", MOUSE(2), /); END;\n', set_ports)
        self.assertEqual(out, "3 0 12 34 253\r")

    def test_border_and_pad(self):
        out = self.until_return("MAIN() BEGIN BORDER(10); PRINT(GETKEY(10), /); END;\n",
                                lambda: self.m.nx_set_nextreg(0xB2, 0x05))
        self.assertEqual(self.m.nx_border() & 7, 2)
        self.assertEqual(out, "250\r")                 # pressed: 0 (B2H inverted)

    def test_cls(self):
        for colour, attrs in (("", {WHITE}), ("COLOR($47); ", {0x47})):
            with self.subTest(colour=colour):
                self.run_ok(NOROM + f'MAIN() BEGIN LOCATE(5, 5); PRINT("A"); {colour}CLS(); PRINT("B"); END;\n')
                kept = self.kept()
                self.assertEqual(self.cell(0, 0, kept), glyph("B"))
                self.assertEqual(set(kept[:0x1800]) - set(glyph("B")), set())
                self.assertEqual(self.cell(5, 5, kept), bytes(8))
                self.assertEqual(set(kept[0x1800:]), attrs)
                self.tearDown()
                self.setUp()


class GetlinLimit(Screen):
    run_typing, GETL, shown = LineInput.run_typing, LineInput.GETL, LineInput.shown

    def test_limit_is_255(self):
        # 0, 255 and more than 255 all stop at 255 characters: the 256th key is
        # not taken, byte 255 (55H before) is the end 0 and byte 256 (past a
        # GETL buffer) is left alone
        source = NOROM + """ARRAY BYTE B[258];
VAR N;
MAIN() BEGIN B[255] = $55; B[256] = $AA; N = GETLIN(&B, {n}); PRINT("=", N, ":", B[0], ",", B[254], ",", B[255], ",", B[256]); END;
"""
        keys = [["A"] if i % 2 == 0 else ["B"] for i in range(257)] + [["\r"]]
        for n in (0, 255, 257):
            with self.subTest(n=n):
                out = self.run_typing(source.format(n=n), keys)
                self.assertEqual(self.shown(out)[1], "255:97,97,0,170")
                self.tearDown()
                self.setUp()

    def test_more_than_255_is_255(self):
        for n, typed in ((2, 2), (255, 3), (257, 3)):
            with self.subTest(n=n):
                out = self.run_typing(self.GETL.format(call=f"GETLIN(&B, {n})"), [["A"], ["B"], ["C"], ["\r"]])
                self.assertEqual(self.shown(out)[1], f"{typed}:" + ",".join(
                    str([97, 98, 99][i]) if i < typed else "0" for i in range(4)))
                self.tearDown()
                self.setUp()


class SampleInput(Screen):
    """samples/INPUT.SL with the keys typed (under __NOROM: the model has no
    ROM key scan): a guess, something that is not a number, then 0 to end."""
    run_typing = LineInput.run_typing

    def test_guess_then_end(self):
        source = (ROOT / "samples/INPUT.SL").read_bytes().decode("latin-1").replace("\r\n", "\n")
        out = self.run_typing(NOROM + source, [["5"], ["0"], ["\r"], ["A"], ["\r"], ["0"], ["\r"]])
        out = out.replace("_", "").replace(" \x08", "")
        self.assertIn("GUESS MY NUMBER, 1 TO 100.", out)
        first, second, third = out.split("YOUR GUESS? ")[1:]
        self.assertTrue(first.startswith("50"), first)
        self.assertTrue(any(word in first for word in ("HIGHER.", "LOWER.", "RIGHT, IN 1 TRIES!")), first)
        self.assertIn("TYPE A NUMBER.", second)
        self.assertIn("BYE.", third)
        kept = self.kept()
        self.assertEqual(kept[0x1800], 0x38)                 # COLOR($38); CLS(): black on white


if __name__ == "__main__":
    unittest.main()
