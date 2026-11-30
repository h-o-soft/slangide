// X1CGROM.SL - Read character font from CG ROM, bold it, and define as PCG

CONST WD = 40;
ARRAY BYTE BUF[24-1];

TATR_FILL(X1,Y1,X2,Y2,ATR)
VAR I,J;
{
    X2--;
    Y2--;

    FOR J=Y1 TO Y2
        FOR I=X1 TO X2
        {
            PORT[$2800+I+J*WD]=ATR;
        }
}

DEFFONT(FROM_CODE, TO_CODE)
VAR I,J,ADR
VAR BYTE DAT;
{
    FOR I=FROM_CODE TO TO_CODE
    {
        // read 8x8 glyph from CG ROM
        GETCGROM(I, BUF);
        // make it bold by ORing with a 1-pixel left shift
        FOR J=0 TO 7
        {
            DAT = BUF[J];
            BUF[J] = DAT OR (DAT << 1);
        }
        // replicate into B, R, G bytes for PCG (filling backward in place)
        FOR J=0 TO 7
        {
            ADR = 23 - J*3;
            DAT = BUF[7-J];
            BUF[ADR] = DAT;
            ADR--;
            BUF[ADR] = DAT; 
            ADR--;
            BUF[ADR] = DAT;
        }
        PCGDEF(I,BUF);
    }
}


MAIN()
VAR I;
BEGIN
    WIDTH(WD);
    DEFFONT($20, $7A);
    // rows 0-3: display using PCG
    TATR_FILL(0,0,40,4,$27);
    // rows 5-14: display using standard CG ROM
    TATR_FILL(0,5,40,15,$7);

    PRINT("Hello, SLANG!",/);

    // draw with bold PCG font
    FOR I=$21 TO $7A
    {
        PRINT(CHR$(I));
    }

    // draw with original CG ROM font
    LOCATE(0,5);
    FOR I=$21 TO $7A
    {
        PRINT(CHR$(I));
    }

    LOOP{}
END;
