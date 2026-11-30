; Compiler host: a byte of the SLB.
; zxn: included by common/compiler/SLB.ASM at this place (the same bytes as before).

; HL = SLB offset -> A = byte. Keeps BC, DE, HL.
C_SLBBYTE:
 PUSH HL
 PUSH DE
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_SLB0
 LD E,A
 CALL C_WIN
 LD A,H
 AND 01FH
 OR WIN_HI
 LD H,A
 LD A,(HL)
 POP DE
 POP HL
 RET
