; Compiler host: patching and reading the output.
; zxn: included by common/compiler/COMP.ASM at this place (the same bytes as before).

; HL = address, A = byte (patching). Keeps BC, DE, HL.
C_POKE:
 PUSH HL
 PUSH AF
 CALL C_WINADDR
 JR C,C_POKE_SKIP
 POP AF
 LD (HL),A
 POP HL
 RET
C_POKE_SKIP:
 POP AF
 POP HL
 RET

; HL = address -> A. Keeps BC, DE, HL.
C_PEEK:
 PUSH HL
 CALL C_WINADDR
 JR C,C_PEEK_NONE
 LD A,(HL)
 POP HL
 RET
C_PEEK_NONE:
 XOR A
 POP HL
 RET

; HL = address, DE = word. Keeps BC, DE, HL.
C_POKEW:
 LD A,E
 CALL C_POKE
 INC HL
 LD A,D
 CALL C_POKE
 DEC HL
 RET

; HL = address -> DE = word. Keeps BC, HL.
C_PEEKW:
 CALL C_PEEK
 LD E,A
 INC HL
 CALL C_PEEK
 LD D,A
 DEC HL
 RET
