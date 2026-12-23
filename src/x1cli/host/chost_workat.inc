; Compiler host: after C_TARGET. IDE_WORKAT not 0 (the compile
; before failed on the areas only: chost_failed.inc): WORK there, after the
; code, this compile marked as the second (CV_WORKRETRY: not again), and
; IDE_WORKAT 0 again (the next compile's WORK is the target's).
; x1cli (as the x1): included by common/compiler/COMP.ASM at this place.
 CALL K_IDEBLOCK
 LD DE,IDE_WORKAT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD A,D
 OR E
 JR Z,X_WORKAT_NONE
 XOR A
 LD (HL),A
 DEC HL
 LD (HL),A
 LD (CV_WORK),DE
 INC A
 LD (CV_WORKRETRY),A
 LD HL,X_MSG_WORKAT
 CALL K_PUTS
 JR X_WORKAT_NONE
X_MSG_WORKAT: DB "The arrays did not fit: WORK after the code, compiled again.",13,0
X_WORKAT_NONE:
