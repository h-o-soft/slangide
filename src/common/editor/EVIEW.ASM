; Editor - find, go to a line, the code address of a line, and the map.

; EXTEND F: ask for the text to find, then find it after the cursor.
E_CMD_FIND:
 LD HL,E_FIND+1                 ; start from the last one
 LD DE,E_INPUT
 LD A,(E_FIND)
 LD C,A
 LD B,0
 LD A,C
 OR A
 JR Z,E_CMD_FIND_ASK
 LDIR
E_CMD_FIND_ASK:
 XOR A
 LD (DE),A
 LD HL,E_MSG_FINDQ
 LD DE,E_INPUT
 LD B,32
 CALL E_PROMPT
 RET C
 LD HL,E_INPUT
 LD DE,E_FIND+1
 LD B,0
E_CMD_FIND_COPY:
 LD A,(HL)
 OR A
 JR Z,E_CMD_FIND_LEN
 LD (DE),A
 INC HL
 INC DE
 INC B
 JR E_CMD_FIND_COPY
E_CMD_FIND_LEN:
 LD A,B
 LD (E_FIND),A
; EXTEND N: the next place after the cursor (from the top when none).
E_CMD_NEXT:
 LD A,(E_FIND)
 OR A
 JR Z,E_CMD_FIND
 CALL E_CURSOR
 INC HL
 CALL E_SEARCH
 JR NC,E_FOUND
 LD HL,0                        ; again from the top
 CALL E_SEARCH
 JR NC,E_FOUND
 LD HL,E_MSG_NOTFOUND
 JP E_SETMSG
E_FOUND:
 CALL E_GOTO
 LD HL,E_MSG_FOUND
 JP E_SETMSG
E_MSG_FINDQ:    DB "Find: ",0
E_MSG_NOTFOUND: DB E_ERR,"Not found.",0
E_MSG_FOUND:    DB "Found.",0

; HL = first text position: -> HL = where E_FIND starts, NC; CF none.
E_SEARCH:
 LD A,(E_FIND)
 LD C,A
 LD B,0
E_SEARCH_AT:
 PUSH HL
 ADD HL,BC
 JR C,E_SEARCH_NONE
 LD DE,(E_LEN)
 EX DE,HL
 OR A
 SBC HL,DE                      ; len - (p + n)
 JR C,E_SEARCH_NONE
 POP HL
 PUSH HL
 LD DE,E_FIND+1
 PUSH BC
E_SEARCH_CMP:
 LD A,C
 OR A
 JR Z,E_SEARCH_HIT
 CALL E_CHAR
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,E_SEARCH_MISS
 INC HL
 INC DE
 DEC C
 JR E_SEARCH_CMP
E_SEARCH_HIT:
 POP BC
 POP HL
 OR A
 RET
E_SEARCH_MISS:
 POP BC
 POP HL
 INC HL
 JR E_SEARCH_AT
E_SEARCH_NONE:
 POP HL
 SCF
 RET

; EXTEND G: go to a line.
E_CMD_GOTO:
 XOR A
 LD (E_INPUT),A
 LD HL,E_MSG_GOTOQ
 LD DE,E_INPUT
 LD B,5
 CALL E_PROMPT
 RET C
 LD HL,E_INPUT
 LD DE,0
E_CMD_GOTO_DIGIT:
 LD A,(HL)
 SUB '0'
 JR C,E_CMD_GOTO_GO
 CP 10
 JR NC,E_CMD_GOTO_GO
 PUSH HL
 LD H,D
 LD L,E
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE
 ADD HL,HL                      ; * 10
 LD E,A
 LD D,0
 ADD HL,DE
 EX DE,HL
 POP HL
 INC HL
 JR E_CMD_GOTO_DIGIT
E_CMD_GOTO_GO:
 LD A,D
 OR E
 RET Z
 EX DE,HL
 JP E_GOTOLINE
E_MSG_GOTOQ: DB "Go to line: ",0

; EXTEND X: where the code of the cursor's line starts (PG_LINES).
E_CMD_ADDR:
 CALL E_LINESOK
 RET C
 LD HL,E_MSG_LINE
 CALL E_SETMSG
 LD HL,(E_LINE)
 CALL E_APPENDDEC
 LD HL,(E_LINE)
 LD A,H
 CP 010H                        ; lines 1..4095 are recorded
 JR NC,E_CMD_ADDR_NONE
 ADD HL,HL
 LD E,PG_LINES
 CALL E_MAP7
 LD A,H
 OR WIN_HI
 LD H,A
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD A,D
 OR E
 JR Z,E_CMD_ADDR_NONE
 PUSH DE
 LD HL,E_MSG_CODEAT
 CALL E_APPENDMSG
 POP HL
 CALL E_HEXSTR
 LD HL,E_DECBUF
 JP E_APPENDMSG
E_CMD_ADDR_NONE:
 LD HL,E_MSG_NOCODE
 JP E_APPENDMSG
E_MSG_LINE:   DB "Line ",0
E_MSG_CODEAT: DB ": code at ",0
E_MSG_NOCODE: DB ": no code starts on this line.",0

; The line table and the map are from this text: NC; else a message, CF.
E_LINESOK:
 CALL K_IDEBLOCK
 LD DE,IDE_LINESOK
 ADD HL,DE
 LD A,(HL)
 OR A
 RET NZ
 LD HL,E_MSG_STALE
 CALL E_SETMSG
 SCF
 RET
E_MSG_STALE: DB E_ERR,"Compile first: the text changed (or was never compiled).",0

; HL = value -> E_DECBUF = 4 hex digits and H (NUL).
E_HEXSTR:
 LD DE,E_DECBUF
 LD A,H
 CALL E_HEX2
 LD A,L
 CALL E_HEX2
 LD A,'H'
 LD (DE),A
 INC DE
 XOR A
 LD (DE),A
 RET
E_HEX2:
 PUSH AF
 RRCA
 RRCA
 RRCA
 RRCA
 CALL E_HEX1
 POP AF
E_HEX1:
 AND 0FH
 ADD A,'0'
 CP '9'+1
 JR C,E_HEX1_PUT
 ADD A,7
E_HEX1_PUT:
 LD (DE),A
 INC DE
 RET

; ---------------------------------------------------------------------------
; EXTEND M: the map of the last compile (PG_MAP: length, then CR lines).
; UP / DOWN / page keys move, 1 / 2 / 3 show it as written / by name / by
; address, a letter goes to the first name starting with it, ENTER goes to
; the line a name is defined on, BREAK or EXTEND leaves.
E_CMD_MAP:
 LD E,PG_MAP
 CALL E_MAP7
 LD HL,(WIN_BASE)
 LD A,H
 OR L
 LD HL,E_MSG_NOMAP
 JP Z,E_SETMSG
 CALL E_MAPINDEX
 XOR A
 LD (E_MAPSORT),A
 LD HL,0
 LD (E_MAPTOP),HL
 LD (E_MAPCUR),HL
 CALL K_IDEBLOCK
 LD DE,IDE_LINESOK
 ADD HL,DE
 LD A,(HL)
 OR A
 LD HL,E_MSG_MAPHELP
 JR NZ,E_MAP_MSG
 LD HL,E_MSG_MAPSTALE
E_MAP_MSG:
 CALL E_SETMSG
E_MAP_LOOP:
 CALL E_MAPDRAW
 CALL E_GETKEY
 CP EK_BREAK
 JP Z,E_MAP_LEAVE
 CP EK_EXT
 JP Z,E_MAP_LEAVE
 CP EK_UP
 JR Z,E_MAP_UP
 CP EK_DOWN
 JR Z,E_MAP_DOWN
 CP EK_PGUP
 JR Z,E_MAP_PGUP
 CP EK_PGDN
 JR Z,E_MAP_PGDN
 CP EK_ENTER
 JR Z,E_MAP_ENTER
 CP '1'
 JP C,E_MAP_LOOP
 CP '4'
 JR C,E_MAP_SORT
 CALL E_UPPER
 CP 'A'
 JP C,E_MAP_LOOP
 CP 'Z'+1
 JP NC,E_MAP_LOOP
 CALL E_MAPLETTER
 JP E_MAP_LOOP
E_MAP_LEAVE:
 XOR A
 LD (E_MSG),A
 RET
E_MAP_UP:
 LD HL,(E_MAPCUR)
 LD A,H
 OR L
 JP Z,E_MAP_LOOP
 DEC HL
 JR E_MAP_SETCUR
E_MAP_DOWN:
 LD HL,(E_MAPCUR)
 INC HL
 JR E_MAP_SETCUR
E_MAP_PGUP:
 LD HL,(E_MAPCUR)
 LD DE,E_ROWS
 OR A
 SBC HL,DE
 JR NC,E_MAP_SETCUR
 LD HL,0
 JR E_MAP_SETCUR
E_MAP_PGDN:
 LD HL,(E_MAPCUR)
 LD DE,E_ROWS
 ADD HL,DE
E_MAP_SETCUR:                   ; HL = entry (clamped to the last)
 LD DE,(E_MAPN)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR C,E_MAP_SETCUR_OK
 EX DE,HL
 DEC HL
E_MAP_SETCUR_OK:
 LD (E_MAPCUR),HL
 JP E_MAP_LOOP
E_MAP_SORT:
 SUB '1'
 LD (E_MAPSORT),A
 CALL E_MAPINDEX
 CALL E_MAPSORTIDX
 LD HL,0
 LD (E_MAPCUR),HL
 JP E_MAP_LOOP
E_MAP_ENTER:                    ; F/V/C/L lines: "K value... line name"
 LD HL,(E_MAPCUR)
 CALL E_MAPLINE                 ; HL = the line (window address)
 LD A,(HL)
 CP 'F'
 JR Z,E_MAP_ENTER_DEF
 CP 'V'
 JR Z,E_MAP_ENTER_DEF
 CP 'L'
 JR Z,E_MAP_ENTER_DEF
 CP 'M'                         ; a #MODULE's line
 JR Z,E_MAP_ENTER_DEF
 CP 'C'
 JP NZ,E_MAP_LOOP
E_MAP_ENTER_DEF:
 CALL E_MAPLINEFIELD            ; -> DE = the line number field
 LD A,D
 OR E
 JP Z,E_MAP_LOOP
 EX DE,HL
 CALL E_GOTOLINE
 JP E_MAP_LEAVE
E_MSG_NOMAP:     DB E_ERR,"No map yet: compile first ("
 INCLUDE "host/ehost_cmdkey.inc"
 DB " C).",0
E_MSG_MAPHELP:   DB "Map. 1 as written, 2 by name, 3 by address, a letter, ENTER: definition. BREAK",0
E_MSG_MAPSTALE:  DB "Map of the last compile: the text changed since, the lines may be off.",0

; Offsets of the map's lines -> E_MAPIDX, E_MAPN (the map page at MMU7).
E_MAPINDEX:
 LD E,PG_MAP
 CALL E_MAP7
 LD BC,(WIN_BASE)                 ; length
 LD HL,WIN_BASE+2
 LD IX,E_MAPIDX
 LD DE,0                        ; entries
E_MAPINDEX_LINE:
 LD A,B
 OR C
 JR Z,E_MAPINDEX_DONE
 LD A,D
 CP E_MAPMAX/256
 JR NC,E_MAPINDEX_DONE
 LD (IX+0),L
 LD (IX+1),H
 INC IX
 INC IX
 INC DE
E_MAPINDEX_SKIP:
 LD A,B
 OR C
 JR Z,E_MAPINDEX_DONE
 LD A,(HL)
 INC HL
 DEC BC
 CP 13
 JR NZ,E_MAPINDEX_SKIP
 JR E_MAPINDEX_LINE
E_MAPINDEX_DONE:
 LD (E_MAPN),DE
 RET

; HL = entry -> HL = its line (window address). Keeps BC, DE.
E_MAPLINE:
 ADD HL,HL
 PUSH DE
 LD DE,E_MAPIDX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 POP DE
 RET

; HL = an F/V/C line -> DE = the field before the name (hex), the line.
E_MAPLINEFIELD:
 ; the name is the last field: find the last space, then the one before
 LD D,H
 LD E,L                         ; DE = last space so far
 LD B,0                         ; previous space
 PUSH HL
 POP IX
E_MAPLINEFIELD_SCAN:
 LD A,(HL)
 CP 13
 JR Z,E_MAPLINEFIELD_END
 CP ' '
 JR NZ,E_MAPLINEFIELD_NEXT
 PUSH DE
 POP IX                         ; IX = the space before the last
 LD D,H
 LD E,L
E_MAPLINEFIELD_NEXT:
 INC HL
 JR E_MAPLINEFIELD_SCAN
E_MAPLINEFIELD_END:
 PUSH IX
 POP HL
 INC HL                         ; the field before the name
 LD DE,0
E_MAPLINEFIELD_HEX:
 LD A,(HL)
 SUB '0'
 JR C,E_MAPLINEFIELD_RET
 CP 10
 JR C,E_MAPLINEFIELD_ADD
 SUB 7
 CP 10
 JR C,E_MAPLINEFIELD_RET
 CP 16
 JR NC,E_MAPLINEFIELD_RET
E_MAPLINEFIELD_ADD:
 EX DE,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 OR L
 LD L,A
 EX DE,HL
 INC HL
 JR E_MAPLINEFIELD_HEX
E_MAPLINEFIELD_RET:
 RET

; A = letter: the first entry (in the order shown) whose name starts with it.
E_MAPLETTER:
 LD C,A
 LD HL,0
E_MAPLETTER_NEXT:
 LD DE,(E_MAPN)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET NC
 PUSH HL
 CALL E_MAPLINE
 CALL E_MAPNAME                 ; HL = name
 LD A,(HL)
 CALL E_UPPER
 POP HL
 CP C
 JR Z,E_MAPLETTER_HIT
 INC HL
 JR E_MAPLETTER_NEXT
E_MAPLETTER_HIT:
 LD (E_MAPCUR),HL
 RET

; HL = a line -> HL = its last field (the name). Keeps BC.
E_MAPNAME:
 LD D,H
 LD E,L
E_MAPNAME_SCAN:
 LD A,(HL)
 CP 13
 JR Z,E_MAPNAME_END
 INC HL
 CP ' '
 JR NZ,E_MAPNAME_SCAN
 LD D,H
 LD E,L
 JR E_MAPNAME_SCAN
E_MAPNAME_END:
 EX DE,HL
 RET

; Sort E_MAPIDX by E_MAPSORT (1 name, 2 address); 0 keeps the order.
; Insertion sort; the lines whose first field is a word (the areas) first.
E_MAPSORTIDX:
 LD A,(E_MAPSORT)
 OR A
 RET Z
 LD BC,1
E_MAPSORT_OUTER:
 LD HL,(E_MAPN)
 OR A
 SBC HL,BC
 RET Z
 RET C
 ; move entry BC up while it sorts before the one above it
 LD H,B
 LD L,C
E_MAPSORT_INNER:
 LD A,H
 OR L
 JR Z,E_MAPSORT_NEXT
 PUSH BC
 PUSH HL
 DEC HL
 CALL E_MAPBEFORE               ; entry HL before entry HL-1? -> CF
 POP HL
 POP BC
 JR NC,E_MAPSORT_NEXT
 CALL E_MAPSWAP
 DEC HL
 JR E_MAPSORT_INNER
E_MAPSORT_NEXT:
 INC BC
 JR E_MAPSORT_OUTER

; HL = i (1 or more): swap entries i-1 and i. Keeps BC, HL.
E_MAPSWAP:
 PUSH BC
 PUSH HL
 ADD HL,HL
 LD DE,E_MAPIDX-2
 ADD HL,DE                      ; &idx[i-1]
 LD E,(HL)
 INC HL
 LD D,(HL)                      ; DE = idx[i-1]
 INC HL
 LD C,(HL)
 INC HL
 LD B,(HL)                      ; BC = idx[i]
 LD (HL),D
 DEC HL
 LD (HL),E                      ; idx[i] = the old idx[i-1]
 DEC HL
 LD (HL),B
 DEC HL
 LD (HL),C                      ; idx[i-1] = the old idx[i]
 POP HL
 POP BC
 RET

; HL = i: CF when entry i+1 sorts before entry i.
E_MAPBEFORE:
 PUSH HL
 CALL E_MAPLINE
 EX DE,HL                       ; DE = line i
 POP HL
 INC HL
 CALL E_MAPLINE                 ; HL = line i+1
 ; area lines (a word first) stay first
 CALL E_MAPISAREA
 LD B,A
 EX DE,HL
 CALL E_MAPISAREA
 EX DE,HL
 CP B                           ; i area, i+1 not: not before
 JR Z,E_MAPBEFORE_SAME
 LD A,B
 OR A
 SCF
 RET NZ                         ; i+1 is an area, i is not: before
 OR A
 RET
E_MAPBEFORE_SAME:
 LD A,(E_MAPSORT)
 CP 2
 JR Z,E_MAPBEFORE_ADDR
 ; by name: compare the last fields
 PUSH DE
 CALL E_MAPNAME
 EX (SP),HL
 CALL E_MAPNAME
 EX DE,HL                       ; DE = name i
 POP HL                         ; HL = name i+1
E_MAPBEFORE_CMP:
 LD A,(DE)
 CP 13
 JR Z,E_MAPBEFORE_NOT           ; i ended first (or both): not before
 LD B,A
 LD A,(HL)
 CP 13
 SCF
 RET Z                          ; i+1 ended first: before
 CP B
 RET NZ                         ; CF if i+1 < i
 INC HL
 INC DE
 JR E_MAPBEFORE_CMP
E_MAPBEFORE_NOT:
 OR A
 RET
E_MAPBEFORE_ADDR:               ; the first hex field after the letter
 PUSH DE
 INC HL
 INC HL
 CALL E_MAPHEXAT
 EX (SP),HL                     ; (SP) = value i+1, HL = line i
 INC HL
 INC HL
 CALL E_MAPHEXAT
 EX DE,HL                       ; DE = value i
 POP HL                         ; HL = value i+1
 OR A
 SBC HL,DE
 RET                            ; CF when i+1 < i

; HL = line -> A = 1 when its first field is longer than one letter.
E_MAPISAREA:
 INC HL
 LD A,(HL)
 DEC HL
 CP ' '
 LD A,0
 RET Z
 INC A
 RET

; HL = 4 hex digits -> HL = value.
E_MAPHEXAT:
 LD DE,0
 LD B,4
E_MAPHEXAT_NEXT:
 LD A,(HL)
 INC HL
 SUB '0'
 CP 10
 JR C,E_MAPHEXAT_ADD
 SUB 7
E_MAPHEXAT_ADD:
 EX DE,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 OR L
 LD L,A
 EX DE,HL
 DJNZ E_MAPHEXAT_NEXT
 EX DE,HL
 RET

; The map list: rows 0-21 from E_MAPTOP, the current entry inverse.
E_MAPDRAW:
 ; keep the current entry on the screen
 LD HL,(E_MAPCUR)
 LD DE,(E_MAPTOP)
 OR A
 SBC HL,DE
 JR NC,E_MAPDRAW_BELOW
 LD HL,(E_MAPCUR)
 LD (E_MAPTOP),HL
 JR E_MAPDRAW_ROWS
E_MAPDRAW_BELOW:
 LD DE,E_ROWS
 OR A
 SBC HL,DE
 JR C,E_MAPDRAW_ROWS
 LD HL,(E_MAPCUR)
 LD DE,E_ROWS-1
 OR A
 SBC HL,DE
 LD (E_MAPTOP),HL
E_MAPDRAW_ROWS:
 LD E,PG_MAP
 CALL E_MAP7
 XOR A
E_MAPDRAW_ROW:
 PUSH AF
 LD C,E_ATTR
 CALL E_BLANKROW
 EX DE,HL                       ; DE = cells
 POP AF
 PUSH AF
 LD L,A
 LD H,0
 LD BC,(E_MAPTOP)
 ADD HL,BC                      ; entry
 LD BC,(E_MAPN)
 PUSH HL
 OR A
 SBC HL,BC
 POP HL
 JR NC,E_MAPDRAW_EMPTY
 LD BC,(E_MAPCUR)
 PUSH HL
 OR A
 SBC HL,BC
 POP HL
 LD C,E_ATTR
 JR NZ,E_MAPDRAW_ATTR
 LD C,E_ATTR_INV
E_MAPDRAW_ATTR:
 CALL E_MAPLINE
 LD B,TM_COLS
E_MAPDRAW_CHAR:
 LD A,(HL)
 CP 13
 JR Z,E_MAPDRAW_EMPTY
 CALL E_PUTC
 INC HL
 DJNZ E_MAPDRAW_CHAR
E_MAPDRAW_EMPTY:
 POP AF
 INC A
 CP E_ROWS
 JR NZ,E_MAPDRAW_ROW
 LD A,E_ROW_STATUS
 LD C,E_ATTR_STATUS
 CALL E_BLANKROW
 EX DE,HL
 LD HL,E_STR_MAP
 CALL E_PUTSTR
 LD HL,(E_MAPN)
 CALL E_PUTDEC
 JP E_DRAWMSG
E_STR_MAP: DB "MAP  entries: ",0
