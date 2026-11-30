// HELLO.SL - A simple first SLANG program.
// Press EXTEND R to run it, or EXTEND W to write HELLO.NEX for the
// NextZXOS browser. The text screen is 32 columns by 24 rows.
VAR I;

MAIN()
BEGIN
  PRINT("HELLO, WORLD!", /);
  PRINT(/);
  FOR I = 1 TO 9
  BEGIN
    PRINT(I, " X ", I, " = ", I * I, /);
  END;
  LOCATE(0, 23);
  PRINT("PRESS A KEY");
  I = INKEY(1);            // wait for a key (otherwise a standalone NEX exits immediately)
END;
