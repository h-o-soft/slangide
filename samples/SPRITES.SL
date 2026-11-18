// SPRITES.SL - hardware sprites: 16 x 16 dots, 256 colours, over the screen.
// The //#PAGE line loads SPR.SPR (sprite patterns, 256 bytes each; this one
// has a Positive Possum in pattern 0) into pages 38-39. Sprite X 32, Y 32 is the top
// left of the 256 x 192 screen.
// Q A O P or a Kempston joystick move the big possum; SPACE ends.
//#PAGE 38 SPR.SPR
CONST N = 12;                  // bouncing possums: sprites 1 to N
ARRAY SX[N], SY[N], DX[N], DY[N];
VAR I, OLD, PX, PY, K;

MAIN()
BEGIN
  OLD = ZXN_SET_BANK_8K(2, 38);   // the first 8K of SPR.SPR at 4000H
  SPR_LOAD(0, $4000, 8192);        // patterns 0-31
  ZXN_SET_BANK_8K(2, OLD);
  PRINT("SPRITES", /, "Q A O P OR JOYSTICK: MOVE", /, "SPACE: END");
  FOR I = 1 TO N
  BEGIN
    SX[I] = 40 + RND(230); SY[I] = 40 + RND(160);
    DX[I] = 1 + RND(2); DY[I] = 1 + RND(2);
    SPR_SET(I, SX[I], SY[I], 0);   // sprite I at X, Y with pattern 0
  END;
  PX = 160; PY = 120;
  SPR_SET(0, PX, PY, $40);         // $40: attribute 4 is used (the scale)
  SPR_SCALE(0, 1, 1);              // 0 1 2 3: 1, 2, 4, 8 times (X, Y)
  SPR_VISIBLE(1);
  WHILE (GETKEY(0) AND 1)          // keyboard row 0, bit 0: SPACE (0: held)
  BEGIN
    K = STICK(0);                  // Kempston: 1 right, 2 left, 4 down, 8 up
    IF (GETKEY(2) AND 1) == 0 || (K AND 1) THEN PX++;   // P
    IF (GETKEY(2) AND 2) == 0 || (K AND 2) THEN PX--;   // O
    IF (GETKEY(6) AND 1) == 0 || (K AND 4) THEN PY++;   // A
    IF (GETKEY(5) AND 1) == 0 || (K AND 8) THEN PY--;   // Q
    SPR_MOVE(0, PX, PY);
    FOR I = 1 TO N
    BEGIN
      SX[I] += DX[I]; SY[I] += DY[I];
      IF SX[I] < 32 || SX[I] > 272 THEN DX[I] = -DX[I];
      IF SY[I] < 32 || SY[I] > 208 THEN DY[I] = -DY[I];
      SPR_MOVE(I, SX[I], SY[I]);
    END;
    ZXN_VSYNC();                   // wait for the next frame (50 a second)
  END;
  SPR_VISIBLE(0);
END;
