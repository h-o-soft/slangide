; Compiler host: a character of the map (PG_MAP).
; zxn: included by common/compiler/MAP.ASM at this place (the same bytes as before).

C_MAPCHAR:
 PUSH HL
 PUSH DE
 PUSH AF
 LD HL,(CV_MAPPOS)
 LD A,H
 CP 020H
 JR NC,C_MAPCHAR_FULL           ; the page is full: the rest is dropped
 LD E,PG_MAP
 CALL C_WIN
 LD A,H
 OR WIN_HI
 LD H,A
 POP AF
 LD (HL),A
 LD HL,(CV_MAPPOS)
 INC HL
 LD (CV_MAPPOS),HL
 POP DE
 POP HL
 RET
C_MAPCHAR_FULL:
 POP AF
 POP DE
 POP HL
 RET
