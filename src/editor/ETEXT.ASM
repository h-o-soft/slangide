; Editor - the text as a gap buffer over PG_TEXT.. (8 pages).
;
; Buffer positions 0..E_CAP-1. The text is [0, E_GS) and [E_GE, E_CAP); the
; gap between them sits at the cursor. A text position p is the buffer
; position p below the gap and p + (E_GE - E_GS) above it. MMU6 and MMU7
; are windows onto the pages (source and destination when the gap moves).
; Lines end in CR, LF or CR LF.

; E = logical page at MMU6 / MMU7. Keep BC, DE, HL.
E_MAP6:
 LD A,(E_WIN6)
 CP E
 RET Z
 LD A,E
 LD (E_WIN6),A
 LD A,056H
 JR E_MAPWIN
E_MAP7:
 LD A,(E_WIN7)
 CP E
 RET Z
 LD A,E
 LD (E_WIN7),A
 LD A,057H
E_MAPWIN:
 PUSH BC
 PUSH DE
 PUSH AF
 CALL K_PAGEPHYS
 LD E,A
 POP AF
 LD BC,NR_SELECT
 OUT (C),A
 INC B
 OUT (C),E
 POP DE
 POP BC
 RET

; HL = buffer position -> E = its page, HL = offset in the page.
E_SPLIT:
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_TEXT
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 RET

; HL = buffer position -> A = byte. Keeps BC, DE, HL.
E_RDB:
 PUSH HL
 PUSH DE
 CALL E_SPLIT
 CALL E_MAP7
 LD A,H
 OR 0E0H
 LD H,A
 LD A,(HL)
 POP DE
 POP HL
 RET
; HL = buffer position, A = byte. Keeps BC, DE, HL.
E_WRB:
 PUSH HL
 PUSH DE
 PUSH AF
 CALL E_SPLIT
 CALL E_MAP7
 LD A,H
 OR 0E0H
 LD H,A
 POP AF
 LD (HL),A
 POP DE
 POP HL
 RET

; HL = text position -> HL = buffer position. Keeps BC, DE.
E_BUFPOS:
 PUSH DE
 LD DE,(E_GS)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR C,E_BUFPOS_LOW
 PUSH HL
 LD HL,(E_GE)
 OR A
 SBC HL,DE                      ; gap size
 EX DE,HL
 POP HL
 ADD HL,DE
E_BUFPOS_LOW:
 POP DE
 RET

; HL = text position (< E_LEN) -> A = character. Keeps BC, DE, HL.
E_CHAR:
 PUSH HL
 CALL E_BUFPOS
 CALL E_RDB
 POP HL
 RET

; HL = text position -> Z when it holds a line end (CR or LF) or is the end
; of the text. A = the character (0 at the end). Keeps BC, DE, HL.
E_ISEOL:
 PUSH DE
 LD DE,(E_LEN)
 OR A
 SBC HL,DE
 ADD HL,DE
 POP DE
 JR C,E_ISEOL_CHAR
 XOR A
 RET
E_ISEOL_CHAR:
 CALL E_CHAR
 CP 13
 RET Z
 CP 10
 RET

; ---------------------------------------------------------------------------
; The reader: the text in order, a piece at a time (up to 255 bytes, never
; across an 8K page, the gap or the end), through MMU7. For drawing and line
; scans, where E_CHAR a character at a time is slow. State: E_RDPOS (buffer
; position after the piece), E_RDTXT / E_RDPTR (the piece's text position
; and window address), E_RDEOT; HL = window address, C = bytes left.

; The reader: text position HL. C = 0 (the next read fills).
E_RDOPEN:
 CALL E_BUFPOS
 LD (E_RDPOS),HL
 XOR A
 LD (E_RDEOT),A
 LD C,A
 RET

; The reader's character -> A. Z at a line end or the text end (A = 0; not
; passed); else passed, NZ. Keeps B, DE.
E_RDCHAR:
 INC C
 DEC C
 CALL Z,E_RDFILL
 LD A,(HL)
 CP 13
 RET Z
 CP 10
 RET Z
 OR A
 JR NZ,E_RDCHAR_ON
 LD A,(E_RDEOT)
 DEC A
 LD A,0
 RET Z
E_RDCHAR_ON:
 INC HL
 DEC C
 CP 13                          ; NZ
 RET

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
 OR 0E0H
 LD H,A
 LD (E_RDPTR),HL
 POP BC
 LD A,C
 POP BC
 LD C,A
 POP DE
 RET
E_RDFILL_END:
 LD HL,E_RDEOT
 LD (HL),1
 INC HL                         ; E_RDZERO
 LD (HL),0
 POP BC
 LD C,1
 POP DE
 RET

; HL = buffer position, BC = bytes -> BC = min(BC, to the 8K page end, 255).
; Keeps HL.
E_ROOMUP_MIN:
 PUSH HL
 PUSH BC
 CALL E_ROOMUP                  ; BC = to the page end
 POP HL                         ; HL = bytes
 OR A
 SBC HL,BC
 ADD HL,BC
 JR C,E_ROOMUP_MIN_HL
 LD H,B
 LD L,C
E_ROOMUP_MIN_HL:                ; HL = the smaller
 LD A,H
 OR A
 LD C,L
 LD B,0
 JR Z,E_ROOMUP_MIN_RET
 LD C,255
E_ROOMUP_MIN_RET:
 POP HL
 RET

; The reader's text position -> HL.
E_RDTEXTPOS:                    ; keeps BC, DE
 PUSH DE
 LD DE,(E_RDPTR)
 OR A
 SBC HL,DE
 LD DE,(E_RDTXT)
 ADD HL,DE
 POP DE
 RET

; ---------------------------------------------------------------------------
; Moving the gap. HL = new cursor (text position, 0..E_LEN).
E_MOVEGAP:
 LD DE,(E_GS)
 OR A
 SBC HL,DE
 RET Z
 JR C,E_MOVEGAP_DOWN
 ; up: [GE, GE+n) -> [GS, GS+n), ascending
 LD B,H
 LD C,L                         ; n
 PUSH BC
 LD HL,(E_GE)                   ; source
 CALL E_COPYUP
 POP BC
 LD HL,(E_GS)
 ADD HL,BC
 LD (E_GS),HL
 LD HL,(E_GE)
 ADD HL,BC
 LD (E_GE),HL
 RET
E_MOVEGAP_DOWN:                 ; [p, GS) -> [GE-n, GE), descending
 EX DE,HL
 ADD HL,DE                      ; HL = p
 PUSH HL
 LD HL,(E_GS)
 POP DE                         ; DE = p
 PUSH DE
 OR A
 SBC HL,DE
 LD B,H
 LD C,L                         ; n
 POP HL                         ; p
 PUSH BC
 PUSH HL
 LD HL,(E_GS)
 DEC HL                         ; last source byte
 LD DE,(E_GE)
 DEC DE                         ; last destination byte
 CALL E_COPYDOWN
 POP HL
 LD (E_GS),HL
 POP BC
 LD HL,(E_GE)
 OR A
 SBC HL,BC
 LD (E_GE),HL
 RET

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
 OR 0E0H
 LD H,A
 PUSH HL
 LD HL,(E_CPS)
 CALL E_SPLIT
 CALL E_MAP6
 LD A,H
 OR 0C0H
 LD H,A
 POP DE
 RET

E_ROOMUP:                       ; HL -> BC = 2000H - (HL & 1FFF)
 LD A,H
 AND 01FH
 LD B,A
 LD C,L
 PUSH HL
 LD HL,02000H
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 POP HL
 RET
E_ROOMDOWN:                     ; HL -> BC = (HL & 1FFF) + 1
 LD A,H
 AND 01FH
 LD B,A
 LD C,L
 INC BC
 RET
E_MINBC_IX:                     ; BC = min(BC, IX)
 PUSH HL
 PUSH IX
 POP HL
 OR A
 SBC HL,BC
 POP HL
 RET NC
 PUSH IX
 POP BC
 RET

; ---------------------------------------------------------------------------
; Lines. Text positions in HL.

; Start of the line holding HL -> HL. A position between the CR and LF of
; a CR LF belongs to the line the pair ends. Keeps BC, DE.
E_LINESTART:
 LD A,H
 OR L
 RET Z
 CALL E_ISEOL
 CP 10
 JR NZ,E_LINESTART_BACK
 DEC HL
 CALL E_CHAR
 INC HL
 CP 13
 JR NZ,E_LINESTART_BACK
 DEC HL                         ; on the CR
E_LINESTART_BACK:
 LD A,H
 OR L
 RET Z
 DEC HL
 CALL E_CHAR
 INC HL
 CP 13
 RET Z
 CP 10
 RET Z
 DEC HL
 JR E_LINESTART_BACK

; From HL in a line to the start of the next one -> HL (E_LEN when none);
; CF when there is no next line. Keeps BC, DE.
E_NEXTLINE:
 PUSH BC
 PUSH DE
 CALL E_RDOPEN
E_NEXTLINE_SCAN:
 CALL E_RDCHAR
 JR NZ,E_NEXTLINE_SCAN
 POP DE
 POP BC
 OR A
 JR NZ,E_NEXTLINE_EOL
 LD HL,(E_LEN)                  ; end of the text
 SCF
 RET
E_NEXTLINE_EOL:
 PUSH AF
 CALL E_RDTEXTPOS
 POP AF
; HL at a line end (A = CR or LF): past it (CR LF counts once). NC.
E_PASTEOL:
 INC HL
 CP 13
 JR NZ,E_PASTEOL_OK
 CALL E_ISEOL
 CP 10
 JR NZ,E_PASTEOL_OK
 INC HL
E_PASTEOL_OK:
 OR A
 RET

; Size of the character unit before / at HL -> A = 1 or 2 (CR LF).
E_UNITBEFORE:
 PUSH HL
 DEC HL
 CALL E_CHAR
 CP 10
 LD A,1
 JR NZ,E_UNIT_DONE
 LD A,H
 OR L
 LD A,1
 JR Z,E_UNIT_DONE
 DEC HL
 CALL E_CHAR
 CP 13
 LD A,1
 JR NZ,E_UNIT_DONE
 INC A
E_UNIT_DONE:
 POP HL
 RET
E_UNITAT:
 PUSH HL
 CALL E_CHAR
 CP 13
 LD A,1
 JR NZ,E_UNIT_DONE
 INC HL
 CALL E_ISEOL
 CP 10
 LD A,1
 JR NZ,E_UNIT_DONE
 INC A
 JR E_UNIT_DONE

; Cursor (text position) -> HL.
E_CURSOR:
 LD HL,(E_GS)
 RET

; Column of the cursor -> HL.
E_CURCOL:
 CALL E_CURSOR
 PUSH HL
 CALL E_LINESTART
 EX DE,HL
 POP HL
 OR A
 SBC HL,DE
 RET

; Count the lines up to text position HL -> HL = its line number (1-based).
E_LINEOF:
 LD D,H
 LD E,L                         ; DE = target
 LD HL,0
 LD BC,1
E_LINEOF_NEXT:
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR NC,E_LINEOF_DONE
 PUSH BC
 CALL E_NEXTLINE
 POP BC
 JR C,E_LINEOF_DONE
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR Z,E_LINEOF_AT
 JR NC,E_LINEOF_DONE
E_LINEOF_AT:
 INC BC
 JR E_LINEOF_NEXT
E_LINEOF_DONE:
 LD H,B
 LD L,C
 RET

; Start of line N (HL, 1-based) -> HL = text position, DE = the line it got
; to (the last line when the text is shorter).
E_LINEPOS:
 LD B,H
 LD C,L
 LD HL,0
 LD DE,1
E_LINEPOS_NEXT:
 LD A,B
 CP D
 JR NZ,E_LINEPOS_ON
 LD A,C
 CP E
 RET Z
E_LINEPOS_ON:
 PUSH HL
 PUSH BC
 CALL E_NEXTLINE
 POP BC
 JR C,E_LINEPOS_LAST
 POP AF
 INC DE
 JR E_LINEPOS_NEXT
E_LINEPOS_LAST:
 POP HL
 RET

; ---------------------------------------------------------------------------
; Changes at the cursor.

; A = character: insert it. CF (message set) when the text is full.
E_INSERT:
 LD HL,(E_GS)
 LD DE,(E_GE)
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR NZ,E_INSERT_ROOM
 LD HL,E_MSG_FULL
 CALL E_SETMSG
 SCF
 RET
E_INSERT_ROOM:
 CALL E_WRB
 INC HL
 LD (E_GS),HL
 LD HL,(E_LEN)
 INC HL
 LD (E_LEN),HL
 JP E_CHANGED

; Delete A bytes before the cursor / at the cursor.
E_DELBEFORE:
 LD C,A
 LD B,0
 LD HL,(E_GS)
 OR A
 SBC HL,BC
 LD (E_GS),HL
 JR E_DELETED
E_DELAT:
 LD C,A
 LD B,0
 LD HL,(E_GE)
 ADD HL,BC
 LD (E_GE),HL
E_DELETED:
 LD HL,(E_LEN)
 OR A
 SBC HL,BC
 LD (E_LEN),HL
E_CHANGED:
 LD A,1
 LD (E_DIRTY),A
 PUSH HL
 CALL K_IDEBLOCK                ; the map and the line table are now stale
 LD DE,IDE_LINESOK
 ADD HL,DE
 LD (HL),0
 POP HL
 OR A
 RET

E_MSG_FULL: DB E_ERR,"The text is full (64K).",0
