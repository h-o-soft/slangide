// REACT.SL - Reaction time test; saves the best score to REACT.DAT.
// Press SPACE as soon as the '*' appears. The score counts key-poll
// iterations until SPACE is pressed (lower is better).
CONST ESX_MODE_READ = $01;
CONST ESX_MODE_WRITE = $02;
CONST ESX_MODE_OPEN_EXIST = $00;
CONST ESX_MODE_CREAT_TRUNC = $0C;
VAR F, BEST, SCORE, I;

MAIN()
BEGIN
  // load previous best score (0 if the file does not exist)
  BEST = 0;
  F = FOPEN("REACT.DAT", ESX_MODE_OPEN_EXIST OR ESX_MODE_READ);
  GETREG();                     // read flags into ^CARRY (1 = open failed)
  IF ^CARRY == 0 THEN { FREAD(F, &BEST, 2); FCLOSE(F); }

  PRINT("REACTION TEST", /, /);
  IF BEST THEN PRINT("BEST: ", BEST, /) ELSE PRINT("NO BEST YET", /);
  PRINT(/, "PRESS SPACE WHEN THE * APPEARS", /);
  WHILE INKEY(0) != 0 { }       // wait until all keys are released

  // random delay; pressing SPACE early is a false start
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
        PRINT("NEW BEST! SAVED.", /);
      }
    }
  }
  LOCATE(0, 23);
  PRINT("PRESS A KEY");
  WHILE INKEY(0) != 0 { }
  I = INKEY(1);
END;
