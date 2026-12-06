// STARS.SL - Stars bouncing around the screen (from the SLANG examples).
// A: fewer stars, D: more stars, SPACE: quit.
// The text screen is 32 x 24 characters.
CONST NUM = 100;
CONST WD = 32;                 // columns
CONST HT = 24;                 // rows

VAR CNT;
VAR I, J, IDX;
VAR KEY;
ARRAY STARS[NUM*4-1];          // x, y (8.8 fixed point), dx, dy

MAIN()
BEGIN
  INITSTARS();
  CNT = 1;
  KEY = 0;
  WHILE KEY != ' '
  {
    KEY = INKEY(0);             // currently pressed key (0 = none)
    IF KEY >= 'a' && KEY <= 'z' THEN KEY = KEY - 32;   // a-z to uppercase
    IF KEY == 'A' && CNT > 1 THEN {
      CNT--;                     // erase the removed star
      LOCATE(HIGH STARS[CNT*4], HIGH STARS[CNT*4+1]);
      PRINT(" ");
    }
    IF KEY == 'D' && CNT < NUM-1 THEN CNT++;
    LOCATE(0, 0);
    PRINT(%(CNT), "  ");

    FOR I = 0 TO CNT-1
    {
      IDX = I*4;
      LOCATE(HIGH STARS[IDX], HIGH STARS[IDX+1]);
      PRINT(" ");
      STARS[IDX] += STARS[IDX+2];
      STARS[IDX+1] += STARS[IDX+3];
      LOCATE(HIGH STARS[IDX], HIGH STARS[IDX+1]);
      PRINT("*");
      IF (HIGH STARS[IDX] <= 0) || (HIGH STARS[IDX] >= WD-1) THEN
        STARS[IDX+2] = -STARS[IDX+2];
      IF (HIGH STARS[IDX+1] <= 1) || (HIGH STARS[IDX+1] >= HT-1) THEN
        STARS[IDX+3] = -STARS[IDX+3];
    }
  }
END;

// initialize star positions and velocities
INITSTARS()
BEGIN
  FOR I = 0 TO NUM-1
  {
    IDX = I*4;
    STARS[IDX]   = (1+RND(WD-3)) << 8;
    STARS[IDX+1] = (2+RND(HT-4)) << 8;
    J = 32 + RND(64);
    IF RND(2) == 0 THEN J = -J;   // RND(n) returns 0 .. n-1
    STARS[IDX+2] = J;
    J = 32 + RND(64);
    IF RND(2) == 0 THEN J = -J;   // RND(n) returns 0 .. n-1
    STARS[IDX+3] = J;
  }
END;
