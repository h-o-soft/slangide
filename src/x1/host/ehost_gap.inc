; Editor host: moving the gap (E_COPYUP, E_COPYDOWN). x1: each piece (within
; one page at both ends) is one K_SCOPY.
; Included by common/editor/ETEXT.ASM at this place.

; Copy BC bytes from buffer position HL to E_GS, ascending.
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
 LD HL,(E_CPS)
 LD DE,(E_CPD)
 XOR A                          ; from the front
 CALL E_SCOPY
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
 LD HL,(E_CPS)                  ; the piece's first bytes: end - piece + 1
 OR A
 SBC HL,BC
 INC HL
 PUSH HL
 LD HL,(E_CPD)
 OR A
 SBC HL,BC
 INC HL
 EX DE,HL
 POP HL
 LD A,1                         ; from the back
 CALL E_SCOPY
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

; BC bytes from buffer position HL to DE (each within one page), A = 1 from
; the back: K_SCOPY. Keeps BC.
E_SCOPY:
 CALL X_RCDROPAT                ; (E_RDB's slots that are written to)
 PUSH BC
 PUSH AF
 LD (E_SCARGS+6),BC
 PUSH DE
 CALL E_SPLIT
 LD (E_SCARGS+1),HL
 LD A,E
 LD (E_SCARGS),A
 POP HL
 CALL E_SPLIT
 LD (E_SCARGS+4),HL
 LD A,E
 LD (E_SCARGS+3),A
 POP AF
 LD IX,E_SCARGS
 CALL K_SCOPY
 POP BC
 RET
