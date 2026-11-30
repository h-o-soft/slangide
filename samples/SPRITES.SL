// SPRITES.SL - Hardware sprites: 16 x 16 pixels, 256 colours.
// The //#PAGE directive loads SPR.SPR (256 bytes per pattern; pattern 0
// is Positive Possum) into pages 38-39. Sprite position (32, 32) is the
// top-left corner of the 256 x 192 screen.
// Q/A/O/P or a Kempston joystick moves the large possum; SPACE quits.
//#PAGE 38 SPR.SPR
CONST N = 12;                  // bouncing possums: sprites 1 to N
ARRAY SX[N], SY[N], DX[N], DY[N];
VAR I, OLD, PX, PY, K;

MAIN()
BEGIN
  OLD = ZXN_SET_BANK_8K(2, 38);   // map the first 8K of SPR.SPR at 4000H
  SPR_LOAD(0, $4000, 8192);        // load patterns 0-31
  ZXN_SET_BANK_8K(2, OLD);
  PRINT("SPRITES", /, "Q/A/O/P OR JOYSTICK: MOVE", /, "SPACE: QUIT");
  FOR I = 1 TO N
  BEGIN
    SX[I] = 40 + RND(230); SY[I] = 40 + RND(160);
    DX[I] = 1 + RND(2); DY[I] = 1 + RND(2);
    SPR_SET(I, SX[I], SY[I], 0);   // place sprite I at (X, Y) with pattern 0
  END;
  PX = 160; PY = 120;
  SPR_SET(0, PX, PY, $40);         // $40: enable attribute 4 (scaling)
  SPR_SCALE(0, 1, 1);              // scale 0..3 = 1x, 2x, 4x, 8x (X, Y)
  SPR_VISIBLE(1);
  WHILE (GETKEY(0) AND 1)          // keyboard row 0, bit 0: SPACE (0 = pressed)
  BEGIN
    K = STICK(0);                  // Kempston bits: 1=right, 2=left, 4=down, 8=up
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
    ZXN_VSYNC();                   // wait for next vertical sync (50 Hz)
  END;
  SPR_VISIBLE(0);
END;
