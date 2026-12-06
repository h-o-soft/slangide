///
/// TILSPR.SL - TILELIB + SPRLIB + UILIB 3-layer demo
///
/// PCG tile background (8-pixel scrolling + animation)
///   + sprites (player + particles, double-buffered)
///   + static HUD on the right (UILIB, drawn to both pages)
///
/// The UI area (X=27..39) and sprite area (X=1..26) are kept separate.
///

// TILELIB + SPRLIB integration shim
#include TILESPR.LIB
// static HUD (drawn directly to GVRAM)
#include UILIB.LIB

// ============================================================
// PCG tiles (BRG interleaved, 24 bytes per tile)
// ============================================================
ARRAY BYTE TILEPCG[] = {
	// 0
	$00,$00,$00, $00,$00,$00, $00,$00,$00, $00,$00,$00,
	$00,$00,$00, $00,$00,$00, $00,$00,$00, $00,$00,$00,
	// 1
	$00,$FF,$00, $00,$FF,$00, $00,$FE,$00, $00,$00,$00,
	$00,$FF,$00, $00,$FF,$00, $00,$EF,$00, $00,$00,$00,
	// 2
	$00,$00,$55, $00,$00,$AA, $00,$00,$55, $00,$00,$AA,
	$00,$00,$77, $00,$00,$DD, $00,$00,$77, $00,$00,$DD,
	// 3
	$11,$00,$00, $22,$00,$00, $44,$00,$00, $88,$00,$00,
	$11,$00,$00, $22,$00,$00, $44,$00,$00, $88,$00,$00,
	// 4
	$FF,$FF,$FF, $FF,$FF,$FF, $FF,$FF,$FF, $FF,$FF,$FF,
	$FF,$FF,$FF, $FF,$FF,$FF, $FF,$FF,$FF, $FF,$FF,$FF,
	// 5
	$00,$FF,$FF, $00,$FF,$FF, $00,$FF,$FF, $00,$FF,$FF,
	$00,$FF,$FF, $00,$FF,$FF, $00,$FF,$FF, $00,$FF,$FF,
	// 6
	$FF,$00,$FF, $FF,$00,$FF, $FF,$00,$FF, $FF,$00,$FF,
	$FF,$00,$FF, $FF,$00,$FF, $FF,$00,$FF, $FF,$00,$FF,
	// 7
	$FF,$FF,$00, $FF,$FF,$00, $FF,$FF,$00, $FF,$FF,$00,
	$FF,$FF,$00, $FF,$FF,$00, $FF,$FF,$00, $FF,$FF,$00
};

ARRAY BYTE TILE_IDX[] = {
	1, 1, 1, 1,
	2, 2, 2, 2,
	3, 3, 3, 3,
	1, 2, 2, 1,
	3, 1, 1, 3,
	4, 4, 4, 4	// animation
};

// 32x32 map (original 4-row block repeated 8 times)
ARRAY BYTE TILE_MAP[] = {
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3,
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3,
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3,
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3,
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3,
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3,
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3,
	0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2, 0, 1, 2, 1, 5, 3, 1, 2, 4, 1, 2, 1, 0, 3, 5, 2,
	1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1, 1, 5, 1, 2, 3, 1, 4, 1, 1, 0, 1, 2, 3, 5, 0, 1,
	2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0, 2, 1, 0, 3, 1, 2, 1, 5, 2, 1, 4, 3, 1, 2, 1, 0,
	3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3, 3, 2, 5, 0, 1, 4, 2, 3, 3, 2, 1, 0, 5, 0, 2, 3
};

// ============================================================
// sprites
// ============================================================
// 16x16 diamond (7-colour horizontal stripes)
// rows 0,1: colour 1 blue (B only)
// rows 2,3: colour 2 red (R only)
// rows 4,5: colour 3 purple -> black (B+R, remapped to black via palette)
// rows 6,7: colour 4 green (G only)
// rows 8,9: colour 5 cyan (B+G)
// rows 10,11: colour 6 yellow (R+G)
// rows 12-15: colour 7 white (B+R+G)
ARRAY BYTE PLAYER[] = {
	// B plane
	$01,$80, $03,$C0,	// r0,1 blue
	$00,$00, $00,$00,	// r2,3 red (no B)
	$1F,$F8, $3F,$FC,	// r4,5 purple -> black
	$00,$00, $00,$00,	// r6,7 green (no B)
	$FF,$FF, $7F,$FE,	// r8,9 cyan
	$00,$00, $00,$00,	// r10,11 yellow (no B)
	$0F,$F0, $07,$E0,	// r12,13 white
	$03,$C0, $01,$80,	// r14,15 white
	// R plane
	$00,$00, $00,$00,	// r0,1 blue (no R)
	$07,$E0, $0F,$F0,	// r2,3 red
	$1F,$F8, $3F,$FC,	// r4,5 purple -> black
	$00,$00, $00,$00,	// r6,7 green (no R)
	$00,$00, $00,$00,	// r8,9 cyan (no R)
	$3F,$FC, $1F,$F8,	// r10,11 yellow
	$0F,$F0, $07,$E0,	// r12,13 white
	$03,$C0, $01,$80,	// r14,15 white
	// G plane
	$00,$00, $00,$00,	// r0,1 blue (no G)
	$00,$00, $00,$00,	// r2,3 red (no G)
	$00,$00, $00,$00,	// r4,5 purple -> black (no G)
	$7F,$FE, $FF,$FF,	// r6,7 green
	$FF,$FF, $7F,$FE,	// r8,9 cyan
	$3F,$FC, $1F,$F8,	// r10,11 yellow
	$0F,$F0, $07,$E0,	// r12,13 white
	$03,$C0, $01,$80	// r14,15 white
};

ARRAY BYTE BULLET_C[] = {
	$00,$00, $00,$00, $00,$00, $00,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$00,$00, $00,$00, $00,$00, $00,$00
};

ARRAY BYTE BULLET_R[] = {
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00
};

ARRAY BYTE BULLET_Y[] = {
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$00,$00, $00,$00, $00,$00, $00,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$3C,$00, $7E,$00, $7E,$00, $3C,$00,
	$00,$00, $00,$00, $00,$00, $00,$00
};

// CONST SCREEN_W = 40;
// CONST SCREEN_H = 25;
CONST SCREEN_OFS_X = 1;
CONST SCREEN_OFS_Y = 1;
CONST SCREEN_W = 26;
CONST SCREEN_H = 22;
CONST MAP_CW = 64;
CONST MAP_CH = 64;
CONST SCROLL_MARGIN = 8;
CONST PRT_MAX = 7;

// A blank PCG pattern (24 bytes of 0: WORK is cleared at start). The PCG's
// contents are undefined at power-on on a real X1 (emulators show them
// black), so every character shown with the PCG attribute is defined here,
// the blank too.
ARRAY BYTE BLANK[23];

VAR I;
VAR PX, PY, SCX, SCY;

ARRAY BYTE PRT_X[PRT_MAX-1];
ARRAY BYTE PRT_Y[PRT_MAX-1];
ARRAY BYTE PRT_VX[PRT_MAX-1];
ARRAY BYTE PRT_VY[PRT_MAX-1];
ARRAY BYTE PRT_LIFE[PRT_MAX-1];


VSYNC_PROC()
{
	TILE_ANIM_TICK();
}

PARTICLE_INIT()
{
	FOR I=0 TO PRT_MAX-1
		PRT_LIFE[I] = 0;
}

PARTICLE_ADD(X, Y, VX, VY)
VAR NUM;
{
	FOR NUM=0 TO PRT_MAX-1
	{
		IF PRT_LIFE[NUM] == 0 AND SPR_IS_ACTIVE(NUM + 1) == 0
		{
			PRT_X[NUM] = X;
			PRT_Y[NUM] = Y;
			PRT_VX[NUM] = VX;
			PRT_VY[NUM] = VY;
			PRT_LIFE[NUM] = 20 + RND(20);
			IF RND(3) == 0 THEN
				SPR_SET_PATTERN(NUM + 1, BULLET_R);
			ELIF RND(2) == 0 THEN
				SPR_SET_PATTERN(NUM + 1, BULLET_Y);
			ELSE
				SPR_SET_PATTERN(NUM + 1, BULLET_C);
			SPR_SET_POS(NUM + 1, X, Y);
			SPR_SET_SHOW(NUM + 1, 1);
			RETURN;
		}
	}
}

PARTICLE_UPDATE()
VAR NX, NY;
{
	FOR I=0 TO PRT_MAX-1
	{
		IF PRT_LIFE[I] != 0
		{
			PRT_LIFE[I]--;
			IF PRT_LIFE[I] == 0 THEN
				SPR_SET_SHOW(I + 1, 0);
			ELSE
			{
				NX = (PRT_X[I] + PRT_VX[I]) AND $FF;
				NY = (PRT_Y[I] + PRT_VY[I]) AND $FF;
				// keep particles inside the tile area (X=1..26 chips).
				// in 4-pixel steps, right limit X=48 matches chip 26 (sprite width 4).
				// prevents particles from entering the UI area (X=27..39 chips).
				IF NX > 48 OR NY > 46
				{
					PRT_LIFE[I] = 0;
					SPR_SET_SHOW(I + 1, 0);
				}
				ELSE
				{
					PRT_X[I] = NX;
					PRT_Y[I] = NY;
					SPR_SET_POS(I + 1, NX, NY);
				}
			}
		}
	}
}

MAIN()
VAR K, SPX, SPY;
{
	WIDTH(40);
	GRPSETUP();
	GRDISP(1);
	SPR_INIT();	// API requirement: call SPR_INIT after WIDTH/GRPSETUP/GRDISP

	// remap palette colour 3 (purple) to black
	// default: B=$AA R=$CC G=$F0 (bit n = colour n's component)
	// clear colour 3's B/R bits: B=$A2, R=$C4 (G bit is already 0)
	#ASM
	ld bc,$1000
	ld a,$A2		; B palette
	out (c),a
	ld bc,$1100
	ld a,$C4		; R palette
	out (c),a
	ld bc,$1200
	ld a,$F0		; G palette (unchanged, written explicitly)
	out (c),a
	#END

	// define 8 TILEPCG patterns
	PCGDEFS(0, TILEPCG, 8);
	// TILE_INIT fills the screen with $20 under the PCG attribute: a blank $20
	PCGDEF($20, BLANK);

	TILE_INIT();
	TILE_SET_MAP(TILE_MAP, TILE_IDX, 0);
	TILE_SET_MAPSIZE(32, 32);
	TILE_SET_ANIM(4);
	TILE_SET_OFS(SCREEN_OFS_X, SCREEN_OFS_Y);
	TILE_SET_SIZE(SCREEN_W, SCREEN_H)

	PX = 20;
	PY = 20;
	SCX = 0;
	SCY = 0;

	SPR_SET_PATTERN(0, PLAYER);
	TILE_SET_ANIM_RATE(8, 4);	// animation rate: every 8 vsyncs, 4-frame cycle
	SPR_SET_SHOW(0, 1);
	PARTICLE_INIT();

	// initial draw: render into both pages
	TILE_SET_PAGE(0);
	TILE_FILL_MAP();
	TILE_SET_PAGE(4);
	TILE_FILL_MAP();

	// --- static HUD (right side, X=27..39) ---
	// drawn once after SPR_INIT and before the main loop into both pages,
	// so SPR_UPDATE page flips preserve it.
	// the UI area does not overlap the sprite area (X=1..26).

	// HUD frame (cyan)
	UI_SET_COLOR(5);
	UI_AT(27, 0);
	UI_BOX(13, 25);

	// title (white)
	UI_SET_COLOR(7);
	UI_AT(30, 1);
	UI_PUTS("TILSPR");

	// SCORE (yellow)
	UI_SET_COLOR(6);
	UI_AT(29, 4);
	UI_PUTS("SCORE");
	UI_SET_COLOR(7);
	UI_AT(29, 5);
	UI_PUTS("12345");

	// POWER (red)
	UI_SET_COLOR(2);
	UI_AT(29, 8);
	UI_PUTS("POWER");
	UI_SET_COLOR(7);
	UI_AT(29, 9);
	UI_PUTS("77");

	// key bindings (green)
	UI_SET_COLOR(4);
	UI_AT(28, 19);
	UI_PUTS("CURSOR:MOVE");
	UI_AT(28, 21);
	UI_PUTS("P:SHOT");
	UI_AT(28, 22);
	UI_PUTS("SP:RND");

	// --- PCG overlay UI test (opaque message box over the tile area) ---
	// #ASM above remapped colour 3 to black (drawn opaque).
	// steps: UI_FILL (colour 3 = black) -> UI_BOX white frame -> UI_PUTS text.

	UI_SET_COLOR(3);
	UI_AT(3, 1);
	UI_FILL(18, 4);          // 18x4 opaque black background

	UI_SET_COLOR(7);
	UI_AT(3, 1);
	UI_BOX(18, 4);           // white frame (interior stays filled with black)

	UI_SET_COLOR(7);
	UI_AT(5, 2);
	UI_PUTS("HELLO PCG");
	UI_AT(5, 3);
	// PCG overlay message (background uses remapped colour 3 = black)
	UI_PUTS("MSG ON TILE");

	LOOP
	{
		K = INKEY(0);

		IF K == 29 AND PX > SCREEN_OFS_X THEN PX-=2;
		ELIF K == 28 AND PX < MAP_CW * 2 - 4 THEN PX+=2;
		IF K == 30 AND PY > SCREEN_OFS_Y THEN PY-=2;
		ELIF K == 31 AND PY < MAP_CH * 2 - 4 THEN PY+=2;

		IF PX/2 > SCX + SCREEN_W - SCROLL_MARGIN THEN SCX = PX/2 - (SCREEN_W - SCROLL_MARGIN);
		IF PX/2 < SCX + SCROLL_MARGIN AND SCX > 0 THEN SCX = PX/2 - SCROLL_MARGIN;
		IF PY/2 > SCY + SCREEN_H - SCROLL_MARGIN THEN SCY = PY/2 - (SCREEN_H - SCROLL_MARGIN);
		IF PY/2 < SCY + SCROLL_MARGIN AND SCY > 0 THEN SCY = PY/2 - SCROLL_MARGIN;
		IF SCX >= $8000 THEN SCX = 0;
		IF SCY >= $8000 THEN SCY = 0;
		IF SCX > MAP_CW - SCREEN_W THEN SCX = MAP_CW - SCREEN_W;
		IF SCY > MAP_CH - SCREEN_H THEN SCY = MAP_CH - SCREEN_H;

		SPX = PX - SCX * 2;
		SPY = PY - SCY * 2;
		SPR_SET_POS(0, SPX, SPY);

		IF K == 'P' THEN
		{
			PARTICLE_ADD(SPX, SPY, 1, 0);
			PARTICLE_ADD(SPX, SPY, -1, 0);
			PARTICLE_ADD(SPX, SPY, 0, 1);
			PARTICLE_ADD(SPX, SPY, 0, -1);
		}
		IF K == ' ' THEN
			PARTICLE_ADD(SPX, SPY, -1 + RND(3), -1 + RND(3));

		PARTICLE_UPDATE();

		// draw tiles synced to SPRLIB's active drawing page
		// (dirty flags let TILE_FILL_MAP skip unchanged frames)
		TILE_SET_SCROLL(SCX, SCY);
		TILE_SYNC_SPR_PAGE();
		TILE_FILL_MAP();

		VSYNC(2);
		SPR_UPDATE();
	}
}
