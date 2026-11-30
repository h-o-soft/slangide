; Editor host: E_SAMEDRIVE (common/editor/EFILER.ASM): E_FSRC and E_FDST
; where a move is a rename? Z: yes.
; x1: in one folder (LSX's 17H renames in the old name's folder only: CSCP;
; the kernel refuses two folders): their paths the same up to the
; last "/" (any case). Another folder: copied, checked, deleted.

 LD HL,E_FSRC
 CALL EH_SD_LEN
 LD A,B
 PUSH AF
 LD HL,E_FDST
 CALL EH_SD_LEN
 POP AF
 CP B
 RET NZ
 LD HL,E_FSRC
 LD DE,E_FDST
EH_SD_CMP:
 LD A,(DE)                      ; (capitals or not: letters only)
 CALL E_UPPER
 LD C,A
 LD A,(HL)
 CALL E_UPPER
 CP C
 RET NZ
 INC HL
 INC DE
 DJNZ EH_SD_CMP
 XOR A
 RET
; HL = path -> B = its length up to its last "/" (with it).
EH_SD_LEN:
 LD B,0
 LD C,0
EH_SD_LEN_NEXT:
 LD A,(HL)
 OR A
 RET Z
 INC C
 INC HL
 CP '/'
 JR NZ,EH_SD_LEN_NEXT
 LD B,C
 JR EH_SD_LEN_NEXT
