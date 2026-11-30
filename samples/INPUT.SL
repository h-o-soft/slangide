// INPUT.SL - Number guessing game. INPUT() reads a number at the cursor:
// DELETE erases a digit, ENTER submits the line. COLOR sets the print
// attribute, and the screen scrolls up at the bottom. Enter 0 to quit.
VAR SECRET, GUESS, TRIES;

MAIN()
BEGIN
  COLOR($38);                    // black on white
  CLS();
  PRINT("GUESS MY NUMBER, 1 TO 100.", /, "ENTER 0 TO QUIT.", /, /);
  SECRET = RND(100) + 1;
  TRIES = 0;
  LOOP
  BEGIN
    COLOR($38);
    PRINT("YOUR GUESS? ");
    GUESS = INPUT();
    IF ^CARRY THEN               // invalid number (or EDIT / BREAK)
    BEGIN
      COLOR($3A);                // red
      PRINT("TYPE A NUMBER.", /);
    END
    ELSE IF GUESS == 0 THEN EXIT
    ELSE
    BEGIN
      TRIES = TRIES + 1;
      COLOR($39);                // blue
      IF GUESS .<. SECRET THEN PRINT("HIGHER.", /)
      ELSE IF GUESS .>. SECRET THEN PRINT("LOWER.", /)
      ELSE
      BEGIN
        COLOR($3C);              // green
        PRINT("RIGHT, IN ", TRIES, " TRIES!", /, /);
        SECRET = RND(100) + 1;   // start a new round
        TRIES = 0;
      END;
    END;
  END;
  COLOR($38);
  PRINT("BYE.", /);
END;
