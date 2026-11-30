; Editor host: after the result's message (common/editor/EDITOR.ASM E_RESULT).
; x1: the compiler could not write SOURCE.MAP (IDE_MAPWARN,
; chost_mapwarn.inc): " (SOURCE.MAP not written)" added to the message, and
; the note taken. (The compiler's own warning is on its screen, gone by now.)

 CALL K_IDEBLOCK
 LD DE,IDE_MAPWARN
 ADD HL,DE
 LD A,(HL)
 LD (HL),0
 OR A
 LD HL,E_MSG_MAPWARN
 CALL NZ,E_APPENDMSG
