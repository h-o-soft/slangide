// MUSIC.SL - Play an Arkos Tracker song and sound effect on the X1's PSG,
// using the Arkos Tracker AKM player (PSGAKM.BIN: the SLANG compiler
// project's X1 player, assembled for 8000H; MIT licence, see ARKOS.TXT).
// The player runs at 8000H, BGM.AKM at B000H, and SE.AKX at C000H (the
// addresses they were built and exported for); the program loads the
// three files from the current folder.
// The player is called once per frame (ARKOS_INIT(0): no CTC interrupt).
// 1/2/3: play SFX on channel A/B/C; P: pause / resume; SPACE: quit.
MACHINE ARKOS_INIT(1):$8000;          // 0: no CTC, called once per frame
MACHINE ARKOS_BGM_PLAY(1):$8003;      // song address
MACHINE ARKOS_BGM_RESUME(0):$800C;
MACHINE ARKOS_SFX_INIT(1):$800F;      // SFX bank address
MACHINE ARKOS_SFX_PLAY(1):$8012;      // effect number (1..) + channel (0-2) * 256
MACHINE ARKOS_SFX_STOP(1):$8015;      // channel (0-2)
MACHINE ARKOS_PSG_PROC(0):$8018;      // call once per frame
CONST PLAYER = 2301, SONG = 196, EFFECTS = 49;   // file sizes in bytes
VAR K, LAST, PAUSED;

LOAD(F, NAME, ADR, N)              // load NAME to ADR using file number F; returns 1
VAR R;                             // if all N bytes were read. Each file uses its own F:
                                   // after FREAD, LSX would search the root folder if
                                   // the same file number were reopened
BEGIN
  IF FOPEN(F, NAME, 0) != 0 THEN RETURN 0;
  R = FREAD(F, ADR, N);
  FCLOSE(F);
  RETURN R == N;
END;

// Pause (8009H) and stop (801BH) silence the PSG by pointing SP at an
// internal table, so interrupts must be disabled during the call (as the
// player does each frame). They leave mixer register 7 at BFH (joystick
// port B as output), so restore both joystick ports to input (3FH).
ARKOS_BGM_PAUSE()
BEGIN
#ASM
 DI
 CALL $8009
 EI
#END
  PORT[$1C00] = 7; PORT[$1B00] = $3F;
END;

ARKOS_PSG_END()                    // stop and mute
BEGIN
#ASM
 DI
 CALL $801B
 EI
#END
  PORT[$1C00] = 7; PORT[$1B00] = $3F;
END;

// programs using VSYNC must define VSYNC_PROC(), called every frame
VSYNC_PROC()
BEGIN
END;

MAIN()
BEGIN
  IF LOAD(0, "PSGAKM.BIN", $8000, PLAYER) == 0 || LOAD(1, "BGM.AKM", $B000, SONG) == 0
     || LOAD(2, "SE.AKX", $C000, EFFECTS) == 0 THEN {
    PRINT("PSGAKM.BIN, BGM.AKM AND SE.AKX MUST BE IN THIS FOLDER.", /);
    RETURN;
  }
  PRINT("ARKOS TRACKER MUSIC", /, /, "1/2/3: EFFECT ON A/B/C", /, "P: PAUSE / RESUME", /, "SPACE: QUIT", /);
  ARKOS_INIT(0);
  ARKOS_SFX_INIT($C000);
  ARKOS_BGM_PLAY($B000);
  LAST = 0; PAUSED = 0;
  WHILE 1
  BEGIN
    VSYNC(1);
    ARKOS_PSG_PROC();              // advance music and SFX by one frame
    PORT[$1C00] = 7;               // keep mixer bits as set by player, with joystick
    PORT[$1B00] = PORT[$1B00] & $3F;   // ports A and B as input (SFX may set port B)
    K = INKEY(0);
    IF K != LAST THEN {            // trigger once per keypress
      IF K == ' ' THEN EXIT;
      IF K >= '1' && K <= '3' THEN ARKOS_SFX_PLAY(1 + (K - '1') * 256);
      IF K == 'p' || K == 'P' THEN {
        PAUSED = 1 - PAUSED;
        IF PAUSED THEN ARKOS_BGM_PAUSE() ELSE ARKOS_BGM_RESUME();
        LOCATE(0, 7); IF PAUSED THEN PRINT("PAUSED") ELSE PRINT("      ");
      }
    }
    LAST = K;
  END;
  ARKOS_PSG_END();
END;
