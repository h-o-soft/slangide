; Compiler host: the messages of a compile that is to run, and of a refused run.
; x1: K_RUNIMAGE refuses only what cannot be (step 'R': not ORG 0100H, no
; code, a page not in the storage, the keyboard's sub CPU not answering). Included by common/compiler/COMP.ASM at
; this place.

C_MSG_OK:      DB "Compiled.",13,0
C_MSG_FAILED:  DB 13,"Compile failed. Press a key.",13,0
C_MSG_REFUSED: DB 13,"Not run (step ",0
C_MSG_CODE:    DB ", code ",0
C_MSG_FOLDER:  DB "). Press a key.",13,0
C_MSG_WIDE     EQU C_MSG_FOLDER
