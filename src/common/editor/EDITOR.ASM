; SLANG IDE for ZX Spectrum Next - the editor component
;
; Code at 8000H-AFFFH (PG_EDIT0, PG_EDIT1), data at B000H-BFFFH
; (EVARS.inc); the stack is the kernel's. The text is a gap buffer in PG_TEXT.. seen through MMU6/7.
; Whenever control leaves the editor (compile, run, demo, quit) the gap is
; closed: the text is contiguous from PG_TEXT on and its length is handed
; to the kernel (K_SETTEXTLEN), which autosaves and checks it. On entry the
; buffer is rebuilt from that text, so whatever the kernel did meanwhile
; (recovery, reload) is what the editor shows.
;
; Keys: characters insert; CAPS 5-8 move; DELETE (CAPS 0) and GRAPH (CAPS 9)
; delete before / at the cursor; EDIT (CAPS 1) line start / end; TRUE / INV
; VIDEO (CAPS 3 / 4) page up / down; ENTER new line. EXTEND then a letter:
; R compile and run, C compile only, E first error, S save, A save as,
; L load, F find, N find next, G go to line, M map, V program screen,
; X code address of the line, D delete line, T demo, Q quit.

 INCLUDE "layout.inc"
 INCLUDE "kapi.inc"
 INCLUDE "EVARS.inc"
 INCLUDE "host/ehost.inc"

 ORG COMP_BASE
 JP E_MAIN
 DB "SLC0"

E_MAIN:
 DI
 LD SP,K_STACK_TOP              ; not in MMU5: the kernel's data window
 CALL K_IDEBLOCK
 LD (HL),COMP_EDITOR            ; IDE_HOME: runs and compiles come back here
 LD A,0FFH
 LD (E_WIN6),A
 LD (E_WIN7),A
 LD HL,E_MAGIC
 LD DE,E_MAGICWORD
 LD B,4
E_MAIN_MAGIC:
 LD A,(DE)
 CP (HL)
 JR NZ,E_FIRST
 INC HL
 INC DE
 DJNZ E_MAIN_MAGIC
 JR E_ENTER
E_FIRST:                        ; first time since the IDE started
 LD HL,E_DATA
 LD DE,E_DATA+1
 LD BC,E_DATAEND-E_DATA-1
 LD (HL),0
 LDIR
 LD HL,E_MAGICWORD
 LD DE,E_MAGIC
 LD BC,4
 LDIR
 LD A,0FFH
 LD (E_WIN6),A
 LD (E_WIN7),A
 LD HL,E_DEFNAME
 LD DE,E_NAME
 LD BC,E_DEFNAME_END-E_DEFNAME
 LDIR
 LD DE,E_BOOTDIR                ; the folder the IDE started in (the filer)
 CALL E_GETCWD
 LD HL,E_BOOTDIR
 LD DE,E_DIR
 CALL E_STRCPY
 INCLUDE "host/ehost_firststart.inc"
E_ENTER:
 LD A,(E_DIR)                   ; the folder of the file being edited (a
 OR A                           ; program may have moved elsewhere)
 JR Z,E_ENTER_DIR
 LD HL,E_DIR
 CALL K_CHDIR
 CALL C,E_FALLBACK              ; gone: the IDE's folder, and no name
E_ENTER_DIR:
 CALL K_CLS
 CALL E_PALETTE
 CALL E_KEYSUP                  ; the key that left the compiler's screen
 ; the text as the kernel has it: contiguous, gap at the end
 LD DE,0
 LD BC,0
 CALL K_TEXTCOPY                ; -> HL = length
 LD (E_LEN),HL
 LD (E_GS),HL
 LD HL,E_CAP
 LD (E_GE),HL
 CALL E_NLSTYLE
 INCLUDE "host/ehost_runback.inc"   ; (x1: the run's backup record, the text in one piece)
 ; the cursor where it was, or the end
 LD HL,(E_SAVCUR)
 LD DE,(E_LEN)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR C,E_ENTER_CUR
 EX DE,HL
E_ENTER_CUR:
 CALL E_GOTO
 CALL E_RESULT
 XOR A                          ; the screen was cleared: draw everything
 LD (E_REDRAW),A
E_LOOP:
 CALL E_DRAW
 CALL E_GETKEY
 PUSH AF
 XOR A                          ; a key clears the message, and the screen
 LD (E_MSG),A                   ;  is drawn whole unless the key's handler
 LD (E_REDRAW),A                ;  says its row is enough (E_ROWINS, E_ROWDEL,
 POP AF                         ;  E_ROWMOVE)
 CALL E_KEY
 JR E_LOOP
E_MAGICWORD: DB "EDT1"
E_DEFNAME:   DB "SOURCE.SL",0
E_DEFNAME_END:

; HL = text position: cursor there, line and top recomputed.
E_GOTO:
 PUSH HL
 CALL E_MOVEGAP
 POP HL
 PUSH HL
 CALL E_LINEOF
 LD (E_LINE),HL
 POP HL
 CALL E_LINESTART
 LD (E_TOP),HL
 LD HL,(E_LINE)
 LD (E_TOPLINE),HL
 CALL E_CURCOL
 LD (E_WANT),HL
 ; a few lines of context above the cursor
 LD B,E_ROWS/3
E_GOTO_UP:
 LD HL,(E_TOPLINE)
 DEC HL
 LD A,H
 OR L
 RET Z
 LD (E_TOPLINE),HL
 LD HL,(E_TOP)
 DEC HL
 CALL E_LINESTART
 LD (E_TOP),HL
 DJNZ E_GOTO_UP
 RET

; Line HL (1-based): cursor at its start.
E_GOTOLINE:
 CALL E_LINEPOS
 JR E_GOTO

; Pick the new line style from the first line end (CR LF when none).
E_NLSTYLE:
 LD HL,0
E_NLSTYLE_NEXT:
 CALL E_ISEOL
 JR Z,E_NLSTYLE_EOL
 INC HL
 JR E_NLSTYLE_NEXT
E_NLSTYLE_EOL:
 LD B,3
 OR A
 JR Z,E_NLSTYLE_SET             ; no line end at all
 LD B,2
 CP 10
 JR Z,E_NLSTYLE_SET
 LD B,1
 INC HL
 CALL E_ISEOL
 CP 10
 JR NZ,E_NLSTYLE_SET
 LD B,3
E_NLSTYLE_SET:
 LD A,B
 LD (E_NL),A
 RET

; What the compiler or the run left in the IDE block, as a message. Then
; pages 56-185, if a #MODULE made the compiler hold them, go back (a
; run gave them back already; the NEX is written by now).
E_RESULT:
 CALL E_RESULT_SHOW
 INCLUDE "host/ehost_runresult.inc"
 INCLUDE "host/ehost_mapwarn.inc"
 JP K_WIDEFREE
E_RESULT_SHOW:
 CALL K_IDEBLOCK
 INC HL
 INC HL
 LD A,(HL)                      ; IDE_RESULT
 LD (HL),IR_NONE                ; taken
 CP IR_ERRORS
 JR Z,E_RESULT_ERRORS
 CP IR_REFUSED
 LD HL,E_MSG_REFUSED
 JP Z,E_SETMSG
 CP IR_OK
 RET NZ
 CALL K_IDEBLOCK
 INC HL
 LD A,(HL)                      ; IDE_MODE
 CP IDE_COMPILEONLY
 LD HL,E_MSG_COMPILED
 JP Z,E_SETMSG
 CP IDE_NEXOUT
 JP Z,E_WRITENEX
 ; a run: "Run ended: END" and the like
 LD HL,E_MSG_RAN
 CALL E_SETMSG
 CALL K_LASTRUN
 LD A,(HL)                      ; RI_REASON
 LD HL,E_REASONS
 LD B,A
 CP 6
 JR C,E_RESULT_REASON
 LD B,6
E_RESULT_REASON:
 INC B
E_RESULT_SKIP:
 DEC B
 JR Z,E_RESULT_APPEND
E_RESULT_SKIPCHAR:
 LD A,(HL)
 INC HL
 OR A
 JR NZ,E_RESULT_SKIPCHAR
 JR E_RESULT_SKIP
E_RESULT_APPEND:
 INCLUDE "host/ehost_runflags.inc"  ; (x1: what else the run's record says)
 JP E_APPENDMSG
E_RESULT_ERRORS:
 INC HL
 LD A,(HL)                      ; IDE_ERRORS
 INC HL
 LD E,(HL)
 INC HL
 LD D,(HL)                      ; IDE_ERRLINE
 PUSH DE
 PUSH AF
 LD HL,E_MSG_ERRORS
 CALL E_SETMSG
 POP AF
 LD L,A
 LD H,0
 CALL E_APPENDDEC
 LD HL,E_MSG_ERRLINE
 CALL E_APPENDMSG
 POP HL
 PUSH HL
 CALL E_APPENDDEC
 POP HL
 JP E_GOTOLINE
E_MSG_REFUSED:  DB E_ERR,"The run was refused (see the screen before).",0
E_MSG_COMPILED: DB "Compiled. No errors.",0
E_MSG_RAN:      DB "Run ended: ",0
E_MSG_ERRORS:   DB E_ERR,"Errors: ",0
E_MSG_ERRLINE:  DB ". First at line ",0
E_REASONS:      DB "END",0,"STOP",0,"BREAK",0,"FRAME",0,"?",0,"BREAK",0,"?",0   ; (5: x1's warm boot)

; HL = string: add to E_MSG.
E_APPENDMSG:
 EX DE,HL
 LD HL,E_MSG
 LD B,TM_COLS
E_APPENDMSG_END:
 LD A,(HL)
 OR A
 JR Z,E_APPENDMSG_COPY
 INC HL
 DJNZ E_APPENDMSG_END
 RET
E_APPENDMSG_COPY:
 LD A,(DE)
 LD (HL),A
 OR A
 RET Z
 INC HL
 INC DE
 DJNZ E_APPENDMSG_COPY
 LD (HL),0
 RET
; HL = value: add it in decimal to E_MSG.
E_APPENDDEC:
 LD DE,E_DECBUF
 CALL E_DECSTR
 LD HL,E_DECBUF
 JR E_APPENDMSG
; HL = value -> decimal digits at DE (NUL-terminated).
E_DECSTR:
 PUSH DE
 POP IX
 XOR A
 LD (E_TMP+10),A
 LD DE,10000
 CALL E_DIGIT
 LD DE,1000
 CALL E_DIGIT
 LD DE,100
 CALL E_DIGIT
 LD DE,10
 CALL E_DIGIT
 LD A,L
 ADD A,'0'
 LD (IX+0),A
 LD (IX+1),0
 RET
E_DECBUF EQU E_DATA+030H        ; 8 bytes

; ---------------------------------------------------------------------------
; A = key.
E_KEY:
 CP EK_EXT
 JP Z,E_COMMAND
 CP ' '
 JR C,E_KEY_CONTROL
 CP 07FH
 RET NC
 JP E_TYPE
E_KEY_CONTROL:
 LD HL,E_KEYTABLE
E_KEY_FIND:
 LD B,(HL)
 INC HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 INC B
 DEC B
 RET Z
 CP B
 JR NZ,E_KEY_FIND
 EX DE,HL
 JP (HL)
E_KEYTABLE:
 DB EK_LEFT
 DW E_LEFT
 DB EK_RIGHT
 DW E_RIGHT
 DB EK_UP
 DW E_UP
 DB EK_DOWN
 DW E_DOWN
 DB EK_BACK
 DW E_BACK
 DB EK_FDEL
 DW E_FDEL
 DB EK_ENTER
 DW E_NEWLINE
 DB EK_EDIT
 DW E_HOMEEND
 DB EK_PGUP
 DW E_PGUP
 DB EK_PGDN
 DW E_PGDN
 DB EK_TAB
 DW E_TABKEY
 DB 0
 DW 0

; A TAB typed: the character 9, as any other (shown as its mark, one column).
E_TABKEY:
 LD A,9
 JP E_TYPE

; A printable character.
E_TYPE:
 CALL E_INSERT
 RET C
 CALL E_ROWINS
 JP E_SETWANT

; The last key changed only the cursor's row (E_REDRAW, E_DRAW).
; A character typed (E_ROWINS) or deleted (E_ROWDEL) inside a line: unless a
; CR before it and an LF after it are now apart or together (one line more
; or less). The text as it is now.
E_ROWINS:
 CALL E_CURSOR
 LD D,H
 LD E,L                         ; DE = after the character typed
 DEC HL                         ; HL = the character typed
 CALL E_ROWCRLF
 RET Z                          ; CR ... LF apart: the screen whole
 JR E_ROWMOVE
E_ROWDEL:
 CALL E_CURSOR
 LD D,H
 LD E,L                         ; DE = after the place
 CALL E_ROWCRLF
 JR NZ,E_ROWMOVE
 JR E_RELINE                    ; CR LF together now: the screen whole
; HL = a place where the text changed: a CR before it and an LF at it are
; now one line end (a deletion between them, an LF typed after a lone CR, a
; CR before a lone LF, a line deleted). The
; counting as keys go took them as two line ends: the cursor's line is one
; less (it is after them, or inside them and goes before the CR, the end of
; the line above), without counting the text again. The top of the
; screen, if it is at that LF, goes past it. Z when it was so.
E_SEAMCHECK:
 LD D,H
 LD E,L
 CALL E_ROWCRLF
 RET NZ
E_RELINE:
 LD HL,(E_LINE)
 DEC HL
 LD (E_LINE),HL
 CALL E_CURSOR
 LD D,H
 LD E,L
 CALL E_ROWCRLF
 JR NZ,E_RELINE_TOP
 CALL E_CURSOR                  ; inside it: before the CR
 DEC HL
 CALL E_MOVEGAP
E_RELINE_TOP:
 LD HL,(E_TOP)
 LD D,H
 LD E,L
 CALL E_ROWCRLF
 JR NZ,E_RELINE_END
 LD HL,(E_TOP)                  ; (E_TOPLINE is the same line)
 INC HL
 LD (E_TOP),HL
E_RELINE_END:
 XOR A                          ; (Z)
 RET
; HL = after what is before, DE = after: Z when that is a CR and DE an LF.
E_ROWCRLF:
 LD A,H
 OR L
 JR NZ,E_ROWCRLF_BEFORE
 INC A                          ; (NZ) nothing before
 RET
E_ROWCRLF_BEFORE:
 DEC HL
 CALL E_CHAR
 CP 13
 RET NZ
 EX DE,HL
 CALL E_ISEOL
 CP 10
 RET
; A move: the text is as it was; the cursor's rows (the one left, the one
; come to) are enough when the view stays (E_DRAW checks that).
E_ROWMOVE:
 LD A,1
 LD (E_REDRAW),A
 RET

E_NEWLINE:
 LD A,(E_NL)
 CP 3
 JR NZ,E_NEWLINE_ONE
 LD HL,(E_GE)                   ; CR LF: both or neither (no room at all:
 LD DE,(E_GS)                   ; E_INSERT says so)
 OR A
 SBC HL,DE
 DEC HL
 LD A,H
 OR L
 LD HL,E_MSG_FULL
 JP Z,E_SETMSG                  ; room for one byte only
E_NEWLINE_ONE:
 LD A,(E_NL)
 CP 2
 JR Z,E_NEWLINE_LF
 LD A,13
 CALL E_INSERT
 RET C
 LD A,(E_NL)
 CP 3
 JR NZ,E_NEWLINE_DONE
E_NEWLINE_LF:
 LD A,10
 CALL E_INSERT
 RET C
E_NEWLINE_DONE:
 LD HL,(E_LINE)
 INC HL
 LD (E_LINE),HL
 CALL E_CURSOR                  ; a CR typed before a lone LF, or an LF
 CALL E_SEAMCHECK               ;  after a lone CR: one line end with it
 JP Z,E_SETWANT
 LD A,(E_NL)
 CP 2
 JP NZ,E_SETWANT
 CALL E_CURSOR
 DEC HL
 CALL E_SEAMCHECK
 JP E_SETWANT

E_BACK:
 CALL E_CURSOR
 LD A,H
 OR L
 RET Z
 CALL E_UNITBEFORE
 PUSH AF
 DEC HL
 CALL E_ISEOL                   ; a line end goes: one line less
 JR NZ,E_BACK_CHAR
 LD HL,(E_LINE)
 DEC HL
 LD (E_LINE),HL
 POP AF
 CALL E_DELBEFORE
 CALL E_CURSOR                  ; (the line ends on both sides may meet)
 CALL E_SEAMCHECK
 JP E_SETWANT
E_BACK_CHAR:
 POP AF
 CALL E_DELBEFORE
 CALL E_ROWDEL
 JP E_SETWANT

E_FDEL:
 CALL E_CURSOR
 LD DE,(E_LEN)
 OR A
 SBC HL,DE
 RET NC
 ADD HL,DE
 CALL E_ISEOL                   ; (Z: a line end goes)
 PUSH AF
 CALL E_UNITAT
 CALL E_DELAT
 POP AF
 JR Z,E_FDEL_EOL
 CALL E_ROWDEL
 JP E_SETWANT
E_FDEL_EOL:                     ; a line end went: those on both sides may meet
 CALL E_CURSOR
 CALL E_SEAMCHECK
 JP E_SETWANT

E_LEFT:
 CALL E_ROWMOVE
 CALL E_CURSOR
 LD A,H
 OR L
 RET Z
 CALL E_UNITBEFORE
 LD C,A
 LD B,0
 OR A
 SBC HL,BC
 PUSH HL
 CALL E_ISEOL
 JR NZ,E_LEFT_GO
 LD HL,(E_LINE)
 DEC HL
 LD (E_LINE),HL
E_LEFT_GO:
 POP HL
 CALL E_MOVEGAP
 JP E_SETWANT

E_RIGHT:
 CALL E_ROWMOVE
 CALL E_CURSOR
 LD DE,(E_LEN)
 OR A
 SBC HL,DE
 RET NC
 ADD HL,DE
 CALL E_ISEOL
 JR NZ,E_RIGHT_GO
 PUSH HL
 LD HL,(E_LINE)
 INC HL
 LD (E_LINE),HL
 POP HL
E_RIGHT_GO:
 CALL E_UNITAT
 LD C,A
 LD B,0
 ADD HL,BC
 CALL E_MOVEGAP
 JP E_SETWANT

E_SETWANT:
 CALL E_CURCOL
 LD (E_WANT),HL
 RET

; HL = a line start: the cursor there at column E_WANT (or the line end).
E_TOWANT:
 LD BC,(E_WANT)
E_TOWANT_NEXT:
 LD A,B
 OR C
 JR Z,E_TOWANT_GO
 CALL E_ISEOL
 JR Z,E_TOWANT_GO
 INC HL
 DEC BC
 JR E_TOWANT_NEXT
E_TOWANT_GO:
 JP E_MOVEGAP

E_UP:
 CALL E_ROWMOVE
 CALL E_CURSOR
 CALL E_LINESTART
 LD A,H
 OR L
 RET Z                          ; the first line
 DEC HL
 CALL E_LINESTART
 PUSH HL
 LD HL,(E_LINE)
 DEC HL
 LD (E_LINE),HL
 POP HL
 JR E_TOWANT

E_DOWN:
 CALL E_ROWMOVE
 CALL E_CURSOR
 CALL E_NEXTLINE
 RET C                          ; the last line
 PUSH HL
 LD HL,(E_LINE)
 INC HL
 LD (E_LINE),HL
 POP HL
 JR E_TOWANT

E_PGUP:
 LD B,E_ROWS-1
E_PGUP_NEXT:
 PUSH BC
 CALL E_UP
 POP BC
 DJNZ E_PGUP_NEXT
 RET
E_PGDN:
 LD B,E_ROWS-1
E_PGDN_NEXT:
 PUSH BC
 CALL E_DOWN
 POP BC
 DJNZ E_PGDN_NEXT
 RET

; EDIT: to the line end, or to its start when already there.
E_HOMEEND:
 CALL E_ROWMOVE
 CALL E_CURSOR
 CALL E_ISEOL
 JR Z,E_HOMEEND_START
E_HOMEEND_END:
 CALL E_ISEOL
 JR Z,E_HOMEEND_GO
 INC HL
 JR E_HOMEEND_END
E_HOMEEND_START:
 CALL E_LINESTART
E_HOMEEND_GO:
 CALL E_MOVEGAP
 JP E_SETWANT

; EXTEND D: delete the cursor's line with its line end.
E_DELLINE:
 CALL E_CURSOR
 CALL E_LINESTART
 PUSH HL
 CALL E_MOVEGAP
 POP HL
 PUSH HL
 CALL E_NEXTLINE                ; HL = next line start (or the end)
 POP DE
 OR A
 SBC HL,DE                      ; bytes to delete
E_DELLINE_NEXT:
 LD A,H
 OR L
 JR Z,E_DELLINE_DONE
 LD A,H
 OR A
 LD A,L
 JR Z,E_DELLINE_PART
 LD A,0FFH                      ; E_DELAT takes up to 255
E_DELLINE_PART:
 PUSH HL
 PUSH AF
 CALL E_DELAT
 POP AF
 POP HL
 LD C,A
 LD B,0
 OR A
 SBC HL,BC
 JR E_DELLINE_NEXT
E_DELLINE_DONE:                 ; (the line ends on both sides may meet)
 CALL E_CURSOR
 CALL E_SEAMCHECK
 JP E_SETWANT

; ---------------------------------------------------------------------------
; EXTEND: the next key is a command.
E_COMMAND:
 LD HL,E_MSG_EXTEND
 CALL E_SETMSG
 CALL E_DRAWMSG
 CALL E_GETKEY
 PUSH AF
 XOR A
 LD (E_MSG),A
 POP AF
 CALL E_UPPER
 LD HL,E_COMMANDS
 JP E_KEY_FIND
E_MSG_EXTEND:
 INCLUDE "host/ehost_keymsg.inc"   ; (the host's command key, its words)
E_COMMANDS:
 DB 'R'
 DW E_CMD_RUN
 DB 'C'
 DW E_CMD_COMPILE
 DB 'E'
 DW E_CMD_ERROR
 DB 'S'
 DW E_CMD_SAVE
 DB 'A'
 DW E_CMD_SAVEAS
 DB 'L'
 DW E_CMD_LOAD
 DB 'F'
 DW E_CMD_FIND
 DB 'N'
 DW E_CMD_NEXT
 DB 'G'
 DW E_CMD_GOTO
 DB 'M'
 DW E_CMD_MAP
 DB 'V'
 DW E_CMD_VIEW
 DB 'X'
 DW E_CMD_ADDR
 DB 'D'
 DW E_DELLINE
 DB 'T'
 DW E_CMD_DEMO
 DB 'W'
 DW E_CMD_NEX
 DB 'Q'
 DW E_CMD_QUIT
 DB 0
 DW 0

E_UPPER:
 CP 'a'
 RET C
 CP 'z'+1
 RET NC
 SUB 20H
 RET

; Leave the editor: the text contiguous, its length to the kernel, the
; cursor kept.
E_LEAVE:
 CALL E_CURSOR
 LD (E_SAVCUR),HL
 LD HL,(E_LEN)
 CALL E_MOVEGAP                 ; the gap to the end
 LD HL,(E_LEN)
 JP K_SETTEXTLEN

E_CMD_RUN:
 LD A,IDE_RUN
 JP E_COMPILE
E_CMD_COMPILE:
 LD A,IDE_COMPILEONLY
E_COMPILE:
 PUSH AF
 LD HL,E_NAME                   ; not a text named as the compiler's map
 LD DE,E_MAPFILE                ;  (it would be written over)
 CALL E_SAMENAME_NEXT
 JR Z,E_COMPILE_MAPNAME
 CALL E_DATALOAD                ; //#PAGE files into their pages
 JR NC,E_COMPILE_GO
 POP AF
 RET                            ; (the message says why)
E_COMPILE_MAPNAME:
 POP AF
 LD HL,E_MSG_MAPNAME
 JP E_SETMSG
E_MAPFILE:     DB "SOURCE.MAP",0
E_MSG_MAPNAME: DB E_ERR,"SOURCE.MAP is the compiler's map: save the text as another name ("
 INCLUDE "host/ehost_cmdkey.inc"
 DB " A).",0
E_COMPILE_GO:
 CALL E_LEAVE
 INCLUDE "host/ehost_runbackup.inc"
 CALL K_IDEBLOCK
 PUSH HL                        ; the //#PAGE pages, for the #MODULE checks
 LD DE,IDE_DATAPG
 ADD HL,DE
 EX DE,HL
 LD HL,E_DATAPAGES
 LD BC,4
 LDIR
 POP HL
 POP AF
 INC HL
 LD (HL),A                      ; IDE_MODE
 LD A,COMP_COMPILER
 LD B,METHOD_BANK
 JP K_RUNCOMP

; A: compile for a stand-alone NEX; E_RESULT writes NAME.NEX. The user
; pages start empty, so nothing of an earlier run goes into the NEX.
E_CMD_NEX:
 LD A,(E_NAME)
 OR A
 LD HL,E_MSG_NEXNAME
 JP Z,E_SETMSG
 LD A,(E_DIR)
 OR A
 LD HL,E_MSG_NODIR
 JP Z,E_SETMSG
 INCLUDE "host/ehost_nexready.inc"  ; (x1: the last compile's output, as it is)
 LD E,PG_U4
E_CMD_NEX_CLEAR:
 PUSH DE
 XOR A
 CALL K_PAGEFILL
 POP DE
 INC E
 LD A,E
 CP PG_U7+1
 JR NZ,E_CMD_NEX_CLEAR
 LD A,IDE_NEXOUT
 JP E_COMPILE
E_MSG_NEXNAME: DB E_ERR,"Save the text with a name first ("
 INCLUDE "host/ehost_cmdkey.inc"
 DB " A).",0

E_CMD_DEMO:
 CALL E_LEAVE
 LD A,COMP_DEMO
 LD B,METHOD_BANK
 JP K_RUNCOMP

E_CMD_QUIT:
 CALL E_CHECKSAVED
 RET C
 CALL E_LEAVE
 INCLUDE "host/ehost_quit.inc"  ; (x1: LSX's screen as at the start)
 JP K_EXIT

E_CMD_ERROR:
 CALL K_IDEBLOCK
 LD DE,IDE_ERRLINE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD A,D
 OR E
 LD HL,E_MSG_NOERROR
 JP Z,E_SETMSG
 EX DE,HL
 JP E_GOTOLINE
E_MSG_NOERROR: DB "No error line from the last compile.",0

E_CMD_VIEW:
 CALL K_SHOWUSER
 CALL K_CLS
 CALL E_PALETTE
 JP E_KEYSUP

; A changed text: "Not saved. Go on (Y/N)?" CF when the answer is no.
E_CHECKSAVED:
 LD A,(E_DIRTY)
 OR A
 RET Z
 LD HL,E_MSG_NOTSAVED
 CALL E_SETMSG
 CALL E_DRAWMSG
 CALL E_GETKEY
 CALL E_UPPER
 CP 'Y'
 RET Z
 XOR A
 LD (E_MSG),A
 SCF
 RET
E_MSG_NOTSAVED: DB "The text is not saved. Go on anyway (Y/N)?",0

 INCLUDE "ETEXT.ASM"
 INCLUDE "EKEYS.ASM"
 INCLUDE "ESCREEN.ASM"
 INCLUDE "EFILE.ASM"
 INCLUDE "EVIEW.ASM"
 INCLUDE "EFILER.ASM"
 INCLUDE "export/EDATA.ASM"

E_CODE_END:
