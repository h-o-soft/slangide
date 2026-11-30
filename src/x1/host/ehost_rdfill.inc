; Editor host: one piece of the text for drawing a line (x1: read into
; E_RDBUF; one window, and mapping a page there is 8K of the EMM).
; Included by common/editor/ETEXT.ASM at this place.

; The next piece from E_RDPOS: HL = it (E_RDBUF), C = bytes (1-E_RDBUF_SIZE). At the
; text end HL = a 0 byte, C = 1, E_RDEOT = 1. Keeps B, DE.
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
 JP NC,E_RDFILL_END             ; the text end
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
 LD A,C                         ; and E_RDBUF_SIZE (B is 0 here)
 CP E_RDBUF_SIZE+1
 JR C,E_RDFILL_FITS
 LD C,E_RDBUF_SIZE
E_RDFILL_FITS:
 PUSH BC
 PUSH HL
 ADD HL,BC
 LD (E_RDPOS),HL
 POP HL
 CALL E_SPLIT                   ; E = page, HL = offset
 POP BC
 PUSH BC
 LD A,E
 LD DE,E_RDBUF
 CALL K_SREAD
 LD HL,E_RDBUF
 LD (E_RDPTR),HL
 POP BC
 LD A,C
 POP BC
 LD C,A
 POP DE
 RET
