; Editor host: before a compile, the text contiguous (E_LEAVE; the mode on
; the stack: common/editor/EDITOR.ASM E_COMPILE_GO). x1: for ESC R the run's
; backup record (ehost_backup.inc); not written: not run (the
; message says why), the cursor where it was.

 POP AF
 PUSH AF
 CP IDE_RUN
 JR NZ,EH_RUNBACKUP_GO
 LD A,1                         ; (after the result, X_SCRBACK)
 LD (X_SCRPEND),A
 CALL X_BKRUN
 JR NC,EH_RUNBACKUP_GO
 LD HL,(E_SAVCUR)
 CALL E_MOVEGAP
 POP AF
 RET
EH_RUNBACKUP_GO:
