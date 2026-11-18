; Leaves the Copper running and the DMA enabled, then STOP.
 INCLUDE "HEAD.inc"
MAIN:
 LD A,062H
 LD E,0C0H
 CALL NR
 LD BC,0006BH
 LD A,087H
 OUT (C),A
 CALL STOP
 INCLUDE "TAIL.inc"
