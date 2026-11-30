; Compiler - reading the text and splitting it into tokens.
;
; The text is CV_TEXTLEN bytes from PG_TEXT on, 8K a page. Lines end in
; CR, LF or CR LF and are copied into CD_LINE one at a time. C_NEXT leaves
; the next token in CV_TOK (T_* or the character itself), with its value in
; CV_TOKVAL (numbers), CD_NAME (names: length byte, upper case, NUL) or
; CD_STR (strings: length byte, bytes).

; Start reading the text from the beginning.
C_REWIND:
 LD HL,0
 LD (A_SCOPE),HL
 LD (CV_TEXTPOS),HL
 LD (CV_LINENO),HL
 LD (CV_NIF),HL
 XOR A
 LD (CV_SRC),A
 LD (CV_NINC),A
 CALL C_SELECTSRC
 XOR A
 LD (CV_EOF),A
 LD (CV_COMMENT),A
 LD (CD_LINE),A
 LD HL,CD_LINE
 LD (CV_LINEPTR),HL
 JP C_NEXT

; Save / restore the reader (prescan CONST positions, C_PEEKTOK). HL =
; RB_SIZE-byte block.
C_SAVEREADER:
 EX DE,HL
 LD HL,CV_TOK
 LD BC,9                        ; token, value, line pointer, line number, next line
 LDIR
 LD HL,(CV_LINEPOS)
 EX DE,HL
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,(CV_COMMENT)
 LD (HL),A
 INC HL
 EX DE,HL
 LD HL,CV_SRC                   ; source and directive counts
 LD BC,4
 LDIR
 RET
C_LOADREADER:
 LD DE,CV_TOK
 LD BC,9
 LDIR
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD A,(HL)
 LD (CV_COMMENT),A
 INC HL
 PUSH DE
 LD DE,CV_SRC
 LD BC,4
 LDIR
 CALL C_SELECTSRC
 POP DE
 XOR A
 LD (CV_EOF),A
 ; re-read the line the saved pointer refers to
 PUSH DE
 LD HL,(CV_TEXTPOS)
 PUSH HL
 LD (CV_TEXTPOS),DE
 LD HL,(CV_LINENO)
 DEC HL
 LD (CV_LINENO),HL
 LD HL,(CV_LINEPTR)
 PUSH HL
 CALL C_READLINE
 POP HL
 LD (CV_LINEPTR),HL
 POP HL
 LD (CV_TEXTPOS),HL
 POP DE
 RET

; Copy the next line of the text into CD_LINE. CF at the end of the text.
C_READLINE:
 LD HL,(CV_TEXTPOS)
 LD (CV_LINEPOS),HL
 LD DE,(CV_TEXTLEN)
 OR A
 SBC HL,DE
 JR C,C_READLINE_MORE
 CALL C_POPSRC                  ; an included file ends: back to its includer
 JR NC,C_READLINE
 LD A,1
 LD (CV_EOF),A
 XOR A
 LD (CD_LINE),A
 LD HL,CD_LINE
 LD (CV_LINEPTR),HL
 SCF
 RET
C_READLINE_MORE:
 LD HL,(CV_LINENO)
 INC HL
 LD (CV_LINENO),HL
 LD HL,(CV_TEXTPOS)
 LD BC,(CV_TEXTLEN)
 LD DE,CD_LINE
 XOR A
 LD (CV_TMP),A                  ; characters stored
 LD (CV_TMP+1),A                ; 1 = too long
C_READLINE_NEXT:
 PUSH HL
 OR A
 SBC HL,BC
 POP HL
 JR NC,C_READLINE_END           ; end of the text
 CALL C_TEXTCHAR
 INC HL
 CP 13
 JR Z,C_READLINE_CR
 CP 10
 JR Z,C_READLINE_END
 PUSH AF
 LD A,(CV_TMP)
 CP 255
 JR Z,C_READLINE_LONG
 INC A
 LD (CV_TMP),A
 POP AF
 LD (DE),A
 INC DE
 JR C_READLINE_NEXT
C_READLINE_LONG:
 LD A,1
 LD (CV_TMP+1),A
 POP AF
 JR C_READLINE_NEXT
C_READLINE_CR:
 PUSH HL                        ; CR LF counts as one line end
 OR A
 SBC HL,BC
 POP HL
 JR NC,C_READLINE_END
 CALL C_TEXTCHAR
 CP 10
 JR NZ,C_READLINE_END
 INC HL
C_READLINE_END:
 LD (CV_TEXTPOS),HL
 XOR A
 LD (DE),A
 LD HL,CD_LINE
 LD (CV_LINEPTR),HL
 LD A,(CV_TMP+1)
 OR A
 RET Z
 LD A,E_LINELONG
 CALL C_ERROR
 OR A
 RET

 INCLUDE "host/chost_text.inc"

; ---------------------------------------------------------------------------
; Next token.
; ---------------------------------------------------------------------------
C_NEXT:
 LD HL,(CV_LINEPTR)
C_NEXT_SKIP:
 LD A,(CV_COMMENT)
 OR A
 JR NZ,C_NEXT_COMMENT
C_NEXT_WS:
 LD A,(HL)
 OR A
 JR Z,C_NEXT_LINE
 CP ' '+1
 JR NC,C_NEXT_TOKEN
 INC HL
 JR C_NEXT_WS
C_NEXT_LINE:
 LD A,(CV_PPLINE)               ; an #IF expression ends with its line
 OR A
 JR NZ,C_NEXT_EOF
 LD A,(CV_EOF)
 OR A
 JR NZ,C_NEXT_EOF
 CALL C_READLINE
 JR C,C_NEXT_EOF
 LD HL,CD_LINE
 JR C_NEXT_SKIP
C_NEXT_EOF:
 LD (CV_LINEPTR),HL
 XOR A
 LD (CV_TOK),A
 RET
; inside /* */ (1) or (* *) (2)
C_NEXT_COMMENT:
 LD A,(HL)
 OR A
 JR Z,C_NEXT_LINE
 INC HL
 CP '*'
 JR NZ,C_NEXT_COMMENT
 LD A,(CV_COMMENT)
 CP 1
 LD A,'/'
 JR Z,C_NEXT_COMMENT_END
 LD A,')'
C_NEXT_COMMENT_END:
 CP (HL)
 JR NZ,C_NEXT_COMMENT
 INC HL
 XOR A
 LD (CV_COMMENT),A
 JR C_NEXT_WS
C_NEXT_TOKEN:
 INC HL
 LD (CV_LINEPTR),HL             ; points after the first character
 LD C,A
 LD B,(HL)                      ; B = next character
 CP '/'
 JR NZ,C_NEXT_NOTSLASH
 LD A,B
 CP '/'
 JR Z,C_NEXT_TOEOL
 CP '*'
 JR NZ,C_NEXT_OPS               ; '/' or '/='
 LD A,1
C_NEXT_OPENCOMMENT:
 LD (CV_COMMENT),A
 INC HL
 JR C_NEXT_SKIP
C_NEXT_TOEOL:
 LD A,(HL)
 OR A
 JR Z,C_NEXT_LINE
 INC HL
 JR C_NEXT_TOEOL
C_NEXT_NOTSLASH:
 CP '('
 JR NZ,C_NEXT_NOTPAREN
 LD A,B
 CP '*'
 JR NZ,C_NEXT_SINGLE
 LD A,2
 JR C_NEXT_OPENCOMMENT
C_NEXT_NOTPAREN:
 CP '#'
 JP Z,C_DIRECTIVE
 CP '^'
 JP Z,C_NEXT_NAME
 CP '@'                         ; '@' and '^' are name characters (slangc)
 JP Z,C_NEXT_NAME
 CP '.'
 JP Z,C_NEXT_DOT
 LD A,C
 CALL C_ISALPHA
 JP C,C_NEXT_NAME
 CALL C_ISDIGIT
 JP C,C_NEXT_NUMBER
 CP '$'
 JR NZ,C_NEXT_NOTHEX
 LD A,B
 CALL C_HEXDIGIT
 JP NC,C_NEXT_HEX
 LD A,C
 JR C_NEXT_SINGLE
C_NEXT_NOTHEX:
 CP '"'
 JP Z,C_NEXT_STRING
 CP 27H
 JP Z,C_NEXT_CHAR
 ; two-character operators
C_NEXT_OPS:
 LD HL,C_OPS2
C_NEXT_OP2:
 LD A,(HL)
 OR A
 JR Z,C_NEXT_SINGLE
 CP C
 JR NZ,C_NEXT_OP2_SKIP
 INC HL
 LD A,(HL)
 CP B
 JR NZ,C_NEXT_OP2_SKIP1
 INC HL
 LD A,(HL)
 LD (CV_TOK),A
 LD HL,(CV_LINEPTR)
 INC HL
 LD (CV_LINEPTR),HL
 RET
C_NEXT_OP2_SKIP:
 INC HL
C_NEXT_OP2_SKIP1:
 INC HL
 INC HL
 JR C_NEXT_OP2
C_NEXT_SINGLE:
 LD A,C
 CP '['
 JR NZ,C_NEXT_SINGLE_SET
 LD HL,(CV_LINEPTR)             ; '[' right after a name: array index
 DEC HL
 LD DE,CD_LINE
 OR A
 SBC HL,DE
 JR Z,C_NEXT_SINGLE_A
 ADD HL,DE
 DEC HL
 LD A,(HL)
 CP ']'                         ; A[i][j]: the second index (as slangc)
 JR Z,C_NEXT_SINGLE_IDX
 CP '@'                         ; (a name's last character)
 JR Z,C_NEXT_SINGLE_IDX
 CP '^'
 JR Z,C_NEXT_SINGLE_IDX
 CALL C_ISALNUM
 LD A,'['
 JR NC,C_NEXT_SINGLE_SET
C_NEXT_SINGLE_IDX:
 LD A,T_ABRACK
 JR C_NEXT_SINGLE_SET
C_NEXT_SINGLE_A:
 LD A,'['
C_NEXT_SINGLE_SET:
 CP '!'                         ; '!' is BYTE, as in slangc: VAR !A;
 JR NZ,C_NEXT_SINGLE_TOK        ; !,x in a CODE list; !(v) in PRINT
 LD A,T_BYTE
C_NEXT_SINGLE_TOK:
 LD (CV_TOK),A
 RET
C_OPS2:
 DB "==",T_EQEQ,"<>",T_NE,"!=",T_NE,"<=",T_LE,">=",T_GE,"<<",T_SHL,">>",T_SHR
 DB "&&",T_ANDAND,"||",T_OROR,"++",T_INC,"--",T_DEC,"+=",T_ADDEQ,"-=",T_SUBEQ
 DB "*=",T_MULEQ,"/=",T_DIVEQ,"%%",T_FLOAT,0

; '.': a signed operator (.*. ./. .MOD. .<<. .>>. .<=. .>=. .<. .>.), or
; just '.'. HL = after the '.'.
C_NEXT_DOT:
 LD DE,C_OPSDOT
C_NEXT_DOT_NEXT:
 LD A,(DE)
 OR A
 LD A,'.'
 JP Z,C_NEXT_SINGLE_SET
 LD A,(DE)
 LD B,A
 INC DE
 PUSH HL
C_NEXT_DOT_CMP:
 LD A,(HL)
 CALL C_UPPER
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,C_NEXT_DOT_DIFF
 INC HL
 INC DE
 DJNZ C_NEXT_DOT_CMP
 POP AF                         ; matched: HL after it
 LD (CV_LINEPTR),HL
 LD A,(DE)
 JP C_NEXT_SINGLE_SET
C_NEXT_DOT_DIFF:
 INC DE
 DJNZ C_NEXT_DOT_DIFF
 INC DE                         ; past the token
 POP HL
 JR C_NEXT_DOT_NEXT
C_OPSDOT:                       ; length, text after the first '.', token
 DB 2,"*.",T_SMUL,2,"/.",T_SDIV,4,"MOD.",T_SMOD,3,"<<.",T_SSHL,3,">>.",T_SSHR
 DB 3,"<=.",T_SLE,3,">=.",T_SGE,2,"<.",T_SLT,2,">.",T_SGT,0

; Name: letters, digits and '_', upper-cased into CD_NAME.
C_NEXT_NAME:
 LD HL,(CV_LINEPTR)
 DEC HL
 LD DE,CD_NAME+1
 LD B,0
 LD A,(HL)                      ; the first character ('^' too)
 JR C_NEXT_NAME_TAKE
C_NEXT_NAME_NEXT:
 LD A,(HL)
 CP '@'
 JR Z,C_NEXT_NAME_TAKE
 CP '^'
 JR Z,C_NEXT_NAME_TAKE
 CALL C_ISALNUM
 JR NC,C_NEXT_NAME_END
C_NEXT_NAME_TAKE:
 INC HL
 CALL C_UPPER
 INC B
 LD C,A
 LD A,B
 CP L_NAME+1
 JR NC,C_NEXT_NAME_NEXT         ; too long: keep scanning, report below
 LD A,C
 LD (DE),A
 INC DE
 JR C_NEXT_NAME_NEXT
C_NEXT_NAME_END:
 LD (CV_LINEPTR),HL
 XOR A
 LD (DE),A
 LD A,B
 CP L_NAME+1
 JR C,C_NEXT_NAME_OK
 LD A,L_NAME
 LD (CD_NAME),A
 LD A,E_NAMELONG
 CALL C_ERROR
 JR C_NEXT_NAME_KW
C_NEXT_NAME_OK:
 LD (CD_NAME),A
C_NEXT_NAME_KW:
 ; keywords
 LD HL,C_KEYWORDS
C_NEXT_KW:
 LD A,(HL)
 OR A
 JR Z,C_NEXT_KW_NONE
 LD B,A
 LD A,(CD_NAME)
 CP B
 JR NZ,C_NEXT_KW_SKIP
 PUSH HL
 INC HL
 LD DE,CD_NAME+1
C_NEXT_KW_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,C_NEXT_KW_DIFF
 INC HL
 INC DE
 DJNZ C_NEXT_KW_CMP
 POP DE
 LD A,(HL)
 LD (CV_TOK),A
 RET
C_NEXT_KW_DIFF:
 POP HL
 LD A,(HL)
 LD B,A
C_NEXT_KW_SKIP:
 LD A,B
 INC A
 INC A                          ; length byte + name + code
 ADD A,L
 LD L,A
 JR NC,C_NEXT_KW
 INC H
 JR C_NEXT_KW
C_NEXT_KW_NONE:
 LD A,T_ID
 LD (CV_TOK),A
 RET
C_KEYWORDS:
 DB 3,"VAR",T_VAR
 DB 5,"CONST",T_CONST
 DB 5,"BEGIN",T_BEGIN
 DB 3,"END",T_END
 DB 2,"IF",T_IF
 DB 4,"THEN",T_THEN
 DB 4,"ELSE",T_ELSE
 DB 6,"ELSEIF",T_ELSEIF
 DB 4,"ELIF",T_ELSEIF
 DB 2,"EF",T_EF
 DB 5,"ENDIF",T_ENDIF
 DB 3,"FOR",T_FOR
 DB 2,"TO",T_TO
 DB 6,"DOWNTO",T_DOWNTO
 DB 2,"DO",T_DO
 DB 4,"NEXT",T_NEXT
 DB 5,"WHILE",T_WHILE
 DB 4,"WEND",T_WEND
 DB 6,"RETURN",T_RETURN
 DB 5,"PRINT",T_PRINT
 DB 3,"ORG",T_ORG
 DB 4,"WORK",T_WORK
 DB 4,"BYTE",T_BYTE
 DB 4,"WORD",T_WORD
 DB 3,"AND",T_AND
 DB 2,"OR",T_OR
 DB 3,"XOR",T_XOR
 DB 3,"NOT",T_NOT
 DB 3,"MOD",T_MOD
 DB 3,"CPL",T_CPL
 DB 4,"HIGH",T_HIGH
 DB 3,"LOW",T_LOW
 DB 4,"GOTO",T_GOTO
 DB 6,"REPEAT",T_REPEAT
 DB 5,"UNTIL",T_UNTIL
 DB 4,"CASE",T_CASE
 DB 6,"OTHERS",T_OTHERS
 DB 2,"OF",T_OF
 DB 4,"LOOP",T_LOOP
 DB 4,"EXIT",T_EXIT
 DB 8,"CONTINUE",T_CONTINUE
 DB 5,"ARRAY",T_ARRAY
 DB 7,"MACHINE",T_MACHINE
 DB 6,"OFFSET",T_OFFSET
 DB 4,"CODE",T_CODE
 DB 5,"FLOAT",T_FLOAT
 DB 0

; Numbers: decimal, nnnnH, nnnnB, $nnnn.
C_NEXT_HEX:
 LD HL,(CV_LINEPTR)             ; after '$'
 LD DE,0
C_NEXT_HEX_NEXT:
 LD A,(HL)
 CALL C_HEXDIGIT
 JR C,C_NEXT_NUMDONE
 INC HL
 EX DE,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 OR L
 LD L,A
 EX DE,HL
 JR C_NEXT_HEX_NEXT
C_NEXT_NUMDONE:
 LD (CV_LINEPTR),HL
 LD (CV_TOKVAL),DE
 LD A,T_NUM
 LD (CV_TOK),A
 RET
C_NEXT_NUMBER:
 LD HL,(CV_LINEPTR)
 DEC HL
 ; 0x10 / 0X10 (slangc's lexer takes them too)
 LD A,(HL)
 CP '0'
 JR NZ,C_NEXT_NUM_PLAIN
 INC HL
 LD A,(HL)
 DEC HL
 CALL C_UPPER
 CP 'X'
 JR NZ,C_NEXT_NUM_PLAIN
 INC HL
 INC HL
 LD A,(HL)
 DEC HL
 DEC HL
 CALL C_HEXDIGIT
 JR C,C_NEXT_NUM_PLAIN
 INC HL
 INC HL
 LD DE,0
 JP C_NEXT_HEX_NEXT
C_NEXT_NUM_PLAIN:
 PUSH HL                        ; start
C_NEXT_NUM_SCAN:
 LD A,(HL)
 CALL C_ISALNUM
 JR NC,C_NEXT_NUM_SCANNED
 INC HL
 JR C_NEXT_NUM_SCAN
C_NEXT_NUM_SCANNED:
 LD (CV_LINEPTR),HL             ; end
 LD A,(HL)                      ; digits '.' digits: a FLOAT constant
 CP '.'
 JR NZ,C_NEXT_NUM_INT
 INC HL
 LD A,(HL)
 DEC HL
 SUB '0'
 CP 10
 JR NC,C_NEXT_NUM_INT
 POP DE
 PUSH DE
 PUSH HL
C_NEXT_NUM_ALLDIG:              ; (CD_LINE is one 256-byte page)
 LD A,(DE)
 SUB '0'
 CP 10
 JR NC,C_NEXT_NUM_NOTF
 INC DE
 LD A,E
 CP L
 JR NZ,C_NEXT_NUM_ALLDIG
 POP HL
 POP HL
 CALL C_FLOATOP
 DB FOP_PARSE
 LD (CV_LINEPTR),HL
 LD A,T_FNUM
 LD (CV_TOK),A
 RET NC
 LD A,E_NUMBER                  ; more digits than it takes
 JP C_ERROR
C_NEXT_NUM_NOTF:
 POP HL
C_NEXT_NUM_INT:
 DEC HL
 LD A,(HL)
 CALL C_UPPER
 LD B,16
 CP 'H'
 JR Z,C_NEXT_NUM_BASE
 LD B,2
 CP 'B'
 JR Z,C_NEXT_NUM_BASE
 LD B,10
 INC HL                         ; no suffix
C_NEXT_NUM_BASE:
 EX DE,HL                       ; DE = end of the digits
 POP HL                         ; HL = start
 LD C,B
 LD IX,0                        ; value
C_NEXT_NUM_DIGIT:
 PUSH HL
 OR A
 SBC HL,DE
 POP HL
 JR NC,C_NEXT_NUM_END
 LD A,(HL)
 INC HL
 CALL C_HEXDIGIT
 JR C,C_NEXT_NUM_BAD
 CP C
 JR NC,C_NEXT_NUM_BAD
 PUSH HL
 PUSH DE
 PUSH AF
 PUSH IX
 POP HL
 LD D,0
 LD E,C
 CALL C_MUL16                   ; HL = HL * DE
 POP AF
 LD E,A
 LD D,0
 ADD HL,DE
 PUSH HL
 POP IX
 POP DE
 POP HL
 JR C_NEXT_NUM_DIGIT
C_NEXT_NUM_END:
 PUSH IX
 POP DE
 LD HL,(CV_LINEPTR)
 JP C_NEXT_NUMDONE
C_NEXT_NUM_BAD:
 LD A,E_NUMBER
 CALL C_ERROR
 LD DE,0
 LD HL,(CV_LINEPTR)
 JP C_NEXT_NUMDONE

; Strings and characters with SLANG escapes.
C_NEXT_STRING:
 LD HL,(CV_LINEPTR)
 LD DE,CD_STR+1
 LD B,0
C_NEXT_STR_NEXT:
 LD A,(HL)
 OR A
 JR Z,C_NEXT_STR_BAD
 INC HL
 CP '"'
 JR Z,C_NEXT_STR_END
 CALL C_ESCAPE
 LD (DE),A
 INC DE
 INC B
 JR C_NEXT_STR_NEXT
C_NEXT_STR_END:
 LD (CV_LINEPTR),HL
 LD A,B
 LD (CD_STR),A
 LD A,T_STR
 LD (CV_TOK),A
 RET
C_NEXT_STR_BAD:
 LD (CV_LINEPTR),HL
 LD A,B
 LD (CD_STR),A
 LD A,T_STR
 LD (CV_TOK),A
 LD A,E_STRING
 JP C_ERROR
C_NEXT_CHAR:
 LD HL,(CV_LINEPTR)
 LD A,(HL)
 OR A
 JR Z,C_NEXT_STR_BAD
 INC HL
 CALL C_ESCAPE
 LD E,A
 LD D,0
 LD A,(HL)
 CP 27H
 JR NZ,C_NEXT_STR_BAD
 INC HL
 JP C_NEXT_NUMDONE

; A = character after the opening quote, HL after it: handle a backslash.
; As slangc's lexer (since slang #258): \n \N and \/ are CR, \0 is 0,
; \c \r \l \u \d (either case) are 0CH 1CH 1DH 1EH 1FH, \x takes up to
; two hex digits; any other character stands for itself.
C_ESCAPE:
 CP 5CH
 RET NZ
 LD A,(HL)
 OR A
 RET Z
 INC HL
 CP 'x'
 JR Z,C_ESCAPE_HEX
 CP 'X'
 JR Z,C_ESCAPE_HEX
 PUSH HL
 LD HL,C_ESCAPES
C_ESCAPE_NEXT:
 LD C,A
 LD A,(HL)
 OR A
 LD A,C
 JR Z,C_ESCAPE_DONE
 CP (HL)
 INC HL
 JR Z,C_ESCAPE_FOUND
 INC HL
 JR C_ESCAPE_NEXT
C_ESCAPE_FOUND:
 LD A,(HL)
C_ESCAPE_DONE:
 POP HL
 RET
C_ESCAPE_HEX:                   ; keeps BC and DE (the string scanner's)
 PUSH BC
 PUSH DE
 LD C,0
 LD B,2
C_ESCAPE_HEXNEXT:
 LD A,(HL)
 CALL C_HEXDIGIT
 JR C,C_ESCAPE_HEXEND
 INC HL
 LD E,A
 LD A,C
 ADD A,A
 ADD A,A
 ADD A,A
 ADD A,A
 OR E
 LD C,A
 DJNZ C_ESCAPE_HEXNEXT
C_ESCAPE_HEXEND:
 LD A,C
 POP DE
 POP BC
 RET
C_ESCAPES:
 DB "n",0DH,"N",0DH,"/",0DH,"0",0,"c",0CH,"C",0CH,"r",1CH,"R",1CH,"l",1DH,"L",1DH
 DB "u",1EH,"U",1EH,"d",1FH,"D",1FH,0

; Z when the token opens / closes a block.
C_ISOPEN:
 LD A,(CV_TOK)
 CP T_BEGIN
 RET Z
 CP '['
 RET Z
 CP '{'
 RET
C_ISCLOSE:
 LD A,(CV_TOK)
 CP T_END
 RET Z
 CP ']'
 RET Z
 CP '}'
 RET

; ---------------------------------------------------------------------------
; Character classes (A kept): CF when it belongs.
C_ISALPHA:
 CP '_'
 SCF
 RET Z
 CP 'A'
 CCF
 RET NC
 CP 'Z'+1
 RET C
 CP 'a'
 CCF
 RET NC
 CP 'z'+1
 RET
C_ISDIGIT:
 CP '0'
 CCF
 RET NC
 CP '9'+1
 RET
C_ISALNUM:
 CALL C_ISALPHA
 RET C
 JR C_ISDIGIT
; A = character -> A = value 0..15, CF when it is not a hex digit.
C_HEXDIGIT:
 CALL C_UPPER
 SUB '0'
 RET C
 CP 10
 CCF
 RET NC
 SUB 'A'-'0'
 RET C
 CP 6
 CCF
 RET C
 ADD A,10
 RET
C_UPPER:
 CP 'a'
 RET C
 CP 'z'+1
 RET NC
 SUB 20H
 RET

; HL = HL * DE (low 16 bits). Keeps BC.
C_MUL16:
 PUSH BC
 LD B,H
 LD C,L
 LD HL,0
 LD A,16
C_MUL16_NEXT:
 ADD HL,HL
 EX DE,HL
 ADD HL,HL
 EX DE,HL
 JR NC,C_MUL16_SKIP
 ADD HL,BC
C_MUL16_SKIP:
 DEC A
 JR NZ,C_MUL16_NEXT
 POP BC
 RET
