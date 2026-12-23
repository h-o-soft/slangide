; Compiler host: PG_LINES cleared (no line has code yet).
; x1cli (as the x1): included by common/compiler/STMT.ASM at this place (src/x1/compiler/CX1.ASM).

 LD E,PG_LINES                  ; no line has code yet
 XOR A
 CALL K_PAGEFILL
