; Editor host: a save that could not put the new file in place (x1). When
; the old file cannot get its name back either, both files stay: the old
; text in E_NAME3 (~SLBn.TMP), the new in E_NAME2 (~SLCn.TMP), and the
; message says so (host/ehost_savemsg.inc).
; Included by common/editor/EFILE.ASM at this place.

E_SAVEFILE_UNDO:                ; the new file could not take the name
 LD A,(E_TMP+7)
 OR A
 JR Z,E_SAVEFILE_GONE
 LD HL,E_NAME3
 LD DE,(E_DEST)
 CALL K_FRENAME
 JR NC,E_SAVEFILE_GONE
 LD A,1                         ; not put back: both kept
 LD (E_XKEPT),A
 SCF
 RET
E_SAVEFILE_FAIL:
 LD A,(E_TMP+6)
 CALL K_FCLOSE
E_SAVEFILE_GONE:
 LD HL,E_NAME2
 CALL K_FUNLINK
 SCF
 RET
