; Compiler host: the messages at the end of a compile (common/compiler/COMP.ASM).
; x1cli (as the msx): the compile never runs the program (IDE_COMPILEONLY); after a failed
; one the kernel prints the count of errors itself, so C_MSG_FAILED is empty.

C_MSG_OK:      DB "Compiled.",13,0
C_MSG_FAILED:  DB 0
C_MSG_REFUSED: DB 13,"Not run (step ",0
C_MSG_CODE:    DB ", code ",0
C_MSG_FOLDER:  DB ").",13,0
C_MSG_WIDE     EQU C_MSG_FOLDER
