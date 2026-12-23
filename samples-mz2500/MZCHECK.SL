// slash4000: exercise inline Z80 and floating point in one program.
MACHINE TWICE(1):DOUBLE_HL;
VAR FLOAT X, FLOAT Y;
VAR N;

MAIN()
BEGIN
  N = TWICE(21);
  PRINT("ASM = ", N, /);
  X = N;
  Y = (X + 0.5) * 1.5 / 2.0;
  PRINT("FLOAT = ", FL$(Y), /);
  IF Y == 31.875 THEN PRINT("FLOAT PASS", /);
  PRINT("PRESS A KEY");
  N = INKEY(1);
  RETURN 0;
END;

#ASM
DOUBLE_HL:
  ADD HL,HL
  RET
#END
