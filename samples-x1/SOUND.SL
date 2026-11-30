// SOUND.SL - Direct PSG sound demo for X1
// Plays a C-major scale on channel A, followed by BEEP()
// PSG access: select register at port $1C00, write value to port $1B00

PSGW(R, V)
{
    PORT[$1C00] = R;
    PORT[$1B00] = V;
}

// Play one tone (channel A, period P) for N VSYNC frames
TONE(P, N)
VAR I;
{
    PSGW(0, P & $FF);
    PSGW(1, P >> 8);
    PSGW(8, 12);
    FOR I=1 TO N VSYNC(1);
    PSGW(8, 0);
}

ARRAY WORD MELODY[] = { 478, 426, 379, 358, 319, 284, 253, 239, 0 };

// Programs using VSYNC must define VSYNC_PROC(), called once per frame
VSYNC_PROC()
{
}

MAIN()
VAR I;
{
    PSGW(7, $3E);       // enable tone on channel A only (keep joystick ports A and B as inputs)
    I = 0;
    WHILE MELODY[I] != 0
    {
        TONE(MELODY[I], 10);
        I = I + 1;
    }
    BEEP();
}
