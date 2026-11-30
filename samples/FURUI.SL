// FURUI.SL - Sieve of Eratosthenes up to 10000 (from the SLANG examples).
// Displays the primes below 400 on one screen using LOCATE, then prints
// the total number of primes up to 10000.
CONST MAX = 10000;

WORK $A000;                  // NT (10K) does not fit in default WORK (D000H-DBFFH)

VAR I, P, N;
ARRAY BYTE NT[MAX];          // 1 = composite (not prime)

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
      IF I < 400 {               // 8 per row, 4 columns each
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
