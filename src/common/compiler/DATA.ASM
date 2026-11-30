; Compiler - initial values in the code (resident: room in the
; front end). C_DECL_DATA comes from C_VARDECL (STMT.ASM): a global or an
; array with = value / = {list}; C_CONSTLIST from C_CONSTDECL: CONST NAME =
; [list]. C_DECL_VALUES reads the value or the list, C_DECL_ITEM one item.

C_DECL_DATA:
 LD A,(CV_DFLAGS)               ; a pointer's value is a word
 AND SF_PTR
 JR Z,C_DECL_DATA_1
 LD A,2
 LD (CV_DELEM),A
 XOR A
 LD (CV_DFLOAT),A
C_DECL_DATA_1:
 PUSH HL
 CALL C_STARTCODE
 LD HL,0                        ; in a function: JP over the data
 LD A,(CV_FUNC+1)
 OR A
 JR Z,C_DECL_DATA_HERE
 LD A,0C3H
 CALL C_JUMPCHAIN
C_DECL_DATA_HERE:
 EX (SP),HL                     ; (SP) = chain, HL = symbol
 LD DE,(CV_PC)
 CALL C_SETVALUE
 PUSH HL
 CALL C_NEXT                    ; past '='
 CALL C_DECL_VALUES
 POP HL                         ; symbol
 POP HL                         ; JP chain
 LD DE,(CV_PC)
 CALL C_RESOLVE
 JP C_DECL_AFTER

; CONST NAME = [list] at the top level (slangc's CONST of a CODE
; list): the bytes here (no jump: the top level does not run), NAME a word
; array at them. (SP) = NAME: the prescan made it SK_GVAR, SF_DEFER (value:
; itself), so the uses before here chain at S_AUX, as for a VAR at a #ASM
; label; now its address and SF_DEFINED, the chain filled. SF_DEFER stays: a
; chained name, as a function, for #MODULE (#END fills the main program's
; chain kept aside when it is defined in the module; the link fills a
; module's when it is defined after) and #ASM (its fixups wait for
; SF_DEFINED; a defined one is its own value: A_NAMEVAL, A_FIXUP). The
; list's open current.
C_CONSTLIST:
 LD A,(CV_CONSTASM)             ; CONST ASM x = [..]: not a value (slangc)
 OR A
 LD A,E_CONSTASM
 JP NZ,C_ERROR
 POP HL
 CALL C_SYMKIND
 CP SK_GVAR
 JR NZ,C_CONSTLIST_DUP
 CALL C_SYMFLAGS
 AND SF_DEFER+SF_DEFINED
 CP SF_DEFER
 JR Z,C_CONSTLIST_NEW
C_CONSTLIST_DUP:                ; another name's, or this list's again
 LD A,E_DUP
 JP C_ERROR
C_CONSTLIST_NEW:
 PUSH HL
 CALL C_STARTCODE
 POP HL
 PUSH HL
 LD DE,S_FLAGS
 ADD HL,DE
 SET 7,(HL)                     ; SF_DEFINED: it is here now
 INC HL
 LD DE,(CV_PC)
 LD (HL),E                      ; S_VALUE
 INC HL
 LD (HL),D
 INC HL
 LD C,(HL)                      ; S_AUX: the chain, then 0 (one index)
 LD (HL),0
 INC HL
 LD B,(HL)
 LD (HL),0
 LD H,B
 LD L,C
 CALL C_RESOLVE
 LD A,SF_ARRAY                  ; read as a[] = {list}
 LD (CV_DFLAGS),A
 LD HL,0
 LD (CV_DIM1),HL
 LD (CV_DIM2),HL
 XOR A
 LD (CV_DFLOAT),A
 CALL C_DECL_VALUES
 POP HL
 JP C_CONSTDECL_AFTER

; = value or = {list} ([ ] and BEGIN END too, as slangc), the value or the
; open current: its bytes, then 0s to the declared size (CV_DSIZE). An
; a[] takes as many bytes as written.
C_DECL_VALUES:
 LD HL,(CV_DSIZE)               ; bytes still to come
 CALL C_ISOPEN
 JR Z,C_DECL_LIST
 CALL C_DECL_ITEM               ; one value
 JR C_DECL_PADCHK
C_DECL_LIST:
 LD A,(CV_TOK)                  ; the close that matches: } ] END
 LD B,'}'
 CP '{'
 JR Z,C_DECL_LIST_OPEN
 LD B,']'
 CP '['
 JR Z,C_DECL_LIST_OPEN
 LD B,T_END
C_DECL_LIST_OPEN:
 PUSH BC
 PUSH HL
 CALL C_NEXT
 POP HL
C_DECL_LIST_ITEM:                ; as a CODE list: a byte unless WORD, / %,
 LD A,(CV_DFLOAT)               ; (FLOAT: each an f24, integers unsigned
 OR A                           ; as slangc)
 JR Z,C_DECL_LIST_INT
 LD A,2
 LD (CV_DFLOAT),A
 JR C_DECL_LIST_GO
C_DECL_LIST_INT:
 LD A,1
 LD (CV_DELEM),A
 LD A,(CV_TOK)
 CP T_BYTE
 JR Z,C_DECL_LIST_TYPE
 CP T_WORD
 JR Z,C_DECL_LIST_WORD
 CP '%'
 JR NZ,C_DECL_LIST_GO
C_DECL_LIST_WORD:
 LD A,2
 LD (CV_DELEM),A
C_DECL_LIST_TYPE:
 PUSH HL
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ','
 CALL Z,C_NEXT
 POP HL
C_DECL_LIST_GO:
 CALL C_DECL_ITEM
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_DECL_LIST_END
 PUSH HL
 CALL C_NEXT
 POP HL
 JR C_DECL_LIST_ITEM
C_DECL_LIST_END:
 POP BC
 PUSH HL
 LD A,(CV_TOK)
 CP B
 LD A,E_EXPECT_CLOSE
 JP NZ,C_ERROR
 CALL C_NEXT
 POP HL
C_DECL_PADCHK:                  ; a[] = ...: as many bytes as written (as
 PUSH HL                        ;  slangc: nothing more, nothing too many)
 CALL C_DECL_UNSIZED
 POP HL
 RET Z
C_DECL_PAD:                     ; the rest is 0
 LD A,H
 OR A
 JP M,C_DECL_TOOMANY
 OR L
 RET Z
 XOR A
 CALL C_DECL_EMIT
 DEC HL
 JR C_DECL_PAD
C_DECL_TOOMANY:
 LD A,E_INITSIZE
 JP C_ERROR

; -> Z: an ARRAY a[] (no size, one index). A, HL changed.
C_DECL_UNSIZED:
 LD A,(CV_DFLAGS)
 CPL
 AND SF_ARRAY
 RET NZ
 LD HL,(CV_DIM1)
 LD A,H
 OR L
 LD HL,(CV_DIM2)
 OR H
 OR L
 RET

; One item: "string" (its bytes) or a constant (CV_DELEM bytes). HL =
; bytes still to come -> HL less what was emitted.
C_DECL_ITEM:
 LD A,(CV_TOK)
 CP '<'                         ; <name>: its address (a word)
 JP Z,C_DECLLABEL
 CP T_STR
 JR NZ,C_DECL_ITEM_VALUE
 PUSH HL
 LD HL,CD_STR
 LD B,(HL)
 INC B
 JR C_DECL_STR_TEST
C_DECL_STR_NEXT:
 INC HL
 LD A,(HL)
 EX (SP),HL
 CALL C_DECL_EMIT
 DEC HL
 EX (SP),HL
C_DECL_STR_TEST:
 DJNZ C_DECL_STR_NEXT
 CALL C_NEXT
 POP HL
 RET
C_DECL_ITEM_VALUE:
 LD A,(CV_DFLOAT)
 OR A
 JR NZ,C_DECL_ITEM_F
 LD A,(CV_DELEM)                ; a word: name +/- n too
 CP 2
 JR NZ,C_DECL_ITEM_BYTE
 PUSH HL
 CALL C_WORDITEM
 POP HL
 DEC HL
 DEC HL
 RET
C_DECL_ITEM_BYTE:
 PUSH HL
 CALL C_CONSTEXPR
 EX DE,HL
 POP HL
 LD A,E
 CALL C_DECL_EMIT
 DEC HL
 LD A,(CV_DELEM)
 DEC A
 RET Z
 LD A,D
 CALL C_DECL_EMIT
 DEC HL
 RET
C_DECL_ITEM_F:                  ; a FLOAT: 3 bytes
 PUSH HL
 CALL C_CONSTANY
 LD A,(CV_DFLOAT)
 CALL C_FLOATOP
 DB FOP_DATA
 POP HL
 DEC HL
 DEC HL
 DEC HL
 RET
; A = data byte.
C_DECL_EMIT EQU C_EMIT

; A word item of a CONST list or of CODE(...) (as slangc): a
; constant, or a name with at most + or - and one number or CONST after it,
; up to the item's end (, ) ] } END): a variable or array of the program
; (not a function's local), a CONST [list], a function, a #ASM label or
; alias, or a name the program has not, of the runtime library (A^B is
; A__B). Its word: FOP_WORD.
C_WORDITEM:
 LD A,(CV_TOK)
 CP T_ID
 JR NZ,C_WORDITEM_CONST
 CALL C_FIND
 JR C,C_WORDITEM_RT
 CALL C_SYMKIND
 CP SK_GVAR
 JR Z,C_WORDITEM_NAME
 CP SK_FUNC
 JR Z,C_WORDITEM_NAME
 CP SK_ASMLABEL
 JR Z,C_WORDITEM_NAME
 CP SK_ALIAS
 JR Z,C_WORDITEM_NAME
C_WORDITEM_CONST:
 CALL C_CONSTEXPR
 JP C_EMITW
C_WORDITEM_RT:
 CALL C_RTNAMEOF
 JR C,C_WORDITEM_CONST          ; (Undefined name)
C_WORDITEM_NAME:
 PUSH HL
 CALL C_NEXT
 CALL C_PLUSTERM                ; HL = n
 LD A,(CV_TOK)
 CP ','
 JR Z,C_WORDITEM_DO
 CP ')'
 JR Z,C_WORDITEM_DO
 PUSH HL
 CALL C_ISCLOSE
 POP HL
 JR NZ,C_PLUSTERM_BAD
C_WORDITEM_DO:
 POP DE                         ; the name
 CALL C_FLOATOP
 DB FOP_WORD
 RET

; After a label's name: [+ | - a number or CONST] -> HL = that (0: none),
; read. Anything else after + or - is E_LABELEXPR (the code pass).
C_PLUSTERM:
 LD HL,0
 LD A,(CV_TOK)
 CP '+'
 JR Z,C_PLUSTERM_ADD
 CP '-'
 RET NZ
C_PLUSTERM_ADD:
 PUSH AF
 CALL C_NEXT
 LD A,(CV_TOK)
 LD DE,(CV_TOKVAL)
 CP T_NUM
 JR Z,C_PLUSTERM_TERM
 CP T_ID
 JR NZ,C_PLUSTERM_BAD
 CALL C_FIND
 JR C,C_PLUSTERM_BAD
 CALL C_SYMKIND
 CP SK_CONST
 JR NZ,C_PLUSTERM_BAD
 CALL C_SYMTYPE                 ; (not a FLOAT one)
 RRA
 JR C,C_PLUSTERM_BAD
 CALL C_SYMVALUE
C_PLUSTERM_TERM:
 POP AF
 LD HL,0
 CP '+'
 JR NZ,C_PLUSTERM_SUB
 ADD HL,DE
 JR C_PLUSTERM_NEXT
C_PLUSTERM_SUB:
 SBC HL,DE                      ; (CF 0: CP '+' with A = '-' > '+')
C_PLUSTERM_NEXT:
 PUSH HL
 CALL C_NEXT
 POP HL
 RET
C_PLUSTERM_BAD:                 ; (C_ERROR resets the stack)
 LD A,E_LABELEXPR
 JP C_ERROR
