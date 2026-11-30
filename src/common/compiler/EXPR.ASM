; Compiler - expressions.
;
; A value is either a constant (CV_CONST = 1, CV_VAL) that has not been
; emitted yet, or in HL at run time (CV_CONST = 0). Binary operators keep
; their left operand on a small expression stack (CD_BUF, 3 bytes an entry):
; a constant, or "pushed on the Z80 stack" with the output address right
; after the PUSH HL. If the right operand turns out constant, that PUSH is
; taken back. Operators then work on HL = left, DE = right, as in the
; cross compiler (HL main, DE second, PUSH/POP; docs/compiler.md).
;
; Precedence, high to low (as slangc): postfix ++ --; unary (++ -- - + NOT
; CPL HIGH LOW &); * / MOD << >> and the signed .*. ./. .MOD. .<<. .>>.;
; + -; < > <= >= (unsigned) and .<. .>. .<=. .>=. (signed); == <> !=;
; AND OR XOR; &&; ||; ?:; assignment (= += -= *= /=, in C_NAME_VAR).

ES_BASE         EQU CD_BUF
ES_LIMIT        EQU CD_BUF+255
CV_ESP          EQU CV_END              ; expression stack pointer (word)
CV_CONSTMODE    EQU CV_END+2            ; 1: only constants (CONST, ORG, WORK)
CV_UNRESOLVED   EQU CV_END+3            ; prescan: a CONST not known yet was used
CV_PEEKING      EQU CV_END+4            ; 1 while C_PEEKTOK reads ahead: no errors
CV_LVSYM        EQU CV_END+5            ; the last variable loaded (word),
CV_LVPC         EQU CV_END+7            ; where its load starts (word)
CV_LVEND        EQU CV_END+9            ; and ends (word): for (X) = value
CV_SCOP         EQU CV_END+11           ; && / ||: the deciding JP cc
CV_SCRIGHT      EQU CV_END+12           ; and the right operand's routine (word)
CV_PREINC       EQU CV_END+14           ; prefix ++ (T_INC) / -- (T_DEC) pending
CV_ADDRONLY     EQU CV_END+15           ; &a[i]: the element's address, not its value

OP_ADD  EQU 0
OP_SUB  EQU 1
OP_MUL  EQU 2
OP_DIV  EQU 3
OP_MOD  EQU 4
OP_SHL  EQU 5
OP_SHR  EQU 6
OP_AND  EQU 7
OP_OR   EQU 8
OP_XOR  EQU 9
OP_EQ   EQU 10
OP_NE   EQU 11
OP_LT   EQU 12
OP_GT   EQU 13
OP_LE   EQU 14
OP_GE   EQU 15
OP_SDIV EQU 16                  ; signed: through the runtime
OP_SMOD EQU 17
OP_SSHL EQU 18
OP_SSHR EQU 19
OP_SLT  EQU 20
OP_SGT  EQU 21
OP_SLE  EQU 22
OP_SGE  EQU 23

; ---------------------------------------------------------------------------
; Constant expression -> HL. Code is an error.
C_CONSTEXPR:
 CALL C_CONSTANY
 CALL C_INTONLY
 LD HL,(CV_VAL)
 RET
; A CONST's value: as C_CONSTANY, but a {list} is not supported yet. It is
; read to its close first, so the error does not end the function (in the
; prescan C_ERROR returns from here, so the CONST is not left pending).
C_CONSTVAL:
 CALL C_ISOPEN
 JR NZ,C_CONSTANY
C_CONSTVAL_LIST:
 CALL C_NEXT
 CALL C_ISCLOSE
 JR Z,C_CONSTVAL_END
 OR A                           ; (or the end of the text)
 JR NZ,C_CONSTVAL_LIST
 JR C_CONSTVAL_ERR
C_CONSTVAL_END:
 CALL C_NEXT
C_CONSTVAL_ERR:
 LD A,E_UNSUPPORTED
 JP C_ERROR
; A constant expression of either type (CV_VAL, CV_VALA, CV_TYPE).
C_CONSTANY:
 LD A,(CV_CONSTMODE)
 PUSH AF
 LD A,1
 LD (CV_CONSTMODE),A
 CALL C_EXPR
 POP AF
 LD (CV_CONSTMODE),A
 LD A,(CV_CONST)                ; code was made (&local, a function's
 OR A                           ; address ...): not a constant
 JR NZ,C_CONSTEXPR_OK
 LD A,2
 LD (CV_UNRESOLVED),A
 LD A,E_NOTCONST
 CALL C_ERROR                   ; (the prescan goes on)
C_CONSTEXPR_OK:
 RET

; Expression whose value must end up in HL.
C_EXPRHL:
 CALL C_EXPR
; Make sure the value is in HL.
C_TOHL:
 CALL C_INTONLY
 LD A,(CV_CONST)
 OR A
 RET Z
 XOR A
 LD (CV_CONST),A
 LD HL,(CV_VAL)
 LD A,021H                      ; LD HL,nn
 JP C_EMITAW

C_SETCONST:                     ; HL = value
 LD (CV_VAL),HL
 XOR A
 LD (CV_TYPE),A
 INC A
 LD (CV_CONST),A
 RET

; An integer is needed here: a FLOAT value is an error (reported at once
; in an #IF line, which only the prescan reads).
C_INTONLY:
 LD A,(CV_TYPE)
 OR A
 RET Z
 LD A,(CV_PPLINE)
 OR A
 LD A,E_FLOAT
 JP Z,C_ERROR
 JP C_REPORT

; The value as an integer in HL: a FLOAT through FTOI (an assignment).
C_TOINT:
 LD A,(CV_TYPE)
 OR A
 JR Z,C_TOHL
 CALL C_FLOATOP
 DB FOP_FTOI
 RET

; HL = variable symbol, the value current: converted to the variable's
; type and stored (it stays in HL, or AHL).
C_SETVAR:
 CALL C_SYMTYPE
 RRA
 JR C,C_SETVAR_F
 PUSH HL
 CALL C_TOINT
 POP HL
 JP C_STOREVAR
C_SETVAR_F:
 PUSH HL
 CALL C_FLOATOP
 DB FOP_TOAHL
 POP HL
 CALL C_FLOATOP
 DB FOP_STOREVAR
 RET

; ---------------------------------------------------------------------------
; c ? a : b (a is a whole expression, b another ?:). Only the chosen side
; runs; between constants the choice is made here.
C_EXPR:
 CALL C_LOGOR
 LD A,(CV_TOK)
 CP '?'
 RET NZ
 CALL C_INTONLY                 ; (between constants: integers only)
 CALL C_NEXT
 LD A,(CV_CONSTMODE)
 OR A
 JR Z,C_TERN_CODE
 LD HL,(CV_VAL)
 PUSH HL
 CALL C_EXPR
 CALL C_INTONLY
 LD HL,(CV_VAL)
 PUSH HL
 CALL C_EXPECT_COLON
 CALL C_EXPR
 CALL C_INTONLY
 POP DE                         ; a
 POP HL                         ; c
 LD A,H
 OR L
 RET Z                          ; false: b is the value
 EX DE,HL
 JP C_SETCONST
C_TERN_CODE:
 CALL C_TOHL
 CALL C_TESTJP
 DB 0CAH                        ; JP Z,b
 PUSH HL
 CALL C_EXPRHL
 LD A,0C3H                      ; JP end
 LD HL,0
 CALL C_JUMPCHAIN
 EX (SP),HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 CALL C_EXPECT_COLON
 CALL C_EXPRHL
 POP HL
 LD DE,(CV_PC)
 JP C_RESOLVE

C_EXPECT_COLON:
 LD A,(CV_TOK)
 CP ':'
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 JP C_NEXT

; LD A,H / OR L / JP cc,new chain (cc = the byte after the call).
; -> HL = the chain.
C_TESTJP:
 CALL C_EMITS
 DB 2,07CH,0B5H
 EX (SP),HL
 LD A,(HL)
 INC HL
 EX (SP),HL
 LD HL,0
 JP C_JUMPCHAIN

; || and && (0 or 1; the right side does not run once the left decides).
C_LOGOR:
 CALL C_LOGAND
C_LOGOR_LOOP:
 LD A,(CV_TOK)
 CP T_OROR
 RET NZ
 LD HL,C_LOGAND
 LD A,0C2H                      ; JP NZ: a true left decides
 CALL C_SHORTCUT
 JR C_LOGOR_LOOP
C_LOGAND:
 CALL C_BITOPS
C_LOGAND_LOOP:
 LD A,(CV_TOK)
 CP T_ANDAND
 RET NZ
 LD HL,C_BITOPS
 LD A,0CAH                      ; JP Z: a false left decides
 CALL C_SHORTCUT
 JR C_LOGAND_LOOP

; A = the deciding JP cc, HL = the right operand's routine, the left
; operand current. Code: [left] LD A,H/OR L/JP cc,D [right] LD A,H/OR L/
; JP cc,D / LD HL,not / JR +3 / D: LD HL,decided.
C_SHORTCUT:
 LD (CV_SCOP),A
 LD (CV_SCRIGHT),HL
 CALL C_INTONLY
 CALL C_NEXT
 LD A,(CV_CONST)
 OR A
 JR Z,C_SC_CODE
 LD HL,(CV_VAL)                 ; the left is a constant
 LD A,H
 OR L
 LD A,(CV_SCOP)
 JR Z,C_SC_LFALSE
 CP 0C2H
 LD HL,1                        ; true || ...: 1
 JR Z,C_SC_DECIDED
 JR C_SC_RIGHT                  ; true && x: x
C_SC_LFALSE:
 CP 0CAH
 LD HL,0                        ; false && ...: 0
 JR Z,C_SC_DECIDED
C_SC_RIGHT:                     ; the value is right <> 0
 CALL C_SC_CALLRIGHT
 CALL C_INTONLY
 LD A,(CV_CONST)
 OR A
 JR Z,C_SC_NORM
 LD HL,(CV_VAL)
 LD A,H
 OR L
 LD HL,0
 JR Z,C_SC_SET
 INC HL
C_SC_SET:
 JP C_SETCONST
C_SC_NORM:
 CALL C_EMITS
 DB 7,07CH,0B5H,021H,000H,000H,028H,001H
 LD A,023H
 JP C_EMIT
C_SC_DECIDED:                   ; the right side is read but never runs
 PUSH HL
 LD A,(CV_CONSTMODE)
 OR A
 JR NZ,C_SC_DECIDED_CONST
 LD A,0C3H
 LD HL,0
 CALL C_JUMPCHAIN
 PUSH HL
 CALL C_SC_CALLRIGHT
 CALL C_INTONLY
 POP HL
 LD DE,(CV_PC)
 CALL C_RESOLVE
 POP HL
 JP C_SETCONST
C_SC_DECIDED_CONST:
 CALL C_SC_CALLRIGHT
 CALL C_INTONLY
 POP HL
 JP C_SETCONST
C_SC_CODE:
 CALL C_EMITS
 DB 2,07CH,0B5H
 LD A,(CV_SCOP)
 PUSH AF
 LD HL,0
 CALL C_JUMPCHAIN
 PUSH HL
 CALL C_SC_CALLRIGHT
 CALL C_TOHL
 CALL C_EMITS
 DB 2,07CH,0B5H
 POP HL
 POP AF
 PUSH AF
 CALL C_JUMPCHAIN
 POP AF
 PUSH HL
 LD HL,0                        ; not decided: || gives 0, && gives 1
 CP 0C2H
 JR Z,C_SC_CODE_NOT
 INC HL
C_SC_CODE_NOT:
 PUSH HL
 LD A,021H
 CALL C_EMITAW
 CALL C_EMITS
 DB 2,018H,003H                 ; JR +3
 POP DE
 POP HL
 PUSH DE
 LD DE,(CV_PC)
 CALL C_RESOLVE
 POP HL
 LD A,L
 XOR 1
 LD L,A
 LD A,021H
 CALL C_EMITAW
 XOR A
 LD (CV_CONST),A
 RET
C_SC_CALLRIGHT:
 LD HL,(CV_SCRIGHT)
 JP (HL)

; AND OR XOR, & | (as slangc: after a value '&' is AND; before one it is
; the address, C_UNARY)
C_BITOPS:
 CALL C_REL
C_BITOPS_LOOP:
 LD HL,C_OPS_LOGIC
 CALL C_FINDOP
 RET C
 PUSH AF
 CALL C_LEFT
 CALL C_REL
 POP AF
 CALL C_COMBINE
 JR C_BITOPS_LOOP

; == <> != bind more loosely than < > <= >= (as slangc parses them)
C_REL:
 CALL C_ORDER
C_REL_LOOP:
 LD HL,C_OPS_EQ
 CALL C_FINDOP
 RET C
 PUSH AF
 CALL C_LEFT
 CALL C_ORDER
 POP AF
 CALL C_COMBINE
 JR C_REL_LOOP

C_ORDER:
 CALL C_ADDSUB
C_ORDER_LOOP:
 LD HL,C_OPS_REL
 CALL C_FINDOP
 RET C
 PUSH AF
 CALL C_LEFT
 CALL C_ADDSUB
 POP AF
 CALL C_COMBINE
 JR C_ORDER_LOOP

C_ADDSUB:
 CALL C_MULDIV
C_ADDSUB_LOOP:
 LD HL,C_OPS_ADD
 CALL C_FINDOP
 RET C
 PUSH AF
 CALL C_LEFT
 CALL C_MULDIV
 POP AF
 CALL C_COMBINE
 JR C_ADDSUB_LOOP

C_MULDIV:
 CALL C_UNARY
C_MULDIV_LOOP:
 LD HL,C_OPS_MUL
 CALL C_FINDOP
 RET C
 PUSH AF
 CALL C_LEFT
 CALL C_UNARY
 POP AF
 CALL C_COMBINE
 JR C_MULDIV_LOOP

C_OPS_LOGIC: DB T_AND,OP_AND,T_OR,OP_OR,T_XOR,OP_XOR,'&',OP_AND,'|',OP_OR,0
C_OPS_EQ:    DB T_EQEQ,OP_EQ,T_NE,OP_NE,0
C_OPS_REL:   DB '<',OP_LT,'>',OP_GT,T_LE,OP_LE,T_GE,OP_GE
             DB T_SLT,OP_SLT,T_SGT,OP_SGT,T_SLE,OP_SLE,T_SGE,OP_SGE,0
C_OPS_ADD:   DB '+',OP_ADD,'-',OP_SUB,0
C_OPS_MUL:   DB '*',OP_MUL,'/',OP_DIV,T_MOD,OP_MOD,T_SHL,OP_SHL,T_SHR,OP_SHR
             DB T_SMUL,OP_MUL,T_SDIV,OP_SDIV,T_SMOD,OP_SMOD,T_SSHL,OP_SSHL,T_SSHR,OP_SSHR,0

; HL = (token, op) pairs: the current token -> A = op and the token is
; consumed; CF when the token is not in the list.
C_FINDOP:
 LD A,(CV_TOK)
 LD B,A
C_FINDOP_NEXT:
 LD A,(HL)
 OR A
 SCF
 RET Z
 CP B
 INC HL
 LD A,(HL)
 INC HL
 JR NZ,C_FINDOP_NEXT
 PUSH AF
 CALL C_NEXT
 POP AF
 OR A
 RET

; Keep the left operand while the right one is compiled.
C_LEFT:
 LD HL,(CV_ESP)
 LD A,H
 OR L
 JR NZ,C_LEFT_HAVE
 LD HL,ES_BASE
C_LEFT_HAVE:
 LD DE,ES_LIMIT-5
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR C,C_LEFT_ROOM
 LD A,E_EXPR
 JP C_ERROR
C_LEFT_ROOM:
 LD A,(CV_CONST)
 LD (HL),A
 INC HL
 OR A
 JR Z,C_LEFT_PUSH
 LD DE,(CV_VAL)
 JR C_LEFT_STORE
C_LEFT_PUSH:
 LD A,(CV_TYPE)
 OR A
 LD A,0F5H                      ; a FLOAT: PUSH AF / PUSH HL
 CALL NZ,C_EMIT
 LD A,0E5H                      ; PUSH HL
 CALL C_EMIT
 LD DE,(CV_PC)
C_LEFT_STORE:
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,(CV_VALA)
 LD (HL),A
 INC HL
 LD A,(CV_TYPE)
 LD (HL),A
 INC HL
 LD (CV_ESP),HL
 RET

; A = op; left on the expression stack, right in the current state.
C_COMBINE:
 LD C,A                         ; C = op
 LD HL,(CV_ESP)
 DEC HL
 LD A,(HL)
 LD (CV_LTYPE),A
 DEC HL
 LD A,(HL)
 LD (CV_LVALA),A
 DEC HL
 LD D,(HL)
 DEC HL
 LD E,(HL)                      ; DE = left value or address after PUSH
 DEC HL
 LD B,(HL)                      ; B = left was constant
 LD (CV_ESP),HL
 LD A,(CV_LTYPE)                ; a FLOAT on either side: PG_COMP4
 LD HL,CV_TYPE
 OR (HL)
 JR Z,C_COMBINE_INT
 CALL C_FLOATOP
 DB FOP_COMBINE
 RET
C_COMBINE_INT:
 LD A,B
 OR A
 JR Z,C_COMBINE_LHL
 LD A,(CV_CONST)
 OR A
 JR Z,C_COMBINE_CR
 ; constant op constant
 LD HL,(CV_VAL)
 EX DE,HL                       ; HL = left, DE = right
 CALL C_FOLD
 JP C_SETCONST
C_COMBINE_CR:                   ; constant left, right in HL: DE = left
 EX DE,HL
 LD A,011H                      ; LD DE,nn
 CALL C_EMITAW
 JR C_COMBINE_RL
C_COMBINE_LHL:
 LD A,(CV_CONST)
 OR A
 JR Z,C_COMBINE_POP
 ; left pushed, right constant: take the PUSH back, DE = right
 LD HL,(CV_PC)
 OR A
 SBC HL,DE
 JR NZ,C_COMBINE_KEEP
 LD HL,(CV_PC)
 DEC HL
 LD (CV_PC),HL
 XOR A
 LD (CV_CONST),A
 LD HL,(CV_VAL)
 LD A,011H
 CALL C_EMITAW
 JR C_COMBINE_LR
C_COMBINE_KEEP:                 ; (not expected) right into HL, then as below
 CALL C_TOHL
C_COMBINE_POP:
 LD A,0D1H                      ; POP DE: DE = left, HL = right
 CALL C_EMIT
C_COMBINE_RL:
 XOR A
 LD (CV_CONST),A
 LD A,C
 CALL C_COMMUTES
 JR Z,C_COMBINE_LR
 LD A,0EBH                      ; EX DE,HL
 CALL C_EMIT
C_COMBINE_LR:
 XOR A
 LD (CV_CONST),A
 LD A,C
 ADD A,A
 LD E,A
 LD D,0
 LD HL,C_OPCODE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 JP (HL)

; A = op -> Z when the order of the operands does not matter.
C_COMMUTES:
 CP OP_ADD
 RET Z
 CP OP_MUL
 RET Z
 CP OP_AND
 RET Z
 CP OP_OR
 RET Z
 CP OP_XOR
 RET Z
 CP OP_EQ
 RET Z
 CP OP_NE
 RET

C_OPCODE:
 DW C_OP_ADD,C_OP_SUB,C_OP_MUL,C_OP_DIV,C_OP_MOD,C_OP_SHL,C_OP_SHR
 DW C_OP_AND,C_OP_OR,C_OP_XOR,C_OP_EQ,C_OP_NE,C_OP_LT,C_OP_GT,C_OP_LE,C_OP_GE
 DW C_OP_SDIV,C_OP_SMOD,C_OP_SHL,C_OP_SSHR,C_OP_SLT,C_OP_SGT,C_OP_SLE,C_OP_SGE

C_OP_SDIV:
 LD HL,C_RT_SDIV
 JP C_CALLRT
C_OP_SMOD:
 LD HL,C_RT_SMOD
 JP C_CALLRT
C_OP_SSHR:
 LD HL,C_RT_SSHR
 JP C_CALLRT
C_OP_SLT:
 LD HL,C_RT_SLT
 JP C_CALLRT
C_OP_SGT:
 LD HL,C_RT_SGT
 JP C_CALLRT
C_OP_SLE:
 LD HL,C_RT_SLE
 JP C_CALLRT
C_OP_SGE:
 LD HL,C_RT_SGE
 JP C_CALLRT

C_OP_ADD:
 LD A,019H                      ; ADD HL,DE
 JP C_EMIT
C_OP_SUB:
 CALL C_EMITS
 DB 3,0B7H,0EDH,052H            ; OR A / SBC HL,DE
 RET
C_OP_MUL:
 LD HL,C_RT_MUL
 JP C_CALLRT
C_OP_DIV:
 LD HL,C_RT_DIV
 JP C_CALLRT
C_OP_MOD:
 LD HL,C_RT_MOD
 JP C_CALLRT
C_OP_SHL:
 LD HL,C_RT_SHL
 JP C_CALLRT
C_OP_SHR:
 LD HL,C_RT_SHR
 JP C_CALLRT
C_OP_AND:
 CALL C_EMITS
 DB 6,07CH,0A2H,067H,07DH,0A3H,06FH
 RET
C_OP_OR:
 CALL C_EMITS
 DB 6,07CH,0B2H,067H,07DH,0B3H,06FH
 RET
C_OP_XOR:
 CALL C_EMITS
 DB 6,07CH,0AAH,067H,07DH,0ABH,06FH
 RET
C_OP_EQ:
 LD A,020H                      ; JR NZ: HL - DE <> 0 -> false
 JR C_OP_CMP
C_OP_NE:
 LD A,028H                      ; JR Z
 JR C_OP_CMP
C_OP_LT:
 LD A,030H                      ; JR NC: left >= right -> false
 JR C_OP_CMP
C_OP_GE:
 LD A,038H                      ; JR C
 JR C_OP_CMP
C_OP_GT:                        ; left > right <=> right < left
 LD A,0EBH
 CALL C_EMIT
 LD A,030H
 JR C_OP_CMP
C_OP_LE:
 LD A,0EBH
 CALL C_EMIT
 LD A,038H
C_OP_CMP:                       ; OR A / SBC HL,DE / LD HL,0 / JR cc,+1 / INC HL
 PUSH AF
 CALL C_EMITS
 DB 6,0B7H,0EDH,052H,021H,000H,000H
 POP AF
 CALL C_EMIT
 CALL C_EMITS
 DB 2,001H,023H
 RET

C_RT_MUL:  DB 7,"MULHLDE"
C_RT_DIV:  DB 7,"DIVHLDE"
C_RT_MOD:  DB 7,"MODHLDE"
C_RT_SHL:  DB 10,"LSHIFTHLDE"
C_RT_SHR:  DB 10,"RSHIFTHLDE"
C_RT_SDIV: DB 8,"SDIVHLDE"
C_RT_SMOD: DB 8,"SMODHLDE"
C_RT_SSHR: DB 11,"SRSHIFTHLDE"
C_RT_SLT:  DB 9,"OPSLTHLDE"
C_RT_SGT:  DB 9,"OPSGTHLDE"
C_RT_SLE:  DB 9,"OPSLEHLDE"
C_RT_SGE:  DB 9,"OPSGEHLDE"

; ---------------------------------------------------------------------------
C_UNARY:
 CALL C_DEPTH
 XOR A                          ; an integer unless a FLOAT comes (&x, CODE
 LD (CV_TYPE),A                 ; and the rest set no type of their own)
 LD A,(CV_TOK)
 CP T_CODE
 JP Z,C_CODEEXPR
 CP T_INC
 JP Z,C_UNARY_PREINC
 CP T_DEC
 JP Z,C_UNARY_PREINC
 CP '&'
 JP Z,C_ADDROF
 CP '-'
 JR Z,C_UNARY_NEG
 CP '+'
 JR Z,C_UNARY_PLUS
 CP T_NOT
 JR Z,C_UNARY_NOT
 CP T_CPL
 JR Z,C_UNARY_CPL
 CP T_HIGH
 JP Z,C_UNARY_HIGH
 CP T_LOW
 JP Z,C_UNARY_LOW
 JP C_PRIMARY
C_UNARY_PLUS:
 CALL C_NEXT
 JR C_UNARY
C_UNARY_INT:                    ; NOT CPL HIGH LOW: an integer operand
 CALL C_NEXT
 CALL C_UNARY
 JP C_INTONLY
C_UNARY_NEG:
 CALL C_NEXT
 CALL C_UNARY
 LD A,(CV_TYPE)
 OR A
 JR Z,C_UNARY_NEG_INT
 CALL C_FLOATOP
 DB FOP_NEG
 RET
C_UNARY_NEG_INT:
 LD A,(CV_CONST)
 OR A
 JR Z,C_UNARY_NEG_CODE
 LD HL,(CV_VAL)
 CALL C_NEGHL
 JP C_SETCONST
C_UNARY_NEG_CODE:
 CALL C_EMITS
 DB 7,07DH,02FH,06FH,07CH,02FH,067H,023H
 RET
C_UNARY_NOT:
 CALL C_UNARY_INT
 LD A,(CV_CONST)
 OR A
 JR Z,C_UNARY_NOT_CODE
 LD HL,(CV_VAL)
 LD A,H
 OR L
 LD HL,0
 JR NZ,C_UNARY_NOT_SET
 INC HL
C_UNARY_NOT_SET:
 JP C_SETCONST
C_UNARY_NOT_CODE:
 CALL C_EMITS
 DB 8,07CH,0B5H,021H,001H,000H,028H,001H,02BH
 RET
C_UNARY_CPL:
 CALL C_UNARY_INT
 LD A,(CV_CONST)
 OR A
 JR Z,C_UNARY_CPL_CODE
 LD HL,(CV_VAL)
 LD A,H
 CPL
 LD H,A
 LD A,L
 CPL
 LD L,A
 JP C_SETCONST
C_UNARY_CPL_CODE:
 CALL C_EMITS
 DB 6,07CH,02FH,067H,07DH,02FH,06FH
 RET
C_UNARY_HIGH:
 CALL C_UNARY_INT
 LD A,(CV_CONST)
 OR A
 JR Z,C_UNARY_HIGH_CODE
 LD HL,(CV_VAL)
 LD L,H
 LD H,0
 JP C_SETCONST
C_UNARY_HIGH_CODE:
 CALL C_EMITS
 DB 3,06CH,026H,000H
 RET
C_UNARY_LOW:
 CALL C_UNARY_INT
 LD A,(CV_CONST)
 OR A
 JR Z,C_UNARY_LOW_CODE
 LD HL,(CV_VAL)
 LD H,0
 JP C_SETCONST
C_UNARY_LOW_CODE:
 CALL C_EMITS
 DB 2,026H,000H
 RET

; Z when the current token names something ++ / -- can step.
C_ISLVALUE:
 LD A,(CV_TOK)
 CP T_ID
 RET NZ
 CALL C_FIND
 JR C,C_ISLVALUE_SYS
 CALL C_SYMKIND
 CP SK_GVAR
 RET Z
 CP SK_LVAR
 RET
C_ISLVALUE_SYS:                 ; MEM[ ] and MEMW[ ] too
 CALL C_SYSNAME
 JR C,C_ISLVALUE_NO
 CP 3
 JR NC,C_ISLVALUE_NO
 XOR A
 RET
C_ISLVALUE_NO:
 OR 1
 RET

; ++v / --v: v is stepped and stored, the new value is the result.
C_UNARY_PREINC:
 PUSH AF
 CALL C_NEXT
 CALL C_ISLVALUE                ; a variable must follow
 POP BC
 LD A,E_NOTVAR
 JP NZ,C_ERROR
 LD A,B
 LD (CV_PREINC),A
 CALL C_PRIMARY
 LD A,(CV_PREINC)               ; taken by the variable that followed
 OR A
 RET Z
 XOR A
 LD (CV_PREINC),A
 LD A,E_NOTVAR
 JP C_ERROR

; &v: the address of a variable, an array element (&a[i], &MEM[x] is x)
; or a function.
C_ADDROF:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_ID
 LD A,E_NOTVAR
 JP NZ,C_ERROR
 LD A,1
 LD (CV_ADDRONLY),A
 CALL C_FIND
 JR NC,C_ADDROF_FOUND
 CALL C_SYSNAME
 JP NC,C_SYSARRAY
 LD A,E_UNDEF
 JP C_ERROR
C_ADDROF_FOUND:
 PUSH HL
 CALL C_NEXT
 POP HL
 CALL C_SYMKIND
 CP SK_GVAR
 JR Z,C_ADDROF_VAR
 CP SK_LVAR
 JR NZ,C_ADDROF_NOTVAR
C_ADDROF_VAR:
 LD A,(CV_TOK)
 CP T_ABRACK
 JR NZ,C_ADDROF_NOTVAR
 CALL C_SYMFLAGS
 AND SF_ARRAY+SF_PTR
 JP NZ,C_ELEMENT
C_ADDROF_NOTVAR:
 XOR A
 LD (CV_ADDRONLY),A
 CALL C_SYMKIND
 CP SK_LVAR
 JR Z,C_ADDROF_LOCAL
 CP SK_GVAR
 JP Z,C_ADDROF_GLOBAL
 CP SK_FUNC
 LD A,E_NOTVAR
 JP NZ,C_ERROR
 LD A,SF_USED                   ; a function: its address, maybe later
 CALL C_SETFLAG
 XOR A
 LD (CV_CONST),A
 LD A,021H
 CALL C_EMIT
 JP C_EMITREF
C_ADDROF_GLOBAL EQU C_VARADDR
C_ADDROF_LOCAL:                 ; PUSH IY / POP HL / LD DE,d / ADD HL,DE
 CALL C_SYMVALUE
 CALL C_EMITS
 DB 4,0FDH,0E5H,0E1H,011H
 LD A,E
 CALL C_EMIT
 LD A,D
 CALL C_EMIT
 LD A,019H
 CALL C_EMIT
 XOR A
 LD (CV_CONST),A
 RET

; ---------------------------------------------------------------------------
C_PRIMARY:
 XOR A
 LD (CV_TYPE),A
 LD A,(CV_TOK)
 CP T_FNUM
 JR NZ,C_PRIMARY_0
 LD HL,(CV_FNUM)                ; a FLOAT constant
 LD (CV_VAL),HL
 LD A,(CV_FNUM+2)
 LD (CV_VALA),A
 LD A,1
 LD (CV_CONST),A
 LD (CV_TYPE),A
 JP C_NEXT
C_PRIMARY_0:
 CP T_NUM
 JR NZ,C_PRIMARY_1
 LD HL,(CV_TOKVAL)
 CALL C_SETCONST
 JP C_NEXT
C_PRIMARY_1:
 CP '('
 JR NZ,C_PRIMARY_2
 CALL C_NEXT
 LD HL,0
 LD (CV_LVEND),HL
 CALL C_EXPR
 CALL C_EXPECT_RPAR
 LD A,(CV_TOK)
 CP '='
 RET NZ
 ; (variable) = value, as slangc accepts: the parentheses held nothing but
 ; the load of one variable, which is taken back and becomes the target
 LD A,(CV_CONST)
 OR A
 JR NZ,C_PRIMARY_NOTVAR
 LD HL,(CV_LVEND)
 LD DE,(CV_PC)
 OR A
 SBC HL,DE
 JR NZ,C_PRIMARY_NOTVAR
 CALL C_UNLOAD
 LD HL,(CV_LVSYM)
 PUSH HL
 CALL C_NEXT
 CALL C_EXPR
 POP HL
 JP C_SETVAR
C_PRIMARY_NOTVAR:
 LD A,E_NOTVAR
 JP C_ERROR
C_PRIMARY_2:
 CP '$'
 JR NZ,C_PRIMARY_3
 ; '$' depends on where the code is: not in CONST, ORG or WORK (slangc
 ; rejects CONST X = $ as well; the prescan could not know the address)
 LD A,(CV_CONSTMODE)
 OR A
 JR Z,C_PRIMARY_HERE
 LD A,(CV_PASS)
 CP 1
 LD A,E_NOTCONST
 JP NZ,C_ERROR
 LD A,2
 LD (CV_UNRESOLVED),A
C_PRIMARY_HERE:
 LD HL,(CV_PC)
 CALL C_SETCONST
 JP C_NEXT
C_PRIMARY_3:
 CP T_STR
 JR Z,C_STRING
 CP T_ID
 JR Z,C_NAME
 LD A,E_EXPR
 JP C_ERROR

; String literal: its address. LD HL,s / JP over / s: DB ...,0
C_STRING:
 CALL C_NOTCONSTMODE
 LD HL,(CV_PC)
 LD DE,6
 ADD HL,DE
 LD A,021H
 CALL C_EMITAW
 LD A,(CD_STR)
 LD E,A
 LD D,0
 INC DE
 ADD HL,DE
 LD A,0C3H
 CALL C_EMITAW
 CALL C_EMITSTR
 XOR A
 LD (CV_CONST),A
 JP C_NEXT

; Emit the bytes of CD_STR and a 0.
C_EMITSTR:
 LD HL,CD_STR
 LD B,(HL)
 INC B
 JR C_EMITSTR_TEST
C_EMITSTR_NEXT:
 INC HL
 LD A,(HL)
 CALL C_EMIT
C_EMITSTR_TEST:
 DJNZ C_EMITSTR_NEXT
 XOR A
 JP C_EMIT

C_NOTCONSTMODE:
 LD A,(CV_CONSTMODE)
 OR A
 RET Z
 LD A,E_NOTCONST
 JP C_ERROR

; A name: constant, variable (load or assignment) or function call.
C_NAME:
 CALL C_FIND
 JR NC,C_NAME_FOUND
 LD A,(CV_CONSTMODE)            ; (no code in a constant)
 OR A
 JR NZ,C_NAME_NOTSYS
 LD HL,(CV_LINEPTR)             ; MEM[ MEMW[ SOS[ SOSW[ PORT[ PORTW[
 LD A,(HL)
 CP '('                         ; NAME( : a runtime function by name
 JP Z,C_RTCALL
 CP '['
 JR NZ,C_NAME_NOTSYS
 CALL C_SYSNAME
 JP NC,C_SYSARRAY
C_NAME_NOTSYS:
 LD A,(CV_PPLINE)               ; #IF: ENV_TYPE, OS_TYPE
 OR A
 JR Z,C_NAME_NOTPP
 CALL C_PPCONST
 JR C,C_NAME_NOTPP
 CALL C_SETCONST
 JP C_NEXT
C_NAME_NOTPP:
 LD A,(CV_ALLOWLABEL)           ; a CONST's value: a runtime name, once the
 OR A                           ;  program's names are all known (the code
 JR Z,C_NAME_NOTRT              ;  pass; the prescan's last rounds)
 LD A,(CV_PASS)
 DEC A
 LD HL,CV_RTCONST
 OR (HL)
 JR Z,C_NAME_NOTRT
 CALL C_RTNAMEOF
 JR C,C_NAME_NOTRT
 PUSH HL
 CALL C_NEXT
 POP HL
 JP C_NAMELABEL
C_NAME_NOTRT:
 LD A,(CV_CONSTMODE)            ; prescan CONSTs: unknown yet, try later
 OR A
 JR Z,C_NAME_UNDEF
 LD A,(CV_PASS)
 CP 1
 JR NZ,C_NAME_UNDEF
 LD A,1
 LD (CV_UNRESOLVED),A
 LD HL,0
 CALL C_SETCONST
 JP C_NEXT
C_NAME_UNDEF:
 LD A,E_UNDEF
 JP C_ERROR
C_NAME_FOUND:
 PUSH HL
 CALL C_NEXT
 POP HL
 CALL C_SYMKIND
 CP SK_CONST
 JR Z,C_NAME_CONSTK
 CP SK_PENDING
 JR Z,C_NAME_CONSTK
 CP SK_ASMLABEL
 JP Z,C_NAMELABEL
 CP SK_ALIAS
 JP Z,C_NAMELABEL
 LD A,(CV_CONSTMODE)
 OR A
 JR Z,C_NAME_CODE
 LD A,(CV_PASS)                 ; a variable or function in a CONST
 CP 1
 LD A,E_NOTCONST
 JP NZ,C_ERROR
 LD A,2                         ; prescan: never resolvable
 LD (CV_UNRESOLVED),A
 LD HL,0
 JP C_SETCONST
C_NAME_CODE:
 CALL C_SYMKIND
 CP SK_GVAR
 JP Z,C_NAME_VARX
 CP SK_LVAR
 JP Z,C_NAME_VARX
 CP SK_REGVAR
 JP Z,C_NAME_VAR
 CP SK_FUNC
 JP Z,C_CALL
 LD A,E_SYNTAX
 JP C_ERROR
C_NAME_CONSTK:                  ; #IF: a CONST ASM is a name not known (0),
 LD B,A                         ; as slangc's preprocessor sees it
 LD A,(CV_PPLINE)
 OR A
 JR Z,C_NAME_CONSTK_GO
 CALL C_SYMFLAGS
 AND SF_ASMCONST
 JR Z,C_NAME_CONSTK_GO
 LD HL,0
 JP C_SETCONST
C_NAME_CONSTK_GO:
 LD A,B
 CP SK_PENDING
 JR Z,C_NAME_PENDING
C_NAME_CONST:
 LD A,(CV_TOK)
 CP '='
 LD A,E_NOTVAR
 JP Z,C_ERROR
 CALL C_SYMTYPE
 RRA
 JR NC,C_NAME_CONSTI
 CALL C_FLOATOP                 ; a FLOAT CONST
 DB FOP_CONSTGET
 RET
C_NAME_CONSTI:
 CALL C_SYMVALUE
 EX DE,HL
 JP C_SETCONST
C_NAME_PENDING:
 LD A,(CV_PPLINE)               ; #IF: not known there (its declaration goes
 OR A                           ; on past the #IF, or it needs a later
 JR Z,C_NAME_PENDING_CONST      ; CONST), as slangc's main 612d67c. The
 LD A,E_PPPENDING               ; prescan reads #IF: C_ERROR would be quiet
 CALL C_REPORT
 JR C_NAME_LOOP
C_NAME_PENDING_CONST:           ; while the prescan evaluates CONSTs
 CALL C_SYMFLAGS
 AND SF_BUSY
 JR NZ,C_NAME_LOOP
 LD A,1
 LD (CV_UNRESOLVED),A
 LD HL,0
 JP C_SETCONST
C_NAME_LOOP:                    ; refers to itself
 LD A,2
 LD (CV_UNRESOLVED),A
 LD HL,0
 JP C_SETCONST

; HL = variable symbol: an array or a pointer with '[' is an element; an
; array alone is its address; the rest are variables.
C_NAME_VARX:
 CALL C_SYMFLAGS
 AND SF_ARRAY+SF_PTR
 JP Z,C_NAME_VAR
 LD A,(CV_TOK)
 CP T_ABRACK
 JR Z,C_ELEMENT
 CALL C_SYMFLAGS
 AND SF_PTR
 JP NZ,C_NAME_VAR               ; the pointer itself
 JP C_VARADDR

; HL = array or pointer symbol, '[' current: a[i], a[i][j], p[i] (a[i]
; alone of a two-index array is the address of row i).
C_ELEMENT:
 LD A,(CV_ADDRONLY)
 LD B,A
 LD A,(CV_PREINC)
 LD C,A
 PUSH BC                        ; &, prefix ++ / --: taken here
 XOR A
 LD (CV_ADDRONLY),A
 LD (CV_PREINC),A
 PUSH HL
 CALL C_NEXT
 CALL C_EXPRHL                  ; i
 CALL C_EXPECT_RBRACK
 POP HL
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD A,(HL)
 CP 2
 LD B,1                         ; B = 1: an element
 JR NZ,C_ELEMENT_1
 POP HL                         ; i * row stride
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 CALL C_SCALE
 LD B,0
 LD A,(CV_TOK)
 CP T_ABRACK
 JR NZ,C_ELEMENT_BASE           ; a row
 LD A,0E5H                      ; PUSH HL / j * element / POP DE / ADD HL,DE
 CALL C_EMIT
 CALL C_NEXT
 CALL C_EXPRHL
 CALL C_EXPECT_RBRACK
 POP HL
 PUSH HL
 CALL C_ELEMSCALE
 CALL C_EMITS
 DB 2,0D1H,019H
 LD B,1
 JR C_ELEMENT_BASE
C_ELEMENT_1:
 POP HL
 PUSH HL
 CALL C_ELEMSCALE
C_ELEMENT_BASE:
 POP HL
 PUSH BC
 CALL C_SYMFLAGS
 AND SF_PTR
 JR Z,C_ELEMENT_ARRAY
 LD A,0E5H                      ; p[i]: PUSH HL / load p / POP DE / ADD HL,DE
 CALL C_EMIT
 PUSH HL
 CALL C_LOADVAR_CODE
 POP HL
 CALL C_EMITS
 DB 2,0D1H,019H
 JR C_ELEMENT_SIZE
C_ELEMENT_ARRAY:                ; LD DE,a / ADD HL,DE
 LD A,011H
 CALL C_EMITADDR
 LD A,019H
 CALL C_EMIT
C_ELEMENT_SIZE:
 CALL C_SYMFLAGS
 AND SF_EBYTE
 LD C,1
 JR NZ,C_ELEMENT_GO
 INC C
 CALL C_SYMTYPE
 AND ST_FELEM
 JR Z,C_ELEMENT_GO
 INC C                          ; a FLOAT: 3
C_ELEMENT_GO:
 XOR A
 LD (CV_CONST),A
 POP AF                         ; A = 1: an element
 POP DE                         ; D = &, E = prefix
 DEC A
 JR NZ,C_ELEMENT_ROW
 LD A,D
 OR A
 RET NZ                         ; &a[i]: the address
 LD A,E
 JR C_ELEMACCESS
C_ELEMENT_ROW:                  ; only the address of a row
 LD A,E
 OR A
 RET Z
 LD A,E_NOTVAR
 JP C_ERROR

; HL = symbol: runtime HL * its element size.
C_ELEMSCALE:
 CALL C_SYMTYPE
 AND ST_FELEM
 JR Z,C_ELEMSCALE_INT
 CALL C_EMITS                   ; LD D,H / LD E,L / ADD HL,HL / ADD HL,DE
 DB 4,054H,05DH,029H,019H
 RET
C_ELEMSCALE_INT:
 CALL C_SYMFLAGS
 AND SF_EBYTE
 RET NZ
 LD A,029H                      ; ADD HL,HL
 JP C_EMIT
; DE = factor: runtime HL * DE.
C_SCALE:
 LD A,D
 OR A
 JR NZ,C_SCALE_MUL
 LD A,E
 CP 1
 RET Z
 CP 2
 LD A,029H
 JP Z,C_EMIT
C_SCALE_MUL:
 EX DE,HL
 LD A,011H                      ; LD DE,n / CALL MULHLDE
 CALL C_EMITAW
 LD HL,C_RT_MUL
 JP C_CALLRT

; An element at the address in runtime HL, C = its size (1, 2), A = a
; pending prefix ++ / -- (0: none): load, =, op=, ++, --.
C_ELEMACCESS:
 PUSH BC
 OR A
 JR Z,C_ELEM_POST
 LD B,A                         ; ++e / --e: PUSH HL / load / step / POP DE /
 PUSH BC                        ; store (the new value)
 LD A,0E5H
 CALL C_EMIT
 CALL C_ELLOAD
 POP BC
 CALL C_STEP
 JR C_ELEM_STORE
C_ELEM_POST:
 LD A,(CV_TOK)
 CP T_INC
 JR Z,C_ELEM_STEP
 CP T_DEC
 JR Z,C_ELEM_STEP
 CALL C_ASSIGNOP
 JR NC,C_ELEM_ASSIGN
 POP BC
 JP C_ELLOAD
C_ELEM_STEP:                    ; e++ / e--: the old value
 POP BC
 LD B,A
 PUSH BC
 CALL C_NEXT
 LD A,0E5H
 CALL C_EMIT
 POP BC
 PUSH BC
 CALL C_ELLOAD
 POP BC
 PUSH BC
 CALL C_STEP
 LD A,0D1H
 CALL C_EMIT
 POP BC
 PUSH BC
 CALL C_ELSTORE
 POP BC
 LD A,B
 XOR T_INC^T_DEC
 LD B,A
 JP C_STEP
C_ELEM_ASSIGN:
 PUSH AF
 LD A,0E5H                      ; PUSH HL (the address)
 CALL C_EMIT
 CALL C_NEXT
 POP AF
 OR A
 JR Z,C_ELEM_SET
 DEC A                          ; e op= x: load, op, store
 POP BC
 PUSH BC
 PUSH AF
 CALL C_ELLOAD
 CALL C_LEFT
 CALL C_EXPR
 POP AF
 CALL C_COMBINE
 JR C_ELEM_STOREHL
C_ELEM_SET:
 CALL C_EXPR
C_ELEM_STOREHL:                 ; to the element's type
 POP BC
 PUSH BC
 LD A,C
 CP 3
 JR Z,C_ELEM_STOREF
 CALL C_TOINT
 JR C_ELEM_STORE
C_ELEM_STOREF:
 CALL C_FLOATOP
 DB FOP_TOAHL
C_ELEM_STORE:
 LD A,0D1H                      ; POP DE (the address)
 CALL C_EMIT
 POP BC
C_ELSTORE:                      ; HL (AHL) to (DE), C = size; it stays
 DEC C
 JR Z,C_ELSTORE_BYTE
 DEC C
 JR Z,C_ELSTORE_WORD
 CALL C_EMITS                   ; EX DE,HL / LD (HL),E / INC HL / LD (HL),D /
 DB 7,0EBH,073H,023H,072H,023H,077H,0EBH ; INC HL / LD (HL),A / EX DE,HL
 RET
C_ELSTORE_WORD:
 CALL C_EMITS
 DB 5,0EBH,073H,023H,072H,0EBH
 RET
C_ELSTORE_BYTE:
 CALL C_EMITS
 DB 2,07DH,012H
 RET
C_ELLOAD:                       ; HL = (HL), C = size (3: AHL)
 XOR A
 LD (CV_CONST),A
 DEC C
 JR Z,C_ELLOAD_BYTE
 DEC C
 JR Z,C_ELLOAD_WORD
 INC A                          ; LD E,(HL) / INC HL / LD D,(HL) / INC HL /
 LD (CV_TYPE),A                 ; LD A,(HL) / EX DE,HL
 CALL C_EMITS
 DB 6,05EH,023H,056H,023H,07EH,0EBH
 RET
C_ELLOAD_WORD:
 CALL C_EMITS
 DB 4,05EH,023H,056H,0EBH
 RET
C_ELLOAD_BYTE:
 CALL C_EMITS
 DB 3,06EH,026H,000H
 RET

; CD_NAME is a system array -> A = 1 MEM, 2 MEMW, 3 PORT, 4 PORTW (SOS,
; SOSW are MEM, MEMW as in slangc), NC; CF when it is none.
C_SYSNAME:
 LD HL,C_SYSNAMES
C_SYSNAME_NEXT:
 LD A,(HL)
 OR A
 SCF
 RET Z
 LD DE,CD_NAME
 LD B,A
 INC B
 PUSH HL
C_SYSNAME_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,C_SYSNAME_DIFF
 INC HL
 INC DE
 DJNZ C_SYSNAME_CMP
 POP DE
 LD A,(HL)
 OR A
 RET
C_SYSNAME_DIFF:
 POP HL
 LD A,(HL)
 ADD A,2
 ADD A,L
 LD L,A
 JR NC,C_SYSNAME_NEXT
 INC H
 JR C_SYSNAME_NEXT
C_SYSNAMES:
 DB 3,"MEM",1,4,"MEMW",2,3,"SOS",1,4,"SOSW",2,4,"PORT",3,5,"PORTW",4,0

; A = system array (C_SYSNAME), the name current: x in [ ] -> the element.
C_SYSARRAY:
 LD C,A                         ; &, prefix ++ / --: taken before the
 LD A,(CV_ADDRONLY)             ; address, which has its own
 LD B,A
 PUSH BC
 LD A,(CV_PREINC)
 PUSH AF
 XOR A
 LD (CV_ADDRONLY),A
 LD (CV_PREINC),A
 CALL C_NEXT                    ; '['
 CALL C_NEXT
 CALL C_EXPRHL
 CALL C_EXPECT_RBRACK
 POP AF
 LD D,A
 POP BC
 LD A,B                         ; &MEM[x] and &PORT[x] are x
 OR A
 RET NZ
 LD A,C
 CP 3
 JR NC,C_PORTACCESS             ; C = 1: byte, 2: word
 LD A,D
 JP C_ELEMACCESS

; PORT[x] (C = 3) / PORTW[x] (C = 4): x in runtime HL. A load or '='.
C_PORTACCESS:
 LD A,(CV_TOK)
 CP '='
 JR NZ,C_PORT_IN
 PUSH BC
 LD A,0E5H                      ; PUSH HL / value / POP BC / OUT (C),L
 CALL C_EMIT                    ; [ / INC BC / OUT (C),H ]
 CALL C_NEXT
 CALL C_EXPRHL
 CALL C_EMITS
 DB 3,0C1H,0EDH,069H
 POP BC
 DEC C
 DEC C
 DEC C
 RET Z
 CALL C_EMITS
 DB 3,003H,0EDH,061H
 RET
C_PORT_IN:                      ; LD B,H / LD C,L / IN L,(C) / LD H,0
 XOR A                          ;  (word: INC BC / IN H,(C))
 LD (CV_CONST),A
 CALL C_EMITS
 DB 4,044H,04DH,0EDH,068H
 DEC C
 DEC C
 DEC C
 JR NZ,C_PORT_INW
 CALL C_EMITS
 DB 2,026H,000H
 RET
C_PORT_INW:
 CALL C_EMITS
 DB 3,003H,0EDH,060H
 RET

; HL = variable symbol, the token after the name is current: a load, an
; assignment (= += -= *= /=), v++ / v-- (the old value) or ++v / --v.
C_NAME_VAR:
 LD A,(CV_PREINC)
 OR A
 JR Z,C_NAME_VAR_POST
 LD B,A
 XOR A
 LD (CV_PREINC),A
 PUSH HL
 PUSH BC
 CALL C_LOADVAR
 POP BC
 CALL C_STEP                    ; INC HL / DEC HL
 POP HL
 JP C_STOREVAR
C_NAME_VAR_POST:
 LD A,(CV_TOK)
 CP T_INC
 JR Z,C_NAME_VAR_STEP
 CP T_DEC
 JR Z,C_NAME_VAR_STEP
 CALL C_ASSIGNOP                ; -> A = op + 1, 0 for '=', CF none
 JR C,C_LOADVAR
 PUSH HL
 PUSH AF
 CALL C_NEXT
 POP AF
 OR A
 JR Z,C_NAME_VAR_SET
 POP HL                         ; v op= e: v op e
 PUSH HL
 DEC A
 PUSH AF
 CALL C_LOADVAR
 CALL C_LEFT
 CALL C_EXPR
 POP AF
 CALL C_COMBINE
 JR C_NAME_VAR_STORE
C_NAME_VAR_SET:
 CALL C_EXPR
C_NAME_VAR_STORE:
 POP HL
 JP C_SETVAR
C_NAME_VAR_STEP:
 LD B,A
 PUSH HL
 PUSH BC
 CALL C_NEXT
 POP BC
 POP HL
 PUSH HL
 PUSH BC
 CALL C_LOADVAR
 POP BC
 PUSH BC
 CALL C_STEP
 POP BC
 POP HL
 PUSH BC
 CALL C_STOREVAR
 POP BC
 LD A,B                         ; back to the old value
 XOR T_INC^T_DEC
 LD B,A
; B = T_INC / T_DEC: INC HL / DEC HL (not for a FLOAT).
C_STEP:
 CALL C_INTONLY
 LD A,B
 CP T_INC
 LD A,023H
 JR Z,C_STEP_EMIT
 LD A,02BH
C_STEP_EMIT:
 JP C_EMIT

; The token is an assignment: A = 0 for '=', op + 1 for += -= *= /=
; (the token stays); CF when it is none of them. Keeps HL.
C_ASSIGNOP:
 LD A,(CV_TOK)
 CP '='
 JR NZ,C_ASSIGNOP_1
 XOR A
 RET
C_ASSIGNOP_1:
 PUSH HL
 LD HL,C_OPS_ASSIGN
 LD B,A
C_ASSIGNOP_NEXT:
 LD A,(HL)
 OR A
 SCF
 JR Z,C_ASSIGNOP_END
 CP B
 INC HL
 LD A,(HL)
 INC HL
 JR NZ,C_ASSIGNOP_NEXT
 INC A
 OR A
C_ASSIGNOP_END:
 POP HL
 RET
C_OPS_ASSIGN: DB T_ADDEQ,OP_ADD,T_SUBEQ,OP_SUB,T_MULEQ,OP_MUL,T_DIVEQ,OP_DIV,0

; HL = variable symbol: load it into HL.
C_LOADVAR:
 LD (CV_LVSYM),HL
 PUSH HL
 LD HL,(CV_PC)
 LD (CV_LVPC),HL
 POP HL
 CALL C_LOADVAR_CODE
 LD HL,(CV_PC)
 LD (CV_LVEND),HL
 RET
C_LOADVAR_CODE:
 CALL C_SYMTYPE
 RRA
 JR NC,C_LOADVAR_INT
 CALL C_FLOATOP
 DB FOP_LOADVAR
 RET
C_LOADVAR_INT:
 XOR A
 LD (CV_CONST),A
 CALL C_SYMKIND
 CP SK_REGVAR
 LD A,02AH                      ; ^r: LD HL,(the link fills it)
 JP Z,C_REGVAR_CODE
 CALL C_SYMVALUE                ; DE = address or offset
 CALL C_SYMKIND
 CP SK_LVAR
 JR Z,C_LOADVAR_LOCAL
 CALL C_SYMFLAGS
 AND SF_BYTE
 JR NZ,C_LOADVAR_GBYTE
 LD A,02AH                      ; LD HL,(nn)
 JP C_EMITADDR
C_LOADVAR_GBYTE:
 LD A,03AH                      ; LD A,(nn) / LD L,A / LD H,0
 CALL C_EMITADDR
 CALL C_EMITS
 DB 3,06FH,026H,000H
 RET
C_LOADVAR_LOCAL:                ; locals are always words
 LD A,0FDH                      ; LD L,(IY+d)
 CALL C_EMIT
 LD A,06EH
 CALL C_EMIT
 LD A,E
 CALL C_EMIT
 LD A,0FDH                      ; LD H,(IY+d+1)
 CALL C_EMIT
 LD A,066H
 CALL C_EMIT
 LD A,E
 INC A
 JP C_EMIT

; HL = variable symbol: store HL (the value stays in HL).
C_STOREVAR:
 CALL C_SYMKIND
 CP SK_REGVAR
 LD A,022H                      ; ^r: LD (the link fills it),HL
 JR Z,C_REGVAR_CODE
 CALL C_SYMVALUE
 CALL C_SYMKIND
 CP SK_LVAR
 JR Z,C_STOREVAR_LOCAL
 CALL C_SYMFLAGS
 AND SF_BYTE
 JR NZ,C_STOREVAR_GBYTE
 LD A,022H                      ; LD (nn),HL
 JP C_EMITADDR
C_STOREVAR_GBYTE:
 LD A,07DH                      ; LD A,L / LD (nn),A
 CALL C_EMIT
 LD A,032H
 JP C_EMITADDR
C_STOREVAR_LOCAL:
 LD A,0FDH                      ; LD (IY+d),L
 CALL C_EMIT
 LD A,075H
 CALL C_EMIT
 LD A,E
 CALL C_EMIT
 LD A,0FDH                      ; LD (IY+d+1),H
 CALL C_EMIT
 LD A,074H
 CALL C_EMIT
 LD A,E
 INC A
 JP C_EMIT

; A = opcode, HL = ^r symbol: the operand is chained for the link.
C_REGVAR_CODE:
 CALL C_EMIT
 JP C_EMITREF

; ( args ) for a MACHINE or runtime function: each argument but the last
; is pushed; then 1 -> HL, 2 -> HL DE, 3 -> HL DE BC, more stay on the
; stack (cleared after the call unless the callee does). -> B = count.
C_MARGS:
 CALL C_NEXT                    ; past '('
 LD B,0
 LD A,(CV_TOK)
 CP ')'
 JR Z,C_MARGS_END
C_MARGS_NEXT:
 PUSH BC
 CALL C_EXPRHL
 POP BC
 INC B
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_MARGS_END
 LD A,0E5H
 CALL C_EMIT
 PUSH BC
 CALL C_NEXT
 POP BC
 JR C_MARGS_NEXT
C_MARGS_END:
 PUSH BC
 CALL C_EXPECT_RPAR
 POP BC
 LD A,B
 CP 2
 JR NZ,C_MARGS_3
 CALL C_EMITS                   ; EX DE,HL / POP HL
 DB 2,0EBH,0E1H
 RET
C_MARGS_3:
 CP 3
 JR NZ,C_MARGS_4
 CALL C_EMITS                   ; LD B,H / LD C,L / POP DE / POP HL
 DB 4,044H,04DH,0D1H,0E1H
 RET
C_MARGS_4:
 RET C                          ; 0 or 1: nothing to move
 LD A,0E5H                      ; 4 or more: the last on the stack too
 JP C_EMIT
; After CALL: B = count, A = SLB flags. 4 or more arguments: clear them
; (EX DE,HL / LD HL,2n / ADD HL,SP / LD SP,HL / EX DE,HL).
C_MCLEAN:
 AND SLB_CALLEE
 RET NZ
 LD A,B
 CP 4
 RET C
 LD A,0EBH
 CALL C_EMIT
 LD L,B
 LD H,0
 ADD HL,HL
 LD A,021H
 CALL C_EMITAW
 CALL C_EMITS
 DB 3,039H,0F9H,0EBH
 RET

; NAME(args) where NAME is no name of the program: a function of the
; runtime library (an entry point), called as MACHINE with as many
; arguments as given (as slangc).
C_RTCALL:
 LD HL,CD_NAME
 LD DE,CD_RTNAME
 LD BC,L_NAME+2
 LDIR
 LD HL,CD_RTNAME
 CALL C_SLBLOOKUP
 JR C,C_RTCALL_UNDEF
 LD A,(CV_SLBFLAGS)
 BIT 3,A                        ; SLB_ENTRY
 JR Z,C_RTCALL_UNDEF
 PUSH AF
 LD HL,CD_RTNAME
 CALL C_RTSYM
 PUSH HL
 CALL C_NEXT                    ; '('
 CALL C_FLOATOP                 ; FSIN( ...: FLOAT arguments
 DB FOP_RTKIND
 JR NC,C_RTCALL_W
 CALL C_FARGS
 JR C_RTCALL_ARGS
C_RTCALL_W:
 CALL C_MARGS
C_RTCALL_ARGS:
 POP HL
 CALL C_FLOATOP                 ; for the #MODULE checks
 DB FOP_CALL
 LD A,0CDH
 CALL C_EMIT
 PUSH BC
 CALL C_EMITREF
 POP BC
 POP AF
 PUSH AF
 CALL C_MCLEAN
 POP AF
 AND 1                          ; SLB: returns a FLOAT
 LD (CV_TYPE),A
 XOR A
 LD (CV_CONST),A
 RET
C_RTCALL_UNDEF:
 LD A,E_UNDEF
 JP C_ERROR

; ( x [, y] ) for a FLOAT runtime function: x in AHL, y in CDE. -> B =
; the count (nothing stays on the stack).
C_FARGS:
 CALL C_NEXT
 LD B,0
 LD A,(CV_TOK)
 CP ')'
 JR Z,C_FARGS_END
 CALL C_FARG
 INC B
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_FARGS_END
 CALL C_EMITS                   ; PUSH AF / PUSH HL
 DB 2,0F5H,0E5H
 CALL C_NEXT
 CALL C_FARG
 CALL C_EMITS                   ; LD C,A / EX DE,HL / POP HL / POP AF
 DB 4,04FH,0EBH,0E1H,0F1H
 LD B,2
C_FARGS_END:
 PUSH BC
 CALL C_EXPECT_RPAR
 POP BC
 RET
C_FARG:
 PUSH BC
 CALL C_EXPR
 CALL C_FLOATOP
 DB FOP_TOAHL
 POP BC
 RET

; HL = MACHINE symbol, '(' current: its declared number of arguments.
C_MCALL:
 LD A,(CV_TOK)
 CP '('
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 PUSH HL
 CALL C_MARGS
 POP HL
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD A,(HL)
 POP HL
 CP B
 LD A,E_ARGCOUNT
 JP NZ,C_ERROR
 LD A,SF_USED
 CALL C_SETFLAG
 CALL C_FLOATOP                 ; for the #MODULE checks
 DB FOP_CALL
 LD A,0CDH
 CALL C_EMIT
 PUSH BC
 CALL C_EMITREF
 POP BC
 XOR A
 LD (CV_CONST),A
 JP C_MCLEAN

; CODE(item, ...): bytes in the code where it stands; the value is HL.
; Items: "text" (no 0 after it), [e] (code that puts e in HL), <name>
; (the address of a function or label), BYTE, c / !, c, WORD, c / %, c,
; and c (a byte).
C_CODEEXPR:
 CALL C_NOTCONSTMODE
 CALL C_NEXT
 LD A,(CV_TOK)
 CP '('
 LD A,E_SYNTAX
 JP NZ,C_ERROR
C_CODE_ITEM:
 CALL C_NEXT
 LD A,(CV_TOK)
 CP T_STR
 JR NZ,C_CODE_1
 LD HL,CD_STR
 LD B,(HL)
 INC B
 JR C_CODE_STRTEST
C_CODE_STR:
 INC HL
 LD A,(HL)
 CALL C_EMIT
C_CODE_STRTEST:
 DJNZ C_CODE_STR
 CALL C_NEXT
 JR C_CODE_SEP
C_CODE_1:
 CP '['
 JR NZ,C_CODE_2
 CALL C_NEXT
 CALL C_EXPRHL
 CALL C_EXPECT_RBRACK
 JR C_CODE_SEP
C_CODE_2:
 CP '<'
 JR NZ,C_CODE_3
 CALL C_DECLLABEL               ; <name>: its address
 JR C_CODE_SEP
C_CODE_3:
 LD B,1
 CP T_BYTE
 JR Z,C_CODE_TYPED
 INC B
 CP T_WORD
 JR Z,C_CODE_TYPED
 CP '%'
 JR Z,C_CODE_TYPED
 DEC B
 JR C_CODE_VALUE
C_CODE_TYPED:
 PUSH BC
 CALL C_NEXT
 LD A,(CV_TOK)
 CP ','
 CALL Z,C_NEXT
 POP BC
C_CODE_VALUE:
 LD A,B                         ; a word: name +/- n too
 CP 2
 JR NZ,C_CODE_BYTE
 CALL C_WORDITEM
 JR C_CODE_SEP
C_CODE_BYTE:
 PUSH BC
 CALL C_CONSTEXPR
 POP BC
 LD A,L
 CALL C_EMIT
 DEC B
 JR Z,C_CODE_SEP
 LD A,H
 CALL C_EMIT
C_CODE_SEP:
 LD A,(CV_TOK)
 CP ','
 JP Z,C_CODE_ITEM
 XOR A
 LD (CV_CONST),A
 JP C_EXPECT_RPAR

; HL = function symbol, '(' should be current. Arguments go to IY+70H...
C_CALL:
 CALL C_SYMFLAGS
 AND SF_MACHINE
 JP NZ,C_MCALL
 PUSH HL
 LD A,(CV_TOK)
 CP '('
 LD A,E_SYNTAX
 JP NZ,C_ERROR
 CALL C_NEXT
 LD B,0                         ; argument count
 LD A,(CV_TOK)
 CP ')'
 JP Z,C_CALL_ARGSDONE
C_CALL_ARG:                     ; each to its parameter's type
 PUSH BC
 CALL C_EXPR
 POP BC
 POP HL
 PUSH HL
 PUSH BC
 LD C,B
 CALL C_ARGSLOT
 JR NC,C_CALL_ARGW
 CALL C_FLOATOP
 DB FOP_TOAHL
 JR C_CALL_ARGOK
C_CALL_ARGW:
 LD A,(CV_TYPE)
 OR A
 LD A,E_FPARAM
 JP NZ,C_ERROR
 CALL C_TOHL
C_CALL_ARGOK:
 POP BC
 INC B
 LD A,B
 CP L_PARAMS+1
 LD A,E_PARAMS
 JP NC,C_ERROR
 LD A,(CV_TOK)
 CP ','
 JR NZ,C_CALL_LAST
 LD A,(CV_TYPE)                 ; PUSH AF (a FLOAT) / PUSH HL
 OR A
 LD A,0F5H
 CALL NZ,C_EMIT
 LD A,0E5H
 CALL C_EMIT
 PUSH BC
 CALL C_NEXT
 POP BC
 JR C_CALL_ARG
C_CALL_LAST:
 ; the last argument is in HL (AHL): store it, then pop the others
 LD C,B
C_CALL_STORE:
 DEC C
 POP HL
 PUSH HL
 PUSH BC
 CALL C_ARGSLOT                 ; LD (IY+d),L / LD (IY+d+1),H [/ LD (IY+d+2),A]
 PUSH AF
 LD A,075H
 CALL C_IYEMIT
 INC E
 LD A,074H
 CALL C_IYEMIT
 POP AF
 INC E
 LD A,077H
 CALL C,C_IYEMIT
 POP BC
 LD A,C
 OR A
 JR Z,C_CALL_ARGSDONE
 POP HL                         ; POP HL [/ POP AF] for the one before
 PUSH HL
 PUSH BC
 DEC C
 CALL C_ARGSLOT
 POP BC
 LD A,0E1H
 CALL C_EMIT
 LD A,0F1H
 CALL C,C_EMIT
 JR C_CALL_STORE

; HL = function, C = parameter number (0 on) -> E = its offset from IY in
; the caller (70H + the sizes before it), CF = it is a FLOAT value. Keeps HL.
C_ARGSLOT:
 CALL C_SYMTYPE
 LD D,A
 LD E,070H
 LD B,C
 INC B
C_ARGSLOT_NEXT:
 SRL D
 DEC B
 RET Z
 LD A,E
 ADC A,2
 LD E,A
 JR C_ARGSLOT_NEXT

; A = op: FD op d (E = d).
C_IYEMIT:
 PUSH AF
 LD A,0FDH
 CALL C_EMIT
 POP AF
 CALL C_EMIT
 LD A,E
 JP C_EMIT
C_CALL_ARGSDONE:
 PUSH BC
 CALL C_EXPECT_RPAR
 POP BC
 POP HL
 ; typed functions: the argument count must match
 CALL C_SYMFLAGS
 AND SF_TYPED
 JR Z,C_CALL_EMIT
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD A,(HL)
 POP HL
 CP B
 LD A,E_ARGCOUNT
 JP NZ,C_ERROR
C_CALL_EMIT:
 CALL C_SYMFLAGS                ; the result: AHL for a FLOAT function
 AND SF_FRET
 LD (CV_TYPE),A
 LD A,SF_USED
 CALL C_SETFLAG
 CALL C_FLOATOP                 ; for the #MODULE checks
 DB FOP_CALL
 LD A,0CDH                      ; CALL nn
 CALL C_EMIT
 CALL C_EMITREF
 XOR A
 LD (CV_CONST),A
 RET

SF_TYPED        EQU 010H        ; function with typed parameters or result

C_EXPECT_RPAR:
 LD A,(CV_TOK)
 CP ')'
 LD A,E_EXPECT_RPAR
 JP NZ,C_ERROR
 JP C_NEXT

; ---------------------------------------------------------------------------
; Runtime calls. HL = name (length byte + chars): CALL it through the
; symbol table (SK_RUNTIME), whose fixup chain the link fills in.
C_CALLRT:
 LD A,0CDH
 CALL C_EMIT
; Emit the address of the runtime name at HL.
C_RTREF:
 PUSH HL
 LD HL,CD_NAME                  ; the current token may be a name
 LD DE,CD_NAMESAVE
 LD BC,L_NAME+2
 LDIR
 POP HL
 CALL C_RTSYM
 CALL C_EMITREF
 LD HL,CD_NAMESAVE
 LD DE,CD_NAME
 LD BC,L_NAME+2
 LDIR
 RET

