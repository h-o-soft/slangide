; Compiler host: ESC R again. The IDE block's bytes 2-11 (the last
; compile's results: IDE_LINESOK, IDE_PC ...) kept in CD_NAMESAVE (free at the
; start) before they are cleared, for X_RERUN (chost_rerungo.inc).
; x1: included by common/compiler/COMP.ASM at this place.
 CALL K_IDEBLOCK
 INC HL
 INC HL
 LD DE,CD_NAMESAVE
 LD BC,IDE_DATAPG-2
 LDIR
