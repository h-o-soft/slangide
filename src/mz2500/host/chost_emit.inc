; The main and module chains use different logical pages, even when
; their run addresses are identical.
C_EMIT:
 PUSH AF
 LD A,(CV_MAPWIN)
 OR A
 JR NZ,MZ_EMIT
 LD A,(CV_PC+1)
 CP 40H
 JP C,K_STOPPED
 CP 0E0H
 JP NC,K_STOPPED
 POP AF
 JP X_EMIT
MZ_EMIT:
 POP AF
 PUSH HL
 LD HL,(CV_PC)
 CALL C_POKE
 INC HL
 LD (CV_PC),HL
 POP HL
 RET
