; Compiler - constant folding (resident: the prescan and the code pass
; both use it).

; Constant folding: HL = left, DE = right, C = op -> HL. The signed
; operators fold as the runtime computes them (slangc leaves them to it).
C_FOLD:
 LD A,C
 CP OP_SDIV
 JR C,C_FOLD_0
 JP C_FOLDSIGNED
C_FOLD_0:
 LD A,C
 CP OP_ADD
 JR NZ,C_FOLD_1
 ADD HL,DE
 RET
C_FOLD_1:
 CP OP_SUB
 JR NZ,C_FOLD_2
 OR A
 SBC HL,DE
 RET
C_FOLD_2:
 CP OP_MUL
 JP Z,C_MUL16
 CP OP_DIV
 JR Z,C_FOLD_DIV
 CP OP_MOD
 JR NZ,C_FOLD_3
 CALL C_DIV16
 EX DE,HL
 RET
C_FOLD_DIV:
 JP C_DIV16
C_FOLD_3:
 CP OP_SHL
 JR NZ,C_FOLD_4
 JP C_FOLD_SHL
C_FOLD_4:                       ; shifts: by the low 4 bits, as the runtime
 CP OP_SHR                      ; (slangc folds them so since slang #259)
 JR NZ,C_FOLD_5
 LD A,E
 AND 0FH
 RET Z
 LD B,A
C_FOLD_SHR_NEXT:
 SRL H
 RR L
 DJNZ C_FOLD_SHR_NEXT
 RET
C_FOLD_5:
 CP OP_AND
 JR NZ,C_FOLD_6
 LD A,H
 AND D
 LD H,A
 LD A,L
 AND E
 LD L,A
 RET
C_FOLD_6:
 CP OP_OR
 JR NZ,C_FOLD_7
 LD A,H
 OR D
 LD H,A
 LD A,L
 OR E
 LD L,A
 RET
C_FOLD_7:
 CP OP_XOR
 JR NZ,C_FOLD_8
 LD A,H
 XOR D
 LD H,A
 LD A,L
 XOR E
 LD L,A
 RET
C_FOLD_8:                       ; relations, unsigned
 PUSH AF
 OR A
 SBC HL,DE                      ; Z: equal, C: left < right
 LD HL,0
 JR Z,C_FOLD_EQUAL
 JR C,C_FOLD_LESS
 POP AF                         ; greater
 CP OP_NE
 JR Z,C_FOLD_TRUE
 CP OP_GT
 JR Z,C_FOLD_TRUE
 CP OP_GE
 JR Z,C_FOLD_TRUE
 RET
C_FOLD_LESS:
 POP AF
 CP OP_NE
 JR Z,C_FOLD_TRUE
 CP OP_LT
 JR Z,C_FOLD_TRUE
 CP OP_LE
 JR Z,C_FOLD_TRUE
 RET
C_FOLD_EQUAL:
 POP AF
 CP OP_EQ
 JR Z,C_FOLD_TRUE
 CP OP_LE
 JR Z,C_FOLD_TRUE
 CP OP_GE
 JR Z,C_FOLD_TRUE
 RET
C_FOLD_TRUE:
 INC HL
 RET

; HL = HL / DE, DE = HL mod DE (unsigned). Division by zero gives
; quotient 0 and remainder HL, like the runtime's DIVHLDE.
C_DIV16:
 LD A,D
 OR E
 JR NZ,C_DIV16_GO
 EX DE,HL
 LD HL,0
 RET
C_DIV16_GO:
 PUSH BC
 LD B,H
 LD C,L                         ; BC = dividend
 LD HL,0                        ; remainder
 LD A,16
C_DIV16_NEXT:
 SLA C
 RL B
 ADC HL,HL
 SBC HL,DE
 JR NC,C_DIV16_FITS
 ADD HL,DE
 JR C_DIV16_STEP
C_DIV16_FITS:
 INC C
C_DIV16_STEP:
 DEC A
 JR NZ,C_DIV16_NEXT
 EX DE,HL                       ; DE = remainder
 LD H,B
 LD L,C
 POP BC
 RET

C_NEGHL:
 XOR A
 SUB L
 LD L,A
 SBC A,A
 SUB H
 LD H,A
 RET

; Signed folding (A = op >= OP_SDIV), as SDIVHLDE, SMODHLDE, LSHIFTHLDE,
; SRSHIFTHLDE and OPS..HLDE compute: HL = left, DE = right -> HL.
C_FOLDSIGNED:
 CP OP_SDIV
 JR NZ,C_FOLDS_1
 LD A,H                         ; quotient of the sizes, negative when
 XOR D                          ; the signs differ (0 for / 0)
 PUSH AF
 CALL C_ABSHL
 EX DE,HL
 CALL C_ABSHL
 EX DE,HL
 CALL C_DIV16
 POP AF
 RLA
 RET NC
 JR C_NEGHL
C_FOLDS_1:
 CP OP_SMOD
 JR NZ,C_FOLDS_2
 EX DE,HL                       ; remainder of the sizes, with the sign of
 CALL C_ABSHL                   ; the dividend (the dividend for / 0)
 EX DE,HL
 LD A,H
 PUSH AF
 CALL C_ABSHL
 CALL C_DIV16
 EX DE,HL
 POP AF
 RLA
 RET NC
 JR C_NEGHL
C_FOLDS_2:                      ; shifts: by the low 4 bits, as the runtime
 CP OP_SSHL
 JR NZ,C_FOLDS_3
C_FOLD_SHL:
 LD A,E
 AND 0FH
 RET Z
 LD B,A
C_FOLDS_SHL:
 ADD HL,HL
 DJNZ C_FOLDS_SHL
 RET
C_FOLDS_3:
 CP OP_SSHR
 JR NZ,C_FOLDS_4
 LD A,E
 AND 0FH
 RET Z
 LD B,A
C_FOLDS_SHR:
 SRA H
 RR L
 DJNZ C_FOLDS_SHR
 RET
C_FOLDS_4:                      ; signed relations: flip the signs, compare
 SUB OP_SLT-OP_LT
 LD C,A
 LD A,H
 XOR 080H
 LD H,A
 LD A,D
 XOR 080H
 LD D,A
 JP C_FOLD_0

; HL = |HL| (signed).
C_ABSHL:
 BIT 7,H
 RET Z
 JP C_NEGHL

