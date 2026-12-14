// NEXTDAW.SL - Play a song made with NextDAW Pro (a music program for the
// ZX Spectrum Next, sold by its author). AY songs only (no sampled sound).
// NextDAW Pro's files are not included: put these beside this program
// (manual/library.md, "NextDAW Pro" says which files of NextDAW Pro):
//   NDPLAY.BIN   the replayer built for 6000H (MMU3)
//   NDPWORK.BIN  its work page, built for 6000H as well
//   SONG.ND2     your song (NextDAW Pro: File > Export Song)
//   SFX.NFX      your sound effects (Patch Editor: File > Export SFX), if
//                you have them. They play on the third AY (AY3): the song
//                must have AY3 enabled (Project Settings), or they are silent.
// They are read into pages 40, 41, 42-55 and 38-39 with FREADPAGE as it starts.
// The part from "NextDAW Pro glue" to the end of its #ASM is what your
// own program needs: copy it as it is.
// P: play from the start, S: stop (the notes fade), C: cut (silence at
// once), R: resume, 0-9: sound effect 0-9, SPACE: quit.

// ---- NextDAW Pro glue ----
// The replayer runs at 6000H, reads the song through 0000H-3FFFH and keeps
// a spare slot at 4000H: during each call MMU0-3 hold its pages and
// interrupts are off. NDP_CALL puts MMU0-3 and the interrupt state back.
// The sound effects use entries 8-10, which the replayer's notes do not
// list (NextDAW Pro's BASIC driver uses them): another version of the
// replayer may change them.
MACHINE NDP_CALL(3):NDP_CALL_ASM;  // entry (0-10), DE and HL for the replayer
VAR NDP_RP, NDP_READY, NDP_SONG;   // NDP_SONG: 0 no song yet, 1 playing (or fading), 2 cut
VAR NDP_FX;                        // 1: sound effects set
ARRAY BYTE NDP_ARGS[10], NDP_PT[1], NDP_FT[1];

NDP_INIT(RP, WP)                   // replayer in page RP, its work page WP
VAR I;
BEGIN
  NDP_ARGS[0] = 3;                 // the replayer's slot: MMU3
  NDP_ARGS[1] = 0;                 // the song's two slots: MMU0 and MMU1
  NDP_ARGS[2] = 2;                 // the spare slot: MMU2
  NDP_ARGS[3] = WP;
  NDP_ARGS[4] = 7;                 // (the sampled sound's slot: not used)
  FOR I = 5 TO 10 BEGIN NDP_ARGS[I] = 0; END;   // no sampled sound
  NDP_RP = RP;
  NDP_READY = 1;
  NDP_SONG = 0;
  NDP_FX = 0;                      // (it stops the sound effects: set them again)
  NDP_CALL(7, 0, NDP_ARGS);
END;

NDP_PLAY(PG)                       // the song in pages PG, PG + 1, ...: from its start
BEGIN
  IF NDP_READY == 0 THEN RETURN;
  NDP_PT[0] = PG;                  // first page, 0: the pages follow on
  NDP_PT[1] = 0;
  NDP_CALL(0, NDP_PT, 0);
  NDP_CALL(2, 0, 0);
  NDP_SONG = 1;
END;

// Sound effects (an .NFX file) in pages PG, PG + 1, ...: after NDP_INIT.
NDP_SFXBANK(PG)
BEGIN
  IF NDP_READY == 0 THEN RETURN;
  NDP_FT[0] = PG;                  // first page, 0: the pages follow on
  NDP_FT[1] = 0;
  NDP_CALL(8, 0, NDP_FT);          // (the glue gives C = 0: the first set)
  NDP_FX = 1;
END;
NDP_SFX(N) BEGIN IF NDP_FX THEN NDP_CALL(9, 0, N); END;   // effect N (0, 1, ...)

// These do nothing until NDP_PLAY has given a song. After a cut, the
// replayer's update would sound its last notes again: NDP_UPDATE does
// nothing until NDP_RESUME or NDP_PLAY.
NDP_STOP() BEGIN IF NDP_SONG THEN NDP_CALL(3, 0, 0); END;     // the notes fade
NDP_CUT()                          // silence at once
BEGIN
  IF NDP_SONG THEN { NDP_CALL(4, 0, 0); NDP_SONG = 2; }
END;
NDP_RESUME()
BEGIN
  IF NDP_SONG THEN { NDP_CALL(2, 0, 0); NDP_SONG = 1; }
END;
NDP_UPDATE()                       // once a frame
BEGIN
  IF NDP_SONG == 1 THEN {
    IF NDP_FX THEN NDP_CALL(10, 0, 0);   // the effects, then the song (it sends both to the AYs)
    NDP_CALL(1, 0, 0);
  }
END;

#ASM
; HL = entry, DE = DE for the replayer, BC = HL for it; A and C are 0
; for it. The jump table is at 6000H (3 bytes an entry). IX and IY are kept (the replayer may change
; them), and so are MMU0-3 (it leaves its own pages there).
NDP_CALL_ASM:
 PUSH IX
 PUSH IY
 LD A,L
 ADD A,A
 ADD A,L
 LD L,A
 LD H,060H
 PUSH HL
 POP IX                 ; 6000H + 3 * entry
 LD H,B
 LD L,C
 LD A,I                 ; P/V: the interrupts were on
 JP PE,NDP_ION
 LD A,I                 ; (an NMOS Z80 interrupted here reads 0: read again)
NDP_ION:
 DI
 PUSH AF
 PUSH HL
 PUSH DE
 LD HL,NDP_MMU
 LD BC,0243BH
 LD D,050H
NDP_SAVE:
 OUT (C),D              ; MMU0-3 (NextReg 50H-53H)
 INC B
 IN A,(C)
 DEC B
 LD (HL),A
 INC HL
 INC D
 LD A,D
 CP 054H
 JR NZ,NDP_SAVE
 LD A,053H              ; the replayer's page at MMU3
 OUT (C),A
 INC B
 LD A,(_V_NDP_RP)
 OUT (C),A
 POP DE
 POP HL
 XOR A
 LD C,A
 CALL NDP_GO
 LD HL,NDP_MMU
 LD BC,0243BH
 LD D,050H
NDP_BACK:
 OUT (C),D
 INC B
 LD A,(HL)
 OUT (C),A
 DEC B
 INC HL
 INC D
 LD A,D
 CP 054H
 JR NZ,NDP_BACK
 POP AF
 JP PO,NDP_OFF
 EI
NDP_OFF:
 POP IY
 POP IX
 RET
NDP_GO:
 JP (IX)
NDP_MMU:
 DS 4
#END
// ---- end of the glue ----

CONST RP = 40, WP = 41, SONG = 42, SONGPAGES = 14;   // pages (14: 112K at most)
CONST FX = 38, FXPAGES = 2;        // the sound effects: 16K at most
VAR K, LAST, OK, R;
ARRAY BYTE ONE[0];

// File NAME into pages P, P + 1, ... (N pages at most).
// 0: read, 1: not found, 2: read error, 3: empty, 4: too long.
READFILE(NAME, P, N)
VAR F, I, V, R, ANY, FULL;
BEGIN
  F = FOPEN(NAME, 1);
  GETREG();
  IF ^CARRY THEN RETURN(1);
  R = 0; ANY = 0; FULL = 1;
  FOR I = 0 TO N - 1
  BEGIN
    V = FREADPAGE(F, P + I, 8192);
    GETREG();
    IF ^CARRY THEN { R = 2; EXIT; }
    IF V THEN ANY = 1;
    IF V < 8192 THEN { FULL = 0; EXIT; }
  END;
  IF R == 0 && FULL THEN {         // N pages full: is there more?
    V = FREAD(F, ONE, 1);          // (one byte into ONE, not into a page)
    GETREG();
    IF ^CARRY THEN R = 2;
    IF R == 0 && V THEN R = 4;
  }
  IF R == 0 && ANY == 0 THEN R = 3;
  FCLOSE(F);
  RETURN(R);
END;

// The message for READFILE's R (1-4).
TELL(NAME, R, WHAT)
BEGIN
  PRINT(MSX$(NAME), ": ");
  IF R == 1 THEN PRINT("NOT FOUND", /, "PUT ", MSX$(WHAT), " THERE");
  IF R == 2 THEN PRINT("READ ERROR");
  IF R == 3 THEN PRINT("EMPTY");
  IF R == 4 THEN PRINT("TOO LONG");
  PRINT(/);
END;

// READFILE, and a message when it fails (WHAT: what the file is). 1: read.
LOAD(NAME, P, N, WHAT)
VAR R;
BEGIN
  R = READFILE(NAME, P, N);
  IF R == 0 THEN RETURN(1);
  TELL(NAME, R, WHAT);
  RETURN(0);
END;

MAIN()
BEGIN
  COLOR($47);                      // white on black (a stand-alone NEX may start black on black)
  CLS();
  PRINT("NEXTDAW PRO SONG (AY)", /, /);
  OK = LOAD("NDPLAY.BIN", RP, 1, "THE REPLAYER FOR 6000H");
  IF OK THEN OK = LOAD("NDPWORK.BIN", WP, 1, "ITS WORK PAGE FOR 6000H");
  IF OK THEN OK = LOAD("SONG.ND2", SONG, SONGPAGES, "A SONG EXPORTED FROM NEXTDAW PRO");
  R = 1;
  IF OK THEN {                     // the sound effects: none is all right
    R = READFILE("SFX.NFX", FX, FXPAGES);
    IF R == 1 THEN PRINT("SFX.NFX: NOT FOUND (NO SOUND EFFECTS)", /, /)
    ELSE IF R THEN { TELL("SFX.NFX", R, 0); OK = 0; }
  }
  IF OK == 0 THEN {
    PRINT(/, "PRESS A KEY");
    WHILE INKEY(0) == 0 BEGIN ZXN_VSYNC(); END;
    RETURN;
  }
  NDP_INIT(RP, WP);
  IF R == 0 THEN NDP_SFXBANK(FX);
  NDP_PLAY(SONG);
  PRINT("P: PLAY FROM THE START", /, "S: STOP  C: CUT  R: RESUME", /);
  IF R == 0 THEN PRINT("0-9: SOUND EFFECT (NEEDS AY3)", /);
  PRINT("SPACE: QUIT", /, /, "MUSIC MADE WITH NEXTDAW PRO", /);
  LAST = 0;
  WHILE 1
  BEGIN
    ZXN_VSYNC();
    NDP_UPDATE();                  // once a frame
    K = INKEY(0);
    IF K != LAST THEN {            // once a press
      IF K == ' ' THEN EXIT;
      IF K == 'p' || K == 'P' THEN NDP_PLAY(SONG);
      IF K == 's' || K == 'S' THEN NDP_STOP();
      IF K == 'c' || K == 'C' THEN NDP_CUT();
      IF K == 'r' || K == 'R' THEN NDP_RESUME();
      IF K >= '0' && K <= '9' THEN NDP_SFX(K - '0');
    }
    LAST = K;
  END;
  NDP_CUT();                       // (a NEX would keep its last notes after the end)
END;
