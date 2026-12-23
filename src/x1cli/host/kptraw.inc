; x1 kernel (EMM.ASM): EM_PT_RAW. x1cli: the EMM used as it is, packed: page
; n of EM_PAGES in the 8K slot n + 1 (EMM address (n + 1) * 8K). Slot 0 is
; the header (EM_HEAD_SIZE bytes: the IDE's magic, then 0; the IDE's own
; header, so the IDE and the compiler each take the EMM as SLANG's without
; asking); the rest of it is not used. 64K is a whole number of slots, so a
; page never crosses a 64K. EM_RAWEND = where the last page ends.
EM_PT_RAW:
 LD HL,EM_PT                    ; all "no page"
 LD B,PG_MAX*3
EM_PT_RAW_CLEAR:
 LD (HL),0FFH
 INC HL
 DJNZ EM_PT_RAW_CLEAR
 LD HL,EM_PAGES
 LD BC,02000H                   ; A:BC = slot 1
 XOR A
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
 LD HL,02000H                   ; the next slot (and this page's end)
 ADD HL,BC
 LD B,H
 LD C,L
 ADC A,0
 LD (EM_RAWEND),HL
 LD (EM_RAWEND+2),A
 POP HL
 INC HL
 JR EM_PT_RAW_NEXT
