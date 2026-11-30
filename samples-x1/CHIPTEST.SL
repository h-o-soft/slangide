///
/// CHIPTEST.SL - CHIPLIB sample (smooth scrolling via differential updates)
///
/// A top-down RPG-style map: most of the map is green GROUND, the top
/// rows are SKY, and random WALL/WATER patches are scattered across it.
/// Because most adjacent cells share the same super chip, only the few
/// changed chips need redrawing on scroll, keeping differential updates
/// fast.
///
/// Keys: cursor keys = move the player (auto-scrolls the map)
///       SPACE = generate a normal map (light differential load)
///       X     = generate a worst-case map (every cell differs: heavy)
///       P     = fire particles
/// Runs in an infinite loop; press SHIFT+BREAK or CTRL+C to exit.

#include "CHIPLIB.LIB"

CONST SCREEN_W = 40;
CONST SCREEN_H = 25;
CONST MAP_SCW = 32;	// map width (in super chips)
CONST MAP_SCH = 32;	// map height
CONST MAP_CW = MAP_SCW * 2;
CONST MAP_CH = MAP_SCH * 2;
CONST SCROLL_MARGIN = 8;

// Drawing load: higher values place more WALL/WATER chips and increase
// the scroll diff load. Tune for visual density and speed on hardware.
CONST SKY_ROWS = 4;	// SKY rows at the top of the map
CONST N_WALLS = 25;	// number of random wall rectangles
CONST WALL_MAX_SIZE = 5;	// largest width/height of a wall rectangle (in super chips)
CONST N_WATER = 8;	// number of water patches (animated chips)

VAR I;
VAR PX, PY, SCX, SCY;

CONST PARTICLE_MAX = 10;
ARRAY BYTE PRT_X[PARTICLE_MAX-1];
ARRAY BYTE PRT_Y[PARTICLE_MAX-1];
ARRAY BYTE PRT_VX[PARTICLE_MAX-1];
ARRAY BYTE PRT_VY[PARTICLE_MAX-1];
ARRAY BYTE PRT_PTN[PARTICLE_MAX-1];
ARRAY BYTE PRT_CNT[PARTICLE_MAX-1];

// ============================================================
// player sprite (2x2 diamond, yellow = R+G, mask+BRG)
// ============================================================
ARRAY BYTE SPRITE[] = {
	// chip 0 (TL): mask, B, R, G
	$FF,$FF,$FF,$E0,$C0,$80,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$1F,$3F,$7F,$FF,$FF,
	$00,$00,$00,$1F,$3F,$7F,$FF,$FF,
	// chip 1 (TR)
	$FF,$FF,$FF,$07,$03,$01,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$F8,$FC,$FE,$FF,$FF,
	$00,$00,$00,$F8,$FC,$FE,$FF,$FF,
	// chip 2 (BL)
	$00,$00,$80,$C0,$E0,$FF,$FF,$FF,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$FF,$FF,$7F,$3F,$1F,$00,$00,$00,
	$FF,$FF,$7F,$3F,$1F,$00,$00,$00,
	// chip 3 (BR)
	$00,$00,$01,$03,$07,$FF,$FF,$FF,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$FF,$FF,$FE,$FC,$F8,$00,$00,$00,
	$FF,$FF,$FE,$FC,$F8,$00,$00,$00
};

// ============================================================
// super chip table (TL, TR, BL, BR)
//   SC 0: SKY        (4x chip 0)  - the top rows
//   SC 1: GROUND     (4x chip 1)  - most of the map
//   SC 2: WALL RED   (4x chip 2)
//   SC 3: WALL STONE (4x chip 3)
//   SC 4: WATER      (4x chip 4 = animated 4-7)
// ============================================================
ARRAY BYTE MAP_IDX[] = {
	0, 0, 0, 0,
	1, 1, 1, 1,
	2, 2, 2, 2,
	3, 3, 3, 3,
	4, 4, 4, 4
};

// ============================================================
// chip images (24 bytes each = B[8] + R[8] + G[8] planar)
//   chip 0: SKY        - all cyan (B+G)
//   chip 1: GROUND     - green base + grass dots (G plane)
//   chip 2: WALL RED   - brick pattern in the R plane (red wall)
//   chip 3: WALL STONE - stone pattern in all planes (whitish stone wall)
//   chip 4: WATER 0    -+
//   chip 5: WATER 1     | waves in the B plane (cycling over 4 frames)
//   chip 6: WATER 2     |
//   chip 7: WATER 3    -+
// ============================================================
ARRAY BYTE MAP_GRP[] = {
	// chip 0: SKY (cyan = B+G everywhere)
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,

	// chip 1: GROUND (green ground + grass dots)
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$FF,$FF,$EF,$FF,$FF,$FF,$FB,$FF,

	// chip 2: WALL RED (red bricks)
	$00,$00,$00,$00,$00,$00,$00,$00,
	$FE,$80,$80,$FE,$EF,$08,$08,$EF,
	$00,$00,$00,$00,$00,$00,$00,$00,

	// chip 3: WALL STONE (white stone wall, the same pattern in all planes)
	$66,$99,$99,$66,$66,$99,$99,$66,
	$66,$99,$99,$66,$66,$99,$99,$66,
	$66,$99,$99,$66,$66,$99,$99,$66,

	// chip 4: WATER frame 0 (blue waves)
	$00,$00,$AA,$55,$00,$00,$AA,$55,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,

	// chip 5: WATER frame 1
	$00,$00,$55,$AA,$00,$00,$55,$AA,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,

	// chip 6: WATER frame 2
	$AA,$55,$00,$00,$AA,$55,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,

	// chip 7: WATER frame 3
	$55,$AA,$00,$00,$55,$AA,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00
};

// ============================================================
// map data (super chip indices, 32x32 = 1024 bytes)
// populated by GENERATE_MAP() at startup
// ============================================================
ARRAY BYTE MAP_CHIP[MAP_SCW * MAP_SCH - 1];

VSYNC_PROC()
{
	CHIP_ANIM_TICK();
}

// ============================================================
// particles
// ============================================================
PARTICLE_INIT()
{
	FOR I=0 TO PARTICLE_MAX-1
		PRT_PTN[I]=0;
}

PARTICLE_ADD(SX, SY, VX, VY)
VAR NUM;
{
	FOR NUM=0 TO PARTICLE_MAX-1
	{
		IF PRT_PTN[NUM] == 0
		{
			PRT_X[NUM] = SX;
			PRT_Y[NUM] = SY;
			PRT_VX[NUM] = VX;
			PRT_VY[NUM] = VY;
			PRT_PTN[NUM] = 1;
			PRT_CNT[NUM] = 20 + RND(20);
			RETURN;
		}
	}
}

PARTICLE_PROC()
{
	FOR I=0 TO PARTICLE_MAX-1
	{
		IF PRT_PTN[I] != 0
		{
			PRT_X[I] = (PRT_X[I] + PRT_VX[I]) AND $FF;
			PRT_Y[I] = (PRT_Y[I] + PRT_VY[I]) AND $FF;
			PRT_CNT[I]--;
			IF PRT_CNT[I] == 0 THEN PRT_PTN[I] = 0;
		}
	}
}

PARTICLE_DRAW()
{
	FOR I=0 TO PARTICLE_MAX-1
	{
		IF PRT_PTN[I] != 0
		{
			// sprite coordinates are in world space (CHIPLIB compares
			// them against _CHIP_MAPX/Y and clips off-screen sprites)
			CHIP_SPR_POS(PRT_X[I], PRT_Y[I]);
			CHIP_SPR_ADD(SPRITE, 1, 1);
		}
	}
}

// ============================================================
// map generation (top-down RPG style)
//   1. fill the entire map with SC 1 (GROUND, green grass)
//   2. replace the top SKY_ROWS rows with SC 0 (SKY)
//   3. scatter N_WALLS random wall rectangles (overlaps allowed),
//      half red bricks (SC 2), half stone walls (SC 3)
//   4. scatter N_WATER water patches (SC 4 = animated)
//
// Most cells share the same SC (GROUND/SKY), so scrolling only redraws
// the few chips where walls or water change.
// ============================================================
GENERATE_MAP()
VAR I, X, Y, W, H, RX, RY, SC;
{
	// 1. all GROUND
	FOR I = 0 TO MAP_SCW * MAP_SCH - 1
		MAP_CHIP[I] = 1;

	// 2. the top rows SKY
	FOR Y = 0 TO SKY_ROWS - 1
		FOR X = 0 TO MAP_SCW - 1
			MAP_CHIP[Y * MAP_SCW + X] = 0;

	// 3. random wall rectangles (overlaps OK)
	FOR I = 0 TO N_WALLS - 1
	{
		RX = RND(MAP_SCW - WALL_MAX_SIZE);
		RY = RND(MAP_SCH - WALL_MAX_SIZE);
		W = RND(WALL_MAX_SIZE - 1) + 2;
		H = RND(WALL_MAX_SIZE - 1) + 2;
		SC = 2 + RND(2);	// SC 2 (red bricks) or SC 3 (stone wall)
		FOR Y = RY TO RY + H - 1
			FOR X = RX TO RX + W - 1
				MAP_CHIP[Y * MAP_SCW + X] = SC;
	}

	// 4. puddles (one cell each)
	FOR I = 0 TO N_WATER - 1
	{
		RX = RND(MAP_SCW);
		RY = RND(MAP_SCH);
		MAP_CHIP[RY * MAP_SCW + RX] = 4;
	}
}

// ============================================================
// worst-case map: every cell differs from its neighbours
//   Cycles 5 SC types diagonally. Shifting by one column changes every
//   cell on screen, maximizing differential redraws to demonstrate the
//   upper bound of CHIPLIB drawing load.
// ============================================================
GENERATE_WORST_MAP()
VAR I, X, Y;
{
	FOR Y = 0 TO MAP_SCH - 1
		FOR X = 0 TO MAP_SCW - 1
			MAP_CHIP[Y * MAP_SCW + X] = (X + Y) MOD 5;
}

MAIN()
VAR K;
{
	WIDTH(40);
	GRPSETUP();
	GRDISP(1);
	GRCLS();

	CHIP_INIT();
	CHIP_SET_OFS(0, 0);
	CHIP_SET_SIZE(SCREEN_W, SCREEN_H);

	CHIP_SET_MAP(MAP_CHIP, MAP_IDX, MAP_GRP);
	CHIP_SET_MAPSIZE(MAP_SCW, MAP_SCH);
	CHIP_SET_ANIM(4);	// chips 4 and up are animated (cycling 4->5->6->7)
	CHIP_SET_ANIM_RATE(8, 4);

	GENERATE_MAP();
	PARTICLE_INIT();

	PX = MAP_CW / 2;
	PY = MAP_CH / 2;

	// initial scroll position: center on the player (clamped to map bounds)
	SCX = PX - SCREEN_W / 2;
	SCY = PY - SCREEN_H / 2;
	IF SCX >= $8000 THEN SCX = 0;
	IF SCY >= $8000 THEN SCY = 0;
	IF SCX > MAP_CW - SCREEN_W THEN SCX = MAP_CW - SCREEN_W;
	IF SCY > MAP_CH - SCREEN_H THEN SCY = MAP_CH - SCREEN_H;

	// initial draw
	CHIP_SET_SCROLL(SCX, SCY);
	CHIP_FILL_MAP();
	CHIP_DRAW_VVRAM();

	LOOP
	{
		K = INKEY(0);

		// cursor keys: move player (in chips)
		IF K == 29 AND PX > 0 THEN PX--;
		ELIF K == 28 AND PX < MAP_CW - 1 THEN PX++;
		IF K == 30 AND PY > 0 THEN PY--;
		ELIF K == 31 AND PY < MAP_CH - 1 THEN PY++;

		// scroll to follow player
		IF PX > SCX + SCREEN_W - SCROLL_MARGIN THEN SCX = PX - (SCREEN_W - SCROLL_MARGIN);
		IF PX < SCX + SCROLL_MARGIN AND SCX > 0 THEN SCX = PX - SCROLL_MARGIN;
		IF PY > SCY + SCREEN_H - SCROLL_MARGIN THEN SCY = PY - (SCREEN_H - SCROLL_MARGIN);
		IF PY < SCY + SCROLL_MARGIN AND SCY > 0 THEN SCY = PY - SCROLL_MARGIN;

		// clamp scroll position
		IF SCX >= $8000 THEN SCX = 0;
		IF SCY >= $8000 THEN SCY = 0;
		IF SCX > MAP_CW - SCREEN_W THEN SCX = MAP_CW - SCREEN_W;
		IF SCY > MAP_CH - SCREEN_H THEN SCY = MAP_CH - SCREEN_H;

		// SPACE: generate a normal map (fast differential scrolling)
		IF K == ' ' THEN GENERATE_MAP();
		// X: generate a worst-case map (maximum differential redraw)
		IF K == 'X' THEN GENERATE_WORST_MAP();

		// P: fire particles
		IF K == 'P' THEN
			PARTICLE_ADD(PX, PY, -1 + RND(2)*2, -1 + RND(2)*2);

		PARTICLE_PROC();

		CHIP_SET_SCROLL(SCX, SCY);
		CHIP_FILL_MAP();

		CHIP_SPR_START();
		CHIP_SPR_POS(PX, PY);	// world position (CHIPLIB converts it for the scroll)
		CHIP_SPR_ADD(SPRITE, 2, 2);
		PARTICLE_DRAW();

		CHIP_DRAW_VVRAM();
		VSYNC(2);
	}
}
