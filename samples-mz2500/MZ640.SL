// MZ-2500 640 x 400 / 16 colours. Requires 128 KiB of graphics VRAM.
// The outermost white rectangle should touch all four screen edges.
#INCLUDE "MZGRAPHIC.LIB"
VAR WORD E,K;

MAIN()
{
    IF (IOCS_TEXT80()!=0) { RETURN 1; }
    IF (IOCS_TCLR()!=0) { RETURN 1; }
    IF (IOCS_GINIT(640,400,16)!=0) { RETURN 2; }
    E=CHART();
    IF (E==0) {
        IOCS_LOCATE(3,1);
        PRINT("MZ-2500  /  VIDEO TEST");
        IOCS_LOCATE(53,1);
        PRINT("640 x 400   /   16 COLORS");
        IOCS_LOCATE(6,8);
        PRINT("VERTICAL");
        IOCS_LOCATE(63,8);
        PRINT("HORIZONTAL");
        IOCS_LOCATE(3,22);
        PRINT("1 / 2 / 4 DOT");
        IOCS_LOCATE(64,22);
        PRINT("1 / 2 / 4 DOT");
        IOCS_LOCATE(34,22);
        PRINT("PRESS A KEY");
        K=INKEY(1);
    }
    IF (IOCS_CLS(0)!=0) { E=8; }
    IF (IOCS_SCREEN_RAW(1,0)!=0) { E=9; }
    IF (IOCS_TCLR()!=0) { E=10; }
    RETURN E;
}

CHART()
VAR WORD I,X,Y;
{
    IF (IOCS_CLS(0)!=0) { RETURN 3; }
    IF (IOCS_BOX(0,0,639,399,15,0)!=0) { RETURN 4; }
    IF (IOCS_BOX(21,45,618,106,7,0)!=0) { RETURN 4; }
    FOR I=0 TO 15 {
        X=24+I*37;
        IF (IOCS_BOX(X,48,X+36,103,I,2)!=0) { RETURN 5; }
    }

    // Alternate white and black in one-, two- and four-dot bands.
    FOR I=0 TO 2 {
        Y=152+I*64;
        IF (BANDS(Y,1<<I)!=0) { RETURN 6; }
    }
    // Four families of straight lines form a symmetric envelope.
    FOR I=0 TO 48 {
        X=I*3;
        Y=I*2;
        IF (IOCS_LINE(320,144+Y,320+X,240,13)!=0) { RETURN 7; }
        IF (IOCS_LINE(320,144+Y,320-X,240,12)!=0) { RETURN 7; }
        IF (IOCS_LINE(320,336-Y,320+X,240,11)!=0) { RETURN 7; }
        IF (IOCS_LINE(320,336-Y,320-X,240,10)!=0) { RETURN 7; }
    }
    IF (IOCS_BOX(317,237,323,243,15,0)!=0) { RETURN 7; }
    RETURN 0;
}

BANDS(Y,W)
VAR WORD I;
{
    I=0;
    WHILE (I<120) {
        IF (IOCS_BOX(24+I,Y,23+I+W,Y+47,15,2)!=0) { RETURN 1; }
        I=I+W*2;
    }
    I=0;
    WHILE (I<48) {
        IF (IOCS_BOX(496,Y+I,615,Y+I+W-1,15,2)!=0) { RETURN 1; }
        I=I+W*2;
    }
    RETURN 0;
}
