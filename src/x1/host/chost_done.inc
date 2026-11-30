; Compiler host: a compile done (before C_COMPILED): the output and the map
; written back, the output's end for ESC W.
; x1: included by common/compiler/COMP.ASM at this place (src/x1/compiler/CX1.ASM).

 CALL X_PHASE_FINISH            ; ("Finishing" while the output is put back
 CALL X_DONE                    ;  and ESC R's CRC is taken)
 CALL X_RERUNSAVE               ; (ESC R: the guard and the output's CRC)
 CALL X_PHASE_END               ; (then the title's row again: chost_text.inc)
