// PAGELOAD.SL - Read a Layer 2 image from its file while the program runs.
// FREADPAGE(f, page, n) places up to n bytes of an open file from the head
// of 8K page `page` on (then page + 1, ...): the pages need not be mapped
// at any slot, and the value is the bytes placed.
// Here ZXNEXT.NXI (256 x 192, 48K) goes to pages 32-37 one page at a time,
// a '*' for each (FREADPAGE(F, 32, 49152) would read it in one call), and
// its palette ZXNEXT.NXP is read with FREAD. PICTURE.SL shows the same
// picture loaded before the start with //#PAGE.
// The files are read from the folder of the program (of the NEX file
// when it runs as a NEX): keep them beside it.
// SPACE: quit.
ARRAY BYTE PAL[511];
VAR F, I, N, V, BANK, KEY;

// the picture into pages 32-37; the bytes placed (49152 when all is well)
LOADPIC()
BEGIN
  F = FOPEN("ZXNEXT.NXI", 1);
  GETREG();
  IF ^CARRY THEN { PRINT(/, "CANNOT OPEN ZXNEXT.NXI", /); RETURN(0); }
  N = 0;
  FOR I = 0 TO 5
  BEGIN
    V = FREADPAGE(F, 32 + I, 8192);   // one 8K page
    GETREG();                          // (an assignment keeps the carry)
    N += V;
    IF ^CARRY THEN { PRINT(/, "READ ERROR ", ^A, /); EXIT; }
    IF V != 8192 THEN { PRINT(/, "THE FILE IS SHORT", /); EXIT; }
    PRINT("*");
  END;
  FCLOSE(F);
  RETURN(N);
END;

MAIN()
BEGIN
  COLOR($47);                   // white on black (a stand-alone NEX may start black on black)
  CLS();
  F = FOPEN("ZXNEXT.NXP", 1);
  GETREG();
  IF ^CARRY THEN { PRINT("CANNOT OPEN ZXNEXT.NXP", /); RETURN; }
  FREAD(F, PAL, 512);
  FCLOSE(F);

  PRINT("LOADING ZXNEXT.NXI ");
  IF LOADPIC() != 49152 THEN {
    PRINT("PRESS A KEY");
    KEY = INKEY(1);
    RETURN;
  }

  BANK = ZXN_READ_REG($12);     // save current Layer 2 bank
  SET_PAL9ALL(1, PAL);          // 1 = first Layer 2 palette
  L2_SCREEN(0);                 // 256 x 192
  L2_SETRAM(16);                // 16K bank 16 = pages 32-37
  L2_VISIBLE(1);
  WHILE INKEY(1) != ' ' { }
  L2_VISIBLE(0);
  L2_SETRAM(BANK);
END;
