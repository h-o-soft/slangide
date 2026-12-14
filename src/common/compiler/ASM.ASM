; Compiler - the #ASM assembler (PG_COMP3 at MMU5, docs/asm.md).
;
; C_ASMBLOCK (resident) maps this page for an #ASM block and maps the front
; end back afterwards; nothing here calls the front end. A_BLOCK reads the
; block's lines (C_READLINE) up to #END / #ENDIF:
; - in the prescan it registers the labels (SK_ASMLABEL), so SLANG may use
;   a label of a later block, and nothing else;
; - in the code pass it assembles at CV_PC: labels and EQU are defined,
;   instructions come from ASMTAB.inc (tools/asmtable.py), DB DW DS ALIGN
;   and include "file",B are read here.
; An expression whose names are all known is worked out at once. One with
; a name not known yet (a later label, a function not defined yet, a
; runtime name, _HL ...) must be that name +/- a constant: a plain word
; goes on the name's fixup chain, the rest (an added constant, a byte, a
; JR) into the table PG_ASMFIX, which A_FIXUP fills at the end of the code
; pass. Runtime names and _HL .. are only taken as a plain word (the link
; places them). Errors only report (CV_INASM): the line is dropped and the
; next one read.

 INCLUDE "ASMTAB.inc"

A_PTR           EQU A_VARS+0        ; next character of the line (word)
A_SP            EQU A_VARS+2        ; stack at the start of the line (word)
A_LABEL         EQU A_VARS+4        ; this line's label (word), 0: none
A_OP1           EQU A_VARS+6        ; operand 1 (A_OPSIZE bytes)
A_OP2           EQU A_VARS+14       ; operand 2
A_ROW           EQU A_VARS+22       ; the row that matched (word)
A_END           EQU A_VARS+24       ; 1 at #END
A_HANDLE        EQU A_VARS+25       ; include "file",B
A_COUNT         EQU A_VARS+26       ; (word)
A_PFX           EQU A_VARS+28       ; DD / FD for the instruction, 0: none
A_TMP           EQU A_VARS+29       ; (word)
A_REC           EQU A_VARS+32       ; a fixup record (AFIX_SIZE)
A_MODE          EQU A_VARS+42       ; A_FIXTABLE: 0 or 3
A_FNSEEN        EQU A_VARS+43       ; the line names this function or runtime name (word, #MODULE)
A_HILO          EQU A_VARS+45       ; LOW (1) / HIGH (2) of a name not known yet: the value
A_HILO1         EQU A_VARS+46       ;  just read (A_UNARY_OP), and of operands 1 and 2
A_HILO2         EQU A_VARS+47       ; 
A_RTSYM         EQU A_VARS+48       ; A_RTMOVE: the runtime name (word)
A_RTN           EQU A_VARS+50       ;  and the number added (word)
A_OPSIZE        EQU 8
O_CLS           EQU 0               ; operand: class (A_C*)
O_CODE          EQU 1               ; register / condition code
O_PFX           EQU 2               ; 0DDH / 0FDH for IX / IY
O_DISP          EQU 3               ; (IX+d): d
O_VAL           EQU 4               ; value, or the constant added to O_SYM (word)
O_SYM           EQU 6               ; a name not known yet (word), 0: none

A_CNONE         EQU 0
A_CR            EQU 1               ; B C D E H L A (code 0-7)
A_CIND          EQU 2               ; (HL) / (IX+d) / (IY+d) (code 6)
A_CRR           EQU 3               ; BC DE HL SP (code 0-3), IX IY (2 + prefix)
A_CAF           EQU 4
A_CAFX          EQU 5               ; AF'
A_CIMM          EQU 6               ; a value
A_CMEM          EQU 7               ; (value)
A_CMBC          EQU 8
A_CMDE          EQU 9
A_CMSP          EQU 10
A_CMC           EQU 11              ; (C)
A_CI            EQU 12
A_CRREG         EQU 13              ; R
A_CCC           EQU 14              ; NZ Z NC PO PE P M (code 0, 1, 2, 4-7)
A_CF            EQU 15              ; F

AFIX_MAX        EQU 800             ; PG_ASMFIX: count at 0, records from 32
AFIX_BASE       EQU WIN_BASE+0020H
AFIX_SIZE       EQU 10              ; address, symbol, constant, kind, line, source

AE_SYNTAX       EQU 80H
AE_OPERANDS     EQU 81H
AE_EXPR         EQU 82H
AE_RANGE        EQU 83H
AE_FULL         EQU 84H
AE_NOEND        EQU 85H
AE_FILE         EQU 86H
AE_UNSUP        EQU 87H
AE_NAME         EQU 88H
AE_LATER        EQU 89H

A_MESSAGES:                     ; C_REPORT, numbers from 80H
 DB "#ASM: syntax error",0
 DB "#ASM: no such instruction or operands",0
 DB "#ASM: the expression needs names defined before it",0
 DB "#ASM: value out of range",0
 DB "Too many forward references in #ASM",0
 DB "#END missing",0
 DB "#ASM: the file cannot be included",0
 DB "Not supported in #ASM",0
 DB "#ASM: not a name #ASM can use",0
 DB "#ASM: define it before this line",0

; ---------------------------------------------------------------------------
A_BLOCK:
 LD HL,(CV_FUNC)                ; the unit its CALLs are made by (#MODULE)
 LD (CV_ASMUNIT),HL
 XOR A
 LD (A_END),A
 LD (A_HILO),A
 CALL C_LIBBLOCK                ; a built library's unit starts here (the
 JR C,A_BLOCK_LINE              ;  #ASM lines of its text are empty)
 PUSH HL
 LD DE,LI_LAST                  ; a unit with a global label: a scope for
 ADD HL,DE                      ;  the labels after it, that of its last
 CALL C_LIBBYTE                 ;  one (C_LIBNAME looks ".name" of it up as
 LD E,A                         ;  LAST.name: both passes, as A_LABELSYM
 INC HL                         ;  counts). Without one, the scope
 CALL C_LIBBYTE                 ;  goes on
 OR E
 JR Z,A_BLOCK_UNIT
 LD HL,(A_SCOPE)
 INC HL
 LD (A_SCOPE),HL
 EX DE,HL
 CALL C_LIBTAIL
A_BLOCK_UNIT:
 POP HL
 LD A,(CV_PASS)
 CP 2
 CALL Z,A_LIBUNIT               ; (the code pass puts it)
A_BLOCK_LINE:
 CALL C_READLINE
 JR C,A_BLOCK_NOEND
 LD (A_SP),SP
 CALL A_LINE
A_BLOCK_NEXT:                   ; (an error comes back here)
 LD A,(A_END)
 OR A
 JR Z,A_BLOCK_LINE
 LD HL,CD_LINE                  ; the lexer goes on after the #END line
A_BLOCK_EOL:
 LD A,(HL)
 OR A
 JR Z,A_BLOCK_DONE
 INC HL
 JR A_BLOCK_EOL
A_BLOCK_DONE:
 LD (CV_LINEPTR),HL
 RET
A_BLOCK_NOEND:
 LD A,AE_NOEND
 JP C_ERROR

; A = message: report it (code pass) and drop the rest of the line.
A_ERROR:
 CALL C_ERROR
 LD SP,(A_SP)
 JR A_BLOCK_NEXT

; One line in CD_LINE.
A_LINE:
 XOR A
 LD (A_HILO),A
 LD (A_HILO1),A
 LD (A_HILO2),A
 LD HL,0
 LD (A_LABEL),HL
 LD (A_FNSEEN),HL
 LD HL,CD_LINE
 LD (A_PTR),HL
 CALL A_SKIPB
 CP '#'
 JP Z,A_HASH
 CALL A_ISEND
 RET Z
 CALL A_WORD                    ; the first word
 JP C,A_SYNTAX
 CALL A_CH
 CP ':'
 JR Z,A_LINE_COLON
 CALL A_KEYWORD                 ; an instruction or a directive?
 JR NC,A_LINE_OP
 LD A,(CD_LINE)                 ; a label without ':' only at the start of
 CP ' '+1                       ; the line (indented: not an instruction)
 LD A,AE_OPERANDS
 JP C,A_ERROR
 JR A_LINE_LABEL
A_LINE_COLON:
 CALL A_ADV
A_LINE_LABEL:
 CALL A_LABELSYM                ; -> HL = its symbol
 LD (A_LABEL),HL
 CALL A_SKIPB
 CALL A_ISEND
 JR Z,A_LINE_HERE
 CALL A_WORD
 JP C,A_SYNTAX
 CALL A_KEYWORD
 LD B,A
 LD A,AE_OPERANDS               ; not an instruction (a mistyped one is
 JP C,A_ERROR                   ; read as a label without ':')
 LD A,B
 CP 100H-AD_EQU                 ; NAME EQU e: defined by its value
 JP Z,A_EQU
 PUSH AF
 PUSH HL
 CALL A_HERE
 POP HL
 POP AF
 JR A_LINE_OP
A_LINE_HERE:
A_HERE:                         ; the label is here (the code pass)
 LD A,(CV_PASS)
 CP 2
 RET NZ
 LD HL,(A_LABEL)
 LD DE,(CV_PC)
 CALL A_DEFINE
 LD HL,(A_LABEL)                ; for the #MODULE checks
 CALL C_FLOATOP
 DB FOP_ASMLABEL
 RET
; A = keyword (0FFH - directive, or a mnemonic: HL = its rows)
A_LINE_OP:
 LD B,A
 LD A,(CV_PASS)                 ; the prescan wants the labels only
 CP 2
 RET NZ
 LD A,B
 CP 0E0H
 JP C,A_INSTR
 CPL                            ; directive number (1 = DB)
 INC A
 JP A_DIRECTIVE

; '#' at the start of a line: #END / #ENDIF end the block.
A_HASH:
 CALL A_ADV
 LD HL,(A_PTR)
 LD DE,C_DIRECTIVES
 CALL C_PPWORD                  ; 6 #ENDIF, 7 #END
 CP 6
 JR Z,A_HASH_END
 CP 7
 JP NZ,A_UNSUP                  ; #IF, #INCLUDE ... in a block
A_HASH_END:
 LD A,1
 LD (A_END),A
 RET

; ---------------------------------------------------------------------------
; Characters of the line.
A_CH:
 LD HL,(A_PTR)
 LD A,(HL)
 RET
A_ADV:
 LD HL,(A_PTR)
 INC HL
 LD (A_PTR),HL
 RET
; Skip blanks -> A = the next character.
A_SKIPB:
 CALL A_CH
 CP ' '
 JR Z,A_SKIPB_NEXT
 CP 9
 RET NZ
A_SKIPB_NEXT:
 CALL A_ADV
 JR A_SKIPB
; A = character: Z at the end of the line (0 or ';').
A_ISEND:
 OR A
 RET Z
 CP ';'
 RET
A_EXPECTEND:
 CALL A_SKIPB
 CALL A_ISEND
 RET Z
A_SYNTAX:
 LD A,AE_SYNTAX
 JP A_ERROR

; A name at A_PTR -> CD_NAME (length, upper case, NUL); a local name
; (.x) becomes '.', the scope (2 bytes), X. CF when no name starts here.
A_WORD:
 CALL A_SKIPB
 LD DE,CD_NAME+1
 LD B,0
 CP '.'
 JR NZ,A_WORD_FIRST
 LD (DE),A
 INC DE
 LD HL,(A_SCOPE)                ; 7 bits a byte, bit 7 on: never 0
 LD A,L
 OR 80H
 LD (DE),A
 INC DE
 ADD HL,HL
 LD A,H
 OR 80H
 LD (DE),A
 INC DE
 LD B,3
 CALL A_ADV
 CALL A_CH
A_WORD_FIRST:
 CALL C_ISALPHA
 CCF
 RET C
A_WORD_NEXT:
 CALL A_CH
 CALL C_ISALNUM
 JR NC,A_WORD_END
 CALL C_UPPER
 LD C,A
 LD A,B
 CP L_NAME
 JR NC,A_WORD_SKIP              ; too long: the rest is dropped
 LD A,C
 LD (DE),A
 INC DE
 INC B
A_WORD_SKIP:
 CALL A_ADV
 JR A_WORD_NEXT
A_WORD_END:
 XOR A
 LD (DE),A
 LD A,B
 LD (CD_NAME),A
 OR A                           ; NC
 RET

; CD_NAME a keyword? -> NC: A = 0 for a mnemonic (HL = its row count) or
; 100H - directive number; CF when it is neither.
A_KEYWORD:
 LD HL,A_DIRS
 LD C,0FFH
A_KEYWORD_DIR:
 LD A,(HL)
 OR A
 JR Z,A_KEYWORD_MN
 CALL A_NAMEIS
 LD A,C
 RET Z
 DEC C
 JR A_KEYWORD_DIR
A_KEYWORD_MN:
 LD HL,A_MNEMONICS
A_KEYWORD_MNNEXT:
 LD A,(HL)
 OR A
 SCF
 RET Z
 CALL A_NAMEIS                  ; HL after the name: the row count
 LD A,0
 RET Z
 LD A,(HL)                      ; skip the rows
 INC HL
 ADD A,A
 ADD A,A
 ADD A,L
 LD L,A
 JR NC,A_KEYWORD_MNNEXT
 INC H
 JR A_KEYWORD_MNNEXT
; HL = length, chars: Z when it is CD_NAME; HL after it either way.
A_NAMEIS:
 LD DE,CD_NAME
 LD B,(HL)
 INC B
 XOR A                          ; Z so far
A_NAMEIS_NEXT:
 PUSH AF
 LD A,(DE)
 CP (HL)
 JR Z,A_NAMEIS_SAME
 POP AF
 OR 1                           ; NZ
 PUSH AF
A_NAMEIS_SAME:
 POP AF
 INC HL
 INC DE
 DJNZ A_NAMEIS_NEXT
 RET
AD_DB           EQU 1
AD_DW           EQU 3
AD_DS           EQU 5
AD_ALIGN        EQU 7
AD_EQU          EQU 8
AD_INCLUDE      EQU 9
A_DIRS:                         ; in this order (directive number = position)
 DB 2,"DB",4,"DEFB",2,"DW",4,"DEFW",2,"DS",4,"DEFS",5,"ALIGN",3,"EQU",7,"INCLUDE"
 DB 3,"ORG",5,"MACRO",4,"ENDM",4,"REPT",4,"ENDR",2,"IF",5,"ENDIF",4,"ELSE",4,"DEFL",0

; ---------------------------------------------------------------------------
; Labels. CD_NAME -> HL = its SK_ASMLABEL symbol: the prescan adds it (a
; global label starts a new scope for .local ones), the code pass finds it.
A_LABELSYM:
 LD A,(CD_NAME+1)
 CP '.'
 JR Z,A_LABELSYM_FIND
 LD HL,(A_SCOPE)
 INC HL
 LD (A_SCOPE),HL
A_LABELSYM_FIND:
 CALL C_FIND
 JR NC,A_LABELSYM_OLD
 LD A,(CV_PASS)
 CP 1
 LD A,E_UNDEF                   ; (the prescan registered every label)
 JP NZ,A_ERROR
 LD A,SK_ASMLABEL
 CALL C_ADD
 LD A,(CD_NAME+1)               ; a plain label: the scope it starts, at
 CP '.'                         ;  S_COUNT (Name.local: A_PRIMARY_NAME)
 RET Z
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD DE,(A_SCOPE)
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 RET
A_LABELSYM_OLD:
 CALL C_SYMKIND
 CP SK_ASMLABEL
 RET Z
 LD A,E_DUP
 JP A_ERROR

; HL = label symbol, DE = its value (the code pass).
A_DEFINE:
 CALL C_SYMFLAGS
 AND SF_DEFINED
 LD A,E_DUP
 JP NZ,A_ERROR
 JP C_DEFINEAT

; NAME EQU e: e must be known now.
A_EQU:
 LD A,(CV_PASS)
 CP 2
 RET NZ
 CALL A_EXPR
 CALL A_KNOWN
 PUSH HL
 CALL A_EXPECTEND
 POP DE
 LD HL,(A_LABEL)
 CALL A_DEFINE
 LD HL,(A_FNSEEN)               ; NAME EQU f: NAME "calls" f (the
 LD A,H                         ; #MODULE checks)
 OR L
 RET Z
 LD DE,(A_LABEL)
 CALL C_FLOATOP
 DB FOP_CALLBY
 RET

; DE = symbol of an expression's value: it must be 0 (all names known).
A_KNOWN:
 LD A,D
 OR E
 RET Z
 LD A,AE_LATER
 JP A_ERROR

; ---------------------------------------------------------------------------
; Directives (A = number).
A_DIRECTIVE:
 CP AD_DB+2
 JP C,A_DB
 CP AD_DW+2
 JR C,A_DW
 CP AD_DS+2
 JR C,A_DS
 CP AD_ALIGN
 JR Z,A_ALIGN
 CP AD_INCLUDE
 JP Z,A_INCLUDE
 CP AD_EQU
 JP NZ,A_UNSUP
 JP A_SYNTAX                    ; EQU without a label
A_UNSUP:
 LD A,AE_UNSUP
 JP A_ERROR

; DW e {, e}
A_DW:
 XOR A
 LD (A_HILO),A
 CALL A_EXPR
 CALL A_EMITWORD
 CALL A_SKIPB
 CP ','
 JP NZ,A_EXPECTEND
 CALL A_ADV
 JR A_DW

; DS n [, fill] (0FFH, as AILZ80ASM)
A_DS:
 CALL A_EXPR
 CALL A_KNOWN
 PUSH HL
 LD C,0FFH
 CALL A_SKIPB
 CP ','
 JR NZ,A_DS_FILL
 CALL A_ADV
 CALL A_EXPR
 CALL A_KNOWN
 LD C,L
A_DS_FILL:
 CALL A_EXPECTEND
 POP HL
A_DS_NEXT:
 LD A,H
 OR L
 RET Z
 LD A,C
 CALL C_EMIT
 DEC HL
 JR A_DS_NEXT

; ALIGN n: 0FFH up to a multiple of n (as AILZ80ASM)
A_ALIGN:
 CALL A_EXPR
 CALL A_KNOWN
 LD A,H
 OR L
 JP Z,A_RANGE
 PUSH HL
 CALL A_EXPECTEND
 POP DE
A_ALIGN_NEXT:
 LD HL,(CV_PC)
 PUSH DE
 CALL C_DIV16                   ; DE = PC mod n
 LD A,D
 OR E
 POP DE
 RET Z
 LD A,0FFH
 CALL C_EMIT
 JR A_ALIGN_NEXT

; DB item {, item}: "text" or a byte
A_DB:
 CALL A_SKIPB
 CP '"'
 JR NZ,A_DB_VALUE
 CALL A_ADV
A_DB_TEXT:
 CALL A_CH
 OR A
 JP Z,A_SYNTAX
 CALL A_ADV
 CP '"'
 JR Z,A_DB_SEP
 CALL C_EMIT
 JR A_DB_TEXT
A_DB_VALUE:
 XOR A
 LD (A_HILO),A
 CALL A_EXPR
 CALL A_EMITBYTE
A_DB_SEP:
 CALL A_SKIPB
 CP ','
 JP NZ,A_EXPECTEND
 CALL A_ADV
 JR A_DB

; include "file",B: the file's bytes here (from the folder the NEX started
; in, as #INCLUDE). Only inside U4..U7 below RT_BASE.
A_INCLUDE:
 CALL A_SKIPB
 CP '"'
 JP NZ,A_SYNTAX
 CALL A_ADV
 LD DE,CD_STR
A_INCLUDE_NAME:
 CALL A_CH
 OR A
 JP Z,A_SYNTAX
 CALL A_ADV
 CP '"'
 JR Z,A_INCLUDE_NAMED
 LD (DE),A
 INC DE
 JR A_INCLUDE_NAME
A_INCLUDE_NAMED:
 XOR A
 LD (DE),A
 CALL A_SKIPB
 CP ','
 JP NZ,A_UNSUP                  ; a source include: not in #ASM
 CALL A_ADV
 CALL A_WORD
 JP C,A_SYNTAX
 LD A,(CD_NAME)
 DEC A
 JP NZ,A_UNSUP
 LD A,(CD_NAME+1)
 CP 'B'
 JP NZ,A_UNSUP
 CALL A_EXPECTEND
 LD HL,CD_STR
 CALL C_FLOATOP                 ; SOURCE.MAP: no disk map this time
 DB FOP_NOTMAP
 LD B,FA_READ
 CALL K_FOPEN
 JP C,A_INCLUDE_FAIL
 LD (A_HANDLE),A
A_INCLUDE_READ:
 LD A,(CV_MAPWIN)               ; in a #MODULE: into its page
 OR A
 JR NZ,A_INCLUDE_MOD
 LD HL,(CV_PC)                  ; room: to the end of the page, below the limit
 LD A,(CV_TGMIN+1)
 DEC A
 CP H
 JP NC,A_INCLUDE_CLOSEFULL
 LD DE,(CV_TGLIMIT)
 EX DE,HL
 OR A
 SBC HL,DE
 JP C,A_INCLUDE_CLOSEFULL
 JR Z,A_INCLUDE_LAST
 PUSH HL                        ; to RT_BASE
 LD A,D
 AND 01FH
 LD H,A
 LD L,E                         ; offset in the page
 PUSH HL
 LD HL,02000H
 POP BC
 PUSH BC
 OR A
 SBC HL,BC                      ; to the end of the page
 POP BC                         ; offset
 EX DE,HL                       ; DE = to the page end, HL = PC
 EX (SP),HL                     ; HL = to RT_BASE, (SP) = PC
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR C,A_INCLUDE_COUNT
 EX DE,HL                       ; the page end comes first
A_INCLUDE_COUNT:                ; HL = count
 EX (SP),HL                     ; HL = PC, (SP) = count
 INCLUDE "host/chost_incpage.inc"
 LD H,B
 LD L,C
 POP BC
 PUSH BC
 LD A,(A_HANDLE)
 CALL K_FREAD
A_INCLUDE_GOT:
 POP HL                         ; requested
 JR C,A_INCLUDE_CLOSEFAIL
 PUSH HL
 LD HL,(CV_PC)
 ADD HL,BC
 LD (CV_PC),HL
 POP HL
 OR A
 SBC HL,BC
 JR Z,A_INCLUDE_READ            ; a full chunk: there may be more
 JR A_INCLUDE_CLOSE
A_INCLUDE_MOD:                  ; A = the window + 1 (2: a module not written)
 CP 2
 JR Z,A_INCLUDE_CLOSEFULL
 DEC A
 ADD A,020H
 LD H,A
 LD L,0                         ; HL = the window's end (its page's end)
 LD DE,(CV_PC)
 OR A
 SBC HL,DE                      ; room
 JR C,A_INCLUDE_CLOSEFULL
 JR Z,A_INCLUDE_LAST
 PUSH HL
 LD A,D
 AND 01FH
 LD H,A
 LD L,E                         ; the offset in the page
 LD E,PG_RAW
 POP BC
 PUSH BC
 LD A,(A_HANDLE)
 CALL K_FREAD
 JR A_INCLUDE_GOT
A_INCLUDE_LAST:                 ; at RT_BASE: nothing more may come
 LD A,(A_HANDLE)
 LD E,PG_DATA
 LD HL,0
 LD BC,1
 CALL K_FREAD
 JR C,A_INCLUDE_CLOSEFAIL
 LD A,B
 OR C
 JR NZ,A_INCLUDE_CLOSEFULL
A_INCLUDE_CLOSE:
 LD A,(A_HANDLE)
 JP K_FCLOSE
A_INCLUDE_CLOSEFULL:
 LD A,(A_HANDLE)
 CALL K_FCLOSE
A_INCLUDE_FULL:
 LD A,E_CODEFULL
 JP A_ERROR
A_INCLUDE_CLOSEFAIL:
 LD A,(A_HANDLE)
 CALL K_FCLOSE
A_INCLUDE_FAIL:
 LD A,AE_FILE
 JP A_ERROR

; ---------------------------------------------------------------------------
; Emitting values. HL = value or the constant added, DE = symbol (0: known).
A_EMITBYTE:
 LD A,D
 OR E
 JR NZ,A_EMITBYTE_LATER
 CALL A_BYTEOK
 LD A,L
 JP C_EMIT
A_EMITBYTE_LATER:
 LD A,1
 JR A_FIXREC
A_EMITWORD:
 LD A,D
 OR E
 JP Z,C_EMITW
 LD A,(A_HILO)                  ; HIGH / LOW of a later name: a byte only
 OR A
 JP NZ,A_COMBINE_BAD
 LD A,D
 PUSH HL
 EX DE,HL
 CALL C_SYMKIND
 EX DE,HL
 CP SK_RUNTIME
 JR Z,A_EMITWORD_LINK
 CP SK_REGVAR
 JR Z,A_EMITWORD_LINK
 POP HL                         ; a label or a function
 LD A,H
 OR L
 JR NZ,A_EMITWORD_TABLE
 EX DE,HL                       ; a plain name: its chain
 JP C_EMITREF
A_EMITWORD_LINK:                ; placed by the link: its chain, and the
 POP HL                         ; constant added after the link
 LD A,H
 OR L
 JR Z,A_EMITWORD_REF
 PUSH DE
 LD A,3
 CALL A_FIXREC
 POP DE
A_EMITWORD_REF:
 EX DE,HL
 JP C_EMITREF
A_EMITWORD_TABLE:
 XOR A
; A = kind (0 word, 1 byte, 2 relative, 3 a constant added to the word the
; link fills): record a later fill at CV_PC and emit room for it (not for
; 3). Only labels and functions wait for kinds 0-2.
A_FIXREC:
 CP 3
 JR Z,A_FIXREC_OK
 PUSH AF
 EX DE,HL
 CALL C_SYMKIND
 EX DE,HL
 CP SK_ASMLABEL
 JR Z,A_FIXREC_KNOWN
 CP SK_ALIAS
 JR Z,A_FIXREC_KNOWN
 CP SK_GVAR                     ; a CONST [list] not placed yet (the
 JR Z,A_FIXREC_KNOWN            ;  code pass makes it SF_DEFINED; _V_x
 CP SK_FUNC                     ;  at a #ASM label: A_FIXUP_SYM, before the
 LD A,AE_EXPR                   ;  table)
 JP NZ,A_ERROR
A_FIXREC_KNOWN:
 POP AF
A_FIXREC_OK:
 LD B,A
 LD A,(A_HILO)                  ; (the record: FLOAT.ASM F_FIXREC; the code
 LD C,A                         ;  pass writes kind 3 too)
 LD A,B
 CALL C_FLOATOP
 DB FOP_FIXREC
 LD A,AE_FULL
 JP C,A_ERROR
 LD A,B
 CP 3
 RET Z
 XOR A                          ; room: a byte, a word for kind 0
 CALL C_EMIT
 DEC B
 RET P
 XOR A
 JP C_EMIT

; HL = value for a byte: 0..255, or -256..-1.
A_BYTEOK:
 LD A,H
 OR A
 RET Z
 INC A
 RET Z
A_RANGE:
 LD A,AE_RANGE
 JP A_ERROR

; ---------------------------------------------------------------------------
; Expressions (as AILZ80ASM, in 16 bits): | ^ & << >> + - * / % and unary
; - + ~ ! LOW HIGH, ( ), numbers, 'c', $ (here), %binary, names.
; -> HL = value (or the constant added to the name), DE = a name not known
; yet, 0 when the value is known.
A_EXPR:
 LD HL,A_OPS_OR
A_LEVEL:                        ; HL = this level's operators
 PUSH HL
 LD DE,6                        ; the next level's table follows
 ADD HL,DE
 LD A,(HL)
 OR A
 JR Z,A_LEVEL_UNARY
 CALL A_LEVEL
 JR A_LEVEL_HAVE
A_LEVEL_UNARY:
 CALL A_UNARY
A_LEVEL_HAVE:                   ; HL, DE = left; (SP) = this level
A_LEVEL_LOOP:
 EX (SP),HL                     ; HL = operators, (SP) = left value
 PUSH HL
 PUSH DE
 CALL A_SKIPB
 POP DE
 POP HL
 CALL A_FINDOP                  ; -> NC: C = OP_*
 JR C,A_LEVEL_END
 PUSH HL                        ; operators
 PUSH DE                        ; left symbol
 PUSH BC                        ; op
 LD DE,6
 ADD HL,DE
 LD A,(HL)
 OR A
 JR Z,A_LEVEL_RUNARY
 CALL A_LEVEL
 JR A_LEVEL_RHAVE
A_LEVEL_RUNARY:
 CALL A_UNARY
A_LEVEL_RHAVE:                  ; HL, DE = right
 POP BC
 EX (SP),HL                     ; HL = left symbol, (SP) = right value
 EX DE,HL                       ; DE = left symbol, HL = right symbol
 PUSH HL                        ; right symbol
 LD HL,6
 ADD HL,SP
 LD A,(HL)                      ; left value at (SP+6)
 INC HL
 LD H,(HL)
 LD L,A
 CALL A_COMBINE                 ; -> HL, DE
 POP BC                         ; (dropped: right symbol)
 POP BC                         ; right value
 POP BC                         ; operators
 INC SP                         ; (dropped: the old left value)
 INC SP
 PUSH BC
 JR A_LEVEL_LOOP
A_LEVEL_END:
 POP HL                         ; left value
 RET

; HL = operator table (3 pairs: character, op; op bit 7: the character
; doubled, as <<): the operator at A_PTR -> NC, C = op, consumed. Keeps DE,
; HL.
A_FINDOP:
 PUSH DE
 PUSH HL
 LD DE,(A_PTR)
 LD B,3
A_FINDOP_NEXT:
 LD A,(HL)
 OR A
 JR Z,A_FINDOP_NONE
 INC HL
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,A_FINDOP_SKIP
 LD C,(HL)
 BIT 7,C
 JR Z,A_FINDOP_HIT
 INC DE                         ; doubled?
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR Z,A_FINDOP_HIT2
 DEC DE
A_FINDOP_SKIP:
 INC HL
 DJNZ A_FINDOP_NEXT
A_FINDOP_NONE:
 POP HL
 POP DE
 SCF
 RET
A_FINDOP_HIT2:
 RES 7,C
A_FINDOP_HIT:
 INC DE
 LD (A_PTR),DE
 POP HL
 POP DE
 OR A
 RET
; Operator levels, low to high: (char, op) x 3, 0 ends a level's list early;
; a level whose next table starts with 0 is the last before unary.
A_OPS_OR:    DB '|',OP_OR,0,0,0,0
A_OPS_XOR:   DB '^',OP_XOR,0,0,0,0
A_OPS_AND:   DB '&',OP_AND,0,0,0,0
A_OPS_SHIFT: DB '<',080H+OP_SHL,'>',080H+OP_SHR,0,0
A_OPS_ADD:   DB '+',OP_ADD,'-',OP_SUB,0,0
A_OPS_MUL:   DB '*',OP_MUL,'/',OP_SDIV,'%',OP_SMOD
             DB 0,0,0,0,0,0

; Left HL (symbol DE), right (SP+4) (symbol in the caller's HL before EX):
; called with DE = left symbol, (SP+2) = right symbol, HL = left value,
; right value at (SP+4). C = op. -> HL = value, DE = symbol.
A_COMBINE:
 PUSH HL
 LD HL,4
 ADD HL,SP
 LD A,(HL)                      ; right symbol
 INC HL
 OR (HL)
 LD B,A                         ; B <> 0: the right has a name
 INC HL
 LD A,(HL)
 INC HL
 LD H,(HL)
 LD L,A                         ; HL = right value
 EX (SP),HL                     ; HL = left value, (SP) = right value
 LD A,D
 OR E
 JR NZ,A_COMBINE_LEFTNAME
 LD A,B
 OR A
 JR NZ,A_COMBINE_RIGHTNAME
 POP DE                         ; both known
 CALL C_FOLD
 LD DE,0
 RET
A_COMBINE_LEFTNAME:             ; name +/- known
 LD A,(A_HILO)                  ; (not HIGH / LOW of it)
 OR A
 JP NZ,A_COMBINE_BAD
 LD A,B
 OR A
 JP NZ,A_COMBINE_BAD
 LD A,C
 CP OP_ADD
 JR Z,A_COMBINE_LEFTOK
 CP OP_SUB
 JR NZ,A_COMBINE_BAD
A_COMBINE_LEFTOK:
 EX (SP),HL                     ; HL = right value, (SP) = left value
 EX DE,HL                       ; DE = right value, HL = symbol
 EX (SP),HL                     ; HL = left value, (SP) = symbol
 CALL C_FOLD
 POP DE
 RET
A_COMBINE_RIGHTNAME:            ; known + name
 LD A,(A_HILO)
 OR A
 JP NZ,A_COMBINE_BAD
 LD A,C
 CP OP_ADD
 JR NZ,A_COMBINE_BAD
 POP DE                         ; right value
 ADD HL,DE
 PUSH HL
 LD HL,4                        ; the right symbol (past the return)
 ADD HL,SP
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 RET
A_COMBINE_BAD:
 LD A,AE_EXPR
 JP A_ERROR

; Unary operators and primaries. Every nesting ( and unary ) comes here:
; stop before the stack reaches the compiler's data.
A_UNARY:
 CALL C_DEPTH
 CALL A_SKIPB
 CP '-'
 JR Z,A_UNARY_NEG
 CP '+'
 JR Z,A_UNARY_PLUS
 CP '~'
 JR Z,A_UNARY_CPL
 CP '!'
 JR Z,A_UNARY_CPL
 CALL C_ISALPHA                 ; LOW / HIGH
 JR NC,A_PRIMARY
 LD HL,(A_PTR)
 LD DE,A_LOWHIGH
 CALL C_PPWORD                  ; 1 LOW, 2 HIGH
 OR A
 JR NZ,A_UNARY_PART
 CALL A_CH
 JR A_PRIMARY
A_UNARY_PART:
 PUSH AF
 LD A,(HL)                      ; HIGH.x / LOW.x: the label HIGH's .x, a name
 CP '.'                         ;  (HIGH .x: the operator)
 JR NZ,A_UNARY_OP
 INC HL
 LD A,(HL)
 DEC HL
 CALL C_ISALPHA
 JR NC,A_UNARY_OP
 POP AF
 CALL A_CH
 JR A_PRIMARY
A_UNARY_OP:
 POP AF
 LD (A_PTR),HL
 PUSH AF
 CALL A_UNARY
 LD A,D
 OR E
 JR NZ,A_UNARY_LATER
 POP AF
 DEC A
 JR NZ,A_UNARY_HIGH
 LD H,0
 RET
A_UNARY_LATER:                  ; a name not known yet: its byte filled
 LD A,(A_HILO)                  ;  later (as AILZ80ASM),
 OR A                           ;  as the whole of a byte operand only
 JP NZ,A_COMBINE_BAD            ;  (A_COMBINE, A_EMITWORD, A_FIXREC)
 POP AF
 LD (A_HILO),A                  ; 1 LOW, 2 HIGH; HL = + n, DE = the name
 RET
A_UNARY_HIGH:
 LD L,H
 LD H,0
 RET
A_LOWHIGH: DB 3,"LOW",4,"HIGH",0
A_UNARY_PLUS:
 CALL A_ADV
 JR A_UNARY
A_UNARY_NEG:
 CALL A_ADV
 CALL A_UNARY
 CALL A_KNOWN
 JP C_NEGHL
A_UNARY_CPL:
 CALL A_ADV
 CALL A_UNARY
 CALL A_KNOWN
 LD A,H
 CPL
 LD H,A
 LD A,L
 CPL
 LD L,A
 RET

A_PRIMARY:
 CP '('
 JR NZ,A_PRIMARY_1
 CALL A_ADV
 CALL A_EXPR
 PUSH HL
 PUSH DE
 CALL A_SKIPB
 CP ')'
 JP NZ,A_SYNTAX
 CALL A_ADV
 POP DE
 POP HL
 RET
A_PRIMARY_1:
 CP '%'                         ; %binary
 JR NZ,A_PRIMARY_2
 CALL A_ADV
 LD DE,0
A_PRIMARY_BIN:
 CALL A_CH
 SUB '0'
 CP 2
 JR NC,A_PRIMARY_BINEND
 CALL A_ADV
 EX DE,HL
 ADD HL,HL
 OR L
 LD L,A
 EX DE,HL
 JR A_PRIMARY_BIN
A_PRIMARY_BINEND:
 EX DE,HL
 LD DE,0
 RET
A_PRIMARY_2:
 CP '$'                         ; $ alone: here
 JR NZ,A_PRIMARY_3
 LD HL,(A_PTR)
 INC HL
 LD A,(HL)
 CALL C_HEXDIGIT
 LD A,'$'
 JR NC,A_PRIMARY_NUM
 CALL A_ADV
 LD HL,(CV_PC)
 LD DE,0
 RET
A_PRIMARY_3:
 CP '.'
 JP Z,A_PRIMARY_NAME
 CALL C_ISALPHA
 JP C,A_PRIMARY_NAME
 CALL C_ISDIGIT
 JR C,A_PRIMARY_NUM
 CP 27H                         ; 'c'
 JP NZ,A_SYNTAX
 CALL A_ADV
 CALL A_CH
 OR A
 JP Z,A_SYNTAX
 LD L,A
 LD H,0
 PUSH HL
 CALL A_ADV
 CALL A_CH
 CP 27H
 JP NZ,A_SYNTAX
 CALL A_ADV
 POP HL
 LD DE,0
 RET
; A number: 123, 0FFH, 1010B, 0b1010, $FF, 0xFF (and %101 above).
A_PRIMARY_NUM:
 LD HL,(A_PTR)
 LD A,(HL)
 CP '$'
 JR Z,A_NUM_PREFIX
 CP '0'
 JR NZ,A_NUM_RUN
 INC HL
 LD A,(HL)
 CALL C_UPPER
 CP 'X'
 JR NZ,A_NUM_RUN
A_NUM_PREFIX:                   ; HL at the character before the digits
 INC HL
 LD D,H
 LD E,L
A_NUM_HEXSCAN:
 LD A,(HL)
 CALL C_HEXDIGIT
 JR C,A_NUM_HEXEND
 INC HL
 JR A_NUM_HEXSCAN
A_NUM_HEXEND:
 LD (A_TMP),HL
 LD (A_PTR),HL
 LD C,16
 JR A_DIGITS
A_NUM_RUN:                      ; digits and letters: H at the end is hex
 LD HL,(A_PTR)
 LD D,H
 LD E,L
A_NUM_SCAN:
 LD A,(HL)
 CALL C_ISALNUM
 JR NC,A_NUM_SCANNED
 INC HL
 JR A_NUM_SCAN
A_NUM_SCANNED:
 LD (A_PTR),HL
 DEC HL
 LD A,(HL)
 CALL C_UPPER
 LD C,16
 CP 'H'
 JR Z,A_NUM_END
 CALL A_NUM_0B
 RET NC
 LD A,(HL)                      ; (the last character again)
 CALL C_UPPER
 LD C,2                         ; 1010B
 CP 'B'
 JR Z,A_NUM_END
 INC HL
 LD C,10
A_NUM_END:
 LD (A_TMP),HL
; DE = first digit, (A_TMP) = after the last, C = base -> HL, DE = 0.
A_DIGITS:
 LD HL,0
A_DIGITS_NEXT:
 PUSH HL
 LD HL,(A_TMP)
 OR A
 SBC HL,DE
 POP HL
 JR Z,A_DIGITS_END
 LD A,(DE)
 CALL C_HEXDIGIT
 JP C,A_SYNTAX
 CP C
 JP NC,A_SYNTAX
 INC DE
 PUSH DE
 PUSH AF
 LD E,C
 LD D,0
 CALL C_MUL16
 POP AF
 LD E,A
 LD D,0
 ADD HL,DE
 POP DE
 JR A_DIGITS_NEXT
A_DIGITS_END:
 LD DE,0
 RET
; DE = a number's first character, HL = its last (not H or h). A binary
; number 0b0101 -> NC, HL = its value, DE = 0; anything else -> CF, DE and
; HL kept. As AILZ80ASM: the number is "0b" or "0B" and at least one more
; character; "_" is skipped; a character other than 0, 1 or "_" is
; A_SYNTAX. Not binary here: one ending in H (0b1H is B1H, the caller's
; hexadecimal), and "0b" alone (0 with the B suffix, the caller's).
A_NUM_0B:
 LD A,(DE)
 CP '0'
 SCF
 RET NZ
 PUSH DE
 INC DE
 LD A,(DE)
 CALL C_UPPER
 CP 'B'
 JR NZ,A_NUM_0B_NOT
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR Z,A_NUM_0B_NOT              ; "0b" alone
 INC HL
 LD (A_TMP),HL                  ; after the last
 POP AF                         ; (the first character's place)
 LD HL,0
A_NUM_0B_NEXT:
 INC DE
 PUSH HL
 LD HL,(A_TMP)
 OR A
 SBC HL,DE
 POP HL
 JR Z,A_DIGITS_END
 LD A,(DE)
 CP '_'
 JR Z,A_NUM_0B_NEXT
 SUB '0'
 CP 2
 JP NC,A_SYNTAX
 ADD HL,HL
 OR L
 LD L,A
 JR A_NUM_0B_NEXT
A_NUM_0B_NOT:
 POP DE
 SCF
 RET
A_PRIMARY_NAME:
 CALL A_WORD
 LD A,(CD_NAME+1)               ; Name.local (AILZ80ASM): the local label
 CP '.'                         ;  of the scope the #ASM label Name started
 JP Z,A_NAMEVAL                 ;  (its S_COUNT: A_LABELSYM); the same
 CALL A_CH                      ;  name as A_WORD makes for .local there
 CP '.'
 JP NZ,A_NAMEVAL
 INC HL
 LD A,(HL)
 CALL C_ISALPHA
 JP NC,A_NAMEVAL
 CALL A_FINDGLOBAL              ; (past the function's own names: a #ASM
 JP C,A_NAMEVAL_UNDEF           ;  label is global)
 CALL C_SYMKIND
 CP SK_ASMLABEL
 JP NZ,A_NAMEVAL_BAD
 CALL C_SYMFLAGS
 AND SF_LIBNAME
 JR NZ,A_PRIMARY_LIBLOCAL
 LD DE,S_COUNT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD HL,(A_SCOPE)
 PUSH HL
 LD (A_SCOPE),DE
 CALL A_WORD                    ; .local, in that scope
 POP HL
 LD (A_SCOPE),HL
 JP A_NAMEVAL

A_PRIMARY_LIBLOCAL:             ; a built library's label: its local
 CALL C_LIBLASTOF               ;  labels are named Name.local in its table
 JR C,A_PRIMARY_LIBNAMED        ; ; a unit's last label's are
 PUSH DE                        ;  of the scope it leaves (".x" there:
 CALL A_WORD                    ;  defined later too): ".x", then
 POP HL                         ;  that scope's 2 bytes
 LD (CD_NAME+2),HL
 JP A_NAMEVAL
A_PRIMARY_LIBNAMED:
 LD HL,CD_NAME
 LD E,(HL)
 LD B,E
 LD D,0
 ADD HL,DE
 INC HL
 EX DE,HL                       ; DE = after the name, B = its length
 LD A,'.'
A_PRIMARY_LIBPUT:
 LD C,A
 LD A,B
 CP L_NAME
 JP NC,A_NAMEVAL_BAD            ; (longer than a name: no such label)
 LD A,C
 LD (DE),A
 INC DE
 INC B
 CALL A_ADV                     ; past '.', then each letter or digit
 CALL A_CH
 CALL C_ISALNUM
 JR NC,A_PRIMARY_LIBEND
 CALL C_UPPER
 JR A_PRIMARY_LIBPUT
A_PRIMARY_LIBEND:
 XOR A
 LD (DE),A
 LD A,B
 LD (CD_NAME),A
 JP A_NAMEVAL

; CD_NAME in an expression -> HL = value, DE = 0; or HL = 0, DE = the name
; when it is not known yet.
A_NAMEVAL:
 CALL C_FIND
 JR C,A_NAMEVAL_OTHER
 CALL C_SYMKIND
 CP SK_ASMLABEL
 JR Z,A_NAMEVAL_LABEL
 CP SK_CONST
 JR Z,A_NAMEVAL_VALUE
 CP SK_ALIAS                      ; CONST x = label: as a later label
 JR Z,A_NAMEVAL_LABEL
 CP SK_FUNC
 JP NZ,A_NAMEVAL_BAD
 LD A,SF_USED
 CALL C_SETFLAG
A_NAMEVAL_LABEL:
 LD (A_FNSEEN),HL               ; CALL name: for the #MODULE checks
A_NAMEVAL_DEF:                  ; known once defined
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR NZ,A_NAMEVAL_VALUE
 EX DE,HL
 LD HL,0
 RET
A_NAMEVAL_VALUE:
 CALL C_SYMVALUE
 EX DE,HL
 LD DE,0
 RET
A_NAMEVAL_OTHER:                ; _V_x, _LBL_x, _BC .., a runtime name
 LD HL,A_PREFIXES
 CALL A_PREFIX                  ; -> A = 1 _V_, 2 _LBL_, 0 none; CD_NAME without it
 DEC A
 JR Z,A_NAMEVAL_VAR
 DEC A
 JP Z,A_NAMEVAL_LBL
 ; _BC .. _SP, _A, _CARRY, _ZERO: the register variables ^BC ..
 LD A,(CD_NAME+1)
 CP '_'
 JR NZ,A_NAMEVAL_RT
 LD A,'^'
 LD (CD_NAME+1),A
 CALL C_FIND
 JR C,A_NAMEVAL_RTBACK
 CALL C_SYMKIND
 CP SK_REGVAR
 JR NZ,A_NAMEVAL_RTBACK
 EX DE,HL
 LD HL,0
 RET
A_NAMEVAL_RTBACK:
 LD A,'_'
 LD (CD_NAME+1),A
A_NAMEVAL_RT:                   ; a runtime entry point
 LD HL,CD_NAME
 LD DE,CD_RTNAME
 LD BC,L_NAME+2
 LDIR
 LD HL,CD_RTNAME
 CALL C_SLBLOOKUP
 JR C,A_NAMEVAL_UNDEF
 LD A,(CV_SLBFLAGS)
 AND SLB_ENTRY
 JR Z,A_NAMEVAL_UNDEF
 LD HL,CD_RTNAME
 CALL C_RTSYM
 LD (A_FNSEEN),HL
 EX DE,HL
 LD HL,0
 RET
A_NAMEVAL_UNDEF:
 LD A,E_UNDEF
 JP A_ERROR
A_NAMEVAL_VAR:                  ; _V_x: a global declared before (not the
 CALL A_FINDGLOBAL              ; function's own x)
 JR C,A_NAMEVAL_STATIC
A_NAMEVAL_VARFOUND:
 CALL C_SYMKIND
 CP SK_GVAR
 JR NZ,A_NAMEVAL_BAD
 CALL C_SYMFLAGS
 AND SF_DEFER
 JR Z,A_NAMEVAL_VALUE
 CALL C_SYMFLAGS                ; a CONST [list] placed: its own value
 RLA                            ;  (SF_DEFINED; DATA.ASM C_CONSTLIST)
 JR C,A_NAMEVAL_VALUE
 CALL C_SYMVALUE                ; at a #ASM label: as that label
 EX DE,HL
 CALL C_SYMKIND                 ; at a runtime name: CALL _V_x is CALL that
 CP SK_RUNTIME                  ;  name for the #MODULE checks
 JP NZ,A_NAMEVAL_DEF
 LD (A_FNSEEN),HL
 JP A_NAMEVAL_DEF
A_NAMEVAL_STATIC:               ; _V_F_x in the function F: its static x
 LD HL,(CV_FUNC)
 LD A,H
 OR L
 JR Z,A_NAMEVAL_LATER
 LD DE,S_LEN                    ; prefixes: "F_", none more
 ADD HL,DE
 LD DE,CD_RTNAME
 LD A,(HL)
 INC A
 LD (DE),A
 INC DE
 LD C,(HL)
 LD B,0
 INC HL
 LDIR
 LD A,'_'
 LD (DE),A
 INC DE
 XOR A
 LD (DE),A
 LD HL,CD_RTNAME
 CALL A_PREFIX
 OR A
 JR Z,A_NAMEVAL_LATER
 CALL C_FIND
 JR NC,A_NAMEVAL_VARFOUND
 JR A_NAMEVAL_LATER
A_NAMEVAL_LBL:                  ; _LBL_x: a SLANG label already passed
 CALL C_FIND
 JR C,A_NAMEVAL_LATER
 CALL C_SYMKIND
 CP SK_LABEL
 JR NZ,A_NAMEVAL_BAD
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JP NZ,A_NAMEVAL_VALUE
A_NAMEVAL_LATER:
 LD A,AE_LATER
 JP A_ERROR
A_NAMEVAL_BAD:
 LD A,AE_NAME
 JP A_ERROR
A_PREFIXES: DB 3,"_V_",5,"_LBL_",0

; CD_NAME among the globals: in a function, past its own names (those at
; or above CV_LOCALMARK) -> as C_FIND.
A_FINDGLOBAL:
 CALL C_FIND
A_FINDGLOBAL_CHECK:
 JP C,C_LIBNAME                 ; only the function's: a built library's?
 LD A,(CV_FUNC+1)
 OR A
 RET Z                          ; (NC)
 CALL C_SYMKIND                 ; a built library's name added in the function
 CP SK_ASMLABEL                 ;  is a global (C_DROPLOCALS keeps it)
 JR NZ,A_FINDGLOBAL_MARK
 CALL C_SYMFLAGS
 AND SF_LIBNAME
 RET NZ                         ; (NC)
A_FINDGLOBAL_MARK:
 LD DE,(CV_LOCALMARK)
 PUSH HL
 OR A                           ; (CP above may leave CF)
 SBC HL,DE
 POP HL
 CCF
 RET NC                         ; below the mark: a global
 LD E,(HL)                      ; the function's: look further down
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL C_FIND_NEXT
 JR A_FINDGLOBAL_CHECK

; HL = prefixes (length, text): the one CD_NAME starts with is cut off ->
; A = its position, 0 when none.
A_PREFIX:
 LD C,1
A_PREFIX_NEXT:
 LD A,(HL)
 OR A
 RET Z
 LD B,A
 PUSH HL
 INC HL
 LD DE,CD_NAME+1
A_PREFIX_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,A_PREFIX_DIFF
 INC HL
 INC DE
 DJNZ A_PREFIX_CMP
 POP HL                         ; matched: shift the rest down
 LD B,(HL)
 LD A,(CD_NAME)
 SUB B
 LD (CD_NAME),A
 INC A                          ; with the NUL
 PUSH BC
 LD C,A
 LD B,0
 LD HL,CD_NAME+1
 LD A,(DE)                      ; (DE = the rest)
 EX DE,HL
 LDIR
 POP BC
 LD A,C
 RET
A_PREFIX_DIFF:
 POP HL
 LD A,(HL)
 INC A
 ADD A,L
 LD L,A
 JR NC,A_PREFIX_SKIP
 INC H
A_PREFIX_SKIP:
 INC C
 JR A_PREFIX_NEXT

; ---------------------------------------------------------------------------
; Operands. IX = record: the operand at A_PTR (up to ',' or the end).
A_OPERAND:
 PUSH IX
 POP HL
 LD B,A_OPSIZE
A_OPERAND_CLR:
 LD (HL),0
 INC HL
 DJNZ A_OPERAND_CLR
 CALL A_SKIPB
 CALL A_ISEND
 JP Z,A_SYNTAX
 CP '('
 JP NZ,A_OPERAND_WORD
 CALL A_PARENEND                ; ( ... ) and nothing after it?
 JP NZ,A_OPERAND_VALUE
 LD HL,(A_PTR)                  ; a register inside?
 INC HL
 CALL A_REGAT
 JR C,A_OPERAND_MEM
 LD A,C                         ; register class, code
 CP A_CRR
 JR NZ,A_OPERAND_IN1
 LD A,(IX+O_PFX)                ; (IX+d) / (IY+d) / (IX)
 OR A
 JR NZ,A_OPERAND_INDEX
 LD A,B
 CP 2
 LD C,A_CIND                    ; (HL)
 LD B,6
 JR Z,A_OPERAND_INSIDE
 OR A
 LD C,A_CMBC
 JR Z,A_OPERAND_INSIDE
 DEC A
 LD C,A_CMDE
 JR Z,A_OPERAND_INSIDE
 LD C,A_CMSP
 JR A_OPERAND_INSIDE
A_OPERAND_IN1:
 CP A_CR                        ; (C)
 JR NZ,A_OPERAND_MEM
 LD A,B
 DEC A
 JR NZ,A_OPERAND_MEM
 LD C,A_CMC
A_OPERAND_INSIDE:               ; the register must close the parentheses
 CALL A_SKIPHL
 CP ')'
 JR NZ,A_OPERAND_MEM
 INC HL
 LD (A_PTR),HL
 LD (IX+O_CLS),C
 LD (IX+O_CODE),B
 RET
A_OPERAND_INDEX:                ; HL after IX/IY: ) or +d) / -d)
 LD (IX+O_CODE),6
 LD (IX+O_CLS),A_CIND
 CALL A_SKIPHL
 CP ')'
 JR Z,A_OPERAND_INDEXED
 CP '+'
 JR Z,A_OPERAND_DISP
 CP '-'
 JP NZ,A_SYNTAX
A_OPERAND_DISP:
 LD (A_PTR),HL
 PUSH IX
 CALL A_EXPR
 POP IX
 CALL A_KNOWN
 LD A,L                         ; -128..127
 RLA
 LD A,H
 ADC A,0
 JP NZ,A_RANGE
 LD (IX+O_DISP),L
 CALL A_SKIPB
 CP ')'
 JP NZ,A_SYNTAX
 LD HL,(A_PTR)
A_OPERAND_INDEXED:
 INC HL
 LD (A_PTR),HL
 RET
A_OPERAND_MEM:                  ; (value)
 LD (IX+O_CLS),A_CMEM
 JR A_OPERAND_EXPR
A_OPERAND_WORD:                 ; a register or condition alone?
 LD HL,(A_PTR)
 CALL A_REGAT
 JR C,A_OPERAND_VALUE
 CALL A_SKIPHL
 CALL A_ISEND
 JR Z,A_OPERAND_REG
 CP ','
 JR NZ,A_OPERAND_VALUE
A_OPERAND_REG:
 LD (A_PTR),HL
 LD (IX+O_CLS),C
 LD (IX+O_CODE),B
 RET
A_OPERAND_VALUE:
 LD (IX+O_CLS),A_CIMM
A_OPERAND_EXPR:
 XOR A
 LD (A_HILO),A
 PUSH IX
 CALL A_EXPR
 POP IX
 LD (IX+O_VAL),L
 LD (IX+O_VAL+1),H
 LD (IX+O_SYM),E
 LD (IX+O_SYM+1),D
 CALL A_OPHILO                  ; its HIGH / LOW of a later name
 LD A,(A_HILO)
 LD (HL),A
 RET

; IX = operand 1 or 2 -> HL = its A_HILO1 / A_HILO2. Keeps A, DE.
A_OPHILO:
 PUSH IX
 POP HL
 PUSH AF
 LD A,L
 CP A_OP1&0FFH
 LD HL,A_HILO1
 JR Z,A_OPHILO_END
 INC HL
A_OPHILO_END:
 POP AF
 RET

; HL = text -> HL after blanks, A = that character.
A_SKIPHL:
 LD A,(HL)
 CP ' '
 JR Z,A_SKIPHL_NEXT
 CP 9
 RET NZ
A_SKIPHL_NEXT:
 INC HL
 JR A_SKIPHL

; A_PTR at '(': Z when its ')' ends the operand (only blanks, then ',' or
; the end, after it). Parentheses in a 'c' count too, as AILZ80ASM counts
; them (LD A,('(') is LD A,28H there, LD A,('A') is LD A,(41H)).
A_PARENEND:
 LD HL,(A_PTR)
 LD B,0
A_PARENEND_NEXT:
 LD A,(HL)
 INC HL
 OR A
 JR Z,A_PARENEND_NO
 CP '('
 JR NZ,A_PARENEND_1
 INC B
A_PARENEND_1:
 CP ')'
 JR NZ,A_PARENEND_NEXT
 DJNZ A_PARENEND_NEXT
 CALL A_SKIPHL
 CALL A_ISEND
 RET Z
 CP ','
 RET
A_PARENEND_NO:
 OR 1
 RET

; HL = text: a register or condition name there (a whole word) -> NC, C =
; class, B = code, HL after it, (IX+O_PFX) set for IX / IY; CF when none.
A_REGAT:
 LD DE,A_REGS
A_REGAT_NEXT:
 LD A,(DE)
 OR A
 SCF
 RET Z
 LD B,A
 PUSH HL
 INC DE
A_REGAT_CMP:
 LD A,(HL)
 CALL C_UPPER
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,A_REGAT_DIFF
 INC HL
 INC DE
 DJNZ A_REGAT_CMP
 LD A,(HL)                      ; the whole word
 CP 27H                         ; AF'
 JR Z,A_REGAT_QUOTE
 CALL C_ISALNUM
 JR C,A_REGAT_SKIP
 POP AF
 EX DE,HL
 LD C,(HL)                      ; class
 INC HL
 LD B,(HL)                      ; code
 INC HL
 LD A,(HL)                      ; prefix
 LD (IX+O_PFX),A
 EX DE,HL
 OR A
 RET
A_REGAT_QUOTE:                  ; only AF takes a quote
 LD A,(DE)
 CP A_CAF
 JR NZ,A_REGAT_SKIP
 POP AF
 INC HL
 LD C,A_CAFX
 LD B,0
 OR A
 RET
A_REGAT_DIFF:
 INC DE
 DJNZ A_REGAT_DIFF
A_REGAT_SKIP:
 INC DE                         ; past class, code, prefix
 INC DE
 INC DE
 POP HL
 JR A_REGAT_NEXT
A_REGS:                         ; length, name, class, code, prefix
 DB 2,"HL",A_CRR,2,0,  2,"BC",A_CRR,0,0,  2,"DE",A_CRR,1,0,  2,"SP",A_CRR,3,0
 DB 2,"IX",A_CRR,2,0DDH,  2,"IY",A_CRR,2,0FDH,  2,"AF",A_CAF,3,0
 DB 2,"NZ",A_CCC,0,0,  2,"NC",A_CCC,2,0,  2,"PO",A_CCC,4,0,  2,"PE",A_CCC,5,0
 DB 1,"A",A_CR,7,0,  1,"B",A_CR,0,0,  1,"C",A_CR,1,0,  1,"D",A_CR,2,0
 DB 1,"E",A_CR,3,0,  1,"H",A_CR,4,0,  1,"L",A_CR,5,0,  1,"I",A_CI,0,0
 DB 1,"R",A_CRREG,0,0,  1,"F",A_CF,0,0,  1,"Z",A_CCC,1,0,  1,"P",A_CCC,6,0
 DB 1,"M",A_CCC,7,0,  0

; ---------------------------------------------------------------------------
; An instruction: HL = the mnemonic's row count, rows after it.
A_INSTR:
 LD B,(HL)
 INC HL
 PUSH BC
 PUSH HL
 LD HL,A_OP1                    ; operands: none, one or two
 LD B,2*A_OPSIZE
A_INSTR_CLEAR:
 LD (HL),0                      ; (A_CNONE, no prefix)
 INC HL
 DJNZ A_INSTR_CLEAR
 LD IX,A_OP1
 CALL A_SKIPB
 CALL A_ISEND
 JR Z,A_INSTR_OPS
 CALL A_OPERAND
 CALL A_SKIPB
 CP ','
 JR NZ,A_INSTR_ONE
 CALL A_ADV
 LD IX,A_OP2
 CALL A_OPERAND
A_INSTR_ONE:
 CALL A_EXPECTEND
A_INSTR_OPS:
 POP HL
 POP BC
A_INSTR_ROW:                    ; the first row whose patterns match
 PUSH BC
 PUSH HL
 LD A,(HL)
 LD IX,A_OP1
 CALL A_MATCH
 JR C,A_INSTR_NEXT
 POP HL
 PUSH HL
 INC HL
 LD A,(HL)
 LD IX,A_OP2
 CALL A_MATCH
 JR NC,A_INSTR_FOUND
A_INSTR_NEXT:
 POP HL
 POP BC
 INC HL
 INC HL
 INC HL
 INC HL
 DJNZ A_INSTR_ROW
 LD A,AE_OPERANDS
 JP A_ERROR
A_INSTR_FOUND:
 POP HL
 POP BC
 JP A_ENCODE

; A = pattern, IX = operand -> NC when it matches; its code (as the
; opcode wants it) in (IX+O_CODE).
A_MATCH:
 LD C,(IX+O_CLS)
 LD B,(IX+O_CODE)
 LD HL,A_MATCHES
 ADD A,A
 ADD A,L
 LD L,A
 JR NC,A_MATCH_GO
 INC H
A_MATCH_GO:
 LD A,(HL)
 INC HL
 LD H,(HL)
 LD L,A
 LD A,C
 JP (HL)
A_MATCHES:
 DW AM_NONE,AM_R,AM_RM,AM_IND,AM_MHL,AM_A,AM_B,AM_D,AM_E,AM_RR,AM_RRAF,AM_HL,AM_HL0
 DW AM_BC,AM_DE,AM_SP,AM_AF,AM_AFX,AM_MBC,AM_MDE,AM_MSP,AM_MC,AM_I,AM_RREG,AM_F
 DW AM_IMM,AM_IMM,AM_IMM,AM_IMM,AM_MEM,AM_MEM,AM_CC,AM_CC4,AM_BIT,AM_IM,AM_RST,AM_N0
AM_NONE: CP A_CNONE
 JP AM_IS
AM_R:    CP A_CR
 JP AM_IS
AM_RM:   CP A_CR
 RET Z
AM_IND:  CP A_CIND
 JP AM_IS
AM_MHL:  CP A_CIND
 JP NZ,AM_NO
 LD A,(IX+O_DISP)
 OR A
 JP AM_IS
AM_A:    LD D,7
 JR AM_RCODE
AM_B:    LD D,0
 JR AM_RCODE
AM_D:    LD D,2
 JR AM_RCODE
AM_E:    LD D,3
AM_RCODE: CP A_CR
 JP NZ,AM_NO
 LD A,B
 CP D
 JP AM_IS
AM_RR:   CP A_CRR
 JP AM_IS
AM_RRAF: CP A_CAF
 RET Z
 CP A_CRR
 JP NZ,AM_NO
 LD A,B
 CP 3                           ; not SP
 JP NZ,AM_YES
 JP AM_NO
AM_HL:   LD D,2
AM_RRCODE: CP A_CRR
 JP NZ,AM_NO
 LD A,B
 CP D
 JP AM_IS
AM_HL0:  LD A,(IX+O_PFX)
 OR A
 JP NZ,AM_NO
 LD A,C
 LD D,2
 JR AM_RRCODE
AM_BC:   LD D,0
AM_RR0:  LD A,(IX+O_PFX)
 OR A
 JP NZ,AM_NO
 LD A,C
 JR AM_RRCODE
AM_DE:   LD D,1
 JR AM_RR0
AM_SP:   LD D,3
 JR AM_RR0
AM_AF:   CP A_CAF
 JP AM_IS
AM_AFX:  CP A_CAFX
 JP AM_IS
AM_MBC:  CP A_CMBC
 JP AM_IS
AM_MDE:  CP A_CMDE
 JR AM_IS
AM_MSP:  CP A_CMSP
 JR AM_IS
AM_MC:   CP A_CMC
 JR AM_IS
AM_I:    CP A_CI
 JR AM_IS
AM_RREG: CP A_CRREG
 JR AM_IS
AM_F:    CP A_CF
 JR AM_IS
AM_IMM:  CP A_CIMM
 JR AM_IS
AM_MEM:  CP A_CMEM
 JR AM_IS
AM_CC4:  LD D,4
 JR AM_CCMAX
AM_CC:   LD D,8
AM_CCMAX: CP A_CR                ; C the register is the condition C
 JR NZ,AM_CC1
 LD A,B
 DEC A
 JR NZ,AM_NO
 LD B,3
 JR AM_CCHAVE
AM_CC1:  CP A_CCC
 JR NZ,AM_NO
AM_CCHAVE:
 LD A,B
 CP D
 JR NC,AM_NO
 LD (IX+O_CODE),B
 JR AM_YES
AM_BIT:  CALL AM_KNOWNVAL        ; 0..7
 CP 8
 JR NC,AM_NO
AM_SETCODE:
 LD (IX+O_CODE),A
 JR AM_YES
AM_IM:   CALL AM_KNOWNVAL        ; 0, 1, 2 -> 0, 2, 3
 CP 3
 JR NC,AM_NO
 OR A
 JR Z,AM_SETCODE
 INC A
 JR AM_SETCODE
AM_RST:  CALL AM_KNOWNVAL        ; 0, 8, .. 38H -> 0..7
 LD B,A
 AND 0C7H
 JR NZ,AM_NO
 LD A,B
 RRCA
 RRCA
 RRCA
 JR AM_SETCODE
AM_N0:   CALL AM_KNOWNVAL
 OR A
 JR AM_IS
; A value known now, below 256 -> A (else no match: the caller's return
; address is dropped).
AM_KNOWNVAL:
 LD A,C
 CP A_CIMM
 JR NZ,AM_KNOWN_NO
 LD A,(IX+O_SYM)
 OR (IX+O_SYM+1)
 OR (IX+O_VAL+1)
 JR NZ,AM_KNOWN_NO
 LD A,(IX+O_VAL)
 RET
AM_KNOWN_NO:
 POP AF
AM_NO:   SCF
 RET
AM_IS:   JR NZ,AM_NO
AM_YES:  OR A
 RET

; HL = the row: emit the instruction (a Z80N one only on a target with it).
A_ENCODE:
 LD (A_ROW),HL
 INC HL
 INC HL
 BIT 6,(HL)
 JR Z,A_ENCODE_CPU
 LD A,(CV_TGFEAT)
 AND TGF_Z80N
 LD A,E_TARGET
 JP Z,A_ERROR
A_ENCODE_CPU:
 ; the index prefix: from either operand, not two different ones, and not
 ; IX / IY with HL or (HL) in the other operand
 LD A,(A_OP1+O_PFX)
 LD B,A
 LD A,(A_OP2+O_PFX)
 OR A
 JR Z,A_ENCODE_P1
 LD C,A
 LD A,B
 OR A
 JR Z,A_ENCODE_P2
 CP C
 JP NZ,A_ENCODE_BAD
A_ENCODE_P2:
 LD B,C
 LD IX,A_OP1
 CALL A_ISHL
 JP Z,A_ENCODE_BAD
 JR A_ENCODE_PFX
A_ENCODE_P1:
 LD A,B
 OR A
 JR Z,A_ENCODE_PFX
 LD IX,A_OP2
 CALL A_ISHL
 JP Z,A_ENCODE_BAD
A_ENCODE_PFX:
 LD A,B
 LD (A_PFX),A
 OR A
 CALL NZ,C_EMIT                 ; DD / FD
 LD HL,(A_ROW)
 INC HL
 INC HL
 LD C,(HL)                      ; flags
 INC HL
 LD D,(HL)                      ; opcode
 LD A,C                         ; operand codes into the opcode
 RRCA
 RRCA
 AND 3
 LD IX,A_OP1
 CALL A_PLACE
 LD A,C
 RRCA
 RRCA
 RRCA
 RRCA
 AND 3
 LD IX,A_OP2
 CALL A_PLACE
 LD A,C                         ; ED / CB
 AND 3
 JR Z,A_ENCODE_OP
 DEC A
 LD A,0EDH
 JR Z,A_ENCODE_PRE
 LD A,0CBH
A_ENCODE_PRE:
 CALL C_EMIT
 CP 0CBH                        ; DD CB d op
 JR NZ,A_ENCODE_OP
 CALL A_HASDISP
 JR Z,A_ENCODE_OP
 CALL A_EMITDISP
 LD A,D
 CALL C_EMIT
 JR A_ENCODE_EXTRA
A_ENCODE_OP:
 LD A,D
 CALL C_EMIT
 CALL A_HASDISP
 CALL NZ,A_EMITDISP
A_ENCODE_EXTRA:                 ; immediates, addresses, displacements
 LD HL,(A_ROW)
 LD A,(HL)
 LD IX,A_OP1
 CALL A_EXTRA
 LD HL,(A_ROW)
 INC HL
 LD A,(HL)
 LD IX,A_OP2
 JP A_EXTRA
A_ENCODE_BAD:
 LD A,AE_OPERANDS
 JP A_ERROR

; IX = operand: Z when it is HL or (HL) without a prefix.
A_ISHL:
 LD A,(IX+O_PFX)
 OR A
 RET NZ
 LD A,(IX+O_CLS)
 CP A_CIND
 RET Z
 CP A_CRR
 RET NZ
 LD A,(IX+O_CODE)
 CP 2
 RET

; A = where the code goes (0 none, 1 <<3, 2 +0, 3 <<4), IX = operand,
; D = opcode -> D with the code added. Keeps C.
A_PLACE:
 OR A
 RET Z
 LD B,(IX+O_CODE)
 DEC A
 JR Z,A_PLACE_SH3
 DEC A
 JR Z,A_PLACE_ADD
 LD A,B                         ; <<4
 RLCA
 RLCA
 RLCA
 RLCA
 JR A_PLACE_SUM
A_PLACE_SH3:
 LD A,B
 RLCA
 RLCA
 RLCA
 JR A_PLACE_SUM
A_PLACE_ADD:
 LD A,B
A_PLACE_SUM:
 ADD A,D
 LD D,A
 RET

; NZ when an operand is (IX+d) / (IY+d) (not JP (IX)).
A_HASDISP:
 LD HL,(A_ROW)
 LD A,(HL)
 CP AP_MHL
 RET Z
 LD IX,A_OP1
 CALL A_HASDISP1
 RET NZ
 LD IX,A_OP2
A_HASDISP1:
 LD A,(IX+O_CLS)
 CP A_CIND
 JR NZ,A_HASDISP_NO
 LD A,(IX+O_PFX)
 OR A
 RET
A_HASDISP_NO:
 XOR A
 RET

; The (IX+d) operand's d.
A_EMITDISP:
 LD A,(A_OP1+O_CLS)
 CP A_CIND
 LD A,(A_OP1+O_DISP)
 JR Z,A_EMITDISP_GO
 LD A,(A_OP2+O_DISP)
A_EMITDISP_GO:
 JP C_EMIT

; A = pattern, IX = operand: what follows the opcode for it.
A_EXTRA:
 CP AP_N16                      ; CALL [cc,] name: for the #MODULE checks
 CALL Z,A_CALLREC
 CALL A_OPHILO                  ; (its HIGH / LOW of a later name)
 LD B,A
 LD A,(HL)
 LD (A_HILO),A
 LD A,B
 LD L,(IX+O_VAL)
 LD H,(IX+O_VAL+1)
 LD E,(IX+O_SYM)
 LD D,(IX+O_SYM+1)
 CP AP_N8
 JP Z,A_EMITBYTE
 CP AP_MEM8
 JP Z,A_EMITBYTE
 CP AP_N16
 JP Z,A_EMITWORD
 CP AP_MEM16
 JP Z,A_EMITWORD
 CP AP_NBE                      ; PUSH nn (Z80N): high byte first
 JR Z,A_EXTRA_BE
 CP AP_REL
 RET NZ
 LD A,D                         ; JR / DJNZ: from the next instruction
 OR E
 JR NZ,A_EXTRA_RELLATER
 LD DE,(CV_PC)
 INC DE
 OR A
 SBC HL,DE
 LD A,L                         ; -128..127
 RLA
 LD A,H
 ADC A,0
 JP NZ,A_RANGE
 LD A,L
 JP C_EMIT
A_EXTRA_RELLATER:
 LD A,(A_HILO)
 OR A
 JP NZ,A_COMBINE_BAD
 LD A,2
 JP A_FIXREC

; The opcode just written is CALL nn, CALL cc,nn, JP nn or JP cc,nn and
; the line names a function, #ASM label or runtime name: FOP_CALL. Keeps A,
; IX.
A_CALLREC:
 PUSH AF
 LD HL,(A_FNSEEN)
 LD A,H
 OR L
 JR Z,A_CALLREC_END
 PUSH HL
 LD HL,(CV_PC)
 DEC HL
 CALL C_PEEK
 POP HL
 CP 0CDH
 JR Z,A_CALLREC_DO
 CP 0C3H
 JR Z,A_CALLREC_DO
 AND 0C7H
 CP 0C4H
 JR Z,A_CALLREC_DO
 CP 0C2H
 JR NZ,A_CALLREC_END
A_CALLREC_DO:
 CALL C_FLOATOP
 DB FOP_CALL
A_CALLREC_END:
 POP AF
 RET
A_EXTRA_BE:
 CALL A_KNOWN
 LD A,H
 CALL C_EMIT
 LD A,L
 JP C_EMIT

; ---------------------------------------------------------------------------
; After the code pass (PG_COMP3 mapped by C_MAIN): CONST x = label [+ n],
; MACHINE f:label, VAR x:label, then the table of later fills.
A_FIXUP:
 ; the aliases, in rounds (one may name another)
A_FIXUP_ROUND:
 XOR A
 LD (A_COUNT),A                 ; anything new this round?
 LD HL,CD_SYM
A_FIXUP_ALIAS:
 CALL A_SYMEND
 JP C,A_FIXUP_ROUNDEND
 CALL C_SYMKIND
 CP SK_ALIAS
 JR NZ,A_FIXUP_ALIASNEXT
 CALL C_SYMFLAGS
 AND SF_DEFINED+SF_RTBOUND
 JR NZ,A_FIXUP_ALIASNEXT
 PUSH HL
 LD DE,S_COUNT                  ; the label (or alias) it names
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR Z,A_FIXUP_ALIASRT
 CALL C_SYMVALUE                ; DE = the label's address
 POP HL
 PUSH HL
 PUSH DE
 CALL C_SYMVALUE                ; DE = the constant added
 EX DE,HL
 POP DE
 ADD HL,DE
 EX DE,HL                       ; DE = the address
 POP HL
 PUSH HL
 CALL A_SETDEFINED              ; value, defined, chain filled
 LD A,1
 LD (A_COUNT),A
A_FIXUP_ALIASWAIT:
 POP HL
A_FIXUP_ALIASNEXT:
 CALL C_SYMSKIP
 JR A_FIXUP_ALIAS
; it names a runtime name, or an alias bound to one: bound to
; that runtime name too (its count = it, its value = the n added on the way).
A_FIXUP_ALIASRT:
 CALL C_SYMKIND
 LD DE,0
 CP SK_RUNTIME
 JR Z,A_FIXUP_BIND
 CP SK_ALIAS
 JR NZ,A_FIXUP_ALIASWAIT
 CALL C_SYMFLAGS
 AND SF_RTBOUND
 JR Z,A_FIXUP_ALIASWAIT
 CALL C_SYMVALUE                ; DE = its n
 LD BC,S_COUNT
 ADD HL,BC
 LD A,(HL)
 INC HL
 LD H,(HL)
 LD L,A                         ; HL = its runtime name
A_FIXUP_BIND:                   ; (SP) = the alias, HL = runtime name, DE = n
 LD B,H
 LD C,L
 POP HL
 PUSH HL
 PUSH BC
 PUSH DE
 CALL C_SYMVALUE                ; DE = its own n
 EX DE,HL
 POP BC
 ADD HL,BC
 EX DE,HL                       ; HL = the alias, DE = the sum
 CALL C_SETVALUE
 POP DE                         ; the runtime name
 PUSH HL
 LD BC,S_COUNT
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 LD A,SF_RTBOUND
 CALL C_SETFLAG
 LD A,1
 LD (A_COUNT),A
 JR A_FIXUP_ALIASWAIT
A_FIXUP_ROUNDEND:
 LD A,(A_COUNT)
 OR A
 JP NZ,A_FIXUP_ROUND
 ; aliases left, MACHINE f:label, VAR x:label
 LD HL,CD_SYM
A_FIXUP_SYM:
 CALL A_SYMEND
 JP C,A_FIXUP_TABLE
 CALL C_SYMKIND
 CP SK_ALIAS
 JP Z,A_FIXUP_LEFT
 CP SK_FUNC
 JR Z,A_FIXUP_FUNC
 CP SK_GVAR
 JP NZ,A_FIXUP_SYMNEXT
 CALL C_SYMFLAGS
 AND SF_DEFER
 JP Z,A_FIXUP_SYMNEXT
 CALL C_SYMFLAGS                ; a CONST [list]: placed by the code pass
 RLA                            ;  (SF_DEFINED), or not at all (the
 JP C,A_FIXUP_SYMNEXT           ;  value itself: A_TARGET sees it not)
 CALL A_TARGET                  ; DE = the address, CF when not known
 JR C,A_FIXUP_VARRT
 PUSH HL
 PUSH DE
 LD DE,S_FLAGS
 ADD HL,DE
 RES 4,(HL)                     ; SF_DEFER: the variable is there now
 POP DE
 POP HL
 CALL A_SETDEFINED              ; its address, the code that uses it
 JP A_FIXUP_SYMNEXT
A_FIXUP_FUNC:
 CALL C_SYMFLAGS
 BIT 2,A                        ; SF_FUNCLABEL
 JP Z,A_FIXUP_SYMNEXT
 LD C,E_DUP                     ; defined as a function too (C_DEFINEAT
 RLA                            ; would leave through C_ERROR)
 JP C,A_FIXUP_REPORT
 CALL A_TARGET
 JR C,A_FIXUP_FUNCRT
 LD A,(CV_MODN)                 ; at a CONST [list] (through aliases too):
 OR A                           ;  not with #MODULE (its page is not
 JR Z,A_FIXUP_FUNCAT            ;  known)
 PUSH DE
 PUSH HL
 CALL C_SYMVALUE
 EX DE,HL                       ; HL = the label
A_FIXUP_FUNCLIST:
 CALL C_SYMKIND
 CP SK_ALIAS
 JR NZ,A_FIXUP_FUNCKIND
 LD DE,S_COUNT
 ADD HL,DE
 LD A,(HL)
 INC HL
 LD H,(HL)
 LD L,A
 JR A_FIXUP_FUNCLIST
A_FIXUP_FUNCKIND:
 POP HL
 POP DE
 CP SK_GVAR
 JP Z,A_FIXUP_UNSUP
A_FIXUP_FUNCAT:
 PUSH HL
 PUSH DE
 CALL C_SYMVALUE                ; DE = the label: its #MODULE is the
 CALL C_FLOATOP                 ; function's (#MODULE)
 DB FOP_FUNCLABEL
 POP DE
 POP HL
 PUSH HL
 CALL C_DEFINEAT
 POP HL
 JP A_FIXUP_SYMNEXT
A_FIXUP_VARRT:                  ; at an alias of a runtime name: not
 CALL A_RTBOUND                 ;  supported
 JP Z,A_FIXUP_SYMNEXT
 JR A_FIXUP_UNSUP
A_FIXUP_FUNCRT:                 ; MACHINE f at an alias of a runtime name:
 CALL A_RTBOUND                 ;  its calls go on that name's chain, n
 JP Z,A_FIXUP_SYMNEXT           ;  added after the link
 LD A,(CV_MODN)
 OR A
 JP NZ,A_FIXUP_SYMNEXT          ; (#MODULE: the alias's error)
 PUSH HL
 EX DE,HL
 CALL A_RTCHAIN
 POP HL
 LD A,SF_DEFINED+SF_FUNCRT      ; (the map: its address from the alias)
 CALL C_SETFLAG
 JP A_FIXUP_SYMNEXT
A_FIXUP_LEFT:
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JP NZ,A_FIXUP_SYMNEXT
 CALL C_SYMFLAGS
 AND SF_RTBOUND
 JR Z,A_FIXUP_NEVER
 LD A,(CV_MODN)                 ; of a runtime name: its uses go on that
 OR A                           ;  name's chain (not with
 JR NZ,A_FIXUP_UNSUP            ;  #MODULE)
 PUSH HL
 LD D,H
 LD E,L
 CALL A_RTCHAIN
 POP HL
 JP A_FIXUP_SYMNEXT
A_FIXUP_UNSUP:
 LD C,E_UNSUPPORTED
 JR A_FIXUP_REPORT
A_FIXUP_NEVER:
 LD C,E_UNDEFLABEL              ; an alias of a label never defined
A_FIXUP_REPORT:                 ; C = message, at the symbol's line
 PUSH HL
 LD DE,S_LINE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (CV_LINENO),DE
 XOR A
 LD (CV_SRC),A
 LD A,C
 CALL C_REPORT
 POP HL
A_FIXUP_SYMNEXT:
 CALL C_SYMSKIP
 JP A_FIXUP_SYM
 ; the table: kinds 0-2 now
A_FIXUP_TABLE:
 XOR A
 JR A_FIXTABLE

; After the link (C_MAIN, PG_COMP3 mapped): the constants added to runtime
; names and _HL .. (kind 3).
A_FIXADD:
 LD A,3
; A = 0: the records of kinds 0-2, 3: those of kind 3.
A_FIXTABLE:
 LD (A_MODE),A
 LD E,PG_ASMFIX
 CALL C_WIN
 LD HL,(WIN_BASE)
 LD (A_COUNT),HL
 LD HL,AFIX_BASE
A_FIXT_REC:
 LD BC,(A_COUNT)
 LD A,B
 OR C
 JP Z,A_FIXT_END
 DEC BC
 LD (A_COUNT),BC
 LD E,PG_ASMFIX
 CALL C_WIN
 LD DE,A_REC
 LD BC,AFIX_SIZE
 LDIR
 PUSH HL                        ; the next record
 LD A,(A_REC+6)                 ; kind: this round's?
 AND 3
 LD B,A
 CP 3
 LD A,(A_MODE)
 JR Z,A_FIXT_KIND3
 OR A
 JP NZ,A_FIXT_NEXT
 JR A_FIXT_DO
A_FIXT_KIND3:
 OR A
 JP Z,A_FIXT_NEXT
A_FIXT_DO:
 LD A,(A_REC+6)                 ; in a #MODULE: its page
 RRCA
 RRCA
 AND 03FH
 CALL C_FLOATOP
 DB FOP_MODMAP
 LD HL,(A_REC+7)                ; line and source, for a message
 LD (CV_LINENO),HL
 LD A,(A_REC+9)
 AND 01FH                       ; (bits 6, 7: HIGH / LOW)
 LD (CV_SRC),A
 LD HL,(A_REC)                  ; kind 3: add to the word there
 LD A,B
 CP 3
 JR NZ,A_FIXT_VALUE
 CALL C_PEEKW
 EX DE,HL
 LD BC,(A_REC+4)
 ADD HL,BC
 EX DE,HL
 CALL C_POKEW
 JP A_FIXT_NEXT
A_FIXT_VALUE:
 LD HL,(A_REC+2)                ; symbol
 CALL C_SYMKIND                 ; MACHINE f at an alias of a runtime name
 CP SK_FUNC                     ;  (SF_FUNCRT): as that alias
 JR NZ,A_FIXT_VALUE_SYM
 CALL C_SYMFLAGS
 AND SF_FUNCRT
 JR Z,A_FIXT_VALUE_SYM
 CALL C_SYMVALUE
 EX DE,HL
 JR A_FIXT_LATE
A_FIXT_VALUE_SYM:
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR Z,A_FIXT_LATE
 CALL C_SYMVALUE
 LD HL,(A_REC+4)
 ADD HL,DE                      ; HL = the value
 LD DE,(A_REC)                  ; DE = where
 LD A,B
 OR A
 JR NZ,A_FIXT_NOTWORD
 EX DE,HL
 CALL C_POKEW
 JR A_FIXT_NEXT
A_FIXT_NOTWORD:
 DEC A
 JR NZ,A_FIXT_REL
 LD A,(A_REC+9)                 ; HIGH / LOW of a name: that byte
 RLA
 JR C,A_FIXT_HIGH
 RLA
 JR C,A_FIXT_BYTE
 LD A,H                         ; a byte
 OR A
 JR Z,A_FIXT_BYTE
 INC A
 JR NZ,A_FIXT_RANGE
A_FIXT_BYTE:
 LD A,L
 EX DE,HL
 CALL C_POKE
 JR A_FIXT_NEXT
A_FIXT_HIGH:
 LD L,H
 JR A_FIXT_BYTE
A_FIXT_REL:                     ; from the next instruction
 PUSH DE
 INC DE
 OR A
 SBC HL,DE
 POP DE
 LD A,L
 RLA
 LD A,H
 ADC A,0
 JR Z,A_FIXT_BYTE
A_FIXT_RANGE:
 LD A,AE_RANGE
 JR A_FIXT_ERR
A_FIXT_LATE:                    ; an alias bound to a runtime name: a
 CALL C_SYMKIND                 ;  word goes on that name's chain,
 CP SK_ALIAS                    ;  its n + the constant added after the link
 JR NZ,A_FIXT_UNDEF             ;  (a byte or JR: as #ASM's runtime names)
 CALL C_SYMFLAGS
 AND SF_RTBOUND
 JR Z,A_FIXT_UNDEF
 LD A,(CV_MODN)
 OR B
 LD A,AE_EXPR
 JR NZ,A_FIXT_ERR
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (A_RTSYM),DE
 POP HL
 CALL C_SYMVALUE
 LD HL,(A_REC+4)
 ADD HL,DE
 EX DE,HL                       ; DE = the sum
 LD HL,(A_REC)                  ; (its room is 0: a chain of one)
 CALL A_RTMOVE
 JR A_FIXT_NEXT
A_FIXT_UNDEF:
 LD A,E_UNDEFLABEL
A_FIXT_ERR:
 CALL C_REPORT
A_FIXT_NEXT:
 POP HL
 JP A_FIXT_REC
A_FIXT_END:                     ; the main program's output again
 XOR A
 CALL C_FLOATOP
 DB FOP_MODMAP
 RET

; HL = a function or variable at a label -> NZ, DE = that
; label, when it is an alias bound to a runtime name (SF_RTBOUND). Keeps HL.
A_RTBOUND:
 CALL C_SYMVALUE
 EX DE,HL
 CALL C_SYMKIND
 CP SK_ALIAS
 JR NZ,A_RTBOUND_NO
 CALL C_SYMFLAGS
 AND SF_RTBOUND
 JR A_RTBOUND_END
A_RTBOUND_NO:
 XOR A
A_RTBOUND_END:
 EX DE,HL
 RET

; HL = an alias bound to a runtime name, DE = a symbol: DE's chain goes on
; the runtime name's (the link fills it), the alias's n added after the link.
A_RTCHAIN:
 PUSH DE
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (A_RTSYM),DE
 POP HL
 CALL C_SYMVALUE
 POP HL
 LD BC,S_AUX
 ADD HL,BC
 XOR A
 LD C,(HL)
 LD (HL),A
 INC HL
 LD B,(HL)
 LD (HL),A
 LD H,B
 LD L,C                         ; HL = the chain, DE = n
; HL = a chain (0: none), DE = n, (A_RTSYM) = a runtime name: each operand
; on that name's chain, with a kind 3 record of n (when not 0).
A_RTMOVE:
 LD (A_RTN),DE
A_RTMOVE_NEXT:
 LD A,H
 OR L
 RET Z
 CALL C_PEEKW                   ; DE = the next one
 PUSH DE
 LD DE,(A_RTN)
 LD A,D
 OR E
 CALL NZ,A_RTADD
 LD B,H
 LD C,L                         ; BC = this one
 LD HL,(A_RTSYM)
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 LD (HL),C
 INC HL
 LD D,(HL)
 LD (HL),B                      ; the chain starts here, DE = what it was
 LD H,B
 LD L,C
 CALL C_POKEW
 POP HL
 JR A_RTMOVE_NEXT
; HL = an operand, DE = n: a kind 3 record there. Keeps HL.
A_RTADD:
 PUSH HL
 LD BC,(CV_PC)
 PUSH BC
 LD (CV_PC),HL
 EX DE,HL
 LD DE,0
 LD C,D
 LD A,3
 CALL C_FLOATOP
 DB FOP_FIXREC
 POP BC
 LD (CV_PC),BC
 POP HL
 RET NC
 PUSH HL
 LD A,E_CODEFULL
 CALL C_REPORT
 POP HL
 RET

; HL = symbol: CF at the end of the symbols (CD_SYM .. CV_SYMTOP).
A_SYMEND:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 CCF
 RET

; HL = deferred variable or MACHINE f:label -> DE = the address of the
; label or alias in its value field; CF when that is not defined.
A_TARGET:
 PUSH HL
 CALL C_SYMVALUE
 EX DE,HL
 CALL C_SYMFLAGS
 AND SF_DEFINED
 SCF
 JR Z,A_TARGET_END
 CALL C_SYMVALUE
 OR A
A_TARGET_END:
 POP HL
 RET

; HL = symbol, DE = value: defined (SF_DEFINED), its chain filled.
A_SETDEFINED:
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

; ---------------------------------------------------------------------------
; A built library's unit (docs/libbin.md; tools/libbin.py): its
; #ASM blocks joined and assembled on the PC. A_BLOCK, at the first #ASM of
; its text in the code pass: HL = its item in the bundle (C_LIBBLOCK). Its
; segments go from CV_PC (each after FFH up to its ALIGN), the words to
; names outside it (runtime names) as #ASM's do, then its relocations; the
; names of it looked up so far (SF_LIBNAME) get their values. The same bytes
; as assembling the blocks here.
LI_TEXT         EQU 0               ; an item: its text, its length,
LI_TEXTLEN      EQU 2               ;  the first #ASM's line,
LI_LINE         EQU 4
LI_NSEGS        EQU 6               ;  segments: (log2 align, length, chunks)
LI_SEGS         EQU 7
LI_NREL         EQU 9               ;  relocations: (segment, offset, kind
LI_REL          EQU 11              ;   0 word 1 HIGH 2 LOW, segment, + n)
LI_NEXT         EQU 13              ;  words to names outside: (segment,
LI_EXT          EQU 15              ;   offset, + n, name)
LI_BUCKETS      EQU 17              ;  names: 128 chains (next, kind 0 label
LI_BLOOM        EQU 19              ;   1 value, segment, offset or value,
LI_NASSUME      EQU 21              ;   name); the names' marks (64 bytes);
LI_ASSUME       EQU 22              ;  assumed names: (name, value);
LI_LAST         EQU 24              ;  its last global label's name (0: none)
A_LU_ITEM       EQU A_OP1           ; the item (word)
A_LU_EXT        EQU A_OP1+2         ; the next word to a name outside (word)
A_LU_NEXT       EQU A_OP1+4         ; how many are left (word)
A_LU_SEG        EQU A_OP1+6         ; the segment at hand
A_LU_N          EQU A_OP1+7         ; segments
A_LU_SEGP       EQU A_OP2           ; the segment table (word)
A_LU_BASE       EQU A_OP2+2         ; the segment's place (word)
A_LU_EK         EQU A_OP2+4         ; the next word to a name outside: segment
A_LU_EP         EQU A_OP2+5         ;  (0FFH: none) and offset (word)

A_LIBUNIT:
 LD (A_LU_ITEM),HL
 LD HL,2                        ; an error: back to A_BLOCK's lines
 ADD HL,SP
 LD (A_SP),HL
 LD DE,LI_NSEGS
 CALL A_ITEMB
 LD (A_LU_N),A
 LD DE,LI_SEGS
 CALL A_ITEMW
 LD HL,(A_LU_ITEM)
 ADD HL,DE
 LD (A_LU_SEGP),HL
 LD A,(A_LU_N)                  ; (A_ITEMW leaves the offset's byte in A)
 LD B,A                         ; 1. the places: each after the one before,
 LD C,0                         ;  at a multiple of its ALIGN
 LD DE,(CV_PC)
A_LU_PLACE:
 CALL C_LIBBYTE                 ; log2 of the align
 INC HL
 PUSH HL
 PUSH BC
 LD B,A
 INC B
 LD HL,1
 JR A_LU_SHIFTGO
A_LU_SHIFT:
 ADD HL,HL
A_LU_SHIFTGO:
 DJNZ A_LU_SHIFT
 DEC HL                         ; HL = align - 1
 PUSH HL
 ADD HL,DE
 EX DE,HL
 POP HL
 LD A,L
 CPL
 AND E
 LD E,A
 LD A,H
 CPL
 AND D
 LD D,A                         ; DE = its place
 POP BC
 LD A,C
 CALL C_LIBBASE
 POP HL
 PUSH DE
 CALL A_LIBWORD                 ; its length
 EX (SP),HL
 ADD HL,DE
 EX DE,HL                       ; DE = after it
 POP HL
 INC HL                         ; (past its chunks)
 INC HL
 INC C
 DJNZ A_LU_PLACE
 LD DE,LI_NEXT                  ; 2. the bytes, segment by segment
 CALL A_ITEMW
 LD (A_LU_NEXT),DE
 LD DE,LI_EXT
 CALL A_ITEMW
 LD HL,(A_LU_ITEM)
 ADD HL,DE
 LD (A_LU_EXT),HL
 CALL A_LU_EXTPOS
 XOR A
 LD (A_LU_SEG),A
A_LU_SEGEMIT:
 LD A,(A_LU_N)
 LD B,A
 LD A,(A_LU_SEG)
 CP B
 JP NC,A_LU_RELOC
 CALL C_LIBGETBASE
 LD (A_LU_BASE),DE
A_LU_PAD:                       ; FFH up to it (as ALIGN)
 LD HL,(CV_PC)
 LD DE,(A_LU_BASE)
 OR A
 SBC HL,DE
 JR NC,A_LU_PADDED
 LD A,0FFH
 CALL C_EMIT
 JR A_LU_PAD
A_LU_PADDED:
 LD A,(A_LU_SEG)                ; its chunks
 LD L,A
 ADD A,A
 ADD A,A
 ADD A,L                        ; (5 bytes an entry)
 LD E,A
 LD D,0
 LD HL,(A_LU_SEGP)
 ADD HL,DE
 INC HL
 INC HL
 INC HL
 CALL A_LIBWORD
 LD HL,(A_LU_ITEM)
 ADD HL,DE
A_LU_CHUNK:
 CALL C_LIBBYTE                 ; 0 the end, 1 bytes, 2 a fill
 INC HL
 OR A
 JR Z,A_LU_SEGDONE
 PUSH AF
 CALL A_LIBWORD                 ; DE = how many
 POP AF
 CP 2
 JR Z,A_LU_FILL
A_LU_BYTES:
 LD A,D
 OR E
 JR Z,A_LU_CHUNK
 PUSH DE
 CALL A_LU_ATEXT
 JR Z,A_LU_EXTWORD
 CALL C_LIBBYTE
 PUSH HL
 CALL C_EMIT
 POP HL
 POP DE
 INC HL
 DEC DE
 JR A_LU_BYTES
A_LU_EXTWORD:                   ; a word to a name outside: as #ASM's
 PUSH HL
 CALL A_LU_EXTEMIT
 POP HL
 POP DE
 INC HL
 INC HL
 DEC DE
 DEC DE
 JR A_LU_BYTES
A_LU_FILL:
 CALL C_LIBBYTE
 INC HL
 LD C,A
A_LU_FILLNEXT:
 LD A,D
 OR E
 JR Z,A_LU_CHUNK
 PUSH HL
 PUSH DE
 PUSH BC
 LD A,C
 CALL C_EMIT
 POP BC
 POP DE
 POP HL
 DEC DE
 JR A_LU_FILLNEXT
A_LU_SEGDONE:
 LD HL,A_LU_SEG
 INC (HL)
 JP A_LU_SEGEMIT
A_LU_RELOC:                     ; 3. the relocations
 LD DE,LI_NREL
 CALL A_ITEMW
 LD B,D
 LD C,E
 LD DE,LI_REL
 CALL A_ITEMW
 LD HL,(A_LU_ITEM)
 ADD HL,DE
A_LU_RELNEXT:
 LD A,B
 OR C
 JR Z,A_LU_NAMES
 PUSH BC
 CALL C_LIBBYTE                 ; its segment
 INC HL
 CALL C_LIBGETBASE
 PUSH DE
 CALL A_LIBWORD                 ; + its offset
 EX (SP),HL
 ADD HL,DE
 EX (SP),HL                     ; (SP) = the place
 CALL C_LIBBYTE                 ; the kind
 LD C,A
 INC HL
 CALL C_LIBBYTE                 ; the segment it points into
 INC HL
 CALL C_LIBGETBASE
 PUSH DE
 CALL A_LIBWORD                 ; + n
 EX (SP),HL
 ADD HL,DE
 EX DE,HL                       ; DE = the value
 POP HL
 EX (SP),HL                     ; HL = the place, (SP) = the next
 LD A,C
 OR A
 JR NZ,A_LU_RELBYTE
 CALL C_POKEW
 JR A_LU_RELDONE
A_LU_RELBYTE:
 DEC A
 LD A,D                         ; 1: HIGH
 JR Z,A_LU_RELPOKE
 LD A,E                         ; 2: LOW
A_LU_RELPOKE:
 CALL C_POKE
A_LU_RELDONE:
 POP HL
 POP BC
 DEC BC
 JR A_LU_RELNEXT
A_LU_NAMES:                     ; 4. the names looked up so far: defined
 LD DE,LI_BUCKETS
 CALL A_ITEMW
 LD HL,(A_LU_ITEM)
 ADD HL,DE
 LD B,128
A_LU_BUCKET:
 PUSH BC
 CALL A_LIBWORD                 ; DE = the chain's first (in the item)
 PUSH HL
A_LU_ENTRY:
 LD A,D
 OR E
 JR Z,A_LU_BUCKETDONE
 LD HL,(A_LU_ITEM)
 ADD HL,DE
 PUSH HL                        ; (the entry)
 LD DE,6
 ADD HL,DE
 CALL C_LIBNAMETO
 POP HL
 PUSH HL
 CALL A_LU_DEFINE
 CALL A_LU_TAILOF               ; LAST.x of its last label: also as ".x" of
 POP HL                         ;  the scope it leaves
 PUSH HL
 CALL NC,A_LU_DEFINE
 POP HL
 CALL A_LIBWORD                 ; DE = the next
 JR A_LU_ENTRY
A_LU_BUCKETDONE:
 POP HL
 POP BC
 DJNZ A_LU_BUCKET
 CALL C_MAINLINE                ; its line: the map's of names looked up later
 JP C_LIBDONE

; CD_NAME a local label of the unit's last label (LAST.x) -> CD_NAME made
; ".", the scope the unit leaves (A_SCOPE now: A_BLOCK just made it), "x",
; as A_WORD makes it there, NC; CF when not one, or longer than a name
; (never past CD_NAME).
A_LU_TAILOF:
 LD DE,LI_LAST
 CALL A_ITEMW
 LD A,D
 OR E
 SCF
 RET Z
 LD HL,(A_LU_ITEM)
 ADD HL,DE                      ; HL = LAST (length, characters)
 CALL C_LIBBYTE
 LD B,A
 LD DE,CD_NAME
 LD A,(DE)
 SUB B
 SUB 2                          ; x's length - 1
 RET C                          ; (too short)
 ADD A,4                        ; the new length: ".", the scope, x
 CP L_NAME+1
 CCF
 RET C
 LD C,A
A_LU_TAILCMP:
 INC HL
 INC DE
 CALL C_LIBBYTE
 EX DE,HL
 CP (HL)
 EX DE,HL
 SCF
 RET NZ
 DJNZ A_LU_TAILCMP
 INC DE
 LD A,(DE)
 CP '.'
 SCF
 RET NZ
 INC DE                         ; DE = x: made in CD_RTNAME, then copied
 LD HL,CD_RTNAME
 LD (HL),C                      ; (the length)
 INC HL
 LD (HL),'.'
 INC HL
 PUSH DE
 LD DE,(A_SCOPE)                ; as A_WORD: 7 bits a byte, bit 7 on
 LD A,E
 OR 080H
 LD (HL),A
 INC HL
 EX DE,HL
 ADD HL,HL
 LD A,H
 OR 080H
 LD (DE),A
 INC DE
 POP HL                         ; HL = x
A_LU_TAILREST:
 LD A,(HL)
 LD (DE),A
 INC HL
 INC DE
 OR A
 JR NZ,A_LU_TAILREST            ; (the NUL too)
 LD HL,CD_RTNAME
 LD DE,CD_NAME
 LD BC,L_NAME+2
 LDIR
 OR A
 RET

; HL = a name's entry, CD_NAME its name: its symbol, if looked up so far,
; defined (SF_LIBNAME); one of the program's, or defined already: E_DUP
; (in #ASM: reported, it goes on).
A_LU_DEFINE:
 PUSH HL
 CALL C_FINDHERE
 POP DE
 RET C                          ; not used (so far)
 CALL C_SYMKIND                 ; (SF_LIBNAME means that of an SK_ASMLABEL
 CP SK_ASMLABEL                 ;  only)
 JR NZ,A_LU_DUP
 CALL C_SYMFLAGS
 AND SF_LIBNAME+SF_DEFINED
 CP SF_LIBNAME
A_LU_DUP:
 LD A,E_DUP
 JP NZ,C_ERROR                  ; a name of the program's, or a second time
 PUSH HL
 EX DE,HL
 CALL C_LIBVALUE
 POP HL
 CALL C_DEFINEAT
 PUSH HL
 CALL C_MAINLINE                ; its line: this #ASM's (in the map: the
 EX DE,HL                       ;  #INCLUDE's)
 POP HL
 LD BC,S_LINE
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 RET

; The next word to a name outside -> A_LU_EK, A_LU_EP (0FFH: none).
A_LU_EXTPOS:
 LD A,0FFH
 LD (A_LU_EK),A
 LD HL,(A_LU_NEXT)
 LD A,H
 OR L
 RET Z
 LD HL,(A_LU_EXT)
 CALL C_LIBBYTE
 LD (A_LU_EK),A
 INC HL
 CALL A_LIBWORD
 LD (A_LU_EP),DE
 RET
; -> Z when CV_PC is the next word to a name outside. Keeps BC, DE, HL.
A_LU_ATEXT:
 LD A,(A_LU_SEG)
 PUSH BC
 LD B,A
 LD A,(A_LU_EK)
 CP B
 POP BC
 RET NZ
 PUSH HL
 PUSH DE
 LD HL,(CV_PC)
 LD DE,(A_LU_BASE)
 OR A
 SBC HL,DE
 LD DE,(A_LU_EP)
 SBC HL,DE
 POP DE
 POP HL
 RET
; That word: its name's value + n, as #ASM's DW name+n (a runtime name: the
; link fills it), then the next.
A_LU_EXTEMIT:
 LD HL,(A_LU_EXT)
 INC HL
 INC HL
 INC HL
 CALL A_LIBWORD                 ; + n
 PUSH DE
 CALL C_LIBNAMETO
 LD (A_LU_EXT),HL
 LD HL,(A_LU_NEXT)
 DEC HL
 LD (A_LU_NEXT),HL
 CALL A_NAMEVAL                 ; HL = value, DE = 0; or HL = 0, DE = the name
 POP BC
 ADD HL,BC
 CALL A_EMITWORD
 JP A_LU_EXTPOS

; DE = an offset in the item -> DE = the word there (A_LIBWORD), A the byte
; (A_ITEMB). Keep BC.
A_ITEMW:
 LD HL,(A_LU_ITEM)
 ADD HL,DE
A_LIBWORD:                      ; HL = bundle offset -> DE = the word, HL past it
 CALL C_LIBBYTE
 LD E,A
 INC HL
 CALL C_LIBBYTE
 LD D,A
 INC HL
 RET
A_ITEMB:
 LD HL,(A_LU_ITEM)
 ADD HL,DE
 JP C_LIBBYTE
