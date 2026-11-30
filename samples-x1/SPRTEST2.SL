///
/// SPRTEST2.SL - SPRLIB colour and shape test
///
/// Displays 3 sprites side by side (one colour plane each)
/// to inspect colour planes and shape rendering (1: all white, 2: reset)
///

#include SPRLIB.LIB

// ============================================================
// test pattern 1: B only (blue) - 16x16 filled
// ============================================================
ARRAY BYTE PAT_BLUE[] = {
	// B plane: all $FF
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,
	// R plane: all $00
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	// G plane: all $00
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00
};

// ============================================================
// test pattern 2: R only (red) - the top half of 16x16
// ============================================================
ARRAY BYTE PAT_RED[] = {
	// B plane: all $00
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	// R plane: $FF in the top 8 rows only
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,
	$FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	// G plane: all $00
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00
};

// ============================================================
// test pattern 3: G only (green) - 16x16 diamond
// ============================================================
ARRAY BYTE PAT_GREEN[] = {
	// B plane: all $00
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	// R plane: all $00
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	$00,$00,$00,$00,$00,$00,$00,$00,
	// G plane: diamond
	$01,$80, $03,$C0, $07,$E0, $0F,$F0,
	$1F,$F8, $3F,$FC, $7F,$FE, $FF,$FF,
	$FF,$FF, $7F,$FE, $3F,$FC, $1F,$F8,
	$0F,$F0, $07,$E0, $03,$C0, $01,$80
};

// ============================================================
// test pattern 4: white - diamond (all planes)
// ============================================================
ARRAY BYTE PAT_WHITE[] = {
	$01,$80, $03,$C0, $07,$E0, $0F,$F0,
	$1F,$F8, $3F,$FC, $7F,$FE, $FF,$FF,
	$FF,$FF, $7F,$FE, $3F,$FC, $1F,$F8,
	$0F,$F0, $07,$E0, $03,$C0, $01,$80,
	$01,$80, $03,$C0, $07,$E0, $0F,$F0,
	$1F,$F8, $3F,$FC, $7F,$FE, $FF,$FF,
	$FF,$FF, $7F,$FE, $3F,$FC, $1F,$F8,
	$0F,$F0, $07,$E0, $03,$C0, $01,$80,
	$01,$80, $03,$C0, $07,$E0, $0F,$F0,
	$1F,$F8, $3F,$FC, $7F,$FE, $FF,$FF,
	$FF,$FF, $7F,$FE, $3F,$FC, $1F,$F8,
	$0F,$F0, $07,$E0, $03,$C0, $01,$80
};

VSYNC_PROC()
{
}

MAIN()
VAR K;
{
	WIDTH(40);
	GRPSETUP();
	GRDISP(1);
	SPR_INIT();

	// sprite 0: filled blue (left)
	SPR_SET_PATTERN(0, PAT_BLUE);
	SPR_SET_POS(0, 4, 20);
	SPR_SET_SHOW(0, 1);

	// sprite 1: red top half (middle)
	SPR_SET_PATTERN(1, PAT_RED);
	SPR_SET_POS(1, 20, 20);
	SPR_SET_SHOW(1, 1);

	// sprite 2: green diamond (right)
	SPR_SET_PATTERN(2, PAT_GREEN);
	SPR_SET_POS(2, 36, 20);
	SPR_SET_SHOW(2, 1);

	LOOP
	{
		K = INKEY(0);

		// 1: switch all sprites to white diamonds
		IF K == '1' THEN
		{
			SPR_SET_PATTERN(0, PAT_WHITE);
			SPR_SET_PATTERN(1, PAT_WHITE);
			SPR_SET_PATTERN(2, PAT_WHITE);
		}

		// 2: restore original patterns
		IF K == '2' THEN
		{
			SPR_SET_PATTERN(0, PAT_BLUE);
			SPR_SET_PATTERN(1, PAT_RED);
			SPR_SET_PATTERN(2, PAT_GREEN);
		}

		VSYNC(2);
		SPR_UPDATE();
	}
}
