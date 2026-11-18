; Repages MMU7 (the reserved area) and stops: outside the guarantee (R3b).
 INCLUDE "HEAD.inc"
MAIN:
 LD A,057H
 LD E,40
 CALL NR
 CALL STOP
 INCLUDE "TAIL.inc"
