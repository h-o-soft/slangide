// FURUI.SL - the sieve of Eratosthenes up to 10000 (from the SLANG
// examples). The text screen does not scroll, so it shows the primes
// below 400 and then how many there are up to 10000.
CONST MAX = 10000;

WORK $A000;                  // NT (10K) does not fit in D000H-DBFFH

VAR I, P, N;
ARRAY BYTE NT[MAX];          // 1: not a prime

MAIN()
{
  FOR I = 0 TO MAX { NT[I] = 0; }
  P = 2;
  WHILE P*P <= MAX
  {
    IF NT[P] == 0 {
      I = P*P;
      WHILE I <= MAX { NT[I] = 1; I = I + P; }
    }
    P++;
  }
  N = 0;
  FOR I = 2 TO MAX
  {
    IF NT[I] == 0 {
      IF I < 400 {               // 8 to a row, 4 columns each
        LOCATE((N MOD 8) * 4, N / 8);
        PRINT(I);
      }
      N++;
    }
  }
  LOCATE(0, 21);
  PRINT("PRIMES UP TO ", MAX, ": ", N, /);
  PRINT("PRESS A KEY");
  I = INKEY(1);
}
