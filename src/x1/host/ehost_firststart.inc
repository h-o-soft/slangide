; Editor host: the editor's first start, before E_ENTER reads the text
; (common/editor/EDITOR.ASM E_FIRST). x1: a run that never came back (an IPL
; reset): its text offered back (ehost_backup.inc).

 CALL X_BKSTART
 LD A,16                        ; LSX's CRTC table kept for ESC Q
 CALL X_EX1
