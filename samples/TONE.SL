// TONE.SL - is the AY clock 1.75MHz or 1.7734MHz? Hold one tone, measure it.
// Channel A plays tone period 249: 1,750,000 / (16 x 249) = 439.3Hz,
// or 1,773,400 / (16 x 249) = 445.1Hz. A key stops it.
VAR K;

SND(R, V) BEGIN PORT[$FFFD] = R; PORT[$BFFD] = V; END;

MAIN()
BEGIN
  PRINT("AY CLOCK CHECK", /, /);
  PRINT("PLAYING A4 (TONE PERIOD 249).", /);
  PRINT("MEASURE IT WITH A TUNER:", /, /);
  PRINT("  439 HZ: THE AY IS 1.75MHZ", /);
  PRINT("  445 HZ: THE AY IS 1.7734MHZ", /, /);
  PRINT("(440 IS A4; 445 IS ABOUT", /, " 23 CENTS SHARP OF IT)", /, /);
  PRINT("PRESS A KEY TO STOP.");
  PORT[$FFFD] = $FF;             // the first AY
  SND(7, $3E);                   // only the tone of channel A
  SND(0, 249); SND(1, 0);        // period 249
  SND(8, 12);                    // volume
  K = INKEY(1);
  SND(8, 0);
END;
