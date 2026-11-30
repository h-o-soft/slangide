// MUSIC.SL - Play an Arkos Tracker song and sound effect using the AKM
// player (PSGAKM.BIN, built for E000H by the SLANG compiler project;
// MIT licence, see ARKOS.TXT).
// The player runs at E000H, BGM.AKM at B000H, and SE.AKX at C000H (the
// addresses they were built and exported for). The //#PAGE directives
// load them into pages 30-32 and the program copies them into place.
// 1/2/3: play SFX on channel A/B/C; P: pause / resume; SPACE: quit.
//#PAGE 30 PSGAKM.BIN
//#PAGE 31 BGM.AKM
//#PAGE 32 SE.AKX
MACHINE ARKOS_INIT(0):$E000;          // enable TurboSound, select AY 1, mute
MACHINE ARKOS_BGM_PLAY(1):$E003;      // song address
MACHINE ARKOS_BGM_STOP(0):$E006;
MACHINE ARKOS_BGM_PAUSE(0):$E009;
MACHINE ARKOS_BGM_RESUME(0):$E00C;
MACHINE ARKOS_SFX_INIT(1):$E00F;      // SFX bank address
MACHINE ARKOS_SFX_PLAY(2):$E012;      // effect number (1..), channel (0-2)
MACHINE ARKOS_SFX_STOP(1):$E015;      // channel (0-2)
MACHINE ARKOS_PSG_PROC(0):$E018;      // call once per frame
MACHINE ARKOS_PSG_END(0):$E01B;       // stop and mute
CONST PLAYER = 2163, SONG = 196, EFFECTS = 49;   // file sizes in bytes
VAR K, LAST, PAUSED, OLD;

COPY(P, DST, N)                    // copy N bytes from the start of page P to DST
VAR I;
BEGIN
  OLD = ZXN_SET_BANK_8K(2, P);     // map page P at 4000H
  FOR I = 0 TO N - 1 BEGIN MEM[DST + I] = MEM[$4000 + I]; END;
  ZXN_SET_BANK_8K(2, OLD);         // restore the ULA screen
END;

MAIN()
BEGIN
  COPY(30, $E000, PLAYER);
  COPY(31, $B000, SONG);
  COPY(32, $C000, EFFECTS);
  PRINT("ARKOS TRACKER MUSIC", /, /, "1/2/3: EFFECT ON A/B/C", /, "P: PAUSE / RESUME", /, "SPACE: QUIT");
  ARKOS_INIT();
  ARKOS_SFX_INIT($C000);
  ARKOS_BGM_PLAY($B000);
  LAST = 0; PAUSED = 0;
  WHILE 1
  BEGIN
    ZXN_VSYNC();
    ARKOS_PSG_PROC();              // advance music and SFX by one frame
    K = INKEY(0);
    IF K != LAST THEN {            // trigger once per keypress
      IF K == ' ' THEN EXIT;
      IF K >= '1' && K <= '3' THEN ARKOS_SFX_PLAY(1, K - '1');
      IF K == 'p' || K == 'P' THEN {
        PAUSED = 1 - PAUSED;
        IF PAUSED THEN ARKOS_BGM_PAUSE() ELSE ARKOS_BGM_RESUME();
        LOCATE(0, 8); IF PAUSED THEN PRINT("PAUSED") ELSE PRINT("      ");
      }
    }
    LAST = K;
  END;
  ARKOS_PSG_END();
END;
