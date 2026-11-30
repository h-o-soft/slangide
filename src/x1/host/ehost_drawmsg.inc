; Editor host: at E_DRAWMSG's start (common/editor/ESCREEN.ASM). x1: no
; message, and the row drawn blank since (X_MSGBLANK 1): nothing to
; draw (it was drawn and compared at each key). Else said to be drawn blank
; (2: E_ROWADDR makes it 1, any other row 23 drawing 0).
 LD A,(E_MSG)
 OR A
 JR NZ,X_DRAWMSG_GO
 LD A,(X_MSGBLANK)
 CP 1
 RET Z
 LD A,2
 LD (X_MSGBLANK),A
X_DRAWMSG_GO:
