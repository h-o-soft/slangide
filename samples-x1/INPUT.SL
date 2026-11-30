// INPUT.SL - Keyboard and joystick input demo for X1
// Shows INKEY(0), STICK(0), and STICK(1) values each frame
// Press ESC to exit

// Programs using VSYNC must define VSYNC_PROC(), called once per frame
VSYNC_PROC()
{
}

MAIN()
VAR K, J0, J1;
{
    WIDTH(40);
    LOCATE(0, 0);
    PRINT("KEY / STICK(0) / STICK(1)  ESC=END");
    LOOP
    {
        K = INKEY(0);
        IF K == $1B THEN EXIT;
        J0 = STICK(0);
        J1 = STICK(1);
        LOCATE(0, 2);
        PRINT("KEY ", K, "   ");
        LOCATE(0, 3);
        PRINT("STICK0 ", J0, "   ");
        LOCATE(0, 4);
        PRINT("STICK1 ", J1, "   ");
        IF (J0 & $01) == 0 THEN PRINT("UP   ") ELSE PRINT("     ");
        VSYNC(1);
    }
}
