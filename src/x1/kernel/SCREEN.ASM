; x1 kernel - the screen. The editor and the kernel write a
; copy (SCR_SHADOW: 80 x 24 cells of character + attribute, as the Next's
; TM_MAP); K_PRESENT puts the rows marked as changed into the text VRAM
; (I/O 3000H) and the attributes (I/O 2000H). Row 24 of the X1's 25 is not
; in the copy: S_INIT and S_DONE blank it directly.

CON_ATTR        EQU 00EH            ; the kernel's text: white (as the Next's)
X1_WHITE        EQU 007H            ; X1 attribute: bit0 blue, bit1 red, bit2 green, bit3 reverse

; Start: 80 columns, the graphics hidden, the copy blank, every
; row to be shown, row 24 blank.
S_INIT:
 CALL S_GHIDE
 CALL S_80COLS
 CALL K_CLS
 CALL K_PRESENT
 JP S_ROW24

; 80 x 25 when LSX is in another width (LSX_WIDTH). LSX's own table
; (LSX_CRTCD) is not written: its warm boot (JP 0 at the end) sets the CRTC
; from it again. The tables and the order are SLANG's runtime INIT_CRTC
; (_C8025L / _C8025H, from LSX-Dodgers' MODE), written with OUT (C),A.
S_80COLS:
 LD A,(LSX_WIDTH)
 CP SCR_COLS
 RET Z
S_80COLS_ANY:
 LD BC,CRT_SWITCH
 IN A,(C)
 LD HL,S_C8025L
 RRCA
 JR C,S_CRTCSET
 LD HL,S_C8025H
; HL = a table as LSX's (LSX_CRTCD: R0-R11, 2 bytes LSX keeps, 8255 C,
; 1FD0H): the CRTC and the mode from it.
S_CRTCSET:
 XOR A                          ; R0..R11
S_80COLS_REG:
 LD BC,CRTC_ADDR
 OUT (C),A
 LD E,(HL)
 INC HL
 INC C                          ; CRTC_DATA
 OUT (C),E
 INC A
 CP 12
 JR NZ,S_80COLS_REG
 INC HL                         ; (2 bytes kept by LSX)
 INC HL
 LD A,(HL)
 INC HL
 LD BC,PPI_C
 OUT (C),A
 LD A,(HL)
 LD BC,CRT_MODE
 OUT (C),A
 RET
S_C8025L:                       ; X1, 15kHz
 DB 06FH,050H,059H,038H,01FH,002H,019H,01CH,000H,007H
 DW 0-80*25,0-80
 DB 00CH,020H
S_C8025H:                       ; turbo, 24kHz
 DB 06BH,050H,059H,088H,01BH,000H,019H,01AH,000H,00FH
 DW 0-80*25,0-80
 DB 00CH,023H

; After a run (K_RETURN): the IDE's screen again, whatever the program left:
; 80 x 25, the graphics hidden (what the program drew, or what the
; G-RAM held from the start, is not under the editor), every row of the
; copy, row 24 blank. (The CRTC for LSX: its warm boot, at the end, sets it
; from LSX's table.)
S_AGAIN:
 CALL S_80COLS_ANY
 LD BC,CRTC_ADDR                ; R12-R13 0: the display's start (a program's
 LD A,12                        ;  double buffer may leave 04H: the IDE's
 LD E,0                         ;  screen and Back to the IDE... read right
S_AGAIN_START:                  ;  at once; the rest at the editor's EX1)
 OUT (C),A
 INC C
 OUT (C),E
 DEC C
 INC A
 CP 14
 JR NZ,S_AGAIN_START
 CALL S_GHIDE
 LD A,0FFH
 LD (S_DIRTY),A
 LD (S_DIRTY+1),A
 LD (S_DIRTY+2),A
 CALL K_PRESENT
 JR S_ROW24

; The palette: all eight graphic colours black, only the text
; seen. Written when the IDE's screen comes (S_INIT, S_AGAIN), never else: a
; program and LSX get it as it is (an X1 program shows the
; graphics itself, GRDISP(1)). A, BC.
S_GHIDE:
 LD BC,PALETTE_B
 XOR A
 OUT (C),A
 INC B
 OUT (C),A
 INC B
 OUT (C),A
 RET

; End: the screen blank as LSX finds it (the CRTC: LSX's warm boot; the
; palette as the IDE's screen has it).
S_DONE:
 CALL K_CLS
 CALL K_PRESENT
S_ROW24:
 LD HL,TVRAM+SCR_ROWS*SCR_COLS
 LD E,' '
 CALL S_FILLROW
 LD HL,AVRAM+SCR_ROWS*SCR_COLS
 LD E,X1_WHITE
S_FILLROW:                      ; HL = I/O address, E = value: 80 times
 LD B,H
 LD C,L
 LD D,SCR_COLS
S_FILLROW_NEXT:
 OUT (C),E
 INC BC
 DEC D
 JR NZ,S_FILLROW_NEXT
 RET

; The copy's rows in use: S_ROWS (SCR_ROWS; C_ROWS while the compiler runs,
; its stack in the rest of the copy: layout.inc CSTK_LOW). The rows below
; them are blanked in the VRAM itself, the copy there not touched.
K_CLS:
 PUSH BC
 PUSH DE
 PUSH HL
 LD HL,SCR_SHADOW
 LD A,(S_ROWS)
 LD B,A
 CALL S_BLANK
 LD A,(S_ROWS)
K_CLS_BELOW:
 CP SCR_ROWS
 JR NC,K_CLS_HOME
 PUSH AF
 CALL S_ROW80
 PUSH HL
 LD DE,TVRAM
 ADD HL,DE
 LD E,' '
 CALL S_FILLROW
 POP HL
 LD DE,AVRAM
 ADD HL,DE
 LD E,X1_WHITE
 CALL S_FILLROW
 POP AF
 INC A
 JR K_CLS_BELOW
K_CLS_HOME:
 LD HL,0
 LD (S_CURSOR),HL
 LD A,0FFH
 LD (S_DIRTY),A
 LD (S_DIRTY+1),A
 LD (S_DIRTY+2),A
 POP HL
 POP DE
 POP BC
 RET

; H = row, L = column. Outside the screen: nothing (as the Next's).
K_LOCATE:
 LD A,(S_ROWS)
 DEC A
 CP H
 RET C
 LD A,L
 CP SCR_COLS
 RET NC
 LD (S_CURSOR),HL
 RET

; HL = a row's first cell in the copy, B = rows: blank (C = 0).
S_BLANK:
 LD C,SCR_COLS
S_BLANK_NEXT:
 LD (HL),' '
 INC HL
 LD (HL),CON_ATTR
 INC HL
 DEC C
 JR NZ,S_BLANK_NEXT
 DJNZ S_BLANK
 RET

; A = row -> HL = 80 * row. Keeps BC, DE.
S_ROW80:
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
 POP DE
 RET

; A = row -> HL = its first cell; the row is marked as changed. Keeps BC, DE.
K_SCRADDR:
 PUSH DE
 PUSH BC
 LD C,A
 CALL S_MARK
 LD L,C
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
 LD DE,SCR_SHADOW
 ADD HL,DE
 POP BC
 POP DE
 RET

; C = row: mark it. Keeps BC, DE, HL.
S_MARK:
 PUSH HL
 PUSH BC
 LD A,(S_ROWS)
 DEC A
 CP C
 JR C,S_MARK_END
 LD A,C
 LD HL,S_DIRTY
 SRL A
 SRL A
 SRL A
 LD B,0
 LD C,A
 ADD HL,BC
 POP BC
 PUSH BC
 LD A,C
 AND 7
 LD B,A
 LD A,1
 JR Z,S_MARK_SET
S_MARK_SHIFT:
 ADD A,A
 DJNZ S_MARK_SHIFT
S_MARK_SET:
 OR (HL)
 LD (HL),A
S_MARK_END:
 POP BC
 POP HL
 RET

; A = character (13: the next line). Keeps BC, DE, HL.
K_PUTC:
 PUSH BC
 PUSH DE
 PUSH HL
 CP 13
 JR Z,K_PUTC_NL
 PUSH AF
 LD HL,(S_CURSOR)
 LD A,H
 CALL K_SCRADDR
 LD A,(S_CURSOR)
 ADD A,A
 LD E,A
 LD D,0
 ADD HL,DE
 POP AF
 LD (HL),A
 INC HL
 LD (HL),CON_ATTR
 LD HL,(S_CURSOR)
 INC L
 LD (S_CURSOR),HL
 LD A,L
 CP SCR_COLS
 JR C,K_PUTC_END
K_PUTC_NL:
 LD HL,(S_CURSOR)
 LD L,0
 INC H
 LD (S_CURSOR),HL
 LD A,(S_ROWS)
 LD B,A
 LD A,H
 CP B
 JR C,K_PUTC_END
 DEC H                          ; scroll up one row (of the rows in use)
 LD (S_CURSOR),HL
 LD A,B
 DEC A
 CALL S_ROW80
 ADD HL,HL
 LD B,H
 LD C,L                         ; BC = (S_ROWS - 1) * 80 cells
 LD HL,SCR_SHADOW+SCR_COLS*2
 LD DE,SCR_SHADOW
 LDIR
 LD B,SCR_COLS
K_PUTC_CLEAR:
 LD A,' '
 LD (DE),A
 INC DE
 LD A,CON_ATTR
 LD (DE),A
 INC DE
 DJNZ K_PUTC_CLEAR
 LD A,0FFH
 LD (S_DIRTY),A
 LD (S_DIRTY+1),A
 LD (S_DIRTY+2),A
K_PUTC_END:
 POP HL
 POP DE
 POP BC
 RET

; HL = NUL-terminated string, then on the screen at once (the
; compiler's lines while it works; the X1's screen is the copy only after
; K_PRESENT). -> HL at the NUL, A = 0, Z. Keeps BC, DE.
K_PUTS:
 CALL K_PUTSQ
 PUSH BC
 PUSH DE
 PUSH HL
 CALL K_PRESENT
 POP HL
 POP DE
 POP BC
 XOR A
 RET
; The same, into the copy only.
K_PUTSQ:
 LD A,(HL)
 OR A
 RET Z
 CALL K_PUTC
 INC HL
 JR K_PUTSQ

; HL = NUL-terminated string: the copy's last row (the editor's message row)
; is it, blank after it, shown at once ("Compiling..." while the
; compiler's parts are read). Keeps BC, DE.
K_STATUS:
 PUSH BC
 PUSH DE
 EX DE,HL
 LD A,(S_ROWS)
 DEC A
 CALL K_SCRADDR
 LD B,SCR_COLS
K_STATUS_NEXT:
 LD A,(DE)
 OR A
 JR Z,K_STATUS_PUT
 INC DE
K_STATUS_PUT:
 OR A
 JR NZ,K_STATUS_CHAR
 LD A,' '
K_STATUS_CHAR:
 LD (HL),A
 INC HL
 LD (HL),CON_ATTR
 INC HL
 DJNZ K_STATUS_NEXT
 CALL K_PRESENT                 ; (K_SCRADDR marked the row)
 POP DE
 POP BC
 RET

; HL = unsigned value, in decimal.
K_PUTDEC:
 PUSH BC
 PUSH DE
 LD B,0                         ; digits put on the stack
K_PUTDEC_DIV:
 PUSH BC
 LD C,10
 CALL S_DIV
 POP BC
 PUSH AF
 INC B
 LD A,H
 OR L
 JR NZ,K_PUTDEC_DIV
K_PUTDEC_OUT:
 POP AF
 ADD A,'0'
 CALL K_PUTC
 DJNZ K_PUTDEC_OUT
 POP DE
 POP BC
 RET

; HL = HL / C, A = remainder.
S_DIV:
 XOR A
 LD B,16
S_DIV_NEXT:
 ADD HL,HL
 RLA
 CP C
 JR C,S_DIV_SKIP
 SUB C
 INC L
S_DIV_SKIP:
 DJNZ S_DIV_NEXT
 RET

; The marked rows to the VRAM: characters to 3000H + 80 * row, attributes
; (through S_ATTRS) to 2000H + 80 * row. Keeps BC, DE, HL.
K_PRESENT:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 LD IX,0                        ; IXL = row
K_PRESENT_ROW:
 LD A,(S_ROWS)                  ; (the rows in use only: K_CLS and the scroll
 DEC A                          ;  mark all 24)
 CP IXL
 JR C,K_PRESENT_END
 LD A,IXL
 LD C,A
 SRL A
 SRL A
 SRL A
 LD E,A
 LD D,0
 LD HL,S_DIRTY
 ADD HL,DE
 LD A,C
 AND 7
 LD B,A
 LD A,(HL)
 INC B
K_PRESENT_BIT:
 RRCA
 DJNZ K_PRESENT_BIT
 JR NC,K_PRESENT_NEXT
 LD A,C
 CALL S_PUTROW
K_PRESENT_NEXT:
 INC IXL
 JR K_PRESENT_ROW
K_PRESENT_END:
 XOR A
 LD (S_DIRTY),A
 LD (S_DIRTY+1),A
 LD (S_DIRTY+2),A
 POP IX
 POP HL
 POP DE
 POP BC
 OR A
 RET

; A = row: its 80 cells to the VRAM.
S_PUTROW:
 PUSH AF
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE                      ; HL = 80 * row
 PUSH HL
 ADD HL,HL
 LD DE,SCR_SHADOW
 ADD HL,DE
 EX DE,HL                       ; DE = the row's first cell
 POP HL
 PUSH HL
 LD BC,TVRAM
 ADD HL,BC
 LD B,H
 LD C,L                         ; BC = text VRAM
 PUSH DE
 LD L,SCR_COLS
S_PUTROW_TEXT:
 LD A,(DE)
 OUT (C),A
 INC DE
 INC DE
 INC BC
 DEC L
 JR NZ,S_PUTROW_TEXT
 POP DE
 POP HL
 LD BC,AVRAM
 ADD HL,BC
 LD B,H
 LD C,L                         ; BC = attributes
 INC DE
 PUSH IX                        ; (K_PRESENT counts its rows in IXL)
 LD IXL,SCR_COLS
 LD H,0FFH                      ; H = the attribute before (none), L = its
S_PUTROW_ATTR:                  ;  colour: a row is mostly one attribute
 LD A,(DE)
 AND 01FH
 CP H
 JR NZ,S_PUTROW_NEW
 LD A,L
S_PUTROW_PUT:
 OUT (C),A
 INC DE
 INC DE
 INC BC
 DEC IXL
 JR NZ,S_PUTROW_ATTR
 POP IX
 POP AF
 RET
S_PUTROW_NEW:                   ; a new attribute: its X1 colour (S_ATTRS)
 LD H,A
 PUSH DE
 LD DE,S_ATTRS
 ADD A,E
 LD E,A
 JR NC,S_PUTROW_ATTRGOT
 INC D
S_PUTROW_ATTRGOT:
 LD A,(DE)
 POP DE
 LD L,A
 JR S_PUTROW_PUT

; The editor's attributes (the Next's palette numbers 0-31, src/common/editor/
; EVARS.inc E_ATTR*) -> X1 attributes. White unless named here.
S_ATTRS:
 DB 7,7,7,7,2,7,3,7             ; 04 red, 06 magenta
 DB 7,7,5,7,6,7,7,7             ; 0A cyan, 0C yellow, 0E white
 DB 00FH,00FH,7,7,7,7,7,7       ; 10/11 the cursor: reverse white
 DB 7,7,7,7,7,7,7,7
