; Compiler host: PG_LINES cleared (no line has code yet).
; zxn: included by common/compiler/STMT.ASM at this place (the same bytes as before).

 LD E,PG_LINES                  ; no line has code yet
 CALL C_WIN
 LD HL,WIN_BASE
 LD DE,WIN_BASE+1
 LD BC,01FFFH
 LD (HL),0
 LDIR
