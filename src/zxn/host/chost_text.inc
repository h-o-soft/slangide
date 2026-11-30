; Compiler host: a character of the source text.
; zxn: included by common/compiler/LEX.ASM at this place (the same bytes as before).

; HL = offset in the source -> A = that character (its page at MMU7).
; Keeps BC, DE, HL.
C_TEXTCHAR:
 PUSH HL
 PUSH DE
 LD DE,(CV_SRCBASE)
 ADD HL,DE
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 LD E,A
 LD A,(CV_SRCPG)
 ADD A,E
 LD E,A
 CALL C_WIN
 LD A,H
 OR WIN_HI
 LD H,A
 LD A,(HL)
 POP DE
 POP HL
 RET
