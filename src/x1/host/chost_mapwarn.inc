; Compiler host: SOURCE.MAP was not written (common/compiler/MAP.ASM, before
; its warning is printed). x1: noted in IDE_MAPWARN, so that the editor adds
; it to its message (ehost_mapwarn.inc): after ESC C the compiler's screen
; is gone at once, and the warning with it. (Cleared by chost_linkmode.inc.)

 CALL K_IDEBLOCK
 LD DE,IDE_MAPWARN
 ADD HL,DE
 LD (HL),1
