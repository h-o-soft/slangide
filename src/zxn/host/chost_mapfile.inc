; Compiler host: SOURCE.MAP written from PG_MAP (its length at offset 0, the
; text from 2): RET when written, on into C_MAP_FAIL when not.
; zxn: included by common/compiler/MAP.ASM at this place (the same bytes as before).

 LD HL,C_MAP_FILE
 LD DE,CD_NAME
 LD BC,11
 LDIR
 LD HL,CD_NAME
 LD B,FA_CREATE_TRUNC
 CALL K_FOPEN
 JR C,C_MAP_FAIL
 LD (CV_HANDLE),A
 LD HL,(CV_MAPPOS)
 DEC HL
 DEC HL
 LD B,H
 LD C,L
 LD E,PG_MAP
 LD HL,2
 CALL K_FWRITE
 JR C,C_MAP_WRITTEN
 LD HL,(CV_MAPPOS)              ; a short write is a failure too
 DEC HL
 DEC HL
 OR A
 SBC HL,BC
 JR Z,C_MAP_SYNC
 SCF
 JR C_MAP_WRITTEN
C_MAP_SYNC:                     ; written in full: sync before closing (a
 LD A,(CV_HANDLE)               ; close alone may stay in NextZXOS's cache
 CALL K_FSYNC                   ; and be lost when the IDE quits)
C_MAP_WRITTEN:
 PUSH AF
 LD A,(CV_HANDLE)
 CALL K_FCLOSE
 POP BC
 JR C,C_MAP_FAIL
 PUSH BC
 POP AF
 RET NC
