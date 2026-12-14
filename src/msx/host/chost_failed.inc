; Compiler host: a compile failed (common/compiler/COMP.ASM C_FAILED).
; msx: as the X1's, the errors only of the areas once more with WORK after
; the code (chost_workat.inc says so); else on to C_MSG_FAILED (nothing here:
; the kernel says how many errors) and K_GETKEY (at once), then back to the
; kernel (IDE_HOME), which ends with _TERM 1.

 LD A,(CV_WORKRETRY)
 LD HL,CV_WORKSET
 OR (HL)
 JR NZ,X_FAILED_NO
 LD A,(CV_REGIONBAD)
 OR A
 JR Z,X_FAILED_NO
 LD HL,CV_ERRORS
 CP (HL)
 JR NZ,X_FAILED_NO
 LD HL,(CV_RTEND)
 LD A,H
 OR L
 JR Z,X_FAILED_NO
 EX DE,HL
 CALL K_IDEBLOCK
 LD BC,IDE_WORKAT
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 LD A,COMP_COMPILER
 LD B,METHOD_BANK
 JP K_RUNCOMP
X_FAILED_NO:
