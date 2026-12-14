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

 INCLUDE "common/compiler/XCACHE.inc"  ; the copies and their users (x1 and msx)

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
