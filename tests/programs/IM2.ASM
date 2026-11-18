; Leaves with its own interrupt setup: I changed, IM 1, interrupts off (R4).
 INCLUDE "HEAD.inc"
MAIN:
 DI
 LD A,03FH
 LD I,A
 IM 1
 CALL STOP
 INCLUDE "TAIL.inc"
