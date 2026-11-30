; Compiler host: the line table (PG_LINES).
; zxn: included by common/compiler/STMT.ASM at this place (the same bytes as before).

; The code of the current line starts at CV_PC, unless an earlier statement
; of the line came first (PG_LINES: a word per line, lines 1..4095).
C_LINEMARK:
 LD A,(CV_SRC)                  ; lines of included files are not the text's
 OR A
 RET NZ
 LD HL,(CV_LINENO)
 LD A,H
 CP 010H
 RET NC
 ADD HL,HL
 LD E,PG_LINES
 CALL C_WIN
 LD A,H
 OR WIN_HI
 LD H,A
 LD A,(HL)
 INC HL
 OR (HL)
 RET NZ
 LD DE,(CV_PC)
 LD (HL),D
 DEC HL
 LD (HL),E
 RET
