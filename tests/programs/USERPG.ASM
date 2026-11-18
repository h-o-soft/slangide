; B: writes 5AH at the start of the user's first and last pages through
; MMU2 (the stack is at MMU6), puts page 10 back and returns.
 INCLUDE "HEAD.inc"
MAIN:
 LD A,052H
 LD E,PG_USER_FIRST
 CALL NR
 LD A,05AH
 LD (04000H),A
 LD A,052H
 LD E,PG_USER_LAST
 CALL NR
 LD A,05AH
 LD (04000H),A
 LD A,052H
 LD E,10
 CALL NR
 RET
 INCLUDE "TAIL.inc"
