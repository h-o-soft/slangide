; MAIN returns normally.
 INCLUDE "HEAD.inc"
MAIN:
 LD A,05AH
 LD (0D000H),A          ; marker (WORK was cleared by SLANGINIT)
 RET
 INCLUDE "TAIL.inc"
