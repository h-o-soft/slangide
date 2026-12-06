// PCM.SL - Sampled sounds (PCM) through the Next's DAC, with the AY.
// The sounds are 8-bit unsigned mono (80H = silence), put into 8K pages
// before the start with //#PAGE (they were made by tools/pcmsynth.py).
// PCM_PLAY(page, len, hz) plays one once and returns at once; the DMA sends
// it in the background. PCM_UPDATE() must go once a frame (it copies the
// next part from the pages; 1 while a sound plays). PCM_LOOP plays one over
// and over (256 bytes or more) until PCM_STOP(). One PCM sound at a time;
// the AY plays along.
// 1: explosion, 2: laser, 3: coin, 4: engine (loop) on/off,
// 5: AY tone on/off, SPACE: quit.
//#PAGE 30 BOOM.PCM
//#PAGE 32 LASER.PCM
//#PAGE 33 COIN.PCM
//#PAGE 34 ENGINE.PCM
VAR KEY, LAST, ENGINE, AY, NOW, SHOWN;

SND(R, V)                        // AY register R = V
BEGIN
  PORT[$FFFD] = R;
  PORT[$BFFD] = V;
END;

MAIN()
BEGIN
  COLOR($47);                    // white on black (a stand-alone NEX may start black on black)
  CLS();
  PRINT("PCM SOUND", /, /, "1: EXPLOSION", /, "2: LASER", /, "3: COIN", /,
        "4: ENGINE (LOOP) ON/OFF", /, "5: AY TONE ON/OFF", /, /, "SPACE: QUIT", /);
  PORT[$FFFD] = $FF;             // the first AY chip
  SND(7, $3E);                   // tone on channel A only
  SND(0, 249); SND(1, 0);        // 440 Hz (1,750,000 / (16 x 249))
  SND(8, 0);                     // silent until 5
  LAST = 0; ENGINE = 0; AY = 0; SHOWN = 2;
  WHILE 1
  BEGIN
    ZXN_VSYNC();
    NOW = PCM_UPDATE();          // once a frame: 1 while a sound plays
    IF NOW != SHOWN THEN {
      LOCATE(0, 11);
      IF NOW THEN PRINT("PLAYING") ELSE PRINT("       ");
      SHOWN = NOW;
    }
    KEY = INKEY(0);
    IF KEY == ' ' THEN EXIT;
    IF KEY != LAST THEN {        // once a press
      IF KEY == '1' THEN { PCM_PLAY(30, 11025, 11025); ENGINE = 0; }   // over pages 30 and 31
      IF KEY == '2' THEN { PCM_PLAY(32, 4410, 11025); ENGINE = 0; }
      IF KEY == '3' THEN { PCM_PLAY(33, 4961, 11025); ENGINE = 0; }
      IF KEY == '4' THEN {
        ENGINE = 1 - ENGINE;
        IF ENGINE THEN PCM_LOOP(34, 4000, 8000) ELSE PCM_STOP();
      }
      IF KEY == '5' THEN { AY = 1 - AY; SND(8, AY * 10); }
    }
    LAST = KEY;
  END;
  PCM_STOP();                    // (a NEX made by slangc would play a loop on after the end)
  SND(8, 0);
END;
