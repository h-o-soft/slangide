; Compiler, x1: the compiler's helper CX1 at C000H-CCFFH (PG_COMPX; read in
; by K_RUNCOMP with the compiler's first two pages). The x1 chost*.inc jump
; here. Included by host/chost_parts.inc at the end of COMP.ASM: one assembly
; with the compiler, so the names are shared.
;
; The X1 has one window (K_SMAP: 8K copied in and out), so the compiler's
; byte at a time readers and writers do not use it. Each has a copy of 256
; bytes of one page instead (a cache), read with K_SREAD and, when written,
; written back with K_SWRITE before another block comes in:
;   X_OUT   the output: run address 0000H-DFFFH in PG_OUT0..PG_OUT6
;   X_MAP   the map text (PG_MAP)
;   X_TEXT  the source text and the #INCLUDE files (CV_SRCPG + offset)
;   X_SLB   the runtime library (PG_SLB0..)
; The kernel reads and writes the window's page through the window, so only
; these copies can differ from a page: C_WIN writes back and drops a copy of
; the page it maps, A_INCLUDE drops the output's before it reads a file into
; an output page, and an #INCLUDE read into PG_INC drops the text's.
;
; An overlay (C_OVERLAY) is a copy too: what the code writes into its own
; page is lost when another one comes. The compiler's variables are all in
; CDATA (CVARS.inc, A_VARS); FLOAT's scratch (F_BIG0 ...) lives through one
; FLOAT operation only.

 ORG 0C000H,0A000H

X_OUTBUF        EQU 0C900H          ; the copies: 256-byte blocks, not in the image
X_MAPBUF        EQU 0CA00H
X_TEXTBUF       EQU 0CB00H
X_SLBBUF        EQU 0CC00H
X_END           EQU 0CD00H          ; RT_BASE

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

; C_VARIANT (LINK.ASM, chost_variant.inc): HL = piece -> HL = the piece to
; read for it: X__V of the last triple (X, X__V, bit) whose bit is on in
; CV_VARIANTS. x1: the stand-alone link (bit 2) reads every piece the IDE
; replaces from its original. The triples that count are read from the SLB
; once a compile (X_VPAIRS) and looked up there: the common walk would
; read the SLB's triples for each piece's record, its copy going back and
; forth with the records'. Keeps BC.
X_VARIANT:
 PUSH BC
 LD A,(X_VN)
 INC A
 CALL Z,X_VBUILD                ; 0FFH: not read yet
 LD A,(X_VN)
 OR A
 JR Z,X_VARIANT_END
 LD B,A
 PUSH HL
 LD L,A                         ; the last pair: a later triple wins
 LD H,0
 ADD HL,HL
 ADD HL,HL
 LD DE,X_VPAIRS-4
 ADD HL,DE
 EX DE,HL
 POP HL
X_VARIANT_NEXT:
 LD A,(DE)
 CP L
 JR NZ,X_VARIANT_OTHER
 INC DE
 LD A,(DE)
 DEC DE
 CP H
 JR NZ,X_VARIANT_OTHER
 INC DE
 INC DE
 EX DE,HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 JR X_VARIANT_END
X_VARIANT_OTHER:
 DEC DE
 DEC DE
 DEC DE
 DEC DE
 DJNZ X_VARIANT_NEXT
X_VARIANT_END:
 POP BC
 RET
; Keeps HL.
X_VBUILD:
 PUSH HL
 XOR A
 LD (X_VN),A
 LD HL,(CV_SLBHDR+SH_VARIANTS)  ; the triples where the build put them, as many
 LD DE,X_SLBVTAB                ;  (slbinfo.inc): a header that says otherwise
 OR A                           ;  is not the SLB's
 SBC HL,DE
 JR NZ,X_VBUILD_BAD
 LD A,(CV_SLBHDR+SH_NVARIANTS)
 CP X_SLBVN
 JR NZ,X_VBUILD_BAD
 LD HL,(CV_SLBHDR+SH_VARIANTS)
 LD A,(CV_SLBHDR+SH_NVARIANTS)
 LD B,A
 OR A
 JR Z,X_VBUILD_END
X_VBUILD_NEXT:
 PUSH BC
 CALL C_SLBWORD                 ; DE = X
 CALL X_VPIECE
 PUSH DE
 CALL C_SLBWORD                 ; DE = X__V
 CALL X_VPIECE
 CALL C_SLBBYTE
 INC HL
 CP 4                           ; (x1: every triple is the stand-alone one)
 JR NZ,X_VBUILD_BAD
 LD C,A
 LD A,(CV_VARIANTS)
 AND C
 POP BC                         ; BC = X
 JR Z,X_VBUILD_SKIP
 PUSH HL
 LD A,(X_VN)
 CP X_VMAX                      ; more than the table holds: not an SLB the
 JR NC,X_VBUILD_BAD             ;  build made
 INC A
 LD (X_VN),A
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 PUSH DE
 LD DE,X_VPAIRS-4
 ADD HL,DE
 POP DE
 LD (HL),C
 INC HL
 LD (HL),B
 INC HL
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
X_VBUILD_SKIP:
 POP BC
 DJNZ X_VBUILD_NEXT
X_VBUILD_END:
 POP HL
 RET
; DE = a piece: one of the SLB's, or the SLB is damaged. Keeps all.
X_VPIECE:
 PUSH HL
 LD HL,(CV_SLBHDR+SH_NPIECES)
 SCF
 SBC HL,DE                      ; NC: DE < the count
 POP HL
 RET NC
X_VBUILD_BAD:
 LD A,E_LIBRARY
 CALL C_REPORT
 JP C_FAILED

; ---------------------------------------------------------------------------
; Built libraries (docs/libbin.md): tools/libbin.py's bundle in
; PG_LIBB. An #INCLUDE of one whose name, length and CRC are the built
; one's (and whose assumed names are as when built) gets the bundle's text
; instead (X_LIBSWAP); its names are added when first looked up (X_LIBNAME,
; from C_FIND), its unit put at its first #ASM (A_LIBUNIT, X_LIBBLOCK).
; CX1 is read in for each compile: all of this starts empty.
XL_ITEMS        EQU 8               ; (tools/build.py checks the bundle's)
XL_SEGS         EQU 4
LB_N            EQU 4               ; the bundle: "SLL1", items, length,
LB_LEN          EQU 5
LB_DCRC         EQU 7               ;  the directory's CRC, the directory
LB_DIR          EQU 9
LE_SIZE         EQU 12              ; a directory entry: name (12), the
LE_CRC          EQU 14              ;  .LIB's length and CRC, the item's
LE_AT           EQU 16              ;  place, length and CRC
LE_LEN          EQU 18
LE_ICRC         EQU 20
LE_FLET         EQU 22              ;  and the .LIB's second check (libbin.fletcher)
LE_SIZEOF       EQU 24
                                    ; (an item's fields: LI_*, ASM.ASM)

; C_LIBBYTE: HL = bundle offset -> A. Keeps BC, DE, HL.
X_LIBBYTE:
 PUSH HL
 PUSH DE
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_LIBB
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 PUSH IX
 LD IX,X_SLB                    ; (the SLB's copy: both are only read)
 CALL X_CGET
 POP IX
 LD A,(HL)
 POP DE
 POP HL
 RET

; HL = bundle offset -> DE = the word there, HL past it. Keeps BC.
X_LIBWORD:
 CALL X_LIBBYTE
 LD E,A
 INC HL
 CALL X_LIBBYTE
 LD D,A
 INC HL
 RET

; HL = an item, DE = an offset in it -> DE = the word there. Keeps BC, HL.
X_ITEMWORD:
 PUSH HL
 ADD HL,DE
 CALL X_LIBWORD
 POP HL
 RET

; X_LIBCUR's state -> DE = its byte. Keeps BC, HL.
X_LIBSTATEAT:
 LD A,(X_LIBCUR)
 LD DE,X_LIBSTATE
 ADD A,E
 LD E,A
 RET NC
 INC D
 RET

; HL = a name in the bundle (length, characters) -> CD_NAME (and a NUL), HL
; past it. Keeps BC.
X_LIBNAMETO:
 PUSH BC
 CALL X_LIBBYTE
 LD DE,CD_NAME
 LD (DE),A
 INC DE
 LD B,A
 INC HL
 OR A
 JR Z,X_LNT_END
X_LNT_NEXT:
 CALL X_LIBBYTE
 PUSH AF
 LD A,E                         ; (never past CD_NAME's room, whatever the
 CP (CD_NAME+L_NAME+1)&0FFH     ;  bundle says)
 JR Z,X_LNT_FULL
 POP AF
 LD (DE),A
 INC DE
 JR X_LNT_ON
X_LNT_FULL:
 POP AF
X_LNT_ON:
 INC HL
 DJNZ X_LNT_NEXT
X_LNT_END:
 XOR A
 LD (DE),A
 LD A,(CD_NAME)                 ; (the length as copied)
 CP L_NAME+1
 JR C,X_LNT_DONE
 LD A,L_NAME
 LD (CD_NAME),A
X_LNT_DONE:
 POP BC
 RET

; C_LIBNAME (C_FIND, not found): CD_NAME a name of a built library this
; compile took -> HL = a new SK_ASMLABEL symbol for it (SF_LIBNAME; defined
; if its unit is placed), NC; else CF. A local label (".", its scope) of the
; scope a unit left (X_LIBTAILS: the scope its last global label started,
; where a source #ASM block after it goes on) is looked for as that
; label's (Name.local in the item's table). X_LIBCUR is kept (a unit being
; placed looks up its outside names).
X_LIBNAME:
 LD A,(X_LIBANY)
 OR A
 SCF
 RET Z
 LD A,(X_LIBCUR)
 LD (X_LIBKEEP),A
 LD HL,CD_NAME
 LD A,(CD_NAME+1)
 CP '.'
 JR NZ,X_LN_NAME
 CALL X_LIBTAILNAME             ; HL = X_LIBXN, X_LIBCUR its item
 JR C,X_LN_NONE
 LD (X_LIBSN),HL
 CALL X_LIBMARKED
 JR C,X_LN_NONE
 CALL X_LIBSEARCH
 JR NC,X_LN_FOUND
 JR X_LN_NONE
X_LN_NAME:
 LD (X_LIBSN),HL
 CALL X_LIBMARKED
 JR C,X_LN_NONE
 XOR A
 LD (X_LIBCUR),A
X_LN_ITEM:
 CALL X_LIBSTATEAT
 LD A,(DE)
 OR A
 JR Z,X_LN_NEXTITEM
 CALL X_LIBSEARCH
 JR NC,X_LN_FOUND
X_LN_NEXTITEM:
 LD HL,X_LIBCUR
 INC (HL)
 LD A,(HL)
 CP XL_ITEMS
 JR C,X_LN_ITEM
X_LN_NONE:
 CALL X_LIBBACK
 SCF
 RET
X_LN_FOUND:                     ; HL = the entry (X_LIBCUR's)
 PUSH HL
 LD A,SK_ASMLABEL               ; (named CD_NAME)
 CALL C_ADD
 LD A,SF_LIBNAME
 CALL C_SETFLAG
 EX (SP),HL
 CALL X_LIBSTATEAT
 LD A,(DE)
 CP 2
 JR NZ,X_LN_LATER               ; its unit not placed yet: a later label
 CALL X_ENTRYVALUE
 POP HL
 CALL C_DEFINEAT
 PUSH HL                        ; its line: the unit's
 LD A,(X_LIBCUR)
 ADD A,A
 LD E,A
 LD D,0
 LD HL,X_LIBLINES
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 PUSH HL
 LD BC,S_LINE
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 JR X_LN_DONE
X_LN_LATER:
 POP HL
X_LN_DONE:
 CALL X_LIBBACK
 OR A
 RET
X_LIBBACK:                      ; X_LIBCUR as before. Keeps all but A.
 LD A,(X_LIBKEEP)
 LD (X_LIBCUR),A
 RET

; HL = a name (length, characters) -> X_LIBHASH; CF when the names' marks
; (bit: the hash, and the last character's bit 0) say no item has it.
; Keeps HL.
X_LIBMARKED:
 CALL C_HASHNAME
 LD (X_LIBHASH),A
 PUSH HL
 LD C,A
 LD E,(HL)
 LD D,0
 ADD HL,DE
 LD A,(HL)
 AND 1                          ; the bit's byte: (last AND 1) * 32 + hash / 8
 RRCA
 RRCA
 RRCA
 LD B,A
 LD A,C
 RRCA
 RRCA
 RRCA
 AND 01FH
 OR B
 LD E,A
 LD D,0
 LD HL,X_LIBBLOOM
 ADD HL,DE
 LD A,C
 AND 7
 LD B,A
 LD A,(HL)
 INC B
X_LM_BIT:
 RRCA
 DJNZ X_LM_BIT
 CCF
 POP HL
 RET

; X_LIBCUR's names: the one named (X_LIBSN) (hash X_LIBHASH) -> HL = its
; entry, NC; CF when none.
X_LIBSEARCH:
 CALL X_LIBITEMAT               ; HL = the item
 PUSH HL
 LD DE,LI_BUCKETS
 CALL X_ITEMWORD
 ADD HL,DE
 LD A,(X_LIBHASH)
 AND 07FH
 ADD A,A
 LD E,A
 LD D,0
 ADD HL,DE
 CALL X_LIBWORD                 ; DE = the chain's first (from the item)
X_LS2_ENTRY:
 POP HL
 PUSH HL
 LD A,D
 OR E
 JR Z,X_LS2_NONE
 ADD HL,DE                      ; HL = the entry
 PUSH HL
 LD DE,6                        ; its name
 ADD HL,DE
 LD DE,(X_LIBSN)
 CALL X_LIBBYTE
 LD B,A
 INC B                          ; (the length too)
X_LS2_CMP:
 CALL X_LIBBYTE
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,X_LS2_DIFF
 INC HL
 INC DE
 DJNZ X_LS2_CMP
 POP HL                         ; the same
 POP DE
 OR A
 RET
X_LS2_DIFF:
 POP HL
 CALL X_LIBWORD                 ; DE = the next (from the item)
 JR X_LS2_ENTRY
X_LS2_NONE:
 POP HL
 SCF
 RET

; CD_NAME a local label (".", the scope's 2 bytes, its name) of the scope an
; item's unit left -> HL = X_LIBXN: its last global label's name, ".", the
; local name (as its table has it); X_LIBCUR that item. CF: none.
X_LIBTAILNAME:
 XOR A
 LD (X_LIBCUR),A
X_LT_ITEM:
 CALL X_LIBSTATEAT
 LD A,(DE)
 OR A
 JR Z,X_LT_NEXT
 LD A,(X_LIBCUR)
 ADD A,A
 LD E,A
 LD D,0
 LD HL,X_LIBTAILS
 ADD HL,DE
 LD A,(CD_NAME+2)
 CP (HL)
 JR NZ,X_LT_NEXT
 INC HL
 LD A,(CD_NAME+3)
 CP (HL)
 JR Z,X_LT_FOUND
X_LT_NEXT:
 LD HL,X_LIBCUR
 INC (HL)
 LD A,(HL)
 CP XL_ITEMS
 JR C,X_LT_ITEM
 SCF
 RET
X_LT_FOUND:
 CALL X_LIBITEMAT
 LD DE,LI_LAST
 CALL X_ITEMWORD
 LD A,D
 OR E
 SCF
 RET Z                          ; (no global label in it)
 ADD HL,DE
 LD DE,X_LIBXN
 CALL X_LIBBYTE                 ; its length (1 or more)
 LD B,A
 OR A
 SCF
 RET Z
 LD A,(CD_NAME)
 SUB 3                          ; + "." + the local name
 ADD A,B
 INC A
 CP L_NAME+1
 CCF
 RET C                          ; (longer than a name: none)
 LD (DE),A
 INC DE
 INC HL
X_LT_COPY:
 CALL X_LIBBYTE
 LD (DE),A
 INC HL
 INC DE
 DJNZ X_LT_COPY
 LD A,'.'
 LD (DE),A
 INC DE
 LD HL,CD_NAME+4
X_LT_REST:
 LD A,(HL)
 LD (DE),A
 INC HL
 INC DE
 OR A
 JR NZ,X_LT_REST                ; (the NUL too)
 LD HL,X_LIBXN
 OR A
 RET

; C_LIBLASTOF: CD_NAME the last global label of a unit placed or taken
; (its LI_LAST) -> DE = the scope that unit leaves (".name"'s 2 bytes), NC;
; CF: not one. Name.local of it is looked up in that scope.
X_LIBLASTOF:
 LD A,(X_LIBCUR)
 PUSH AF
 XOR A
 LD (X_LIBCUR),A
X_LLO_ITEM:
 CALL X_LIBSTATEAT
 LD A,(DE)
 OR A
 JR Z,X_LLO_NEXT
 CALL X_LIBITEMAT
 LD DE,LI_LAST
 CALL X_ITEMWORD
 LD A,D
 OR E
 JR Z,X_LLO_NEXT
 ADD HL,DE                      ; HL = LAST (length, characters)
 LD DE,CD_NAME
 CALL X_LIBBYTE
 LD B,A
 INC B
X_LLO_CMP:
 CALL X_LIBBYTE
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,X_LLO_NEXT
 INC HL
 INC DE
 DJNZ X_LLO_CMP
 LD A,(X_LIBCUR)                ; that item's scope
 ADD A,A
 LD E,A
 LD D,0
 LD HL,X_LIBTAILS
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP AF
 LD (X_LIBCUR),A
 LD A,E
 OR A
 RET NZ                         ; (NC)
 SCF
 RET
X_LLO_NEXT:
 LD HL,X_LIBCUR
 INC (HL)
 LD A,(HL)
 CP XL_ITEMS
 JR C,X_LLO_ITEM
 POP AF
 LD (X_LIBCUR),A
 SCF
 RET

; C_LIBTAIL (A_BLOCK, both passes): DE = the scope X_LIBCUR's unit leaves
; (A_SCOPE): kept as A_WORD makes it for ".name" (two bytes, bit 7 on).
X_LIBTAIL:
 LD A,(X_LIBCUR)
 ADD A,A
 LD C,A
 LD B,0
 LD HL,X_LIBTAILS
 ADD HL,BC
 LD A,E
 OR 080H
 LD (HL),A
 INC HL
 EX DE,HL
 ADD HL,HL
 LD A,H
 OR 080H
 LD (DE),A
 RET

; X_LIBCUR -> HL = its item. Keeps BC.
X_LIBITEMAT:
 LD A,(X_LIBCUR)
 ADD A,A
 LD E,A
 LD D,0
 LD HL,X_LIBITEM
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 RET

; HL = a name's entry (X_LIBCUR's, its unit placed) -> DE = its value: a
; constant, or its segment's place + the offset. Keeps BC.
X_ENTRYVALUE:
 INC HL
 INC HL
 CALL X_LIBBYTE                 ; kind: 1 a value
 PUSH AF
 INC HL
 CALL X_LIBBYTE                 ; segment
 INC HL
 PUSH AF
 CALL X_LIBWORD
 POP AF
 LD L,A
 POP AF
 DEC A
 RET Z
 LD A,L
 PUSH DE
 CALL X_LIBGETBASE
 POP HL
 ADD HL,DE
 EX DE,HL
 RET

; C_LIBGETBASE: A = segment -> DE = where X_LIBCUR's segment is. Keeps BC, HL.
X_LIBGETBASE:
 PUSH HL
 CALL X_LIBBASEAT
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 RET
; A = segment -> HL = X_LIBCUR's place for its base. Keeps BC, DE.
X_LIBBASEAT:
 PUSH DE
 LD E,A
 LD A,(X_LIBCUR)
 ADD A,A
 ADD A,A
 ADD A,E
 ADD A,A
 LD E,A
 LD D,0
 LD HL,X_LIBBASES
 ADD HL,DE
 POP DE
 RET
; C_LIBBASE: A = segment, DE = where it is placed. Keeps BC, DE, HL.
X_LIBBASE:
 PUSH HL
 CALL X_LIBBASEAT
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 RET
; C_LIBDONE: X_LIBCUR's unit is placed; HL = its line (the map's, of the
; names looked up from now).
X_LIBDONE:
 CALL X_LIBSTATEAT
 LD A,2
 LD (DE),A
 EX DE,HL
 LD A,(X_LIBCUR)
 ADD A,A
 LD C,A
 LD B,0
 LD HL,X_LIBLINES
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 RET

; C_LIBBLOCK (A_BLOCK, the code pass): the #ASM on line CV_LINENO of source
; CV_SRC starts a built library's unit -> HL = its item (X_LIBCUR set), NC;
; else CF.
X_LIBBLOCK:
 LD A,(CV_SRC)
 LD E,A
 LD D,0
 LD HL,X_LIBSRC
 ADD HL,DE
 LD A,(HL)
 OR A
 SCF
 RET Z
 DEC A
 LD (X_LIBCUR),A
 CALL X_LIBSTATEAT
 LD A,(DE)
 CP 1
 SCF
 RET NZ                         ; (placed: its other #ASM put nothing)
 CALL X_LIBITEMAT
 LD DE,LI_LINE
 CALL X_ITEMWORD
 PUSH HL
 LD HL,(CV_LINENO)
 OR A
 SBC HL,DE
 POP HL
 RET Z                          ; (NC)
 SCF
 RET

X_LIBDIR:    DB 0               ; the bundle's directory: 0 not checked, 1 good, 2 bad
X_LIBANY:    DB 0               ; items taken this compile
X_LIBCUR:    DB 0               ; the item at hand
X_LIBHASH:   DB 0
X_LIBKEEP:   DB 0               ; X_LIBNAME: X_LIBCUR before it
X_LIBSRC:    DS 17              ; source k (CV_SRC): its item + 1, 0: none
X_LIBSTATE:  DS XL_ITEMS        ; an item: 0 not taken, 1 taken, 2 its unit placed
X_LIBITEM:   DS 2*XL_ITEMS      ; where it is in the bundle
X_LIBBASES:  DS 2*XL_SEGS*XL_ITEMS  ; its segments' places
X_LIBBLOOM:  DS 64              ; the names' marks of the items taken
X_LIBTAILS:  DS 2*XL_ITEMS      ; the scope its unit leaves (".name"'s 2 bytes), 0: none yet
X_LIBLINES:  DS 2*XL_ITEMS      ; its unit's line in the map
X_LIBSN:     DW 0               ; X_LIBSEARCH: the name
X_LIBXN:     DS L_NAME+2        ; a local label of a unit's last label, as its table names it

X_VMAX     EQU 32               ; (the build checks the SLB's triples)
 INCLUDE "slbinfo.inc"          ; X_SLBVTAB, X_SLBVN (tools/build.py)
X_VN:      DB 0FFH              ; pairs in X_VPAIRS (0FFH: not read this compile)
X_VPAIRS:  DS 4*X_VMAX          ; (X, X__V) of the triples whose bit is on

X_EXTREAD: DB 0                 ; 1: a file besides the text was read
X_TOUCHED: DS 28                ; the output's blocks written (0000H-DFFFH)
                                ;  (CX1 is read in for each compile: 0)

; The end mark: CX1's last bytes. The kernel checks it where the build says
; CX1 ends (K_COMPX_LEN): all of CX1 came from SLANGIDE.DAT.
X_ENDMARK: DB "SLX1"
X_CODE_END:
