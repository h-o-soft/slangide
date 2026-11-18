// HELLO.SL - the first program.
// EXTEND R runs it. EXTEND W writes HELLO.NEX, which starts from the
// NextZXOS browser. The screen is 32 columns by 24 rows.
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
  I = INKEY(1);            // wait for a key (a NEX would end at once)
END;
