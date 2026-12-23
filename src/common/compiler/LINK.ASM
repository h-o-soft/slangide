; Compiler - linking the runtime (docs/slb-format.md) and the area checks.
;
; SLANGZXN.SLB sits in PG_SLB0.. (docs/slb-format.md; all its offsets fit
; in 16 bits here). The same steps as libpack.link on the PC:
;   1. mark the pieces the code uses (SK_RUNTIME symbols with references)
;      and close over their dependencies;
;   2. place them after the user code in piece order, then RUNTIME_INIT;
;   3. lay out WORK: user globals, the register works, the @works, then
;      the IY area on the next 256-byte boundary (as the cross compiler);
;   4. check the areas, copy the pieces and fill relocations and externals;
;   5. fill the user code's references to runtime names.

; Piece A..: HL = piece index -> HL = SLB offset of its record. With
; CONST __NOROM = 1 or __LOWRAM, piece X is read from the record of X__NOROM
; or X__LOWRAM (the SLB's triples): X keeps its name and its place, so a
; fallthrough or a JR into X lands on the new code, as slangc swaps the code of X.
C_PIECEREC:
 LD A,(CV_VARIANTS)
 OR A
 CALL NZ,C_VARIANT
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,DE                      ; 3 * index
 PUSH HL
 LD A,SH_DIR
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 JP C_SLBWORD_DE_HL             ; the low 16 bits of the 24-bit offset
C_SLBWORD_DE_HL:
 CALL C_SLBWORD
 EX DE,HL
 RET

; HL = piece -> HL = the piece to read for it: X__V of the last triple
; (X, X__V, bit) whose bit is on in CV_VARIANTS (__LOWRAM's come after
; __NOROM's). Keeps BC.
C_VARIANT:
 INCLUDE "host/chost_variant.inc"  ; (x1: CX1's)
 PUSH BC
 LD B,H
 LD C,L
 LD (CV_VPIECE),HL
 LD HL,(CV_SLBHDR+SH_VARIANTS)
 LD A,(CV_SLBHDR+SH_NVARIANTS)
C_VARIANT_NEXT:
 OR A
 JR Z,C_VARIANT_END
 PUSH AF                        ; triples left
 CALL C_SLBWORD                 ; DE = X
 PUSH DE
 CALL C_SLBWORD                 ; DE = X__V
 CALL C_SLBBYTE                 ; A = its bit
 INC HL
 PUSH HL
 LD HL,CV_VARIANTS
 AND (HL)
 POP HL
 EX (SP),HL                     ; HL = X, the table on the stack
 JR Z,C_VARIANT_OFF
 OR A
 SBC HL,BC
 JR NZ,C_VARIANT_OFF
 LD (CV_VPIECE),DE
C_VARIANT_OFF:
 POP HL
 POP AF
 DEC A
 JR C_VARIANT_NEXT
C_VARIANT_END:
 LD HL,(CV_VPIECE)
 POP BC
 RET

; ---------------------------------------------------------------------------
; Bitmap of used pieces (CD_USED). BC = piece.
C_USEDBIT:                      ; -> HL = byte, A = mask
 CALL C_PIECECHK
 LD H,B
 LD L,C
 SRL H
 RR L
 SRL H
 RR L
 SRL H
 RR L                           ; HL = piece / 8 (0-63)
 LD A,L
 ADD A,CD_USED&0FFH
 LD L,A
 LD H,CD_USED/256
 LD A,C
 AND 7
 LD B,A
 LD A,1
 RET Z
C_USEDBIT_SHIFT:
 ADD A,A
 DJNZ C_USEDBIT_SHIFT
 RET
; BC = a piece the SLB names (a name, a dependency, an external, an init):
; below the SLB's count of pieces, or the SLB is wrong (E_LIBRARY: nothing
; of the tables written). Keeps BC, DE, HL.
C_PIECECHK:
 PUSH HL
 LD HL,(CV_SLBHDR+SH_NPIECES)
 SCF
 SBC HL,BC                      ; count - piece - 1
 POP HL
 RET NC
C_TABLE_BAD:
 LD A,E_LIBRARY
 CALL C_REPORT
 JP C_FAILED
; HL = an @works number -> HL = &CD_WORKS[it] (below the SLB's count, as
; C_PIECECHK). Keeps BC, DE.
C_WORKADDR:
 PUSH DE
 EX DE,HL
 LD HL,(CV_SLBHDR+SH_NWORKS)
 SCF
 SBC HL,DE
 JR C,C_TABLE_BAD
 EX DE,HL
 ADD HL,HL
 LD DE,CD_WORKS
 ADD HL,DE
 POP DE
 RET
C_ISUSED:                       ; BC = piece -> NZ when used. Keeps BC, DE, HL.
 PUSH HL
 PUSH BC
 CALL C_USEDBIT
 AND (HL)
 POP BC
 POP HL
 RET
C_MARK:                         ; BC = piece. CV_CHANGED = 1 when new. Keeps BC, DE, HL.
 PUSH HL
 PUSH BC
 CALL C_USEDBIT
 LD B,A
 AND (HL)
 JR NZ,C_MARK_OLD
 LD A,B
 OR (HL)
 LD (HL),A
 LD A,1
 LD (CV_CHANGED),A
C_MARK_OLD:
 POP BC
 POP HL
 RET

; ---------------------------------------------------------------------------
C_LINK:
 INCLUDE "host/chost_linkstart.inc"  ; (x1: "Linking")
 LD HL,(CV_PC)
 LD (CV_CODEEND),HL
 ; MAIN
 LD HL,C_NAME_MAIN
 CALL C_LOOKNAME
 JR C,C_LINK_NOMAIN
 CALL C_SYMKIND
 CP SK_FUNC
 JR NZ,C_LINK_NOMAIN
 CALL C_SYMFLAGS                ; (not at a runtime name: no start-up
 AND SF_DEFINED+SF_FUNCRT       ;  code)
 CP SF_DEFINED
 JR Z,C_LINK_MAIN
C_LINK_NOMAIN:
 LD A,E_NOMAIN
 JP C_REPORT
C_LINK_MAIN:
 CALL C_LINKVARIANTS
 INCLUDE "host/chost_linkalone.inc"
 ; 1. mark the pieces named by the code, then close over the dependencies
 LD HL,CD_SYM
C_LINK_MARK:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR NC,C_LINK_CLOSE
 CALL C_SYMKIND
 CP SK_FUNC
 JR NZ,C_LINK_MARK_RT
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR NZ,C_LINK_MARK_SKIP
 PUSH HL
 LD A,E_UNDEFFUNC
 CALL C_REPORT
 POP HL
 JR C_LINK_MARK_SKIP
C_LINK_MARK_RT:
 CP SK_RUNTIME
 JR NZ,C_LINK_MARK_SKIP
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD A,(HL)
 INC HL
 OR (HL)
 POP HL
 JR NZ,C_LINK_MARK_USED
 CALL C_SYMFLAGS                ; a #MODULE's reference only (its chain
 AND SF_DEFER+SF_RTROOT         ; is in MT_REC), or a CONST's)
 JR Z,C_LINK_MARK_SKIP          ; never referenced
C_LINK_MARK_USED:
 CALL C_SYMVALUE
 LD B,D
 LD C,E
 CALL C_MARK
C_LINK_MARK_SKIP:
 CALL C_SYMSKIP
 JR C_LINK_MARK
C_LINK_CLOSE:
 LD A,(CV_ERRORS)
 OR A
 RET NZ
 LD A,SH_NPIECES
 CALL C_SLBHDR
 LD (CV_NPIECES),DE
C_LINK_ROUND:
 XOR A
 LD (CV_CHANGED),A
 LD BC,0
C_LINK_DEPS:
 CALL C_PIECE_LOOP_END
 JR Z,C_LINK_ROUNDEND
 CALL C_ISUSED
 JR Z,C_LINK_DEPS_NEXT
 PUSH BC
 LD H,B
 LD L,C
 CALL C_PIECEREC
 CALL C_SKIPTODEPS              ; HL = deps count
 CALL C_SLBBYTE
 INC HL
 OR A
 JR Z,C_LINK_DEPS_DONE
 LD B,A
C_LINK_DEP:
 PUSH BC
 CALL C_SLBWORD
 LD B,D
 LD C,E
 CALL C_MARK
 POP BC
 DJNZ C_LINK_DEP
C_LINK_DEPS_DONE:
 POP BC
C_LINK_DEPS_NEXT:
 INC BC
 JR C_LINK_DEPS
C_LINK_ROUNDEND:
 LD A,(CV_CHANGED)
 OR A
 JR NZ,C_LINK_ROUND
 ; 2. place the pieces, count the init calls
 LD HL,(CV_CODEEND)
 LD BC,0
 XOR A
 LD (CD_NINIT),A
 LD (CD_NINIT+1),A
C_LINK_PLACE:
 CALL C_PIECE_LOOP_END
 JR Z,C_LINK_PLACED
 CALL C_ISUSED
 JR Z,C_LINK_PLACE_NEXT
 CALL C_PLACEALIGN              ; (its alignment)
 PUSH HL
 LD H,B
 LD L,C
 CALL C_PLACEADDR               ; HL = &place[BC]
 POP DE                         ; DE = its address
 LD (HL),E
 INC HL
 LD (HL),D
 PUSH DE
 LD H,B
 LD L,C
 CALL C_PIECEREC
 CALL C_SLBWORD                 ; DE = size
 POP HL
 ADD HL,DE
 JP C,C_LINK_WRAP               ; (past FFFFH)
 PUSH HL
 LD H,B
 LD L,C
 CALL C_PIECEINIT               ; DE = init piece
 LD A,D
 AND E
 INC A
 JR Z,C_LINK_PLACE_NOINIT
 LD HL,(CD_NINIT)               ; (a word: 256 init pieces are an SLB's
 INC HL                         ;  right, with 512 pieces)
 LD (CD_NINIT),HL
C_LINK_PLACE_NOINIT:
 POP HL
C_LINK_PLACE_NEXT:
 INC BC
 JR C_LINK_PLACE
C_LINK_PLACED:
 LD (CV_RTINIT),HL
 LD DE,(CD_NINIT)
 ADD HL,DE
 JP C,C_LINK_WRAP
 ADD HL,DE
 JP C,C_LINK_WRAP
 ADD HL,DE
 JP C,C_LINK_WRAP
 INC HL                         ; CALL each, RET
 LD A,H
 OR L
 JP Z,C_LINK_WRAP
 LD (CV_MODTBL),HL              ; then __MODTBL (#MODULE)
 CALL C_MODTBLSIZE
 ADD HL,DE
 JP C,C_LINK_WRAP
 LD (CV_RTEND),HL
 ; 3. WORK: user globals, register works (19 bytes), @works, IY area
 ; every step checks for a carry: WORK must not run past FFFFH
 LD HL,(CV_WORK)
 LD DE,(CV_WOFF)
 ADD HL,DE
 JP C,C_LINK_WRAP
 LD (CV_TMP),HL                 ; register works
 LD (CV_WORKSFROM),HL
 LD DE,19
 ADD HL,DE
 JP C,C_LINK_WRAP
 PUSH HL
 LD HL,CD_WORKS                 ; no @works placed yet (128 words)
 LD B,0
C_LINK_WCLR:
 LD (HL),0
 INC HL
 DJNZ C_LINK_WCLR
 POP HL
 LD BC,0
C_LINK_WORKS:
 CALL C_PIECE_LOOP_END
 JR Z,C_LINK_WORKSDONE
 CALL C_ISUSED
 JR Z,C_LINK_WORKS_NEXT
 PUSH BC
 PUSH HL
 LD H,B
 LD L,C
 CALL C_PIECEREC
 CALL C_SKIPTODEPS
 CALL C_SKIPLIST                ; skip the deps
 CALL C_SLBBYTE                 ; works count
 INC HL
 LD B,A
 POP DE                         ; DE = next free WORK byte
 OR A
 JR Z,C_LINK_WORKS_PIECE
C_LINK_WORK:
 PUSH BC
 PUSH DE
 CALL C_SLBWORD                 ; DE = work id
 EX (SP),HL                     ; HL = next free, (SP) = SLB position
 PUSH HL
 EX DE,HL
 CALL C_WORKADDR                ; HL = &works[id]
 LD A,(HL)
 INC HL
 OR (HL)
 DEC HL
 POP DE                         ; DE = next free
 JR NZ,C_LINK_WORK_HAVE
 PUSH HL                        ; &works[id]
 CALL C_WORKENTRY               ; DE = next free -> DE aligned, BC = size
 POP HL
 LD (HL),E
 INC HL
 LD (HL),D
 EX DE,HL
 ADD HL,BC
 JP C,C_LINK_WRAP
 EX DE,HL                       ; DE = next free
C_LINK_WORK_HAVE:
 POP HL                         ; SLB position
 POP BC
 DJNZ C_LINK_WORK
C_LINK_WORKS_PIECE:
 EX DE,HL                       ; HL = next free
 POP BC
C_LINK_WORKS_NEXT:
 INC BC
 JR C_LINK_WORKS
C_LINK_WORKSDONE:
 LD (CV_WORKEND),HL
 LD (CV_WORKSTO),HL
 ; IY area on the next 256-byte boundary from WORK
 LD DE,(CV_WORK)
 OR A
 SBC HL,DE
 LD A,L
 OR A
 JR Z,C_LINK_IYAL
 INC H
 JP Z,C_LINK_WRAP
C_LINK_IYAL:
 LD L,0
 ADD HL,DE
 JP C,C_LINK_WRAP
 LD (CV_IYWORK),HL
 LD DE,(CV_IYSIZE)
 ADD HL,DE
 LD (CV_WORKEND),HL
 JR NC,C_LINK_IYFITS
C_LINK_WRAP:                    ; WORK runs past FFFFH: stop here
 LD A,1                         ; (counted as WORK's)
 LD (CV_WORKCHK),A
 CALL C_AREA_BAD
 JP C_FAILED
C_LINK_IYFITS:
 ; 4. areas, then the pieces
 CALL C_AREAS
 CALL C_LINKMODULES
 LD A,(CV_ERRORS)
 OR A
 RET NZ
 CALL C_LINKVALUES
 LD HL,(CV_CODEEND)             ; (the gaps before aligned pieces: 0)
 LD (CD_PADFROM),HL
 LD BC,0
C_LINK_COPY:
 CALL C_PIECE_LOOP_END
 JR Z,C_LINK_COPIED
 CALL C_ISUSED
 CALL NZ,C_COPYPIECE
 LD A,(CV_ERRORS)
 OR A
 RET NZ
 INC BC
 JR C_LINK_COPY
C_LINK_COPIED:
 ; RUNTIME_INIT
 LD HL,(CV_RTINIT)
 LD (CV_PC),HL
 LD BC,0
C_LINK_INIT:
 CALL C_PIECE_LOOP_END
 JR Z,C_LINK_INITDONE
 CALL C_ISUSED
 JR Z,C_LINK_INIT_NEXT
 PUSH BC
 LD H,B
 LD L,C
 CALL C_PIECEINIT
 LD A,D
 AND E
 INC A
 JR Z,C_LINK_INIT_SKIP
 EX DE,HL
 CALL C_PLACEADDR
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 LD A,0CDH
 CALL C_EMITAW
C_LINK_INIT_SKIP:
 POP BC
C_LINK_INIT_NEXT:
 INC BC
 JR C_LINK_INIT
C_LINK_INITDONE:
 LD A,0C9H
 CALL C_EMIT
 CALL C_MODTBL                  ; #MODULE: __MODTBL, the modules' references
 CALL C_LINKMODREFS
 ; 5. the user code's references to runtime names and to ^BC .. ^SP
 LD HL,CD_SYM
C_LINK_RTREFS:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET NC
 CALL C_SYMKIND
 CP SK_REGVAR
 JR Z,C_LINK_REGVAR
 CP SK_RUNTIME
 JR NZ,C_LINK_RTREFS_SKIP
 CALL C_RTVALUE
 PUSH HL
 JR C_LINK_RTREF_FILL
C_LINK_REGVAR:                  ; ^r: the register works + its offset
 PUSH HL
 CALL C_SYMVALUE
 LD HL,(CV_WORKSFROM)
 ADD HL,DE
 EX DE,HL
C_LINK_RTREF_FILL:
 POP HL
 PUSH HL
 LD BC,S_AUX
 ADD HL,BC
 LD C,(HL)
 INC HL
 LD B,(HL)
 LD H,B
 LD L,C
 CALL C_RESOLVE
 POP HL
C_LINK_RTREFS_SKIP:
 CALL C_SYMSKIP
 JR C_LINK_RTREFS

C_NAME_MAIN: DB 4,"MAIN"

; HL = function -> DE = its address: of a MACHINE f at an alias of a runtime
; name (SF_FUNCRT), that name's linked address + n
; (C_MAPRTALIAS: after the pieces are placed). Keeps HL.
C_FUNCVALUE:
 CALL C_SYMFLAGS
 AND SF_FUNCRT
 JP Z,C_SYMVALUE
 PUSH HL
 CALL C_SYMVALUE
 EX DE,HL                       ; the alias
 CALL C_MAPRTALIAS
 POP HL
 RET

; HL = runtime name (SK_RUNTIME) -> DE = its address: its piece's place +
; its offset. Keeps HL.
C_RTVALUE:
 PUSH HL
 CALL C_SYMVALUE                ; DE = piece
 EX DE,HL
 CALL C_PLACEADDR
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 PUSH HL
 LD BC,S_COUNT
 ADD HL,BC
 LD C,(HL)
 INC HL
 LD B,(HL)
 EX DE,HL
 ADD HL,BC
 EX DE,HL
 POP HL
 RET

; ---------------------------------------------------------------------------
; #MODULE (MODULE.ASM): the table __MODTBL, the checks that need the
; link, the modules' references.

; -> DE = the size of __MODTBL: 2 bytes a module when the runtime's
; ZXN_MODULE is linked, else 0 (as slangc). Keeps HL.
C_MODTBLSIZE:
 PUSH HL
 LD HL,C_NAME_MODMAP
 CALL C_LOOKNAME
 LD DE,0
 JR C,C_MODTBLSIZE_END
 CALL C_SYMKIND
 CP SK_RUNTIME
 JR NZ,C_MODTBLSIZE_END
 CALL C_SYMVALUE
 LD B,D
 LD C,E
 LD DE,0
 CALL C_ISUSED
 JR Z,C_MODTBLSIZE_END
 LD A,(CV_MODN)
 LD E,A
 SLA E
C_MODTBLSIZE_END:
 POP HL
 RET
C_NAME_MODMAP: DB 11,"!ZXN_MODULE"

; At CV_PC = __MODTBL: per module, the NextReg (50H + its window) and its page.
C_MODTBL:
 LD HL,0
 CALL C_MODTBLSIZE
 LD A,E
 OR A
 RET Z
 LD B,0
C_MODTBL_NEXT:
 LD A,B
 LD HL,CV_MODN
 CP (HL)
 RET NC
 PUSH BC
 CALL C_LMREC                   ; the record at CV_LMREC
 POP BC
 LD A,(CV_LMREC+MR_ORG+1)
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,050H
 CALL C_EMIT
 LD A,(CV_LMREC+MR_PAGE)
 CALL C_EMIT
 INC B
 JR C_MODTBL_NEXT

; A = module -> its record copied to CV_LMREC. Keeps BC.
C_LMREC:
 PUSH BC
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD DE,MT_MODS
 ADD HL,DE
 LD E,PG_MODULE
 CALL C_WIN
 LD DE,CV_LMREC
 LD BC,MR_SIZE
 LDIR
 POP BC
 RET

; The modules' checks (errors at the #MODULE line), and IDE_MODPAGES.
C_LINKMODULES:
 CALL K_IDEBLOCK
 LD DE,IDE_MODPAGES
 ADD HL,DE
 LD B,IDE_MODPAGESN
C_LM_CLEAR:
 LD (HL),0
 INC HL
 DJNZ C_LM_CLEAR
 LD B,0
C_LM_NEXT:
 LD A,B
 LD HL,CV_MODN
 CP (HL)
 JP NC,C_LINKCALLS
 PUSH BC
 CALL C_LMREC
 LD A,(CV_LMREC+MR_FLAGS)       ; an error at #MODULE: reported, not written
 OR A
 JP NZ,C_LM_DONE
 LD HL,(CV_LMREC+MR_LINE)
 LD (CV_LINENO),HL
 LD A,(CV_LMREC+MR_SRC)
 LD (CV_SRC),A
 ; its page for the NEX
 LD A,(CV_LMREC+MR_PAGE)
 SUB PG_USER_FIRST
 LD C,A
 SRL A
 SRL A
 SRL A
 LD E,A
 LD D,0
 CALL K_IDEBLOCK
 ADD HL,DE
 LD DE,IDE_MODPAGES
 ADD HL,DE
 LD A,C
 AND 7
 LD B,A
 LD A,1
 JR Z,C_LM_BIT
C_LM_SHIFT:
 ADD A,A
 DJNZ C_LM_SHIFT
C_LM_BIT:
 OR (HL)
 LD (HL),A
 ; CONST __LOWRAM
 LD A,(CV_LOWRAM)
 LD C,A
 LD A,(CV_LMREC+MR_ORG+1)
 CP 040H
 JR NC,C_LM_HIGH
 LD B,A
 LD A,C
 OR A
 LD A,E_MODLOWRAM
 JR Z,C_LM_ERR
 LD A,(CV_LMREC+MR_PAGE)
 CP C
 LD A,B
 JR NZ,C_LM_LOWNOT
 CP 020H                        ; the __LOWRAM page: 0000H-1FFFH only
 LD A,E_MODLOWPG1
 JR NC,C_LM_ERR
 JR C_LM_AREAS
C_LM_LOWNOT:
 CP 020H                        ; another page: 2000H-3FFFH only
 LD A,E_MODLOWPG0
 JR C,C_LM_ERR
 JR C_LM_AREAS
C_LM_HIGH:
 LD A,C
 OR A
 JR Z,C_LM_AREAS
 LD A,(CV_LMREC+MR_PAGE)
 SUB C
 CP 2
 LD A,E_MODLOWPG
 JR C,C_LM_ERR
C_LM_AREAS:                     ; the window and the main program's areas
#IF MZ25_MOD_EMBEDDED == 1
 ; Separate files only need the execution window.
 LD HL,0C000H
 LD DE,0E000H
#ELSE
 LD A,(CV_LMREC+MR_ORG+1)
 AND 0E0H
 LD H,A
 LD L,0
 ADD A,020H
 LD D,A
 LD E,0                         ; [HL, DE) = the window
#ENDIF
 LD BC,(CV_ORG)
 LD IX,(CV_RTEND)
 CALL C_OVERLAP
 JR C,C_LM_OVER
#IF MZ25_MOD_EMBEDDED == 1
 ; Keep WORK and stack outside the appended loader as well.
 LD HL,04000H
#ENDIF
 LD BC,(CV_WORK)
 LD IX,(CV_WORKEND)
 CALL C_OVERLAP
 JR C,C_LM_OVER
 LD BC,(CV_STACKLOW)
 LD IX,(CV_STACKTOP)
 CALL C_OVERLAP
 JR NC,C_LM_DONE
C_LM_OVER:
 LD A,E_MODOVER
C_LM_ERR:
 CALL C_REPORT
C_LM_DONE:
 POP BC
 INC B
 JP C_LM_NEXT

; HL = function: MAIN or one the runtime calls (VSYNC_PROC). In a #MODULE,
; an error at its line: they are called with the main program's pages
; (#MODULE). Keeps HL.
C_NOTINMOD:
 PUSH HL
 CALL C_FLOATOP
 DB FOP_FUNCOF                  ; CF: in none
 JR C,C_NOTINMOD_END
 POP HL
 PUSH HL
 LD DE,S_LINE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (CV_LINENO),DE
 XOR A
 LD (CV_SRC),A
 LD A,E_MODMAIN
 CALL C_REPORT
C_NOTINMOD_END:
 POP HL
 RET

; [HL, DE) and [BC, IX) -> CF: they overlap (BC < DE and HL < IX). Keeps BC,
; DE, HL, IX.
C_OVERLAP:
 PUSH HL
 LD H,B
 LD L,C
 OR A
 SBC HL,DE                      ; BC - DE: CF when BC < DE
 POP HL
 RET NC
 PUSH DE
 PUSH IX
 POP DE                         ; DE = IX (0: 10000H)
 LD A,D
 OR E
 JR Z,C_OVERLAP_YES
 EX DE,HL
 SCF
 SBC HL,DE                      ; IX - HL - 1: NC when IX > HL
 EX DE,HL
 POP DE
 CCF
 RET
C_OVERLAP_YES:
 POP DE
 SCF
 RET

; The calls (PG_CALLS): from each module's functions, through
; any function, no function of another module in the same window, and not
; the runtime's ZXN_MODULE (the module would map itself away).
C_LINKCALLS:
 LD A,(CV_MODN)
 OR A
 RET Z
 LD A,(CV_CALLFULL)
 OR A
 JR Z,C_LC_GO
 XOR A
 CALL C_LMREC
 CALL C_LM_AT
 LD A,E_MODCALLS
 JP C_REPORT
C_LC_GO:
 XOR A
C_LC_MODULE:
 LD HL,CV_MODN
 CP (HL)
 JP NC,C_LC_CLEAR
 LD (CV_LMI),A
 CALL C_LMREC
 LD A,(CV_LMREC+MR_FLAGS)
 OR A
 JP NZ,C_LC_NEXTMOD
 CALL C_LM_AT
 CALL C_LC_CLEAR                ; nothing reached yet
 ; its functions: reached
 LD HL,(CV_MODFUNCN)
 LD (CV_LMN),HL
 LD HL,MT_FUNC
C_LC_OWN:
 LD BC,(CV_LMN)
 LD A,B
 OR C
 JR Z,C_LC_ROUND
 DEC BC
 LD (CV_LMN),BC
 LD E,PG_MODULE
 CALL C_WIN
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD A,(CV_LMI)
 CP (HL)
 INC HL
 JR NZ,C_LC_OWN
 EX DE,HL
 CALL C_REACH
 EX DE,HL
 JR C_LC_OWN
C_LC_ROUND:                     ; follow the calls until nothing new
 XOR A
 LD (CV_CHANGED),A
 LD HL,(CV_CALLN)
 LD (CV_LMN),HL
 LD HL,CT_BASE
 LD DE,0
 LD (CV_LMCALLER),DE
C_LC_WORD:
 LD BC,(CV_LMN)
 LD A,B
 OR C
 JR Z,C_LC_ROUNDEND
 DEC BC
 LD (CV_LMN),BC
 LD E,PG_CALLS
 CALL C_WIN
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD A,D
 OR E
 JR NZ,C_LC_CALLEE
 LD E,(HL)                      ; 0: a caller follows
 INC HL
 LD D,(HL)
 INC HL
 LD (CV_LMCALLER),DE
 LD BC,(CV_LMN)
 DEC BC
 LD (CV_LMN),BC
 JR C_LC_WORD
C_LC_CALLEE:
 PUSH HL
 LD HL,(CV_LMCALLER)
 CALL C_REACHED
 JR Z,C_LC_SKIP                 ; the caller is not reached
 EX DE,HL
 LD A,H
 OR A
 JR NZ,C_LC_FUNC
 LD A,L
 DEC A
 JR NZ,C_LC_FUNC
 LD A,E_MODMAP                  ; 0001H: ZXN_MODULE
 JR C_LC_FOUND
C_LC_FUNC:
 CALL C_REACHED
 JR NZ,C_LC_SKIP
 CALL C_REACH
 LD A,1
 LD (CV_CHANGED),A
 CALL C_FLOATOP                 ; -> A = its module, CF: none
 DB FOP_FUNCOF
 JR C,C_LC_SKIP
 LD HL,CV_LMI
 CP (HL)
 JR Z,C_LC_SKIP
 CALL C_LMREC                   ; the other module: its window?
 LD A,(CV_LMREC+MR_ORG+1)
 PUSH AF
 LD A,(CV_LMI)
 CALL C_LMREC
 POP AF
 LD HL,CV_LMREC+MR_ORG+1
 XOR (HL)
 AND 0E0H
 JR NZ,C_LC_SKIP
 LD A,E_MODSAME
C_LC_FOUND:
 POP HL
 CALL C_REPORT
 JR C_LC_NEXTMOD
C_LC_SKIP:
 POP HL
 JR C_LC_WORD
C_LC_ROUNDEND:
 LD A,(CV_CHANGED)
 OR A
 JP NZ,C_LC_ROUND
C_LC_NEXTMOD:
 LD A,(CV_LMI)
 INC A
 JP C_LC_MODULE

; The error line: the module at CV_LMREC.
C_LM_AT:
 LD HL,(CV_LMREC+MR_LINE)
 LD (CV_LINENO),HL
 LD A,(CV_LMREC+MR_SRC)
 LD (CV_SRC),A
 RET

; No function or #ASM label reached (SF_REACHED off).
C_LC_CLEAR:
 LD HL,CD_SYM
C_LC_CLEAR_NEXT:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET NC
 CALL C_SYMKIND
 CP SK_FUNC
 JR Z,C_LC_CLEAR_IT
 CP SK_ASMLABEL
 JR NZ,C_LC_CLEAR_SKIP
C_LC_CLEAR_IT:
 PUSH HL
 LD DE,S_FLAGS
 ADD HL,DE
 RES 5,(HL)                     ; SF_REACHED
 POP HL
C_LC_CLEAR_SKIP:
 CALL C_SYMSKIP
 JR C_LC_CLEAR_NEXT

; HL = function -> NZ: reached. Keeps HL, DE.
C_REACHED:
 CALL C_SYMFLAGS
 AND SF_REACHED
 RET
; HL = function: reached. Keeps HL, DE.
C_REACH:
 LD A,SF_REACHED
 JP C_SETFLAG

; The modules' chains (MT_REC), each with its module's page mapped.
C_LINKMODREFS:
 LD HL,0
C_LMR_NEXT:
 LD DE,(CV_MODRECN)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR NC,C_LMR_END
 PUSH HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE
 LD DE,MT_REC
 ADD HL,DE
 LD E,PG_MODULE
 CALL C_WIN
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD C,(HL)
 INC HL
 LD B,(HL)
 INC HL
 LD A,(HL)
 INC A
 CALL C_FLOATOP
 DB FOP_MODMAP
 PUSH BC                        ; the chain
 EX DE,HL                       ; HL = symbol
 CALL C_SYMKIND
 CP SK_RUNTIME
 JR Z,C_LMR_RT
 CP SK_REGVAR
 JR Z,C_LMR_REG
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR Z,C_LMR_SKIP                ; never defined: reported elsewhere
 CALL C_SYMVALUE
 JR C_LMR_FILL
C_LMR_RT:
 CALL C_RTVALUE
 JR C_LMR_FILL
C_LMR_REG:
 CALL C_SYMVALUE
 LD HL,(CV_WORKSFROM)
 ADD HL,DE
 EX DE,HL
C_LMR_FILL:
 POP HL
 CALL C_RESOLVE
 JR C_LMR_DONE
C_LMR_SKIP:
 POP HL
C_LMR_DONE:
 POP HL
 INC HL
 JR C_LMR_NEXT
C_LMR_END:
 XOR A
 CALL C_FLOATOP
 DB FOP_MODMAP
 RET

; CONST __NOROM = 1 (slang #279) and CONST __LOWRAM = page (#280): the bits
; of CV_VARIANTS and CV_LOWRAM, read here when every name is known. Each must
; be a plain integer CONST (not 0.5, an #ASM EQU behind the CONST or a VAR;
; 1.0 is 1), as in slangc: __NOROM 0 or 1, __LOWRAM 0 or a user page whose
; next one is a user page too (30-54, 30-184 with __RAM2MB), and only with
; __NOROM = 1. Errors at the CONST's line. On a target without one of them
; (or __RAM2MB) it must be 0 or not there. __STACKTOP on a target without
; it (an x1 COM keeps LSX's stack) is a plain CONST, as in slangc (its test
; StackTop_OtherEnvsUnchanged; C_SPECIALS does not read it).
C_LINKVARIANTS:
 LD HL,C_NAME_RAM2MB2
 LD B,TGF_RAM2MB
 CALL C_LV_FEATURE
 RET C
 LD HL,C_NAME_LOWRAM
 LD B,TGF_LOWRAM
 CALL C_LV_FEATURE
 RET C
 LD HL,C_NAME_NOROM
 LD B,TGF_NOROM
 CALL C_LV_FEATURE
 RET C
 LD HL,C_NAME_NOROM
 LD A,E_NOROM
 CALL C_LINKCONST
 RET C
 LD A,D
 OR A
 JR NZ,C_LV_NOROMBAD
 LD A,E
 CP 2
 JR NC,C_LV_NOROMBAD
 LD (CV_VARIANTS),A
 LD HL,C_NAME_LOWRAM
 LD A,E_LOWRAM
 CALL C_LINKCONST
 RET C
 LD A,D
 OR E
 RET Z                          ; 0, or no __LOWRAM
 LD A,D
 OR A
 JR NZ,C_LV_LOWBAD
 LD A,E
 CP 30
 JR C,C_LV_LOWBAD
 LD C,E
 PUSH HL
 CALL K_IDEBLOCK
 LD DE,IDE_WIDE
 ADD HL,DE
 LD A,(HL)
 POP HL
 OR A
 LD A,54
 JR Z,C_LV_LOWMAX
 LD A,184
C_LV_LOWMAX:
 CP C
 JR C,C_LV_LOWBAD
 LD A,(CV_VARIANTS)
 OR A
 LD A,E_LOWROM
 JR Z,C_LINKBAD
 LD A,C
 LD (CV_LOWRAM),A
 LD A,3
 LD (CV_VARIANTS),A
 RET
C_LV_NOROMBAD:
 LD A,E_NOROM
 JR C_LINKBAD
C_LV_LOWBAD:
 LD A,E_LOWRAM
 JR C_LINKBAD
; HL = name, B = its TGF_*: CF (reported) when the target lacks it and the
; name is a CONST other than 0.
C_LV_FEATURE:
 LD A,(CV_TGFEAT)
 AND B
 RET NZ
 LD A,E_TARGET
 CALL C_LINKCONST
 RET C
 LD A,D
 OR E
 RET Z
 LD A,E_TARGET
 JR C_LINKBAD

; HL = name, A = the error for a bad one -> NC, DE = the value of that plain
; integer CONST (HL = it), DE = 0 when there is no such name; CF when it is
; another kind of name or a FLOAT (reported).
C_LINKCONST:
 PUSH AF
 CALL C_LOOKNAME
 JR NC,C_LINKCONST_HAVE
 POP AF
 LD DE,0
 OR A
 RET
C_LINKCONST_HAVE:
 CALL C_SYMKIND
 CP SK_CONST
 JR NZ,C_LINKCONST_BAD
 CALL C_SYMTYPE
 AND ST_FLOAT
 JR NZ,C_LINKCONST_BAD
 POP AF
 CALL C_SYMVALUE
 OR A
 RET
C_LINKCONST_BAD:
 POP AF
; HL = symbol, A = error: reported at the symbol's line. -> CF
C_LINKBAD:
 LD DE,S_LINE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (CV_LINENO),DE
 CALL C_REPORT
 SCF
 RET
C_NAME_NOROM:  DB 7,"__NOROM"
C_NAME_LOWRAM: DB 8,"__LOWRAM"
C_NAME_RAM2MB2: DB 8,"__RAM2MB"

; HL = name (length + chars) -> symbol in HL, NC; CF when not defined.
C_LOOKNAME:
 LD DE,CD_NAME
 LD C,(HL)
 INC C
 LD B,0
 LDIR
 XOR A
 LD (DE),A
 JP C_FIND

; BC = piece: Z at the end of the pieces. Keeps BC, DE, HL.
C_PIECE_LOOP_END:
 PUSH HL
 LD HL,(CV_NPIECES)
 OR A
 SBC HL,BC
 POP HL
 RET

; HL = piece -> HL = &CD_PLACE[piece] (256-511: CD_PLACEHI). Keeps BC, DE.
C_PLACEADDR:
 PUSH BC
 LD B,H
 LD C,L
 CALL C_PIECECHK
 POP BC
 PUSH DE
 LD DE,CD_PLACE
 BIT 0,H
 JR Z,C_PLACEADDR_LOW
 LD DE,CD_PLACEHI
 LD H,0
C_PLACEADDR_LOW:
 ADD HL,HL
 ADD HL,DE
 POP DE
 RET

; HL = SLB offset of a piece record -> HL at its dependency count.
C_SKIPTODEPS:
 INC HL
 INC HL                         ; size
 INC HL
 INC HL
 INC HL                         ; code offset
 CALL C_SLBWORD                 ; relocations
 EX DE,HL
 ADD HL,HL
 ADD HL,DE
 CALL C_SLBWORD                 ; externals: 7 bytes each
 PUSH HL
 LD H,D
 LD L,E
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 OR A
 SBC HL,DE
 POP DE
 ADD HL,DE
 RET

; HL = piece -> DE = its init piece (0FFFFH = none). Keeps BC.
C_PIECEINIT:
 PUSH BC
 CALL C_PIECEREC
 CALL C_SKIPTODEPS
 CALL C_SKIPLIST                ; deps
 CALL C_SKIPLIST                ; works
 CALL C_SLBWORD
 POP BC
 RET

; HL = piece -> A = its start's alignment (2 to the power of A). Keeps BC.
C_PIECEALIGN:
 PUSH BC
 CALL C_PIECEREC
 CALL C_SKIPTODEPS
 CALL C_SKIPLIST                ; deps
 CALL C_SKIPLIST                ; works
 INC HL
 INC HL                         ; the init piece
 CALL C_SLBBYTE
 POP BC
 RET

; A = n (0-8) -> A = 2^n - 1 (the mask), Z when 0. More than 8: E_LIBRARY
;. Keeps BC, DE, HL.
C_ALIGNMASK:
 CP 9
 JP NC,C_TABLE_BAD
 OR A
 RET Z
 PUSH BC
 LD B,A
 XOR A
C_ALIGNMASK_NEXT:
 SCF
 RLA
 DJNZ C_ALIGNMASK_NEXT
 POP BC
 OR A
 RET

; HL = where the next piece goes, BC = the piece: HL up to its alignment
; (C_PIECEALIGN). Past FFFFH: E_REGION (C_LINK_WRAP). Nothing is
; written: the bytes passed over are 0 in the copy (C_COPYPIECE, after the
; areas are checked). Keeps BC.
C_PLACEALIGN:
 PUSH HL
 LD H,B
 LD L,C
 CALL C_PIECEALIGN
 POP HL
 CALL C_ALIGNMASK
 RET Z
 LD E,A
 LD D,0
 ADD HL,DE
 JP C,C_LINK_WRAP
 LD A,E
 CPL
 AND L
 LD L,A
 RET

; DE = a piece's address: 0 from CD_PADFROM up to it (its alignment's gap).
; Keeps BC, DE, HL.
C_PADTO:
 PUSH HL
 LD HL,(CD_PADFROM)
C_PADTO_NEXT:
 OR A
 SBC HL,DE
 ADD HL,DE
 JR NC,C_PADTO_END
 XOR A
 CALL C_POKE
 INC HL
 JR C_PADTO_NEXT
C_PADTO_END:
 POP HL
 RET

; HL at a count byte followed by that many words: skip them all.
C_SKIPLIST:
 CALL C_SLBBYTE
 INC HL
 LD E,A
 LD D,0
 ADD HL,DE
 ADD HL,DE
 RET

; (SP+2) = &works[id] (pushed by the caller), DE = next free WORK byte,
; the work id was just read: look it up in the @works table.
; Called with HL = &works[id]: -> DE aligned, BC = size.
C_WORKENTRY:
 PUSH DE
 LD DE,CD_WORKS
 OR A
 SBC HL,DE
 SRL H
 RR L                           ; id
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE                      ; 5 * id
 PUSH HL
 LD A,SH_WORKS
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 INC HL
 INC HL                         ; skip the name
 CALL C_SLBWORD
 LD B,D
 LD C,E                         ; size
 CALL C_SLBBYTE                 ; alignment: 2 to the power of this
 POP DE
 CALL C_ALIGNMASK               ; A = align - 1
 RET Z
 ; DE = (DE + align - 1) & -align (align is a power of 2, up to 256)
 LD L,A
 LD H,0
 ADD HL,DE
 JP C,C_LINK_WRAP
 CPL
 AND L
 LD E,A
 LD D,H
 RET

; ---------------------------------------------------------------------------
; Area checks (docs/memory-map.md): code [ORG, RTEND), WORK [WORK, WORKEND),
; stack [STACKTOP-1K, STACKTOP) must lie in 8000H-FCFFH and not overlap.
C_AREAS:
 XOR A                          ; (the checks of WORK counted: x1's WORK
 LD (CV_WORKCHK),A              ;  after the code)
 LD HL,(CV_ORG)
 LD DE,(CV_RTEND)
 CALL C_AREA_IN
 CALL C_WORKCHK
 LD HL,(CV_WORK)
 LD DE,(CV_WORKEND)
 CALL C_AREA_IN
 CALL C_WORKCHK
 ; the stack: 1K below __STACKTOP, rounded down to 16 bytes where the
 ; kernel puts its guard; this whole range is what gets checked
 LD HL,(CV_STACKTOP)
 LD DE,STACK_SIZE
 OR A
 SBC HL,DE
 JR C,C_AREA_BAD
 LD A,L
 AND 0F0H
 LD L,A
 LD (CV_STACKLOW),HL
 LD DE,(CV_STACKTOP)
 CALL C_AREA_IN
 ; overlaps
 CALL C_WORKCHK
 LD HL,(CV_ORG)
 LD DE,(CV_RTEND)
 LD BC,(CV_WORK)
 LD IX,(CV_WORKEND)
 CALL C_AREA_APART
 CALL C_WORKCHK
 LD HL,(CV_ORG)
 LD DE,(CV_RTEND)
 CALL C_STACKAREA
 CALL C_AREA_APART
 CALL C_WORKCHK
 LD HL,(CV_WORK)
 LD DE,(CV_WORKEND)
 CALL C_STACKAREA
 JP C_AREA_APART
; The next check of C_AREAS is of WORK or not, in turn (each call): code
; not, WORK yes (then the stack not, the flag as it is), code and WORK apart
; yes, code and stack not, WORK and stack yes.
C_WORKCHK:
 LD HL,CV_WORKCHK
 LD A,(HL)
 XOR 1
 LD (HL),A
 RET
C_STACKAREA:                    ; -> BC = stack low, IX = stack top
 LD BC,(CV_STACKLOW)
 LD IX,(CV_STACKTOP)
 RET
; [HL, DE) within [the target's ORG, its limit] and not wrapped (DE >= HL):
; a range whose end went past FFFFH comes back as a small end below its start.
C_AREA_IN:
 LD A,(CV_TGMIN+1)
 DEC A
 CP H
 JR NC,C_AREA_BAD
 EX DE,HL
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR C,C_AREA_BAD
 LD BC,(CV_TGLIMIT)
 INC BC
 OR A
 SBC HL,BC
 RET C
C_AREA_BAD:
 LD A,(CV_WORKCHK)              ; (a check of WORK counted: x1's WORK after
 LD HL,CV_REGIONBAD             ;  the code)
 ADD A,(HL)
 LD (HL),A
 LD A,E_REGION
 JP C_REPORT
; [HL, DE) and [BC, IX) do not overlap: DE <= BC or IX <= HL
C_AREA_APART:
 PUSH HL
 EX DE,HL
 OR A
 SBC HL,BC                      ; end1 - start2
 POP HL
 RET C
 RET Z
 PUSH IX
 POP DE
 EX DE,HL                       ; HL = end2, DE = start1
 OR A
 SBC HL,DE
 RET C
 RET Z
 JR C_AREA_BAD

; ---------------------------------------------------------------------------
; Values of the linker symbols, in C_LINKNAMES order, into CD_BUF.
C_LINKVALUES:
 LD IX,CD_BUF
 LD HL,(CV_WORK)
 CALL C_LV_PUT                  ; __WORK__
 LD HL,(CV_WORKEND)
 CALL C_LV_PUT                  ; __WORKEND__
 LD HL,(CV_IYWORK)
 CALL C_LV_PUT                  ; __IYWORK
 LD HL,(CV_WORKEND)
 CALL C_LV_PUT                  ; __IYEND
 LD HL,C_NAME_MAIN
 CALL C_LOOKNAME
 CALL C_NOTINMOD
 CALL C_FUNCVALUE
 EX DE,HL
 CALL C_LV_PUT                  ; MAIN
 LD HL,(CV_RTINIT)
 CALL C_LV_PUT                  ; RUNTIME_INIT
 LD HL,(CV_TMP)
 LD B,9
C_LINKVALUES_REG:
 CALL C_LV_PUT                  ; _BC .. _SP
 INC HL
 INC HL
 LD A,B
 CP 4
 JR NZ,C_LINKVALUES_NEXT
 INC HL                         ; _AF is 3 bytes: F, A, 0 (^A is A alone)
C_LINKVALUES_NEXT:
 DJNZ C_LINKVALUES_REG
 LD HL,(CV_STACKTOP)
 CALL C_LV_PUT                  ; __STACKTOP
 LD HL,(CV_LOWRAM)
 CALL C_LV_PUT                  ; __LOWRAM
 LD HL,(CV_MODTBL)
 CALL C_LV_PUT                  ; __MODTBL
 LD HL,(CV_WORKEND)
 LD DE,(CV_WORK)
 OR A
 SBC HL,DE                      ; __WORKSIZE__ (__WORKEND__-__WORK__)
C_LV_PUT:
 LD (IX+0),L
 LD (IX+1),H
 INC IX
 INC IX
 RET
C_LINKNAMES:
 DB 8,"__WORK__"
 DB 11,"__WORKEND__"
 DB 8,"__IYWORK"
 DB 7,"__IYEND"
 DB 4,"MAIN"
 DB 12,"RUNTIME_INIT"
 DB 3,"_BC"
 DB 3,"_DE"
 DB 3,"_HL"
 DB 3,"_IX"
 DB 3,"_IY"
 DB 3,"_AF"
 DB 6,"_CARRY"
 DB 5,"_ZERO"
 DB 3,"_SP"
 DB 10,"__STACKTOP"
 DB 8,"__LOWRAM"
 DB 8,"__MODTBL"
 DB 12,"__WORKSIZE__"
 DB 0

; HL = SLB string offset (relative): -> DE = value of that linker symbol,
; NC; CF when it is not one of them.
C_LINKVALUE:
 PUSH BC
 PUSH HL
 LD A,SH_STRINGS
 CALL C_SLBHDR
 POP HL
 ADD HL,DE                      ; absolute
 LD DE,C_LINKNAMES
 LD IX,CD_BUF
C_LINKVALUE_NEXT:
 LD A,(DE)
 OR A
 SCF
 JR Z,C_LINKVALUE_END
 PUSH HL
 PUSH DE
 CALL C_SLBBYTE
 LD B,A
 INC B
C_LINKVALUE_CMP:
 CALL C_SLBBYTE
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,C_LINKVALUE_DIFF
 INC HL
 INC DE
 DJNZ C_LINKVALUE_CMP
 POP DE
 POP HL
 LD E,(IX+0)
 LD D,(IX+1)
 OR A
 JR C_LINKVALUE_END
C_LINKVALUE_DIFF:
 POP DE
 POP HL
 LD A,(DE)
 INC A
 ADD A,E
 LD E,A
 JR NC,C_LINKVALUE_NC
 INC D
C_LINKVALUE_NC:
 INC IX
 INC IX
 JR C_LINKVALUE_NEXT
C_LINKVALUE_END:
 POP BC
 RET

; ---------------------------------------------------------------------------
; Copy piece BC to its place and fill it in. Keeps BC.
C_COPYPIECE:
 PUSH BC
 LD H,B
 LD L,C
 CALL C_PLACEADDR
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (CV_TMP+2),DE               ; base
 CALL C_PADTO                   ; 0 up to it from the last piece's end
 LD H,B
 LD L,C
 CALL C_PIECEREC
 CALL C_SLBWORD                 ; DE = size
 PUSH DE
 CALL C_SLBWORD                 ; DE = code offset (low 16 bits)
 INC HL                         ; skip its third byte
 EX (SP),HL                     ; HL = size, (SP) = record position
 LD B,H
 LD C,L
 EX DE,HL                       ; HL = code in the SLB
 LD DE,(CV_TMP+2)
C_COPYPIECE_BYTE:
 LD A,B
 OR C
 JR Z,C_COPYPIECE_RELOCS
 CALL C_SLBBYTE
 EX DE,HL
 CALL C_POKE
 EX DE,HL
 INC HL
 INC DE
 DEC BC
 JR C_COPYPIECE_BYTE
C_COPYPIECE_RELOCS:
 LD (CD_PADFROM),DE             ; (its end)
 POP HL                         ; record: relocation count
 CALL C_SLBWORD
 LD B,D
 LD C,E
C_COPYPIECE_RELOC:
 LD A,B
 OR C
 JR Z,C_COPYPIECE_EXTERNS
 PUSH BC
 CALL C_SLBWORD                 ; DE = offset
 PUSH HL
 LD HL,(CV_TMP+2)
 ADD HL,DE                      ; address of the word
 CALL C_PEEKW
 PUSH HL
 LD HL,(CV_TMP+2)
 ADD HL,DE
 EX DE,HL                       ; DE = word + base
 POP HL
 CALL C_POKEW
 POP HL
 POP BC
 DEC BC
 JR C_COPYPIECE_RELOC
C_COPYPIECE_EXTERNS:
 CALL C_SLBWORD
 LD B,D
 LD C,E
C_COPYPIECE_EXTERN:
 LD A,B
 OR C
 JR Z,C_COPYPIECE_DONE
 PUSH BC
 CALL C_SLBWORD                 ; position
 LD (CV_TMP+4),DE
 CALL C_SLBBYTE                 ; kind
 INC HL
 LD (CV_TMP+6),A
 CALL C_SLBWORD                 ; target
 PUSH DE
 CALL C_SLBWORD                 ; addend
 EX (SP),HL                     ; HL = target, (SP) = record position
 PUSH DE                        ; addend
 CALL C_EXTVALUE                ; HL = target -> DE = value (or error)
 POP HL
 ADD HL,DE                      ; value + addend
 EX DE,HL
 LD HL,(CV_TMP+2)
 LD BC,(CV_TMP+4)
 ADD HL,BC                      ; HL = address
 LD A,(CV_TMP+6)
 CP 4
 JR Z,C_COPYPIECE_REL8
 CP 5                           ; a work symbol's high byte (one byte)
 JR Z,C_COPYPIECE_HIGH
 CP 6                           ; a piece's label's high byte
 JR Z,C_COPYPIECE_HIGH
 CP 7                           ;  its low byte
 JR Z,C_COPYPIECE_LOW
 CALL C_POKEW
 JR C_COPYPIECE_EXT_NEXT
C_COPYPIECE_HIGH:
 LD A,D
 CALL C_POKE
 JR C_COPYPIECE_EXT_NEXT
C_COPYPIECE_LOW:
 LD A,E
 CALL C_POKE
 JR C_COPYPIECE_EXT_NEXT
C_COPYPIECE_REL8:
 ; displacement = target - (address + 1)
 PUSH HL
 INC HL
 EX DE,HL
 OR A
 SBC HL,DE
 LD A,L                         ; -128..127? (a piece between them may have
 RLA                            ;  moved with its alignment)
 LD A,H
 ADC A,0
 JP NZ,C_TABLE_BAD
 LD A,L
 POP HL
 CALL C_POKE
C_COPYPIECE_EXT_NEXT:
 POP HL
 POP BC
 DEC BC
 JR C_COPYPIECE_EXTERN
C_COPYPIECE_DONE:
 POP BC
 RET

; External of kind CV_TMP+6, HL = target -> DE = value.
C_EXTVALUE:
 LD A,(CV_TMP+6)
 OR A
 JP Z,C_EXT_PIECE
 CP 4
 JP Z,C_EXT_PIECE
 CP 6
 JR Z,C_EXT_BYTE
 CP 7
 JR Z,C_EXT_BYTE
 CP 1
 JP Z,C_EXT_WORK
 CP 5                           ; (the high byte of one)
 JP Z,C_EXT_WORK
 ; 2 linker, 3 user: name from the symbol list
 ADD HL,HL
 PUSH HL
 LD A,SH_SYMBOLS
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 CALL C_SLBWORD                 ; DE = string offset
 EX DE,HL
 LD A,(CV_TMP+6)
 CP 2
 JR NZ,C_EXT_USER
 CALL C_LINKVALUE
 RET NC
C_EXT_BAD:
 LD A,E_LIBRARY
 CALL C_REPORT
 LD DE,0
 RET
C_EXT_USER:
 ; the user's function (or #ASM label) of that name
 PUSH HL
 LD A,SH_STRINGS
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 CALL C_SLBBYTE
 LD B,A
 LD DE,CD_NAME
 LD (DE),A
 INC DE
C_EXT_USER_COPY:
 INC HL
 CALL C_SLBBYTE
 LD (DE),A
 INC DE
 DJNZ C_EXT_USER_COPY
 XOR A
 LD (DE),A
 CALL C_FIND
 JR C,C_EXT_USER_BAD
 CALL C_SYMKIND
 CP SK_FUNC
 JR Z,C_EXT_USER_FUNC
 ; A defined #ASM label or EQU of the program resolves to its value, as
 ; in slangc (SPDRV2_UPDATE's LD DE,!sprite_color_table). Not in a text
 ; with a #MODULE (the Next's): an EQU written after a module can name a
 ; label in it, and the module checks do not see that; there the runtime
 ; links functions only, as before.
 CP SK_ASMLABEL
 JR NZ,C_EXT_USER_BAD
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR Z,C_EXT_USER_BAD
 LD A,(CV_MODN)                 ; (the modules read)
 OR A
 JR NZ,C_EXT_USER_BAD
 JP C_SYMVALUE
C_EXT_USER_FUNC:
 CALL C_NOTINMOD
 JP C_FUNCVALUE
C_EXT_USER_BAD:
 LD A,E_RTNEEDS
 CALL C_REPORT
 LD DE,0
 RET
C_EXT_BYTE:                     ; a byte of a label: FFFFH is this piece's own
 LD A,H                         ;  (the record copied may be a variant's, put in
 AND L                          ;  its X's place)
 INC A
 JR NZ,C_EXT_PIECE
 LD DE,(CV_TMP+2)
 RET
C_EXT_PIECE:
 CALL C_PLACEADDR
 LD E,(HL)
 INC HL
 LD D,(HL)
 RET
C_EXT_WORK:
 CALL C_WORKADDR
 LD E,(HL)
 INC HL
 LD D,(HL)
 RET
