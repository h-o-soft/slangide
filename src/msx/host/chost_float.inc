; Compiler host: C_FLOATOP, an operation of the FLOAT page.
; x1: included by common/compiler/COMP.ASM at this place (src/x1/compiler/CX1.ASM).

; msx: the keyboard is polled first (CMX's X_SPIN: CTRL+C stops the compile).
; Converting a FLOAT constant to its exact value can run for seconds without
; loading another block, so X_SPIN's own calls before each block are not
; enough there.
C_FLOATOP:
 CALL X_SPIN
 JP X_FLOATOP
