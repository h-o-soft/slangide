; Editor host: a save that could not put the new file in place.
; zxn: included by common/editor/EFILE.ASM at this place (the same bytes as before).

E_SAVEFILE_UNDO:                ; the new file could not take the name
 LD A,(E_TMP+7)
 OR A
 JR Z,E_SAVEFILE_GONE
 LD HL,E_NAME3
 LD DE,(E_DEST)
 CALL K_FRENAME
 JR E_SAVEFILE_GONE
E_SAVEFILE_FAIL:
 LD A,(E_TMP+6)
 CALL K_FCLOSE
E_SAVEFILE_GONE:
 LD HL,E_NAME2
 CALL K_FUNLINK
 SCF
 RET
