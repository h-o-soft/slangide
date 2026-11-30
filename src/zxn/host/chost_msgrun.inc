; Compiler host: the messages of a compile that is to run, and of a refused run.
; zxn: included by common/compiler/COMP.ASM at this place (the same bytes as before).

C_MSG_OK:      DB "Compiled. Running.",13,0
C_MSG_FAILED:  DB 13,"Compile failed. Press a key.",13,0
C_MSG_REFUSED: DB 13,"The run was refused (step ",0
C_MSG_CODE:    DB ", code ",0
C_MSG_FOLDER:  DB ").",13,"Saving to C:/SLANGIDE failed. The folder C:/SLANGIDE is needed. Press a key.",13,0
C_MSG_WIDE:    DB ").",13,"Needs a 2MB Next, pages 56-185 free (CONST __RAM2MB). Press a key.",13,0
