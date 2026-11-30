; Compiler host: SOURCE.MAP written from PG_MAP (its length at offset 0, the
; text from 2): RET when written, on into C_MAP_FAIL when not.
; x1: made again in place with 16H (FA_CREATE_TRUNC), as the Next's, its lines
; in CR LF (X_MAPWRITE, src/x1/compiler/CX1.ASM). SOURCE.MAP is made again by
; each compile, so it is not written by the editor's safe steps (they read the
; folder many times: slow on a floppy).
; Included by common/compiler/MAP.ASM at this place.

 LD HL,C_MAP_FILE
 LD DE,CD_NAME
 LD BC,11
 LDIR
 LD HL,CD_NAME
 LD B,FA_CREATE_TRUNC
 CALL K_FOPEN
 JR C,C_MAP_FAIL
 LD (CV_HANDLE),A
 CALL X_MAPWRITE
 JR C,X_MAP_WRITTEN
 LD A,(CV_HANDLE)
 CALL K_FSYNC
X_MAP_WRITTEN:
 PUSH AF
 LD A,(CV_HANDLE)
 CALL K_FCLOSE
 POP BC
 JR C,C_MAP_FAIL
 PUSH BC
 POP AF
 RET NC
