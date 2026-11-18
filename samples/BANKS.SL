// BANKS.SL - 8K pages of memory through a window.
// Pages 30 to 55 are the program's (208K). ZXN_SET_BANK_8K(2, P) puts
// page P at 4000H-5FFFH (MMU2) and returns the page that was there.
// MMU2 is also the screen: put page 10 back before PRINT.
// In the IDE the pages keep their contents from one run to the next.
CONST WIN = $4000;             // the window: MMU2
CONST MAGIC = $5A17;           // marks page 30 as ours
VAR P, OLD, GOOD, RUNS;

MAIN()
BEGIN
  // the page number at the start and the end of pages 31-55
  OLD = ZXN_SET_BANK_8K(2, 31);
  FOR P = 31 TO 55
  BEGIN
    ZXN_SET_BANK_8K(2, P);
    MEM[WIN] = P;
    MEM[WIN + $1FFF] = P;
  END;
  // read them back
  GOOD = 0;
  FOR P = 31 TO 55
  BEGIN
    ZXN_SET_BANK_8K(2, P);
    IF MEM[WIN] == P && MEM[WIN + $1FFF] == P THEN GOOD++;
  END;
  // page 30: the runs so far
  ZXN_SET_BANK_8K(2, 30);
  IF MEMW[WIN] != MAGIC THEN { MEMW[WIN] = MAGIC; MEMW[WIN + 2] = 0; }
  MEMW[WIN + 2] = MEMW[WIN + 2] + 1;
  RUNS = MEMW[WIN + 2];
  ZXN_SET_BANK_8K(2, OLD);      // the screen again (page 10)

  PRINT("THE WINDOW HAD PAGE ", OLD, /);
  PRINT("PAGES 31-55: ", GOOD, " OF 25 OK", /);
  PRINT("RUNS: ", RUNS, /);
  LOCATE(0, 23);
  PRINT("PRESS A KEY");
  P = INKEY(1);
END;
