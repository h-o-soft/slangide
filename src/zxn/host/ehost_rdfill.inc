; Editor host: one piece of the text for drawing a line.
; zxn: included by common/editor/ETEXT.ASM at this place (the same bytes as before).

; The next piece from E_RDPOS: HL = its window address (MMU7), C = bytes
; (1-255). At the text end HL = a 0 byte, C = 1, E_RDEOT = 1. Keeps B, DE.
E_RDFILL:
 PUSH DE
 PUSH BC
 LD HL,(E_RDPOS)
 LD DE,(E_GS)
 OR A
 SBC HL,DE
 JR NZ,E_RDFILL_POS
 LD HL,(E_GE)                   ; at the gap: past it
 LD (E_RDPOS),HL
E_RDFILL_POS:
 LD HL,(E_RDPOS)
 LD DE,E_CAP
 OR A
 SBC HL,DE
 JR NC,E_RDFILL_END             ; the text end
 ; the text position of the piece
 LD HL,(E_RDPOS)
 LD DE,(E_GS)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR C,E_RDFILL_LOW
 PUSH HL
 LD HL,(E_GE)
 OR A
 SBC HL,DE                      ; the gap
 EX DE,HL
 POP HL
 PUSH HL
 OR A
 SBC HL,DE
 LD (E_RDTXT),HL
 POP HL
 LD DE,E_CAP                    ; the part ends at E_CAP
 JR E_RDFILL_LEN
E_RDFILL_LOW:
 LD (E_RDTXT),HL                ; the part ends at the gap (DE)
E_RDFILL_LEN:
 EX DE,HL
 OR A
 SBC HL,DE                      ; HL = bytes to the part's end
 LD B,H
 LD C,L
 EX DE,HL                       ; HL = buffer position
 CALL E_ROOMUP_MIN              ; BC = min(BC, to the page end, 255)
 PUSH BC
 PUSH HL
 ADD HL,BC
 LD (E_RDPOS),HL
 POP HL
 CALL E_SPLIT
 CALL E_MAP7
 LD A,H
 OR WIN_HI
 LD H,A
 LD (E_RDPTR),HL
 POP BC
 LD A,C
 POP BC
 LD C,A
 POP DE
 RET
