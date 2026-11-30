//////////////////////////////
// X1 graphics sample
//////////////////////////////


// parameters for PAINT2:
// X, Y (16-bit), fill colour (8-bit), border colours (8-bit)
// note: % prefixes a 16-bit word in SLANG array literals
ARRAY PAINTDAT[]={
    %150,%70,$12,1,2,3,4,5,6,7
};

// helper to draw a rectangle outline
BOX(X1,Y1,X2,Y2,COL)
{
    LINE(X1,Y1,X2,Y1,COL);
    LINE(X2,Y1,X2,Y2,COL);
    LINE(X2,Y2,X1,Y2,COL);
    LINE(X1,Y2,X1,Y1,COL);
}

MAIN()
VAR I,J,K;
{
    WIDTH(40);
    GRPSETUP();
    GRDISP(1);
    GRCLS();


    // LINE test (press ESC to advance to each next test)
    LOOP
    {
        IF INKEY(0)==$1B THEN EXIT;
        LINE(RND(320),RND(200),RND(320),RND(200),RND(8));
    }

    BFILL(0,0,319,199,0);

    // draw a closed polygon and flood-fill it
    LINE(10,30,200,60,1);
    LINE(200,60,300,40,1);
    LINE(300,40,230,120,1);
    LINE(230,120,300,180,1);
    LINE(300,180,150,100,1);
    LINE(150,100,60,140,1);
    LINE(60,140,90,70,1);
    LINE(90,70,10,30,1);

    // PAINT treats every colour other than the starting pixel as a border
    PAINT(150,70,$23);
    PAINT(150,10,$15);

    // PAINT1() takes a single border colour in the high byte of the 3rd argument
    // PAINT1(150,70,$123);

    // PAINT2() takes a parameter table and (fill colour + border count)
    // to support multiple explicit border colours
    // PAINT2(PAINTDAT,8);

    LOOP
    {
        IF INKEY(0)==$1B THEN EXIT;
    }

    // BFILL test with tiled colour patterns
    LOOP
    {
        IF INKEY(0)==$1B THEN EXIT;
        J = RND(319);
        K = RND(199);
        BFILL(J,K,J+RND(320-J),K+RND(200-K),RND(8)*16+RND(8));
    }

    // switch to WIDTH 80
    GRDISP(0);
    WIDTH(80);
    GRPSETUP();
    BFILL(0,0,639,199,0);
    GRDISP(1);

    // palette table of all tile colours supported by PAINT
    BOX(400,4*40+8,620,200-8,7);
    LOCATE(58,22);
    PRINT("COLOR SAMPLE");
    FOR I=0 TO 7
    {
        LOCATE(I*5+13,20);
        PRINT(I);
        LOCATE(52, 18-I*20/8);
        PRINT(I);
    }
    FOR I=0 TO 7
    {
        FOR J=I DOWNTO 0
        {
            IF I == 1 OR J == 1 THEN {
                IF I == 2 OR J == 2 THEN {
                    K = 3;
                } ELSE {
                    K = 2;
                }
            } ELSE {
                K = 1;
            }
            BFILL(I*40+97, 140-J*20, I*40 + 134,158-J*20,K);
            PAINT(I*40+97,140-J*20,I*16+J);
        }
    }

    LOOP{}
}
