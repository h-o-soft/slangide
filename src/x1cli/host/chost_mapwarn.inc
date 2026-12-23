; Compiler host: the map was not written (common/compiler/MAP.ASM C_MAP_FAIL,
; before its warning). x1cli (as the msx): the warning names NAME.MAP (the common text says
; SOURCE.MAP), so it is said here and the common one is not reached.

 LD HL,X_MSG_MAPWARN
 CALL K_PUTS
 CALL K_IDEBLOCK
 LD DE,IDE_MAPNAME
 ADD HL,DE
 CALL K_PUTS
 LD HL,X_MSG_MAPWARN2
 JP K_PUTS
X_MSG_MAPWARN:  DB "Warning: ",0
X_MSG_MAPWARN2: DB " was not written.",13,0
