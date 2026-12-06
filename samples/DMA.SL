// DMA.SL - DMA_FILL and DMA_COPY (the Next's DMA) against MEMSET and MEMCPY.
// Each pair does the same work. The time is counted in raster lines (one line
// is 64 microseconds) and shown with how many times faster the DMA is:
// at 28MHz on the 6144 bytes of the screen's dots, at 3.5MHz on its 768
// bytes of colours. The copies read the ROM. Then DMA_COPY moves bytes
// within an array both ways (overlapping) and checks them. Press a key to end.
ARRAY W[7];                    // the times: 0-3 at 28MHz, 4-7 at 3.5MHz
ARRAY BYTE B[59];               // for the overlapping copies
VAR I, J, R, LINES;

// the raster line now: 0 is the top line of the screen's dots. The line is
// in two registers: read again if the high one changed meanwhile (255 to 256)
LINE()
VAR H, L;
BEGIN
  REPEAT BEGIN H = ZXN_READ_REG($1E); L = ZXN_READ_REG($1F); END UNTIL H == ZXN_READ_REG($1E);
  RETURN((H AND 1) * 256 + L);
END;

// the lines in one frame (50Hz or 60Hz, the machine's timing): the most
// seen before the count starts again
FRAME()
VAR L, M;
BEGIN
  ZXN_VSYNC();
  M = 0;
  REPEAT BEGIN L = LINE(); IF L > M THEN M = L; END UNTIL L < 100;
  RETURN(M + 1);
END;

// the lines one way takes, from just after the frame interrupt (in the
// border, below the screen's dots); past the last line the count starts at 0
TIME(K, A, N)
VAR T0, L;
BEGIN
  ZXN_VSYNC();
  ZXN_VSYNC();
  T0 = LINE();
  IF K == 0 THEN MEMSET(A, $55, N);
  IF K == 1 THEN DMA_FILL(A, $2A, N);
  IF K == 2 THEN MEMCPY(A, $0000, N);
  IF K == 3 THEN DMA_COPY(A, $0800, N);
  L = LINE();
  IF L < T0 THEN L = L + LINES;
  RETURN(L - T0);
END;

// the four times at CPU speed S on N bytes from A, into W[J] to W[J + 3]
MEASURE(S, A, N)
BEGIN
  SET_CPU_SPEED(S);
  FOR I = 0 TO 3 BEGIN W[J + I] = TIME(I, A, N); END;
  SET_CPU_SPEED(3);
END;

// one pair: the names, the two times, how many times faster
SHOW(OLD, NEW, A, B)
BEGIN
  IF B == 0 THEN B = 1;
  R = A * 10 / B;
  PRINT(!(OLD), A, " ", !(NEW), B, " X", R / 10, ".", R MOD 10, /);
END;

REPORT(TITLE)
BEGIN
  PRINT(/, !(TITLE), /);
  SHOW("MEMSET ", "DMA_FILL ", W[J], W[J + 1]);
  SHOW("MEMCPY ", "DMA_COPY ", W[J + 2], W[J + 3]);
END;

// DMA_COPY with the ranges overlapping: 1 if the bytes came out right
OVERLAP()
VAR K;
BEGIN
  FOR K = 0 TO 59 BEGIN B[K] = K; END;
  DMA_COPY(&B[2], &B[0], 50);              // to a later place: from the back
  FOR K = 0 TO 49 BEGIN IF B[K + 2] != K THEN RETURN(0); END;
  FOR K = 0 TO 59 BEGIN B[K] = K; END;
  DMA_COPY(&B[0], &B[3], 50);              // to an earlier place: from the front
  FOR K = 0 TO 49 BEGIN IF B[K] != K + 3 THEN RETURN(0); END;
  RETURN(1);
END;

MAIN()
BEGIN
  LINES = FRAME();
  J = 0; MEASURE(3, $4000, 6144);
  J = 4; MEASURE(0, $5800, 768);
  COLOR($38);
  CLS();
  PRINT("TIME IN RASTER LINES (64 US)", /);
  J = 0; REPORT("28MHZ, 6144 BYTES OF DOTS");
  J = 4; REPORT("3.5MHZ, 768 BYTES OF COLOURS");
  PRINT(/, "COPY CHECK: ");
  IF OVERLAP() THEN PRINT("OK", /) ELSE PRINT("NG", /);
  LOCATE(0, 23);
  PRINT("PRESS A KEY");
  I = INKEY(1);
END;
