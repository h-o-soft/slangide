// SOUND.SL - Direct AY sound chip playback: background tune and SFX.
// Writing an AY register takes two steps: register number to port FFFDH,
// then value to port BFFDH. Channel A plays the melody, B the bass, C SFX.
// 1: laser, 2: explosion, 3: coin; SPACE: quit.
// Notes are numbered 1 (C3) to 36 (B5); 0 is a rest.

// tone periods for C5..B5 (1.75 MHz AY clock); lower octaves double the period
ARRAY BYTE TOP[11] = {209, 197, 186, 176, 166, 157, 148, 140, 132, 124, 117, 111};
// melody: note and duration in frames (50 Hz); 4 bars of 48 frames
ARRAY BYTE TUNE[27] = {13, 12, 17, 12, 20, 12, 17, 12,  18, 12, 22, 12, 20, 24,
                       17, 12, 20, 12, 25, 12, 24, 12,  22, 12, 20, 12, 13, 24};
ARRAY BYTE BASS[3] = {1, 6, 1, 8};       // one bass note per bar
VAR POS, LEFT, VA, BAR, FX, FT, FP, FV, KEY, LAST;

SND(R, V)                        // AY register R = V
BEGIN
  PORT[$FFFD] = R;
  PORT[$BFFD] = V;
END;

TONE(CH, N)                      // play note N on channel CH (0=A, 1=B, 2=C)
VAR P;
BEGIN
  P = TOP[(N - 1) MOD 12] << (2 - (N - 1) / 12);
  SND(CH * 2, LOW P);
  SND(CH * 2 + 1, HIGH P);
END;

MAIN()
BEGIN
  PORT[$FFFD] = $FF;             // select the first AY chip (the Next has three)
  SND(7, $38);                   // enable tone on A, B, C; disable noise
  SND(9, 8);                     // steady, quiet bass volume
  PRINT("AY SOUND", /, /, "1: LASER", /, "2: EXPLOSION", /, "3: COIN", /, /, "SPACE: QUIT");
  POS = 0; LEFT = 0; BAR = 0; FX = 0; LAST = 0;
  WHILE 1
  BEGIN
    ZXN_VSYNC();
    // update melody
    IF LEFT == 0 THEN {
      IF POS == 0 || POS == 8 || POS == 14 || POS == 22 THEN {
        TONE(1, BASS[BAR]);      // start of a new bar: advance bass note
        BAR = (BAR + 1) AND 3;
      }
      IF TUNE[POS] THEN { TONE(0, TUNE[POS]); VA = 13; } ELSE VA = 0;
      LEFT = TUNE[POS + 1];
      POS += 2;
      IF POS == 28 THEN POS = 0;
    }
    LEFT--;
    IF (LEFT AND 3) == 0 && VA > 6 THEN VA--;   // gentle note decay
    SND(8, VA);
    // poll keys (trigger once per press)
    KEY = INKEY(0);
    IF KEY == ' ' THEN EXIT;
    IF KEY != LAST && KEY >= '1' && KEY <= '3' THEN { FX = KEY - '0'; FT = 0; }
    LAST = KEY;
    // update sound effect on channel C
    IF FX == 1 THEN {            // laser: descending pitch
      FP = 40 + FT * 12; FV = 12;
      IF FT == 15 THEN FX = 0;
    }
    IF FX == 2 THEN {            // explosion: fading noise
      FP = 0; FV = 15 - FT / 2;
      SND(6, 31);
      IF FT == 30 THEN FX = 0;
    }
    IF FX == 3 THEN {            // coin: two-tone chime
      IF FT < 5 THEN FP = 140 ELSE FP = 105;
      FV = 13;
      IF FT == 15 THEN FX = 0;
    }
    IF FX == 0 THEN FV = 0;
    IF FX == 2 THEN SND(7, $1C) ELSE SND(7, $38);   // channel C: noise or tone
    SND(4, LOW FP); SND(5, HIGH FP);
    SND(10, FV);
    FT++;
  END;
  SND(8, 0); SND(9, 0); SND(10, 0);   // mute all channels
END;
