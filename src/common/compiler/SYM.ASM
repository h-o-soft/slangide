; Compiler - symbol table.
;
; Entries (CVARS.inc S_*) are appended from CD_SYM and chained per hash
; bucket, newest first. Locals are the entries at or above CV_LOCALMARK;
; C_DROPLOCALS unlinks them at the end of a function, so a local hides a
; global of the same name only inside its function. Names are upper case.

; Hash of the name at HL (length byte + chars): rotate left, XOR each
; character (the same function as the SLB name table). -> A. Keeps HL.
C_HASHNAME:
 PUSH HL
 PUSH BC
 LD B,(HL)
 XOR A
 INC HL
C_HASHNAME_NEXT:
 RLCA
 XOR (HL)
 INC HL
 DJNZ C_HASHNAME_NEXT
 POP BC
 POP HL
 RET

; Bucket of CD_NAME -> HL = address of its head.
C_BUCKET:
 LD HL,CD_NAME
 CALL C_HASHNAME
 AND 07FH
 LD L,A
 LD H,0
 ADD HL,HL
 LD A,H
 ADD A,CD_HASH/256
 LD H,A
 RET

; Find CD_NAME. -> HL = symbol, NC when found; CF when not found. A name
; of a built library this compile took is added the first time it is looked
; for (C_LIBNAME); C_FINDHERE looks in the table only.
C_FIND:
 CALL C_FINDHERE
 RET NC
 JP C_LIBNAME
 INCLUDE "host/chost_lib.inc"
C_FINDHERE:
 CALL C_BUCKET
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
C_FIND_NEXT:
 LD A,H
 OR L
 SCF
 RET Z
 PUSH HL
 LD DE,S_LEN
 ADD HL,DE
 LD DE,CD_NAME
 LD A,(DE)
 LD B,A
 INC B                          ; compare the length byte too
C_FIND_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,C_FIND_DIFF
 INC HL
 INC DE
 DJNZ C_FIND_CMP
 POP HL
 OR A
 RET
C_FIND_DIFF:
 POP HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 JR C_FIND_NEXT

; Add CD_NAME with kind A. Value, aux, flags, count and frame are 0; the
; line is the current one.
; -> HL = symbol. Symbol table full is an error.
C_ADD:
 PUSH AF
 LD HL,(CV_SYMTOP)
 LD DE,S_NAME+L_NAME+1+RB_SIZE ; room for a prescan reader block too
 ADD HL,DE
 LD DE,CD_SYMEND
 OR A
 SBC HL,DE
 JR C,C_ADD_ROOM
 POP AF                         ; full: stop the compile (in either pass;
 LD A,E_SYMFULL                 ; the prescan must not go on as if added)
 CALL C_REPORT
 JP C_FAILED
C_ADD_ROOM:
 CALL C_BUCKET                  ; link it in front of the bucket
 LD DE,(CV_SYMTOP)
 LD C,(HL)
 LD (HL),E
 INC HL
 LD B,(HL)
 LD (HL),D
 EX DE,HL                       ; HL = new entry
 PUSH HL
 LD (HL),C
 INC HL
 LD (HL),B
 INC HL
 POP DE
 POP AF
 LD (HL),A                      ; S_KIND
 INC HL
 LD B,S_LEN-S_FLAGS
C_ADD_CLEAR:
 LD (HL),0
 INC HL
 DJNZ C_ADD_CLEAR
 PUSH DE
 EX DE,HL                       ; DE = S_LEN
 LD HL,CD_NAME
 LD A,(HL)
 INC A
 LD C,A
 LD B,0
 LDIR
 LD (CV_SYMTOP),DE
 CALL C_MAINLINE                ; the line in the text (for the map)
 EX DE,HL
 POP HL
 PUSH HL
 PUSH DE
 LD DE,S_LINE
 ADD HL,DE
 POP DE
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 RET

; Define CD_NAME in the current scope with kind A: a name already defined
; in the same scope (global, or local inside a function) is an error.
; -> HL = symbol.
C_DEFINE:
 PUSH AF
 CALL C_FIND
 JR C,C_DEFINE_NEW
 LD DE,(CV_LOCALMARK)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR C,C_DEFINE_GLOBAL
 CALL C_SYMKIND                 ; found in the current scope; but a built
 CP SK_ASMLABEL                 ;  library's name added in the function is a
 JR NZ,C_DEFINE_DUP             ;  global (as the label would be,
 CALL C_SYMFLAGS                ;  in the table from the prescan)
 AND SF_LIBNAME
 JR Z,C_DEFINE_DUP
C_DEFINE_GLOBAL:                ; a global, which a local (or a #MODULE's VAR)
 LD A,(CV_MODON)                ; may hide
 LD E,A
 LD A,(CV_FUNC+1)
 OR E
 JR Z,C_DEFINE_DUP              ; at the top level: a duplicate
C_DEFINE_NEW:
 POP AF
 JP C_ADD
C_DEFINE_DUP:
 POP AF
 LD A,E_DUP
 JP C_ERROR

; Remove the locals (entries at or above CV_LOCALMARK) from every bucket.
; Runtime names (SK_RUNTIME) first used inside the function stay: they are
; moved down to the mark and linked in again, with their fixup chains.
C_DROPLOCALS:
 LD HL,CD_HASH                  ; unlink: the entries are still intact
 LD B,128
C_DROP_BUCKET:
 PUSH BC
C_DROP_AGAIN:
 LD E,(HL)
 INC HL
 LD D,(HL)
 DEC HL
 PUSH HL
 LD HL,(CV_LOCALMARK)
 EX DE,HL                       ; HL = head, DE = mark
 LD A,H
 OR L
 JR Z,C_DROP_DONE
 OR A
 SBC HL,DE
 JR C,C_DROP_DONE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)                      ; DE = next
 POP HL
 LD (HL),E
 INC HL
 LD (HL),D
 DEC HL
 JR C_DROP_AGAIN
C_DROP_DONE:
 POP HL
 INC HL
 INC HL
 POP BC
 DJNZ C_DROP_BUCKET
 LD HL,(CV_LOCALMARK)           ; keep the runtime names, packed at the mark
 LD D,H
 LD E,L
C_DROP_SCAN:
 PUSH DE
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 POP DE
 JR NC,C_DROP_KEPT
 PUSH HL
 PUSH DE
 CALL C_SYMSKIP                 ; HL = next entry
 POP DE
 EX (SP),HL                     ; HL = this one, (SP) = next
 CALL C_SYMKIND
 CP SK_RUNTIME
 JR Z,C_DROP_COPY
 CP SK_ASMLABEL                 ; a built library's name first used here
 JR NZ,C_DROP_SKIP              ; : kept too, and the #ASM
 CALL C_SYMFLAGS                ;  table's records of it follow it
 AND SF_LIBNAME
 JR Z,C_DROP_SKIP
 CALL C_DROPFIXES
C_DROP_COPY:
 PUSH HL                        ; copy it down to DE
 LD BC,S_LEN
 ADD HL,BC
 LD C,(HL)
 LD B,0
 POP HL
 LD A,C
 ADD A,S_NAME
 LD C,A
 LDIR                           ; DE = after the copy
C_DROP_SKIP:
 POP HL
 JR C_DROP_SCAN
C_DROP_KEPT:
 LD (CV_SYMTOP),DE
 LD HL,(CV_LOCALMARK)           ; link the kept runtime names in again
C_DROP_RELINK:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET NC
 PUSH HL
 LD DE,S_LEN                    ; its bucket, from its name
 ADD HL,DE
 CALL C_HASHNAME
 AND 07FH
 LD L,A
 LD H,0
 ADD HL,HL
 LD A,H
 ADD A,CD_HASH/256
 LD H,A                         ; HL = bucket head
 POP DE                         ; DE = entry
 LD A,(HL)
 LD (DE),A
 LD (HL),E
 INC HL
 INC DE
 LD A,(HL)
 LD (DE),A
 LD (HL),D
 DEC DE
 EX DE,HL
 CALL C_SYMSKIP
 JR C_DROP_RELINK

; Built-in names: TRUE, FALSE, and the register variables ^BC .. ^SP
; (slangc's: words at the runtime's _BC .. _SP; ^A is _AF + 1, ^CY is
; _CARRY). _AF is 3 bytes, F, A and 0, so the word ^A is A alone and
; writing it leaves ^CARRY (GETREG puts the 0 back). Their address is known
; only at the link (C_REGFIX).
C_BUILTINS:
 LD HL,C_REGVARS
C_BUILTINS_REG:
 LD A,(HL)
 OR A
 JR Z,C_BUILTINS_CONST
 LD DE,CD_NAME
 LD C,A
 INC C
 LD B,0
 LDIR
 LD E,(HL)                      ; offset in the register works
 INC HL
 PUSH HL
 PUSH DE
 LD A,SK_REGVAR
 CALL C_ADD
 POP DE
 LD D,0
 CALL C_SETVALUE
 POP HL
 JR C_BUILTINS_REG
C_REGVARS:
 DB 3,"^BC",0,3,"^DE",2,3,"^HL",4,3,"^IX",6,3,"^IY",8,3,"^AF",10,2,"^A",11
 DB 6,"^CARRY",13,3,"^CY",13,5,"^ZERO",15,3,"^SP",17,0
C_BUILTINS_CONST:
 LD HL,C_BUILTIN_LIST
C_BUILTINS_NEXT:
 LD A,(HL)
 OR A
 RET Z
 LD DE,CD_NAME
 LD C,A
 INC C
 LD B,0
 LDIR
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 PUSH HL
 PUSH DE
 LD A,SK_CONST
 CALL C_ADD
 POP DE
 LD BC,S_VALUE
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 JR C_BUILTINS_NEXT
C_BUILTIN_LIST:
 DB 4,"TRUE"
 DW 1
 DB 5,"FALSE"
 DW 0
 DB 0

; Symbol field helpers. HL = symbol.
C_SYMVALUE:                     ; -> DE = value. Keeps HL.
 PUSH HL
 LD DE,S_VALUE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 RET
C_SETVALUE:                     ; DE = value. Keeps HL, DE.
 PUSH HL
 PUSH BC
 LD BC,S_VALUE
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 POP BC
 POP HL
 RET
C_SYMKIND:                      ; -> A = kind. Keeps HL.
 PUSH HL
 INC HL
 INC HL
 LD A,(HL)
 POP HL
 RET
C_SYMTYPE:                      ; -> A = S_TYPE. Keeps HL, DE.
 PUSH HL
 PUSH DE
 LD DE,S_TYPE
 ADD HL,DE
 LD A,(HL)
 POP DE
 POP HL
 RET
C_SYMFLAGS:                     ; -> A = flags. Keeps HL.
 PUSH HL
 INC HL
 INC HL
 INC HL
 LD A,(HL)
 POP HL
 RET
C_SETFLAG:                      ; A = flag bits to set. Keeps HL.
 PUSH HL
 INC HL
 INC HL
 INC HL
 OR (HL)
 LD (HL),A
 POP HL
 RET

; HL = symbol -> HL = the next entry. CONSTs from the prescan are followed
; by their reader state (RB_SIZE bytes) (SK_PENDING, or SK_CONST with SF_DEFINED).
C_SYMSKIP:
 PUSH HL
 INC HL
 INC HL
 LD B,(HL)                      ; kind
 INC HL
 LD C,(HL)                      ; flags
 POP HL
 LD DE,S_LEN
 ADD HL,DE
 LD E,(HL)
 LD D,0
 ADD HL,DE
 INC HL
 LD A,B
 CP SK_PENDING
 JR Z,C_SYMSKIP_BLOCK
 CP SK_ALIAS                    ; made from a prescan CONST: has its block
 JR Z,C_SYMSKIP_BLOCK
 CP SK_CONST
 RET NZ
 BIT 7,C
 RET Z
C_SYMSKIP_BLOCK:
 LD DE,RB_SIZE
 ADD HL,DE
 RET

; HL = function, label or MACHINE symbol, DE = its address: defined, and
; what was waiting for it filled. A second definition is an error.
C_DEFINEAT:
 CALL C_SYMFLAGS
 AND SF_DEFINED
 LD A,E_DUP
 JP NZ,C_ERROR
 LD A,SF_DEFINED
 CALL C_SETFLAG
 CALL C_SETVALUE
 PUSH HL
 PUSH DE
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 POP DE
 CALL C_RESOLVE
 POP HL
 RET

; HL = a symbol C_DROPLOCALS moves to DE: the #ASM forward references to
; it (PG_ASMFIX, A_FIXREC) are made to point there. Keeps BC, DE, HL.
C_DROPFIXES:
 PUSH BC
 PUSH HL
 PUSH DE
 LD E,PG_ASMFIX
 CALL C_WIN
 POP DE
 POP HL
 PUSH HL
 PUSH IX
 LD BC,(WIN_BASE)               ; the records
 LD IX,AFIX_BASE+2              ; (each: place, symbol, ...)
C_DROPFIXES_NEXT:
 LD A,B
 OR C
 JR Z,C_DROPFIXES_END
 LD A,(IX+0)
 CP L
 JR NZ,C_DROPFIXES_SKIP
 LD A,(IX+1)
 CP H
 JR NZ,C_DROPFIXES_SKIP
 LD (IX+0),E
 LD (IX+1),D
C_DROPFIXES_SKIP:
 PUSH DE
 LD DE,AFIX_SIZE
 ADD IX,DE
 POP DE
 DEC BC
 JR C_DROPFIXES_NEXT
C_DROPFIXES_END:
 POP IX
 POP HL
 POP BC
 RET

; HL = runtime name (length byte + chars) -> HL = its SK_RUNTIME symbol,
; found or added as "!NAME" (looked up in the library the first time).
; Leaves "!NAME" in CD_NAME.
C_RTSYM:
 PUSH HL
 LD DE,CD_RTNAME
 LD C,(HL)
 INC C
 LD B,0
 LDIR
 POP HL
 LD A,(HL)
 INC A
 LD DE,CD_NAME
 LD (DE),A
 INC DE
 LD A,'!'
 LD (DE),A
 INC DE
 LD C,(HL)
 LD B,0
 INC HL
 LDIR
 XOR A
 LD (DE),A
 CALL C_FIND
 RET NC
 ; Runtime names must outlive the locals: C_RTNAMES creates the ones the
 ; code generator uses before the first function.
 LD HL,CD_RTNAME
 CALL C_SLBLOOKUP               ; -> DE = piece, BC = offset, CF if missing
 LD A,E_LIBRARY
 JP C,C_ERROR
 PUSH DE
 PUSH BC
 LD A,SK_RUNTIME
 CALL C_ADD
 POP BC
 POP DE
 CALL C_SETVALUE
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD (HL),C
 INC HL
 LD (HL),B
 POP HL
 RET

; ---------------------------------------------------------------------------
; SLANG names at #ASM labels. Their addresses are known after the code
; pass: the code chains them (S_AUX) and A_FIXUP fills the chains.

; HL = SK_ASMLABEL or SK_ALIAS symbol in an expression (the name read).
C_NAMELABEL:
 LD A,(CV_ALLOWLABEL)
 OR A
 JR NZ,C_NAMELABEL_CONST
 LD A,(CV_CONSTMODE)
 OR A
 JR NZ,C_NAMELABEL_NOTCONST
 LD (CV_CONST),A                ; LD HL,label (in code: a value)
 LD A,021H
 CALL C_EMIT
 JP C_EMITREF
C_NAMELABEL_NOTCONST:           ; an address is not a constant (as a variable)
 LD A,(CV_PASS)
 CP 1
 LD A,E_NOTCONST
 JP NZ,C_ERROR
 LD A,2
 LD (CV_UNRESOLVED),A
 LD HL,0
 JP C_SETCONST
C_NAMELABEL_CONST:              ; a CONST's value (C_PRECONST)
 LD DE,(CV_LABELSYM)
 LD A,D
 OR E
 JR Z,C_NAMELABEL_FIRST
 LD HL,0FFFFH                   ; a second label
C_NAMELABEL_FIRST:
 LD (CV_LABELSYM),HL
 LD HL,0                        ; (the label as 0)
 JP C_SETCONST

; ':' read: the address after it -> NC, DE = the address; or CF, DE = the
; #ASM label or alias named there (the token after it read).
C_ADDRAT:
 LD A,(CV_TOK)
 CP T_ID
 JR NZ,C_ADDRAT_EXPR
 CALL C_FIND
 JR C,C_ADDRAT_RT
 CALL C_SYMKIND
 CP SK_ASMLABEL
 JR Z,C_ADDRAT_LABEL
 CP SK_GVAR                     ; a CONST [list] (placed or not: as a
 JR NZ,C_ADDRAT_ALIAS           ;  label)
 CALL C_SYMFLAGS
 AND SF_DEFER+SF_RTAT
 CP SF_DEFER
 JR NZ,C_ADDRAT_EXPR
 CALL C_SYMVALUE                ; (its value is itself until placed, or
 EX DE,HL                       ;  its address: a variable at a label's
 OR A                           ;  is that label)
 SBC HL,DE
 ADD HL,DE
 EX DE,HL
 JR Z,C_ADDRAT_LABEL
 CALL C_SYMFLAGS
 RLA
 JR NC,C_ADDRAT_EXPR
 JR C_ADDRAT_LABEL
C_ADDRAT_ALIAS:
 CP SK_ALIAS
 JR NZ,C_ADDRAT_EXPR
C_ADDRAT_LABEL:
 PUSH HL
 CALL C_NEXT
 POP DE
 SCF
 RET
C_ADDRAT_EXPR:
 CALL C_CONSTEXPR
 EX DE,HL
 OR A
 RET
; not a name the program has: a runtime name? A^B is the
; library's A__B (libpack's @lib names; slangc: A.B). The whole name, at
; most L_NAME (CD_NAME holds "!" + it): longer is E_NAMELONG.
C_ADDRAT_RT:
 CALL C_RTNAMEOF
 JR C,C_ADDRAT_EXPR
 JR C_ADDRAT_LABEL
; CD_NAME (the name just read, not one of the program's) -> HL = its
; SK_RUNTIME, NC; CF when the library has no such name (an entry or a data
; label: libpack). A^B is A__B. CD_NAME is changed (C_RTSYM).
C_RTNAMEOF:
 LD HL,CD_NAME
 LD DE,CD_RTNAME+1
 LD B,(HL)
 LD C,0                         ; the length so far
 INC HL
C_ADDRAT_RT_CH:
 LD A,(HL)
 INC HL
 CP '^'
 JR NZ,C_ADDRAT_RT_PUT
 LD A,'_'
 CALL C_ADDRAT_RT_ONE
 LD A,'_'                       ; (^ is two: __)
C_ADDRAT_RT_PUT:
 CALL C_ADDRAT_RT_ONE
 DJNZ C_ADDRAT_RT_CH
 LD A,C
 LD (CD_RTNAME),A
 LD HL,CD_RTNAME
 CALL C_SLBLOOKUP               ; (CF: not in the library: as before)
 RET C
 LD HL,CD_RTNAME
 CALL C_RTSYM                   ; HL = its SK_RUNTIME
 OR A
 RET
C_ADDRAT_RT_ONE:                ; A to the name, C counted: L_NAME at most
 LD (DE),A
 INC DE
 INC C
 LD A,C
 CP L_NAME+1
 RET C
 LD A,E_NAMELONG                ; (it returns in the prescan: CONST x =
 CALL C_ERROR                   ;  name: then out
 POP AF                         ;  of C_RTNAMEOF, not in the library, the
 SCF                            ;  rest of the name not copied)
 RET

; HL = MACHINE function, ':' read: at its address, or at a #ASM label (its
; symbol kept in the value until A_FIXUP defines the function).
C_MACHINEAT:
 PUSH HL
 CALL C_ADDRAT
 POP HL
 PUSH AF
 CALL C_SYMKIND                 ; a function's name (not a CONST's, a
 CP SK_FUNC                     ; variable's ...), declared once only (at an
 LD A,E_DUP                     ; address or a label)
 JP NZ,C_ERROR
 CALL C_SYMFLAGS
 AND SF_DEFINED+SF_FUNCLABEL
 LD A,E_DUP
 JP NZ,C_ERROR
 POP AF
 JP NC,C_DEFINEAT
 PUSH HL                        ; label +/- n, or a runtime name: at an
 PUSH DE                        ;  alias of it the program cannot name
 CALL C_PLUSTERM                ;  (FOP_ALIASAT; A_FIXUP)
 POP DE
 EX (SP),HL                     ; HL = function, (SP) = n
 EX DE,HL
 CALL C_SYMKIND
 EX DE,HL
 EX (SP),HL                     ; HL = n, (SP) = function
 CP SK_RUNTIME
 JR Z,C_MACHINEAT_ALIAS
 LD A,H
 OR L
 JR Z,C_MACHINEAT_SET
C_MACHINEAT_ALIAS:
 CALL C_FLOATOP                 ; -> DE = the alias
 DB FOP_ALIASAT
C_MACHINEAT_SET:
 POP HL
 CALL C_SETVALUE
 LD A,SF_FUNCLABEL
 JP C_SETFLAG

; HL = variable, A = 1 at the address CV_DADDR, 2 at the #ASM label CV_DADDR
; (a global: a function's names are gone before A_FIXUP; not a[i][j]: its
; row stride is where the chain goes).
C_DECLAT:
 LD DE,(CV_DADDR)
 CALL C_SETVALUE
 DEC A
 RET Z
 LD A,(CV_DSCOPE)
 OR A
 LD A,E_LABELLOCAL
 JP NZ,C_ERROR
 PUSH HL
 EX DE,HL
 CALL C_SYMKIND
 POP HL
 CP SK_RUNTIME                  ; at a runtime name: its chain (a[i][j] too)
 LD A,SF_DEFER+SF_RTAT
 JP Z,C_SETFLAG
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD A,(HL)
 INC HL
 OR (HL)
 POP HL
 LD A,E_UNSUPPORTED
 JP NZ,C_ERROR
 LD A,SF_DEFER
 JP C_SETFLAG

; A = opcode, HL = global variable: the opcode and its address (chained
; when it is at a #ASM label). Keeps BC, DE, HL.
C_EMITADDR:
 CALL C_EMIT
 PUSH BC
 PUSH DE
 CALL C_SYMFLAGS
 AND SF_DEFER
 JR NZ,C_EMITADDR_LATER
 PUSH HL
 CALL C_SYMVALUE
 EX DE,HL
 CALL C_EMITW
 POP HL
 JR C_EMITADDR_END
C_EMITADDR_LATER:
 PUSH HL
 CALL C_CHAINOF
 CALL C_EMITREF
 POP HL
C_EMITADDR_END:
 POP DE
 POP BC
 RET

; HL = SF_DEFER variable -> HL = whose chain its uses go on: its own, or (at
; a runtime name, SF_RTAT) the runtime name's. Keeps BC, DE.
C_CHAINOF:
 CALL C_SYMKIND
 CP SK_GVAR
 RET NZ
 CALL C_SYMFLAGS
 AND SF_RTAT
 RET Z
 PUSH DE
 CALL C_SYMVALUE
 EX DE,HL
 POP DE
 RET

; HL = global variable or array: its address as the value.
C_VARADDR:
 CALL C_SYMFLAGS
 AND SF_DEFER
 JR NZ,C_VARADDR_LATER
 CALL C_SYMVALUE
 EX DE,HL
 JP C_SETCONST
C_VARADDR_LATER:
 LD A,(CV_CONSTMODE)            ; not in a CONST or #IF (its chain would
 OR A                           ;  be in no code)
 JR Z,C_VARADDR_CODE
 LD A,(CV_PASS)
 CP 1
 LD A,E_NOTCONST
 JP NZ,C_ERROR
 LD A,2                         ; prescan: never resolvable
 LD (CV_UNRESOLVED),A
 LD HL,0
 JP C_SETCONST
C_VARADDR_CODE:
 XOR A                          ; a value in HL, not a constant
 LD (CV_CONST),A
 LD A,021H                      ; LD HL,nn
 JR C_EMITADDR

; '<' current, in CODE(...) or an initial-value list (HL = bytes still to
; come): <name> is the address of a function, a #ASM label (or its alias)
; or a SLANG label, as a word. -> HL - 2.
C_DECLLABEL:
 PUSH HL
 CALL C_NEXT
 CALL C_FIND
 JR C,C_DECLLABEL_SLANG
 CALL C_SYMKIND
 CP SK_ASMLABEL
 JR Z,C_DECLLABEL_REF
 CP SK_ALIAS
 JR Z,C_DECLLABEL_REF
 CP SK_FUNC
 JR NZ,C_DECLLABEL_SLANG
 LD A,SF_USED
 CALL C_SETFLAG
 JR C_DECLLABEL_REF
C_DECLLABEL_SLANG:
 CALL C_LABELSYM
C_DECLLABEL_REF:
 CALL C_EMITREF
 CALL C_NEXT
 LD A,(CV_TOK)
 CP '>'
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 CALL C_NEXT
 POP HL
 DEC HL
 DEC HL
 RET

; (v) = value takes back the load of v (CV_LVSYM) at CV_LVPC..CV_PC. A load
; whose operand is chained (v at a #ASM label, ^r) leaves the chain first.
C_UNLOAD:
 LD HL,(CV_LVSYM)
 CALL C_SYMKIND
 CP SK_REGVAR
 JR Z,C_UNLOAD_CHAIN
 CALL C_SYMFLAGS
 AND SF_DEFER
 JR Z,C_UNLOAD_PC
C_UNLOAD_CHAIN:
 CALL C_CHAINOF                 ; (at a runtime name: its chain)
 LD DE,S_AUX
 ADD HL,DE                      ; HL = the chain head's place
 LD E,(HL)
 INC HL
 LD D,(HL)
 DEC HL
 PUSH HL
 LD HL,(CV_LVPC)                ; the operand after the opcode
 INC HL
 OR A
 SBC HL,DE
 POP HL
 JR NZ,C_UNLOAD_PC
 PUSH HL
 EX DE,HL
 CALL C_PEEKW                   ; DE = the link it held
 POP HL
 LD (HL),E
 INC HL
 LD (HL),D
C_UNLOAD_PC:
 LD HL,(CV_LVPC)
 LD (CV_PC),HL
 RET
