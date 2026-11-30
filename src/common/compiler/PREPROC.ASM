; Compiler - sources and directives: #INCLUDE, #CHAIN, #IF / #ELSE / #ENDIF.
;
; The lexer reads one source at a time: the text (source 0, PG_TEXT on) or
; an included file (source k = 1..INC_MAX), loaded into the pool PG_INC on
; (INC_DATA on) the first time its #INCLUDE is read. Record k keeps where
; the file sits, which source included it and where that one goes on, so
; the reader state (C_SAVEREADER) is the source number plus a position.
; Directives are numbered in the order they are read (CV_NINC, CV_NIF, part
; of the reader state): the prescan loads the files and decides each #IF
; once, and the code pass and every re-read take the same records and
; results, so both passes see the same text.
;
; As slangc's preprocessor: a directive takes the rest of its line; #IF sees
; the CONSTs known at that point in the text (a name it does not know is
; 0); #ELSE and #ENDIF / #END end the branches; includes nest up to 8 deep.
; #CHAIN (not in slangc) goes on with the file and does not come back.

INC_MAX         EQU 16              ; #INCLUDE / #CHAIN lines per compile
INC_DEPTH       EQU 8
INC_REC         EQU WIN_BASE          ; record k at INC_REC + 32k (PG_INC at MMU7)
IR_PARENT       EQU 0               ; source to go on with (0FFH: #CHAIN, none)
IR_RESUME       EQU 1               ; its next line (word)
IR_RESLINE      EQU 3               ; and that line's number - 1 (word)
IR_BASE         EQU 5               ; pool offset of the file (word)
IR_LEN          EQU 7               ; its length (word), 0FFFFH: could not load
IR_MAINLINE     EQU 9               ; line of the text it comes from (word)
IR_NAME         EQU 11              ; name for messages (20 chars + NUL)
IR_NAMEMAX      EQU 20
INC_IFBITS      EQU WIN_BASE+0240H          ; one bit per #IF: the branch taken
INC_IFMAX       EQU 512
INC_DATA        EQU 00300H          ; pool offset where the files start
INC_POOLEND     EQU PG_INCN*02000H

; Before the prescan: no files loaded, no #IF decided.
C_PPINIT:
 LD E,PG_ASMFIX                 ; no #ASM forward references yet
 CALL C_WIN
 LD HL,0
 LD (WIN_BASE),HL
 LD HL,INC_DATA
 LD (CV_POOLTOP),HL
 LD E,PG_INC
 CALL C_WIN
 LD HL,INC_IFBITS
 LD B,INC_IFMAX/8
C_PPINIT_CLEAR:
 LD (HL),0
 INC HL
 DJNZ C_PPINIT_CLEAR
 RET

; Select source CV_SRC: where C_TEXTCHAR reads and how long it is.
C_SELECTSRC:
 LD A,(CV_SRC)
 OR A
 JR NZ,C_SELECTSRC_INC
 LD A,PG_TEXT
 LD (CV_SRCPG),A
 LD HL,0
 LD (CV_SRCBASE),HL
 LD HL,(CV_MAINLEN)
 LD (CV_TEXTLEN),HL
 RET
C_SELECTSRC_INC:
 CALL C_INCREC
 LD DE,IR_BASE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD (CV_SRCBASE),DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (CV_TEXTLEN),DE
 LD A,PG_INC
 LD (CV_SRCPG),A
 RET

; A = record number -> HL = the record (PG_INC at MMU7). Keeps BC, DE.
C_INCREC:
 PUSH DE
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD DE,INC_REC
 ADD HL,DE
 LD E,PG_INC
 CALL C_WIN
 POP DE
 RET

; The end of an included source: go on with the one that included it.
; CF when there is none (the text, or a #CHAIN file, has ended).
C_POPSRC:
 LD A,(CV_SRC)
 OR A
 SCF
 RET Z
 CALL C_INCREC
 LD A,(HL)                      ; IR_PARENT
 CP 0FFH
 SCF
 RET Z
 LD (CV_SRC),A
 INC HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD (CV_TEXTPOS),DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (CV_LINENO),DE
 XOR A
 LD (CV_COMMENT),A
 CALL C_SELECTSRC
 OR A
 RET

; -> HL = the line of the text the current position comes from (for the
; editor: an included file's lines all belong to its #INCLUDE line).
C_MAINLINE:
 LD A,(CV_SRC)
 OR A
 LD HL,(CV_LINENO)
 RET Z
 CALL C_INCREC
 LD DE,IR_MAINLINE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 RET

; Before "Line n:": the name of the included file the error is in.
C_SRCNAME:
 LD A,(CV_SRC)
 OR A
 RET Z
 CALL C_INCREC
 LD DE,IR_NAME
 ADD HL,DE
 LD DE,CD_RTNAME                ; out of the window for K_PUTS
 LD BC,IR_NAMEMAX+1
 LDIR
 LD HL,CD_RTNAME
 CALL K_PUTS
 LD A,' '
 JP K_PUTC

; ---------------------------------------------------------------------------
; '#' at a token: HL = after it. Handles the directive and its line, then
; the lexer goes on (C_NEXT).
C_DIRECTIVE:
 PUSH HL                        ; after '#'
 LD DE,C_DIRECTIVES
 CALL C_PPWORD                  ; -> A = directive, HL after its name
 POP DE
 CP 8
 JR Z,C_PP_ASM
 LD (CV_LINEPTR),HL
 CP 1
 JP Z,C_PP_INCLUDE
 CP 2
 JP Z,C_PP_CHAIN
 CP 3
 JP Z,C_PP_IF
 CP 4
 JR Z,C_PP_MODULE
 CP 5
 JP Z,C_PP_ELSE
 JR NC,C_PP_MODULE              ; #ENDIF / #END
 CALL C_PPEOL                   ; others: not here
 LD A,E_UNSUPPORTED
 CALL C_ERROR
 JP C_NEXT
; #MODULE, #ENDIF and #END: the FLOAT page sorts them out (#IF depth,
; the open #MODULE) -> a token for the code pass, or on to the next one.
C_PP_MODULE:
 CALL C_FLOATOP
 DB FOP_PPDIR
 OR A
 JP Z,C_NEXT
 LD (CV_TOK),A
 RET
; #ASM: the token T_ASM, read where a statement or declaration may stand
; (C_TOP, C_STATEMENT, the prescan); a reader that passes over it without
; handling it reads the block at its next token.
C_PP_ASM:
 LD A,(CV_TOK)
 CP T_ASM
 JR Z,C_PP_ASMNOW
 DEC DE
 LD (CV_LINEPTR),DE
 LD A,T_ASM
 LD (CV_TOK),A
 RET
C_PP_ASMNOW:
 LD (CV_LINEPTR),HL
 CALL C_ASMBLOCK
 JP C_NEXT

; The #ASM block whose line is current: PG_COMP3 reads it (labels in the
; prescan, code in the code pass) up to #END, then the front end comes back.
C_ASMBLOCK:
 LD A,1
 LD (CV_INASM),A
 LD E,PG_COMP3
 CALL C_OVERLAY
 CALL A_BLOCK
 XOR A
 LD (CV_INASM),A
 LD E,PG_COMP1
 JP C_OVERLAY
C_DIRECTIVES:                   ; length, name; the number is the position
 DB 7,"INCLUDE",5,"CHAIN",2,"IF",6,"MODULE",4,"ELSE",5,"ENDIF",3,"END",3,"ASM",0

; HL = text, DE = word list -> A = 1-based position of the word HL starts
; with (0 = none), HL after the word (letters only, any case).
C_PPWORD:
 PUSH HL
 LD C,1
C_PPWORD_NEXT:
 POP HL
 PUSH HL
 LD A,(DE)
 OR A
 JR Z,C_PPWORD_NONE
 LD B,A
 INC DE
C_PPWORD_CMP:
 LD A,(HL)
 CALL C_UPPER
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,C_PPWORD_DIFF
 INC HL
 INC DE
 DJNZ C_PPWORD_CMP
 LD A,(HL)                      ; the whole word, not a longer one
 CALL C_ISALNUM
 JR C,C_PPWORD_SKIP
 POP DE
 LD A,C
 RET
C_PPWORD_DIFF:                  ; DE at the differing character, B left
 INC DE
 DJNZ C_PPWORD_DIFF
C_PPWORD_SKIP:
 INC C
 JR C_PPWORD_NEXT
C_PPWORD_NONE:
 POP HL
C_PPWORD_SCAN:                  ; unknown: skip its name
 LD A,(HL)
 CALL C_ISALNUM
 LD A,0
 RET NC
 INC HL
 JR C_PPWORD_SCAN

; The rest of the line is the directive's: the lexer goes on with the next.
C_PPEOL:
 LD HL,(CV_LINEPTR)
C_PPEOL_NEXT:
 LD A,(HL)
 OR A
 JR Z,C_PPEOL_SET
 INC HL
 JR C_PPEOL_NEXT
C_PPEOL_SET:
 LD (CV_LINEPTR),HL
 RET

; #CHAIN file: as #INCLUDE, but the text after it is not read.
C_PP_CHAIN:
 LD C,0FFH
 JR C_PP_FILE
; #INCLUDE file
C_PP_INCLUDE:
 LD C,0
C_PP_FILE:
 PUSH BC
 CALL C_PPNAME                  ; CD_STR = name (length, chars, NUL)
 CALL C_PPEOL
 POP BC
 LD A,(CV_NINC)
 INC A
 LD (CV_NINC),A
 CP INC_MAX+1
 LD A,E_PPLIMIT
 JP NC,C_PP_FAIL
 LD A,(CV_INCN)
 LD B,A
 LD A,(CV_NINC)
 CP B
 JR C,C_PP_HAVE
 JR Z,C_PP_HAVE
 LD (CV_INCN),A                 ; new: the prescan loads it now
 CALL C_INCLOAD
 INCLUDE "host/chost_incend.inc"  ; (x1: "Compiling" again)
C_PP_HAVE:
 LD A,(CV_NINC)
 CALL C_INCREC
 PUSH HL
 LD DE,IR_LEN
 ADD HL,DE
 LD A,(HL)
 INC HL
 AND (HL)
 INC A
 POP HL
 LD A,E_INCLUDE
 JP Z,C_PP_FAIL                 ; it could not be loaded
 LD A,(CV_NINC)
 LD (CV_SRC),A
 CALL C_SELECTSRC
 LD HL,0
 LD (CV_TEXTPOS),HL
 LD (CV_LINENO),HL
 XOR A
 LD (CV_COMMENT),A
 JP C_NEXT                      ; at the end of this line: the file's first

; Load record CV_NINC: the file named in CD_STR, from CV_SRC. C = 0FFH for
; #CHAIN. A file that cannot be loaded gets IR_LEN = 0FFFFH.
C_INCLOAD:
 INCLUDE "host/chost_incstart.inc"  ; (x1: "Reading" and the name)
 LD A,(CV_NINC)
 CALL C_INCREC
 PUSH HL
 LD A,(CV_SRC)
 INC C
 JR NZ,C_INCLOAD_PARENT
 LD A,0FFH
C_INCLOAD_PARENT:
 LD (HL),A                      ; IR_PARENT
 INC HL
 LD DE,(CV_TEXTPOS)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD DE,(CV_LINENO)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD DE,(CV_POOLTOP)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD (HL),0FFH                   ; IR_LEN: not loaded (yet)
 INC HL
 LD (HL),0FFH
 PUSH HL
 CALL C_MAINLINE
 EX DE,HL
 POP HL
 INC HL
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 EX DE,HL                       ; DE = IR_NAME
 LD HL,CD_STR
 LD A,(HL)
 INC HL
 CP IR_NAMEMAX+1
 JR C,C_INCLOAD_NAMELEN
 LD A,IR_NAMEMAX
C_INCLOAD_NAMELEN:
 LD C,A
 LD B,0
 OR A
 JR Z,C_INCLOAD_NAMED
 LDIR
C_INCLOAD_NAMED:
 XOR A
 LD (DE),A
 ; not deeper than INC_DEPTH
 LD A,(CV_SRC)
 LD B,INC_DEPTH
C_INCLOAD_DEPTH:
 OR A
 JR Z,C_INCLOAD_OPEN
 CP 0FFH
 JR Z,C_INCLOAD_OPEN
 CALL C_INCREC
 LD A,(HL)
 DJNZ C_INCLOAD_DEPTH
 POP HL
 RET
C_INCLOAD_OPEN:
 LD HL,CD_STR+1
 CALL C_FLOATOP                 ; SOURCE.MAP: no disk map this time
 DB FOP_NOTMAP
 LD B,FA_READ
 CALL K_FOPEN
 JP C,C_INCLOAD_FAIL
 LD (CV_HANDLE),A
C_INCLOAD_READ:                 ; a page at a time into the pool
 LD HL,(CV_POOLTOP)
 LD DE,INC_POOLEND
 EX DE,HL
 OR A
 SBC HL,DE                      ; HL = room left
 JR Z,C_INCLOAD_FULL
 LD A,D
 AND 01FH
 LD B,A
 LD C,E                         ; BC = offset in its page
 PUSH HL
 LD HL,02000H
 OR A
 SBC HL,BC                      ; to the end of the page
 POP BC
 PUSH HL
 OR A
 SBC HL,BC
 POP HL
 JR C,C_INCLOAD_COUNT
 LD H,B
 LD L,C                         ; less room than page
C_INCLOAD_COUNT:
 LD B,H
 LD C,L                         ; BC = count
 PUSH BC
 LD A,D
 RLCA
 RLCA
 RLCA
 AND 7                          ; (PG_INCN pages: 5)
 ADD A,PG_INC
 LD L,E
 LD E,A
 LD A,D
 AND 01FH
 LD H,A
 LD A,(CV_HANDLE)
 CALL K_FREAD
 POP HL                         ; requested
 JR C,C_INCLOAD_CLOSEFAIL
 PUSH HL
 LD HL,(CV_POOLTOP)
 ADD HL,BC
 LD (CV_POOLTOP),HL
 POP HL
 OR A
 SBC HL,BC
 JR Z,C_INCLOAD_READ            ; a full chunk: there may be more
 JR C_INCLOAD_DONE
C_INCLOAD_FULL:                 ; the pool is full: is there more?
 LD A,(CV_HANDLE)
 LD E,PG_DATA
 LD HL,0
 LD BC,1
 CALL K_FREAD
 JR C,C_INCLOAD_CLOSEFAIL
 LD A,B
 OR C
 JR NZ,C_INCLOAD_CLOSEFAIL
C_INCLOAD_DONE:
 LD A,(CV_HANDLE)
 CALL K_FCLOSE
 INCLUDE "host/chost_incload.inc"
 POP HL
 LD A,(CV_NINC)                 ; IR_LEN = top - base
 CALL C_INCREC
 LD DE,IR_BASE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 PUSH HL
 LD HL,(CV_POOLTOP)
 OR A
 SBC HL,DE
 EX DE,HL
 POP HL
 LD (HL),E
 INC HL
 LD (HL),D
 RET
C_INCLOAD_CLOSEFAIL:
 LD A,(CV_HANDLE)
 CALL K_FCLOSE
C_INCLOAD_FAIL:
 POP HL
 RET

; A = error: report it (the code pass) and go on after the directive.
C_PP_FAIL:
 CALL C_ERROR
 JP C_NEXT

; File name from the rest of the line -> CD_STR: length, chars, NUL.
; Spaces around it and quotes are dropped.
C_PPNAME:
 LD HL,(CV_LINEPTR)
C_PPNAME_SKIP:
 LD A,(HL)
 CP ' '
 JR Z,C_PPNAME_BLANK
 CP 9
 JR NZ,C_PPNAME_START
C_PPNAME_BLANK:
 INC HL
 JR C_PPNAME_SKIP
C_PPNAME_START:
 CP '"'
 JR NZ,C_PPNAME_COPY0
 INC HL
C_PPNAME_COPY0:
 LD DE,CD_STR+1
 LD B,0
C_PPNAME_COPY:
 LD A,(HL)
 OR A
 JR Z,C_PPNAME_END
 CP '"'
 JR Z,C_PPNAME_END
 LD (DE),A
 INC HL
 INC DE
 INC B
 LD A,B
 CP GA_NAME_MAX
 JR C,C_PPNAME_COPY
C_PPNAME_END:                   ; drop trailing blanks
 LD A,B
 OR A
 JR Z,C_PPNAME_DONE
 DEC DE
 LD A,(DE)
 INC DE
 CP ' '+1
 JR NC,C_PPNAME_DONE
 DEC DE
 DEC B
 JR C_PPNAME_END
C_PPNAME_DONE:
 XOR A
 LD (DE),A
 LD A,B
 LD (CD_STR),A
 RET

; #IF expression: the prescan decides it (C_CONSTEXPR on the rest of the
; line), later reads take the stored result. A false branch is skipped to
; its #ELSE or #ENDIF.
C_PP_IF:
 LD HL,CV_IFDEPTH               ; open until its #ENDIF (#MODULE)
 INC (HL)
 LD HL,(CV_NIF)
 PUSH HL
 INC HL
 LD (CV_NIF),HL
 POP HL
 LD DE,INC_IFMAX
 OR A
 SBC HL,DE
 ADD HL,DE
 LD A,E_PPLIMIT
 JP NC,C_PP_FAIL
 PUSH HL                        ; this #IF's number
 LD DE,(CV_IFN)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR C,C_PP_IF_HAVE
 INC HL
 LD (CV_IFN),HL
 CALL C_PPEVAL                  ; -> A = 0 false (the code pass: never new)
 POP HL
 PUSH HL
 CALL C_IFBIT
 OR A
 JR Z,C_PP_IF_HAVE
 LD A,(HL)
 OR C
 LD (HL),A
C_PP_IF_HAVE:
 CALL C_PPEOL
 POP HL
 CALL C_IFBIT
 LD A,(HL)
 AND C
 JP NZ,C_NEXT
 LD B,1                         ; false: on after #ELSE or #ENDIF
 JP C_PPSKIP
C_PP_ELSE:                      ; the taken branch ends: skip to #ENDIF
 CALL C_PPEOL
 LD B,0
 JP C_PPSKIP

; HL = #IF number -> HL = its byte in INC_IFBITS, C = its bit. Keeps A.
C_IFBIT:
 PUSH AF
 LD A,L
 AND 7
 LD B,A
 LD C,1
 JR Z,C_IFBIT_SHIFTED
C_IFBIT_SHIFT:
 SLA C
 DJNZ C_IFBIT_SHIFT
C_IFBIT_SHIFTED:
 SRL H
 RR L
 SRL H
 RR L
 SRL H
 RR L
 LD DE,INC_IFBITS
 ADD HL,DE
 LD E,PG_INC
 CALL C_WIN
 POP AF
 RET

; The value of the rest of the line, in the prescan -> A = 0 when false.
; The parser's state is kept: the directive may come in the middle of an
; expression.
C_PPEVAL:
 LD A,(CV_PASS)
 CP 1
 LD A,0
 RET NZ
 LD HL,(CV_CONST)               ; CV_CONST, CV_VAL
 PUSH HL
 LD HL,(CV_VAL+1)
 PUSH HL
 LD HL,(CV_CONSTMODE)           ; CV_CONSTMODE, CV_UNRESOLVED
 PUSH HL
 LD HL,(CV_TYPE)                ; CV_TYPE, CV_VALA
 PUSH HL
 LD A,1
 LD (CV_PPLINE),A
 CALL C_NEXT
 CALL C_CONSTEXPR                ; (a FLOAT is reported: C_INTONLY)
 XOR A
 LD (CV_PPLINE),A
 POP DE
 LD (CV_TYPE),DE
 POP DE
 LD (CV_CONSTMODE),DE
 POP DE
 LD (CV_VAL+1),DE
 POP DE
 LD (CV_CONST),DE
 LD A,H
 OR L
 RET

; Names only #IF knows (as slangc's preprocessor; zxn values):
; CD_NAME -> HL = value, NC; CF when it is none of them.
C_PPCONST:
 LD HL,C_PPCONSTS
C_PPCONST_NEXT:
 LD A,(HL)
 OR A
 SCF
 RET Z
 LD DE,CD_NAME
 LD B,A
 INC B                          ; the length byte too
 PUSH HL
C_PPCONST_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,C_PPCONST_DIFF
 INC HL
 INC DE
 DJNZ C_PPCONST_CMP
 POP DE
 LD E,(HL)                      ; where the value is
 INC HL
 LD D,(HL)
 EX DE,HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 OR A
 RET
C_PPCONST_DIFF:
 POP HL
 LD A,(HL)
 ADD A,3
 ADD A,L
 LD L,A
 JR NC,C_PPCONST_NEXT
 INC H
 JR C_PPCONST_NEXT
C_PPCONSTS:                     ; name, where its value is (the target's)
 DB 8,"ENV_TYPE"
 DW CV_ENVTYPE
 DB 7,"OS_TYPE"
 DW CV_OSTYPE
 DB 0

; Skip lines to the end of the branch: B = 1 stops after #ELSE too (a false
; #IF), B = 0 only after #ENDIF / #END (the end of a taken branch; the #IF
; is closed: CV_IFDEPTH). Inner #IFs and #MODULEs are counted; an #ASM
; block's #END is its own.
C_PPSKIP:
 LD C,0                         ; depth
C_PPSKIP_LINE:
 PUSH BC
 CALL C_READLINE
 POP BC
 JP C,C_NEXT                    ; the end of the text
 LD HL,CD_LINE
C_PPSKIP_BLANK:
 LD A,(HL)
 INC HL
 CP ' '
 JR Z,C_PPSKIP_BLANK
 CP 9
 JR Z,C_PPSKIP_BLANK
 CP '#'
 JR NZ,C_PPSKIP_LINE
 PUSH BC
 LD DE,C_DIRECTIVES
 CALL C_PPWORD
 POP BC
 CP 3                           ; #IF, #MODULE (not inside an #ASM block)
 JR C,C_PPSKIP_LINE
 CP 5
 JR NC,C_PPSKIP_1
 BIT 7,C
 JR NZ,C_PPSKIP_LINE
 INC C
 JR C_PPSKIP_LINE
C_PPSKIP_1:
 CP 8                           ; #ASM: to its #END
 JR NZ,C_PPSKIP_2
 SET 7,C
 JR C_PPSKIP_LINE
C_PPSKIP_2:
 CP 5                           ; #ELSE
 JR NZ,C_PPSKIP_3
 BIT 7,C
 JR NZ,C_PPSKIP_LINE
 LD A,C
 OR A
 JR NZ,C_PPSKIP_LINE
 OR B                           ; only a false #IF stops at its #ELSE
 JR Z,C_PPSKIP_LINE
 JR C_PPSKIP_END
C_PPSKIP_3:
 CP 6                           ; #ENDIF / #END
 JR C,C_PPSKIP_LINE
 CP 8
 JR NC,C_PPSKIP_LINE
 BIT 7,C
 JR Z,C_PPSKIP_4
 RES 7,C                        ; the #ASM block ends
 JR C_PPSKIP_LINE
C_PPSKIP_4:
 DEC C
 JP P,C_PPSKIP_LINE
 LD A,(CV_IFDEPTH)              ; this branch's #IF is closed
 DEC A
 LD (CV_IFDEPTH),A
C_PPSKIP_END:
 LD (CV_LINEPTR),HL
 CALL C_PPEOL
 JP C_NEXT
