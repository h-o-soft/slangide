///
/// UITEST.SL - UILIB static HUD demo
///
/// Demonstrates UI_PUTS, UI_FILL, and UI_BOX (strings in STRINGS.SL).
/// Displays a static screen in an infinite loop; press SHIFT+BREAK or CTRL+C to exit.
///

#include UILIB.LIB
#include "strings.sl"

MAIN()
{
	WIDTH(40);
	GRPSETUP();
	GRDISP(1);
	GRCLS();

	// UILIB-only demo (no SPR_INIT); clearing GVRAM first makes the
	// background easier to see.
	// (When using SPRLIB too, call SPR_INIT() here.)

	// title (white)
	UI_SET_COLOR(7);
	UI_AT(15, 1);
	UI_PUTS(MSG_TITLE);

	// HELLO UI (green)
	UI_SET_COLOR(4);
	UI_AT(15, 4);
	UI_PUTS(MSG_HELLO);

	// score frame (cyan = B+G)
	UI_SET_COLOR(5);
	UI_AT(3, 10);
	UI_BOX(15, 4);

	// inside the frame: label + number (white)
	UI_SET_COLOR(7);
	UI_AT(5, 11);
	UI_PUTS(MSG_SCORE);
	UI_AT(10, 11);
	UI_PUTC('1');
	UI_PUTC('2');
	UI_PUTC('3');
	UI_PUTC('4');
	UI_PUTC('5');

	UI_AT(5, 12);
	UI_PUTS(MSG_POWER);
	UI_AT(10, 12);
	UI_PUTC('7');
	UI_PUTC('7');

	// FILL check (a long red bar)
	UI_SET_COLOR(2);
	UI_AT(0, 16);
	UI_FILL(40, 1);

	// message at the bottom (yellow = R+G)
	UI_SET_COLOR(6);
	UI_AT(13, 22);
	UI_PUTS(MSG_PRESS);

	LOOP {}
}
