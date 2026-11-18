; Tries to open nine files at once: the ninth is refused.
 INCLUDE "HEAD.inc"
MAIN:
 LD B,9
 LD A,'1'
FILES9_NEXT:
 PUSH BC
 PUSH AF
 LD (NAME+1),A
 LD HL,NAME
 LD DE,0EH
 CALL FOPEN
 JR C,FILES9_FAIL
 POP AF
 POP BC
 INC A
 DJNZ FILES9_NEXT
 RET
FILES9_FAIL:
 LD A,L
 LD (0D001H),A          ; error code of the refused open
 POP AF
 LD (0D000H),A          ; name digit of the refused open
 POP BC
 RET
NAME: DB "G1.TMP",0
 INCLUDE "TAIL.inc"
