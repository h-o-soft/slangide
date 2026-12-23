; Compiler host: C_EMIT (the output).
; x1cli: included by common/compiler/COMP.ASM at this place. BREAK is looked
; at (X_SPIN, chost_text.inc) every 256th byte put out too. The jump chains
; and the built libraries' units are put out without loading another block,
; so XCACHE's own looks before each block do not come for more than a
; second in a big program (CHIPTEST). The count is kept in the LD's
; operand. Keeps every register and the flags.

C_EMIT:
 PUSH AF
X_EMITN:
 LD A,0
 INC A
 LD (X_EMITN+1),A
 CALL Z,X_SPIN
 POP AF
 JP X_EMIT
