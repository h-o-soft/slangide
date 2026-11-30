// PICTURE.SL - Display a Layer 2 image and its 9-bit palette.
// The //#PAGE directives load the files into 8K pages before startup,
// and EXTEND W bundles them into the NEX file.
// ZXNEXT.NXI: 256 x 192, 1 byte per pixel, 48K in pages 32-37 (16K bank 16).
// ZXNEXT.NXP: 256 colours, 2 bytes each (RRRGGGBB, then 0000000B).
// O: original palette, N: inverted palette, SPACE: quit.
//#PAGE 32 ZXNEXT.NXI
//#PAGE 30 ZXNEXT.NXP
CONST WIN = $4000;             // MMU2 window address
ARRAY BYTE PAL[511], BYTE NEG[511];
VAR I, OLD, BANK, KEY;

MAIN()
BEGIN
  OLD = ZXN_SET_BANK_8K(2, 30); // load palette file from page 30
  FOR I = 0 TO 511 BEGIN PAL[I] = MEM[WIN + I]; END;
  ZXN_SET_BANK_8K(2, OLD);
  FOR I = 0 TO 255
  BEGIN
    NEG[I*2] = 255 - PAL[I*2];
    NEG[I*2+1] = 1 - (PAL[I*2+1] AND 1);
  END;

  BANK = ZXN_READ_REG($12);     // save current Layer 2 bank
  SET_PAL9ALL(1, PAL);          // 1 = first Layer 2 palette
  L2_SCREEN(0);                 // 256 x 192
  L2_SETRAM(16);                // 16K bank 16 = pages 32-37
  L2_VISIBLE(1);
  KEY = 0;
  WHILE KEY != ' '
  BEGIN
    KEY = INKEY(1);
    IF KEY == 'o' THEN SET_PAL9ALL(1, PAL);
    IF KEY == 'n' THEN SET_PAL9ALL(1, NEG);
  END;
  L2_VISIBLE(0);
  SET_PAL9ALL(1, PAL);
  L2_SETRAM(BANK);
END;
