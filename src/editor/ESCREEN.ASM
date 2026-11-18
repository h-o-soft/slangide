; Editor - drawing. Straight into the tilemap (TM_MAP, 80 x 24, a cell is
; character + attribute). Rows 0-21 show the text from E_TOP, row 22 the
; status, row 23 messages and prompts. The cursor cell uses palette 16/17
; (black on white), which the editor sets up; the console uses 0-15.

; Palette 16/17 for the cursor.
E_PALETTE:
 LD BC,NR_SELECT
 LD A,043H
 OUT (C),A
 INC B
 IN A,(C)
 AND 00FH
 OR 030H                        ; write the first tilemap palette
 OUT (C),A
 DEC B
 LD A,040H
 OUT (C),A
 INC B
 LD A,16
 OUT (C),A
 DEC B
 LD A,041H
 OUT (C),A
 INC B
 LD A,0FFH
 OUT (C),A
 XOR A
 OUT (C),A
 RET

; Row A, column 0 -> HL = cell address. Keeps BC, DE.
E_ROWADDR:
 PUSH DE
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL                      ; 16 * row
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE                      ; 80 * row
 ADD HL,HL                      ; 2 bytes a cell
 LD DE,TM_MAP
 ADD HL,DE
 POP DE
 RET

; Make the cursor visible: line, top and horizontal scroll.
E_FOLLOW:
 CALL E_CURCOL
 LD (E_COL),HL
 ; above the top: the cursor's line becomes the top
 LD HL,(E_LINE)
 LD DE,(E_TOPLINE)
 OR A
 SBC HL,DE
 JR NC,E_FOLLOW_BELOW
 CALL E_CURSOR
 CALL E_LINESTART
 LD (E_TOP),HL
 LD HL,(E_LINE)
 LD (E_TOPLINE),HL
 JR E_FOLLOW_COLUMN
E_FOLLOW_BELOW:                 ; HL = line - topline
 LD DE,E_ROWS
 OR A
 SBC HL,DE
 JR C,E_FOLLOW_COLUMN
 INC HL                         ; lines to move the top down
 LD B,H
 LD C,L
 LD HL,(E_TOP)
E_FOLLOW_DOWN:
 PUSH BC
 CALL E_NEXTLINE
 POP BC
 PUSH HL
 LD HL,(E_TOPLINE)
 INC HL
 LD (E_TOPLINE),HL
 POP HL
 DEC BC
 LD A,B
 OR C
 JR NZ,E_FOLLOW_DOWN
 LD (E_TOP),HL
E_FOLLOW_COLUMN:
 LD HL,(E_COL)
 LD DE,(E_HS)
 OR A
 SBC HL,DE
 JR NC,E_FOLLOW_RIGHT
 LD HL,(E_COL)                  ; left of the window: from a multiple of 16
 LD A,L
 AND 0F0H
 LD L,A
 LD (E_HS),HL
 RET
E_FOLLOW_RIGHT:
 LD DE,TM_COLS
 OR A
 SBC HL,DE
 RET C
 LD HL,(E_COL)                  ; right of it: keep 16 columns of room
 LD DE,TM_COLS-16
 OR A
 SBC HL,DE
 LD A,L
 AND 0F0H
 LD L,A
 LD DE,16
 ADD HL,DE
 LD (E_HS),HL
 RET

; Draw everything. Each row is written over in place (no blanking first), so
; a row that did not change does not change on the screen, wherever the
; raster is; the cursor's cell is made inverse right after its row.
E_DRAW:
 CALL E_FOLLOW
 LD HL,(E_LINE)
 LD DE,(E_TOPLINE)
 OR A
 SBC HL,DE
 LD A,L
 LD (E_CURROW),A
 LD HL,(E_TOP)
 XOR A
E_DRAW_ROW:
 PUSH AF
 CALL E_DRAWLINE                ; HL = line start -> next line start
 JR C,E_DRAW_REST               ; the text ended on this row
 POP AF
 INC A
 CP E_ROWS
 JR NZ,E_DRAW_ROW
 JR E_DRAW_BARS
E_DRAW_REST:
 POP AF
E_DRAW_BLANK:
 INC A
 CP E_ROWS
 JR NC,E_DRAW_BARS
 PUSH AF
 LD C,E_ATTR
 CALL E_BLANKROW
 POP AF
 JR E_DRAW_BLANK
E_DRAW_BARS:
 CALL E_DRAWSTATUS
 JP E_DRAWMSG

; Row A, C = attribute: all spaces. -> HL = the row's first cell.
E_BLANKROW:
 CALL E_ROWADDR
 PUSH HL
 LD B,TM_COLS
E_BLANKROW_NEXT:
 LD (HL),' '
 INC HL
 LD (HL),C
 INC HL
 DJNZ E_BLANKROW_NEXT
 POP HL
 RET

; Row A, its line from text position HL. -> HL = the next line's start, NC;
; CF when the text ends on this row. The shown columns are written, then the
; rest of the row with spaces; the reader (E_RDFILL) walks the buffer a
; piece at a time.
E_DRAWLINE:
 LD (E_DLROW),A
 PUSH HL
 CALL E_ROWADDR
 EX DE,HL                       ; DE = the row's cells
 POP HL
 CALL E_RDOPEN                  ; C = 0: the first read fills
 LD B,TM_COLS
 PUSH DE
 LD DE,(E_HS)                   ; columns left of the screen
E_DL_SKIP:
 LD A,D
 OR E
 JR Z,E_DL_SHOW
 CALL E_RDCHAR
 JR Z,E_DL_EOLPOP
 DEC DE
 JR E_DL_SKIP
E_DL_EOLPOP:                    ; the line ends left of the screen: no mark
 POP DE
 PUSH AF
 CALL E_RDTEXTPOS
 PUSH HL
 JR E_DL_REST
E_DL_SHOW:
 POP DE
E_DL_CHAR:
 INC C
 DEC C
 CALL Z,E_RDFILL
 LD A,(HL)
 CP ' '
 JR C,E_DL_CTRL
E_DL_PUT:
 LD (DE),A
 INC DE
 LD A,E_ATTR
 LD (DE),A
 INC DE
 INC HL
 DEC C
 DJNZ E_DL_CHAR
E_DL_TAIL:                      ; right of the screen: on to the line end
 CALL E_RDCHAR
 JR NZ,E_DL_TAIL
 JR E_DL_EOL
E_DL_CTRL:                      ; a line end, the text end, or a mark
 CP 13
 JR Z,E_DL_EOL
 CP 10
 JR Z,E_DL_EOL
 OR A
 JR NZ,E_DL_MARK
 LD A,(E_RDEOT)
 OR A
 LD A,0
 JR NZ,E_DL_EOL                 ; the end (a 0 in the text is a mark)
E_DL_MARK:                      ; TAB: its mark, yellow; others: ?, magenta
 PUSH BC
 CP 9
 LD A,E_MARK_TAB
 LD C,E_ATTR_MARK
 JR Z,E_DL_MARKPUT
 LD A,'?'
 LD C,E_ATTR_CTRL
E_DL_MARKPUT:
 CALL E_PUTC
 POP BC
 INC HL
 DEC C
 DJNZ E_DL_CHAR
 JR E_DL_TAIL
E_DL_EOL:                       ; A = CR, LF or 0 (the end); B cells left at DE
 PUSH AF
 CALL E_RDTEXTPOS               ; HL = the line end's text position
 PUSH HL
 OR A
 LD HL,E_STR_EOF                ; the text end: [EOF], cyan
 LD C,E_ATTR_EOF
 JR Z,E_DL_ENDMARK
 LD HL,E_STR_EOL                ; a line end: its mark, yellow
 LD C,E_ATTR_MARK
E_DL_ENDMARK:
 CALL E_PUTSTRN                 ; as much as the row has room for
E_DL_REST:
 LD C,E_ATTR
 CALL E_FILLB                   ; the rest of the row
 LD A,(E_DLROW)
 LD HL,E_CURROW
 CP (HL)
 CALL Z,E_DRAWCURSOR
 POP HL
 POP AF
 OR A
 SCF
 RET Z
 JP E_PASTEOL

E_STR_EOF: DB "[EOF]",0
E_STR_EOL: DB E_MARK_EOL,0

; The cursor's cell (row E_CURROW; E_FOLLOW keeps it on the screen) inverse.
E_DRAWCURSOR:
 LD A,(E_CURROW)
 CALL E_ROWADDR
 EX DE,HL                       ; DE = the row
 LD HL,(E_COL)
 LD BC,(E_HS)
 OR A
 SBC HL,BC
 ADD HL,HL
 ADD HL,DE
 INC HL
 LD (HL),E_ATTR_INV
 RET

; B cells from DE: spaces, attribute C. Keeps C, HL.
E_FILLB:
 INC B
 DEC B
 RET Z
E_FILLB_NEXT:
 LD A,' '
 LD (DE),A
 INC DE
 LD A,C
 LD (DE),A
 INC DE
 DJNZ E_FILLB_NEXT
 RET

; DE = a cell of row A (or past its end) -> B = cells from DE to the row's
; end (0 past it). Keeps C, DE.
E_ROWREST:
 INC A
 CALL E_ROWADDR                 ; the next row's first cell
 OR A
 SBC HL,DE
 LD B,0
 RET C
 SRL L                          ; 160 bytes at most
 LD B,L
 RET

; Status row: name, changed mark, line, column, length, keys; written in
; place (no blanking first), the keys cut at the row's end.
E_DRAWSTATUS:
 LD A,E_ROW_STATUS
 CALL E_ROWADDR
 EX DE,HL
 LD C,E_ATTR_STATUS
 LD HL,E_NAME
 LD A,(HL)
 OR A
 JR NZ,E_DRAWSTATUS_NAME
 LD HL,E_STR_NONAME
E_DRAWSTATUS_NAME:
 CALL E_PUTSTR
 LD A,(E_DIRTY)
 OR A
 LD A,'*'
 JR NZ,E_DRAWSTATUS_MARK
 LD A,' '
E_DRAWSTATUS_MARK:
 CALL E_PUTC
 LD HL,E_STR_LINE
 CALL E_PUTSTR
 LD HL,(E_LINE)
 CALL E_PUTDEC
 LD HL,E_STR_COL
 CALL E_PUTSTR
 LD HL,(E_COL)
 INC HL
 CALL E_PUTDEC
 LD HL,E_STR_LEN
 CALL E_PUTSTR
 LD HL,(E_LEN)
 CALL E_PUTDEC
 LD A,E_ROW_STATUS
 CALL E_ROWREST
 LD HL,E_STR_HELP
 CALL E_PUTSTRN
 JP E_FILLB

; Message row (E_MSG), written in place.
E_DRAWMSG:
 LD A,E_ROW_MSG
 CALL E_ROWADDR
 EX DE,HL
 LD A,(E_MSGATTR)
 LD C,A
 LD B,TM_COLS
 LD HL,E_MSG
 CALL E_PUTSTRN
 JP E_FILLB

; A = character at DE (attribute C). DE += 2. Keeps BC, HL.
E_PUTC:
 LD (DE),A
 INC DE
 LD A,C
 LD (DE),A
 INC DE
 RET
; HL = NUL-terminated string at DE (attribute C), up to the row's end is
; the caller's care. Keeps BC.
E_PUTSTR:
 LD A,(HL)
 OR A
 RET Z
 CALL E_PUTC
 INC HL
 JR E_PUTSTR
; HL = NUL-terminated string at DE (attribute C), B cells at most -> B =
; cells left.
E_PUTSTRN:
 INC B
 DEC B
 RET Z
 LD A,(HL)
 OR A
 RET Z
 CALL E_PUTC
 INC HL
 DEC B
 JR E_PUTSTRN
; HL = unsigned value in decimal at DE. Keeps BC.
E_PUTDEC:
 PUSH BC
 PUSH DE
 LD IX,E_TMP
 XOR A
 LD (E_TMP+10),A                ; digits put so far
 LD DE,10000
 CALL E_DIGIT
 LD DE,1000
 CALL E_DIGIT
 LD DE,100
 CALL E_DIGIT
 LD DE,10
 CALL E_DIGIT
 LD A,L
 ADD A,'0'
 LD (IX+0),A
 LD (IX+1),0
 POP DE
 POP BC
 LD HL,E_TMP
 JR E_PUTSTR
E_DIGIT:
 LD A,'0'-1
E_DIGIT_SUB:
 INC A
 OR A
 SBC HL,DE
 JR NC,E_DIGIT_SUB
 ADD HL,DE
 LD C,A
 LD A,(E_TMP+10)
 OR A
 JR NZ,E_DIGIT_PUT
 LD A,C
 CP '0'
 RET Z                          ; a leading zero
E_DIGIT_PUT:
 LD (IX+0),C
 INC IX
 LD A,1
 LD (E_TMP+10),A
 RET

E_STR_NONAME: DB "(no name)",0
E_STR_LINE:   DB " Line ",0
E_STR_COL:    DB " Col ",0
E_STR_LEN:    DB " Len ",0
E_STR_HELP:   DB "   EXTEND: R run C compile S save L load F find M map Q quit",0

; HL = message (NUL) -> E_MSG. A message that starts with E_ERR is an
; error: shown red (the E_ERR byte is not part of it). E_APPENDMSG keeps the
; colour.
E_SETMSG:
 LD A,(HL)
 CP E_ERR
 LD A,E_ATTR
 JR NZ,E_SETMSG_ATTR
 INC HL
 LD A,E_ATTR_ERR
E_SETMSG_ATTR:
 LD (E_MSGATTR),A
 LD DE,E_MSG
 LD B,TM_COLS
E_SETMSG_NEXT:
 LD A,(HL)
 LD (DE),A
 OR A
 RET Z
 INC HL
 INC DE
 DJNZ E_SETMSG_NEXT
 XOR A
 LD (DE),A
 RET
