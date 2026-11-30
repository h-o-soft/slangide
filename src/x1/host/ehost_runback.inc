; Editor host: in E_ENTER, the text still in one piece (gap at the end),
; before the cursor moves the gap (common/editor/EDITOR.ASM). x1: after ESC
; R, the text checked against the run's backup record and the record marked
; done (ehost_backup.inc): an IPL reset while the gap moves then
; finds it done.

 CALL X_BKBACK
 CALL X_SCRBACK                 ; (the screen after a run)
