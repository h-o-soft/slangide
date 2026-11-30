// SCREEN.SL - Text colour, PCG, and graphics demo for X1
// Draws coloured text, custom PCG hearts, lines, and a filled box

// 8x8 PCG pattern; PCGDEF reads 3 bytes per row (B, R, G -> magenta heart)
ARRAY BYTE HEART[] = {
    $66,$66,$00,
    $FF,$FF,$00,
    $FF,$FF,$00,
    $FF,$FF,$00,
    $7E,$7E,$00,
    $3C,$3C,$00,
    $18,$18,$00,
    $00,$00,$00
};

MAIN()
VAR I;
{
    WIDTH(40);
    GRPSETUP();
    GRDISP(1);
    GRCLS();

    // Text and colours (TATTR sets the cursor cell attribute; low 3 bits = colour)
    FOR I=1 TO 7
    {
        LOCATE(2, I);
        TATTR(I);
        PRINT("COLOR ", I);
    }

    // Define one PCG character and print a row of it
    PCGDEF($80, HEART);
    LOCATE(2, 9);
    FOR I=0 TO 9
    {
        TATTR($27);
        PRINT(STR$($80, 1));    // one character of code $80 (not !(), which prints a string at an address)
    }

    // Lines and a filled rectangle
    FOR I=0 TO 7
        LINE(160 + I * 20, 20, 300 - I * 10, 180, I);
    BFILL(20, 120, 120, 180, 2);
}
