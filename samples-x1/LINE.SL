// LINE.SL - Minimal X1 graphics sample: enable graphics and draw a white line.
MAIN()
BEGIN
  GRDISP(1);
  LINE(0, 0, 100, 50, 7);
  PRINT("LINE", /);
END;
