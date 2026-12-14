// Plays a scale on the MSX's PSG; SPACE plays a sound effect (SLANG for the MSX-DOS 2 / Nextor command line)
//   SLANG MSX2SND
// The runtime's PSG driver (PSG_INIT, PSG_PLAY, PSG_SFX; it plays on the interrupt) makes the sound.
// SPACE: sound effect  RETURN: end

// Track data: 217, 2 = mixing (channel A's tone on), 200 to 215 = volume (0 to 15),
// pairs of a note number (36 = C in octave 4; each increment raises the pitch by one semitone) and a length (in frames),
// $FE = back to the start, $FF = end
ARRAY BYTE SCALE[] = {217, 2, 212, 36, 12, 38, 12, 40, 12, 41, 12, 43, 12, 45, 12, 47, 12, 48, 24,
                      47, 12, 45, 12, 43, 12, 41, 12, 40, 12, 38, 12, 36, 24, $FE};
ARRAY BYTE EFFECT[] = {217, 2, 215, 60, 3, 64, 3, 67, 3, 72, 3, 76, 3, 79, 3, 84, 8, $FF};

// Song and effect headers: the first byte (0 for the song; 1 for an effect, a priority above the song's), the addresses of tracks 1 to 3 (0 = none)
ARRAY BYTE SONG[6], BYTE SFX[6];

MAIN()
VAR K, T, LAST;
{
    MEMW[&SONG[1]] = &SCALE[0];
    SFX[0] = 1;
    MEMW[&SFX[1]] = &EFFECT[0];

    PRINT("SLANG PSG SAMPLE", /, /);
    PRINT("SPACE : EFFECT", /);
    PRINT("RETURN: END", /);

    PSG_INIT();
    PSG_PLAY(&SONG[0]);
    LAST = 0;
    K = 0;
    WHILE K <> 13 DO {
        T = STRIG(0);
        IF T THEN { IF LAST == 0 THEN PSG_SFX(&SFX[0]); }    // only when pressed
        LAST = T;
        K = INKEY(0);
    }
    PSG_STOP();
    PSG_END();
}
