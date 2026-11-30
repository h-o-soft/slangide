// TONE.SL - Check whether the AY clock is 1.75 MHz or 1.7734 MHz.
// Plays tone period 249 on channel A: 1,750,000 / (16 x 249) = 439.3 Hz,
// or 1,773,400 / (16 x 249) = 445.1 Hz. Press any key to stop.
VAR K;

SND(R, V) BEGIN PORT[$FFFD] = R; PORT[$BFFD] = V; END;

MAIN()
BEGIN
  PRINT("AY CLOCK CHECK", /, /);
  PRINT("PLAYING A4 (TONE PERIOD 249).", /);
  PRINT("MEASURE IT WITH A TUNER:", /, /);
  PRINT("  439 HZ: THE AY IS 1.75MHZ", /);
  PRINT("  445 HZ: THE AY IS 1.7734MHZ", /, /);
  PRINT("(440 IS A4; 445 IS ABOUT", /, " 20 CENTS SHARP OF IT)", /, /);
  PRINT("PRESS A KEY TO STOP.");
  PORT[$FFFD] = $FF;             // select the first AY chip
  SND(7, $3E);                   // enable tone on channel A only
  SND(0, 249); SND(1, 0);        // period 249
  SND(8, 12);                    // volume
  K = INKEY(1);
  SND(8, 0);
END;
