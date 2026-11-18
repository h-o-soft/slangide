; Never returns; interrupts on, so the break keys work (R5).
 INCLUDE "HEAD.inc"
MAIN:
 LD A,1
 LD (0D000H),A
LOOP_FOREVER:
 JR LOOP_FOREVER
 INCLUDE "TAIL.inc"
