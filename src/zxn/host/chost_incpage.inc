; Compiler host: A_INCLUDE: E = the output page of the run address H.
; zxn: included by common/compiler/ASM.ASM at this place (the same bytes as before).

 LD A,H
 SUB 080H
 RLCA
 RLCA
 RLCA
 AND 3
 ADD A,PG_U4
 LD E,A
