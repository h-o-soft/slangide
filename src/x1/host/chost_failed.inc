; Compiler host: a compile failed. When its only errors are of
; the areas (E_REGION: CV_REGIONBAD = CV_ERRORS), the program did not write
; WORK, and this compile is not already the second, the compiler starts
; again (K_RUNCOMP: its parts and CX1 fresh) with WORK right after the code
; and the runtime (CV_RTEND), as slangc places it: IDE_WORKAT, taken at the
; start (chost_workat.inc). The code is as long again (the globals' addresses
; are words), so the program then fits where its arrays left the stack's
; area or FFFFH (FURUI, slcopy). Else the failure as always.
; x1: included by common/compiler/COMP.ASM at this place.
 CALL X_PHASE_END               ; (the title's row again before the key: chost_text.inc)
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
