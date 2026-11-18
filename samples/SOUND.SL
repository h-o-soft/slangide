// SOUND.SL - the AY sound chip, played directly: a tune and effects.
// An AY register is written in two steps: its number to port FFFDH, then
// the value to BFFDH. Channel A plays the tune, B the bass, C the effects.
// 1: laser, 2: explosion, 3: coin; SPACE ends.
// Notes are numbered 1 (C3) to 36 (B5); 0 is a rest.

// tone periods of C5..B5 (the AY runs at 1.75MHz); lower octaves double
ARRAY BYTE TOP[11] = {209, 197, 186, 176, 166, 157, 148, 140, 132, 124, 117, 111};
// the tune: note, frames (50 a second); 4 bars of 48 frames
ARRAY BYTE TUNE[27] = {13, 12, 17, 12, 20, 12, 17, 12,  18, 12, 22, 12, 20, 24,
                       17, 12, 20, 12, 25, 12, 24, 12,  22, 12, 20, 12, 13, 24};
ARRAY BYTE BASS[3] = {1, 6, 1, 8};       // a note a bar
VAR POS, LEFT, VA, BAR, FX, FT, FP, FV, KEY, LAST;

SND(R, V)                        // AY register R = V
BEGIN
  PORT[$FFFD] = R;
  PORT[$BFFD] = V;
END;

TONE(CH, N)                      // channel CH (0 A, 1 B, 2 C) plays note N
VAR P;
BEGIN
  P = TOP[(N - 1) MOD 12] << (2 - (N - 1) / 12);
  SND(CH * 2, LOW P);
  SND(CH * 2 + 1, HIGH P);
END;

MAIN()
BEGIN
  PORT[$FFFD] = $FF;             // the first AY (the Next has three)
  SND(7, $38);                   // tones on A, B, C; no noise
  SND(9, 8);                     // the bass: quiet, steady
  PRINT("AY SOUND", /, /, "1: LASER", /, "2: EXPLOSION", /, "3: COIN", /, /, "SPACE: END");
  POS = 0; LEFT = 0; BAR = 0; FX = 0; LAST = 0;
  WHILE 1
  BEGIN
    ZXN_VSYNC();
    // the tune
    IF LEFT == 0 THEN {
      IF POS == 0 || POS == 8 || POS == 14 || POS == 22 THEN {
        TONE(1, BASS[BAR]);      // a new bar: the next bass note
        BAR = (BAR + 1) AND 3;
      }
      IF TUNE[POS] THEN { TONE(0, TUNE[POS]); VA = 13; } ELSE VA = 0;
      LEFT = TUNE[POS + 1];
      POS += 2;
      IF POS == 28 THEN POS = 0;
    }
    LEFT--;
    IF (LEFT AND 3) == 0 && VA > 6 THEN VA--;   // the note fades a little
    SND(8, VA);
    // the keys (once per press)
    KEY = INKEY(0);
    IF KEY == ' ' THEN EXIT;
    IF KEY != LAST && KEY >= '1' && KEY <= '3' THEN { FX = KEY - '0'; FT = 0; }
    LAST = KEY;
    // the effect on channel C
    IF FX == 1 THEN {            // laser: the pitch falls
      FP = 40 + FT * 12; FV = 12;
      IF FT == 15 THEN FX = 0;
    }
    IF FX == 2 THEN {            // explosion: noise that dies away
      FP = 0; FV = 15 - FT / 2;
      SND(6, 31);
      IF FT == 30 THEN FX = 0;
    }
    IF FX == 3 THEN {            // coin: two short notes
      IF FT < 5 THEN FP = 140 ELSE FP = 105;
      FV = 13;
      IF FT == 15 THEN FX = 0;
    }
    IF FX == 0 THEN FV = 0;
    IF FX == 2 THEN SND(7, $1C) ELSE SND(7, $38);   // C: noise or tone
    SND(4, LOW FP); SND(5, HIGH FP);
    SND(10, FV);
    FT++;
  END;
  SND(8, 0); SND(9, 0); SND(10, 0);   // silence
END;
