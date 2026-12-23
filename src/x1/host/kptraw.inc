; x1 kernel (EMM.ASM): EM_PT_RAW. x1: the IDE's (7 pages in each 64K).
; The table for the EMM used as it is: 7 pages in each 64K, from 600H of it
; (0-5FFH of every 64K is never the IDE's data: that is where a RAM disk's
; marks are). Page n of EM_PAGES: 64K n / 7, 600H + (n mod 7) * 8K.
; EM_RAWEND = where the last page ends.
EM_PER64K       EQU 7
EM_PT_RAW:
 LD HL,EM_PT                    ; all "no page"
 LD B,PG_MAX*3
EM_PT_RAW_CLEAR:
 LD (HL),0FFH
 INC HL
 DJNZ EM_PT_RAW_CLEAR
 LD HL,EM_PAGES
 LD BC,EM_HEAD_SIZE             ; A:BC = the next page's address
 XOR A
 LD (EM_INBANK),A
EM_PT_RAW_NEXT:
 LD E,(HL)
 INC E
 RET Z                          ; 0FFH: the end of the list
 DEC E
 PUSH HL
 PUSH AF
 LD D,0
 LD H,D
 LD L,E
 ADD HL,HL
 ADD HL,DE
 LD DE,EM_PT
 ADD HL,DE
 LD (HL),C
 INC HL
 LD (HL),B
 INC HL
 POP AF
 LD (HL),A
 LD HL,02000H                   ; its end
 ADD HL,BC
 LD (EM_RAWEND),HL
 LD B,H
 LD C,L
 PUSH AF
 ADC A,0
 LD (EM_RAWEND+2),A
 POP AF
 LD HL,EM_INBANK
 INC (HL)
 LD E,A
 LD A,(HL)
 CP EM_PER64K
 LD A,E
 JR C,EM_PT_RAW_ON
 LD (HL),0                      ; the next 64K
 INC A
 LD BC,EM_HEAD_SIZE
EM_PT_RAW_ON:
 POP HL
 INC HL
 JR EM_PT_RAW_NEXT
