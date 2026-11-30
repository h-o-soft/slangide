// BANKS.SL - Accessing 8K memory pages through MMU2.
// Pages 30 to 55 (208K) are available to user programs. ZXN_SET_BANK_8K(2, P)
// maps page P at 4000H-5FFFH (MMU2) and returns the previous page number.
// MMU2 also holds the ULA screen, so restore page 10 before calling PRINT.
// In the IDE, page contents persist across runs.
CONST WIN = $4000;             // MMU2 window address
CONST MAGIC = $5A17;           // signature marking page 30 as initialized
VAR P, OLD, GOOD, RUNS;

MAIN()
BEGIN
  // write the page number to the first and last byte of pages 31-55
  OLD = ZXN_SET_BANK_8K(2, 31);
  FOR P = 31 TO 55
  BEGIN
    ZXN_SET_BANK_8K(2, P);
    MEM[WIN] = P;
    MEM[WIN + $1FFF] = P;
  END;
  // verify pages 31-55
  GOOD = 0;
  FOR P = 31 TO 55
  BEGIN
    ZXN_SET_BANK_8K(2, P);
    IF MEM[WIN] == P && MEM[WIN + $1FFF] == P THEN GOOD++;
  END;
  // page 30: count how many times this program has run
  ZXN_SET_BANK_8K(2, 30);
  IF MEMW[WIN] != MAGIC THEN { MEMW[WIN] = MAGIC; MEMW[WIN + 2] = 0; }
  MEMW[WIN + 2] = MEMW[WIN + 2] + 1;
  RUNS = MEMW[WIN + 2];
  ZXN_SET_BANK_8K(2, OLD);      // restore the ULA screen (page 10)

  PRINT("PREVIOUS MMU2 PAGE: ", OLD, /);
  PRINT("PAGES 31-55: ", GOOD, " OF 25 OK", /);
  PRINT("RUNS: ", RUNS, /);
  LOCATE(0, 23);
  PRINT("PRESS A KEY");
  P = INKEY(1);
END;
