"""The X1 samples (samples-x1/, its README.md): SLANG's examples at ae5d8d4
with the comments in English. The X1 IDE shows one-byte characters only.

- Every byte is printable ASCII, TAB, CR or LF; every line ends in CR LF;
  the names are 8.3 in capitals; Git keeps the bytes (.gitattributes -text).
- The code is the original's, byte for byte: with the comments taken away
  (code_only) each file hashes to what the original did (no SLANG checkout
  or slangc needed). The original's own hash is in the README.
- Except for the code in CHANGED, each run of lines there once: STARS_X1,
  TILETEST and TILSPR define the characters they show with the PCG attribute,
  the blank too (a real X1's PCG is undefined at power-on: manual-x1,
  samples-x1/README.md), and STARS_X1 keeps row 0 for its count as text.
"""
import hashlib
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples-x1"

# name -> (sha256 of SLANG ae5d8d4's file, sha256 of its code_only())
ORIGINALS = {
    "X1CGROM.SL": ("d25c7a1f26388c9176a12c4377f71e1d75c3418977b2f916969f139fa73a21fa",
                  "da217bf20a359e110570fd96d0ff25fd88d03ccccb4ce26255a1b6c50059297e"),
    "FMANDEL.SL": ("9d2df6c4443a25d27ba426eaf71be67bc7e40381c293387f3b41662a532bdd58",
                  "5d576381d4d71a9dec637767c269652a770dee35a7cd2f02380c656c3d4f17a6"),
    "SLTYPE.SL": ("42537907b60baaed3ac3a1c5a243060abf5d1bcb0222982b059b945baefaa9de",
                 "4be8d13f49fe32635eeef38b1a9036d030730ed8861e354bc46b7d7e96a12d20"),
    "STARS_X1.SL": ("25020c62e7e145041a1d1e48b6b0e9b024067c4fe5a55e977b6ddbfba02d5875",
                   "01374cb6d76851edfe5922b58ef7e3513ef3e558b298454a0d27eaaca0791a76"),
    "X1GRP.SL": ("dba6528ec3e92dff522c6d27d8855d733c630289cc0ca6df82dc179518a41c51",
                "913fa27f1f0d32f90e9b914c9574fbe44bbfa7629a78ab80c5ff2cc73b410ef6"),
    "CPMIOTST.SL": ("ecd7bf4d79ff02169e7b1c89a6714445f38973823a5ab90fb644dd73b44d6db5",
                   "48c2be4480b7de807ba5121c4bd4ee0655c8d1c0f63d2a7a1b88867bcef252de"),
    "SPRTEST.SL": ("afff25b09e37623e88bc61945139fe5396b187a8f745b395d019dfa88e0e6681",
                  "6f5cf104561314ff2d22caea8be6028cdd9b5b04151a4a755de8239d83ad2855"),
    "SPRTEST2.SL": ("1292ec49e3d5beb82ba4c31f09ecd316cb1151c7cf48f78ddd503a2bebd444be",
                   "06637f4fd1cc0d7e95388e446c17b9bbdda17194882a469aa42bcb7a6dbbe2a2"),
    "SPRTEST3.SL": ("648da9e83351613f201a975c65fce718acbbbd124abb6f3b8158382801805864",
                   "9b166b4d7b7f8cc591eac16bbec5c0de72a72c8fdf4677c1cbdb3fbf887be57f"),
    "UITEST.SL": ("840bea97fc100fc97f84d19a09fe96345fc8452a53d3ba9cb34f1e9d3b89c844",
                 "5de5f593e315e1c2255126d6c9d30426ec5ccf3858bc096763fcdb7e6cccacb5"),
    "STRINGS.SL": ("3dd0afd155bec663c0c4b08f6f97691328d7a70f8e36b9776f6f529b6822e105",
                  "4099e506efcd3efa19a089ccc4a8376a6e3d1ee15a88352d4523bfcac33cad44"),
    "SCREEN.SL": ("c9ed5adca892cfd7d5d6e2fd6b05786a2d0cc4cae3fe9eef208adc6f00bf5b64",
                 "65c8e94debd3ea5cc9b454c7058842bf3b1001f37c86c3cb8148effded2f270a"),
    "SOUND.SL": ("e4790c6c41e47a0158b48aa407abe11b4c7f6356f07e4ad988b0b4bcefd9194b",
                "5a351f7c8b76fdbb7225e279014c6f8ea6a76f496567f493328763acbe183c45"),
    "INPUT.SL": ("8d751c3aca0534e31c23786adba8e5d71a3358cdb149e04e5928001f682ca18e",
                "0d87f1e987d21759871b0197d0a1d3d7593a0f9e3e10818fd0120d221283e317"),
    "TILETEST.SL": ("77c2fb6db9018826916655743dba7b6b0f1221e325167d96492a49fa9e0363fb",
                   "013cd4b0acf264e6b181354aebfad39f9fdd2c95946b2b313673b28e4f8f344a"),
    "TILSPR.SL": ("ee1689d5cadbb0436ab12e4d6eaab0159f713eb533d694467c6476dc27a36ded",
                 "63be57d0ff25c9cafb0542ffd5db5f418f4b2fd09e5e44c4ea5f7f0ea0e87f40"),
    "CHIPTEST.SL": ("6ab6ce48acfdb973e16475a27cdefc8c18d50c8149a4333c1c7d991489dd7945",
                   "b27801e42b64e2a44a1f7fcb7c05a505f11c68368f6256ed9f9ffae6522a29a7"),
    "MAGICSMP.SL": ("a66536750f3a1263e7486ae7c16f8cf9be21db92d4ee8b4c6bb3960b9834c942",
                   "c8cefd8ce9d5ad9247ea4e4cd75d7cc7475a1ccc43c979839a4c18e86e44d700"),
    "MANDEL.SL": ("434ec380e1b22cae36deed9382d708ed6dbc50640955191204c3eadf408d43ab",
                 "d4d99246eafc541641f061d23d8bcb3cc837ff8bea68e1088795ef54eb314f72"),
    "FURUI.SL": ("a9347f6e56a63ada098ca103cf8aa231e180b41efc7a1c10b09eccbb84dfbec3",
                "acb674edcff6c29e2743739268fb80104f5d7aedc75b989646b00c02a9288c8d"),
    "SLCOPY.SL": ("ae3ad3aeb2ceb25ae6b8d26bb7bf6a05c263b77de39bf00367b20c677625a58b",
                 "c0e05e45b5857e2a41ea7f6298ad5a3fd1adc168df79e7f6771f45f7df79392d"),
}


def code_only(data):
    """The bytes outside comments, line ends as LF: // to the line's end and
    /* */ (SLANG), ; to the line's end between #ASM and #END; quoted text kept.
    A comment leaves its marks (//, /**/ without its lines, ;): a comment
    put inside a token still shows."""
    out = bytearray()
    in_block = in_asm = False
    for line in data.replace(b"\r\n", b"\n").split(b"\n"):
        head = line.strip().upper()
        if not in_block and head.startswith(b"#ASM"):
            in_asm = True
        elif in_asm and head.startswith(b"#END"):
            in_asm = False
            out += line + b"\n"
            continue
        i, n, quote = 0, len(line), None
        while i < n:
            c = line[i:i + 1]
            if in_block:
                if line[i:i + 2] == b"*/":
                    in_block = False
                    out += b"*/"
                    i += 2
                else:
                    i += 1
                continue
            if quote:
                out += c
                if c == quote:
                    quote = None
                i += 1
                continue
            if c in (b'"', b"'"):
                quote = c
                out += c
                i += 1
                continue
            if in_asm and c == b";":
                out += b";"
                break
            if not in_asm and line[i:i + 2] == b"//":
                out += b"//"
                break
            if not in_asm and line[i:i + 2] == b"/*":
                in_block = True
                out += b"/*"
                i += 2
                continue
            out += c
            i += 1
        if not in_block:
            out += b"\n"
    return bytes(out)


# Code changed from the originals (code_only's lines, comments as their
# markers): name -> pairs (the lines now, the original's lines), each run of
# lines now found once and put back as the original's (none: lines added).
CHANGED = {
    "STARS_X1.SL": [
        # a blank PCG pattern
        (["", "//", "//", "//", "//", "//", "ARRAY BYTE BLANK[23];"], []),
        # the blank defined; row 0 without the PCG attribute
        (["    //", "    PCGDEF(' ',BLANK);", "    //", "    TATR_FILL(0,1,80,24,$27);"],
         ["    //", "    TATR_FILL(0,0,80,24,$27);"]),
        # the count's old digits cleared (10 to 9 is not "90")
        (['        PRINT(%(CNT),"  ");'], ["        PRINT(%(CNT));"]),
        # the stars bounce at row 1 and start on rows 2 to 21: never on row 0
        (["            IF (HIGH STARS[IDX+1] <= 1) || (HIGH STARS[IDX+1] >= 23) THEN {"],
         ["            IF (HIGH STARS[IDX+1] <= 0) || (HIGH STARS[IDX+1] >= 23) THEN {"]),
        (["        STARS[IDX+1]   = (2+RND(20)) << 8;"], ["        STARS[IDX+1]   = (1+RND(21)) << 8;"]),
    ],
    "TILETEST.SL": [(["//", "//", "//", "//", "ARRAY BYTE BLANK[23];", ""], []),
                    (["\t//", "\tPCGDEF($20, BLANK);"], [])],
    "TILSPR.SL": [(["", "//", "//", "//", "//", "ARRAY BYTE BLANK[23];"], []),
                  (["\t//", "\tPCGDEF($20, BLANK);"], [])],
}


def as_original(name, code):
    """code_only's bytes with CHANGED's pairs for NAME put back (each run of
    lines now must be there once)."""
    lines = code.split(b"\n")
    for now, original in CHANGED.get(name, []):
        now = [line.encode("latin-1") for line in now]
        hits = [i for i in range(len(lines) - len(now) + 1) if lines[i:i + len(now)] == now]
        if len(hits) != 1:
            raise AssertionError(f"{name}: {now!r} found {len(hits)} times")
        lines[hits[0]:hits[0] + len(now)] = [line.encode("latin-1") for line in original]
    return b"\n".join(lines)


class X1Samples(unittest.TestCase):

    def test_the_set(self):
        names = {p.name for p in SAMPLES.iterdir() if p.suffix.upper() == ".SL"}   #
        self.assertEqual(names, set(ORIGINALS) | {"LINE.SL", "MUSIC.SL"})
        for name in names:
            self.assertRegex(name, r"^[A-Z0-9_]{1,8}\.SL$")

    def test_one_byte_characters_and_crlf(self):
        for path in sorted(p for p in SAMPLES.iterdir() if p.suffix.upper() == ".SL"):
            data = path.read_bytes()
            with self.subTest(path.name):
                bad = [i for i, b in enumerate(data) if not (32 <= b < 127 or b in (9, 10, 13))]
                self.assertEqual(bad, [], f"not ASCII at {bad[:5]}")
                self.assertTrue(data.endswith(b"\r\n"))
                self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
                self.assertEqual(data.count(b"\r"), data.count(b"\r\n"))
                long = [n for n, line in enumerate(data.split(b"\r\n"), 1) if len(line) > 255]
                self.assertEqual(long, [], "longer than the compiler's 255 bytes")
                self.assertLess(len(data), 65536, "more than the X1 editor's text")

    def test_the_code_is_the_originals(self):
        for name, (_, code) in ORIGINALS.items():
            with self.subTest(name):
                self.assertEqual(hashlib.sha256(as_original(name, code_only((SAMPLES / name).read_bytes()))).hexdigest(),
                                 code)

    def test_the_readme_names_the_originals(self):
        readme = (SAMPLES / "README.md").read_text(encoding="utf-8")
        for name, (whole, _) in ORIGINALS.items():
            self.assertRegex(readme, rf"\| {re.escape(name)} \|[^\n]*\| {whole} \|")

    def test_code_only_sees_code_not_comments(self):
        base = b"MAIN() // a\r\nBEGIN /* b\r\n c */ PRINT(\"//\", \'/\');\r\n#ASM\r\n LD A,\';\' ; d\r\n#END\r\nEND;\r\n"
        self.assertEqual(code_only(base), code_only(base.replace(b"a", b"x").replace(b" c ", b" y ").replace(b"; d", b"; z")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"MAIN", b"MAIM")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"\"//\"", b"\"/\"")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"\';\'", b"\':\'")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"BEGIN", b"BE/**/GIN")))   #
        self.assertEqual(code_only(base), code_only(base.replace(b" c */", b" c\r\n more */")))

    def test_musics_files(self):
        # MUSIC.SL's files: the song, the effects and the licence as the Next's
        # samples have them; the player, the SLANG compiler project's X1 one
        # (f2ff84b) built by RASM 3.3.2 for 8000H (README.md): its ten JPs
        # into itself, as MUSIC.SL's MACHINE lines call them
        names = {p.name for p in SAMPLES.iterdir() if p.suffix.upper() != ".SL"}
        self.assertEqual(names, {"README.md", "PSGAKM.BIN", "BGM.AKM", "SE.AKX", "ARKOS.TXT"})
        for name in ("BGM.AKM", "SE.AKX", "ARKOS.TXT"):
            self.assertEqual((SAMPLES / name).read_bytes(), (ROOT / "samples" / name).read_bytes(), name)
        player = (SAMPLES / "PSGAKM.BIN").read_bytes()
        self.assertEqual(hashlib.sha256(player).hexdigest(),
                         "972e37f5bb7c24c28c7021fbe5648001a6eec3606948f7cc6d4c135231ecb6c8")
        for k in range(10):
            target = player[3 * k + 1] | player[3 * k + 2] << 8
            self.assertEqual(player[3 * k], 0xC3)
            self.assertTrue(0x8000 <= target < 0x8000 + len(player), hex(target))
        music = (SAMPLES / "MUSIC.SL").read_bytes()
        for entry in (0, 3, 0x0C, 0x0F, 0x12, 0x15, 0x18):                # MACHINE lines
            self.assertIn(b"):$%04X;" % (0x8000 + entry), music)
        # each frame the mixer's joystick bits cleared; each file its own number
        # (after FREAD, LSX would look for a file opened again with one in the root)
        self.assertIn(b"    ARKOS_PSG_PROC();", music)
        self.assertIn(b"    PORT[$1C00] = 7;", music)
        self.assertIn(b"    PORT[$1B00] = PORT[$1B00] & $3F;", music)
        for number, name in enumerate((b"PSGAKM.BIN", b"BGM.AKM", b"SE.AKX")):
            self.assertIn(b'LOAD(%d, "%s",' % (number, name), music)
        for entry in (0x09, 0x1B):                                       # with interrupts off
            self.assertIn(b" DI\r\n CALL $%04X\r\n EI\r\n" % (0x8000 + entry), music)
        self.assertIn(b"PLAYER = %d, SONG = %d, EFFECTS = %d;" % (
            len(player), len((SAMPLES / "BGM.AKM").read_bytes()), len((SAMPLES / "SE.AKX").read_bytes())), music)
        self.assertIn("2,301", (SAMPLES / "README.md").read_text(encoding="utf-8"))

    def test_git_keeps_the_bytes(self):
        for name in ("INPUT.SL", "LINE.SL", "MUSIC.SL", "ARKOS.TXT"):
            out = subprocess.run(["git", "check-attr", "text", f"samples-x1/{name}"], cwd=ROOT,
                                 capture_output=True, text=True)
            if out.returncode:
                self.skipTest("not a Git checkout")
            self.assertTrue(out.stdout.strip().endswith("text: unset"), out.stdout)


class X1SampleInTheIDE(unittest.TestCase):
    """One sample (INPUT.SL, quick) through the IDE in the model: ESC C."""

    def test_input_compiles(self):
        from x1.harness_x1 import setup
        from x1.test_x1_compiler import X1Compiler
        setup()

        class One(X1Compiler):
            def runTest(self):
                self.assertEqual(self.compile((SAMPLES / "INPUT.SL").read_bytes(), name="INPUT.SL"),
                                 "Compiled. No errors.")

        result = unittest.TestResult()
        One().run(result)
        self.assertEqual(result.failures + result.errors, [])


if __name__ == "__main__":
    unittest.main()
