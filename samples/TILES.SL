// TILES.SL - Hardware tilemap: 40 x 32 tiles of 8 x 8 pixels.
// BLOCK.TIL: 64 tile patterns (32 bytes each, 4 bits per pixel, 16 colours).
// BLOCK.NXP: tilemap palette. The map (1 byte per tile) sits at 6000H and
// the patterns at 6600H; both must reside in bank 5 (4000H-7FFFH).
// Scrolls horizontally; press SPACE to quit.
//#PAGE 40 BLOCK.TIL
//#PAGE 41 BLOCK.NXP
CONST MAP = $6000;
VAR X, Y, T, OLD, OX;

MAIN()
BEGIN
  TILE_SETADR($20, $26);           // map at 6000H, patterns at 6600H ((addr - 4000H) / 256)
  OLD = ZXN_SET_BANK_8K(2, 40);
  TILE_DEFS(0, $4000, 64);         // load 64 patterns from BLOCK.TIL into 6600H
  ZXN_SET_BANK_8K(2, 41);
  SET_PAL9ALL(3, $4000);           // 3 = first tilemap palette
  ZXN_SET_BANK_8K(2, OLD);
  ZXN_WRITE_REG($4C, 0);           // colour 0 is transparent (shows the ULA screen behind)
  TILE_GLOBALATR(0);               // palette 0, tilemap above ULA
  TILE_CLIP(16, 143, 32, 223);     // clip tilemap to the 256 x 192 screen area
  TILE_OFFSET(0, 0);

  FOR Y = 0 TO 31
  BEGIN
    FOR X = 0 TO 39
    BEGIN
      T = 0;                       // pattern 0: solid transparent (colour 0)
      IF Y >= 26 THEN T = 1 + (X AND 3);   // ground: brick tiles 1-4
      MEM[MAP + Y * 40 + X] = T;
    END;
  END;
  TILE_INIT(0, 1);                 // 40 x 32 mode, 1 byte per tile; enable tilemap
  X = 6;                           // TILE_SETMAP requires TILE_INIT first
  WHILE X < 38
  BEGIN
    TILE_SETMAP(X, 20, 7);         // floating blocks: patterns 7 and 8
    TILE_SETMAP(X + 1, 20, 8);
    X += 8;
  END;

  PRINT("TILES", /, "SPACE: QUIT");
  OX = 0;
  WHILE (GETKEY(0) AND 1)          // loop until SPACE is pressed
  BEGIN
    ZXN_VSYNC();
    OX++;
    IF OX == 320 THEN OX = 0;
    TILE_OFFSET(OX, 0);
  END;
  TILE_VISIBLE(0);
END;
