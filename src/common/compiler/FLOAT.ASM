; Compiler - FLOAT (PG_COMP4 at MMU5, docs/float.md).
;
; Reached only through C_FLOATOP (resident), which maps this page, calls
; F_ENTRY with the operation in CV_FOP and maps the page before back.
; Nothing here calls the front end or the assembler, nor C_FLOATOP; the
; lexer is not called either (it may come here itself).
;
; f24 (as libfloat and slangc): L, H, A. A = sign (bit 7) and exponent
; (7 bits, bias 63); HL = the mantissa without its leading 1. A AND 7FH = 0
; is 0, exponent 127 is infinity (HL = 0) or NaN.
;
; Exact arithmetic is done on F_BIGLEN-byte unsigned integers, low byte
; first (F_BIG0 .. F_BIG2, kept on this page).

FOP_NOP         EQU 0
FOP_PARSE       EQU 1
FOP_TOAHL       EQU 2
FOP_FTOI        EQU 3
FOP_LOADVAR     EQU 4
FOP_STOREVAR    EQU 5
FOP_COMBINE     EQU 6
FOP_NEG         EQU 7
FOP_DATA        EQU 8
FOP_MSG         EQU 9
FOP_RTKIND      EQU 10
FOP_CONSTSET    EQU 11
FOP_CONSTGET    EQU 12
FOP_PPDIR       EQU 13              ; #MODULE: MODULE.ASM
FOP_MODHEAD     EQU 14
FOP_MODPAGE     EQU 15
FOP_MODSTART    EQU 16
FOP_MODTOP      EQU 17
FOP_MODEND      EQU 18
FOP_CALL        EQU 19
FOP_MODMAP      EQU 20
FOP_FUNCOF      EQU 21
FOP_FUNCLABEL   EQU 22
FOP_ASMLABEL    EQU 23
FOP_CALLBY      EQU 24
FOP_NOTMAP      EQU 25              ; a file read named SOURCE.MAP: no disk map
FOP_FIXREC      EQU 26              ; a record of PG_ASMFIX (A_FIXREC, the code pass's words)
FOP_WORD        EQU 27              ; a word name +/- n (CONST lists, CODE)
FOP_ALIASAT     EQU 28              ; MACHINE f: label +/- n: an alias the program cannot name

F_BIGLEN        EQU 32
F_MAXDIGITS     EQU 40              ; 10^40 * 2^80 < 2^256
F_WARNDIGITS    EQU 16              ; slangc rounds through a double from here

; Jump to operation CV_FOP; A, BC, DE and HL are passed on as they are.
F_ENTRY:
 PUSH HL
 PUSH DE
 LD HL,(CV_FOP)
 LD H,0
 ADD HL,HL
 LD DE,F_OPS
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 POP DE
 EX (SP),HL
 RET
F_OPS:
 DW F_NOP,F_PARSE,F_TOAHL,F_FTOI,F_LOADVAR,F_STOREVAR,F_COMBINE,F_NEG
 DW F_DATA,F_MSG,F_RTKIND,F_CONSTSET,F_CONSTGET
 DW F_PPDIR,F_MODHEAD,F_MODPAGE,F_MODSTART,F_MODTOP,F_MODEND,F_CALL,F_MODMAP   ; #MODULE
 DW F_FUNCOF,F_FUNCLABEL,F_ASMLABEL,F_CALLBY,F_NOTMAP,F_FIXREC,F_WORD,F_ALIASAT

F_NOP:
 RET

; FOP_FIXREC: A = kind (0 word, 1 byte, 2 relative, 3 a constant added to
; the word the link fills), DE = symbol, HL = constant, C = A_HILO: the
; record of a later fill at CV_PC in PG_ASMFIX (A_FIXUP, A_FIXADD read it).
; -> CF when the table is full; B = the kind.
F_FIXREC:
 LD B,A
 PUSH BC
 PUSH HL                        ; constant
 PUSH DE                        ; symbol
 LD E,PG_ASMFIX
 CALL C_WIN
 LD HL,(WIN_BASE)
 LD DE,AFIX_MAX
 OR A
 SBC HL,DE
 ADD HL,DE
 CCF
 JR C,F_FIXREC_FULL
 INC HL
 LD (WIN_BASE),HL
 DEC HL
 ADD HL,HL                      ; * 10
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE
 LD DE,AFIX_BASE
 ADD HL,DE
 LD DE,(CV_PC)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 POP DE                         ; symbol
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 POP DE                         ; constant
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 POP BC
 LD A,(CV_MODON)                ; and the module + 1 in bits 2-7 (#MODULE)
 OR A
 JR Z,F_FIXREC_KIND
 LD A,(CV_MODCUR)
 INC A
 ADD A,A
 ADD A,A
F_FIXREC_KIND:
 OR B
 LD (HL),A
 INC HL
 LD DE,(CV_LINENO)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,C                         ; bit 6 LOW, bit 7 HIGH (a byte, kind 1)
 RRCA
 RRCA
 AND 0C0H
 LD C,A
 LD A,(CV_SRC)
 OR C
 LD (HL),A
 OR A
 RET
F_FIXREC_FULL:
 POP DE
 POP HL
 POP BC
 RET

; FOP_WORD: DE = a name read in a CONST list's or CODE's word
; item (C_WORDITEM: a variable or array of the program, a CONST [list], a
; function, a #ASM label or alias, a runtime name), HL = the number added:
; the word. An address known now: it + n. Else the name's chain (a variable
; at a label: its label's or runtime name's, C_CHAINOF), and n added after
; the link (a kind 3 record), as #ASM's DW name+n.
F_WORD:
 EX DE,HL                       ; HL = name, DE = n
 CALL C_SYMKIND
 CP SK_GVAR
 JR Z,F_WORD_VAR
 CP SK_RUNTIME
 JR Z,F_WORD_LATER
 CP SK_FUNC
 LD A,SF_USED
 CALL Z,C_SETFLAG
 CALL C_SYMFLAGS
 RLA                            ; SF_DEFINED: its address
 JR C,F_WORD_KNOWN
 JR F_WORD_LATER
F_WORD_VAR:
 CALL C_SYMFLAGS
 AND SF_DEFER+SF_DEFINED
 CP SF_DEFER                    ; at a label, or a CONST [list] not placed
 JR NZ,F_WORD_KNOWN
 CALL C_CHAINOF
F_WORD_LATER:
 LD A,D
 OR E
 JR Z,F_WORD_REF
 PUSH HL
 EX DE,HL                       ; HL = n
 LD DE,0
 LD C,D
 LD A,3
 CALL F_FIXREC
 POP HL
 LD A,E_CODEFULL                ; (the table of later fills: AFIX_MAX)
 JP C,C_ERROR
F_WORD_REF:
 JP C_EMITREF
F_WORD_KNOWN:
 PUSH DE
 CALL C_SYMVALUE
 POP HL
 ADD HL,DE
 JP C_EMITW

; FOP_ALIASAT: DE = a label (#ASM label, alias, CONST [list],
; runtime name), HL = n -> DE = a new SK_ALIAS of it + n, named "+" (no
; program can write that name: it is never looked up), as CONST x = label
; + n: A_FIXUP fills it, or binds it to the runtime name (whose piece is
; then linked: SF_RTROOT, as a CONST's).
F_ALIASAT:
 LD A,(CV_MODON)                ; (not in a #MODULE: #END would drop it
 OR A                           ;  before A_FIXUP)
 LD A,E_UNSUPPORTED
 JP NZ,C_ERROR
 PUSH HL
 PUSH DE
 LD HL,CD_NAME                  ; (the current token's name is kept: a
 LD DE,CD_NAMESAVE              ;  name may follow without ';')
 LD BC,L_NAME+2
 LDIR
 LD HL,CD_NAME
 LD (HL),1
 INC HL
 LD (HL),'+'
 LD A,SK_ALIAS
 CALL C_ADD                     ; HL = the alias
 PUSH HL
 LD HL,CD_NAMESAVE
 LD DE,CD_NAME
 LD BC,L_NAME+2
 LDIR
 POP HL
 PUSH HL                        ; (an alias has a reader block after its
 LD HL,(CV_SYMTOP)              ;  name, as a prescan CONST: C_SYMSKIP;
 LD DE,RB_SIZE                  ;  C_ADD made room for it)
 ADD HL,DE
 LD (CV_SYMTOP),HL
 POP HL
 POP DE
 PUSH HL
 LD BC,S_COUNT
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 EX DE,HL
 CALL C_SYMKIND
 CP SK_RUNTIME
 LD A,SF_RTROOT
 CALL Z,C_SETFLAG
 POP HL
 POP DE                         ; n
 CALL C_SETVALUE
 EX DE,HL                       ; DE = the alias
 RET

; FOP_NOTMAP: HL = a file the compile reads (#INCLUDE, #ASM INCLUDE ,B):
; when its last part is SOURCE.MAP, CV_MAPSKIP = 1: the map is then not
; written to the disk (it could be that file), only to PG_MAP (EXTEND M),
; with the warning. Read it is. Keeps BC, DE, HL (and A).
F_NOTMAP:
 PUSH DE
 PUSH HL
 LD D,H
 LD E,L                         ; DE = the last part
F_NOTMAP_SCAN:
 LD A,(HL)
 INC HL
 OR A
 JR Z,F_NOTMAP_CMP
 CP '/'
 JR Z,F_NOTMAP_PART
 CP 05CH
 JR Z,F_NOTMAP_PART
 CP ':'
 JR NZ,F_NOTMAP_SCAN
F_NOTMAP_PART:
 LD D,H
 LD E,L
 JR F_NOTMAP_SCAN
F_NOTMAP_CMP:
 LD HL,F_NAME_MAP
F_NOTMAP_CHAR:
 LD A,(DE)
 CP 'a'
 JR C,F_NOTMAP_UP
 CP 'z'+1
 JR NC,F_NOTMAP_UP
 SUB 020H
F_NOTMAP_UP:
 CP (HL)
 JR NZ,F_NOTMAP_NO
 OR A
 JR Z,F_NOTMAP_YES              ; both ended
 INC DE
 INC HL
 JR F_NOTMAP_CHAR
F_NOTMAP_YES:
 LD A,1
 LD (CV_MAPSKIP),A
F_NOTMAP_NO:
F_NOTMAP_END:
 POP HL
 POP DE
 RET
F_NAME_MAP: DB "SOURCE.MAP",0

; ---------------------------------------------------------------------------
; FOP_PARSE: HL = a number "digits.digits" in CD_LINE (the lexer has seen
; the form) -> CV_FNUM = its f24, HL after it; CF: more than F_MAXDIGITS
; digits (CV_FNUM = 0). As slangc's LabelUtils.ConvertToF24, but from the
; decimal digits exactly: q = floor(D * 2^80 / 10^k) for the digits D with
; k after the point; its top bit t gives the exponent t - 80, its top 18
; bits rounded half up the mantissa. The range is checked before the
; rounding, whose carry may then step the exponent (as ConvertToF24).
F_PARSE:
 LD IX,F_BIG0
 CALL F_BIGCLEAR
 LD BC,0                        ; B = digits after the point, C = all digits
 XOR A
 LD (F_SIGNIF),A
 LD (F_POINT),A
F_PARSE_NEXT:
 LD A,(HL)
 CP '.'
 JR NZ,F_PARSE_DIGIT
 LD A,(F_POINT)                 ; a second point ends it
 OR A
 JR NZ,F_PARSE_END
 LD A,'.'
 LD (F_POINT),A
 INC HL
 JR F_PARSE_NEXT
F_PARSE_DIGIT:
 SUB '0'
 JR C,F_PARSE_END
 CP 10
 JR NC,F_PARSE_END
 INC HL
 INC C
 PUSH AF
 LD A,(F_POINT)
 OR A
 JR Z,F_PARSE_INT
 INC B
F_PARSE_INT:
 POP AF
 LD E,A                         ; significant digits: from the first non-zero
 LD A,(F_SIGNIF)
 OR A
 JR NZ,F_PARSE_COUNT
 OR E
 JR Z,F_PARSE_SKIP
 XOR A
F_PARSE_COUNT:
 INC A
 LD (F_SIGNIF),A
F_PARSE_SKIP:
 LD A,C
 CP F_MAXDIGITS+1
 JR NC,F_PARSE_NEXT             ; too long: read on, report at the end
 LD A,E
 PUSH BC
 PUSH HL
 CALL F_MUL10ADD
 POP HL
 POP BC
 JR F_PARSE_NEXT
F_PARSE_END:
 PUSH HL
 LD A,C
 CP F_MAXDIGITS+1
 JR NC,F_PARSE_LONG
 LD A,(F_SIGNIF)
 CP F_WARNDIGITS
 CALL NC,F_WARNLONG
 ; q = D * 2^80 / 10^k
 LD IX,F_BIG0
 CALL F_BIGZERO
 JR Z,F_PARSE_ZERO
 CALL F_SHL80
 LD A,B
 OR A
 JR Z,F_PARSE_DIVIDED
F_PARSE_DIV:
 PUSH BC
 CALL F_DIV10
 POP BC
 DJNZ F_PARSE_DIV
F_PARSE_DIVIDED:
 CALL F_BIGZERO                 ; below 2^-80: 0
 JP Z,F_PARSE_ZERO
 CALL F_TOPBIT                  ; HL = t
 LD DE,80+64                    ; exponent e = t - 80; e > 63: infinity
 OR A
 SBC HL,DE
 JR NC,F_PARSE_INF              ; (t >= 144)
 ADD HL,DE
 LD DE,80-62
 OR A
 SBC HL,DE
 JR C,F_PARSE_ZERO              ; e < -62: 0
 ADD HL,DE
 CALL F_MANT18                  ; CDE = the 18 bits from bit t down
 PUSH HL
 LD HL,1                        ; round half up: (m + 1) >> 1
 ADD HL,DE
 EX DE,HL
 LD A,C
 ADC A,0
 SRL A
 RR D
 RR E                           ; A = 1 (or 2 after a carry), DE = mantissa
 POP HL
 LD BC,-80+63                   ; A' = t - 80 + 63
 ADD HL,BC
 CP 2
 JR C,F_PARSE_A
 INC L                          ; carried into a 2: the exponent steps
F_PARSE_A:
 LD A,L
 OR A
F_PARSE_SET:                    ; A, DE; CF as it is
 LD (CV_FNUM),DE
 LD (CV_FNUM+2),A
 POP HL
 RET
F_PARSE_INF:
 LD A,07FH
 LD DE,0
 OR A
 JR F_PARSE_SET
F_PARSE_LONG:
 XOR A
 LD D,A
 LD E,A
 SCF
 JR F_PARSE_SET
F_PARSE_ZERO:
 XOR A
 LD D,A
 LD E,A
 JR F_PARSE_SET

; FOP_RTKIND: the runtime name CD_RTNAME was found with flags CV_SLBFLAGS
; -> CF: its arguments are FLOATs (a FLOAT result, and FTOI), not ITOF,
; UTOF, i16tof24, u16tof24 (an integer in, a FLOAT out). Keeps A, HL.
F_RTKIND:
 PUSH AF
 PUSH HL
 LD HL,F_INTARGS
F_RTKIND_NEXT:
 LD A,(HL)
 OR A
 JR Z,F_RTKIND_NOTINT
 LD DE,CD_RTNAME
 LD B,A
 INC B
 PUSH HL
F_RTKIND_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,F_RTKIND_DIFF
 INC HL
 INC DE
 DJNZ F_RTKIND_CMP
 POP HL                         ; an integer argument
 OR A
 JR F_RTKIND_END
F_RTKIND_DIFF:
 POP HL
 LD A,(HL)
 INC A
 ADD A,L
 LD L,A
 JR NC,F_RTKIND_NEXT
 INC H
 JR F_RTKIND_NEXT
F_RTKIND_NOTINT:
 LD A,(CV_SLBFLAGS)
 RRA                            ; bit 0: a FLOAT result
 JR C,F_RTKIND_END
 LD HL,F_RT_FTOI
 LD DE,CD_RTNAME
 LD B,5
F_RTKIND_FTOI:
 LD A,(DE)
 CP (HL)
 SCF
 JR NZ,F_RTKIND_CCF
 INC HL
 INC DE
 DJNZ F_RTKIND_FTOI
 SCF
 JR F_RTKIND_END
F_RTKIND_CCF:
 CCF
F_RTKIND_END:
 POP HL
 POP DE                         ; (AF: A back, the CF kept)
 LD A,D
 RET
F_INTARGS:
 DB 4,"ITOF",4,"UTOF",8,"I16TOF24",8,"U16TOF24",0

; FOP_CONSTSET: HL = a CONST, DE = its value as an integer, the value's
; type in CV_TYPE. A FLOAT that is a whole number from -32768 to 65535 is
; the integer (as slangc, which reads CONST X = 2.0 as 2); another FLOAT
; is a FLOAT CONST (S_TYPE, its A at S_COUNT). Keeps HL.
F_CONSTSET:
 LD A,(CV_TYPE)
 OR A
 JR Z,F_CONSTSET_INT
 CALL F_WHOLE
 JR NC,F_CONSTSET_INT
 LD DE,(CV_VAL)
 CALL C_SETVALUE
 LD A,(CV_VALA)
 LD B,ST_FLOAT
 JR F_CONSTSET_T
F_CONSTSET_INT:
 CALL C_SETVALUE
 XOR A
 LD B,A
F_CONSTSET_T:
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD (HL),A
 LD DE,S_TYPE-S_COUNT
 ADD HL,DE
 LD (HL),B
 POP HL
 RET

; FOP_CONSTGET: HL = a FLOAT CONST: it is the value (a constant).
F_CONSTGET:
 CALL C_SYMVALUE
 LD (CV_VAL),DE
 LD DE,S_COUNT
 ADD HL,DE
 LD A,(HL)
 LD (CV_VALA),A
 LD A,1
 LD (CV_CONST),A
 LD (CV_TYPE),A
 RET

; The FLOAT constant CV_VAL, CV_VALA: a whole number from -32768 to 65535
; -> DE = it, NC; CF when it is not. Keeps HL.
F_WHOLE:
 PUSH HL
 LD HL,(CV_VAL)
 LD A,(CV_VALA)
 LD C,A                         ; the sign
 AND 07FH
 LD DE,0
 JR Z,F_WHOLE_OK                ; 0
 SUB 63                         ; e
 JR C,F_WHOLE_NO                ; below 1
 CP 16
 JR NC,F_WHOLE_NO               ; 65536 and more
 NEG
 ADD A,16
 LD B,A                         ; 16 - e shifts of 1.m
 LD D,1
 JR Z,F_WHOLE_SHIFTED
F_WHOLE_SHIFT:
 SRL D
 RR H
 RR L
 JR C,F_WHOLE_NO                ; a fraction
 DJNZ F_WHOLE_SHIFT
F_WHOLE_SHIFTED:
 EX DE,HL                       ; DE = the size
 BIT 7,C
 JR Z,F_WHOLE_OK
 LD HL,32768                    ; negative: down to -32768
 OR A
 SBC HL,DE
 JR C,F_WHOLE_NO
 LD HL,0
 OR A
 SBC HL,DE
 EX DE,HL
F_WHOLE_OK:
 POP HL
 OR A
 RET
F_WHOLE_NO:
 POP HL
 SCF
 RET

; FOP_MSG: print error A (below 80H, or 0C0H on), for C_REPORT.
F_MSG:
 LD HL,C_MESSAGES
 CP 0C0H
 JR C,F_MSG_FIND
 SUB 0C0H
 LD HL,F_MESSAGES
F_MSG_FIND:
 OR A
 JR Z,F_MSG_PUT
 LD B,A
F_MSG_NEXT:
 LD A,(HL)
 INC HL
 OR A
 JR NZ,F_MSG_NEXT
 DJNZ F_MSG_NEXT
F_MSG_PUT:
 JP K_PUTS
C_MESSAGES:
 DB "Syntax error",0
 DB "Line longer than 255 characters",0
 DB "Name longer than 32 characters",0
 DB "Bad number",0
 DB "Unterminated string",0
 DB "Undefined name",0
 DB "Name already defined",0
 DB "Symbol table full",0
 DB "';' expected",0
 DB "')' expected",0
 DB "Name expected",0
 DB "Constant expression expected",0
 DB "Variable expected",0
 DB "More than 240 bytes of locals",0
 DB "More than 8 parameters",0
 DB "Loops nested deeper than 16",0
 DB "Code does not fit",0
 INCLUDE "host/chost_msgorg.inc"
 DB "MAIN() is not defined",0
 DB "Function used but not defined",0
 DB "CONST depends on itself or is undefined",0
 DB "Wrong number of arguments",0
 DB "'=' expected",0
 DB "TO or DOWNTO expected",0
 DB "BEGIN expected",0
 DB "END expected",0
 DB "ORG or WORK after code",0
 INCLUDE "host/chost_msgarea.inc"
 DB "The runtime needs a function that is not defined",0
 DB "Not supported yet",0
 DB "Label used but not defined",0
 DB "Runtime library damaged",0
 DB "Expression expected",0
 DB "Nested too deeply",0
 DB "#INCLUDE file not found, too big or nested too deeply",0
 DB "More than 16 #INCLUDE or 512 #IF lines",0
 DB "UNTIL expected",0
 DB "EXIT or CONTINUE outside a loop",0
 DB "OTHERS must be the last branch",0
 DB "More initial values than elements",0
 DB "']' expected",0
 DB "Array too large",0
 DB "No initial value with a ':' address",0
 DB "A #ASM label may only have a constant added",0
 DB "Only a global may be at a #ASM label",0
 DB "CONST not known at this #IF",0
 DB "CONST ASM: a value, and only outside functions",0

F_MESSAGES:
 DB "FLOAT cannot be used here",0
 DB "Cannot pass FLOAT value to non-FLOAT parameter",0
 DB "Cannot return FLOAT from non-FLOAT function",0
 DB "A FLOAT CONST must be one number",0
 DB "Parameters take more than 16 bytes",0
 DB "CONST __NOROM must be 0 or 1",0
 DB "CONST __LOWRAM must be 0 or a page from 30 to 54 (184 with __RAM2MB)",0
 DB "CONST __LOWRAM needs CONST __NOROM = 1",0
 ; #MODULE (MODULE.ASM, LINK.ASM)
 DB "#MODULE needs PAGE n in the IDE (#MODULE $addr PAGE n)",0
 DB "Write #MODULE $addr PAGE n [RESIDENT] on one line",0
 DB "#MODULE inside a #MODULE",0
 DB "Too many #MODULEs (32)",0
#IF MZ25_MOD_EMBEDDED == 1
 DB "#MODULE PAGE must be 0-31",0
#ELSE
 DB "#MODULE PAGE must be 30 to 55 (185 with __RAM2MB)",0
#ENDIF
 DB "#MODULE PAGE is already used by another #MODULE",0
 DB "#MODULE PAGE has //#PAGE data",0
#IF MZ25_MOD_EMBEDDED == 1
 DB "#MODULE must start at C000H",0
#ELSE
 DB "#MODULE window must be 0000H-3FFFH or 8000H-DFFFH",0
#ENDIF
 DB "#MODULE at 0000H-1FFFH starts at 0010H or later",0
 DB "#MODULE PAGE is not free (CONST __RAM2MB needs a 2MB Next)",0
 DB "A #MODULE's VAR and ARRAY come before its functions, without = or :",0
 DB "No #ASM block at the top level of a #MODULE",0
 DB "#MODULE without #END",0
 DB "#END without #MODULE",0
 DB "#MODULE does not fit its 8K window",0
 DB "Too many names for a #MODULE",0
 DB "Too many references from #MODULEs (870)",0
 DB "Too many functions in #MODULEs (256)",0
 DB "#MODULE at 0000H-3FFFH needs CONST __LOWRAM",0
 DB "#MODULE at 0000H-1FFFH must use the __LOWRAM page",0
 DB "#MODULE at 2000H-3FFFH: the __LOWRAM page is for 0000H-1FFFH",0
 DB "#MODULE: the __LOWRAM pages n and n+1 are for 0000H-3FFFH",0
#IF MZ25_MOD_EMBEDDED == 1
 DB "#MODULE reserves C000H-DFFFH (check code, WORK and stack)",0
#ELSE
 DB "#MODULE window overlaps the main code, WORK or stack (move them)",0
#ENDIF
 DB "#MODULE reaches a function of another #MODULE in the same window",0
#IF MZ25_MOD_EMBEDDED == 1
 DB "Call MZ_MODULE from the main program only",0
#ELSE
 DB "ZXN_MODULE is reached from a #MODULE: call it from the main program only",0
#ENDIF
 DB "Too many calls to check the #MODULEs",0
 DB "MAIN() or a function the runtime calls is in a #MODULE",0
 DB "Not available on this target",0

; The warning for a constant slangc may round differently.
F_WARNLONG:
 PUSH BC
 LD A,(CV_PASS)                 ; once, in the code pass
 CP 2
 JR NZ,F_WARNLONG_END
 LD A,(CV_PEEKING)
 OR A
 JR NZ,F_WARNLONG_END
 CALL C_LINEHEAD
 LD HL,F_MSG_LONG
 CALL K_PUTS
F_WARNLONG_END:
 POP BC
 RET
F_MSG_LONG: DB "Warning: FLOAT constant with 16 or more digits",13,0

; ---------------------------------------------------------------------------
; Values. The expression's value is a constant (CV_CONST = 1: CV_VAL, and
; CV_VALA for a FLOAT) or at run time (HL, or AHL for a FLOAT); CV_TYPE
; tells which (0 integer, 1 FLOAT).

; FOP_TOAHL: the value as a FLOAT in AHL at run time (an integer through
; i16tof24, as slangc).
F_TOAHL:
 LD A,(CV_CONST)
 OR A
 JR Z,F_TOAHL_CODE
 LD HL,(CV_VAL)
 LD A,(CV_TYPE)
 OR A
 LD A,(CV_VALA)
 CALL Z,F_ITOF
 CALL F_EMITAHL
 JR F_SETRT
F_TOAHL_CODE:
 LD A,(CV_TYPE)
 OR A
 JR NZ,F_SETRT
 LD HL,F_RT_ITOF
 CALL F_CALLRT
F_SETRT:                        ; the value: a FLOAT in AHL
 XOR A
 LD (CV_CONST),A
 INC A
 LD (CV_TYPE),A
 RET

; FOP_FTOI: the FLOAT value as an integer in HL at run time (FTOI: towards
; 0, saturating; as slangc on an assignment).
F_FTOI:
 CALL F_TOAHL
 LD HL,F_RT_FTOI
 CALL F_CALLRT
 XOR A
 LD (CV_CONST),A
 LD (CV_TYPE),A
 RET

; FOP_NEG: - of the FLOAT value. A constant 0 stays 0 (as slangc's
; ConvertToF24(-0.0)); at run time the sign is flipped (XOR 80H, as slangc).
F_NEG:
 LD A,(CV_CONST)
 OR A
 JR Z,F_NEG_CODE
 LD A,(CV_VALA)
 LD B,A
 AND 07FH
 RET Z
 LD A,B
 XOR 080H
 LD (CV_VALA),A
 RET
F_NEG_CODE:
 CALL C_EMITS
 DB 2,0EEH,080H
 RET

; FOP_DATA: the constant value as an f24 in the code (initial values);
; A = 1: an integer as i16tof24 (signed), 2: unsigned (FLOAT list items, as
; slangc's (double) of the value).
F_DATA:
 LD B,A
 LD HL,(CV_VAL)
 LD A,(CV_TYPE)
 OR A
 LD A,(CV_VALA)
 JR NZ,F_DATA_EMIT
 DJNZ F_DATA_U
 CALL F_ITOF
 JR F_DATA_EMIT
F_DATA_U:
 CALL F_UTOF
F_DATA_EMIT:
 PUSH AF
 LD A,L
 CALL C_EMIT
 LD A,H
 CALL C_EMIT
 POP AF
 JP C_EMIT

; FOP_LOADVAR: HL = a FLOAT variable -> its value in AHL.
F_LOADVAR:
 CALL C_SYMVALUE
 CALL C_SYMKIND
 CP SK_LVAR
 JR Z,F_LOADVAR_LOCAL
 LD A,021H                      ; LD HL,v / LD E,(HL) / INC HL / LD D,(HL) /
 CALL C_EMITADDR                ; INC HL / LD A,(HL) / EX DE,HL
 CALL C_EMITS
 DB 6,05EH,023H,056H,023H,07EH,0EBH
 JR F_SETRT
F_LOADVAR_LOCAL:                ; LD L,(IY+d) / LD H,(IY+d+1) / LD A,(IY+d+2)
 LD HL,F_IY_LOAD
 CALL F_IYOPS
 JR F_SETRT

; FOP_STOREVAR: HL = a FLOAT variable: store AHL (it stays in AHL).
F_STOREVAR:
 CALL C_SYMVALUE
 CALL C_SYMKIND
 CP SK_LVAR
 JR Z,F_STOREVAR_LOCAL
 LD A,0EBH                      ; EX DE,HL / LD HL,v / LD (HL),E / INC HL /
 CALL C_EMIT                    ; LD (HL),D / INC HL / LD (HL),A / EX DE,HL
 LD A,021H
 CALL C_EMITADDR
 CALL C_EMITS
 DB 6,073H,023H,072H,023H,077H,0EBH
 RET
F_STOREVAR_LOCAL:
 LD HL,F_IY_STORE
; HL = three opcodes: each as FD op d, d+1, d+2 (E = d).
F_IYOPS:
 LD B,3
F_IYOPS_NEXT:
 LD A,0FDH
 CALL C_EMIT
 LD A,(HL)
 CALL C_EMIT
 LD A,E
 CALL C_EMIT
 INC HL
 INC E
 DJNZ F_IYOPS_NEXT
 RET
F_IY_LOAD:  DB 06EH,066H,07EH
F_IY_STORE: DB 075H,074H,077H

; FOP_COMBINE: C = op, the left operand from the expression stack: B = 1
; constant (DE = its value, CV_LVALA, CV_LTYPE) or 0 pushed (DE = the
; address after the PUSH, CV_LTYPE: PUSH AF / PUSH HL for a FLOAT, PUSH HL
; for an integer); the right operand is the current value. One of them is
; a FLOAT. + - * / give a FLOAT, comparisons 0 or 1 (as slangc: AHL left,
; CDE right, f24cmp; > and <= swap the operands first).
F_COMBINE:
 LD A,C
 CP OP_DIV+1
 JR C,F_COMB_OK
 CP OP_EQ
 JR C,F_COMB_BAD
 CP OP_GE+1
 JR C,F_COMB_OK
F_COMB_BAD:
 LD A,E_FLOAT
 JP F_ERROR
F_COMB_OK:
 LD A,(CV_CONSTMODE)            ; CONST (and initial values): no FLOAT
 OR A                           ; arithmetic, only one number
 JR Z,F_COMB_NOTCONST
 LD A,(CV_PPLINE)
 OR A
 LD A,E_FCONST
 JP Z,F_ERROR
 LD A,E_FLOAT                   ; (#IF: no FLOAT at all)
 JP F_ERROR
F_COMB_NOTCONST:
 LD A,B                         ; constant + - * / constant: folded when
 LD HL,CV_CONST                 ; the result is exact (as slangc)
 AND (HL)
 JR Z,F_COMB_CODE
 LD A,C
 CP OP_DIV+1
 JR NC,F_COMB_CODE
 PUSH BC
 PUSH DE
 CALL F_FOLD
 POP DE
 POP BC
 RET NC
F_COMB_CODE:
 PUSH BC
 LD A,B
 OR A
 JR Z,F_COMB_LRUN
 PUSH DE                        ; left constant: right to CDE, left to AHL
 CALL F_TOAHL
 CALL C_EMITS
 DB 2,04FH,0EBH                 ; LD C,A / EX DE,HL
 POP HL
 LD A,(CV_LTYPE)
 OR A
 LD A,(CV_LVALA)
 CALL Z,F_ITOF
 CALL F_EMITAHL
 JR F_COMB_OP
F_COMB_LRUN:
 LD A,(CV_CONST)
 OR A
 JR Z,F_COMB_BOTH
 LD HL,(CV_PC)                  ; right constant: take the PUSH back
 OR A
 SBC HL,DE
 JR NZ,F_COMB_BOTH
 EX DE,HL
 DEC HL
 LD A,(CV_LTYPE)
 OR A
 JR Z,F_COMB_TAKEN
 DEC HL
F_COMB_TAKEN:
 LD (CV_PC),HL
 CALL Z,F_COMB_LITOF            ; (Z still from CV_LTYPE)
 LD HL,(CV_VAL)
 LD A,(CV_TYPE)
 OR A
 LD A,(CV_VALA)
 CALL Z,F_ITOF
 CALL F_EMITCDE
 JR F_COMB_OP
F_COMB_BOTH:
 CALL F_TOAHL
 CALL C_EMITS
 DB 3,04FH,0EBH,0E1H            ; LD C,A / EX DE,HL / POP HL
 LD A,(CV_LTYPE)
 OR A
 JR Z,F_COMB_LINT
 LD A,0F1H                      ; POP AF
 CALL C_EMIT
 JR F_COMB_OP
F_COMB_LINT:                    ; (i16tof24 loads DE for a negative one:
 LD A,0D5H                      ; PUSH DE / CALL I16TOF24 / POP DE)
 CALL C_EMIT
 CALL F_COMB_LITOF
 LD A,0D1H
 CALL C_EMIT
F_COMB_OP:
 POP BC
 LD A,C
 CP OP_EQ
 JR NC,F_COMB_CMP
 ADD A,A
 LD E,A
 LD D,0
 LD HL,F_RT_ARITH
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL F_CALLRT
 JP F_SETRT
F_COMB_CMP:
 SUB OP_EQ
 LD E,A
 LD D,0
 LD HL,F_CMPJR
 ADD HL,DE
 LD B,(HL)
 CP OP_GT-OP_EQ
 JR Z,F_COMB_SWAP
 CP OP_LE-OP_EQ
 JR NZ,F_COMB_CALL
F_COMB_SWAP:                    ; EX DE,HL / LD B,A / LD A,C / LD C,B
 CALL C_EMITS
 DB 4,0EBH,047H,079H,048H
F_COMB_CALL:
 LD HL,F_RT_CMP
 CALL F_CALLRT
 LD HL,0                        ; LD HL,0 / JR cc,+1 / INC HL
 LD A,021H
 CALL C_EMITAW
 LD A,B
 CALL C_EMIT
 LD A,1
 CALL C_EMIT
 LD A,023H
 CALL C_EMIT
 XOR A
 LD (CV_CONST),A
 LD (CV_TYPE),A
 RET
F_COMB_LITOF:                   ; the integer left in HL: CALL i16tof24
 LD HL,F_RT_ITOF
 JP F_CALLRT
F_CMPJR:                        ; the JR that skips INC HL when it is false
 DB 020H,028H,030H,030H,038H,038H ; == <> < > <= >=
F_RT_ARITH: DW F_RT_ADD,F_RT_SUB,F_RT_MUL,F_RT_DIV

; ---------------------------------------------------------------------------
; Folding. C = op (+ - * /), DE / CV_LVALA / CV_LTYPE the left constant,
; CV_VAL / CV_VALA / CV_TYPE the right one -> NC: the exact result is the
; value (a FLOAT constant); CF: it is not exact (or 0 divides, or an
; infinity or NaN is in it), the code computes it. Integers become their
; exact f24 first. A value is M * 2^(e - 79): M = 1.m (17 bits), e the
; biased exponent.
F_FOLD:
 PUSH BC
 EX DE,HL
 LD A,(CV_LTYPE)
 OR A
 LD A,(CV_LVALA)
 CALL Z,F_ITOF
 LD IX,F_OPL
 CALL F_SPLIT
 LD HL,(CV_VAL)
 LD A,(CV_TYPE)
 OR A
 LD A,(CV_VALA)
 CALL Z,F_ITOF
 LD IX,F_OPR
 CALL F_SPLIT
 POP BC
 LD A,(F_OPL+3)                 ; an infinity or NaN: not here
 CP 127
 SCF
 RET Z
 LD A,(F_OPR+3)
 CP 127
 SCF
 RET Z
 LD A,C
 CP OP_MUL
 JP Z,F_FOLD_MUL
 JP NC,F_FOLD_DIV
 ; + -: fixed point, value * 2^80 = M * 2^(e+1) (0: 0)
 CP OP_SUB
 JR NZ,F_FOLD_ADD
 LD A,(F_OPR+4)
 XOR 080H
 LD (F_OPR+4),A
F_FOLD_ADD:
 LD IX,F_BIG0
 LD HL,F_OPL
 CALL F_FIXED
 LD IX,F_BIG1
 LD HL,F_OPR
 CALL F_FIXED
 LD A,(F_OPL+4)
 LD B,A
 LD A,(F_OPR+4)
 XOR B
 LD A,B                         ; the sign: the left's
 JP P,F_FOLD_SUM                ; (same signs)
 LD IX,F_BIG0                   ; different: the larger less the smaller
 LD IY,F_BIG1
 CALL F_BIGCMP
 JR NC,F_FOLD_LSUB
 LD IX,F_BIG1
 LD IY,F_BIG0
 CALL F_BIGSUB
 LD IX,F_BIG1
 LD A,(F_OPR+4)
 JR F_FOLD_NORMADD
F_FOLD_LSUB:
 CALL F_BIGSUB
 LD IX,F_BIG0
 LD A,(F_OPL+4)
 JR F_FOLD_NORMADD
F_FOLD_SUM:
 LD IX,F_BIG0
 LD IY,F_BIG1
 CALL F_BIGADD
 LD IX,F_BIG0
 LD A,(F_OPL+4)
F_FOLD_NORMADD:
 LD (F_SIGN),A
 LD HL,-17                      ; biased exponent = top bit - 17
 JP F_FOLD_NORM
F_FOLD_MUL:                     ; M1 * M2 (34 bits): e = top + e1 + e2 - 95
 LD IX,F_BIG2
 CALL F_BIGCLEAR
 LD A,(F_OPL+3)
 OR A
 JP Z,F_FOLD_ZERO
 LD A,(F_OPR+3)
 OR A
 JP Z,F_FOLD_ZERO
 LD IX,F_BIG0
 LD HL,F_OPL
 CALL F_BIGSET
 LD B,17
 LD HL,(F_OPR)                  ; M2's bits from the top
 LD A,(F_OPR+2)
 LD C,A
 LD A,24-17                     ; to the top of CHL
 CALL F_CHLSHL
F_FOLD_MULBIT:
 PUSH BC
 PUSH HL
 LD IX,F_BIG2
 CALL F_BIGSHL1
 POP HL
 POP BC
 SLA L
 RL H
 RL C
 JR NC,F_FOLD_MULNEXT
 PUSH BC
 PUSH HL
 LD IX,F_BIG2
 LD IY,F_BIG0
 CALL F_BIGADD
 POP HL
 POP BC
F_FOLD_MULNEXT:
 DJNZ F_FOLD_MULBIT
 LD HL,-95
 JP F_FOLD_SIGNS
F_FOLD_DIV:                     ; M1 * 2^34 / M2, exact: e = top + e1 - e2 + 29
 LD A,(F_OPR+3)
 OR A
 SCF
 RET Z                          ; / 0
 LD IX,F_BIG2
 CALL F_BIGCLEAR
 LD A,(F_OPL+3)
 OR A
 JP Z,F_FOLD_ZERO
 LD IX,F_BIG0                   ; N = M1 << 34
 LD HL,F_OPL
 CALL F_BIGSET
 LD B,34
 CALL F_BIGSHLB
 LD IX,F_BIG1                   ; D = M2
 LD HL,F_OPR
 CALL F_BIGSET
 LD IX,F_BIG3                   ; R = 0
 CALL F_BIGCLEAR
 LD HL,17+34-1                  ; N's bits from the top
F_FOLD_DIVBIT:
 PUSH HL
 LD IX,F_BIG3
 CALL F_BIGSHL1
 LD IX,F_BIG2
 CALL F_BIGSHL1
 POP HL
 PUSH HL
 LD IX,F_BIG0
 CALL F_BIGBIT
 JR NC,F_FOLD_DIV0
 LD HL,F_BIG3
 INC (HL)                       ; (bit 0 was cleared by the shift)
F_FOLD_DIV0:
 LD IX,F_BIG3
 LD IY,F_BIG1
 CALL F_BIGCMP
 JR C,F_FOLD_DIVLESS
 CALL F_BIGSUB
 LD HL,F_BIG2
 INC (HL)
F_FOLD_DIVLESS:
 POP HL
 LD A,H
 OR L
 DEC HL
 JR NZ,F_FOLD_DIVBIT
 LD IX,F_BIG3                   ; a remainder: not exact
 CALL F_BIGZERO
 SCF
 RET NZ
 LD A,(F_OPL+3)
 LD HL,(F_OPR+3)
 SUB L                          ; e1 - e2 + 29 - 63 + 63
 LD L,A
 SBC A,A
 LD H,A
 LD DE,29
 ADD HL,DE
 JR F_FOLD_SIGNS2
F_FOLD_SIGNS:                   ; HL = -95: + e1 + e2
 LD A,(F_OPL+3)
 LD E,A
 LD D,0
 ADD HL,DE
 LD A,(F_OPR+3)
 LD E,A
 ADD HL,DE
F_FOLD_SIGNS2:
 LD A,(F_OPL+4)
 LD B,A
 LD A,(F_OPR+4)
 XOR B
 LD (F_SIGN),A
 LD IX,F_BIG2
; IX = the exact result scaled, HL = its top bit's biased exponent less
; the top bit's number: a FLOAT constant if it has 17 bits and fits.
F_FOLD_NORM:
 PUSH HL
 CALL F_BIGZERO
 POP HL
 JR Z,F_FOLD_ZERO
 PUSH HL
 CALL F_TOPBIT                  ; HL = t
 POP DE
 PUSH HL
 ADD HL,DE                      ; the biased exponent: 1 to 126
 LD A,H
 OR A
 JR NZ,F_FOLD_NOTPOP
 LD A,L
 OR A
 JR Z,F_FOLD_NOTPOP
 CP 127
 JR NC,F_FOLD_NOTPOP
 POP HL
 PUSH AF
 LD DE,-16                      ; bits below t-16 must be 0 (t > 32:
 ADD HL,DE                      ; never fewer bits than that here)
 PUSH HL
F_FOLD_LOW:
 LD A,H
 OR L
 JR Z,F_FOLD_LOWOK
 DEC HL
 PUSH HL
 CALL F_BIGBIT
 POP HL
 JR NC,F_FOLD_LOW
 POP HL                         ; a bit too low: not exact
 POP AF
 SCF
 RET
F_FOLD_LOWOK:
 POP HL
 LD DE,16
 ADD HL,DE                      ; t again
 CALL F_MANT18                  ; CDE = bits t .. t-17 (t-17 is 0)
 SRL C
 RR D
 RR E                           ; DE = m
 JR F_FOLD_SET
F_FOLD_SET:
 POP AF                         ; the biased exponent
 LD B,A
 LD A,(F_SIGN)
 AND 080H
 OR B
F_FOLD_DONE:
 LD (CV_VAL),DE
 LD (CV_VALA),A
 LD A,1
 LD (CV_CONST),A
 LD (CV_TYPE),A
 OR A
 RET
F_FOLD_NOTPOP:
 POP HL
 SCF
 RET
F_FOLD_ZERO:
 XOR A
 LD D,A
 LD E,A
 JR F_FOLD_DONE

; A, HL = an f24 -> IX+0..2 = M (65536 + HL; 0 for 0), IX+3 = e (0 for
; 0), IX+4 = the sign (bit 7).
F_SPLIT:
 LD (IX+4),A
 AND 07FH
 LD (IX+3),A
 LD (IX+0),L
 LD (IX+1),H
 LD (IX+2),1
 RET NZ
 LD (IX+0),A
 LD (IX+1),A
 LD (IX+2),A
 RET

; HL = an operand (F_SPLIT): IX = its value * 2^80 = M << (e + 1).
F_FIXED:
 PUSH HL
 CALL F_BIGSET
 POP HL
 INC HL
 INC HL
 INC HL
 LD B,(HL)
 INC B
; IX <<= B (B > 0).
F_BIGSHLB:
 PUSH BC
 CALL F_BIGSHL1
 POP BC
 DJNZ F_BIGSHLB
 RET

; HL = 3 bytes: IX = them (the rest 0).
F_BIGSET:
 CALL F_BIGCLEAR
 LD A,(HL)
 LD (IX+0),A
 INC HL
 LD A,(HL)
 LD (IX+1),A
 INC HL
 LD A,(HL)
 LD (IX+2),A
 RET

; CHL <<= A.
F_CHLSHL:
 ADD HL,HL
 RL C
 DEC A
 JR NZ,F_CHLSHL
 RET

; IX <<= 1.
F_BIGSHL1:
 PUSH IX
 POP HL
 LD B,F_BIGLEN
 OR A
F_BIGSHL1_NEXT:
 RL (HL)
 INC HL
 DJNZ F_BIGSHL1_NEXT
 RET

; IX += IY.
F_BIGADD:
 PUSH IX
 POP HL
 PUSH IY
 POP DE
 LD B,F_BIGLEN
 OR A
F_BIGADD_NEXT:
 LD A,(DE)
 ADC A,(HL)
 LD (HL),A
 INC HL
 INC DE
 DJNZ F_BIGADD_NEXT
 RET

; IX -= IY.
F_BIGSUB:
 PUSH IX
 POP HL
 PUSH IY
 POP DE
 LD B,F_BIGLEN
 OR A
F_BIGSUB_NEXT:
 LD A,(HL)
 EX DE,HL
 SBC A,(HL)
 EX DE,HL
 LD (HL),A
 INC HL
 INC DE
 DJNZ F_BIGSUB_NEXT
 RET

; CF when IX < IY. Keeps IX, IY.
F_BIGCMP:
 PUSH IX
 POP HL
 PUSH IY
 POP DE
 LD BC,F_BIGLEN-1
 ADD HL,BC
 EX DE,HL
 ADD HL,BC
 EX DE,HL                       ; HL, DE at the top bytes
 LD B,F_BIGLEN
F_BIGCMP_NEXT:
 LD A,(DE)
 CP (HL)
 JR NZ,F_BIGCMP_DIFF
 DEC HL
 DEC DE
 DJNZ F_BIGCMP_NEXT
 OR A                           ; equal
 RET
F_BIGCMP_DIFF:                  ; CF: IY's byte < IX's, so IX > IY
 CCF
 RET

; Error A. In an #IF line (read only by the prescan, whose errors are
; silent) it is reported at once, and the value becomes the integer 0.
F_ERROR:
 LD B,A
 LD A,(CV_PPLINE)
 OR A
 LD A,B
 JP Z,C_ERROR
 CALL C_REPORT
 LD HL,0
 LD (CV_VAL),HL
 XOR A
 LD (CV_TYPE),A
 INC A
 LD (CV_CONST),A
 RET

; A, HL = an f24: LD HL,nn / LD A,n.
F_EMITAHL:
 PUSH AF
 LD A,021H
 CALL C_EMITAW
 LD A,03EH
F_EMITAHL_A:
 CALL C_EMIT
 POP AF
 JP C_EMIT
; A, HL = an f24: LD DE,nn / LD C,n.
F_EMITCDE:
 PUSH AF
 LD A,011H
 CALL C_EMITAW
 LD A,00EH
 JR F_EMITAHL_A

; HL = a signed integer -> A, HL = its f24 (exact; as i16tof24 does it).
F_ITOF:
 BIT 7,H
 JR Z,F_UTOF
 XOR A
 SUB L
 LD L,A
 SBC A,A
 SUB H
 LD H,A
 LD B,0BFH+16
 JR F_UTOF_GO
; HL = an unsigned integer -> A, HL = its f24 (as u16tof24).
F_UTOF:
 LD B,03FH+16
F_UTOF_GO:
 LD A,H
 OR L
 RET Z
F_UTOF_SHIFT:
 DEC B
 ADD HL,HL
 JR NC,F_UTOF_SHIFT
 LD A,B
 RET

; HL = a runtime name: CALL it (CD_NAME, the current token, is kept).
F_CALLRT:
 PUSH BC
 LD A,0CDH
 CALL C_EMIT
 PUSH HL
 LD HL,CD_NAME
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
 POP BC
 RET
F_RT_ADD:  DB 6,"F24ADD"
F_RT_SUB:  DB 6,"F24SUB"
F_RT_MUL:  DB 6,"F24MUL"
F_RT_DIV:  DB 6,"F24DIV"
F_RT_CMP:  DB 6,"F24CMP"
F_RT_ITOF: DB 8,"I16TOF24"
F_RT_FTOI: DB 4,"FTOI"

; ---------------------------------------------------------------------------
; Big integers at IX (F_BIGLEN bytes, low byte first).

; Clear it. Keeps BC, HL.
F_BIGCLEAR:
 PUSH BC
 PUSH IX
 LD B,F_BIGLEN
F_BIGCLEAR_NEXT:
 LD (IX+0),0
 INC IX
 DJNZ F_BIGCLEAR_NEXT
 POP IX
 POP BC
 RET

; Z when it is 0. Keeps BC.
F_BIGZERO:
 PUSH BC
 PUSH IX
 POP HL
 LD B,F_BIGLEN
 XOR A
F_BIGZERO_NEXT:
 OR (HL)
 INC HL
 DJNZ F_BIGZERO_NEXT
 POP BC
 OR A
 RET

; big = big * 10 + A.
F_MUL10ADD:
 PUSH IX
 LD C,A
 LD B,F_BIGLEN
F_MUL10ADD_NEXT:
 LD L,(IX+0)
 LD H,0
 ADD HL,HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE
 LD E,C
 LD D,0
 ADD HL,DE
 LD (IX+0),L
 LD C,H
 INC IX
 DJNZ F_MUL10ADD_NEXT
 POP IX
 RET

; big = big * 2^80: the bytes move up 10.
F_SHL80:
 PUSH BC
 PUSH IX
 POP HL
 LD DE,F_BIGLEN-1
 ADD HL,DE
 LD D,H
 LD E,L                         ; DE = the top byte
 LD BC,-10
 ADD HL,BC                      ; HL = 10 below it
 LD BC,F_BIGLEN-10
 LDDR
 LD B,10
F_SHL80_ZERO:
 XOR A
 LD (DE),A
 DEC DE
 DJNZ F_SHL80_ZERO
 POP BC
 RET

; big = floor(big / 10), from the top byte down, a bit at a time (the
; remainder stays below 10).
F_DIV10:
 PUSH IX
 POP HL
 LD DE,F_BIGLEN-1
 ADD HL,DE                      ; the top byte
 LD B,F_BIGLEN
 LD C,0                         ; remainder
F_DIV10_BYTE:
 LD E,(HL)                      ; its bits out at the top, the quotient's in
 LD D,8
F_DIV10_BIT:
 SLA E
 RL C
 LD A,C
 SUB 10
 JR C,F_DIV10_NO
 LD C,A
 INC E
F_DIV10_NO:
 DEC D
 JR NZ,F_DIV10_BIT
 LD (HL),E
 DEC HL
 DJNZ F_DIV10_BYTE
 RET

; HL = the number of its highest 1 bit (the big is not 0).
F_TOPBIT:
 PUSH IX
 POP HL
 LD DE,F_BIGLEN-1
 ADD HL,DE
 LD B,F_BIGLEN
F_TOPBIT_BYTE:
 LD A,(HL)
 OR A
 JR NZ,F_TOPBIT_FOUND
 DEC HL
 DJNZ F_TOPBIT_BYTE
F_TOPBIT_FOUND:                 ; B = byte number + 1
 LD C,7
F_TOPBIT_BIT:
 RLA
 JR C,F_TOPBIT_DONE
 DEC C
 JR F_TOPBIT_BIT
F_TOPBIT_DONE:
 LD L,B
 DEC L
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD B,0
 ADD HL,BC
 RET

; HL = t (its highest 1 bit, t >= 17) -> CDE = bits t .. t-17. Keeps HL.
F_MANT18:
 PUSH HL
 LD B,18
 LD C,0
 LD DE,0
F_MANT18_NEXT:
 PUSH BC
 PUSH DE
 PUSH HL
 CALL F_BIGBIT                  ; CF = bit HL
 POP HL
 POP DE
 POP BC
 RL E
 RL D
 RL C
 DEC HL
 DJNZ F_MANT18_NEXT
 POP HL
 RET

; CF = bit HL of the big at IX.
F_BIGBIT:
 LD A,L
 AND 7
 LD B,A
 SRL H
 RR L
 SRL H
 RR L
 SRL H
 RR L
 PUSH IX
 POP DE
 ADD HL,DE
 LD A,(HL)
 INC B
F_BIGBIT_SHIFT:
 RRA
 DJNZ F_BIGBIT_SHIFT
 RET

; ---------------------------------------------------------------------------
; Variables (on this page: only used while it is mapped).
F_SIGNIF:  DB 0                 ; significant digits read
F_POINT:   DB 0                 ; past the point
F_BIG0:    DS F_BIGLEN
F_BIG1:    DS F_BIGLEN
F_BIG2:    DS F_BIGLEN
F_BIG3:    DS F_BIGLEN
F_OPL:     DS 5                 ; folding: the operands (F_SPLIT)
F_OPR:     DS 5
F_SIGN:    DB 0
