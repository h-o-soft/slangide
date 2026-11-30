; Editor host: moving the gap (E_COPYUP, E_COPYDOWN) and both windows for it.
; zxn: included by common/editor/ETEXT.ASM at this place (the same bytes as before).

; Copy BC bytes from buffer position HL to E_GS, ascending, a page piece at
; a time through MMU6 (source) and MMU7 (destination).
E_COPYUP:
 LD DE,(E_GS)
 LD (E_CPS),HL
 LD (E_CPD),DE
E_COPYUP_NEXT:
 LD A,B
 OR C
 RET Z
 PUSH BC                        ; remaining
 LD HL,(E_CPS)
 CALL E_ROOMUP
 PUSH BC
 LD HL,(E_CPD)
 CALL E_ROOMUP
 POP IX
 CALL E_MINBC_IX
 POP IX
 PUSH IX
 CALL E_MINBC_IX                ; BC = piece
 CALL E_WINDOWS                 ; HL = source, DE = destination
 PUSH BC
 LDIR
 POP BC
 LD HL,(E_CPS)
 ADD HL,BC
 LD (E_CPS),HL
 LD HL,(E_CPD)
 ADD HL,BC
 LD (E_CPD),HL
 POP HL
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 JR E_COPYUP_NEXT

; Copy BC bytes ending at buffer position HL (source) / DE (destination),
; descending.
E_COPYDOWN:
 LD (E_CPS),HL
 LD (E_CPD),DE
E_COPYDOWN_NEXT:
 LD A,B
 OR C
 RET Z
 PUSH BC
 LD HL,(E_CPS)
 CALL E_ROOMDOWN
 PUSH BC
 LD HL,(E_CPD)
 CALL E_ROOMDOWN
 POP IX
 CALL E_MINBC_IX
 POP IX
 PUSH IX
 CALL E_MINBC_IX                ; BC = piece
 CALL E_WINDOWS
 PUSH BC
 LDDR
 POP BC
 LD HL,(E_CPS)
 OR A
 SBC HL,BC
 LD (E_CPS),HL
 LD HL,(E_CPD)
 OR A
 SBC HL,BC
 LD (E_CPD),HL
 POP HL
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 JR E_COPYDOWN_NEXT

; E_CPS at MMU6, E_CPD at MMU7 -> HL, DE = their window addresses. Keeps BC.
E_WINDOWS:
 LD HL,(E_CPD)
 CALL E_SPLIT
 CALL E_MAP7
 LD A,H
 OR WIN_HI
 LD H,A
 PUSH HL
 LD HL,(E_CPS)
 CALL E_SPLIT
 CALL E_MAP6
 LD A,H
 OR TWIN6_HI
 LD H,A
 POP DE
 RET
