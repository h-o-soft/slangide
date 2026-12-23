 INCLUDE "x1/compiler/CX1.ASM"
 ORG MZ25_FILE_CODE,0AD00H
 JP MZ25_Open
 JP MZ25_Close
 JP MZ25_Read

; One raw reader, shared by the preprocessor and assembler. The slash
; SOURCE service needs a stable path and buffer, independent of MMU5.
MZ25_Open:
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,B
 CP FA_READ
 SCF
 JR NZ,MZ25_Return
 LD A,(0038H)               ; slash common FILE gateway
 CP 0C3H
 SCF
 JR NZ,MZ25_Return
 LD DE,(0039H)
 LD A,D
 CP 18H
 SCF
 JR NZ,MZ25_Return
 LD A,E
 CP 10H
 SCF
 JR NZ,MZ25_Return
 LD DE,MZ25_FILE_BUF
 LD B,GA_NAME_MAX+1
MZ25_Name:
 LD A,(HL)
 LD (DE),A
 INC HL
 INC DE
 OR A
 JR Z,MZ25_Named
 DJNZ MZ25_Name
 SCF
 JR MZ25_Return
MZ25_Named:
 LD HL,MZ25_FILE_CTX
 LD DE,MZ25_FILE_CTX+1
 LD BC,255
 LD (HL),0
 LDIR
 LD HL,MZ25_FILE_BUF
 LD (MZ25_FILE_CTX),HL
 LD B,8                     ; RAW_OPEN
 CALL MZ25_Source
 JR C,MZ25_Return
 LD A,1
 LD (MZ25_FILE_ACTIVE),A
 JR MZ25_Return
MZ25_Close:
 PUSH BC
 PUSH DE
 PUSH HL
 LD B,2                     ; CLOSE
 CALL MZ25_Source
 JR C,MZ25_Return
 XOR A
 LD (MZ25_FILE_ACTIVE),A
MZ25_Return:
 POP HL
 POP DE
 POP BC
 RET

; E = logical page, HL = offset, BC = request within that page.
; A short service read need not mean EOF. Return the accumulated count.
MZ25_Read:
 PUSH DE
 PUSH HL
 LD (MZ25_Page),DE
 LD (MZ25_Dest),HL
 LD (MZ25_Left),BC
 LD HL,0
 LD (MZ25_Done),HL
MZ25_More:
 LD BC,(MZ25_Left)
 LD A,B
 OR C
 JR Z,MZ25_ReadDone
 LD A,(MZ25_FILE_CTX+8)
 OR A
 JR NZ,MZ25_ReadDone
 LD A,B
 OR A
 JR Z,MZ25_Small
 LD BC,256
MZ25_Small:
 LD (MZ25_FILE_CTX+4),BC
 LD HL,MZ25_FILE_BUF
 LD (MZ25_FILE_CTX+2),HL
 LD B,9                     ; RAW_READ
 CALL MZ25_Source
 JR C,MZ25_ReadDone
 LD BC,(MZ25_FILE_CTX+6)
 LD A,B
 OR C
 JR Z,MZ25_ReadDone
 LD HL,(MZ25_Left)
 OR A
 SBC HL,BC
 JR C,MZ25_ReadDone
 LD (MZ25_Left),HL
 LD HL,(MZ25_Done)
 ADD HL,BC
 LD (MZ25_Done),HL
 LD HL,(MZ25_Dest)
 PUSH HL
 ADD HL,BC
 LD (MZ25_Dest),HL
 POP HL
 LD A,(MZ25_Page)
 LD DE,MZ25_FILE_BUF
 CALL K_SWRITE
 JR MZ25_More
MZ25_ReadDone:
 LD BC,(MZ25_Done)
 POP HL
 POP DE
 RET

MZ25_Source:
 PUSH IX
 PUSH IY
 LD HL,MZ25_FILE_CTX
 LD C,0
 RST 38H
 DB 9                       ; SLFS_SOURCE
 DI
 POP IY
 POP IX
 RET
MZ25_Left: DW 0
MZ25_Done: DW 0
MZ25_Dest: DW 0
MZ25_Page: DW 0
MZ25_FILE_END:
