; Compiler host: the map's text into its file (common/compiler/MAP.ASM, after
; PG_MAP is complete). x1cli (as the msx): NAME.MAP, only with SLANG /M: the
; kernel puts the name in the IDE block (IDE_MAPNAME; 0: no map wanted,
; nothing said), and IDE_MAPHIT when the compile read a file of that name
; (C_FOPEN): then it is not written. A map not written whole (X_MAPWRITE:
; a failure or a short write; K_FSYNC or K_FCLOSE failed) is closed and
; removed: no part of one stays beside the COM. NC: written; else on to
; C_MAP_FAIL (the warning).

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
 JR C,X_MAP_BAD
 LD A,(CV_HANDLE)
 CALL K_FSYNC
 JR C,X_MAP_BAD
 LD A,(CV_HANDLE)
 CALL K_FCLOSE
 RET NC
 JR X_MAP_GONE
X_MAP_BAD:
 LD A,(CV_HANDLE)
 CALL K_FCLOSE
X_MAP_GONE:
 CALL K_IDEBLOCK
 LD DE,IDE_MAPNAME
 ADD HL,DE
 CALL K_FUNLINK
 JR C_MAP_FAIL
