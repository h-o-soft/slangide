; Compiler host: A_INCLUDE: E = the output page of the run address H. The
; output's copy goes back and is dropped first: the file goes straight into
; the page.
; x1cli (as the x1): included by common/compiler/ASM.ASM at this place (src/x1/compiler/CX1.ASM).

 CALL X_OUTDROP
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_OUT0
 LD E,A
