// HELLO.SL - A simple first SLANG program for the MZ-2500 (slash).
// Compile it with ./slc HELLO.SL and run ./HELLO.OBJ.
VAR I;

MAIN()
BEGIN
  PRINT("HELLO, WORLD!", /);
  PRINT(/);
  FOR I = 1 TO 9
  BEGIN
    PRINT(I, " X ", I, " = ", I * I, /);
  END;
  PRINT("PRESS A KEY");
  I = INKEY(1);            // wait for a key
  RETURN 0;
END;
