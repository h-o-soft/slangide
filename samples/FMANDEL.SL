// FMANDEL.SL - Mandelbrot set using FLOAT (from the SLANG examples).
// Draws 32 x 24 characters: 0-9 and A-F show the iteration count before
// the point escapes; a space stays inside the set.
VAR X, Y, I;
VAR FLOAT FX, FLOAT FY, FLOAT CA, FLOAT CB;
VAR FLOAT A, FLOAT B, FLOAT T;

MAIN()
BEGIN
  FOR Y = 0 TO 23
  {
    LOCATE(0, Y);
    FOR X = 0 TO 31
    {
      FX = X - 22;
      FY = Y - 12;
      CA = FX * 0.09;            // -1.98 .. 0.81
      CB = FY * 0.1;             // -1.2 .. 1.1
      A = CA;
      B = CB;
      FOR I = 0 TO 15
      {
        T = A*A - B*B + CA;
        B = 2.0*A*B + CB;
        A = T;
        IF (A*A + B*B) > 4.0 THEN EXIT;
      }
      IF I <= 15 {
        IF I > 9 THEN I = I + 7;
        PRINT(CHR$(48+I));
      } ELSE {
        PRINT(" ");
      }
    }
  }
  I = INKEY(1);              // wait for a keypress
END;
