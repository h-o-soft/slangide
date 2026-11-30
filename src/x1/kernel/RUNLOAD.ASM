; x1 kernel - the loader of a run, assembled at LOAD_AT: in the
; program's stack, above its guard, so it costs the reserved area nothing; it
; runs once, before the program, whose stack may then go over it.
; K_RUNIMAGE copies it there and jumps to it with DI and SP = RT_END.
; The program in place (0100H on, from the output pages; G_MOVE in the
; gate), the stack guard after it, then the program started as LSX
; starts a COM: SP = RT_BASE with 0000H on it, I = LSX's, IM 2, EI.
G_LOAD:
 LD HL,0100H
 LD DE,(G_LEN)
 LD IX,G_EMMOUT
 LD IY,L_MOVEIN
 CALL G_MOVE
 LD HL,(G_GUARD)
 LD B,GUARD_SIZE
 LD A,0A5H
G_LOAD_GUARD:
 LD (HL),A
 INC HL
 ADD A,3
 DJNZ G_LOAD_GUARD
 LD SP,RT_BASE
 LD HL,0
 PUSH HL
 LD A,(G_IREG)
 LD I,A
 IM 2
 EI
 JP 0100H
L_MOVEIN:                       ; G_MOVE's loop for the program: no CRC
 IN A,(C)
 LD (HL),A
 INC HL
 DEC DE
 LD A,D
 OR E
 JR NZ,L_MOVEIN
 RET
G_LEN:       DW 0                   ; the program's bytes from 0100H
G_EMMOUT:    DS PG_OUTN*3           ; EMM address of each 8K of the output (EM_PT)
G_LOAD_END:
