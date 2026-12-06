
// STARS_X1.SL - Bouncing PCG stars demo. A: fewer stars, D: more stars, ESC: quit.
// Adding ORG $3000 (or similar) also lets it run on S-OS.

CONST NUM=100;
CONST WD=40;

CONST STARPCG = [
    $00, $00, $00,
    $10, $10, $10,
    $20, $38, $38,
    $80, $FE, $FE,
    $00, $38, $38,
    $00, $28, $28,
    $00, $44, $44,
    $00, $00, $00
    ];

// A blank PCG pattern (24 bytes of 0: WORK is cleared at start). The PCG's
// contents are undefined at power-on on a real X1 (emulators show them
// black), so every character shown with the PCG attribute is defined here,
// the blank too. Row 0 has no PCG attribute: the count there is plain text,
// and the stars stay on rows 1 to 23.
ARRAY BYTE BLANK[23];

VAR CNT;
VAR I,J,IDX;
VAR KEY;
ARRAY STARS[NUM*4-1];

TATR_FILL(X1,Y1,X2,Y2,ATR)
VAR I,J;
BEGIN
    X2--;
    Y2--;

    FOR J=Y1 TO Y2
        FOR I=X1 TO X2
        {
            PORT[$2800+I+J*WD]=ATR;
        }
END;

MAIN()
BEGIN
    WIDTH(WD);

    // SET * PCG
    PCGDEF(42,STARPCG);
    // the blank is shown with the PCG attribute too
    PCGDEF(' ',BLANK);
    // SET PCG & COLOR 7(ALL) from row 1 (row 0 shows the count as text)
    TATR_FILL(0,1,80,24,$27);

    INITSTARS();

    CNT=1;
    KEY=0;
    WHILE(KEY!=27)
    {
        KEY=INKEY(0);
        IF KEY=='A' && CNT>1 THEN CNT--;
        IF KEY=='D' && CNT<NUM-1 THEN CNT++;
        LOCATE(0,0);
        PRINT(%(CNT),"  ");

        FOR I=0 TO CNT-1
        {
            IDX=I*4;
            LOCATE(HIGH STARS[IDX],HIGH STARS[IDX+1]);
            PRINT(!(" "));
            STARS[IDX] += STARS[IDX+2];
            STARS[IDX+1] += STARS[IDX+3];
            LOCATE(HIGH STARS[IDX],HIGH STARS[IDX+1]);
            PRINT(!("*"));
            IF (HIGH STARS[IDX] <= 0) || (HIGH STARS[IDX] >= WD-1) THEN {
                STARS[IDX+2] = -STARS[IDX+2];
            }
            IF (HIGH STARS[IDX+1] <= 1) || (HIGH STARS[IDX+1] >= 23) THEN {
                STARS[IDX+3] = -STARS[IDX+3];
            }
        }
    }
END;


// initialize star positions and velocities
INITSTARS()
BEGIN
    FOR I=0 TO NUM-1
    {
        IDX=I*4;
        STARS[IDX]     = (1+RND(WD-3)) << 8;
        STARS[IDX+1]   = (2+RND(20)) << 8;
        J = 128 + RND(128);
        IF RND(1)==0 THEN J=-J;
        STARS[IDX+2] = J;
        J = 128 + RND(128);
        IF RND(1)==0 THEN J=-J;
        STARS[IDX+3]   = J;
    }
END;

