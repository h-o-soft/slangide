// SPR16.SL - 16-colour (4 bits per pixel) hardware sprites.
// Uses SPR_SET with SPR_ATTR4 and SPR_SCALE with SPR_4BIT. Each pattern
// is 128 bytes; SPR_LOAD fills 256-byte slots, so 16-colour patterns 2i
// and 2i + 1 occupy the two halves of slot i. Colour 3 is transparent.
// Sprite pixel value c with palette offset k maps to colour k * 16 + c.
// Q/A/O/P or a Kempston joystick moves the ball; SPACE quits. The row of
// balls at the bottom uses a 5-byte-per-sprite table written via SPR_UPDATE.
CONST SPR_ATTR4 = $40;      // SPR_SET p flag: include attribute 4 (4-bit mode, scale, anchor)
CONST SPR_4BIT = $8000;     // SPR_SCALE s flag: 16-colour (4-bit) pattern
CONST SPR_4BIT_ODD = $4000; // SPR_SCALE s flag: odd pattern (second half of slot)
CONST ROW = 8;              // bottom row of balls: sprites 2 to 2 + ROW - 1
ARRAY BYTE PAT[256];
ARRAY BYTE TBL[ROW * 5];    // attribute table for the bottom row
VAR I, X, Y, C, D, PX, PY, EX, ED, K, HIT, T, W;

// pattern 0: shaded ball; colour 3 outside is transparent
BALL(X, Y)
BEGIN
  VAR DX, DY, D;
  DX = X * 2 - 15; DY = Y * 2 - 15;
  IF DX >= $8000 THEN DX = -DX;
  IF DY >= $8000 THEN DY = -DY;
  D = DX * DX + DY * DY;
  IF D > 225 THEN RETURN 3;
  D = 15 - D / 16;
  IF D == 3 THEN D = 4;
  RETURN D;
END;

// configure sprite S with 16-colour pattern N and palette offset K
SHOW16(S, X, Y, N, K)
BEGIN
  SPR_SET(S, X, Y, K * $1000 + SPR_ATTR4 + N / 2);
  SPR_SCALE(S + SPR_4BIT + (N AND 1) * SPR_4BIT_ODD, 0, 0);
END;

MAIN()
BEGIN
  FOR Y = 0 TO 15
  BEGIN
    FOR X = 0 TO 7
    BEGIN
      PAT[Y * 8 + X] = (BALL(X * 2, Y) << 4) + BALL(X * 2 + 1, Y);
      PAT[128 + Y * 8 + X] = (X * 2 << 4) + X * 2 + 1;  // pattern 1: 16 stripes
    END;
  END;
  SPR_LOAD(0, &PAT, 256);          // load patterns 0 and 1 into slot 0
  ZXN_WRITE_REG($4B, $E3);         // colour 3 (low 4 bits) is transparent
  // palette offsets 1 to 9: 16 shades each (RRRGGGBB)
  FOR K = 1 TO 9
  BEGIN
    FOR C = 0 TO 15
    BEGIN
      D = C / 2;                   // 0 to 7
      IF K AND 1 THEN T = D << 5 ELSE T = 0;      // red
      IF K AND 2 THEN T = T + (D << 2);           // green
      IF K AND 4 THEN T = T + D / 2;              // blue
      IF K >= 8 THEN T = D * $24 + D / 2;         // grey
      SET_PAL(2, K * 16 + C, T);
    END;
  END;
  COLOR($47);                      // white on black (a standalone NEX
  CLS();                           //  may start with arbitrary colours)
  PRINT("16-COLOUR SPRITES", /, "Q/A/O/P OR JOYSTICK: MOVE", /, "SPACE: QUIT");
  PX = 100; PY = 120; EX = 40; ED = 2;
  SHOW16(0, PX, PY, 0, 1);         // red ball
  SHOW16(1, EX, 80, 1, 9);         // grey stripes
  SPR_VISIBLE(1);
  WHILE (GETKEY(0) AND 1)          // keyboard row 0, bit 0: SPACE (0 = pressed)
  BEGIN
    K = STICK(0);
    IF (GETKEY(2) AND 1) == 0 || (K AND 1) THEN PX++;   // P
    IF (GETKEY(2) AND 2) == 0 || (K AND 2) THEN PX--;   // O
    IF (GETKEY(6) AND 1) == 0 || (K AND 4) THEN PY++;   // A
    IF (GETKEY(5) AND 1) == 0 || (K AND 8) THEN PY--;   // Q
    IF PX < 32 THEN PX = 32;           // clamp ball inside the screen
    IF PX > 272 THEN PX = 272;
    IF PY < 32 THEN PY = 32;
    IF PY > 208 THEN PY = 208;
    EX += ED;
    IF EX < 32 || EX > 272 THEN ED = -ED;
    // turn the ball green (palette offset 2) while overlapping the stripes
    HIT = PX + 16 > EX && EX + 16 > PX && PY + 16 > 80 && 80 + 16 > PY;
    IF HIT THEN K = 2 ELSE K = 1;
    SPR_MOVE(K * $1000 + 0, PX, PY);   // high byte of s: attribute 2 (palette offset)
    SPR_MOVE(9 * $1000 + 1, EX, 80);
    // bottom row: 5 bytes per sprite (X, Y, attr 2, 3, 4) starting at sprite 2
    T++;
    FOR I = 0 TO ROW - 1
    BEGIN
      W = (T + I * 4) AND 31;            // wave offset: 0 to 15 and back
      IF W > 15 THEN W = 31 - W;
      Y = 184 + W;
      D = I * 5;
      TBL[D] = 48 + I * 24;              // X (low 8 bits)
      TBL[D + 1] = Y;                    // Y
      TBL[D + 2] = (I + 1) * 16;         // attribute 2: palette offset I + 1
      TBL[D + 3] = $80 + SPR_ATTR4 + 0;  // attribute 3: visible, attribute 4 follows, slot 0
      TBL[D + 4] = $80;                  // attribute 4: 4-bit mode, first half of slot (pattern 0)
    END;
    SPR_UPDATE(2, &TBL, ROW * 5);
    ZXN_VSYNC();
  END;
  SPR_VISIBLE(0);
  FOR I = 16 TO 159 BEGIN SET_PAL(2, I, I); END;   // restore default sprite palette (colour = index)
END;
