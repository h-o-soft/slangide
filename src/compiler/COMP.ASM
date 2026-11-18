; SLANG IDE for ZX Spectrum Next - compiler component
;
; Runs at 8000H-BFFFH with its data page PG_CDATA at MMU6 (C000H-DFFFH,
; stack at the top). MMU4 holds the resident part (PG_COMP0); MMU5 holds
; the front end (PG_COMP1) while the text is read and the back end
; (PG_COMP2) for the link and the map. MMU7 (E000H-FFFFH) is
; the window onto the text, the output pages U4..U7, the runtime library
; and the map page. The kernel is reached only through src/kapi.inc.
;
; One pass over the text after a light prescan (PRESCAN.ASM) that collects
; function headers, frame sizes and CONSTs. Code is written straight into
; U4..U7 at its run address; forward references are chained through their
; operands and filled in when the target is defined. LINK.ASM appends the
; runtime pieces from SLANGZXN.SLB (docs/slb-format.md), MAP.ASM writes the
; map, and the kernel runs the image (K_RUNIMAGE).

 INCLUDE "../layout.inc"
 INCLUDE "../kapi.inc"
 INCLUDE "CVARS.inc"

 ORG 08000H
 JP C_MAIN
 DB "SLC0"

; ---------------------------------------------------------------------------
C_MAIN:
 DI
 LD SP,CD_STACK_TOP
 LD HL,CV_F                     ; clear the variables and the hash table
 LD DE,CV_F+1
 LD BC,CD_SYM-CV_F-1
 LD (HL),0
 LDIR
 LD A,0FFH
 LD (CV_WINPAGE),A
 LD A,PG_COMP1                  ; as the kernel maps it
 LD (CV_OVL),A
 LD HL,08000H
 LD (CV_ORG),HL
 LD (CV_PC),HL
 LD HL,0D000H                   ; zxn defaults (runtime/env/zxn.env)
 LD (CV_WORK),HL
 LD HL,0100H
 LD (CV_IYSIZE),HL
 LD HL,0E000H
 LD (CV_STACKTOP),HL
 LD HL,CD_SYM
 LD (CV_SYMTOP),HL
 LD (CV_LOCALMARK),HL
 CALL K_IDEBLOCK                ; no result yet
 INC HL
 INC HL
 LD B,IDE_DATAPG-2              ; (IDE_DATAPG on: the editor's; IDE_MODPAGES: the link)
C_MAIN_CLEARIDE:
 LD (HL),0
 INC HL
 DJNZ C_MAIN_CLEARIDE
 CALL K_CLS
 LD HL,C_MSG_TITLE
 CALL K_PUTS
 LD DE,0                        ; text length
 LD BC,0
 CALL K_TEXTCOPY
 LD (CV_TEXTLEN),HL
 LD (CV_MAINLEN),HL
 CALL C_PPINIT
 CALL C_BUILTINS
 CALL C_SLBOPEN
 ; prescan, then the code pass
 LD A,1
 LD (CV_PASS),A
 CALL C_REWIND
 CALL C_PRESCAN_FIRST
 CALL C_CONSTS
 LD A,(CV_ERRORS)
 OR A
 JP NZ,C_FAILED
 LD A,2
 LD (CV_PASS),A
 CALL C_PROGRAM                 ; rewinds once its error recovery is set
 LD A,(CV_ERRORS)
 OR A
 JP NZ,C_FAILED
 LD E,PG_COMP3                  ; #ASM forward references, CONST x = label
 CALL C_OVERLAY
 CALL A_FIXUP
 LD A,(CV_ERRORS)
 OR A
 JP NZ,C_FAILED
 LD E,PG_COMP2                  ; the back end: link and map
 CALL C_OVERLAY
 CALL C_LINK
 LD A,(CV_ERRORS)
 OR A
 JP NZ,C_FAILED
 LD E,PG_COMP3                  ; #ASM: constants added to runtime names
 CALL C_OVERLAY
 CALL A_FIXADD
 LD E,PG_COMP2
 CALL C_OVERLAY
 CALL C_MAP
 CALL K_IDEBLOCK                ; the map and the line table match the text
 LD DE,IDE_LINESOK
 ADD HL,DE
 LD (HL),1
 LD A,IR_OK
 CALL C_RESULT
 CALL K_IDEBLOCK
 INC HL
 LD A,(HL)                      ; IDE_MODE
 CP IDE_RUN
 JR NZ,C_BACK                   ; compile only, or a NEX: straight back
 LD HL,C_MSG_OK
 CALL K_PUTS
 LD HL,(CV_ORG)
 LD DE,(CV_STACKLOW)            ; the guard: bottom of the checked stack
 CALL K_RUNIMAGE                ; returns only when the run is refused
 LD A,IR_REFUSED
 CALL C_RESULT
 LD HL,C_MSG_REFUSED            ; why: the step and the code of the autosave
 CALL K_PUTS
 CALL K_LASTRUN
 PUSH HL
 POP IX
 LD A,(IX+RI_STEP)
 CALL K_PUTC
 LD HL,C_MSG_CODE
 CALL K_PUTS
 LD L,(IX+RI_CODE)
 LD H,0
 CALL K_PUTDEC
 LD HL,C_MSG_FOLDER
 LD A,(IX+RI_STEP)
 CP 'P'
 JR NZ,C_STOP
 LD HL,C_MSG_WIDE
 JR C_STOP
C_FAILED:
 LD A,IR_ERRORS
 CALL C_RESULT
 LD HL,C_MSG_FAILED
C_STOP:
 CALL K_PUTS
 CALL K_GETKEY
C_BACK:                         ; back to the component that called us
 CALL K_IDEBLOCK
 LD A,(HL)                      ; IDE_HOME
 LD B,METHOD_BANK
 JP K_RUNCOMP

; A = IR_*: the result and the error count into the IDE block.
C_RESULT:
 PUSH AF
 CALL K_IDEBLOCK
 POP AF
 INC HL
 INC HL
 LD (HL),A                      ; IDE_RESULT
 INC HL
 LD A,(CV_ERRORS)
 LD (HL),A                      ; IDE_ERRORS
 RET

C_MSG_TITLE:   DB "SLANG compiler",13,0
C_MSG_OK:      DB "Compiled. Running.",13,0
C_MSG_FAILED:  DB 13,"Compile failed. Press a key.",13,0
C_MSG_REFUSED: DB 13,"The run was refused (step ",0
C_MSG_CODE:    DB ", code ",0
C_MSG_FOLDER:  DB ").",13,"Saving to C:/SLANGIDE failed. The folder C:/SLANGIDE is needed. Press a key.",13,0
C_MSG_WIDE:    DB ").",13,"Needs a 2MB Next, pages 56-185 free (CONST __RAM2MB). Press a key.",13,0

; ---------------------------------------------------------------------------
; Errors. A = message number. Prints "Line n: message", counts, and resumes
; at the innermost statement or declaration loop (CV_ERRSP/C_ERRPC) after
; skipping to the next ';'. During the prescan only the lexer reports, and
; nothing is printed: the code pass finds the same error again.
; ---------------------------------------------------------------------------
C_ERROR:
 LD B,A
 LD A,(CV_PEEKING)              ; reading ahead: the real read reports it
 OR A
 RET NZ
 LD A,(CV_PASS)
 CP 1
 RET Z
 LD A,(CV_INASM)                ; in #ASM: report, the assembler goes on
 OR A
 LD A,B
 JP NZ,C_REPORT
 CALL C_REPORT
 LD E,PG_COMP1                  ; (an error may come from PG_COMP4)
 CALL C_OVERLAY
 LD SP,(CV_ERRSP)
 CALL C_SKIPSTMT
 LD HL,(C_ERRPC)
 JP (HL)
C_ERRPC: DW 0

; Print the message and count it; stops the compile at L_ERRORS.
C_REPORT:
 PUSH BC
 PUSH AF
 LD A,(CV_ERRORS)               ; the first error: its line for the editor
 OR A
 JR NZ,C_REPORT_LINE
 CALL C_MAINLINE
 EX DE,HL
 CALL K_IDEBLOCK
 LD BC,IDE_ERRLINE
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
C_REPORT_LINE:
 CALL C_LINEHEAD
 POP AF
 CP 0C0H                        ; 0C0H on: FLOAT's, printed by PG_COMP4
 JR C,C_REPORT_NOTF
 CALL C_FLOATOP
 DB FOP_MSG
 JR C_REPORT_CR
C_REPORT_NOTF:
 LD HL,C_MESSAGES
 CP 80H                         ; 80H on: the assembler's (PG_COMP3 mapped)
 JR C,C_REPORT_MSG
 SUB 80H
 LD HL,A_MESSAGES
C_REPORT_MSG:
 CALL C_NTHSTR
 CALL K_PUTS
C_REPORT_CR:
 LD A,13
 CALL K_PUTC
 LD HL,CV_ERRORS
 INC (HL)
 LD A,(HL)
 CP L_ERRORS
 POP BC
 RET C
 LD HL,C_MSG_TOOMANY
 CALL K_PUTS
 JP C_FAILED

; "[NAME.SL ]Line n: " for the line being read.
C_LINEHEAD:
 CALL C_SRCNAME                 ; "NAME.SL " in an included file
 LD HL,C_MSG_LINE
 CALL K_PUTS
 LD HL,(CV_LINENO)
 CALL K_PUTDEC
 LD HL,C_MSG_COLON
 JP K_PUTS

; A = n, HL = list of NUL-terminated strings -> HL = the n-th.
C_NTHSTR:
 OR A
 RET Z
 LD B,A
C_NTHSTR_NEXT:
 LD A,(HL)
 INC HL
 OR A
 JR NZ,C_NTHSTR_NEXT
 DJNZ C_NTHSTR_NEXT
 RET

; Skip to just after the next ';' at this level (a block close or the end
; of the text also stops, without being consumed).
C_SKIPSTMT:
 LD A,(CV_TOK)
 OR A
 RET Z
 CP ';'
 JR Z,C_SKIPSTMT_SEMI
 CALL C_ISCLOSE
 RET Z
 CALL C_NEXT
 JR C_SKIPSTMT
C_SKIPSTMT_SEMI:
 JP C_NEXT

C_MSG_LINE:    DB "Line ",0
C_MSG_COLON:   DB ": ",0
C_MSG_TOOMANY: DB "Too many errors.",13,0

E_SYNTAX        EQU 0
E_LINELONG      EQU 1
E_NAMELONG      EQU 2
E_NUMBER        EQU 3
E_STRING        EQU 4
E_UNDEF         EQU 5
E_DUP           EQU 6
E_SYMFULL       EQU 7
E_EXPECT_SEMI   EQU 8
E_EXPECT_RPAR   EQU 9
E_EXPECT_NAME   EQU 10
E_NOTCONST      EQU 11
E_NOTVAR        EQU 12
E_LOCALS        EQU 13
E_PARAMS        EQU 14
E_NESTING       EQU 15
E_CODEFULL      EQU 16
E_ORG           EQU 17
E_NOMAIN        EQU 18
E_UNDEFFUNC     EQU 19
E_CONSTLOOP     EQU 20
E_ARGCOUNT      EQU 21
E_EXPECT_EQ     EQU 22
E_EXPECT_TO     EQU 23
E_EXPECT_OPEN   EQU 24
E_EXPECT_CLOSE  EQU 25
E_LATE          EQU 26
E_REGION        EQU 27
E_RTNEEDS       EQU 28
E_UNSUPPORTED   EQU 29
E_UNDEFLABEL    EQU 30
E_LIBRARY       EQU 31
E_EXPR          EQU 32
E_DEEP          EQU 33
E_INCLUDE       EQU 34
E_PPLIMIT       EQU 35
E_EXPECT_UNTIL  EQU 36
E_NOLOOP        EQU 37
E_OTHERS        EQU 38
E_INITSIZE      EQU 39
E_EXPECT_RBRACK EQU 40
E_TOOBIG        EQU 41
E_ADDRINIT      EQU 42
E_LABELEXPR     EQU 43
E_LABELLOCAL    EQU 44
E_PPPENDING     EQU 45
E_FLOAT         EQU 0C0H            ; 0C0H on: F_MESSAGES (PG_COMP4)
E_FPARAM        EQU 0C1H
E_FRETURN       EQU 0C2H
E_FCONST        EQU 0C3H
E_FPARAMS       EQU 0C4H
E_NOROM         EQU 0C5H
E_LOWRAM        EQU 0C6H
E_LOWROM        EQU 0C7H
E_MODPAGE       EQU 0C8H            ; #MODULE
E_MODHEAD       EQU 0C9H
E_MODNEST       EQU 0CAH
E_MODMANY       EQU 0CBH
E_MODRANGE      EQU 0CCH
E_MODUSED       EQU 0CDH
E_MODDATA       EQU 0CEH
E_MODWIN        EQU 0CFH
E_MODLOW0       EQU 0D0H
E_MODFREE       EQU 0D1H
E_MODVAR        EQU 0D2H
E_MODASM        EQU 0D3H
E_MODOPEN       EQU 0D4H
E_MODEND        EQU 0D5H
E_MODFIT        EQU 0D6H
E_MODNAMES      EQU 0D7H
E_MODREFS       EQU 0D8H
E_MODFUNCS      EQU 0D9H
E_MODLOWRAM     EQU 0DAH
E_MODLOWPG0     EQU 0DBH
E_MODLOWPG1     EQU 0DCH
E_MODLOWPG      EQU 0DDH
E_MODOVER       EQU 0DEH
E_MODSAME       EQU 0DFH
E_MODMAP        EQU 0E0H
E_MODCALLS      EQU 0E1H
E_MODMAIN       EQU 0E2H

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
 DB "ORG or WORK outside 8000H-FCFFH",0
 DB "MAIN() is not defined",0
 DB "Function used but not defined",0
 DB "CONST depends on itself or is undefined",0
 DB "Wrong number of arguments",0
 DB "'=' expected",0
 DB "TO or DOWNTO expected",0
 DB "BEGIN expected",0
 DB "END expected",0
 DB "ORG or WORK after code",0
 DB "Areas overlap or leave 8000H-FCFFH",0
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

; Stop before the parser's recursion (blocks, statements, parentheses)
; reaches the compiler's data below its stack.
C_DEPTH:
 LD HL,0
 ADD HL,SP
 LD DE,CD_STACK_LOW+STACK_MARGIN
 OR A
 SBC HL,DE
 RET NC
 LD A,E_DEEP
 CALL C_REPORT
 JP C_FAILED

; ---------------------------------------------------------------------------
; MMU7 window. E = logical page. Keeps BC, DE, HL.
; ---------------------------------------------------------------------------
C_WIN:
 LD A,(CV_WINPAGE)
 CP E
 RET Z
 LD A,E
 LD (CV_WINPAGE),A
 PUSH BC
 PUSH DE
 CALL K_PAGEPHYS
 LD E,A
 LD BC,NR_SELECT
 LD A,057H
 OUT (C),A
 INC B
 OUT (C),E
 POP DE
 POP BC
 RET

; MMU5 overlay: E = PG_COMP1 (front end) or PG_COMP2 (back end). Only code
; at MMU4 may switch it.
C_OVERLAY:
 LD A,E
 LD (CV_OVL),A
 CALL K_PAGEPHYS
 LD E,A
 LD BC,NR_SELECT
 LD A,055H
 OUT (C),A
 INC B
 OUT (C),E
 RET

; CALL C_FLOATOP / DB n: operation n of the FLOAT page (PG_COMP4), from
; anywhere. A, BC, DE and HL go in and come back as the operation leaves
; them (flags too); the page that was at MMU5 is mapped again.
C_FLOATOP:
 EX (SP),HL
 PUSH AF
 LD A,(HL)
 LD (CV_FOP),A
 POP AF
 INC HL
 EX (SP),HL
 PUSH HL
 LD HL,(CV_OVL)                 ; L = the page now
 EX (SP),HL
 PUSH DE
 PUSH BC
 PUSH AF
 LD E,PG_COMP4
 CALL C_OVERLAY
 POP AF
 POP BC
 POP DE
 CALL F_ENTRY
 EX (SP),HL                     ; HL = the page before
 PUSH AF
 PUSH BC
 PUSH DE
 LD E,L
 CALL C_OVERLAY
 POP DE
 POP BC
 POP AF
 POP HL
 RET

; HL = run address -> NC: its page at MMU7, HL = window address; CF: not in
; the output. The output is 8000H-FCFFH (U4..U7), or in a #MODULE its
; window only (PG_RAW; CV_MAPWIN 2: nowhere). Keeps BC, DE.
C_WINADDR:
 PUSH DE
 LD A,(CV_MAPWIN)
 OR A
 JR Z,C_WINADDR_MAIN
 LD E,A
 LD A,H
 AND 0E0H
 INC A
 CP E
 SCF
 JR NZ,C_WINADDR_END
 LD E,PG_RAW
 JR C_WINADDR_MAP
C_WINADDR_MAIN:
 LD A,H
 CP 080H
 JR C,C_WINADDR_END
 CP RT_BASE/256
 CCF
 JR C,C_WINADDR_END
 RLCA
 RLCA
 RLCA
 AND 3
 ADD A,PG_U4
 LD E,A
C_WINADDR_MAP:
 CALL C_WIN
 LD A,H
 OR 0E0H                        ; NC
 LD H,A
C_WINADDR_END:
 POP DE
 RET

; ---------------------------------------------------------------------------
; Output. Code goes to U4..U7 at its run address, below RT_BASE (C_WINADDR).
; ---------------------------------------------------------------------------
; A = byte at CV_PC. Keeps BC, DE, HL.
C_EMIT:
 PUSH HL
 PUSH AF
 LD HL,(CV_PC)
 CALL C_WINADDR
 JR C,C_EMIT_OUT
 POP AF
 LD (HL),A
 LD HL,(CV_PC)
 INC HL
 LD (CV_PC),HL
 POP HL
 RET
C_EMIT_OUT:
 POP AF
 LD HL,(CV_PC)
 INC HL
 LD (CV_PC),HL
 POP HL
 LD A,(CV_OVER)
 OR A
 RET NZ
 INC A
 LD (CV_OVER),A
 PUSH BC                        ; callers such as C_EMITS rely on BC, DE, HL
 PUSH DE
 PUSH HL
 LD A,E_CODEFULL
 CALL C_REPORT
 POP HL
 POP DE
 POP BC
 RET

; HL = word. Keeps BC, DE, HL.
C_EMITW:
 LD A,L
 CALL C_EMIT
 LD A,H
 JP C_EMIT

; A = opcode, HL = word.
C_EMITAW:
 CALL C_EMIT
 JR C_EMITW

; Emit the bytes after the call: count, bytes. Keeps BC, DE, HL.
C_EMITS:
 EX (SP),HL
 PUSH BC
 LD B,(HL)
 INC HL
C_EMITS_NEXT:
 LD A,(HL)
 INC HL
 CALL C_EMIT
 DJNZ C_EMITS_NEXT
 POP BC
 EX (SP),HL
 RET

; HL = address, A = byte (patching). Keeps BC, DE, HL.
C_POKE:
 PUSH HL
 PUSH AF
 CALL C_WINADDR
 JR C,C_POKE_SKIP
 POP AF
 LD (HL),A
 POP HL
 RET
C_POKE_SKIP:
 POP AF
 POP HL
 RET

; HL = address -> A. Keeps BC, DE, HL.
C_PEEK:
 PUSH HL
 CALL C_WINADDR
 JR C,C_PEEK_NONE
 LD A,(HL)
 POP HL
 RET
C_PEEK_NONE:
 XOR A
 POP HL
 RET

; HL = address, DE = word. Keeps BC, DE, HL.
C_POKEW:
 LD A,E
 CALL C_POKE
 INC HL
 LD A,D
 CALL C_POKE
 DEC HL
 RET

; HL = address -> DE = word. Keeps BC, HL.
C_PEEKW:
 CALL C_PEEK
 LD E,A
 INC HL
 CALL C_PEEK
 LD D,A
 DEC HL
 RET

; HL = chain of operand addresses (0 ends), DE = value: fill them all.
C_RESOLVE:
 LD A,H
 OR L
 RET Z
 PUSH DE
 CALL C_PEEKW                   ; DE = next link
 EX (SP),HL                     ; HL = value, (SP) = this operand
 EX DE,HL                       ; DE = value, HL = next
 EX (SP),HL                     ; HL = this operand, (SP) = next
 CALL C_POKEW
 POP HL
 JR C_RESOLVE

; HL = symbol: emit its value, or chain this operand when not defined yet.
C_EMITREF:
 PUSH HL
 LD DE,S_FLAGS
 ADD HL,DE
 BIT 7,(HL)                     ; SF_DEFINED
 INC HL
 JR Z,C_EMITREF_CHAIN
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL C_EMITW
 POP HL
 RET
C_EMITREF_CHAIN:
 INC HL
 INC HL                         ; S_AUX
 LD E,(HL)
 INC HL
 LD D,(HL)                      ; DE = chain head
 LD BC,(CV_PC)
 LD (HL),B
 DEC HL
 LD (HL),C                      ; head = this operand
 EX DE,HL
 CALL C_EMITW
 POP HL
 RET

; ---------------------------------------------------------------------------
; Resident at MMU4 (8000H-9FFFH).
 INCLUDE "LEX.ASM"
 INCLUDE "SYM.ASM"
 INCLUDE "SLB.ASM"
 INCLUDE "PREPROC.ASM"
 INCLUDE "FOLD.ASM"
 INCLUDE "PRESCAN.ASM"
C_RES_END:

; The front end at MMU5 (PG_COMP1): the prescan and the code pass.
 ORG 0A000H,02000H
 INCLUDE "EXPR.ASM"
 INCLUDE "STMT.ASM"
C_FRONT_END:

; The back end at MMU5 (PG_COMP2): link and map, after the code pass.
 ORG 0A000H,04000H
 INCLUDE "LINK.ASM"
 INCLUDE "MAP.ASM"
C_BACK_END:

; The assembler at MMU5 (PG_COMP3): #ASM blocks, in either pass.
 ORG 0A000H,06000H
 INCLUDE "ASM.ASM"
C_ASM_END:

; FLOAT at MMU5 (PG_COMP4): reached only through C_FLOATOP.
 ORG 0A000H,08000H
 INCLUDE "FLOAT.ASM"
 INCLUDE "MODULE.ASM"
C_FLOAT_END:
C_CODE_END EQU 08000H+(C_RES_END-08000H)+(C_FRONT_END-0A000H)+(C_BACK_END-0A000H)+(C_ASM_END-0A000H)+(C_FLOAT_END-0A000H)
