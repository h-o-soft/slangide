// MUSIC.SL - an Arkos Tracker song and sound effect, played by the
// Arkos Tracker AKM player (PSGAKM.BIN, built for E000H by the SLANG
// compiler project; MIT licence, see ARKOS.TXT).
// The player must sit at E000H, BGM.AKM at B000H and SE.AKX at C000H
// (the addresses they were built and exported for): the //#PAGE lines
// load them into pages 30-32 and the program copies them there.
// 1 2 3: the effect on channel A B C; P: pause / go on; SPACE: end.
//#PAGE 30 PSGAKM.BIN
//#PAGE 31 BGM.AKM
//#PAGE 32 SE.AKX
MACHINE ARKOS_INIT(0):$E000;          // TurboSound on, AY 1, silence
MACHINE ARKOS_BGM_PLAY(1):$E003;      // the song's address
MACHINE ARKOS_BGM_STOP(0):$E006;
MACHINE ARKOS_BGM_PAUSE(0):$E009;
MACHINE ARKOS_BGM_RESUME(0):$E00C;
MACHINE ARKOS_SFX_INIT(1):$E00F;      // the effects' address
MACHINE ARKOS_SFX_PLAY(2):$E012;      // effect number (1 on), channel (0-2)
MACHINE ARKOS_SFX_STOP(1):$E015;      // channel (0-2)
MACHINE ARKOS_PSG_PROC(0):$E018;      // once a frame
MACHINE ARKOS_PSG_END(0):$E01B;       // stop for good
CONST PLAYER = 2163, SONG = 196, EFFECTS = 49;   // the files' sizes
VAR K, LAST, PAUSED, OLD;

COPY(P, DST, N)                    // N bytes from the start of page P to DST
VAR I;
BEGIN
  OLD = ZXN_SET_BANK_8K(2, P);     // page P at 4000H
  FOR I = 0 TO N - 1 BEGIN MEM[DST + I] = MEM[$4000 + I]; END;
  ZXN_SET_BANK_8K(2, OLD);         // the screen again
END;

MAIN()
BEGIN
  COPY(30, $E000, PLAYER);
  COPY(31, $B000, SONG);
  COPY(32, $C000, EFFECTS);
  PRINT("ARKOS TRACKER MUSIC", /, /, "1 2 3: EFFECT ON A B C", /, "P: PAUSE / GO ON", /, "SPACE: END");
  ARKOS_INIT();
  ARKOS_SFX_INIT($C000);
  ARKOS_BGM_PLAY($B000);
  LAST = 0; PAUSED = 0;
  WHILE 1
  BEGIN
    ZXN_VSYNC();
    ARKOS_PSG_PROC();              // the song (and the effects) go on a frame
    K = INKEY(0);
    IF K != LAST THEN {            // once per press
      IF K == ' ' THEN EXIT;
      IF K >= '1' && K <= '3' THEN ARKOS_SFX_PLAY(1, K - '1');
      IF K == 'p' THEN {
        PAUSED = 1 - PAUSED;
        IF PAUSED THEN ARKOS_BGM_PAUSE() ELSE ARKOS_BGM_RESUME();
        LOCATE(0, 8); IF PAUSED THEN PRINT("PAUSED") ELSE PRINT("      ");
      }
    }
    LAST = K;
  END;
  ARKOS_PSG_END();
END;
