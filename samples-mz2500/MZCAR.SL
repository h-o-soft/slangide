// MZ-2500: 16 x 16 cars made from four 8 x 8 PCG characters.
// Pattern order: top left, top right, bottom left, bottom right.
// Each character has eight blue, eight red and eight green bytes.
#INCLUDE "MZPCG.LIB"
ARRAY BYTE CARS[767]={
    // CAR_UP
    $03,$07,$7F,$77,$7F,$7F,$7F,$06,
    $00,$00,$00,$30,$38,$38,$00,$00,
    $03,$06,$7C,$7C,$7C,$7C,$7C,$05,
    $C0,$E0,$FE,$FA,$FA,$FE,$FE,$60,
    $00,$00,$00,$18,$18,$1C,$00,$80,
    $C0,$60,$3E,$3E,$3E,$3E,$3E,$A0,
    $FE,$EE,$EE,$EF,$FF,$FF,$F9,$0E,
    $00,$60,$60,$60,$71,$70,$06,$00,
    $F9,$F9,$F9,$F8,$F8,$F9,$F9,$0E,
    $7F,$7D,$7D,$FD,$FF,$FF,$9F,$70,
    $80,$0C,$0C,$0C,$8E,$0E,$60,$00,
    $9F,$9F,$9F,$1F,$1F,$9F,$9F,$70,
    // CAR_RIGHT
    $7F,$7F,$7F,$71,$FF,$BF,$BF,$78,
    $00,$3E,$3E,$30,$00,$40,$40,$10,
    $7F,$7F,$7F,$7F,$FF,$80,$80,$67,
    $00,$7C,$7C,$7C,$74,$FE,$FF,$7F,
    $00,$00,$38,$38,$30,$00,$00,$00,
    $00,$7C,$7C,$7C,$7C,$FE,$03,$81,
    $78,$BF,$BF,$FF,$7F,$7F,$71,$7F,
    $11,$40,$40,$00,$3E,$3E,$30,$00,
    $67,$80,$80,$FF,$7F,$7F,$7F,$7F,
    $7F,$FF,$FE,$7C,$7C,$64,$7C,$00,
    $80,$00,$00,$38,$38,$20,$00,$00,
    $81,$03,$FE,$7C,$7C,$7C,$7C,$00,
    // CAR_DOWN
    $0E,$F9,$FF,$FF,$BF,$BE,$BE,$FE,
    $00,$06,$70,$71,$30,$30,$30,$01,
    $0E,$F9,$F9,$F8,$F8,$F9,$F9,$F9,
    $70,$9F,$FF,$FF,$F7,$77,$77,$7F,
    $00,$60,$0E,$8E,$06,$06,$06,$00,
    $70,$9F,$9F,$1F,$1F,$9F,$9F,$9F,
    $06,$7F,$7F,$5F,$5F,$7F,$07,$03,
    $01,$00,$38,$18,$18,$00,$00,$00,
    $05,$7C,$7C,$7C,$7C,$7C,$06,$03,
    $60,$FE,$FE,$FE,$EE,$FE,$E0,$C0,
    $00,$00,$1C,$1C,$0C,$00,$00,$00,
    $A0,$3E,$3E,$3E,$3E,$3E,$60,$C0,
    // CAR_LEFT
    $00,$3E,$26,$3E,$3E,$7F,$FF,$FE,
    $00,$00,$04,$1C,$1C,$00,$00,$01,
    $00,$3E,$3E,$3E,$3E,$7F,$C0,$81,
    $FE,$8E,$FE,$FE,$FF,$FD,$FD,$1E,
    $00,$0C,$7C,$7C,$00,$02,$02,$88,
    $FE,$FE,$FE,$FE,$FF,$01,$01,$E6,
    $FE,$FF,$7F,$2E,$3E,$3E,$3E,$00,
    $00,$00,$00,$0C,$1C,$1C,$00,$00,
    $81,$C0,$7F,$3E,$3E,$3E,$3E,$00,
    $1E,$FD,$FD,$FF,$8E,$FE,$FE,$FE,
    $08,$02,$02,$00,$0C,$7C,$7C,$00,
    $E6,$01,$01,$FF,$FE,$FE,$FE,$FE,
    // ENEMY_CAR_UP
    $03,$06,$7C,$7C,$7C,$7C,$7C,$05,
    $03,$07,$7F,$77,$7F,$7F,$7F,$06,
    $00,$00,$02,$38,$38,$38,$00,$01,
    $C0,$60,$3E,$3E,$3E,$3E,$3E,$20,
    $C0,$E0,$FE,$FA,$FA,$FE,$FE,$60,
    $00,$00,$40,$1C,$1C,$1C,$00,$80,
    $F9,$F9,$F9,$F8,$F8,$F9,$F9,$0E,
    $FE,$EE,$EE,$EF,$FF,$FF,$FF,$0E,
    $05,$71,$71,$70,$71,$70,$06,$00,
    $1F,$9F,$9F,$1F,$9F,$9F,$9F,$70,
    $7F,$7D,$7D,$FD,$7F,$FF,$FF,$70,
    $A0,$8E,$8E,$0E,$0E,$0E,$60,$00,
    // ENEMY_CAR_RIGHT
    $7F,$7F,$7F,$7F,$FF,$80,$80,$67,
    $7F,$7F,$7F,$71,$FF,$FF,$FF,$78,
    $00,$3E,$3E,$3E,$00,$41,$40,$17,
    $00,$7C,$7C,$7C,$7C,$FE,$03,$81,
    $00,$7C,$7C,$7C,$74,$FE,$FF,$7F,
    $00,$00,$38,$38,$38,$00,$04,$80,
    $76,$80,$80,$FF,$7F,$7F,$7F,$7F,
    $68,$FF,$FF,$FF,$7F,$7F,$71,$7F,
    $07,$40,$41,$00,$3E,$3E,$3E,$00,
    $01,$03,$FE,$7C,$7C,$7C,$7C,$00,
    $7F,$FF,$FE,$7C,$7C,$64,$7C,$00,
    $80,$04,$00,$38,$38,$38,$00,$00,
    // ENEMY_CAR_DOWN
    $0E,$F9,$F9,$F9,$F8,$F9,$F9,$F8,
    $0E,$FF,$FF,$FE,$BF,$BE,$BE,$FE,
    $00,$06,$70,$70,$70,$71,$71,$05,
    $70,$9F,$9F,$1F,$1F,$9F,$9F,$9F,
    $70,$FF,$FF,$FF,$F7,$77,$77,$7F,
    $00,$60,$0E,$8E,$0E,$8E,$8E,$A0,
    $04,$7C,$7C,$7C,$7C,$7C,$06,$03,
    $06,$7F,$7F,$5F,$5F,$7F,$07,$03,
    $01,$00,$38,$38,$38,$02,$00,$00,
    $A0,$3E,$3E,$3E,$3E,$3E,$60,$C0,
    $60,$FE,$FE,$FE,$EE,$FE,$E0,$C0,
    $80,$00,$1C,$1C,$1C,$40,$00,$00,
    // ENEMY_CAR_LEFT
    $00,$3E,$3E,$3E,$3E,$7F,$C0,$80,
    $00,$3E,$26,$3E,$3E,$7F,$FF,$FE,
    $00,$00,$1C,$1C,$1C,$00,$20,$01,
    $FE,$FE,$FE,$FE,$FF,$01,$01,$6E,
    $FE,$8E,$FE,$FE,$FF,$FF,$FF,$16,
    $00,$7C,$7C,$7C,$00,$82,$02,$E0,
    $81,$C0,$7F,$3E,$3E,$3E,$3E,$00,
    $FE,$FF,$7F,$2E,$3E,$3E,$3E,$00,
    $01,$20,$00,$1C,$1C,$1C,$00,$00,
    $E6,$01,$01,$FF,$FE,$FE,$FE,$FE,
    $1E,$FF,$FF,$FF,$8E,$FE,$FE,$FE,
    $E8,$02,$82,$00,$7C,$7C,$7C,$00
};
VAR WORD I,P,STEP_NO,ERR;

ARRAY WORD PLACE[1], LAST[1], TILE[1];
ARRAY BYTE BLANK[7];

MAIN()
{
    // 40 columns give square pixels with the 8 x 8 font.
    IF (IOCS_ENV_CALL($64,1,0,0,0)!=0) { RETURN 1; }
    ERR=RUN();
    IOCS_SETTCOLOR(7,0);
    IOCS_TEXT80();
    IOCS_TCLR();
    RETURN ERR;
}

RUN()
{
    IF (IOCS_TCLR()!=0) { RETURN 2; }
    FOR I=0 TO 31 {
        FOR P=0 TO 2 {
            IF (IOCS_SPCG8($40+I,P+1,&CARS[I*24+P*8])!=0) { RETURN 3; }
        }
    }
    FOR P=1 TO 3 {
        IF (IOCS_SPCG8($60,P,BLANK)!=0) { RETURN 3; }
    }
    BORDER(1,2,38,21,5);
    BORDER(5,6,34,17,1);
    ATCOLOR(6,0,7);
    PRINT("MZ-2500    /    PCG CIRCUIT");
    ATCOLOR(12,10,5);
    PRINT("S L A N G   M Z");
    ATCOLOR(10,13,7);
    PRINT("16 x 16   COLOR PCG");
    ATCOLOR(10,23,6);
    PRINT("PRESS A KEY TO EXIT");
    IOCS_SETTCOLOR(7,0);

    // One lap is 34 + 16 + 34 + 16 cells. Start half a lap apart.
    IOCS_LOCATE(0,24);
    STEP_NO=0;
    POSITION(0,0);
    POSITION(1,50);
    WHILE (INKEY(0)==0) {
        LAST[0]=PLACE[0]; LAST[1]=PLACE[1];
        POSITION(0,STEP_NO);
        POSITION(1,(STEP_NO+50) MOD 100);
        DRAW();
        STEP_NO=(STEP_NO+1) MOD 100;
    }
    RETURN 0;
}

ATCOLOR(X,Y,C)
{
    IOCS_LOCATE(X,Y);
    IOCS_SETTCOLOR(C,0);
}

BORDER(L,T,R,B,C)
VAR WORD N;
{
    FOR N=T TO B {
        ATCOLOR(L,N,C);
        IF ((N==T) OR (N==B)) {
            PRINT("+",STR$('-',R-L-1),"+");
        } ELSE {
            PRINT("|");
            ATCOLOR(R,N,C);
            PRINT("|");
        }
    }
}

// Four sides, clockwise. D selects up, right, down or left.
POSITION(C,N)
VAR WORD X,Y,D;
{
    IF (N<34) {
        X=3+N; Y=3; D=1;
    } ELSE IF (N<50) {
        X=36; Y=4+N-34; D=2;
    } ELSE IF (N<84) {
        X=35-(N-50); Y=19; D=3;
    } ELSE {
        X=2; Y=18-(N-84); D=0;
    }
    PLACE[C]=$C000+Y*40+X;
    TILE[C]=$40+C*16+D*4;
}

// Wait for text blank. Update both cars together while the text VRAM
// block is visible in window 6. Restore the slot and the MMU selector.
DRAW()
{
    #ASM
    LD B,4
FRAMELOOP:
    IN A,($F4)
    AND 1
    JR Z,FRAMELOOP
BLANKWAIT:
    IN A,($F4)
    AND 1
    JR NZ,BLANKWAIT
    DJNZ FRAMELOOP
    DI
    IN A,($B4)
    PUSH AF
    LD A,6
    OUT ($B4),A
    IN A,($B5)
    PUSH AF
    LD A,6
    OUT ($B4),A
    LD A,$38
    OUT ($B5),A
    LD HL,(_V_LAST)
    LD BC,$0060
    CALL QUAD
    LD HL,(_V_LAST+2)
    CALL QUAD
    LD B,1
    LD HL,(_V_PLACE)
    LD A,(_V_TILE)
    LD C,A
    CALL QUAD
    LD HL,(_V_PLACE+2)
    LD A,(_V_TILE+2)
    LD C,A
    CALL QUAD
    LD A,6
    OUT ($B4),A
    POP AF
    OUT ($B5),A
    POP AF
    OUT ($B4),A
    EI
    JR DRAWEND
QUAD:
    CALL PAIR
    LD DE,39
    ADD HL,DE
PAIR:
    CALL CELL
    INC HL
CELL:
    LD (HL),C
    LD A,C
    ADD A,B
    LD C,A
    SET 3,H
    LD (HL),$0F
    RES 3,H
    SET 4,H
    LD (HL),0
    RES 4,H
    RET
DRAWEND:
    #END
}
