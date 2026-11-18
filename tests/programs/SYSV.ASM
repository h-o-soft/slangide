; Damages the sysvars, then STOP (R8). Changing 7FFD/1FFD is outside the
; guarantee (docs/memory-map.md), so this program does not do it.
 INCLUDE "HEAD.inc"
MAIN:
 LD HL,05B00H
 LD DE,05B01H
 LD BC,000FFH
 LD (HL),077H
 LDIR
 LD HL,05C00H
 LD DE,05C01H
 LD BC,000CAH
 LD (HL),066H
 LDIR
 CALL STOP
 INCLUDE "TAIL.inc"
