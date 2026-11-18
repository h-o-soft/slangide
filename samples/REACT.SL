// REACT.SL - how fast are you? The best score is kept in REACT.DAT.
// Press SPACE as soon as the star appears. The score is how many times
// the program looked at the keys before SPACE came: smaller is better.
CONST ESX_MODE_READ = $01;
CONST ESX_MODE_WRITE = $02;
CONST ESX_MODE_OPEN_EXIST = $00;
CONST ESX_MODE_CREAT_TRUNC = $0C;
VAR F, BEST, SCORE, I;

MAIN()
BEGIN
  // the best so far (none when the file is not there)
  BEST = 0;
  F = FOPEN("REACT.DAT", ESX_MODE_OPEN_EXIST OR ESX_MODE_READ);
  GETREG();                     // the flags into ^CARRY: 1 = not opened
  IF ^CARRY == 0 THEN { FREAD(F, &BEST, 2); FCLOSE(F); }

  PRINT("REACTION TEST", /, /);
  IF BEST THEN PRINT("BEST: ", BEST, /) ELSE PRINT("NO BEST YET", /);
  PRINT(/, "PRESS SPACE WHEN THE * APPEARS", /);
  WHILE INKEY(0) != 0 { }       // keys up first

  // wait for a while; SPACE now is too soon
  SCORE = 0;
  FOR I = 1 TO 20000 + RND(30000)
  BEGIN
    IF INKEY(0) == ' ' THEN { SCORE = 65535; EXIT; }
  END;
  IF SCORE THEN {
    PRINT(/, "TOO SOON!", /);
  } ELSE {
    LOCATE(16, 12);
    PRINT("*");
    WHILE INKEY(0) != ' ' && SCORE < 65000 { SCORE++; }
    LOCATE(0, 14);
    IF SCORE >= 65000 THEN PRINT("TOO SLOW!", /) ELSE PRINT("SCORE: ", SCORE, /);
    IF SCORE < 65000 && (BEST == 0 || SCORE < BEST) THEN {
      BEST = SCORE;
      F = FOPEN("REACT.DAT", ESX_MODE_CREAT_TRUNC OR ESX_MODE_WRITE);
      GETREG();
      IF ^CARRY == 0 THEN {
        FWRITE(F, &BEST, 2);
        FCLOSE(F);
        PRINT("A NEW BEST! SAVED.", /);
      }
    }
  }
  LOCATE(0, 23);
  PRINT("PRESS A KEY");
  WHILE INKEY(0) != 0 { }
  I = INKEY(1);
END;
