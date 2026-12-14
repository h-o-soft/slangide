"""samples/NEXTDAW.SL: the glue that calls the NextDAW Pro replayer (AY
songs only), and the sample around it.

NextDAW Pro is sold by its author and none of its files are used here. A
stand-in replayer, assembled below, takes the replayer's place in page 40:
the same jump table at 6000H, and each call writes down what it was given
(entry, A, BC, DE, HL, SP, the interrupt state, MMU0-7, the 11 bytes of
the first call's parameters or the 2 bytes of a song's or the sound
effects' page table) into its own page from 7000H. Entries 8-10 are the
sound effects' (set, play, the frame's update). Then it does what a replayer may do: it changes IX,
IY and MMU0-2, and leaves its own page at MMU3. The glue must put all of
that back.

The glue the tests run is the sample's own text, from its "NextDAW Pro
glue" line to the end of its #ASM."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import ROOT, build, setup
from test_compiler import CompilerMachine
from test_pcm import PcmMachine, sound

SAMPLE = ROOT / "samples/NEXTDAW.SL"
RP, WP, SONG, FX = 40, 41, 42, 38     # the sample's pages
LOG = 0x1000                          # the stand-in's log: 7000H in its page
RECORD = 32
ROM, ULA, MMU3 = 0xFF, 10, 11         # MMU0-1, MMU2 and MMU3 while a program runs

STANDIN = """
LOGN    EQU 07000H              ; calls so far
SAVEA   EQU 07002H
SAVEHL  EQU 07004H
SAVEDE  EQU 07006H
SAVESP  EQU 07008H
SAVEBC  EQU 0700AH
LOG     EQU 07010H              ; 32 bytes a call, the first 120 calls
 ORG 06000H
{table}{entries}
LOGIT:                          ; A = the entry
 LD (SAVEHL),HL
 LD (SAVEDE),DE
 LD (SAVESP),SP
 LD C,A
 LD A,I
 LD A,0
 JP PO,IOFF
 INC A
IOFF:
 LD B,A
 LD HL,(LOGN)
 PUSH HL
 LD DE,120
 OR A
 SBC HL,DE
 POP HL
 JR NC,COUNT
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD DE,LOG
 ADD HL,DE
 PUSH HL
 POP IX
 LD DE,(SAVEBC)                 ; +28 BC
 LD (IX+28),E
 LD (IX+29),D
 LD (HL),C                      ; +0 entry
 INC HL
 LD A,(SAVEA)                   ; +1 A
 LD (HL),A
 INC HL
 LD DE,(SAVEDE)                 ; +2 DE
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD DE,(SAVEHL)                 ; +4 HL
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD DE,(SAVESP)                 ; +6 SP
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD (HL),B                      ; +8 interrupts on
 INC HL
 LD E,050H                      ; +9 MMU0-7
MMU:
 PUSH BC
 LD BC,0243BH
 OUT (C),E
 INC B
 IN A,(C)
 POP BC
 LD (HL),A
 INC HL
 INC E
 LD A,E
 CP 058H
 JR NZ,MMU
 LD A,C                         ; +17: what HL (entries 7, 8) or DE (entry 0) points at
 CP 8
 JR NZ,NOT8
 EX DE,HL
 LD HL,(SAVEHL)
 LD BC,2
 LDIR
 JR COUNT
NOT8:
 CP 7
 JR NZ,NOT7
 EX DE,HL
 LD HL,(SAVEHL)
 LD BC,11
 LDIR
 JR COUNT
NOT7:
 OR A
 JR NZ,COUNT
 EX DE,HL
 LD HL,(SAVEDE)
 LD BC,2
 LDIR
COUNT:
 LD HL,(LOGN)
 INC HL
 LD (LOGN),HL
 LD IX,01234H                   ; what a replayer may do
 LD IY,05678H
 LD BC,0243BH
 LD A,050H
 OUT (C),A
 INC B
 LD A,30
 OUT (C),A
 DEC B
 LD A,051H
 OUT (C),A
 INC B
 LD A,31
 OUT (C),A
 DEC B
 LD A,052H
 OUT (C),A
 INC B
 LD A,32
 OUT (C),A
 RET
 END
"""


def setUpModule():
    setup()


def standin():
    table = "".join(f" JP E{n}\n" for n in range(11))
    entries = "".join(f"E{n}:\n LD (SAVEA),A\n LD (SAVEBC),BC\n LD A,{n}\n JP LOGIT\n" for n in range(11))
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        (path / "S.ASM").write_text(STANDIN.format(table=table, entries=entries))
        subprocess.run([build.find_assembler(None), "-i", "S.ASM", "-bin", "S.BIN", "-f"],
                       cwd=work, check=True, capture_output=True)
        return (path / "S.BIN").read_bytes()


def glue():
    text = SAMPLE.read_text(encoding="ascii")
    start = text.index("// ---- NextDAW Pro glue ----")
    end = text.index("// ---- end of the glue ----")
    return text[start:end]


IFF = """#ASM
 LD A,I
 LD HL,0
 JP PO,{label}
 INC HL
{label}:
 LD (_V_{var}),HL
#END
"""
MMUS = '  PRINT(ZXN_READ_REG($50), " ", ZXN_READ_REG($51), " ", ZXN_READ_REG($52), " ", ZXN_READ_REG($53), " ");\n'


class Calls:
    """The stand-in's log in page `page`: [{entry, a, bc, de, hl, sp, iff, mmu, data}]."""

    def calls(self, page=RP):
        count = self.m.nx_phys(page, LOG) | self.m.nx_phys(page, LOG + 1) << 8
        out = []
        for n in range(min(count, 120)):
            r = bytes(self.phys_bytes(page, LOG + 0x10 + n * RECORD, RECORD))
            out.append({"entry": r[0], "a": r[1], "bc": r[28] | r[29] << 8, "de": r[2] | r[3] << 8, "hl": r[4] | r[5] << 8,
                        "sp": r[6] | r[7] << 8, "iff": r[8], "mmu": list(r[9:17]), "data": r[17:28]})
        return count, out

    def put_standin(self, page=RP):
        code = standin()

        def on_launch(map_):
            for i in range(8192):
                self.m.nx_phys_poke(page, i, code[i] if i < len(code) else 0)
        return on_launch


class GlueMachine(Calls, CompilerMachine):
    def run_glue(self, body, head="", prints=""):
        source = glue() + "VAR A, B, I1, I2, LOC;\n" + head + "MAIN()\nBEGIN\n" + body + \
            f"  PRINT({prints or '0'}, /);\nEND;\n"
        run = self.compile_run(source, on_launch=self.put_standin())
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END", run.screen)
        return run


class Glue(GlueMachine):
    def test_each_function_calls_its_entry(self):
        body = ("  NDP_INIT(40, 41);\n  NDP_PLAY(42);\n  NDP_UPDATE();\n  NDP_STOP();\n  NDP_UPDATE();\n"
                "  NDP_RESUME();\n  NDP_CUT();\n" + MMUS)
        run = self.run_glue(body)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 0, 2, 1, 3, 1, 2, 4])
        init, song = calls[0], calls[1]
        self.assertEqual(list(init["data"]), [3, 0, 2, 41, 7, 0, 0, 0, 0, 0, 0])
        self.assertEqual(list(song["data"][:2]), [42, 0])
        self.assertEqual(song["a"], 0)                       # the song as it was made (not mono)
        self.assertGreaterEqual(init["hl"], 0x8000)          # parameters, page table and stack
        self.assertGreaterEqual(song["de"], 0x8000)          #  are out of MMU0-3
        for c in calls:
            self.assertGreaterEqual(c["sp"], 0x8000)
            self.assertEqual(c["iff"], 0, "interrupts on in the replayer")
            self.assertEqual(c["mmu"][:4], [ROM, ROM, ULA, RP])   # its page at MMU3, the rest as they were
        # afterwards MMU0-3 are as before (the stand-in left 30, 31, 32, 40)
        self.assertEqual(run.text.split()[:4], [str(ROM), str(ROM), str(ULA), str(MMU3)])

    def test_the_program_goes_on_as_before(self):
        # interrupts on before: on after; off before: off after. IX and IY
        # (the stand-in changes both; SLANG keeps a function's frame in IY)
        # come back: a local keeps its value across the calls.
        head = "F()\nVAR L;\nBEGIN\n  L = 4321;\n  NDP_INIT(40, 41);\n  NDP_PLAY(42);\n  RETURN(L);\nEND;\n"
        body = ("  LOC = F();\n" + IFF.format(label="ON1", var="I1") +
                "#ASM\n DI\n#END\n  NDP_UPDATE();\n" + IFF.format(label="ON2", var="I2") +
                "#ASM\n EI\n#END\n")
        run = self.run_glue(body, head, 'LOC, " ", I1, " ", I2')
        self.assertEqual(run.text.split(), ["4321", "1", "0"])
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 0, 2, 1])

    def test_ld_a_i_read_again(self):
        # NMOS Z80: an LD A,I that takes an interrupt reads P/V 0 with
        # interrupts on. The glue reads again when it sees 0, so one misread
        # does not leave interrupts off; with them off, the second 0 is right.
        # The control: a glue that reads once leaves them off.
        once = glue().replace(" JP PE,NDP_ION\n LD A,I", "", 1)
        self.assertNotEqual(once, glue())
        for text, ei, misreads, want in ((glue(), "EI", 0, "1"), (glue(), "EI", 1, "1"),
                                         (glue(), "DI", 1, "0"), (once, "EI", 1, "0")):
            with self.subTest(once=text is once, ints=ei, misreads=misreads):
                self.power_on()
                put = self.put_standin()

                def launch(map_, k=misreads):
                    put(map_)
                    self.m.nx_lai_misread(k)      # (the glue's LD A,I is the program's first)
                body = f"#ASM\n {ei}\n#END\n  NDP_INIT(40, 41);\n" + IFF.format(label="ON1", var="I1") + \
                    "#ASM\n EI\n#END\n"
                source = text + "VAR I1;\nMAIN()\nBEGIN\n" + body + "  PRINT(I1, /);\nEND;\n"
                run = self.compile_run(source, on_launch=launch)
                self.assertTrue(run.compiled)
                self.assertEqual(run.text.split(), [want])

    def test_no_update_after_a_cut(self):
        # after NDP_CUT the replayer's update would sound its last notes
        # again: NDP_UPDATE calls nothing until NDP_RESUME or NDP_PLAY. NDP_STOP
        # (the notes fade) goes on updating
        body = ("  NDP_INIT(40, 41);\n  NDP_PLAY(42);\n  NDP_CUT();\n  NDP_UPDATE();\n  NDP_UPDATE();\n"
                "  NDP_RESUME();\n  NDP_UPDATE();\n  NDP_CUT();\n  NDP_UPDATE();\n  NDP_PLAY(42);\n  NDP_UPDATE();\n"
                "  NDP_STOP();\n  NDP_UPDATE();\n")
        self.run_glue(body)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 0, 2, 4, 2, 1, 4, 0, 2, 1, 3, 1])

    def test_mmu2_comes_back_as_it_was(self):
        body = "  ZXN_SET_BANK_8K(2, 30);\n  NDP_INIT(40, 41);\n  NDP_PLAY(42);\n  A = ZXN_READ_REG($52);\n" \
               "  ZXN_SET_BANK_8K(2, 10);\n"
        run = self.run_glue(body, prints="A")
        self.assertEqual(run.text.split(), ["30"])
        count, calls = self.calls()
        self.assertEqual([c["mmu"][2] for c in calls], [30, 30, 30])

    def test_nothing_before_init_or_a_song(self):
        # before NDP_INIT: nothing called, MMU3 never changed; after it and
        # before NDP_PLAY: only the initialisation (the replayer must not be
        # stopped before it has a song)
        body = ("  NDP_PLAY(42);\n  NDP_STOP();\n  NDP_CUT();\n  NDP_RESUME();\n  NDP_UPDATE();\n"
                "  A = ZXN_READ_REG($53);\n  NDP_INIT(40, 41);\n"
                "  NDP_STOP();\n  NDP_CUT();\n  NDP_RESUME();\n  NDP_UPDATE();\n")
        run = self.run_glue(body, prints="A")
        self.assertEqual(run.text.split(), [str(MMU3)])
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7])

    def test_a_glue_that_does_not_put_back_is_caught(self):
        # control: without the restore loop MMU0-3 stay as the stand-in left
        # them; without the EI, the interrupts stay off
        text = glue()
        self.assertIn(" JP PO,NDP_OFF\n EI\n", text)
        broken = text.replace(" LD HL,NDP_MMU\n LD BC,0243BH\n LD D,050H\nNDP_BACK:", " JR NDP_SKIP\nNDP_BACK:", 1)
        broken = broken.replace(" JR NZ,NDP_BACK\n", " JR NZ,NDP_BACK\nNDP_SKIP:\n", 1)
        broken = broken.replace(" JP PO,NDP_OFF\n EI\n", " JP PO,NDP_OFF\n", 1)
        self.assertNotEqual(broken, text)
        body = "  NDP_INIT(40, 41);\n  NDP_PLAY(42);\n" + IFF.format(label="ON1", var="I1") + \
            "  A = ZXN_READ_REG($50); B = ZXN_READ_REG($53);\n" \
            "  ZXN_WRITE_REG($50, 255); ZXN_WRITE_REG($51, 255); ZXN_WRITE_REG($52, 10); ZXN_WRITE_REG($53, 11);\n" \
            "#ASM\n EI\n#END\n"
        source = broken + "VAR A, B, I1;\nMAIN()\nBEGIN\n" + body + '  PRINT(A, " ", B, " ", I1, /);\nEND;\n'
        run = self.compile_run(source, on_launch=self.put_standin())
        self.assertTrue(run.compiled)
        self.assertEqual(run.text.split(), ["30", str(RP), "0"])


class Effects(GlueMachine):
    def test_each_function_calls_its_entry(self):
        # the set (C = 0: the first set; HL: its page table), the effect
        # (HL = its number: H = the set, L = the effect) and, once the set
        # is given, the frame's update of the effects before the song's
        body = ("  NDP_INIT(40, 41);\n  NDP_SFXBANK(38);\n  NDP_PLAY(42);\n  NDP_SFX(2);\n  NDP_UPDATE();\n"
                + MMUS)
        run = self.run_glue(body)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 8, 0, 2, 9, 10, 1])
        fx, play = calls[1], calls[4]
        self.assertEqual(fx["bc"] & 255, 0)
        self.assertEqual(list(fx["data"][:2]), [38, 0])
        self.assertGreaterEqual(fx["hl"], 0x8000)            # the page table is out of MMU0-3
        self.assertEqual(play["hl"], 2)
        for c in calls:
            self.assertGreaterEqual(c["sp"], 0x8000)
            self.assertEqual(c["iff"], 0, "interrupts on in the replayer")
            self.assertEqual(c["mmu"][:4], [ROM, ROM, ULA, RP])
        self.assertEqual(run.text.split()[:4], [str(ROM), str(ROM), str(ULA), str(MMU3)])

    def test_a_glue_that_leaves_c_is_caught(self):
        # control: without LD C,A the set's C is the low byte of 243BH (the
        # NextReg port), which would be the set 3BH
        text = glue()
        broken = text.replace(" XOR A\n LD C,A\n", " XOR A\n", 1)
        self.assertNotEqual(broken, text)
        source = broken + "MAIN()\nBEGIN\n  NDP_INIT(40, 41);\n  NDP_SFXBANK(38);\nEND;\n"
        run = self.compile_run(source, on_launch=self.put_standin())
        self.assertTrue(run.compiled)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 8])
        self.assertEqual(calls[1]["bc"] & 255, 0x3B)

    def test_nothing_before_init_or_the_set(self):
        # before NDP_INIT, NDP_SFXBANK calls nothing; before the set,
        # NDP_SFX calls nothing and NDP_UPDATE only the song's update
        body = ("  NDP_SFXBANK(38);\n  NDP_SFX(1);\n  A = ZXN_READ_REG($53);\n  NDP_INIT(40, 41);\n"
                "  NDP_SFX(1);\n  NDP_PLAY(42);\n  NDP_SFX(1);\n  NDP_UPDATE();\n")
        run = self.run_glue(body, prints="A")
        self.assertEqual(run.text.split(), [str(MMU3)])
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 0, 2, 1])

    def test_cut_and_stop(self):
        # after NDP_CUT, NDP_UPDATE calls neither update (the effects are
        # silent too); NDP_SFX still starts one. NDP_STOP (the notes fade)
        # goes on with both
        body = ("  NDP_INIT(40, 41);\n  NDP_SFXBANK(38);\n  NDP_PLAY(42);\n  NDP_CUT();\n  NDP_SFX(1);\n"
                "  NDP_UPDATE();\n  NDP_RESUME();\n  NDP_STOP();\n  NDP_UPDATE();\n")
        self.run_glue(body)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 8, 0, 2, 4, 9, 2, 3, 10, 1])

    def test_init_again_needs_the_set_again(self):
        # the replayer's initialisation stops the effects: after NDP_INIT the
        # set is given again, and until then NDP_SFX calls nothing and
        # NDP_UPDATE only the song's update
        body = ("  NDP_INIT(40, 41);\n  NDP_SFXBANK(38);\n  NDP_PLAY(42);\n  NDP_SFX(1);\n  NDP_UPDATE();\n"
                "  NDP_INIT(40, 41);\n  NDP_PLAY(42);\n  NDP_SFX(2);\n  NDP_UPDATE();\n"
                "  NDP_SFXBANK(38);\n  NDP_SFX(0);\n  NDP_UPDATE();\n")
        self.run_glue(body)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls],
                         [7, 8, 0, 2, 9, 10, 1, 7, 0, 2, 1, 8, 9, 10, 1])
        self.assertEqual(calls[12]["hl"], 0)


class WithPcm(Calls, PcmMachine):
    def test_pcm_plays_on(self):
        # PCM_PLAY and the song together: NDP_UPDATE() and PCM_UPDATE() once a
        # frame each; the DAC gets the sound whole, as without the song
        snd = sound(3000)
        body = ("  NDP_INIT(40, 41);\n  NDP_PLAY(42);\n  PCM_PLAY(30, 3000, 11025);\n"
                "  N = 0; WHILE PCM_UPDATE() BEGIN ZXN_VSYNC(); NDP_UPDATE(); N = N + 1; END;\n")
        source = glue() + "VAR N;\nMAIN()\nBEGIN\n" + body + "  PRINT(N, /);\nEND;\n"
        standin_at = self.put_standin()
        run = self.run_ok(source, self.put((30, snd), then=standin_at))
        self.assert_sounds([snd])
        count, calls = self.calls()
        self.assertEqual(count, 3 + int(run.text.split()[0]))
        self.assertEqual({c["entry"] for c in calls[3:]}, {1})


class SampleMachine(Calls, PcmMachine):
    def files(self, replayer=None, work=b"W" * 6000, song=bytes(range(256)) * 78, sfx=False):
        """NDPLAY.BIN (the stand-in unless given), NDPWORK.BIN, SONG.ND2 and
        SFX.NFX (left out unless given); False leaves one out."""
        for name, data in (("NDPLAY.BIN", standin() if replayer is None else replayer),
                           ("NDPWORK.BIN", work), ("SONG.ND2", song), ("SFX.NFX", sfx)):
            if data is not False:
                (self.root / name).write_bytes(data)

    # KEY_CODE: '1' the first time (it marks the screen's last attribute,
    # 5AFFH, which the sample's CLS set to 47H), SPACE after
    ONE_THEN_SPACE = bytes([0x21, 0xFF, 0x5A,      # LD HL,5AFFH
                            0x7E,                  # LD A,(HL)
                            0x36, 0xAA,            # LD (HL),0AAH
                            0xFE, 0xAA,            # CP 0AAH
                            0x21, 0x20, 0x02,      # LD HL,0220H
                            0x28, 0x02,            # JR Z,+2
                            0x2E, 0x31,            # LD L,'1'
                            0x7D, 0xC9])           # LD A,L; RET

    def start(self, on_launch=None, key_code=b"\x21\x20\x02\x7D\xC9"):  # LD HL,0220H; LD A,L; RET
        """The sample, SPACE held from its start: it plays one frame and ends
        (or ends at its message). INKEY reads the key through the ROM, whose
        three routines are stood in for here (as in test_runtime)."""
        for address, code in ((0x028E, b"\xAF\xC9"),                             # XOR A; RET (a key)
                              (0x031E, b"\x3E\x20\x37\xC9"),                     # LD A,' '; SCF; RET
                              (0x0333, key_code)):
            for i, b in enumerate(code):
                self.m.nx_rom_poke(address + i, b)

        def launch(map_):
            for i in range(8192):            # page 37 (below the sample's): a pattern
                self.m.nx_phys_poke(37, i, 0x5A)
            if on_launch:
                on_launch(map_)
        run = self.compile_run(SAMPLE.read_text(encoding="ascii"), on_launch=launch)
        self.assertTrue(run.compiled, "\n".join(run.screen.splitlines()[:12]))
        self.assertIn("Last run: END", run.screen)
        self.assertEqual(set(self.phys_bytes(37, 0, 8192)), {0x5A})
        return run


class Sample(SampleMachine):
    def test_plays_from_its_files(self):
        # 8K is no size of the replayer's files: a short stand-in, a 6000-byte
        # work page and a 19,968-byte song (3 pages) are read and played
        song = bytes(range(256)) * 78
        self.files(song=song)
        run = self.start()
        self.assertIn("MUSIC MADE WITH NEXTDAW PRO", run.text)
        self.assertIn("SFX.NFX: NOT FOUND (NO SOUND EFFECTS)", run.text.split("\r"))   # none is all right
        self.assertNotIn("SOUND EFFECT ", run.text)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 0, 2, 1, 4])   # init, song, play, a frame, cut
        self.assertEqual(calls[0]["data"][3], WP)
        self.assertEqual(list(calls[1]["data"][:2]), [SONG, 0])
        self.assertEqual(bytes(self.phys_bytes(WP, 0, 6000)), b"W" * 6000)
        got = b"".join(bytes(self.phys_bytes(SONG + p, 0, 8192)) for p in range(3))
        self.assertEqual(got[:len(song)], song)

    def test_plays_with_sound_effects(self):
        # SFX.NFX (9,000 bytes: 2 pages) into pages 38-39, set after the
        # initialisation; key 1 starts effect 1, then SPACE ends
        sfx = bytes((i * 13) & 255 for i in range(9000))
        self.files(sfx=sfx)
        run = self.start(key_code=self.ONE_THEN_SPACE)
        self.assertIn("0-9: SOUND EFFECT (NEEDS AY3)", run.text.split("\r"))
        self.assertNotIn("NO SOUND EFFECTS", run.text)
        count, calls = self.calls()
        # init, set, song, play; a frame (effects, song), key 1; a frame; cut
        self.assertEqual([c["entry"] for c in calls], [7, 8, 0, 2, 10, 1, 9, 10, 1, 4])
        self.assertEqual(list(calls[1]["data"][:2]), [FX, 0])
        self.assertEqual(calls[6]["hl"], 1)
        got = b"".join(bytes(self.phys_bytes(FX + p, 0, 8192)) for p in range(2))
        self.assertEqual(got[:len(sfx)], sfx)

    def test_largest_files(self):
        # the replayer and its work page 8,192 bytes each, the song 14 pages,
        # the sound effects 2 pages
        song = bytes((i * 7 + (i >> 13)) & 255 for i in range(14 * 8192))
        sfx = bytes((i * 5 + (i >> 13)) & 255 for i in range(2 * 8192))
        replayer = standin().ljust(8192, b"\0")
        self.files(replayer=replayer, work=b"W" * 8192, song=song, sfx=sfx)
        run = self.start()
        self.assertIn("MUSIC MADE WITH NEXTDAW PRO", run.text)
        count, calls = self.calls()
        self.assertEqual([c["entry"] for c in calls], [7, 8, 0, 2, 10, 1, 4])
        got = b"".join(bytes(self.phys_bytes(SONG + p, 0, 8192)) for p in range(14))
        self.assertEqual(got, song)
        got = b"".join(bytes(self.phys_bytes(FX + p, 0, 8192)) for p in range(2))
        self.assertEqual(got, sfx)

    def test_messages_and_nothing_called(self):
        # each file wrong in turn: its message, and the replayer is not called
        cases = [
            ({"replayer": False}, "NDPLAY.BIN: NOT FOUND", "PUT THE REPLAYER FOR 6000H THERE"),
            ({"replayer": b""}, "NDPLAY.BIN: EMPTY", None),
            ({"replayer": standin().ljust(8193, b"\0")}, "NDPLAY.BIN: TOO LONG", None),
            ({"work": False}, "NDPWORK.BIN: NOT FOUND", "PUT ITS WORK PAGE FOR 6000H THERE"),
            ({"work": b"W" * 8193}, "NDPWORK.BIN: TOO LONG", None),
            ({"song": False}, "SONG.ND2: NOT FOUND", "PUT A SONG EXPORTED FROM NEXTDAW PRO THERE"),
            ({"song": b""}, "SONG.ND2: EMPTY", None),
            ({"song": b"S" * (14 * 8192 + 1)}, "SONG.ND2: TOO LONG", None),
            ({"sfx": b""}, "SFX.NFX: EMPTY", None),
            ({"sfx": b"X" * (2 * 8192 + 1)}, "SFX.NFX: TOO LONG", None),
        ]
        for kw, message, hint in cases:
            with self.subTest(message=message):
                self.tearDown()
                self.setUp()
                self.files(**kw)
                run = self.start()
                lines = run.text.split("\r")
                self.assertIn(message, lines)
                if hint:
                    self.assertIn(hint, lines)
                self.assertNotIn("MUSIC MADE WITH NEXTDAW PRO", run.text)
                count, calls = self.calls()
                self.assertEqual(count, 0)

    def test_a_read_fails_in_the_sound_effects(self):
        # the stand-in (1 read), the work page (12), the song (39 reads of
        # 512 bytes: 19,968 bytes), then the effects' second read fails
        self.files(sfx=b"E" * 3000)

        def arm(map_):
            self.m.nx_fail_hook(0x9D, 1 + 12 + 39 + 2, 0)
        run = self.start(arm)
        self.assertIn("SFX.NFX: READ ERROR", run.text.split("\r"))
        count, calls = self.calls()
        self.assertEqual(count, 0)

    def test_a_read_fails_in_the_song(self):
        # the stand-in (1 read), the work page (12 reads of 512 bytes), then
        # the song's third read fails
        self.files()

        def arm(map_):
            self.m.nx_fail_hook(0x9D, 1 + 12 + 3, 0)
        run = self.start(arm)
        self.assertIn("SONG.ND2: READ ERROR", run.text.split("\r"))
        count, calls = self.calls()
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
