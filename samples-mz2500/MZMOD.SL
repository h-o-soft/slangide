// Two independent 8 KiB modules share the C000H window.
VAR TOTAL, R, K;

MAIN()
BEGIN
  TOTAL = 10;
  MZ_MODULE(0);
  R = FIRST(2);
  PRINT("FIRST=", R, /);
  MZ_MODULE(1);
  R = SECOND(3);
  PRINT("SECOND=", R, /);
  MZ_MODULE(0);
  R = FIRST(5);
  PRINT("AGAIN=", R, " TOTAL=", TOTAL, /);
  PRINT("PRESS A KEY");
  K = INKEY(1);
  RETURN 0;
END;

#MODULE $C000 PAGE 0
VAR COUNT;
FIRST(X)
BEGIN
  COUNT++;
  TOTAL = TOTAL + X;
  RETURN COUNT;
END;
#END

#MODULE $C000 PAGE 1
VAR OTHER;
SECOND(X)
BEGIN
  OTHER = OTHER + X;
  TOTAL = TOTAL * X;
  RETURN OTHER;
END;
#END
