; Never returns, interrupts off: only a reset gets out (R6).
 INCLUDE "HEAD.inc"
MAIN:
 DI
HANG_FOREVER:
 JR HANG_FOREVER
 INCLUDE "TAIL.inc"
