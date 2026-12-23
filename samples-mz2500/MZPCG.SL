// From SLANG-compiler PCGDEMO (see NOTICE.TXT). Clears the text screen.
// Character 40H keeps the new pattern after returning to slash.
#INCLUDE "MZPCG.LIB"

ARRAY BYTE FACE[7]={$3C,$42,$A5,$81,$A5,$99,$42,$3C};
VAR WORD RESULT;

MAIN()
{
    IF (IOCS_TEXT80()!=0) { RETURN 1; }
    IF (IOCS_TCLR()!=0) { RETURN 1; }
    IF (IOCS_SPCG8($40,1,FACE)!=0) { RETURN 1; }
    IF (IOCS_SPCG8($40,2,FACE)!=0) { RETURN 1; }
    IF (IOCS_SPCG8($40,3,FACE)!=0) { RETURN 1; }
    PRINT("PCG sample: ");
    IOCS_SETTCOLOR(7,$10);
    RESULT=IOCS_CRT1C($40);
    IOCS_SETTCOLOR(7,0);
    PRINT(/);
    PRINT("PRESS A KEY");
    INKEY(1);
    RETURN RESULT;
}
