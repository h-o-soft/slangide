; Compiler - declarations, functions and statements (the code pass).
;
; Function frames follow the cross compiler: the caller writes the
; arguments at its IY+70H.., the callee does PUSH IY / LD BC,n / ADD IY,BC,
; so parameter k is at IY+70H-n+2k and the locals follow it. n (CV_FRAME)
; comes from the prescan. With a frame, CALL __IYCHK follows ADD IY,BC
; (docs/memory-map.md).

; ---------------------------------------------------------------------------
C_PROGRAM:
 LD HL,(CV_SYMTOP)
 LD (CV_LOCALMARK),HL
 LD HL,C_TOP_RECOVER
 LD (C_ERRPC),HL
 LD (CV_ERRSP),SP
 CALL C_RTNAMES                 ; these use CD_NAME: before the first token
 CALL C_SPECIALS
 LD E,PG_LINES                  ; no line has code yet
 CALL C_WIN
 LD HL,0E000H
 LD DE,0E001H
 LD BC,01FFFH
 LD (HL),0
 LDIR
 LD HL,0                        ; #IF depth, #MODULE: the prescan's are done
 LD (CV_IFDEPTH),HL
 CALL C_REWIND
C_TOP:
 LD (CV_ERRSP),SP
 LD HL,0
 LD (CV_ESP),HL
 CALL C_FLOATOP                 ; in a #MODULE: its VARs first
 DB FOP_MODTOP
 LD A,(CV_TOK)
 OR A
 RET Z
 CP ';'
 JR Z,C_TOP_SKIP
 CP T_MODULE
 JP Z,C_TOP_MODULE
 CP T_MODEND
 JP Z,C_TOP_MODEND
 CP T_VAR
 JR Z,C_TOP_VAR
 CP T_ARRAY
 JR Z,C_TOP_VAR
 CP T_BYTE
 JR Z,C_TOP_VAR
 CP T_WORD
 JR Z,C_TOP_VAR
 CP T_FLOAT
 JR Z,C_TOP_VAR
 CP T_CONST
 JR Z,C_TOP_CONST
 CP T_ORG
 JR Z,C_TOP_ORG
 CP T_OFFSET
 JR Z,C_TOP_OFFSET
 CP T_MACHINE
 JP Z,C_MACHINEDECL
 CP T_ASM
 JR Z,C_TOP_ASM
 CP T_WORK
 JR Z,C_TOP_WORK
 CP T_ID
 JP Z,C_FUNCDEF
 LD A,E_SYNTAX
 JP C_ERROR
C_TOP_SKIP:
 CALL C_NEXT
 JR C_TOP
C_TOP_VAR:
 XOR A
 CALL C_VARDECL
 JR C_TOP
C_TOP_CONST:
 CALL C_CONSTDECL
 JR C_TOP
C_TOP_ORG:
 CALL C_NEXT
 CALL C_ADDRDECL
 LD (CV_ORG),HL
 LD (CV_PC),HL
 JR C_TOP
C_TOP_ASM:                      ; #ASM between declarations: after JP SLANGINIT
 CALL C_STARTCODE
 CALL C_ASMBLOCK
 JR C_TOP_SKIP
C_TOP_OFFSET:                   ; OFFSET e: read, not used (as slangc)
 CALL C_NEXT
 CALL C_CONSTEXPR
 CALL C_SEMI
 JP C_TOP
C_TOP_WORK:
 CALL C_NEXT
 CALL C_ADDRDECL
 LD A,(CV_VARSEEN)
 OR A
 LD A,E_LATE
 JP NZ,C_ERROR
 LD (CV_WORK),HL
 JP C_TOP
C_TOP_MODULE:                   ; #MODULE addr PAGE n [RESIDENT]: the
 CALL C_FLOATOP                 ; header on the #MODULE line; MODULE.ASM
 DB FOP_MODHEAD
 CALL C_STARTCODE               ; the main program's JP SLANGINIT first
 CALL C_NEXT
 CALL C_CONSTEXPR
 CALL C_FLOATOP
 DB FOP_MODPAGE                 ; CF: no PAGE (reported)
 JR C,C_TOP_MODSTART
 CALL C_NEXT
 CALL C_CONSTEXPR
C_TOP_MODSTART:
 CALL C_FLOATOP
 DB FOP_MODSTART                ; CF: RESIDENT, to pass
 JP NC,C_TOP
 JP C_TOP_SKIP
C_TOP_MODEND:
 CALL C_FLOATOP
 DB FOP_MODEND
 JP C_TOP_SKIP
; after an error at the top level or in a function header
C_TOP_RECOVER:
 LD A,(CV_FUNC+1)
 OR A
 CALL NZ,C_ENDSCOPE
 CALL C_ISCLOSE                 ; a stray END ] } at the top level
 CALL Z,C_NEXT
 JP C_TOP

; ORG / WORK value: a constant in 8000H-FCFFH, before any code or variable.
C_ADDRDECL:
 CALL C_CONSTEXPR
 PUSH HL
 CALL C_SEMI
 POP HL
 LD A,(CV_CODESEEN)
 OR A
 LD A,E_LATE
 JP NZ,C_ERROR
 LD A,H
 CP 080H
 JR C,C_ADDRDECL_BAD
 CP RT_BASE/256
 RET C
C_ADDRDECL_BAD:
 LD A,E_ORG
 JP C_ERROR

; The code of the current line starts at CV_PC, unless an earlier statement
; of the line came first (PG_LINES: a word per line, lines 1..4095).
C_LINEMARK:
 LD A,(CV_SRC)                  ; lines of included files are not the text's
 OR A
 RET NZ
 LD HL,(CV_LINENO)
 LD A,H
 CP 010H
 RET NC
 ADD HL,HL
 LD E,PG_LINES
 CALL C_WIN
 LD A,H
 OR 0E0H
 LD H,A
 LD A,(HL)
 INC HL
 OR (HL)
 RET NZ
 LD DE,(CV_PC)
 LD (HL),D
 DEC HL
 LD (HL),E
 RET

; Optional ';'.
C_SEMI:
 LD A,(CV_TOK)
 CP ';'
 RET NZ
 JP C_NEXT

; The output starts with JP SLANGINIT at ORG.
C_STARTCODE:
 LD A,(CV_CODESEEN)
 OR A
 RET NZ
 INC A
 LD (CV_CODESEEN),A
 LD HL,(CV_ORG)
 LD (CV_PC),HL
 LD HL,C_RT_INIT
 LD A,0C3H
 CALL C_EMIT
 JP C_RTREF

; Runtime names the code generator uses, created before any local scope.
C_RTNAMES:
 LD HL,C_RTLIST
C_RTNAMES_NEXT:
 LD A,(HL)
 OR A
 RET Z
 PUSH HL
 CALL C_RTSYM
 POP HL
 LD A,(HL)
 INC A
 ADD A,L
 LD L,A
 JR NC,C_RTNAMES_NEXT
 INC H
 JR C_RTNAMES_NEXT
C_RTLIST:
C_RT_INIT:  DB 9,"SLANGINIT"
C_RT_IYCHK: DB 7,"__IYCHK"
C_RT_P10:   DB 3,"P10"
C_RT_MPRNT: DB 5,"MPRNT"
C_RT_CR:    DB 6,"PCRONE"
 DB 7,"MULHLDE"
 DB 7,"DIVHLDE"
 DB 7,"MODHLDE"
 DB 10,"LSHIFTHLDE"
 DB 10,"RSHIFTHLDE"
 DB 0

; CONST __IYSIZE / __STACKTOP: plain CONSTs read here.
C_SPECIALS:
 LD HL,C_NAME_IYSIZE
 CALL C_LOOKCONST
 JR C,C_SPECIALS_1
 LD (CV_IYSIZE),DE
C_SPECIALS_1:
 LD HL,C_NAME_STACKTOP
 CALL C_LOOKCONST
 JR C,C_SPECIALS_2
 LD (CV_STACKTOP),DE
C_SPECIALS_2:                   ; B: a 2MB Next's pages 56-185 for the run
 LD HL,C_NAME_RAM2MB
 CALL C_LOOKCONST
 RET C
 LD A,D
 OR E
 RET Z
 CALL K_IDEBLOCK
 LD DE,IDE_WIDE
 ADD HL,DE
 LD (HL),1
 RET
C_NAME_IYSIZE:   DB 8,"__IYSIZE"
C_NAME_STACKTOP: DB 10,"__STACKTOP"
C_NAME_RAM2MB:   DB 8,"__RAM2MB"

; HL = name: a CONST of that name -> DE = value, NC; CF when there is none.
C_LOOKCONST:
 LD DE,CD_NAME
 LD C,(HL)
 INC C
 LD B,0
 LDIR
 XOR A
 LD (DE),A
 CALL C_FIND
 RET C
 CALL C_SYMKIND
 CP SK_CONST
 SCF
 RET NZ
 CALL C_SYMVALUE
 OR A
 RET

; ---------------------------------------------------------------------------
; VAR and ARRAY declarations. A = 0 at the top level, 1 static (function
; header), 2 local (function body). The type is given per name.
;   VAR [type] v [[]] [[][n]] [:addr] [= value]      (v[] is a pointer)
;   ARRAY [type] a[n] [[m]] [:addr] [= {list}]       (n+1 by m+1 elements)
; A sized local ARRAY gets static room (slangc puts it in the IY frame:
; the same unless the function calls itself). A variable or array with
; initial values lives in the code (the runtime clears WORK at start), as
; in the original manual; in a function the code jumps over it. One with a
; ':' address cannot have initial values. A {list}
; is a CODE list, as slangc reads it: each item is a byte unless written
; WORD, x (or %, x), whatever the element type.
CV_DECL         EQU CV+120H         ; 1: ARRAY
CV_DSCOPE       EQU CV+121H
CV_DFLAGS       EQU CV+122H         ; SF_* of the name
CV_DIM1         EQU CV+123H         ; elements (word), 0: a[]
CV_DIM2         EQU CV+125H         ; elements of the second index (word), 0: none
CV_DADDR        EQU CV+127H         ; ':' address (word)
CV_DHAVEADDR    EQU CV+129H         ; (cleared as a word with CV_DSIZE's low byte)
CV_DSIZE        EQU CV+12AH         ; bytes (word)
CV_DELEM        EQU CV+12CH         ; element size (1 or 2)

C_VARDECL:
 LD (CV_DSCOPE),A
 LD A,(CV_TOK)
 SUB T_ARRAY
 JR Z,C_DECL_KIND
 LD A,1
C_DECL_KIND:
 XOR 1
 LD (CV_DECL),A                 ; 1 for ARRAY
 LD A,(CV_TOK)
 CP T_VAR
 JR Z,C_VARDECL_NEXT
 CP T_ARRAY
 JR NZ,C_VARDECL_NAME
C_VARDECL_NEXT:
 CALL C_NEXT
C_VARDECL_NAME:
 LD C,0                         ; flags
 XOR A
 LD (CV_DFLOAT),A
 LD A,(CV_TOK)
 CP T_FLOAT
 JR NZ,C_VARDECL_NOTF
 LD A,1
 LD (CV_DFLOAT),A
 JR C_VARDECL_TYPE
C_VARDECL_NOTF:
 CP T_WORD
 JR Z,C_VARDECL_TYPE
 CP T_BYTE
 JR NZ,C_VARDECL_ID
 LD C,SF_BYTE
C_VARDECL_TYPE:
 PUSH BC
 CALL C_NEXT
 POP BC
C_VARDECL_ID:
 LD A,C
 LD (CV_DFLAGS),A
 LD A,(CV_TOK)
 CP T_ID
 LD A,E_EXPECT_NAME
 JP NZ,C_ERROR
 LD A,SK_GVAR                   ; kind and value come below
 CALL C_DEFINE
 PUSH HL
 CALL C_NEXT
 ; [n] [m]
 LD HL,0
 LD (CV_DIM1),HL
 LD (CV_DIM2),HL
 LD (CV_DHAVEADDR),HL
 LD A,(CV_DECL)
 LD L,A                         ; ARRAY without brackets: one element
 LD (CV_DIM1),HL
 LD A,(CV_TOK)
 CP T_ABRACK
 JR NZ,C_DECL_NODIMS
 LD HL,0
 LD (CV_DIM1),HL
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ']'
 JR Z,C_DECL_DIM1
 CALL C_DIMEXPR
 LD (CV_DIM1),HL
C_DECL_DIM1:
 CALL C_EXPECT_RBRACK
 LD A,(CV_TOK)
 CP T_ABRACK
 JR NZ,C_DECL_DIMS
 CALL C_NEXT
 CALL C_DIMEXPR
 LD (CV_DIM2),HL
 CALL C_EXPECT_RBRACK
C_DECL_DIMS:
 LD A,(CV_DFLAGS)               ; an array or a pointer: element type
 RRA
 LD A,SF_EBYTE
 JR C,C_DECL_EBYTE
 XOR A
C_DECL_EBYTE:
 LD B,A
 LD A,(CV_DECL)
 OR A
 LD A,SF_ARRAY
 JR NZ,C_DECL_ARR
 LD HL,(CV_DIM1)                ; VAR v[n]: only v[] (a pointer)
 LD A,H
 OR L
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 LD A,SF_PTR
C_DECL_ARR:
 OR B
 LD (CV_DFLAGS),A
C_DECL_NODIMS:
 ; element size, size in bytes
 LD A,(CV_DFLAGS)
 AND SF_BYTE+SF_EBYTE
 LD A,1
 JR NZ,C_DECL_ELEM
 INC A
 LD HL,CV_DFLOAT                ; FLOAT: 3
 ADD A,(HL)
C_DECL_ELEM:
 LD (CV_DELEM),A
 LD L,A
 LD H,0
 LD A,(CV_DFLAGS)
 AND SF_ARRAY
 JR Z,C_DECL_SIZED              ; a variable or a pointer: 1 or 2 bytes
 LD DE,(CV_DIM1)
 CALL C_MULCHK
 JR C,C_DECL_TOOBIG
 LD A,H                         ; a[] alone: 2 bytes, as slangc
 OR L
 JR NZ,C_DECL_DIM2
 LD L,2
C_DECL_DIM2:
 LD DE,(CV_DIM2)
 LD A,D
 OR E
 JR Z,C_DECL_SIZED
 CALL C_MULCHK
 JR NC,C_DECL_SIZED
C_DECL_TOOBIG:
 LD A,E_TOOBIG
 JP C_ERROR
C_DECL_SIZED:
 LD A,(CV_DFLAGS)
 AND SF_PTR
 JR Z,C_DECL_SIZE
 LD HL,2
C_DECL_SIZE:
 LD (CV_DSIZE),HL
 ; :address
 LD A,(CV_TOK)
 CP ':'
 JR NZ,C_DECL_NOADDR
 CALL C_NEXT
 CALL C_ADDRAT                  ; an address or a #ASM label (CF)
 LD (CV_DADDR),DE
 LD A,1
 ADC A,0
 LD (CV_DHAVEADDR),A
C_DECL_NOADDR:
 POP HL                         ; the symbol: flags, row stride, dimensions
 LD A,(CV_DFLAGS)
 CALL C_SETFLAG
 LD A,(CV_DFLOAT)               ; FLOAT: a value, or the elements
 OR A
 JR Z,C_DECL_NOTF
 LD A,(CV_DFLAGS)
 AND SF_ARRAY+SF_PTR
 LD A,ST_FLOAT
 JR Z,C_DECL_FTYPE
 LD A,ST_FELEM
C_DECL_FTYPE:
 PUSH HL
 LD DE,S_TYPE
 ADD HL,DE
 LD (HL),A
 POP HL
C_DECL_NOTF:
 PUSH HL
 LD DE,(CV_DIM2)                ; a[i][j]: i steps by (m+1) elements
 LD A,(CV_DELEM)
 LD L,A
 LD H,0
 CALL C_MUL16
 EX DE,HL
 POP HL
 PUSH HL
 LD BC,S_AUX
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,(CV_DIM2+1)
 LD B,A
 LD A,(CV_DIM2)
 OR B
 LD A,1
 JR Z,C_DECL_RANK
 INC A
C_DECL_RANK:
 LD (HL),A                      ; S_COUNT
 POP HL
 ; where it lives
 LD A,(CV_DHAVEADDR)
 OR A
 JR Z,C_DECL_PLACE
 CALL C_DECLAT
 LD A,(CV_TOK)
 CP '='                         ; the runtime clears WORK at start and the
 LD A,E_ADDRINIT                ; code is not there yet: no initial value
 JP Z,C_ERROR                   ; at a fixed address (slangc sets it at start)
 JP C_DECL_AFTER
C_DECL_PLACE:
 LD A,(CV_TOK)
 CP '='
 JP Z,C_DECL_INIT
 LD A,(CV_DSCOPE)
 CP 2
 JR NZ,C_DECL_WORK
 LD A,(CV_DFLAGS)
 AND SF_ARRAY
 JR NZ,C_DECL_WORK              ; a sized local array: static room
 PUSH HL                        ; a local variable or pointer: IY frame
 INC HL
 INC HL
 LD (HL),SK_LVAR
 POP HL
 CALL C_NEWLOCALD
 CALL C_SETVALUE
 JR C_DECL_AFTER
C_DECL_WORK:                    ; room in WORK
 LD DE,(CV_WORK)
 LD BC,(CV_WOFF)
 EX DE,HL
 ADD HL,BC
 EX DE,HL
 CALL C_SETVALUE
 PUSH HL
 LD HL,(CV_DSIZE)
 ADD HL,BC
 JP C,C_DECL_TOOBIG             ; WORK would pass 64K
 LD (CV_WOFF),HL
 POP HL
 LD A,1
 LD (CV_VARSEEN),A              ; a variable fixes WORK
C_DECL_AFTER:
 LD A,(CV_TOK)
 CP ','
 JP Z,C_VARDECL_NEXT
 JP C_SEMI

; = value / = {list}. A local scalar or pointer is set when the code gets
; here (as slangc); anything else is data in the code.
C_DECL_INIT:
 LD A,(CV_DSCOPE)
 CP 2
 JR NZ,C_DECL_DATA
 LD A,(CV_DFLAGS)
 AND SF_ARRAY
 JR NZ,C_DECL_DATA
 PUSH HL                        ; v = e as a statement
 INC HL
 INC HL
 LD (HL),SK_LVAR
 POP HL
 CALL C_NEWLOCALD
 CALL C_SETVALUE
 PUSH HL
 CALL C_NEXT
 CALL C_EXPR
 POP HL
 CALL C_SETVAR
 JR C_DECL_AFTER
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
 LD HL,(CV_DSIZE)               ; bytes still to come
 LD A,(CV_TOK)
 CP '{'
 JR Z,C_DECL_LIST
 CALL C_DECL_ITEM               ; one value
 JR C_DECL_PAD
C_DECL_LIST:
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
 PUSH HL
 LD A,(CV_TOK)
 CP '}'
 LD A,E_EXPECT_CLOSE
 JP NZ,C_ERROR
 CALL C_NEXT
 POP HL
C_DECL_PAD:                     ; the rest is 0
 LD A,H
 OR A
 JP M,C_DECL_TOOMANY
 OR L
 JR Z,C_DECL_DATA_END
 XOR A
 CALL C_DECL_EMIT
 DEC HL
 JR C_DECL_PAD
C_DECL_TOOMANY:
 LD A,E_INITSIZE
 JP C_ERROR
C_DECL_DATA_END:
 POP HL                         ; symbol
 POP HL                         ; JP chain
 LD DE,(CV_PC)
 CALL C_RESOLVE
 JP C_DECL_AFTER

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

; [n]: n+1 elements -> HL.
C_DIMEXPR:
 CALL C_CONSTEXPR
 INC HL
 LD A,H
 OR L
 RET NZ
 JP C_DECL_TOOBIG

; HL = HL * DE, CF when the product passes FFFFH. Keeps BC.
C_MULCHK:
 PUSH BC
 LD B,H
 LD C,L
 LD HL,0
 LD A,16
C_MULCHK_NEXT:
 ADD HL,HL
 JR C,C_MULCHK_OVER
 EX DE,HL
 ADD HL,HL
 EX DE,HL
 JR NC,C_MULCHK_SKIP
 ADD HL,BC
 JR C,C_MULCHK_OVER
C_MULCHK_SKIP:
 DEC A
 JR NZ,C_MULCHK_NEXT
 POP BC
 OR A
 RET
C_MULCHK_OVER:
 POP BC
 SCF
 RET

C_EXPECT_RBRACK:
 LD A,(CV_TOK)
 CP ']'
 LD A,E_EXPECT_RBRACK
 JP NZ,C_ERROR
 JP C_NEXT

; Next local slot -> DE = IY offset (2 bytes each, after the parameters).
C_NEWLOCALD:                    ; the one being declared: 3 for a FLOAT value
 LD A,(CV_DSIZE)
 CP 3
 JR Z,C_NEWLOCALA
C_NEWLOCAL:                     ; a word
 LD A,2
C_NEWLOCALA:                    ; A = size
 LD C,A
 LD A,(CV_LOCALS)
 LD B,A
 ADD A,C
 LD (CV_LOCALS),A
 LD C,A
 LD A,(CV_FRAME)
 CP C
 LD A,E_LOCALS
 JP C,C_ERROR                   ; more than the prescan counted
 LD A,(CV_FRAME)
 LD C,A
 LD A,070H
 SUB C
 ADD A,B
 LD E,A
 LD D,0
 RET

; CONST NAME = expr {, NAME = expr}. Top-level CONSTs were evaluated by the
; prescan (forward references); they are checked again here.
C_CONSTDECL:
 CALL C_NEXT
C_CONSTDECL_NAME:
 LD A,(CV_TOK)
 CP T_ID
 LD A,E_EXPECT_NAME
 JP NZ,C_ERROR
 LD A,(CV_FUNC+1)
 OR A
 JR NZ,C_CONSTDECL_LOCAL
 CALL C_FIND
 LD A,E_SYNTAX
 JP C,C_ERROR
 PUSH HL
 CALL C_NEXT
 CALL C_EXPECT_EQ
 CALL C_PRECONST                ; (known since the prescan; may be a label)
 POP HL
 JR C_CONSTDECL_AFTER
C_CONSTDECL_LOCAL:                ; not even hiding a global (as slangc)
 CALL C_FIND
 LD A,E_DUP
 JP NC,C_ERROR
 LD A,SK_CONST
 CALL C_ADD
 PUSH HL
 CALL C_NEXT
 CALL C_EXPECT_EQ
 CALL C_CONSTVAL
 LD DE,(CV_VAL)
 POP HL
 CALL C_FLOATOP
 DB FOP_CONSTSET
C_CONSTDECL_AFTER:
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_CONSTDECL_END
 CALL C_NEXT
 JR C_CONSTDECL_NAME
C_CONSTDECL_END:
 JP C_SEMI

C_EXPECT_EQ:
 LD A,(CV_TOK)
 CP '='
 LD A,E_EXPECT_EQ
 JP NZ,C_ERROR
 JP C_NEXT

; ---------------------------------------------------------------------------
; MACHINE name[(n)][:address] {, ...} [;]: a routine at a fixed address,
; called with its n arguments in HL, DE, BC (or on the stack from 4). One
; without an address needs #ASM.
C_MACHINEDECL:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_ID
 LD A,E_EXPECT_NAME
 JP NZ,C_ERROR
 CALL C_FIND                    ; the prescan registered it
 LD A,E_SYNTAX
 JP C,C_ERROR
 PUSH HL
 CALL C_NEXT
 CALL C_MCOUNT
 LD A,(CV_TOK)
 CP ':'
 LD A,E_UNSUPPORTED
 JP NZ,C_ERROR
 CALL C_NEXT
 POP HL
 CALL C_MACHINEAT
 LD A,(CV_TOK)
 CP ','
 JR Z,C_MACHINEDECL
 CALL C_SEMI
 JP C_TOP

; [( [n] )]: skipped (the prescan read the count).
C_MCOUNT:
 LD A,(CV_TOK)
 CP '('
 RET NZ
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_NUM
 CALL Z,C_NEXT
 JP C_EXPECT_RPAR

; A MACHINE function written as a definition: NAME:address(n) [;] or
; NAME(n) [static decls] [ CODE(...) [;] ] [;] (its bytes, then RET).
C_MFUNCDEF:
 PUSH HL
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ':'
 JR NZ,C_MFUNCDEF_CODE
 CALL C_NEXT
 CALL C_CONSTEXPR
 PUSH HL
 CALL C_MCOUNT
 POP DE
 POP HL
 CALL C_DEFINEAT
 CALL C_SEMI
 JP C_TOP
C_MFUNCDEF_CODE:
 CALL C_MCOUNT
 POP HL
 LD (CV_FUNC),HL                ; its static declarations are its own
 LD HL,(CV_SYMTOP)
 LD (CV_LOCALMARK),HL
 CALL C_STARTCODE
C_MFUNCDEF_STATIC:
 LD A,(CV_TOK)
 CP T_VAR
 JR Z,C_MFUNCDEF_SVAR
 CP T_ARRAY
 JR Z,C_MFUNCDEF_SVAR
 CP T_BYTE
 JR Z,C_MFUNCDEF_SVAR
 CP T_FLOAT
 JR Z,C_MFUNCDEF_SVAR
 CP T_WORD
 JR NZ,C_MFUNCDEF_BODY
C_MFUNCDEF_SVAR:
 LD A,1
 CALL C_VARDECL
 JR C_MFUNCDEF_STATIC
C_MFUNCDEF_BODY:
 CALL C_ISOPEN
 LD A,E_UNSUPPORTED             ; no body, no address: #ASM
 JP NZ,C_ERROR
 CALL C_NEXT
 LD DE,(CV_PC)
 LD HL,(CV_FUNC)
 CALL C_DEFINEAT
 CALL C_EXPR                    ; CODE(...)
 CALL C_SEMI
 CALL C_ISCLOSE
 LD A,E_EXPECT_CLOSE
 JP NZ,C_ERROR
 CALL C_NEXT
 LD A,0C9H
 CALL C_EMIT
 CALL C_SEMI
 CALL C_ENDSCOPE
 JP C_TOP

; ---------------------------------------------------------------------------
; Function definition: NAME [:type] ( [type] p, ... ) [static decls]
; BEGIN body END [(value)] [;]
C_FUNCDEF:
 CALL C_FIND
 LD A,E_SYNTAX
 JP C,C_ERROR                   ; the prescan registers every header
 CALL C_SYMKIND
 CP SK_FUNC
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 CALL C_SYMFLAGS
 AND SF_MACHINE
 JP NZ,C_MFUNCDEF
 CALL C_SYMFLAGS
 AND SF_DEFINED
 LD A,E_DUP
 JP NZ,C_ERROR
 LD (CV_FUNC),HL
 CALL C_STARTCODE
 LD HL,(CV_FUNC)
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD A,(HL)
 LD (CV_NPARAM),A
 INC HL
 LD A,(HL)
 LD (CV_FRAME),A
 POP HL
 ; too many locals or parameters: report and compile on (nothing will run)
 CP L_LOCALS+1
 LD A,E_LOCALS
 CALL NC,C_REPORT
 LD A,(CV_NPARAM)
 CP L_PARAMS+1
 LD A,E_PARAMS
 CALL NC,C_REPORT
 LD HL,(CV_FUNC)
 ; the function starts here: fill the calls made so far
 PUSH HL
 CALL C_LINEMARK
 POP HL
 LD A,SF_DEFINED
 CALL C_SETFLAG
 LD DE,(CV_PC)
 CALL C_SETVALUE
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 POP HL
 ; local scope
 LD HL,(CV_SYMTOP)
 LD (CV_LOCALMARK),HL
 XOR A
 LD (CV_LOCALS),A
 LD (CV_LOOPS),A
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ':'
 JR NZ,C_FUNCDEF_PARAMS
 CALL C_NEXT                    ; return type: WORD or BYTE (FLOAT: C_FLOATOP)
 LD A,(CV_TOK)
 CP T_WORD
 JR Z,C_FUNCDEF_RTYPE
 CP T_FLOAT                     ; (the prescan set SF_FRET)
 JR Z,C_FUNCDEF_RTYPE
 CP T_BYTE
 LD A,E_UNSUPPORTED
 JP NZ,C_ERROR
C_FUNCDEF_RTYPE:
 CALL C_NEXT
C_FUNCDEF_PARAMS:
 LD A,(CV_TOK)
 CP '('
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ')'
 JP Z,C_FUNCDEF_PEND
C_FUNCDEF_PARAM:
 LD C,0
 XOR A
 LD (CV_DFLOAT),A
 LD A,(CV_TOK)
 CP T_FLOAT
 JR NZ,C_FUNCDEF_NOTF
 LD A,1
 LD (CV_DFLOAT),A
 JR C_FUNCDEF_PTYPE
C_FUNCDEF_NOTF:
 CP T_WORD
 JR Z,C_FUNCDEF_PTYPE
 CP T_BYTE
 JR NZ,C_FUNCDEF_PNAME
 LD C,SF_BYTE
C_FUNCDEF_PTYPE:
 PUSH BC
 CALL C_NEXT
 POP BC
C_FUNCDEF_PNAME:
 LD A,(CV_TOK)
 CP T_ID
 LD A,E_EXPECT_NAME
 JP NZ,C_ERROR
 PUSH BC
 LD A,SK_LVAR                   ; BYTE parameters are words, as in slangc
 CALL C_DEFINE
 PUSH HL
 CALL C_NEXT
 POP HL
 LD A,(CV_TOK)                  ; a FLOAT value: 3 bytes (ST_FLOAT); FLOAT p[]:
 CP T_ABRACK                    ; an address, a word (ST_FELEM)
 LD A,(CV_DFLOAT)
 LD B,A
 LD C,2
 JR Z,C_FUNCDEF_PPTRT
 ADD A,C
 LD C,A
 JR C_FUNCDEF_PALLOC
C_FUNCDEF_PPTRT:
 SLA B
C_FUNCDEF_PALLOC:
 PUSH BC
 LD A,C
 CALL C_NEWLOCALA
 LD A,(CV_NPARAM)               ; (more than 8: reported already)
 CP L_PARAMS+1
 JR NC,C_FUNCDEF_PBYTES
 LD A,(CV_LOCALS)               ; the caller stores them from IY+70H with
 CP 17                          ; 8-bit offsets: 16 bytes at most
 LD A,E_FPARAMS
 JP NC,C_ERROR
C_FUNCDEF_PBYTES:
 CALL C_SETVALUE
 POP BC
 PUSH HL
 LD DE,S_TYPE
 ADD HL,DE
 LD (HL),B
 POP HL
 POP BC
 LD A,(CV_TOK)                  ; p[]: a pointer (BYTE p[]: to bytes)
 CP T_ABRACK
 JR NZ,C_FUNCDEF_PNEXT
 LD A,C
 RRA                            ; SF_BYTE -> SF_EBYTE
 LD A,SF_PTR
 JR NC,C_FUNCDEF_PPTR
 LD A,SF_PTR+SF_EBYTE
C_FUNCDEF_PPTR:
 CALL C_SETFLAG
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD (HL),1                      ; one index
 POP HL
 CALL C_NEXT
 CALL C_EXPECT_RBRACK
C_FUNCDEF_PNEXT:
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_FUNCDEF_PEND
 CALL C_NEXT
 JP C_FUNCDEF_PARAM
C_FUNCDEF_PEND:
 CALL C_EXPECT_RPAR
 ; static declarations
C_FUNCDEF_STATIC:
 LD A,(CV_TOK)
 CP T_VAR
 JR Z,C_FUNCDEF_SVAR
 CP T_ARRAY
 JR Z,C_FUNCDEF_SVAR
 CP T_BYTE
 JR Z,C_FUNCDEF_SVAR
 CP T_WORD
 JR Z,C_FUNCDEF_SVAR
 CP T_FLOAT
 JR Z,C_FUNCDEF_SVAR
 CP T_CONST
 JR NZ,C_FUNCDEF_BODY
 CALL C_CONSTDECL
 JR C_FUNCDEF_STATIC
C_FUNCDEF_SVAR:
 LD A,1
 CALL C_VARDECL
 JR C_FUNCDEF_STATIC
C_FUNCDEF_BODY:
 CALL C_ISOPEN
 LD A,E_EXPECT_OPEN
 JP NZ,C_ERROR
 CALL C_NEXT
 ; prologue
 LD A,(CV_FRAME)
 OR A
 JR Z,C_FUNCDEF_NOFRAME
 CALL C_EMITS
 DB 3,0FDH,0E5H,001H            ; PUSH IY / LD BC,n
 LD A,(CV_FRAME)
 CALL C_EMIT
 XOR A
 CALL C_EMIT
 CALL C_EMITS
 DB 3,0FDH,009H,0CDH            ; ADD IY,BC / CALL __IYCHK
 LD HL,C_RT_IYCHK
 CALL C_RTREF
C_FUNCDEF_NOFRAME:
 CALL C_STMTS
 CALL C_ISCLOSE
 LD A,E_EXPECT_CLOSE
 JP NZ,C_ERROR
 CALL C_NEXT
 LD A,(CV_TOK)                  ; END(value)
 CP '('
 JR NZ,C_FUNCDEF_EPI
 CALL C_NEXT
 CALL C_RETVAL
 CALL C_EXPECT_RPAR
C_FUNCDEF_EPI:
 CALL C_EPILOGUE
 CALL C_SEMI
 CALL C_ENDSCOPE
 JP C_TOP

; POP IY (with a frame) and RET.
C_EPILOGUE:
 LD A,(CV_FRAME)
 OR A
 JR Z,C_EPILOGUE_RET
 CALL C_EMITS
 DB 2,0FDH,0E1H
C_EPILOGUE_RET:
 LD A,0C9H
 JP C_EMIT

; End of a function: labels must be defined, then the locals go.
C_ENDSCOPE:
 LD HL,(CV_LOCALMARK)
C_ENDSCOPE_NEXT:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR NC,C_ENDSCOPE_DROP
 CALL C_SYMKIND
 CP SK_LABEL
 JR NZ,C_ENDSCOPE_SKIP
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR NZ,C_ENDSCOPE_SKIP
 PUSH HL
 LD A,E_UNDEFLABEL
 CALL C_REPORT
 POP HL
C_ENDSCOPE_SKIP:
 CALL C_SYMSKIP
 JR C_ENDSCOPE_NEXT
C_ENDSCOPE_DROP:
 CALL C_DROPLOCALS
 LD HL,0
 LD (CV_FUNC),HL
 RET

; ---------------------------------------------------------------------------
; Statements until a block close (END ] }), WEND or the end of the text.
C_STMTS:
 LD HL,(C_ERRPC)
 PUSH HL
 LD HL,(CV_ERRSP)
 PUSH HL
 LD HL,C_STMTS_LOOP
 LD (C_ERRPC),HL
C_STMTS_LOOP:
 LD (CV_ERRSP),SP
 LD HL,0
 LD (CV_ESP),HL
 LD A,(CV_TOK)
 OR A
 JR Z,C_STMTS_END
 CP T_WEND
 JR Z,C_STMTS_END
 CALL C_ISCLOSE
 JR Z,C_STMTS_END
 CALL C_STATEMENT
 JR C_STMTS_LOOP
C_STMTS_END:
 POP HL
 LD (CV_ERRSP),HL
 POP HL
 LD (C_ERRPC),HL
 RET

C_STATEMENT:
 CALL C_DEPTH
 CALL C_LINEMARK
 LD A,(CV_TOK)
 CP ';'
 JP Z,C_NEXT
 CP T_IF
 JP Z,C_IF
 CP T_WHILE
 JP Z,C_WHILE
 CP T_FOR
 JP Z,C_FOR
 CP T_RETURN
 JP Z,C_RETURN
 CP T_PRINT
 JP Z,C_PRINT
 CP T_GOTO
 JP Z,C_GOTO
 CP T_REPEAT
 JP Z,C_REPEAT
 CP T_LOOP
 JP Z,C_LOOP
 CP T_CASE
 JP Z,C_CASE
 CP T_EXIT
 JP Z,C_EXIT
 CP T_CONTINUE
 JP Z,C_CONTINUE
 CP T_ASM                       ; #ASM between statements: the code here
 JR NZ,C_STMT_NOTASM
 CALL C_ASMBLOCK
 JP C_NEXT
C_STMT_NOTASM:
 CP T_VAR
 JR Z,C_STMT_VAR
 CP T_ARRAY
 JR Z,C_STMT_VAR
 CP T_BYTE
 JR Z,C_STMT_VAR
 CP T_WORD
 JR Z,C_STMT_VAR
 CP T_FLOAT
 JR Z,C_STMT_VAR
 CP T_CONST
 JP Z,C_CONSTDECL
 CALL C_ISOPEN
 JR Z,C_BLOCK
 CP T_ID
 JR NZ,C_STMT_EXPR
 CALL C_PEEKTOK                 ; NAME: is a label
 CP ':'
 JP Z,C_LABEL
C_STMT_EXPR:                    ; e {, e} (the comma operator)
 CALL C_EXPR
 LD A,(CV_TOK)
 CP ','
 JP NZ,C_SEMI
 CALL C_NEXT
 JR C_STMT_EXPR
C_STMT_VAR:
 LD A,2
 JP C_VARDECL

C_BLOCK:
 CALL C_NEXT
 CALL C_STMTS
 CALL C_ISCLOSE
 LD A,E_EXPECT_CLOSE
 JP NZ,C_ERROR
 CALL C_NEXT
 JP C_SEMI

; The token after the current one -> A, without moving on (across lines
; and comments). Errors the lexer meets meanwhile are left for the real read.
C_PEEKTOK:
 LD HL,CD_NAME
 LD DE,CD_NAMESAVE
 LD BC,L_NAME+2
 LDIR
 LD HL,CV_SAVEPOS
 CALL C_SAVEREADER
 LD A,1
 LD (CV_PEEKING),A
 LD HL,(CV_IFDEPTH)             ; and CV_PPMOD: a directive read ahead is
 PUSH HL                        ; read again (#MODULE)
 CALL C_NEXT
 POP HL
 LD (CV_IFDEPTH),HL
 LD A,(CV_TOK)
 PUSH AF
 LD HL,CV_SAVEPOS
 CALL C_LOADREADER
 XOR A
 LD (CV_PEEKING),A
 LD HL,CD_NAMESAVE
 LD DE,CD_NAME
 LD BC,L_NAME+2
 LDIR
 POP AF
 RET

; Condition: value in HL, JP Z to a new chain. -> HL = chain (0 = none:
; the condition is a constant true).
C_COND:
 CALL C_EXPR
 CALL C_INTONLY
 LD A,(CV_CONST)
 OR A
 JR Z,C_COND_CODE
 LD HL,(CV_VAL)
 LD A,H
 OR L
 LD HL,0
 RET NZ
 LD A,0C3H                      ; constant false: JP
 JR C_COND_JUMP
C_COND_CODE:
 CALL C_EMITS
 DB 2,07CH,0B5H                 ; LD A,H / OR L
 LD A,0CAH                      ; JP Z
C_COND_JUMP:
 LD HL,0
; A = jump opcode, HL = chain: emit the jump, chained. -> HL = new chain.
C_JUMPCHAIN:
 CALL C_EMIT
 LD DE,(CV_PC)
 CALL C_EMITW
 EX DE,HL
 RET

; IF c [THEN] s {ELSEIF|EF|ELSE IF c [THEN] s} [ELSE s] [ENDIF] [;]
C_IF:
 CALL C_NEXT
 LD HL,0
 PUSH HL                        ; chain to the end
C_IF_COND:
 CALL C_COND
 PUSH HL                        ; chain to the next branch
 LD A,(CV_TOK)
 CP T_THEN
 CALL Z,C_NEXT
 CALL C_STATEMENT
 LD A,(CV_TOK)
 CP T_ELSEIF
 JR Z,C_IF_ELIF
 CP T_EF
 JR Z,C_IF_ELIF
 CP T_ELSE
 JR NZ,C_IF_DONE
 ; ELSE: jump over it, then this branch's chain lands here
 CALL C_IF_JUMPEND
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_IF
 JR Z,C_IF_ELSEIF
 CALL C_STATEMENT
 JR C_IF_FINISH
C_IF_ELIF:
 CALL C_IF_JUMPEND
C_IF_ELSEIF:
 CALL C_NEXT
 JR C_IF_COND
C_IF_DONE:
 POP HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
C_IF_FINISH:
 POP HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 LD A,(CV_TOK)
 CP T_ENDIF
 CALL Z,C_NEXT
 JP C_SEMI
; stack: return, branch chain, end chain -> JP to the end chained, branch
; chain resolved here; the stack keeps only the end chain.
C_IF_JUMPEND:
 POP BC                         ; return
 POP HL                         ; branch chain
 EX (SP),HL                     ; HL = end chain, (SP) = branch chain
 LD A,0C3H
 CALL C_JUMPCHAIN
 EX (SP),HL                     ; HL = branch chain, (SP) = end chain
 LD DE,(CV_PC)
 CALL C_RESOLVE
 PUSH BC
 RET

; WHILE c [DO] s [WEND] [;]  /  WHILE c DO s... WEND
C_WHILE:
 CALL C_NEXT
 LD HL,(CV_PC)
 PUSH HL                        ; top
 CALL C_LOOPIN                  ; CONTINUE: the top
 CALL C_COND
 PUSH HL                        ; exit chain
 LD A,(CV_TOK)
 CP T_DO
 JR NZ,C_WHILE_ONE
 CALL C_NEXT
 CALL C_ISOPEN
 JR Z,C_WHILE_ONE
 CALL C_STMTS                   ; DO statements ... WEND (or a block close)
 LD A,(CV_TOK)
 CP T_WEND
 JR Z,C_WHILE_WEND
 CALL C_ISCLOSE
 LD A,E_EXPECT_CLOSE
 JP NZ,C_ERROR
C_WHILE_WEND:
 CALL C_NEXT
 JR C_WHILE_BACK
C_WHILE_ONE:
 CALL C_STATEMENT
 LD A,(CV_TOK)
 CP T_WEND
 CALL Z,C_NEXT
C_WHILE_BACK:
 POP DE                         ; exit chain
 POP HL                         ; top
 PUSH DE
 LD A,0C3H
 CALL C_EMITAW
 POP HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 CALL C_LOOPOUT
 JP C_SEMI

; A loop or CASE starts: HL = where CONTINUE goes, 0 when that comes later,
; 0FFFFH for a CASE.
C_LOOPIN:
 PUSH HL
 LD A,(CV_LOOPS)
 INC A
 LD (CV_LOOPS),A
 CP L_LOOPS+1
 JR C,C_LOOPIN_OK
 POP HL
 LD A,E_NESTING
 JP C_ERROR
C_LOOPIN_OK:
 CALL C_LOOPREC
 POP DE
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD B,4                         ; no CONTINUE or EXIT yet
C_LOOPIN_CLEAR:
 LD (HL),0
 INC HL
 DJNZ C_LOOPIN_CLEAR
 RET
; It ends here: EXITs (and a CASE's branches) come here.
C_LOOPOUT:
 CALL C_LOOPCONT
 LD A,(CV_LOOPS)
 CALL C_LOOPREC
 LD DE,LR_EXITCHAIN
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 LD HL,CV_LOOPS
 DEC (HL)
 RET
; The CONTINUE target of the innermost loop is here (FOR's step).
C_LOOPCONT:
 LD A,(CV_LOOPS)
 CALL C_LOOPREC
 LD DE,(CV_PC)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD E,(HL)
 LD (HL),0
 INC HL
 LD D,(HL)
 LD (HL),0
 EX DE,HL
 LD DE,(CV_PC)
 JP C_RESOLVE
; A = nesting level (1..) -> HL = its record.
C_LOOPREC:
 LD L,A
 LD H,0
 ADD HL,HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,DE
 LD DE,CV_LOOPREC-LR_SIZE
 ADD HL,DE
 RET

; REPEAT s UNTIL c [;]
C_REPEAT:
 CALL C_NEXT
 LD HL,(CV_PC)
 PUSH HL                        ; top
 LD HL,0                        ; CONTINUE: the UNTIL test, after the body
 CALL C_LOOPIN
 CALL C_STATEMENT
 LD A,(CV_TOK)
 CP T_UNTIL
 LD A,E_EXPECT_UNTIL
 JP NZ,C_ERROR
 CALL C_NEXT
 CALL C_LOOPCONT
 CALL C_COND                    ; false: back to the top
 POP DE
 CALL C_RESOLVE
 CALL C_LOOPOUT
 JP C_SEMI

; LOOP s: for ever (EXIT leaves it)
C_LOOP:
 CALL C_NEXT
 LD HL,(CV_PC)
 PUSH HL
 CALL C_LOOPIN
 CALL C_STATEMENT
 POP HL
 LD A,0C3H
 CALL C_EMITAW
 CALL C_LOOPOUT
 JP C_SEMI

; EXIT [;] / EXIT(n) [;] / EXIT TO label [;]
C_EXIT:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_TO
 JP Z,C_GOTO
 LD HL,1
 CP '('
 JR NZ,C_EXIT_LEVELS
 CALL C_NEXT
 CALL C_CONSTEXPR
 PUSH HL
 CALL C_EXPECT_RPAR
 POP HL
C_EXIT_LEVELS:                  ; HL = loops to leave
 LD A,H
 OR A
 JR NZ,C_EXIT_BAD
 OR L
 JR Z,C_EXIT_BAD                ; EXIT(0)
 LD C,L
 CALL C_LOOPOUTER
 LD DE,LR_EXITCHAIN
 ADD HL,DE
 JR C_CHAINJP

; C = n (1..) -> HL = the record of the n-th loop out. A CASE is not a loop
; (as slangc): its LR_CONT is 0FFFFH until its end.
C_LOOPOUTER:
 LD A,(CV_LOOPS)
 INC A
C_LOOPOUTER_NEXT:
 DEC A
 JR Z,C_EXIT_BAD
 LD B,A
 CALL C_LOOPREC
 LD A,(HL)
 INC HL
 AND (HL)
 DEC HL
 INC A
 LD A,B
 JR Z,C_LOOPOUTER_NEXT
 DEC C
 JR NZ,C_LOOPOUTER_NEXT
 RET
C_EXIT_BAD:
 LD A,E_NOLOOP
 JP C_ERROR

; CONTINUE [;]
C_CONTINUE:
 CALL C_NEXT
 LD C,1
 CALL C_LOOPOUTER
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD A,D
 OR E
 JR Z,C_CHAINJP                 ; FOR's step, REPEAT's test: not yet
 EX DE,HL
 LD A,0C3H
 CALL C_EMITAW
 JP C_SEMI
; HL = chain head: JP chained into it.
C_CHAINJP:
 PUSH HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 LD A,0C3H
 CALL C_JUMPCHAIN
 EX DE,HL
 POP HL
 LD (HL),E
 INC HL
 LD (HL),D
 JP C_SEMI

; CASE e [OF] { v [, v]... [TO w] [:] s ... OTHERS [:] s }
; e is computed once into HL; each branch compares it with its constants
; and jumps over its statement when none matches. EXIT and CONTINUE in a
; branch are those of the loop around the CASE (as slangc's main 612d67c;
; the CASE's record only gathers the jumps to its end). OTHERS must be the
; last branch.
C_CASE:
 CALL C_NEXT
 LD HL,0FFFFH                   ; not a loop for EXIT and CONTINUE
 CALL C_LOOPIN
 CALL C_EXPRHL
 LD A,(CV_TOK)
 CP T_OF
 CALL Z,C_NEXT
 CALL C_ISOPEN
 LD A,E_EXPECT_OPEN
 JP NZ,C_ERROR
 CALL C_NEXT
C_CASE_BRANCH:
 LD A,(CV_TOK)
 OR A
 JP Z,C_CASE_END
 CP ';'
 JR NZ,C_CASE_1
 CALL C_NEXT
 JR C_CASE_BRANCH
C_CASE_1:
 CALL C_ISCLOSE
 JP Z,C_CASE_END
 CP T_OTHERS
 JR Z,C_CASE_OTHERS
 LD HL,0
 PUSH HL                        ; chain to the statement
C_CASE_VALUE:
 CALL C_CONSTEXPR
 PUSH HL
 LD A,011H                      ; LD DE,v / OR A / SBC HL,DE / ADD HL,DE
 CALL C_EMITAW
 CALL C_EMITS
 DB 4,0B7H,0EDH,052H,019H
 POP DE
 LD A,(CV_TOK)
 CP T_TO
 LD A,0CAH                      ; JP Z,statement
 JR NZ,C_CASE_JUMP
 CALL C_NEXT                    ; v TO w: JR C,over / PUSH HL / LD DE,w /
 LD A,038H                      ; EX DE,HL / OR A / SBC HL,DE / POP HL /
 CALL C_EMIT                    ; JP NC,statement / over:
 LD A,12
 CALL C_EMIT
 LD A,0E5H
 CALL C_EMIT
 CALL C_CONSTEXPR
 LD A,011H
 CALL C_EMITAW
 CALL C_EMITS
 DB 5,0EBH,0B7H,0EDH,052H,0E1H
 LD A,0D2H
C_CASE_JUMP:
 POP HL
 CALL C_JUMPCHAIN
 PUSH HL
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_CASE_STMT
 CALL C_NEXT
 JR C_CASE_VALUE
C_CASE_STMT:
 CP ':'
 CALL Z,C_NEXT
 LD A,0C3H                      ; no match: JP over the statement
 LD HL,0
 CALL C_JUMPCHAIN
 EX (SP),HL                     ; (SP) = over, HL = to the statement
 LD DE,(CV_PC)
 CALL C_RESOLVE
 CALL C_CASE_BODY
 POP HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 JP C_CASE_BRANCH
C_CASE_OTHERS:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ':'
 CALL Z,C_NEXT
 CALL C_CASE_BODY
C_CASE_SEMIS:
 LD A,(CV_TOK)
 CP ';'
 JR NZ,C_CASE_LAST
 CALL C_NEXT
 JR C_CASE_SEMIS
C_CASE_LAST:
 CALL C_ISCLOSE
 LD A,E_OTHERS
 JP NZ,C_ERROR
C_CASE_END:
 CALL C_ISCLOSE
 LD A,E_EXPECT_CLOSE
 JP NZ,C_ERROR
 CALL C_NEXT
 CALL C_LOOPOUT
 JP C_SEMI
; A branch's statement, then JP to the end of the CASE.
C_CASE_BODY:
 CALL C_STATEMENT
 LD A,(CV_LOOPS)
 CALL C_LOOPREC
 LD DE,LR_EXITCHAIN
 ADD HL,DE
 PUSH HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 LD A,0C3H
 CALL C_JUMPCHAIN
 EX DE,HL
 POP HL
 LD (HL),E
 INC HL
 LD (HL),D
 RET

; FOR v = a TO|DOWNTO b [DO] s [NEXT] [;]
; The body runs first; then v is stepped and compared with b, which is
; evaluated again every time (as the cross compiler does). A constant b is
; compared directly; otherwise b becomes a small subroutine placed before
; the loop.
C_FOR:
 LD HL,0                        ; CONTINUE: the step, after the body
 CALL C_LOOPIN
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_ID
 LD A,E_EXPECT_NAME
 JP NZ,C_ERROR
 CALL C_FIND
 LD A,E_UNDEF
 JP C,C_ERROR
 CALL C_SYMKIND
 CP SK_GVAR
 JR Z,C_FOR_VAR
 CP SK_LVAR
 LD A,E_NOTVAR
 JP NZ,C_ERROR
C_FOR_VAR:
 CALL C_SYMTYPE                 ; not a FLOAT (nor FLOAT elements: arrays
 OR A                           ; are not variables here)
 LD A,E_FLOAT
 JP NZ,C_ERROR
 PUSH HL                        ; variable
 CALL C_NEXT
 CALL C_EXPECT_EQ
 CALL C_EXPRHL
 POP HL
 PUSH HL
 CALL C_STOREVAR
 LD A,(CV_TOK)
 LD B,0
 CP T_TO
 JR Z,C_FOR_DIR
 INC B
 CP T_DOWNTO
 LD A,E_EXPECT_TO
 JP NZ,C_ERROR
C_FOR_DIR:
 PUSH BC                        ; B = 1 for DOWNTO
 CALL C_NEXT
 ; bound: JP over / bound: <expr> / RET / over:
 LD HL,(CV_PC)
 PUSH HL                        ; where the JP starts
 LD A,0C3H
 LD HL,0
 CALL C_EMITAW
 CALL C_EXPR
 LD A,(CV_CONST)
 OR A
 JR Z,C_FOR_SUB
 POP HL                         ; constant: no subroutine
 LD (CV_PC),HL
 LD DE,(CV_VAL)
 LD A,1
 JR C_FOR_BOUND
C_FOR_SUB:
 LD A,0C9H
 CALL C_EMIT
 POP HL                         ; JP operand = over
 PUSH HL
 INC HL
 LD DE,(CV_PC)
 CALL C_POKEW
 POP DE
 INC DE
 INC DE
 INC DE                         ; DE = the subroutine
 XOR A
C_FOR_BOUND:
 PUSH DE                        ; bound value or subroutine
 PUSH AF                        ; A = 1 constant
 LD HL,(CV_PC)
 PUSH HL                        ; top of the loop
 LD A,(CV_TOK)
 CP T_DO
 CALL Z,C_NEXT
 CALL C_STATEMENT
 LD A,(CV_TOK)
 CP T_NEXT
 CALL Z,C_NEXT
 ; stack: top, const flag, bound, direction, variable
 CALL C_LOOPCONT
 POP HL
 LD (CV_TMP+4),HL               ; top
 POP AF
 LD (CV_TMP+6),A                ; const flag
 POP DE
 LD (CV_TMP+2),DE               ; bound
 POP BC
 POP HL                         ; variable
 PUSH BC
 PUSH HL
 CALL C_LOADVAR
 POP HL
 POP BC
 PUSH BC
 LD A,B
 OR A
 LD A,023H                      ; INC HL
 JR Z,C_FOR_STEP
 LD A,02BH                      ; DEC HL
C_FOR_STEP:
 CALL C_EMIT
 CALL C_STOREVAR
 POP BC
 LD A,B
 OR A
 JR NZ,C_FOR_DOWN
 ; TO: continue while bound - v >= 0 (unsigned)
 LD A,(CV_TMP+6)
 OR A
 JR Z,C_FOR_TO_SUB
 LD A,0EBH                      ; EX DE,HL / LD HL,b
 CALL C_EMIT
 LD HL,(CV_TMP+2)
 LD A,021H
 CALL C_EMITAW
 JR C_FOR_TO_CMP
C_FOR_TO_SUB:
 LD A,0E5H                      ; PUSH HL / CALL b / POP DE
 CALL C_EMIT
 LD HL,(CV_TMP+2)
 LD A,0CDH
 CALL C_EMITAW
 LD A,0D1H
 CALL C_EMIT
C_FOR_TO_CMP:
 CALL C_EMITS
 DB 3,0B7H,0EDH,052H            ; OR A / SBC HL,DE
 LD HL,(CV_TMP+4)
 LD A,0D2H                      ; JP NC,top
 CALL C_EMITAW
 JR C_FOR_END
C_FOR_DOWN:
 ; DOWNTO: HL = v, DE = bound; continue while v >= bound (signed)
 LD A,(CV_TMP+6)
 OR A
 JR Z,C_FOR_DOWN_SUB
 LD HL,(CV_TMP+2)
 LD A,011H                      ; LD DE,b
 CALL C_EMITAW
 JR C_FOR_DOWN_CMP
C_FOR_DOWN_SUB:
 LD A,0E5H                      ; PUSH HL / CALL b / EX DE,HL / POP HL
 CALL C_EMIT
 LD HL,(CV_TMP+2)
 LD A,0CDH
 CALL C_EMITAW
 CALL C_EMITS
 DB 2,0EBH,0E1H
C_FOR_DOWN_CMP:
 ; LD A,H / XOR D / JP P,same / BIT 7,H / JP Z,top / JP done /
 ; same: OR A / SBC HL,DE / JP NC,top / done:
 CALL C_EMITS
 DB 2,07CH,0AAH
 LD HL,(CV_PC)
 LD DE,11
 ADD HL,DE                      ; same
 LD A,0F2H
 CALL C_EMITAW
 CALL C_EMITS
 DB 2,0CBH,07CH
 LD HL,(CV_TMP+4)
 LD A,0CAH
 CALL C_EMITAW
 LD HL,(CV_PC)
 LD DE,9
 ADD HL,DE                      ; done
 LD A,0C3H
 CALL C_EMITAW
 CALL C_EMITS
 DB 3,0B7H,0EDH,052H
 LD HL,(CV_TMP+4)
 LD A,0D2H
 CALL C_EMITAW
C_FOR_END:
 CALL C_LOOPOUT
 JP C_SEMI

; RETURN [(e) | e] [;]
C_RETURN:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ';'
 JR Z,C_RETURN_GO
 OR A
 JR Z,C_RETURN_GO
 CALL C_ISCLOSE
 JR Z,C_RETURN_GO
 CALL C_RETVAL
C_RETURN_GO:
 CALL C_EPILOGUE
 JP C_SEMI

; The value a function returns: AHL for a FLOAT function; HL for the
; rest, which cannot return a FLOAT (as slangc).
C_RETVAL:
 CALL C_EXPR
 LD HL,(CV_FUNC)
 CALL C_SYMFLAGS
 AND SF_FRET
 JR NZ,C_RETVAL_F
 LD A,(CV_TYPE)
 OR A
 LD A,E_FRETURN
 JP NZ,C_ERROR
 JP C_TOHL
C_RETVAL_F:
 CALL C_FLOATOP
 DB FOP_TOAHL
 RET

; PRINT(item, ...): "string", / (new line) or a value (decimal).
C_PRINT:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP '('
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ')'
 JR Z,C_PRINT_END
C_PRINT_ITEM:
 LD A,(CV_TOK)
 CP '/'
 JR NZ,C_PRINT_NOTCR
 LD HL,C_RT_CR
 CALL C_CALLRT
 CALL C_NEXT
 JR C_PRINT_SEP
C_PRINT_NOTCR:
 CP T_STR
 JR NZ,C_PRINT_VALUE
 LD HL,C_RT_MPRNT               ; CALL MPRNT / DB "...",0
 CALL C_CALLRT
 CALL C_EMITSTR
 CALL C_NEXT
 JR C_PRINT_SEP
C_PRINT_VALUE:
 CALL C_PRINTFMT
 JR NC,C_PRINT_SEP
 CALL C_EXPRHL
 LD HL,C_RT_P10
 CALL C_CALLRT
C_PRINT_SEP:
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_PRINT_END
 CALL C_NEXT
 JR C_PRINT_ITEM
C_PRINT_END:
 CALL C_EXPECT_RPAR
 JP C_SEMI

; A format item: NAME$(v [, n]), %(v) or !(v) -> its runtime call, NC;
; CF when the item is a plain value (nothing read).
C_PRINTFMT:
 LD HL,(CV_LINEPTR)
 LD A,(CV_TOK)
 LD DE,C_FMT_SIGN
 CP '%'
 JR Z,C_PRINTFMT_CHAR
 LD DE,C_FMT_MSX
 CP T_BYTE
 JR Z,C_PRINTFMT_CHAR
 CP T_ID
 SCF
 RET NZ
 LD A,(HL)
 CP '$'
 SCF
 RET NZ
 LD HL,C_FORMATS                ; NAME$: which one
C_PRINTFMT_FIND:
 LD A,(HL)
 OR A
 LD A,E_UNSUPPORTED             ; FL$ and unknown ones
 JP Z,C_ERROR
 LD DE,CD_NAME
 LD B,(HL)
 INC B
 PUSH HL
C_PRINTFMT_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,C_PRINTFMT_DIFF
 INC HL
 INC DE
 DJNZ C_PRINTFMT_CMP
 POP DE
 EX DE,HL                       ; DE = its argument count, runtime name
 CALL C_NEXT                    ; '$'
 JR C_PRINTFMT_ARGS
C_PRINTFMT_DIFF:
 POP HL
 LD A,(HL)
 ADD A,L
 LD L,A
 JR NC,C_PRINTFMT_SKIP
 INC H
C_PRINTFMT_SKIP:                ; past the name, the count, the runtime name
 INC HL
 INC HL
 LD A,(HL)
 INC A
 ADD A,L
 LD L,A
 JR NC,C_PRINTFMT_FIND
 INC H
 JR C_PRINTFMT_FIND
C_PRINTFMT_CHAR:
 LD A,(HL)                      ; %( and !( only
 CP '('
 SCF
 RET NZ
C_PRINTFMT_ARGS:                ; DE = count, runtime name
 PUSH DE
 CALL C_NEXT                    ; '('
 CALL C_NEXT
 POP HL
 PUSH HL
 BIT 7,(HL)
 JR Z,C_PRINTFMT_INT
 CALL C_EXPR                    ; FL$(x): x as a FLOAT in AHL
 CALL C_FLOATOP
 DB FOP_TOAHL
 JR C_PRINTFMT_CALL
C_PRINTFMT_INT:
 CALL C_EXPRHL
 POP HL
 PUSH HL
 LD A,(HL)
 DEC A
 JR Z,C_PRINTFMT_CALL
 LD A,(CV_TOK)                  ; v, n: HL = v, DE = n
 CP ','
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 LD A,0E5H
 CALL C_EMIT
 CALL C_NEXT
 CALL C_EXPRHL
 CALL C_EMITS
 DB 2,0EBH,0E1H
C_PRINTFMT_CALL:
 CALL C_EXPECT_RPAR
 POP HL
 INC HL
 CALL C_CALLRT
 OR A
 RET
C_FMT_SIGN: DB 1,5,"PSIGN"
C_FMT_MSX:  DB 1,4,"PMSX"
C_FORMATS:                      ; name, arguments, runtime name (as slangc)
 DB 4,"FORM",2,6,"P10TON"
 DB 4,"DECI",1,6,"P10TO5"
 DB 2,"PN",1,5,"PSIGN"
 DB 4,"HEX2",1,5,"PHEX2"
 DB 4,"HEX4",1,5,"PHEX4"
 DB 3,"MSG",1,4,"PMSG"
 DB 3,"MSX",1,4,"PMSX"
 DB 2,"FL",81H,6,"PFLOAT"        ; (81H: one FLOAT argument)
 DB 3,"STR",2,4,"PSTR"
 DB 3,"CHR",1,4,"PCHR"
 DB 3,"SPC",1,4,"PSPC"
 DB 2,"CR",1,3,"PCR"
 DB 3,"TAB",1,4,"PTAB"
 DB 0

; GOTO name
C_GOTO:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_ID
 LD A,E_EXPECT_NAME
 JP NZ,C_ERROR
 CALL C_LABELSYM
 LD A,0C3H
 CALL C_EMIT
 CALL C_EMITREF
 CALL C_NEXT
 JP C_SEMI

; NAME: defines a label here.
C_LABEL:
 CALL C_LABELSYM
 CALL C_SYMFLAGS
 AND SF_DEFINED
 LD A,E_DUP
 JP NZ,C_ERROR
 LD A,SF_DEFINED
 CALL C_SETFLAG
 LD DE,(CV_PC)
 CALL C_SETVALUE
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 POP HL
 CALL C_NEXT                    ; the name
 JP C_NEXT                      ; ':'

; CD_NAME as a label of this function -> HL (created when new).
C_LABELSYM:
 CALL C_FIND
 JR C,C_LABELSYM_NEW
 LD DE,(CV_LOCALMARK)
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR C,C_LABELSYM_NEW            ; a global of that name: the label hides it
 CALL C_SYMKIND
 CP SK_LABEL
 RET Z
 LD A,E_DUP
 JP C_ERROR
C_LABELSYM_NEW:
 LD A,SK_LABEL
 JP C_ADD
