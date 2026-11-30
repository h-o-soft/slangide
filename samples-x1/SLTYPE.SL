/*
SLTYPE.SL - File viewer utility (tests FOPEN/FGETC/FCLOSE)

Build a .COM file with ESC W and run it from LSX-Dodgers:
  SLTYPE file-name
*/
ORG	$100

main ()
var	c;
{
	if (fopen(0, $81, 0) != 0) {
		return;
	}
	while (1) {
		c = fgetc(0);
		if (c > $ff OR c == $1a) {
			exit;
		}
		^DE = c;
		^BC = 2;					// console output (_CONOUT)
		CALL(5);
	}
	fclose(0);
}
