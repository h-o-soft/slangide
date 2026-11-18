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
