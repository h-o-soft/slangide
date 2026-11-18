; __IYCHK boundaries (R11). PARAMS+0: 0 frame ends exactly at __IYEND,
; 1 one byte over, 2 16-bit wrap, 3 recursion until the frame area is full,
; 4 writes into the stack guard and returns.
 INCLUDE "HEAD.inc"
MAIN:
 LD HL,0D200H           ; pattern just above __IYEND, checked by the test
 LD B,16
FRAME_FILL:
 LD (HL),099H
 INC HL
 DJNZ FRAME_FILL
 LD A,(PARAMS)
 CP 4
 JR Z,FRAME_GUARD
 OR A
 JR Z,FRAME_EXACT
 DEC A
 JR Z,FRAME_OVER
 DEC A
 JR Z,FRAME_WRAP
REC:
 PUSH IY
 LD BC,070H
 ADD IY,BC
 CALL __IYCHK
 LD (IY+06FH),055H      ; touch the end of the new frame
 CALL REC
 POP IY
 RET
FRAME_EXACT:
 LD IY,__IYEND-080H
 LD BC,0
 ADD IY,BC
 CALL __IYCHK
 LD A,1
 LD (0D000H),A
 RET
FRAME_OVER:
 LD IY,__IYEND-07FH
 LD BC,0
 ADD IY,BC
 CALL __IYCHK
 LD A,2
 LD (0D000H),A
 RET
FRAME_WRAP:
 LD IY,0FFC0H
 LD BC,080H
 ADD IY,BC
 CALL __IYCHK
 LD A,3
 LD (0D000H),A
 RET
FRAME_GUARD:
 LD A,4
 LD (GUARD_ADDR+3),A
 RET
 INCLUDE "TAIL.inc"
