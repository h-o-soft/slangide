; Standalone slash4000 programs use the caller's A4 RAM blocks.
; @name __IYCHK
RET

; @name MZ_MODULE
; @resident shared
; @param_count 1
; The entry JP points to a loader with a signature and a switch entry.
 LD A,H
 OR A
 JR NZ,bad_page
 LD A,L
 CP 32
 JR NC,bad_page
 LD DE,(04001H)
 EX DE,HL
 INC HL
 INC HL
 INC HL
 LD A,(HL)
 CP 04DH
 JR NZ,bad_page
 INC HL
 LD A,(HL)
 CP 05AH
 JR NZ,bad_page
 INC HL
 LD BC,114
 ADD HL,BC
 LD A,E
 JP (HL)
bad_page:
 LD HL,0
 RET

; @name SLANGINIT
; @resident local
; @works MZ_PARENT_SP:2
; @works MZ_FRAME:6
; @works MZ_RESULT:2
; @works MZ_SLOT6:1
; Save the caller frame as well as the original C000H mapping. A4 can
; place the caller's frame inside the program's stack area.
 PUSH IX
 PUSH IY
 LD HL,__WORK__
 LD DE,__WORK__+1
 LD BC,__WORKSIZE__-1
 LD (HL),0
 LDIR
 LD (MZ_PARENT_SP),SP
 LD HL,0
 ADD HL,SP
 LD DE,MZ_FRAME
 LD BC,6
 LDIR
 LD SP,__STACKTOP
 DI
 IN A,(0B4H)
 LD B,A
 LD A,6
 OUT (0B4H),A
 IN A,(0B5H)
 LD (MZ_SLOT6),A
 LD A,B
 OUT (0B4H),A
 EI
 CALL RUNTIME_INIT
 LD IY,__IYWORK
 CALL MAIN
 LD (MZ_RESULT),HL
 DI
 IN A,(0B4H)
 LD B,A
 LD A,6
 OUT (0B4H),A
 LD A,(MZ_SLOT6)
 OUT (0B5H),A
 LD A,B
 OUT (0B4H),A
 LD HL,MZ_FRAME
 LD DE,(MZ_PARENT_SP)
 LD BC,6
 LDIR
 LD SP,(MZ_PARENT_SP)
 POP IY
 POP IX
 LD HL,(MZ_RESULT)
 EI
 RET
