; Compiler host: the map's text into its file (common/compiler/MAP.ASM, after
; PG_MAP is complete). msx: NAME.MAP, only with SLANG /M: the kernel puts the
; name in the IDE block (IDE_MAPNAME; 0: no map wanted, nothing said), and
; IDE_MAPHIT when the compile read a file of that name (K_FOPEN): then it is
; not written. NC: written; else on to C_MAP_FAIL (the warning).

 CALL K_IDEBLOCK
 LD DE,IDE_MAPNAME
 ADD HL,DE
 LD A,(HL)
 OR A
 RET Z
 LD DE,IDE_MAPHIT-IDE_MAPNAME   ; a file read had that name: not written (it
 EX DE,HL                       ;  could be that file), with the warning
 ADD HL,DE
 LD A,(HL)
 EX DE,HL
 OR A
 JR NZ,C_MAP_FAIL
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
