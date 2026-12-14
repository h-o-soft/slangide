; Compiler host helper, shared: the byte at a time readers and writers of a
; host whose storage is reached by copies (K_SREAD / K_SWRITE / K_SMAP), not
; by mapping a page where the compiler reads it. Each has a copy of 256 bytes
; of one page (X_OUT, X_MAP, X_TEXT, X_SLB). INCLUDEd by src/x1/compiler/CX1.ASM
; (x1) and src/msx/compiler/CMX.ASM (msx), which give the buffers (X_OUTBUF,
; X_MAPBUF, X_TEXTBUF, X_SLBBUF), X_SPIN (called before a block is read),
; X_EXTREAD and X_TOUCHED (28 bytes, 0 at the start of a compile).
; A copy: the page (0FFH: none), the high byte of the block's offset in the
; page, written since read (1), the buffer's high byte.
XC_PAGE         EQU 0
XC_HI           EQU 1
XC_DIRTY        EQU 2
XC_BUF          EQU 3

X_OUT:  DB 0FFH,0,0,X_OUTBUF/256
X_MAP:  DB 0FFH,0,0,X_MAPBUF/256
X_TEXT: DB 0FFH,0,0,X_TEXTBUF/256
X_SLB:  DB 0FFH,0,0,X_SLBBUF/256

; ---------------------------------------------------------------------------
; IX = copy, E = page, H = the offset's high byte in the page (00-1FH), L =
; its low byte -> HL = that byte in the copy (the block read in; the one there
; before written back first if written). Keeps BC, DE.
X_CGET:
 LD A,(IX+XC_PAGE)
 CP E
 JR NZ,X_CGET_LOAD
 LD A,(IX+XC_HI)
 CP H
 JR Z,X_CGET_HIT
X_CGET_LOAD:
 CALL X_SPIN                    ; (something moving: chost_text.inc)
 CALL X_CFLUSH
 LD (IX+XC_PAGE),E
 LD (IX+XC_HI),H
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,E
 LD L,0
 LD D,(IX+XC_BUF)
 LD E,L
 LD BC,256
 CALL K_SREAD
 POP HL
 POP DE
 POP BC
X_CGET_HIT:
 LD H,(IX+XC_BUF)
 RET

; IX = copy: written back if written. Keeps BC, DE, HL.
X_CFLUSH:
 LD A,(IX+XC_DIRTY)
 OR A
 RET Z
 LD (IX+XC_DIRTY),0
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,(IX+XC_PAGE)
 LD H,(IX+XC_HI)
 LD L,0
 LD D,(IX+XC_BUF)
 LD E,L
 LD BC,256
 CALL K_SWRITE
 POP HL
 POP DE
 POP BC
 RET

; IX = copy, E = page: a copy of that page written back and dropped. X_CDROPNOW:
; whatever page it holds. Keeps BC, DE, HL.
X_CDROP:
 LD A,(IX+XC_PAGE)
 CP E
 RET NZ
X_CDROPNOW:
 CALL X_CFLUSH
 LD (IX+XC_PAGE),0FFH
 RET

; ---------------------------------------------------------------------------
; C_WIN: E = page into the window (WIN_BASE), open to write. A page the
; storage does not have (#MODULE's PG_MODULE: after a #MODULE, an error on
; the X1, the compiler goes on to the end of the text) gives the scratch page
; PG_DATA: the window's page is never written by mistake. Keeps BC, DE, HL.
X_WIN:
 PUSH IX
 LD IX,X_OUT
 CALL X_CDROP
 LD IX,X_MAP
 CALL X_CDROP
 LD IX,X_TEXT
 CALL X_CDROP
 LD IX,X_SLB
 CALL X_CDROP
 POP IX
X_WIN_MAP:                      ; (the tests count the maps here: 11 T)
 PUSH DE
 LD A,E
 LD E,1
 CALL K_SMAP
 LD A,PG_DATA
 CALL C,K_SMAP
 POP DE
 RET

; C_OVERLAY: E = PG_COMP1..PG_COMP4 to OVL_BASE (read in unless it is there).
X_OVERLAY:
 LD A,(CV_OVL)
 CP E
 RET Z
X_OVERLAY_READ:                 ; (the tests count the reads here: 4 T)
 LD A,E
 LD (CV_OVL),A
 PUSH BC
 PUSH DE
 PUSH HL
 LD HL,0
 LD DE,OVL_BASE
 LD BC,02000H
 CALL K_SREAD
 POP HL
 POP DE
 POP BC
 RET

; ---------------------------------------------------------------------------
; C_FLOATOP: CALL C_FLOATOP / DB n, as on the Next (the FLOAT page at
; OVL_BASE for the operation, then the page before again). Three are asked
; for in every program and need nothing of the FLOAT page when there is no
; #MODULE (the X1 has none: an error) and no FLOAT: FOP_CALL records calls
; for the #MODULE checks (C_LINKCALLS: none without a #MODULE), FOP_MODTOP
; does nothing outside a #MODULE (F_MODTOP), and FOP_RTKIND is NC for a
; runtime name without a FLOAT result other than FTOI (F_RTKIND). They are
; answered here, as MODULE.ASM and FLOAT.ASM answer them.
X_FLOATOP:
 EX (SP),HL
 PUSH AF
 LD A,(HL)
 CP FOP_CALL
 JR Z,X_FOP_NONE
 CP FOP_MODTOP
 JR Z,X_FOP_MODTOP
 CP FOP_RTKIND
 JR Z,X_FOP_RTKIND
X_FOP_PAGE:
 LD (CV_FOP),A
 POP AF
 INC HL
 EX (SP),HL
 PUSH HL
 LD HL,(CV_OVL)                 ; L = the page now
 EX (SP),HL
 PUSH DE
 PUSH BC
 PUSH AF
 LD E,PG_COMP4
 CALL X_OVERLAY
 POP AF
 POP BC
 POP DE
 CALL F_ENTRY
 EX (SP),HL                     ; HL = the page before
 PUSH AF
 PUSH BC
 PUSH DE
 LD E,L
 CALL X_OVERLAY
 POP DE
 POP BC
 POP AF
 POP HL
 RET
X_FOP_MODTOP:                   ; in a #MODULE: the FLOAT page
 LD A,(CV_MODON)
 OR A
 LD A,FOP_MODTOP
 JR NZ,X_FOP_PAGE
X_FOP_NONE:                     ; every register (and the flags) as they came
 POP AF
 INC HL
 EX (SP),HL
 RET
X_FOP_RTKIND:                   ; keeps A, HL; CF: FLOAT arguments
 LD A,(CV_SLBFLAGS)
 RRA                            ; bit 0: a FLOAT result
 JR C,X_FOP_RTPAGE
 PUSH HL
 PUSH DE
 PUSH BC
 LD HL,X_NAME_FTOI
 LD DE,CD_RTNAME
 LD B,5
X_FOP_FTOI:
 LD A,(DE)
 CP (HL)
 JR NZ,X_FOP_NOTFTOI
 INC HL
 INC DE
 DJNZ X_FOP_FTOI
 POP BC
 POP DE
 POP HL
X_FOP_RTPAGE:
 LD A,FOP_RTKIND
 JR X_FOP_PAGE
X_FOP_NOTFTOI:
 POP BC
 POP DE
 POP HL
 POP AF
 OR A                           ; NC, A as it came
 INC HL
 EX (SP),HL
 RET
X_NAME_FTOI: DB 4,"FTOI"

; ---------------------------------------------------------------------------
; The output. HL = run address -> NC: HL = its byte in X_OUT; CF: not in the
; output (below the target's start or from its limit on, or in a #MODULE:
; an error on the X1). Keeps BC, DE.
X_OUTADDR:
 LD A,(CV_MAPWIN)
 OR A
 SCF
 RET NZ
 PUSH DE
 LD A,(CV_TGMIN+1)              ; (the target's start and limit: 100H steps)
 LD D,A
 LD A,H
 CP D
 JR C,X_OUTADDR_END
 LD A,(CV_TGLIMIT+1)
 LD D,A
 LD A,H
 CP D
 CCF
 JR C,X_OUTADDR_END
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_OUT0
 LD E,A
 LD D,H                         ; (D: the block, run address / 256)
 LD A,H
 AND 01FH
 LD H,A
 PUSH IX
 LD IX,X_OUT
 LD A,(IX+XC_PAGE)              ; there already: as it is
 CP E
 JR NZ,X_OUTADDR_LOAD
 LD A,(IX+XC_HI)
 CP H
 JR Z,X_OUTADDR_GET
X_OUTADDR_LOAD:
 PUSH HL
 PUSH DE
 LD A,D
 CALL X_TOUCH                   ; -> NZ: written before in this compile
 POP DE
 POP HL
 JR NZ,X_OUTADDR_GET
 CALL X_CFLUSH                  ; first time: 0, not what an earlier compile left
 LD (IX+XC_PAGE),E
 LD (IX+XC_HI),H
 LD (IX+XC_DIRTY),1
 PUSH HL
 PUSH BC
 LD H,(IX+XC_BUF)
 LD L,0
 LD B,L
X_OUTADDR_ZERO:
 LD (HL),0
 INC L
 DJNZ X_OUTADDR_ZERO
 POP BC
 POP HL
X_OUTADDR_GET:
 CALL X_CGET
 POP IX
 OR A
X_OUTADDR_END:
 POP DE
 RET

; A = a block of the output (run address / 256) -> NZ when it was written
; before in this compile; it is marked written now. Keeps BC, DE, IX.
X_TOUCH:
 PUSH BC
 LD C,A
 AND 7
 LD B,A
 LD A,1
 JR Z,X_TOUCH_BIT
X_TOUCH_SHIFT:
 ADD A,A
 DJNZ X_TOUCH_SHIFT
X_TOUCH_BIT:
 LD B,A                         ; the bit
 LD A,C
 RRCA
 RRCA
 RRCA
 AND 01FH
 LD HL,X_TOUCHED
 ADD A,L
 LD L,A
 JR NC,X_TOUCH_HI
 INC H
X_TOUCH_HI:
 LD A,(HL)
 LD C,A
 OR B
 LD (HL),A
 LD A,C
 AND B
 POP BC
 RET

; C_EMIT: A = byte at CV_PC. Keeps BC, DE, HL.
X_EMIT:
 PUSH HL
 PUSH AF
 LD HL,(CV_PC)
 CALL X_OUTADDR
 JR C,X_EMIT_OUT
 POP AF
 LD (HL),A
 LD HL,X_OUT+XC_DIRTY
 LD (HL),1
 LD HL,(CV_PC)
 INC HL
 LD (CV_PC),HL
 POP HL
 RET
X_EMIT_OUT:
 POP AF
 LD HL,(CV_PC)
 INC HL
 LD (CV_PC),HL
 POP HL
 LD A,(CV_OVER)
 OR A
 RET NZ
 INC A
 LD (CV_OVER),A
 PUSH BC                        ; callers such as C_EMITS rely on BC, DE, HL
 PUSH DE
 PUSH HL
 LD A,E_CODEFULL
 CALL C_REPORT
 POP HL
 POP DE
 POP BC
 RET

; C_POKE: HL = address, A = byte (patching). Keeps BC, DE, HL.
X_POKE:
 PUSH HL
 PUSH AF
 CALL X_OUTADDR
 JR C,X_POKE_SKIP
 POP AF
 LD (HL),A
 LD HL,X_OUT+XC_DIRTY
 LD (HL),1
 POP HL
 RET
X_POKE_SKIP:
 POP AF
 POP HL
 RET

; C_PEEK: HL = address -> A. Keeps BC, DE, HL.
X_PEEK:
 PUSH HL
 CALL X_OUTADDR
 LD A,0
 JR C,X_PEEK_END
 LD A,(HL)
X_PEEK_END:
 POP HL
 RET

; C_POKEW: HL = address, DE = word. Keeps BC, DE, HL.
X_POKEW:
 LD A,E
 CALL X_POKE
 INC HL
 LD A,D
 CALL X_POKE
 DEC HL
 RET

; C_PEEKW: HL = address -> DE = word. Keeps BC, HL.
X_PEEKW:
 CALL X_PEEK
 LD E,A
 INC HL
 CALL X_PEEK
 LD D,A
 DEC HL
 RET

; A_INCLUDE (chost_incpage.inc): HL = the run address, the count of bytes
; under the return address. The output's copy written back and dropped; the
; blocks the read reaches that were not written yet in this compile made 0
; first (the read may cover a part of one: the rest is then 0, as after
; EXTEND W's clearing). A file besides the text was read. Keeps BC, DE, HL,
; IX.
X_OUTDROP:
 PUSH IX
 LD IX,X_OUT
 CALL X_CDROPNOW
 LD A,1
 LD (X_EXTREAD),A
 PUSH BC
 PUSH DE
 PUSH HL
 LD IX,0
 ADD IX,SP
 LD E,(IX+10)                   ; the count (under HL, DE, BC, IX, the return)
 LD D,(IX+11)
 LD A,D
 OR E
 JR Z,X_OD_END
 EX DE,HL                       ; the last block: (address + count - 1) / 256
 ADD HL,DE
 DEC HL
 LD C,H
 LD B,D                         ; B = the first block
X_OD_BLOCK:
 LD A,B
 CP 0E0H
 JR NC,X_OD_END                 ; (not the output's)
 PUSH BC
 CALL X_TOUCH
 POP BC
 CALL Z,X_ZEROBLOCK
 LD A,B
 CP C
 JR Z,X_OD_END
 INC B
 JR X_OD_BLOCK
X_OD_END:
 POP HL
 POP DE
 POP BC
 POP IX
 RET

; B = a block of the output: written as 0 in its page (through the output's
; copy's buffer: the copy is dropped). Keeps BC.
X_ZEROBLOCK:
 PUSH BC
 LD HL,X_OUTBUF
 LD C,B
 LD B,0
X_ZB_FILL:
 LD (HL),0
 INC L
 DJNZ X_ZB_FILL
 LD A,C                         ; the page and the offset of the block
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_OUT0
 LD H,C
 LD L,0
 PUSH AF
 LD A,H
 AND 01FH
 LD H,A
 POP AF
 LD DE,X_OUTBUF
 LD BC,256
 CALL K_SWRITE
 POP BC
 RET

; Before C_COMPILED: the output and the map written back; the output's end
; (CV_PC: the code and the runtime) to IDE_CODEEND for ESC W.
X_DONE:
 PUSH IX
 LD IX,X_OUT
 CALL X_CDROPNOW
 LD IX,X_MAP
 CALL X_CFLUSH
 POP IX
 LD A,(CV_ORG+1)                ; the blocks from ORG to the end not written:
 LD B,A                         ;  0 (a DS skipped over them), as after EXTEND W's
 LD HL,(CV_PC)                  ;  clearing: ESC C and EXTEND W make one COM
 DEC HL
 LD C,H
 LD A,H
 CP B
 JR C,X_DONE_IDE
X_DONE_BLOCK:
 LD A,B
 CP 0E0H
 JR NC,X_DONE_IDE
 PUSH BC
 CALL X_TOUCH
 POP BC
 CALL Z,X_ZEROBLOCK
 LD A,B
 CP C
 JR Z,X_DONE_IDE
 INC B
 JR X_DONE_BLOCK
X_DONE_IDE:
 CALL K_IDEBLOCK
 LD DE,IDE_CODEEND
 ADD HL,DE
 LD DE,(CV_PC)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,(X_EXTREAD)               ; (IDE_EXTREAD follows IDE_CODEEND)
 LD (HL),A
 RET

; ---------------------------------------------------------------------------
; C_TEXTCHAR: HL = offset in the source -> A = that character. Keeps BC,
; DE, HL.
X_TEXTCHAR:
 PUSH HL
 PUSH DE
 LD DE,(CV_SRCBASE)
 ADD HL,DE
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 LD E,A
 LD A,(CV_SRCPG)
 ADD A,E
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 PUSH IX
 LD IX,X_TEXT
 CALL X_CGET
 POP IX
 LD A,(HL)
 POP DE
 POP HL
 RET

; An #INCLUDE file read into PG_INC: the text's copy dropped (it may hold
; the bytes after the last file). Keeps every register.
X_TEXTDROP:
 PUSH HL
 LD HL,X_TEXT+XC_PAGE
 LD (HL),0FFH
 LD HL,X_EXTREAD                ; a file besides the text was read
 LD (HL),1
 POP HL
 RET

; C_SLBBYTE: HL = SLB offset -> A = byte. Keeps BC, DE, HL.
X_SLBBYTE:
 PUSH HL
 PUSH DE
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_SLB0
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 PUSH IX
 LD IX,X_SLB
 CALL X_CGET
 POP IX
 LD A,(HL)
 POP DE
 POP HL
 RET

; C_LINEMARK: the code of the current line starts at CV_PC, unless an
; earlier statement of the line came first (PG_LINES: a word per line, lines
; 1..4095).
X_LINEMARK:
 LD A,(CV_SRC)                  ; lines of included files are not the text's
 OR A
 RET NZ
 LD HL,(CV_LINENO)
 LD A,H
 CP 010H
 RET NC
 ADD HL,HL
 LD A,PG_LINES
 CALL K_SPEEKW
 LD A,D
 OR E
 RET NZ
 LD DE,(CV_PC)
 LD A,PG_LINES
 JP K_SPOKEW

; C_MAPCHAR: A = a character of the map at CV_MAPPOS (the page full: the
; rest is dropped). Keeps every register.
X_MAPCHAR:
 PUSH HL
 PUSH DE
 PUSH AF
 LD HL,(CV_MAPPOS)
 LD A,H
 CP 020H
 JR NC,X_MAPCHAR_FULL
 LD E,PG_MAP
 PUSH IX
 LD IX,X_MAP
 CALL X_CGET
 LD (IX+XC_DIRTY),1
 POP IX
 POP AF
 LD (HL),A
 LD HL,(CV_MAPPOS)
 INC HL
 LD (CV_MAPPOS),HL
 POP DE
 POP HL
 RET
X_MAPCHAR_FULL:
 POP AF
 POP DE
 POP HL
 RET

; SOURCE.MAP: PG_MAP from offset 2 to CV_MAPPOS into the file CV_HANDLE,
; each CR as CR LF: 127 bytes at a time read into X_SLBBUF, made into
; X_TEXTBUF (at most 254 bytes), and written through PG_DATA. The two
; copies' buffers are used: they are dropped first (the link is over).
; CF: a failure or a short write.
X_MAPWRITE:
 LD HL,X_TEXT+XC_PAGE
 LD (HL),0FFH
 LD HL,X_SLB+XC_PAGE
 LD (HL),0FFH
 LD HL,2                        ; HL = the offset in PG_MAP
X_MW_CHUNK:
 LD DE,(CV_MAPPOS)
 EX DE,HL
 OR A
 SBC HL,DE                      ; left
 RET Z                          ; all written (NC)
 EX DE,HL                       ; HL = offset, DE = left
 LD BC,127
 LD A,D
 OR A
 JR NZ,X_MW_COUNT
 LD A,E
 CP C
 JR NC,X_MW_COUNT
 LD C,A
X_MW_COUNT:
 PUSH HL
 PUSH BC
 LD A,PG_MAP
 LD DE,X_SLBBUF
 CALL K_SREAD
 LD HL,X_SLBBUF
 LD DE,X_TEXTBUF
 LD B,C
X_MW_CHAR:
 LD A,(HL)
 INC HL
 LD (DE),A
 INC E
 CP 13
 JR NZ,X_MW_NEXT
 LD A,10
 LD (DE),A
 INC E
X_MW_NEXT:
 DJNZ X_MW_CHAR
 LD C,E                         ; the bytes made (X_TEXTBUF is on 256)
 LD B,0
 PUSH BC
 LD A,PG_DATA
 LD HL,0
 LD DE,X_TEXTBUF
 CALL K_SWRITE
 POP BC
 PUSH BC
 LD A,(CV_HANDLE)
 LD E,PG_DATA
 LD HL,0
 CALL K_FWRITE
 POP HL                         ; asked
 JR C,X_MW_FAIL
 OR A
 SBC HL,BC
 JR NZ,X_MW_FAIL                ; short
 POP BC                         ; the bytes read
 POP HL
 ADD HL,BC
 JR X_MW_CHUNK
X_MW_FAIL:
 POP BC
 POP HL
 SCF
 RET
