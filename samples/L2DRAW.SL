// L2DRAW.SL - Drawing on Layer 2 (256 x 192): L2_CLS, L2_LINE, L2_BOX,
// L2_BFILL, L2_PSET and L2_POINT. Then a square bouncing, drawn with
// L2_DRAWBANK on the screen that is not shown, the two screens swapped at
// the frame (no flicker).
// Colours are palette indexes: the palette here gives index = RRRGGGBB
// (E0H red, 1CH green, 03H blue), and E3H is transparent: the text screen
// shows where nothing is drawn.
// A key goes from the picture to the square, SPACE ends.
CONST SCREEN0 = 16;            // two 48K screens: 16K bank 16 (pages 32-37)
CONST SCREEN1 = 19;            //  and bank 19 (pages 38-43)
CONST CLEAR = $E3;             // transparent
ARRAY BYTE PAL[255];
ARRAY OX[1], OY[1];            // where the square is on each screen
VAR I, OLD, X, Y, DX, DY, BACK, KEY;

// lines from the top right corner, boxes, filled squares and a row of dots
PICTURE()
BEGIN
  L2_CLS(CLEAR);
  FOR I = 0 TO 15 BEGIN L2_LINE(255, 0, I * 16, 191, $1C); END;
  FOR I = 3 TO 15 BEGIN L2_LINE(255, 0, 0, I * 12, $1F); END;
  FOR I = 0 TO 7 BEGIN L2_BOX(96 + I * 4, 56 + I * 4, 159 - I * 4, 135 - I * 4, I * 36); END;
  FOR I = 0 TO 7 BEGIN L2_BFILL(8 + I * 30, 160, 29 + I * 30, 181, I * 32 + 2); END;
  FOR I = 0 TO 31 BEGIN L2_PSET(I * 8 + 4, 186, $FF); END;
END;

// 1 if L2_POINT reads the colours back: a filled square, and 0 off the screen
CHECK()
BEGIN
  IF L2_POINT(108, 170) != 98 THEN RETURN(0);
  IF L2_POINT(300, 10) != 0 THEN RETURN(0);
  RETURN(1);
END;

// the square: drawn on the screen not shown (after rubbing it out where it
// was on that screen), which is then shown at the frame
BOUNCE()
BEGIN
  FOR I = 0 TO 1
  BEGIN
    L2_DRAWBANK(SCREEN0 + I * 3);
    L2_CLS(CLEAR);
    L2_BOX(0, 0, 255, 191, $FF);
    OX[I] = 2; OY[I] = 2;
  END;
  X = 20; Y = 30; DX = 2; DY = 1; BACK = 1; KEY = 0;
  WHILE KEY != ' '
  BEGIN
    I = X + DX; IF I < 2 OR I > 238 THEN DX = 0 - DX ELSE X = I;
    I = Y + DY; IF I < 2 OR I > 174 THEN DY = 0 - DY ELSE Y = I;
    L2_DRAWBANK(SCREEN0 + BACK * 3);
    L2_BFILL(OX[BACK], OY[BACK], OX[BACK] + 15, OY[BACK] + 15, CLEAR);
    L2_BFILL(X, Y, X + 15, Y + 15, $E0);
    L2_BOX(X + 4, Y + 4, X + 11, Y + 11, $FC);
    OX[BACK] = X; OY[BACK] = Y;
    ZXN_VSYNC();
    L2_SETRAM(SCREEN0 + BACK * 3);
    BACK = 1 - BACK;
    KEY = INKEY(0);
  END;
END;

MAIN()
BEGIN
  OLD = ZXN_READ_REG($12);     // the Layer 2 bank, given back at the end
  FOR I = 0 TO 255 BEGIN PAL[I] = I; END;
  SET_PALALL(1, PAL);          // 1 = first Layer 2 palette
  L2_SCREEN(0);                // 256 x 192
  L2_SETRAM(SCREEN0);
  L2_DRAWBANK(0);              // draw on the bank shown (NextReg 12H)
  COLOR($47);                  // white on black (a stand-alone NEX may start black on black)
  CLS();
  PRINT("L2DRAW: PRESS A KEY", /);
  PICTURE();
  PRINT("POINT CHECK: ");
  IF CHECK() THEN PRINT("OK", /) ELSE PRINT("NG", /);
  L2_VISIBLE(1);
  I = INKEY(1);
  CLS();
  PRINT(/, " SPACE: END", /);   // (inside the frame)
  BOUNCE();
  L2_VISIBLE(0);
  L2_DRAWBANK(0);
  L2_SETRAM(OLD);
END;
