// RAINBOW.SL - machine code in the program (#ASM), called from SLANG.
// ROWCOL is a routine in Z80N code: it colours one row of the screen with
// its attributes (it uses MUL D,E, an instruction of the Next's Z80N).
// The colours roll down; SPACE ends.
MACHINE ROWCOL(2):ROWCOL_ASM;      // HL = row (0-23), DE = colour (0-7)
VAR R, SHIFT;

MAIN()
BEGIN
  LOCATE(9, 11);
  PRINT("Z80N: MUL D,E");
  SHIFT = 0;
  WHILE (GETKEY(0) AND 1)          // until SPACE
  BEGIN
    FOR R = 0 TO 23 BEGIN ROWCOL(R, (R + SHIFT) AND 7); END;
    ZXN_VSYNC();
    ZXN_VSYNC();
    SHIFT++;
  END;
  FOR R = 0 TO 23 BEGIN ROWCOL(R, 7); END;   // white again
END;

#ASM
; HL = row, DE = colour: the 32 attributes of the row get that paper
; colour (ink black).
ROWCOL_ASM:
  LD A,E
  ADD A,A
  ADD A,A
  ADD A,A                ; paper: bits 5-3
  LD D,L
  LD E,32
  MUL D,E                ; DE = row * 32
  LD HL,05800H           ; the attributes
  ADD HL,DE
  LD B,32
.row:
  LD (HL),A
  INC HL
  DJNZ .row
  RET
#END
