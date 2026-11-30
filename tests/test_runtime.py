"""Runtime changes taken from slang's main ea11082 (#286): GETC (the ROM's
key decoding) sees CAPS LOCK off whatever IY points at; FREAD and FWRITE
return the number of bytes."""
import unittest

from harness import setup
from test_compiler import CompilerMachine


def setUpModule():
    setup()


class Getc(CompilerMachine):
    def test_rom_key_code_sees_caps_lock_off(self):
        # The model's ROM is HALTs: stand-ins for the three routines GETC
        # calls. KEY_SCAN: a key (Z); KEY_TEST: a letter (CF); KEY_CODE
        # returns the byte it reads as CAPS LOCK, BIT 3,(IY+30H) in the ROM.
        for address, code in ((0x028E, b"\xAF\xC9"),                   # XOR A; RET
                              (0x031E, b"\x3E\x61\x37\xC9"),           # LD A,'a'; SCF; RET
                              (0x0333, b"\xFD\x7E\x30\xC9")):          # LD A,(IY+30H); RET
            for i, b in enumerate(code):
                self.m.nx_rom_poke(address + i, b)
        # (IY+30H) of MAIN set to 5AH: GETC must not pass it to KEY_CODE
        run = self.compile_run("""VAR P, K;
MAIN()
BEGIN
#ASM
 PUSH IY
 POP HL
 LD (_V_P),HL
#END
  MEM[P + $30] = $5A;
  K = GETC();
  PRINT(K, " ", MEM[P + $30], /);
END;
""")
        self.assertEqual(run.text, "0 90\r")

    def test_rom_key_code_runs_with_interrupts_off(self):
        # SLANG-compiler da649ac: GETC turns interrupts off while IY points
        # into the runtime (the ROM's IM 1 code writes (IY+1)), and gives back
        # IY and the interrupt state it found. KEY_CODE's stand-in returns 1
        # if interrupts are on (LD A,I: P/V = IFF2), else 0.
        for address, code in ((0x028E, b"\xAF\xC9"),                   # XOR A; RET
                              (0x031E, b"\x3E\x61\x37\xC9"),           # LD A,'a'; SCF; RET
                              (0x0333, b"\xED\x57\x3E\x00\xE0\x3C\xC9")):  # LD A,I; LD A,0; RET PO; INC A; RET
            for i, b in enumerate(code):
                self.m.nx_rom_poke(address + i, b)
        run = self.compile_run("""VAR P, Q, K1, E1, K2, E2;
MAIN()
BEGIN
#ASM
 PUSH IY
 POP HL
 LD (_V_P),HL
#END
  K1 = GETC();
#ASM
 PUSH IY
 POP HL
 LD (_V_Q),HL
 LD A,I
 LD HL,0
 JP PO,EIOFF1
 INC HL
EIOFF1:
 LD (_V_E1),HL
 DI
#END
  K2 = GETC();
#ASM
 LD A,I
 LD HL,0
 JP PO,EIOFF2
 INC HL
EIOFF2:
 LD (_V_E2),HL
 EI
#END
  PRINT(P - Q, " ", K1, " ", E1, " ", K2, " ", E2, /);
END;
""")
        # IY back; off inside KEY_CODE; on again after; off in and after when called with DI
        self.assertEqual(run.text, "0 0 1 0 0\r")

    def poke_keys(self, key_scan, key_code):
        for address, code in ((0x028E, key_scan),
                              (0x031E, b"\x3E\x61\x37\xC9"),           # LD A,'a'; SCF; RET
                              (0x0333, key_code)):
            for i, b in enumerate(code):
                self.m.nx_rom_poke(address + i, b)

    def test_rom_getc_returns_h_0(self):
        # The ROM's KEY_CODE leaves H on its table (02xxH): GETC gives the
        # key with H = 0, the same value as INKEY(0)
        self.poke_keys(b"\xAF\xC9",                                    # XOR A; RET
                       b"\x21\x61\x02\x7D\xC9")                        # LD HL,0261H; LD A,L; RET
        run = self.compile_run("""VAR K, I;
MAIN()
BEGIN
  K = GETC();
  I = INKEY(0);
  IF GETC() == 'a' THEN PRINT("HIT ") ELSE PRINT("MISS ");
  PRINT(K, " ", I, /);
END;
""")
        self.assertEqual(run.text, "HIT 97 97\r")

    def test_rom_getc_no_key_returns_0(self):
        # No key: KEY_SCAN leaves something in H, GETC still gives 0
        self.poke_keys(b"\x26\x12\xF6\x01\xC9",                        # LD H,12H; OR 1; RET
                       b"\x76")
        run = self.compile_run("""VAR K;
MAIN()
BEGIN
  K = GETC();
  PRINT(K, /);
END;
""")
        self.assertEqual(run.text, "0\r")


class Files(CompilerMachine):
    def test_fread_and_fwrite_return_the_count(self):
        run = self.compile_run("""VAR F, W, R1, R2;
MAIN()
BEGIN
  F = FOPEN("R.DAT", $0E); W = FWRITE(F, "ABCDEF", 6); FCLOSE(F);
  F = FOPEN("R.DAT", 1); R1 = FREAD(F, $E000, 10); R2 = FREAD(F, $E000, 10); FCLOSE(F);
  PRINT(W, " ", R1, " ", R2, " ", MEM[$E005], /);
END;
""")
        self.assertEqual(run.text, "6 6 0 70\r")
        self.assertEqual((self.root / "R.DAT").read_bytes(), b"ABCDEF")


if __name__ == "__main__":
    unittest.main()
