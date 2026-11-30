// RAINBOW.SL - Inline Z80N assembly (#ASM) called from SLANG.
// ROWCOL colours one character row by writing its attribute bytes
// using the Z80N MUL D,E instruction.
// The colour bars scroll down; press SPACE to quit.
MACHINE ROWCOL(2):ROWCOL_ASM;      // HL = row (0-23), DE = colour (0-7)
VAR R, SHIFT;

MAIN()
BEGIN
  LOCATE(9, 11);
  PRINT("Z80N: MUL D,E");
  SHIFT = 0;
  WHILE (GETKEY(0) AND 1)          // loop until SPACE is pressed
  BEGIN
    FOR R = 0 TO 23 BEGIN ROWCOL(R, (R + SHIFT) AND 7); END;
    ZXN_VSYNC();
    ZXN_VSYNC();
    SHIFT++;
  END;
  FOR R = 0 TO 23 BEGIN ROWCOL(R, 7); END;   // restore white background
END;

#ASM
; HL = row, DE = colour: set all 32 attributes in the row to that paper
; colour (black ink).
ROWCOL_ASM:
  LD A,E
  ADD A,A
  ADD A,A
  ADD A,A                ; paper colour in bits 5-3
  LD D,L
  LD E,32
  MUL D,E                ; DE = row * 32
  LD HL,05800H           ; attribute memory
  ADD HL,DE
  LD B,32
.row:
  LD (HL),A
  INC HL
  DJNZ .row
  RET
#END
