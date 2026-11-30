; Editor host: the cursor palette and the screen cells (x1: the kernel's
; copy of the screen; K_PRESENT shows it).
; Included by common/editor/ESCREEN.ASM at this place.

; (the cursor's colours are the kernel's: S_ATTRS). At each E_ENTER, after
; K_CLS: the VRAM is not as X_PRESENT's mirror says (the compiler, a run,
; the kernel's screens drew it): the next X_PRESENT puts every row out.
E_PALETTE:
 XOR A
 LD (X_MSGBLANK),A
 LD (X_ATTROK),A
 CALL X_RCDROP                  ; (the text is taken again: E_RDB's slots)
 LD A,25                        ; EX1 read again (the mirror unknown: X_EX1),
 JP X_EX1                       ;  its X_ENTERED: the attribute table

; Row A, column 0 -> HL = cell address, not marked (E_ROWREST: the end of
; the row before; X_PRESENT has a row the fewer to look at). Keeps
; AF, BC, DE.
E_ROWADDRQ:
 PUSH DE
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL                      ; 32 * row
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE                      ; 160 * row
 LD DE,SCR_SHADOW
 ADD HL,DE
 POP DE
 RET

; Row A, column 0 -> HL = cell address (the row is marked changed). Keeps
; BC, DE.
E_ROWADDR:
 PUSH BC
 PUSH DE
 CP E_ROW_MSG                   ; row 23: drawn blank by E_DRAWMSG (X_MSGBLANK
 JR NZ,E_ROWADDR_GO             ;  2: then 1), or something else (0)
 PUSH AF
 LD A,(X_MSGBLANK)
 SRL A                          ; (0, 1, 2 -> 0, 0, 1)
 LD (X_MSGBLANK),A
 POP AF
E_ROWADDR_GO:
 CALL K_SCRADDR
 POP DE
 POP BC
 RET

; ---------------------------------------------------------------------------
; The changed rows of the kernel's copy to the VRAM, as the
; kernel's K_PRESENT, but cell by cell: SCR_MIRROR holds what the VRAM shows
; (character, the editor's attribute, as the copy), and only a cell that is
; not that is put out (a move of the cursor: two cells and the status's
; digits, not four rows of 160). X_MIRRORED 0 (E_PALETTE at each E_ENTER,
; X_EX1: something else may have drawn): every row is put out whole and the
; mirror made. The kernel does not show the copy while the editor runs
; (only before E_ENTER, on the way out, and in EX1). Keeps BC, DE, HL.
; ---------------------------------------------------------------------------
X_PRESENT:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 CALL K_HOSTINFO
 LD DE,HI_DIRTY
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (X_DIRTYAT),DE
 EX DE,HL                       ; HL = S_DIRTY
 LD A,(X_MIRRORED)
 OR A
 JR NZ,X_PRESENT_ROWS           ; (all drawn, as a scroll: cell by cell too;
                                ;  the kernel's way and the copy measured
                                ;  slower there)
 LD A,0FFH                      ; the mirror unknown: every row, whole, by the
 LD (HL),A                      ;  kernel's K_PRESENT (a row at a time, not a
 INC HL                         ;  cell), and the mirror made
                                ;  the copy
 LD (HL),A
 INC HL
 LD (HL),A
 CALL K_PRESENT
 LD HL,SCR_SHADOW
 LD DE,SCR_MIRROR
 LD BC,SCR_ROWS*SCR_COLS*2
 LDIR
 JR X_PRESENT_MADE
X_PRESENT_ROWS:
 LD HL,(X_DIRTYAT)
 LD C,0                         ; C = row
X_PRESENT_BYTE:
 LD B,(HL)                      ; 8 rows' bits, row C first (bit 0)
 PUSH HL
X_PRESENT_BIT:
 SRL B
 JR NC,X_PRESENT_NEXT
 PUSH BC
 LD A,C
 CALL X_PUTROW
 POP BC
X_PRESENT_NEXT:
 INC C
 LD A,C
 AND 7
 JR NZ,X_PRESENT_BIT
 POP HL
 INC HL
 LD A,C
 CP SCR_ROWS
 JR C,X_PRESENT_BYTE
 LD HL,(X_DIRTYAT)
 XOR A
 LD (HL),A
 INC HL
 LD (HL),A
 INC HL
 LD (HL),A
X_PRESENT_MADE:
 LD A,(X_ATTROK)                ; (no attribute table: unknown again: the
 LD (X_MIRRORED),A              ;  kernel's K_PRESENT each time)
X_PRESENT_DONE:                 ; (all out: the tests time a key's work to here)
 POP IX
 POP HL
 POP DE
 POP BC
 RET

; A = row: its cells that are not as the mirror says, to the VRAM. The copy
; (SCR_SHADOW 3000H) and the mirror (SCR_MIRROR) hold a cell in the same
; form; a cell's VRAM address is the copy's / 2 + 1800H (the text, 3000H...)
; or + 0800H (the attributes, 2000H...): worked out only for a cell put out.
X_PUTROW:
 CALL E_ROWADDRQ
 LD D,H
 LD E,L                         ; DE = the copy's row
 LD BC,SCR_MIRROR-SCR_SHADOW
 ADD HL,BC                      ; HL = the mirror's row (known: X_PRESENT)
 LD B,SCR_COLS/4                ; (four cells a time: their 8 bytes are within
                                ;  256, as a row starts at 160 * row from 3000H
                                ;  or 8800H: INC E, INC L)
X_PUTROW_FOUR:
 LD A,(DE)                      ; the character
 CP (HL)
 CALL NZ,X_PUTCHAR
 INC E
 INC L
 LD A,(DE)                      ; the attribute (the editor's number)
 CP (HL)
 CALL NZ,X_PUTATTR
 INC E
 INC L
 LD A,(DE)                      ; the character
 CP (HL)
 CALL NZ,X_PUTCHAR
 INC E
 INC L
 LD A,(DE)                      ; the attribute (the editor's number)
 CP (HL)
 CALL NZ,X_PUTATTR
 INC E
 INC L
 LD A,(DE)                      ; the character
 CP (HL)
 CALL NZ,X_PUTCHAR
 INC E
 INC L
 LD A,(DE)                      ; the attribute (the editor's number)
 CP (HL)
 CALL NZ,X_PUTATTR
 INC E
 INC L
 LD A,(DE)                      ; the character
 CP (HL)
 CALL NZ,X_PUTCHAR
 INC E
 INC L
 LD A,(DE)                      ; the attribute (the editor's number)
 CP (HL)
 CALL NZ,X_PUTATTR
 INC DE
 INC HL
 DJNZ X_PUTROW_FOUR
 RET

; A = the copy's character at DE (not the mirror's at HL): to the mirror and
; the text VRAM (DE / 2 + 1800H). Keeps B, DE, HL.
X_PUTCHAR:
 LD (HL),A
 PUSH BC
 LD B,018H
X_PUTOUT:                       ; A to DE / 2 + B * 256; then POP BC
 PUSH AF
 LD A,D
 SRL A
 LD C,E
 RR C
 ADD A,B
 LD B,A
 POP AF
 OUT (C),A
 POP BC
 RET

; A = the copy's attribute at DE (not the mirror's at HL): to the mirror,
; and as the X1's (X_ATTRTAB: EX1's X_ATTRS, as the kernel's S_ATTRS) to the attribute VRAM
; (DE / 2 + 0800H: DE is odd). Keeps B, DE, HL.
X_PUTATTR:
 LD (HL),A
 PUSH BC
 PUSH HL
 AND 01FH
 LD L,A
 LD H,X_ATTRTAB/256
 LD A,(HL)
 POP HL
 LD B,008H
 JR X_PUTOUT

; E_DRAW_ALL's start (ehost_scroll.inc): Z when EX1's X_SCROLLGO
; moved the rows a line (the view moved a line with the cursor) and the
; new row is drawn: A = the row it draws again (down 20: its next line
; starts row 21, drawn too; up 0). NZ: draw everything (EX1 not there: it
; is read at each E_ENTER, by E_PALETTE).
X_SCROLL:
 LD A,(X_EX1HERE)
 DEC A
 RET NZ
 CALL EX1_BASE+22
 RET NZ
 PUSH AF
 CALL E_DRAWROWAT               ; -> HL = the next line's start
 POP AF
 OR A
 RET Z                          ; up: row 0
 INC A                          ; down: row 21 from it
 EX DE,HL
 CALL E_ROWPOSAT
 LD (HL),E
 INC HL
 LD (HL),D
 EX DE,HL
 CALL E_DRAWLINE
 XOR A
 RET

; E_DRAW, the view as when last drawn (ehost_curmove.inc): after a move
; (E_REDRAW 1) with the text as it was (E_LEN as last drawn: a typed or
; deleted character also says 1), the rows' cells are as they are on the
; copy: the cell the cursor left gets its attribute back (E_DRAWCURSOR kept
; it), the cursor's cell is made inverse. Z when so (reading the rows' text
; from the EMM and drawing them again took most of a move's time); NZ: the
; rows to be drawn as always.
X_CURMOVE:
 LD HL,(E_LEN)
 LD DE,(E_LASTLEN)
 OR A
 SBC HL,DE
 RET NZ
 LD A,(X_MIRRORED)              ; (the mirror unknown: the rows drawn as
 DEC A                          ;  always; X_PRESENT puts them out whole)
 RET NZ
 LD HL,(X_CURCELL)              ; the two cells straight to the copy, the mirror
 LD A,(X_CURATTR)               ;  and the VRAM: no row marked (X_PRESENT has
                                ;  only the bars to look at)
 CALL X_CELLATTR
 LD A,(E_CURROW)                ; the cursor's cell, as E_DRAWCURSOR finds it
 CALL E_ROWADDRQ                ;  (the row not marked)
 EX DE,HL
 LD HL,(E_COL)
 LD BC,(E_HS)
 OR A
 SBC HL,BC
 ADD HL,HL
 ADD HL,DE
 INC HL                         ; the cell's attribute
 LD (X_CURCELL),HL
 LD A,(HL)
 LD (X_CURATTR),A
 LD A,E_ATTR_INV
 CALL X_CELLATTR
 XOR A
 RET

; HL = a cell's attribute in the copy (odd), A = the editor's attribute: to
; the copy, the mirror and the VRAM. Keeps HL.
X_CELLATTR:
 LD (HL),A                      ; the copy
 PUSH HL
 LD D,H
 LD E,L                         ; DE = the copy's (X_PUTATTR: the VRAM from it)
 LD BC,SCR_MIRROR-SCR_SHADOW
 ADD HL,BC                      ; HL = the mirror's
 CALL X_PUTATTR
 POP HL
 RET
