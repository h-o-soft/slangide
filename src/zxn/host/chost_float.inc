; Compiler host: C_FLOATOP, an operation of the FLOAT page.
; zxn: included by common/compiler/COMP.ASM at this place (the same bytes as before).

; CALL C_FLOATOP / DB n: operation n of the FLOAT page (PG_COMP4), from
; anywhere. A, BC, DE and HL go in and come back as the operation leaves
; them (flags too); the page that was at MMU5 is mapped again.
C_FLOATOP:
 EX (SP),HL
 PUSH AF
 LD A,(HL)
 LD (CV_FOP),A
 POP AF
 INC HL
 EX (SP),HL
 PUSH HL
 LD HL,(CV_OVL)                 ; L = the page now
 EX (SP),HL
 PUSH DE
 PUSH BC
 PUSH AF
 LD E,PG_COMP4
 CALL C_OVERLAY
 POP AF
 POP BC
 POP DE
 CALL F_ENTRY
 EX (SP),HL                     ; HL = the page before
 PUSH AF
 PUSH BC
 PUSH DE
 LD E,L
 CALL C_OVERLAY
 POP DE
 POP BC
 POP AF
 POP HL
 RET
