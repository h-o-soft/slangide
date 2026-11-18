// TILES.SL - the hardware tilemap: 40 x 32 tiles of 8 x 8 dots.
// BLOCK.TIL: 64 tile patterns (32 bytes each, 4 bits a dot, 16 colours).
// BLOCK.NXP: their colours. The map (a byte a tile) goes to 6000H and the
// patterns to 6600H: both must be in bank 5 (4000H-7FFFH).
// The map scrolls sideways; SPACE ends.
//#PAGE 40 BLOCK.TIL
//#PAGE 41 BLOCK.NXP
CONST MAP = $6000;
VAR X, Y, T, OLD, OX;

MAIN()
BEGIN
  TILE_SETADR($20, $26);           // map 6000H, patterns 6600H (less 4000H, / 256)
  OLD = ZXN_SET_BANK_8K(2, 40);
  TILE_DEFS(0, $4000, 64);         // the 64 patterns of BLOCK.TIL to 6600H
  ZXN_SET_BANK_8K(2, 41);
  SET_PAL9ALL(3, $4000);           // 3: the first tilemap palette
  ZXN_SET_BANK_8K(2, OLD);
  ZXN_WRITE_REG($4C, 0);           // colour 0 of a tile shows the screen below
  TILE_GLOBALATR(0);               // palette 0, over the screen
  TILE_CLIP(16, 143, 32, 223);     // only over the 256 x 192 screen
  TILE_OFFSET(0, 0);

  FOR Y = 0 TO 31
  BEGIN
    FOR X = 0 TO 39
    BEGIN
      T = 0;                       // pattern 0: all colour 0
      IF Y >= 26 THEN T = 1 + (X AND 3);   // the ground: bricks 1-4
      MEM[MAP + Y * 40 + X] = T;
    END;
  END;
  TILE_INIT(0, 1);                 // 40 x 32, a byte a tile; on
  X = 6;                           // TILE_SETMAP needs TILE_INIT first
  WHILE X < 38
  BEGIN
    TILE_SETMAP(X, 20, 7);         // blocks: patterns 7 and 8
    TILE_SETMAP(X + 1, 20, 8);
    X += 8;
  END;

  PRINT("TILES", /, "SPACE: END");
  OX = 0;
  WHILE (GETKEY(0) AND 1)          // until SPACE
  BEGIN
    ZXN_VSYNC();
    OX++;
    IF OX == 320 THEN OX = 0;
    TILE_OFFSET(OX, 0);
  END;
  TILE_VISIBLE(0);
END;
