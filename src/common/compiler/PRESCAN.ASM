; Compiler - the prescan (docs/compiler.md).
;
; Reads the whole text once before the code pass, without generating code:
; - function headers: name, parameter count, typed or not (SK_FUNC);
; - the frame of each function: 2 bytes per parameter and per VAR name in
;   the body, so the code pass knows where parameter k is (IY+70H-n+2k);
; - top-level CONSTs: the name and where its expression starts (a reader
;   state after the entry). One whose value is known at once (it uses only
;   numbers and CONSTs before it) is set here, so #IF sees it as slangc's
;   preprocessor does; the others stay SK_PENDING and C_CONSTS evaluates them
;   in rounds until nothing new is known, so a CONST may be used before it
;   is defined. One that depends on itself or on an unknown name is an
;   error.
; Function bodies are skipped by matching BEGIN/[/{ with END/]/}; strings
; and comments are skipped by the lexer. Anything it does not understand is
; skipped to the next ';' and left to the code pass to report.

C_PRESCAN_FIRST:                ; A: before any runtime name is looked up,
 CALL K_IDEBLOCK                ; whether the link is for a stand-alone NEX
 INC HL
 LD A,(HL)                      ; IDE_MODE
 SUB IDE_NEXOUT
 SUB 1
 SBC A,A                        ; 0FFH for IDE_NEXOUT, else 0
 INCLUDE "host/chost_linkmode.inc"
 LD (CD_NEXOUT),A
C_PRESCAN:
 LD A,(CV_TOK)
 OR A
 RET Z
 CP T_CONST
 JR Z,C_PRE_CONST
 CP T_ID
 JR Z,C_PRE_ID
 CP T_VAR
 JP Z,C_PRE_VAR
 CP T_ARRAY
 JP Z,C_PRE_VAR
 CP T_BYTE
 JP Z,C_PRE_VAR
 CP T_WORD
 JP Z,C_PRE_VAR
 CP T_FLOAT
 JP Z,C_PRE_VAR
 CP T_ORG
 JP Z,C_PRE_ADDR
 CP T_WORK
 JP Z,C_PRE_ADDR
 CP T_OFFSET
 JP Z,C_PRE_ADDR
 CP T_MACHINE
 JP Z,C_PRE_MACHINE
 CP T_ASM                       ; #ASM: its labels
 JR NZ,C_PRESCAN_NOTASM
 CALL C_ASMBLOCK
 CALL C_NEXT
 JR C_PRESCAN
C_PRESCAN_NOTASM:
 CALL C_ISOPEN                  ; a stray block: skip it whole
 JR NZ,C_PRE_OTHER
 CALL C_PRE_BLOCK
 JR C_PRESCAN
C_PRE_OTHER:
 CALL C_PRE_SKIP
 JR C_PRESCAN
C_PRE_ID:
 CALL C_PEEKTOK
 CP '('
 JP Z,C_PRE_FUNC
 CP ':'
 JP Z,C_PRE_FUNC
 JR C_PRE_OTHER

; Skip to just after the next ';' (or to a block open / the end).
C_PRE_SKIP:
 LD A,(CV_TOK)
 OR A
 RET Z
 CP ';'
 JP Z,C_NEXT
 CALL C_ISOPEN
 RET Z
 CALL C_NEXT
 JR C_PRE_SKIP

; CONST name = expr {, name = expr}
C_PRE_CONST:
 CALL C_NEXT
C_PRE_CONST_NAME:
 CALL C_PRECONSTASM
 LD A,(CV_TOK)
 CP T_ID
 JR NZ,C_PRE_OTHER
 CALL C_FIND
 JR C,C_PRE_CONST_NEW
 LD A,E_DUP                     ; reported now: the code pass checks again
 CALL C_REPORT
 JR C_PRE_OTHER
C_PRE_CONST_NEW:
 LD A,SK_PENDING
 CALL C_ADD
 LD A,(CV_CONSTASM)             ; CONST ASM: #IF does not see it
 OR A
 LD A,SF_ASMCONST
 CALL NZ,C_SETFLAG
 PUSH HL
 CALL C_NEXT
 POP HL
 LD A,(CV_TOK)
 CP '='
 JR Z,C_PRE_CONST_EQ
 INC HL                         ; no '=': a plain CONST without a reader
 INC HL                         ; block; the code pass reports the error
 LD (HL),SK_CONST
 JR C_PRE_OTHER
C_PRE_CONST_EQ:
 PUSH HL
 CALL C_PEEKTOK
 POP HL
 CP '['
 JR Z,C_PRE_CONST_LIST
 CP '{'
 JR Z,C_PRE_CONST_LIST
 CP T_BEGIN
 JR Z,C_PRE_CONST_LIST
 ; the reader state at '=' goes right after the entry
 LD DE,(CV_SYMTOP)
 PUSH HL
 PUSH DE
 LD BC,S_AUX
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 EX DE,HL
 CALL C_SAVEREADER
 POP HL
 LD DE,RB_SIZE
 ADD HL,DE
 LD (CV_SYMTOP),HL
 POP HL
 ; pass over the expression with the real parser (no code in a CONST), so
 ; the prescan stops where the code pass will, ';' or not. A directive
 ; read before its end (no ';' yet) sees the CONST unknown: an #IF that
 ; uses it is an error (C_NAME_PENDING; as slangc's main 612d67c).
 PUSH HL
 CALL C_NEXT
 CALL C_PRECONST
 EX DE,HL
 POP HL
 LD A,(CV_UNRESOLVED)
 OR A
 CALL Z,C_CONSTKNOWN            ; known now
 LD A,(CV_TOK)
C_PRE_CONST_MORE:
 CP ','
 JP NZ,C_PRESCAN_SEMI
 CALL C_NEXT
 JP C_PRE_CONST_NAME
; CONST NAME = [list]: a word array whose address the code pass
; gives (C_CONSTLIST); a use before it chains at S_AUX (SF_DEFER, the value
; the symbol itself until then: A_FIXUP sees it not placed). Not a constant:
; a CONST or #IF that uses it is an error (C_NAME, C_VARADDR).
C_PRE_CONST_LIST:
 PUSH HL
 INC HL
 INC HL
 LD (HL),SK_GVAR                ; S_KIND
 INC HL
 LD (HL),SF_ARRAY+SF_DEFER      ; S_FLAGS
 INC HL
 POP DE
 LD (HL),E                      ; S_VALUE
 INC HL
 LD (HL),D
 INC HL
 INC HL
 INC HL
 LD (HL),1                      ; S_COUNT: one index (S_AUX 0: C_ADD)
 CALL C_NEXT                    ; past '='
 CALL C_PRE_BODY                ; the list, to after its close
 LD A,(CV_TOK)
 JR C_PRE_CONST_MORE

; VAR [type] name {, [type] name} [;] (as C_VARDECL)
; VAR / ARRAY [type] name [[n]][[m]] [:addr] [= value | = {list}] {, ...}
; [;] (as C_VARDECL; the values are constants, read with the parser so the
; next item starts where the code pass will see it)
C_PRE_VAR:
 LD A,(CV_TOK)
 CP T_VAR
 JR Z,C_PRE_VAR_NEXT
 CP T_ARRAY
 JR NZ,C_PRE_VAR_NAME
C_PRE_VAR_NEXT:
 CALL C_NEXT
C_PRE_VAR_NAME:
 LD A,(CV_TOK)
 CP T_BYTE
 JR Z,C_PRE_VAR_NEXT
 CP T_WORD
 JR Z,C_PRE_VAR_NEXT
 CP T_FLOAT
 JR Z,C_PRE_VAR_NEXT
 CP T_ID
 JP NZ,C_PRE_OTHER
 CALL C_NEXT
C_PRE_VAR_DIM:
 LD A,(CV_TOK)
 CP T_ABRACK
 JR NZ,C_PRE_VAR_ADDR
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ']'
 CALL NZ,C_CONSTEXPR
 LD A,(CV_TOK)
 CP ']'
 CALL Z,C_NEXT
 JR C_PRE_VAR_DIM
C_PRE_VAR_ADDR:
 CP ':'
 JR NZ,C_PRE_VAR_INIT
 CALL C_NEXT
 CALL C_CONSTEXPR
 LD A,(CV_TOK)
C_PRE_VAR_INIT:
 CP '='
 JR NZ,C_PRE_VAR_MORE
 CALL C_NEXT
 CALL C_ISOPEN                  ; { [ BEGIN: a list (C_DECL_VALUES)
 JR Z,C_PRE_VAR_LIST
 CALL C_CONSTEXPR
 JR C_PRE_VAR_MORE
C_PRE_VAR_LIST:
 CALL C_PRE_BODY                ; { ... }
C_PRE_VAR_MORE:
 LD A,(CV_TOK)
 CP ','
 JR Z,C_PRE_VAR_NEXT
 JR C_PRESCAN_SEMI

; ORG / WORK expr [;]
C_PRE_ADDR:
 CALL C_NEXT
 CALL C_CONSTEXPR
; Optional ';', then the next top-level item.
C_PRESCAN_SEMI:
 LD A,(CV_TOK)
 CP ';'
 JP NZ,C_PRESCAN
 CALL C_NEXT
 JP C_PRESCAN

; NAME [:type] ( params ) [static] BEGIN ... END [(e)] [;]
C_PRE_FUNC:
 CALL C_FIND
 JR C,C_PRE_FUNC_NEW
 LD HL,0                        ; defined twice: the code pass reports it
 JR C_PRE_FUNC_HEAD
C_PRE_FUNC_NEW:
 LD A,SK_FUNC
 CALL C_ADD
C_PRE_FUNC_HEAD:
 PUSH HL                        ; symbol or 0
 XOR A
 LD (CV_SCAN),A
 LD (CV_PFPEND),A
 LD (CV_PFMASK),A
 LD (CV_PFBYTES),A
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ':'
 JR NZ,C_PRE_FUNC_PAREN
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_WORD
 JR Z,C_PRE_FUNC_RTYPE
 CP T_FLOAT
 LD A,SF_TYPED+SF_FRET
 JR Z,C_PRE_FUNC_RTYPE+2
 LD A,(CV_TOK)
 CP T_BYTE
 JP NZ,C_PRE_MFUNC_ADDR         ; NAME:address(n): MACHINE
C_PRE_FUNC_RTYPE:
 LD A,SF_TYPED
 LD (CV_SCAN),A
 CALL C_NEXT
C_PRE_FUNC_PAREN:
 LD A,(CV_TOK)
 CP '('
 JP NZ,C_PRE_FUNC_BAD
 LD C,0                         ; parameters
C_PRE_FUNC_PARAM:
 PUSH BC
 CALL C_NEXT
 POP BC
 LD A,(CV_TOK)
 CP T_NUM                       ; NAME(n) ...: MACHINE with a CODE body
 JP Z,C_PRE_MFUNC_CODE
 CP ')'
 JR Z,C_PRE_FUNC_PDONE
 CP ','
 JR Z,C_PRE_FUNC_PARAM
 CP T_ID
 JR Z,C_PRE_FUNC_PNAME
 CP T_WORD
 JR Z,C_PRE_FUNC_PTYPE
 CP T_FLOAT
 JR NZ,C_PRE_FUNC_NOTF
 LD (CV_PFPEND),A               ; (not 0)
 JR C_PRE_FUNC_PTYPE
C_PRE_FUNC_NOTF:
 CP T_BYTE
 JP NZ,C_PRE_FUNC_BAD
C_PRE_FUNC_PTYPE:
 LD HL,CV_SCAN
 SET 4,(HL)                     ; SF_TYPED
 JR C_PRE_FUNC_PARAM
C_PRE_FUNC_PNAME:                ; p or p[] (a pointer)
 INC C
 PUSH BC
 CALL C_NEXT
 POP BC
 LD A,(CV_TOK)
 CP T_ABRACK
 JR NZ,C_PRE_FUNC_PAFTER
 XOR A                          ; FLOAT p[]: an address, a word
 LD (CV_PFPEND),A
 PUSH BC
 CALL C_NEXT                    ; ']'
 CALL C_NEXT
 POP BC
 LD A,(CV_TOK)
C_PRE_FUNC_PAFTER:
 CALL C_PRE_PSIZE
 CP ')'
 JR Z,C_PRE_FUNC_PDONE
 CP ','
 JR Z,C_PRE_FUNC_PARAM
 JP C_PRE_FUNC_BAD
C_PRE_FUNC_PDONE:
 PUSH BC
 CALL C_NEXT
 POP BC
 ; static declarations up to the body
C_PRE_FUNC_STATIC:
 CALL C_ISOPEN
 JR Z,C_PRE_FUNC_BODY
 LD A,(CV_TOK)
 OR A
 JR Z,C_PRE_FUNC_BAD
 PUSH AF
 PUSH BC
 CALL C_NEXT
 POP BC
 POP AF
 CP '='                         ; = {list} ([ ], BEGIN END): not the body
 JR NZ,C_PRE_FUNC_STATIC
 CALL C_ISOPEN
 JR NZ,C_PRE_FUNC_STATIC
 PUSH BC
 CALL C_PRE_BODY
 POP BC
 JR C_PRE_FUNC_STATIC
C_PRE_FUNC_BODY:
 PUSH BC
 CALL C_PRE_BODY                ; -> A = local bytes
 POP BC
 LD B,A
 LD A,(CV_PFBYTES)
 ADD A,B
 JR NC,C_PRE_FUNC_FRAME
C_PRE_FUNC_BIG:
 LD A,0FFH                      ; the code pass reports > 240
C_PRE_FUNC_FRAME:
 POP HL
 LD B,A
 LD A,H
 OR L
 JP Z,C_PRESCAN
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD (HL),C
 INC HL
 LD (HL),B
 INC HL
 INC HL
 INC HL
 LD A,(CV_PFMASK)               ; S_TYPE
 LD (HL),A
 POP HL
 LD A,(CV_SCAN)
 CALL C_SETFLAG
 JP C_PRESCAN

; Parameter C (1-based) is read: its size into CV_PFBYTES (3 for a FLOAT
; value, 2 for the rest) and its bit into CV_PFMASK. Keeps A, BC.
C_PRE_PSIZE:
 PUSH AF
 PUSH BC
 LD A,(CV_PFPEND)
 OR A
 JR Z,C_PRE_PSIZE_W
 LD A,080H                      ; bit C-1
C_PRE_PSIZE_BIT:
 RLCA
 DEC C
 JR NZ,C_PRE_PSIZE_BIT
 LD HL,CV_PFMASK
 OR (HL)
 LD (HL),A
 LD A,1
C_PRE_PSIZE_W:
 ADD A,2
 LD HL,CV_PFBYTES
 ADD A,(HL)
 LD (HL),A
 XOR A
 LD (CV_PFPEND),A
 POP BC
 POP AF
 RET
C_PRE_FUNC_BAD:
 POP HL
 JP C_PRE_OTHER

; MACHINE name[(n)][:address] {, ...} [;]
C_PRE_MACHINE:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_ID
 JP NZ,C_PRE_OTHER
 CALL C_FIND
 JR NC,C_PRE_MACHINE_OLD
 LD A,SK_FUNC
 CALL C_ADD
C_PRE_MACHINE_OLD:
 CALL C_SYMKIND                 ; another kind of name: left alone (the code
 CP SK_FUNC                     ; pass reports it)
 JR Z,C_PRE_MACHINE_FUNC
 LD HL,0
C_PRE_MACHINE_FUNC:
 PUSH HL
 CALL C_NEXT
 CALL C_PRE_MCOUNT              ; -> A = n
 POP HL
 CALL C_PRE_MSET
 LD A,(CV_TOK)
 CP ':'
 JR NZ,C_PRE_MACHINE_NEXT
 CALL C_NEXT
 CALL C_CONSTEXPR
C_PRE_MACHINE_NEXT:
 LD A,(CV_TOK)
 CP ','
 JR Z,C_PRE_MACHINE
 JP C_PRESCAN_SEMI

; [( [n] )] -> A = n (0 when not given).
C_PRE_MCOUNT:
 LD A,(CV_TOK)
 CP '('
 LD A,0
 RET NZ
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_NUM
 LD A,0
 JR NZ,C_PRE_MCOUNT_CLOSE
 LD A,(CV_TOKVAL)
 PUSH AF
 CALL C_NEXT
 POP AF
C_PRE_MCOUNT_CLOSE:
 PUSH AF
 LD A,(CV_TOK)
 CP ')'
 CALL Z,C_NEXT
 POP AF
 RET

; HL = symbol (0: a second definition), A = n: a MACHINE function.
C_PRE_MSET:
 LD B,A
 LD A,H
 OR L
 RET Z
 CALL C_SYMFLAGS                ; declared before (MACHINE F(n);, its body
 AND SF_MACHINE                 ;  later): the same count
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 JR Z,C_PRE_MSET_NEW
 LD A,(HL)
 CP B
 JR Z,C_PRE_MSET_NEW
 PUSH HL
 PUSH BC
 LD A,E_ARGCOUNT
 CALL C_REPORT
 POP BC
 POP HL
C_PRE_MSET_NEW:
 LD (HL),B
 POP HL
 LD A,SF_MACHINE
 JP C_SETFLAG

; NAME:address(n) [;] (the symbol on the stack)
C_PRE_MFUNC_ADDR:
 CALL C_CONSTEXPR
 CALL C_PRE_MCOUNT
 POP HL
 CALL C_PRE_MSET
 JP C_PRESCAN_SEMI

; NAME(n) [static decls] [ [ CODE(...) ] ] [;] (n current, the symbol on
; the stack)
C_PRE_MFUNC_CODE:
 LD A,(CV_TOKVAL)
 PUSH AF
 CALL C_NEXT                    ; ')'
 CALL C_NEXT
 POP AF
 POP HL
 CALL C_PRE_MSET
C_PRE_MFUNC_STATIC:
 LD A,(CV_TOK)
 OR A
 RET Z
 CP ';'
 JP Z,C_PRESCAN_SEMI
 CALL C_ISOPEN
 JR Z,C_PRE_MFUNC_BODY
 CALL C_NEXT
 JR C_PRE_MFUNC_STATIC
C_PRE_MFUNC_BODY:
 CALL C_PRE_BODY
 JP C_PRESCAN

; The current token opens the body: skip to its close, counting the names
; declared by VAR (and BYTE/WORD) inside. Then an optional (value) and ';'.
; -> A = 2 * names (255 when more than 127).
C_PRE_BODY:
 LD B,0                         ; depth
 LD C,0                         ; bytes of the locals
 XOR A
 LD (CV_PFPEND),A
 XOR A
 LD (CV_PRESUB),A
 LD (CV_PRENOCOUNT),A
C_PRE_BODY_TOK:
 LD A,(CV_TOK)                  ; a[ ... ]: a subscript, not a block
 CP T_ASM                       ; #ASM in a function: its labels
 JR NZ,C_PRE_BODY_NOTASM
 PUSH BC
 CALL C_ASMBLOCK
 POP BC
 JP C_PRE_BODY_NEXT
C_PRE_BODY_NOTASM:
 CP T_ABRACK
 JR Z,C_PRE_BODY_SUBIN
 CP ']'
 JR NZ,C_PRE_BODY_0
 LD A,(CV_PRESUB)
 OR A
 JR Z,C_PRE_BODY_0
 DEC A
 JR C_PRE_BODY_SUB
C_PRE_BODY_SUBIN:
 LD A,(CV_PRESUB)
 INC A
C_PRE_BODY_SUB:
 LD (CV_PRESUB),A
 JR C_PRE_BODY_NEXT
C_PRE_BODY_0:
 CALL C_ISOPEN
 JR NZ,C_PRE_BODY_1
 INC B
 JR C_PRE_BODY_NEXT
C_PRE_BODY_1:
 CALL C_ISCLOSE
 JR NZ,C_PRE_BODY_2
 DEC B
 JP Z,C_PRE_BODY_END
 JR C_PRE_BODY_NEXT
C_PRE_BODY_2:
 OR A
 JP Z,C_PRE_BODY_DONE           ; end of the text inside the body
 CP T_ARRAY                     ; ARRAY [type]: static room, not counted
 JR Z,C_PRE_BODY_ARRAY
 CP T_VAR
 JR Z,C_PRE_BODY_VAR
 CP T_BYTE
 JR Z,C_PRE_BODY_TYPED
 CP T_FLOAT
 JR Z,C_PRE_BODY_TYPED
 CP T_WORD
 JR NZ,C_PRE_BODY_NEXT
C_PRE_BODY_TYPED:               ; BYTE x / WORD x: counted
 XOR A
 LD (CV_PRENOCOUNT),A
 JR C_PRE_BODY_VAR1
C_PRE_BODY_ARRAY:                ; read as VAR, its names not counted
 LD A,1
 JR C_PRE_BODY_DECL
C_PRE_BODY_NEXT:
 PUSH BC
 CALL C_NEXT
 POP BC
 JR C_PRE_BODY_TOK
; VAR [type] name ... {, [type] name ...} ;
C_PRE_BODY_VAR:
 XOR A
C_PRE_BODY_DECL:
 LD (CV_PRENOCOUNT),A
C_PRE_BODY_MORE:
 PUSH BC
 CALL C_NEXT
 POP BC
C_PRE_BODY_VAR1:
 LD A,(CV_TOK)
 CP T_BYTE
 JR Z,C_PRE_BODY_MORE
 CP T_WORD
 JR Z,C_PRE_BODY_MORE
 CP T_FLOAT
 JR NZ,C_PRE_BODY_NOTF
 LD A,1
 LD (CV_PFPEND),A
 JR C_PRE_BODY_MORE
C_PRE_BODY_NOTF:
 CP T_ID
 JP NZ,C_PRE_BODY_TOK
 LD A,(CV_PRENOCOUNT)
 OR A
 JR NZ,C_PRE_BODY_COUNTED
 LD A,(CV_PFPEND)               ; bytes: 2, a FLOAT 3 (FLOAT p[] too: the
 ADD A,2                        ; frame is only a little larger)
 ADD A,C
 LD C,A
 JR NC,C_PRE_BODY_COUNTED
 LD C,0FFH                      ; the code pass reports > 240
C_PRE_BODY_COUNTED:
 XOR A
 LD (CV_PFPEND),A
 ; as the code pass: [ ] [n] :addr = value, then ',' brings another name;
 ; anything else ends the declaration (its ';' is optional) and is looked
 ; at as usual
 LD DE,0                        ; D = ( [ depth, E = 1 after ':' or '='
C_PRE_BODY_REST:
 PUSH BC
 PUSH DE
 CALL C_NEXT
 POP DE
 POP BC
C_PRE_BODY_RESTTOK:
 LD A,(CV_TOK)
 OR A                           ; the end of the text
 JP Z,C_PRE_BODY_TOK
 CP '('
 JR Z,C_PRE_BODY_IN
 CP T_ABRACK
 JR Z,C_PRE_BODY_IN
 CP ')'
 JR Z,C_PRE_BODY_OUT
 CP ']'
 JR Z,C_PRE_BODY_OUT
 INC D
 DEC D
 JR NZ,C_PRE_BODY_REST
 CP ','
 JR Z,C_PRE_BODY_MORE
 CP ':'
 JR Z,C_PRE_BODY_VALUE
 CP '='
 JR Z,C_PRE_BODY_EQ
 DEC E                          ; after the name: anything else ends it
 INC E
 JP Z,C_PRE_BODY_TOK
 OR A                           ; in a value: up to ';', a block or the
 JP Z,C_PRE_BODY_TOK            ; next declaration (';' is optional)
 CP T_VAR
 JP Z,C_PRE_BODY_TOK
 CP T_ARRAY
 JP Z,C_PRE_BODY_TOK
 CP T_BYTE
 JP Z,C_PRE_BODY_TOK
 CP T_WORD
 JP Z,C_PRE_BODY_TOK
 CP T_FLOAT
 JP Z,C_PRE_BODY_TOK
 CP ';'
 JP Z,C_PRE_BODY_TOK
 CALL C_ISCLOSE
 JP Z,C_PRE_BODY_TOK
 CALL C_ISOPEN
 JP Z,C_PRE_BODY_TOK
 JR C_PRE_BODY_REST
C_PRE_BODY_VALUE:
 LD E,1
 JR C_PRE_BODY_REST
C_PRE_BODY_EQ:                  ; = {list} ([ ], BEGIN END): initial values,
 LD E,1                         ;  not a block: their WORD / BYTE are no
 PUSH BC                        ;  locals
 PUSH DE
 CALL C_NEXT
 POP DE
 POP BC
 CALL C_ISOPEN
 JR NZ,C_PRE_BODY_RESTTOK
 PUSH BC
 PUSH DE
 CALL C_PRE_SKIPLIST
 POP DE
 POP BC
 JR C_PRE_BODY_REST
C_PRE_BODY_IN:
 INC D
 JP C_PRE_BODY_REST
C_PRE_BODY_OUT:                  ; at depth 0 it closes the block: the end
 INC D
 DEC D
 JP Z,C_PRE_BODY_TOK
 DEC D
 JP C_PRE_BODY_REST
C_PRE_BODY_END:
 PUSH BC
 CALL C_NEXT                    ; past the close
 POP BC
 LD A,(CV_TOK)
 CP '('
 JR NZ,C_PRE_BODY_DONE
 LD B,1                         ; END(value): skip the parentheses
C_PRE_BODY_PAREN:
 PUSH BC
 CALL C_NEXT
 POP BC
 LD A,(CV_TOK)
 OR A
 JR Z,C_PRE_BODY_DONE
 CP '('
 JR NZ,C_PRE_BODY_P1
 INC B
C_PRE_BODY_P1:
 CP ')'
 JR NZ,C_PRE_BODY_PAREN
 DJNZ C_PRE_BODY_PAREN
 PUSH BC
 CALL C_NEXT
 POP BC
C_PRE_BODY_DONE:
 LD A,C
 RET

; The open current: to its close (current; nested ones counted), or to the
; end of the text. B changed.
C_PRE_SKIPLIST:
 LD B,0
C_PRE_SKIPLIST_TOK:
 CALL C_ISOPEN
 JR NZ,C_PRE_SKIPLIST_1
 INC B
 JR C_PRE_SKIPLIST_NEXT
C_PRE_SKIPLIST_1:
 CALL C_ISCLOSE
 JR NZ,C_PRE_SKIPLIST_2
 DEC B
 RET Z
 JR C_PRE_SKIPLIST_NEXT
C_PRE_SKIPLIST_2:
 OR A
 RET Z
C_PRE_SKIPLIST_NEXT:
 PUSH BC
 CALL C_NEXT
 POP BC
 JR C_PRE_SKIPLIST_TOK

; A stray block at the top level: skip it.
C_PRE_BLOCK:
 CALL C_PRE_BODY
 RET

; ---------------------------------------------------------------------------
; Evaluate the pending CONSTs in rounds.
C_CONSTS:
 XOR A
 LD (CV_CHANGED),A
 LD HL,CD_SYM
C_CONSTS_NEXT:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR NC,C_CONSTS_ROUND
 CALL C_SYMKIND
 CP SK_PENDING
 JR NZ,C_CONSTS_SKIP
 PUSH HL
 CALL C_EVALCONST
 POP HL
C_CONSTS_SKIP:
 CALL C_SYMSKIP
 JR C_CONSTS_NEXT
C_CONSTS_ROUND:
 LD A,(CV_CHANGED)
 OR A
 JR NZ,C_CONSTS
 LD HL,CV_RTCONST               ; no progress: a name the program has not
 LD A,(HL)                      ;  may be the runtime's (after
 LD (HL),1                      ;  the program's own, as slangc)
 OR A
 JR Z,C_CONSTS
 LD (HL),0
 ; still no progress: what is still pending is an error
 LD HL,CD_SYM
C_CONSTS_LEFT:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET NC
 CALL C_SYMKIND
 CP SK_PENDING
 JR NZ,C_CONSTS_LEFT_SKIP
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 PUSH HL
 LD DE,RB_SRC                   ; the saved source, for the message
 ADD HL,DE
 LD A,(HL)
 LD (CV_SRC),A
 POP HL
 LD DE,RB_LINENO                ; and the saved line number
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (CV_LINENO),DE
 LD A,E_CONSTLOOP
 CALL C_REPORT
 POP HL
C_CONSTS_LEFT_SKIP:
 CALL C_SYMSKIP
 JR C_CONSTS_LEFT

; HL = SK_PENDING symbol: try to evaluate it now.
C_EVALCONST:
 LD A,SF_BUSY
 CALL C_SETFLAG
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL C_LOADREADER
 CALL C_NEXT                    ; past '='
 CALL C_PRECONST                ; HL = value
 POP DE                         ; DE = symbol
 EX DE,HL                       ; HL = symbol, DE = value
 PUSH HL
 INC HL
 INC HL
 INC HL
 LD A,(HL)
 AND 0FFH-SF_BUSY
 LD (HL),A
 POP HL
 LD A,(CV_UNRESOLVED)
 OR A
 RET NZ
 CALL C_CONSTKNOWN
 LD A,1
 LD (CV_CHANGED),A
 RET

; HL = SK_PENDING symbol, DE = its value: it becomes SK_CONST. The reader
; block stays, so mark it in the flags. Keeps HL.
C_CONSTKNOWN:
 LD BC,(CV_LABELSYM)
 LD A,B
 OR C
 JR NZ,C_CONSTALIAS
C_CONSTKNOWN_SET:
 CALL C_FLOATOP                 ; the value: an integer or a FLOAT
 DB FOP_CONSTSET
 PUSH HL
 INC HL
 INC HL
 LD (HL),SK_CONST
 INC HL
 SET 7,(HL)                     ; SF_DEFINED: has a reader block
 POP HL
 RET

; ---------------------------------------------------------------------------
; CONST x = #ASM label [+/- n]: an alias, SK_ALIAS, filled after the
; code pass (A_FIXUP).

; A CONST's value, the reader after '=' -> HL. A #ASM label (or alias) in
; it counts as 0 and is kept in CV_LABELSYM (0FFFFH: two).
C_PRECONST:
 LD HL,0
 LD (CV_LABELSYM),HL
 XOR A
 LD (CV_UNRESOLVED),A
 INC A
 LD (CV_ALLOWLABEL),A
 CALL C_CONSTVAL                ; (a FLOAT too: FOP_CONSTSET)
 LD HL,(CV_VAL)
 XOR A
 LD (CV_ALLOWLABEL),A
 RET

; HL = SK_PENDING symbol, DE = its value with the label as 0. The value is
; read again by its tokens: it must be the label itself, then at most '+'
; or '-' and one number or name, ending where the value ended. Then the
; symbol becomes the alias (value n, the label at S_COUNT, its chain at
; S_AUX empty).
C_CONSTALIAS:
 LD (CV_LABELN),DE
 LD A,(CV_LABELSYM+1)
 INC A
 JR Z,C_CONSTALIAS_BAD          ; two labels
 PUSH HL
 LD HL,CV_LABELPOS              ; where the value ended
 CALL C_SAVEREADER
 POP HL
 PUSH HL
 LD DE,S_AUX                    ; its reader block: '=' again
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL C_LOADREADER
 CALL C_NEXT
 CALL C_LABELSHAPE
 PUSH AF
 LD HL,CV_LABELPOS
 CALL C_LOADREADER
 POP AF
 POP HL
 JR NZ,C_CONSTALIAS_BAD
 LD DE,(CV_LABELN)
 CALL C_SETVALUE
 PUSH HL
 INC HL
 INC HL
 LD (HL),SK_ALIAS
 LD DE,S_AUX-S_KIND
 ADD HL,DE
 XOR A
 LD (HL),A
 INC HL
 LD (HL),A
 INC HL
 LD DE,(CV_LABELSYM)
 LD (HL),E
 INC HL
 LD (HL),D
 EX DE,HL                       ; a runtime name's alias: the piece is
 CALL C_SYMKIND                 ;  linked even if the alias is not used
 CP SK_RUNTIME                  ; 
 LD A,SF_RTROOT
 CALL Z,C_SETFLAG
 POP HL
 RET
C_CONSTALIAS_BAD:
 PUSH HL
 LD A,E_LABELEXPR
 CALL C_REPORT
 POP HL
 LD DE,0
 JP C_CONSTKNOWN_SET

; The value's first token current -> Z when it is: the label, ['+' | '-'
; a number or a name], and the reader is then where the value ended.
C_LABELSHAPE:
 LD A,(CV_TOK)
 CP T_ID
 RET NZ
 CALL C_FIND
 JR NC,C_LABELSHAPE_SYM
 CALL C_RTNAMEOF                ; a runtime name
 JR C,C_LABELSHAPE_NO
C_LABELSHAPE_SYM:
 LD DE,(CV_LABELSYM)
 OR A
 SBC HL,DE
 RET NZ
 CALL C_NEXT
 LD A,(CV_TOK)
 CP '+'
 JR Z,C_LABELSHAPE_OP
 CP '-'
 JR NZ,C_LABELSHAPE_END
C_LABELSHAPE_OP:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_NUM
 JR Z,C_LABELSHAPE_TERM
 CP T_ID
 RET NZ
C_LABELSHAPE_TERM:
 CALL C_NEXT
C_LABELSHAPE_END:               ; the same place: line pointer, line, source
 LD HL,CV_TOK+3
 LD DE,CV_LABELPOS+3
 LD B,4
C_LABELSHAPE_CMP:
 LD A,(DE)
 CP (HL)
 RET NZ
 INC HL
 INC DE
 DJNZ C_LABELSHAPE_CMP
 LD A,(CV_LABELPOS+RB_SRC)
 LD HL,CV_SRC
 CP (HL)
 RET
C_LABELSHAPE_NO:
 OR 1
 RET

; CONST ASM name = value (slangc: the name as the assembler's EQU too). The
; IDE's #ASM reads a CONST's name anyway, so the word ASM is passed over and
; the CONST is an ordinary one; CV_CONSTASM says it was there (a [list] is
; then an error, as in a function: C_CONSTLIST, C_CONSTASM). A CONST named
; ASM (CONST ASM = 1) is not this: no name follows.
C_CONSTASM:                     ; the code pass
 CALL C_ISCONSTASM
 RET NZ
 LD A,(CV_FUNC+1)
 OR A
 LD A,E_CONSTASM
 JP NZ,C_ERROR
 JP C_NEXT
C_PRECONSTASM:                  ; the prescan (the code pass reports)
 CALL C_ISCONSTASM
 RET NZ
 JP C_NEXT
; -> Z when the token is the name ASM and a name follows; CV_CONSTASM set so.
C_ISCONSTASM:
 XOR A
 LD (CV_CONSTASM),A
 LD A,(CV_TOK)
 CP T_ID
 RET NZ
 LD HL,CD_NAME
 LD DE,C_ASMWORD
 LD B,4
C_ISCONSTASM_CMP:
 LD A,(DE)
 CP (HL)
 RET NZ
 INC HL
 INC DE
 DJNZ C_ISCONSTASM_CMP
 CALL C_PEEKTOK
 CP T_ID
 RET NZ
 LD A,1
 LD (CV_CONSTASM),A
 XOR A
 RET
C_ASMWORD:
 DB 3,"ASM"
