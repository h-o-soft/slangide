// CATCH.SL - Catch the falling balls with Positive Possum (from SPR.SPR).
// Demonstrates hardware sprites (Positive Possum and a generated ball),
// the tilemap (a brick floor from BLOCK.TIL), AY sound effects, and a
// high score saved to CATCH.DAT. O/P or joystick: move; 3 misses end the game.
//#PAGE 38 SPR.SPR
//#PAGE 40 BLOCK.TIL
//#PAGE 41 BLOCK.NXP
CONST NB = 4;                      // falling balls: sprites 1 to NB
CONST POSSUMY = 192;               // possum Y position on the brick floor
ARRAY BX[NB], BY[NB];
ARRAY BYTE BALL[255];              // ball sprite pattern (16 x 16)
VAR I, X, Y, D, OLD, PX, K, SCORE, LIVES, BEST, SPEED, F, FX, FT;

SND(R, V) BEGIN PORT[$FFFD] = R; PORT[$BFFD] = V; END;

SETUP()                            // load sprite patterns, tilemap, and floor
BEGIN
  OLD = ZXN_SET_BANK_8K(2, 38);
  SPR_LOAD(0, $4000, 256);         // pattern 0: Positive Possum
  ZXN_SET_BANK_8K(2, 40);
  TILE_SETADR($20, $26);           // tilemap at 6000H, patterns at 6600H
  TILE_DEFS(0, $4000, 16);
  ZXN_SET_BANK_8K(2, 41);
  SET_PAL9ALL(3, $4000);
  ZXN_SET_BANK_8K(2, OLD);
  FOR Y = 0 TO 15 BEGIN            // pattern 1: yellow ball ($E3 = transparent)
    FOR X = 0 TO 15 BEGIN
      D = (X * 2 - 15) * (X * 2 - 15) + (Y * 2 - 15) * (Y * 2 - 15);
      IF D < 150 THEN BALL[Y * 16 + X] = $FC ELSE BALL[Y * 16 + X] = $E3;
    END;
  END;
  SPR_LOAD(1, BALL, 256);
  FOR I = 0 TO 1279 BEGIN MEM[$6000 + I] = 0; END;
  FOR I = 26 * 40 TO 28 * 40 - 1 BEGIN MEM[$6000 + I] = 1 + (I AND 3); END;
  ZXN_WRITE_REG($4C, 0);           // tile colour 0 is transparent
  TILE_GLOBALATR(0);
  TILE_CLIP(16, 143, 32, 223);
  TILE_OFFSET(0, 0);
  TILE_INIT(0, 1);
  PORT[$FFFD] = $FF;               // select the first AY chip
  SND(7, $38);
END;

NEWBALL(N)                         // respawn ball N at the top, 90 pixels
BEGIN                              // behind the previous ball
  BX[N] = 40 + RND(230);
  BY[N] -= NB * 90;
END;

STATUS()
BEGIN
  LOCATE(0, 0);
  PRINT("SCORE ", SCORE, "  LIVES ", LIVES, "  BEST ", BEST, "   ");
END;

SOUNDS()                           // update sound effect on channel C (per frame)
BEGIN
  IF FX == 1 THEN { IF FT < 4 THEN SND(4, 140) ELSE SND(4, 105); SND(5, 0); SND(10, 13); }
  IF FX == 2 THEN { SND(7, $1C); SND(6, 20); SND(10, 15 - FT / 2); }
  FT++;
  IF FT == 12 && FX == 1 || FT == 30 THEN { FX = 0; SND(10, 0); SND(7, $38); }
END;

MAIN()
BEGIN
  BEST = 0;
  F = FOPEN("CATCH.DAT", 1); GETREG();
  IF ^CARRY == 0 THEN { FREAD(F, &BEST, 2); FCLOSE(F); }
  SETUP();
  K = 0; SCORE = 0; LIVES = 3;
  WHILE K != 'q'
  BEGIN
    STATUS();
    LOCATE(13, 6); PRINT("CATCH!");
    LOCATE(5, 14); PRINT("O/P OR JOYSTICK: MOVE");
    LOCATE(5, 16); PRINT("SPACE: START  Q: QUIT");
    REPEAT K = INKEY(1); UNTIL K == ' ' || K == 'q';
    IF K == 'q' THEN EXIT;
    FOR Y = 6 TO 16 BEGIN LOCATE(0, Y); PRINT("                                "); END;
    SCORE = 0; LIVES = 3; SPEED = 1; PX = 152; FX = 0;
    FOR I = 0 TO NB - 1 BEGIN BY[I] = 32 + NB * 90 - I * 90; NEWBALL(I); END;
    SPR_SET(0, PX, POSSUMY, 0);
    FOR I = 0 TO NB - 1 BEGIN SPR_SET(I + 1, BX[I], 0, 1); END;
    SPR_VISIBLE(1);
    STATUS();
    WHILE LIVES
    BEGIN
      ZXN_VSYNC();
      K = STICK(0);
      IF ((GETKEY(2) AND 1) == 0 || (K AND 1)) && PX < 272 THEN PX += 4;   // P
      IF ((GETKEY(2) AND 2) == 0 || (K AND 2)) && PX > 32 THEN PX -= 4;    // O
      SPR_MOVE(0, PX, POSSUMY);
      FOR I = 0 TO NB - 1
      BEGIN
        BY[I] += SPEED;
        IF BY[I] .>. 176 && BY[I] < 200 && BX[I] + 14 > PX && BX[I] < PX + 14 THEN {
          SCORE++; FX = 1; FT = 0;            // caught
          IF (SCORE MOD 10) == 0 && SPEED < 4 THEN SPEED++;
          NEWBALL(I); STATUS();
        }
        IF BY[I] .>. 208 THEN {
          LIVES--; FX = 2; FT = 0;            // missed
          NEWBALL(I); STATUS();
        }
        IF BY[I] .<. 0 THEN SPR_MOVE(I + 1, BX[I], 0) ELSE SPR_MOVE(I + 1, BX[I], BY[I]);
      END;
      SOUNDS();
    END;
    SPR_VISIBLE(0);
    SND(10, 0);
    LOCATE(11, 10); PRINT("GAME OVER");
    IF SCORE > BEST THEN {
      BEST = SCORE; STATUS();
      LOCATE(11, 11); PRINT("NEW BEST!");
      F = FOPEN("CATCH.DAT", $0E); GETREG();   // create and open for writing
      IF ^CARRY == 0 THEN { FWRITE(F, &BEST, 2); FCLOSE(F); }
    }
    WHILE INKEY(0) != 0 BEGIN END;
    K = 0;
  END;
  TILE_VISIBLE(0);
  SND(8, 0); SND(9, 0); SND(10, 0);
END;
