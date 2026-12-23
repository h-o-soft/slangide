// Writes a new BSD file MZ.TXT. Run in a writable directory.
// Keep both path and data in WORK (C000H..EFFFH), not in the code.
#INCLUDE "MZFILE.LIB"
ARRAY BYTE PATH[6], BYTE BUF[31];
VAR WORD E;

MAIN()
{
    PATH[0]='M'; PATH[1]='Z'; PATH[2]='.';
    PATH[3]='T'; PATH[4]='X'; PATH[5]='T'; PATH[6]=0;
    BUF[0]='O'; BUF[1]='K'; BUF[2]=13;
    E=SLWR_CREATE(PATH,3,3,0,0,0);
    IF (E==0) { E=SLWR_WRITE(BUF,3); }
    IF (E==0) { E=SLWR_COMMIT(); }
    IF (E!=0) {
        SLWR_ABORT();
        IF (E==$106) { PRINT("MZ.TXT EXISTS",/); }
        ELSE { PRINT("WRITE ERROR ",E,/); }
        RETURN 1;
    }

    BUF[0]=0; BUF[1]=0; BUF[2]=0;
    E=SLSRC_OPEN(PATH);
    IF (E!=0) { PRINT("OPEN ERROR ",E,/); RETURN 2; }
    E=SLSRC_READ(BUF,32);
    IF (SLSRC_CLOSE()!=0) { RETURN 3; }
    IF ((E!=0) OR (SLSRC_COUNT!=3)) { RETURN 4; }
    IF ((BUF[0]!='O') OR (BUF[1]!='K') OR (BUF[2]!=13)) { RETURN 5; }
    PRINT("FILE PASS",/);
    RETURN 0;
}
