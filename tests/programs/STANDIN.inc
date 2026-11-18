; Stand-ins for the zxn file fragments (for these test programs only).
; Same calling convention as runtime/libzxn_file.asm, without its EXX.
FOPEN__ORIG:            ; HL = name, DE = mode -> L = handle, CF = error
 PUSH IX
 PUSH HL
 POP IX
 LD B,E
 LD A,'*'
 RST 8
 DB F_OPEN
 LD L,A
 LD H,0
 POP IX
 RET
FCLOSE__ORIG:           ; L = handle
 LD A,L
 RST 8
 DB F_CLOSE
 LD L,A
 LD H,0
 RET
FWRITE__ORIG:           ; HL = handle, DE = address, BC = size
 PUSH IX
 LD A,L
 PUSH DE
 POP IX
 RST 8
 DB F_WRITE
 POP IX
 RET
FREAD__ORIG:
 PUSH IX
 LD A,L
 PUSH DE
 POP IX
 RST 8
 DB F_READ
 POP IX
 RET
FSEEK__ORIG:
FSTAT__ORIG:
 RET
; NextReg write: A = register, E = value.
NR:
 PUSH BC
 LD BC,NR_SELECT
 OUT (C),A
 INC B
 OUT (C),E
 POP BC
 RET
