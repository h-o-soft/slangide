// 320 x 200, 16 colours. Clears text and the graphics page.
#INCLUDE "MZGRAPHIC.LIB"
VAR WORD K, E;

MAIN()
{
    IF (IOCS_TCLR()!=0) { RETURN 1; }
    IF (IOCS_GINIT(320,200,16)!=0) { RETURN 2; }
    E=DRAW();
    IF (E==0) {
        PRINT("MZ-2500   /   320 x 200   /   16 COLORS",/);
        PRINT("PRESS A KEY");
        K=INKEY(1);
    }
    IF (IOCS_CLS(0)!=0) { E=6; }
    IF (IOCS_SCREEN_RAW(1,0)!=0) { E=7; }
    RETURN E;
}

DRAW()
{
    IF (IOCS_CLS(0)!=0) { RETURN 3; }
    FOR K=0 TO 15 {
        IF (IOCS_BOX(16+K*18,82,31+K*18,121,K,2)!=0) { RETURN 4; }
        IF (IOCS_LINE(160,32,K*18+24,78,K)!=0) { RETURN 5; }
        IF (IOCS_LINE(160,172,K*18+24,125,K)!=0) { RETURN 5; }
    }
    RETURN 0;
}
