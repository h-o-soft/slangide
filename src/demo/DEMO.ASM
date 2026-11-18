; SLANG IDE for ZX Spectrum Next - demo component (8000H, MMU4)
;
; Shows how the component was loaded (bank or file), the result of the last
; user run and the start of the text, measures SD card throughput, and runs
; RUN.BIN from the current directory. Keys: R run, S speed test, B reload
; from the bank, F reload from the NEX file, Q quit; L loads SOURCE.SL as the
; text and C compiles the text and runs it (the way before the editor);
; P shows the map of NextZXOS's 8K pages (the user's pages).

 INCLUDE "../layout.inc"

 INCLUDE "../kapi.inc"

FA_CREATE_NEW EQU 006H          ; write, create only if the file does not exist

 ORG 08000H
 JP DEMO_MAIN
 DB "SLC0"

DEMO_MAIN:
 CALL K_WIDEFREE                ; a compile's pages 56-185 (#MODULE)
 CALL K_IDEBLOCK                ; runs and compiles started here come back here
 LD (HL),COMP_DEMO
 CALL K_CLS
 LD HL,MSG_TITLE
 CALL K_PUTS
 CALL K_LASTMETHOD
 OR A
 LD HL,MSG_BANK
 JR Z,DEMO_METHOD
 LD HL,MSG_FILE
DEMO_METHOD:
 CALL K_PUTS
 CALL K_LASTMETHOD
 OR A
 JR Z,DEMO_MENU
 LD HL,MSG_IN
 CALL K_PUTS
 CALL K_LOADFRAMES
 CALL K_PUTDEC
 LD HL,MSG_FRAMES
 CALL K_PUTS
DEMO_MENU:
 CALL SHOW_RUN
 CALL SHOW_TEXT
 LD HL,MSG_MENU
 CALL K_PUTS
DEMO_LOOP:
 CALL K_GETKEY
 CP 'R'
 JR Z,DEMO_RUN
 CP 'S'
 JP Z,SPEED
 CP 'B'
 JR Z,DEMO_BANK
 CP 'F'
 JR Z,DEMO_FILE
 CP 'Q'
 JP Z,K_EXIT
 CP 'L'
 JR Z,DEMO_LOAD
 CP 'C'
 JR Z,DEMO_COMPILE
 CP 'M'
 JP Z,DEMO_MAP
 CP 'E'
 JP Z,DEMO_EDITOR
 CP 'P'
 JP Z,DEMO_PAGES
 JR DEMO_LOOP
DEMO_RUN:
 LD HL,RUNNAME
 CALL K_RUNUSER         ; returns only when the run was refused
 JP DEMO_MAIN
DEMO_EDITOR:
 LD A,COMP_EDITOR
 LD B,METHOD_BANK
 JP K_RUNCOMP
DEMO_LOAD:
 LD HL,SOURCENAME
 CALL K_TEXTLOAD
 JP DEMO_MAIN
DEMO_COMPILE:
 LD A,COMP_COMPILER
 LD B,METHOD_BANK
 JP K_RUNCOMP
DEMO_BANK:
 LD A,COMP_DEMO
 LD B,METHOD_BANK
 JP K_RUNCOMP
DEMO_FILE:
 LD A,COMP_DEMO
 LD B,METHOD_FILE
 JP K_RUNCOMP

MSG_TITLE:  DB "SLANG IDE demo component",13,"Loaded by ",0
MSG_BANK:   DB "BANK",0
MSG_FILE:   DB "FILE",0
MSG_IN:     DB " in ",0
MSG_FRAMES: DB " frames",0
MSG_MENU:   DB 13,"R: run RUN.BIN  S: SD speed test  B: reload (bank)  F: reload (file)  Q: quit",13
            DB "L: load SOURCE.SL as the text  C: compile the text and run it  M: map  E: editor",13
            DB "P: page map",13,0
RUNNAME:    DB "RUN.BIN",0
SOURCENAME: DB "SOURCE.SL",0

; The map of the last compile (PG_MAP: length word, then text), a screen at
; a time.
DEMO_MAP:
 CALL K_CLS
 LD E,PG_MAP
 CALL K_PAGEPHYS
 LD BC,NR_SELECT
 LD E,A
 LD A,057H
 OUT (C),A
 INC B
 OUT (C),E
 LD BC,(0E000H)
 LD HL,0E002H
 LD D,0                         ; lines on this screen
DEMO_MAP_NEXT:
 LD A,B
 OR C
 JR Z,DEMO_MAP_END
 LD A,(HL)
 INC HL
 DEC BC
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH AF
 CALL K_PUTC
 POP AF
 POP HL
 POP DE
 POP BC
 CP 13
 JR NZ,DEMO_MAP_NEXT
 INC D
 LD A,D
 CP 22
 JR C,DEMO_MAP_NEXT
 PUSH BC
 PUSH HL
 LD HL,MSG_MORE
 CALL K_PUTS
 CALL K_GETKEY
 CALL K_CLS
 POP HL
 POP BC
 LD D,0
 JR DEMO_MAP_NEXT
DEMO_MAP_END:
 LD HL,MSG_MAPEND
 CALL K_PUTS
 CALL K_GETKEY
 JP DEMO_MAIN
MSG_MORE:   DB "-- more --",0
MSG_MAPEND: DB 13,"-- end of map. Press a key --",0

; Last run: "Last run: <reason>, files closed n" + flag words, or the reason
; a run was refused.
SHOW_RUN:
 LD A,13
 CALL K_PUTC
 CALL K_LASTRUN
 LD A,(HL)
 CP 0FFH
 JR NZ,SHOW_RUN_SOME
 LD HL,MSG_NORUN
 JP K_PUTS
SHOW_RUN_SOME:
 PUSH HL
 POP IX
 CP 0FEH
 JR NZ,SHOW_RUN_DONE
 LD HL,MSG_REFUSED
 CALL K_PUTS
 LD A,(IX+RI_STEP)
 CALL K_PUTC
 LD HL,MSG_CODE
 CALL K_PUTS
 LD L,(IX+RI_CODE)
 LD H,0
 CALL K_PUTDEC
 LD A,13
 JP K_PUTC
SHOW_RUN_DONE:
 LD HL,MSG_LASTRUN
 CALL K_PUTS
 LD A,(IX+RI_REASON)
 CP 4
 JR C,SHOW_RUN_REASON
 LD A,4
SHOW_RUN_REASON:
 ADD A,A
 LD E,A
 LD D,0
 LD HL,REASONS
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL K_PUTS
 LD HL,MSG_CLOSED
 CALL K_PUTS
 LD L,(IX+RI_CLOSED)
 LD H,0
 CALL K_PUTDEC
 LD C,(IX+RI_FLAGS)
 LD HL,FLAGWORDS
 LD B,8
SHOW_RUN_FLAG:
 SRL C
 JR NC,SHOW_RUN_NOFLAG
 PUSH HL
 PUSH BC
 LD A,' '
 CALL K_PUTC
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL K_PUTS
 POP BC
 POP HL
SHOW_RUN_NOFLAG:
 INC HL
 INC HL
 DJNZ SHOW_RUN_FLAG
 LD A,(IX+RI_TEXTLOST)
 OR A
 JR Z,SHOW_RUN_END
 LD HL,MSG_TEXTLOST
 CALL K_PUTS
SHOW_RUN_END:
 LD A,13
 JP K_PUTC

; "Text: <first line>"
SHOW_TEXT:
 LD HL,MSG_TEXT
 CALL K_PUTS
 LD DE,TEXTBUF
 LD BC,70
 CALL K_TEXTCOPY
 LD HL,TEXTBUF
SHOW_TEXT_NEXT:
 LD A,B
 OR C
 JR Z,SHOW_TEXT_END
 LD A,(HL)
 CP 13
 JR Z,SHOW_TEXT_END
 CALL K_PUTC
 INC HL
 DEC BC
 JR SHOW_TEXT_NEXT
SHOW_TEXT_END:
 LD A,13
 JP K_PUTC

MSG_NORUN:    DB "Last run: none",13,0
MSG_REFUSED:  DB "Run refused at step ",0
MSG_LASTRUN:  DB "Last run: ",0
MSG_CLOSED:   DB ", files closed ",0
MSG_TEXT:     DB "Text: ",0
MSG_TEXTLOST: DB " TEXT-LOST",0
REASONS:      DW RS_END,RS_STOP,RS_BREAK,RS_FRAME,RS_OTHER
RS_END:       DB "END",0
RS_STOP:      DB "STOP",0
RS_BREAK:     DB "BREAK",0
RS_FRAME:     DB "FRAME-OVERFLOW",0
RS_OTHER:     DB "?",0
FLAGWORDS:    DW FW0,FW1,FW2,FW3,FW4,FW5,FW6,FW7
FW0: DB "GATE-RESTORED",0
FW1: DB "RES-RELOADED",0
FW2: DB "DEMO-RELOADED",0
FW3: DB "TEXT-RELOADED",0
FW4: DB "STACK-GUARD",0
FW5: DB "FILE-UNTRACKED",0
FW6: DB "CLOSE-ERROR",0
FW7: DB "SESSION-NOT-SAVED",0

; ---------------------------------------------------------------------------
; Speed test: 64K write, then 8K / 24K / 64K / 1M reads, at 3.5MHz and 28MHz.
; Frames are counted by the gate's IM2 handler only inside timed calls.
; ---------------------------------------------------------------------------
SPEED:
 CALL K_CLS
 LD HL,MSG_SPEED
 CALL K_PUTS
 CALL K_REFRESH
 LD L,A
 LD H,0
 CALL K_PUTDEC
 LD HL,MSG_HZ
 CALL K_PUTS
 CALL K_GETSPEED
 LD (OLD_SPEED),A
 XOR A
 CALL SPEED_AT
 LD A,3
 CALL SPEED_AT
 LD A,(OLD_SPEED)
 CALL K_SETSPEED
 XOR A
 CALL K_TIMED
 LD HL,MSG_DONE
 CALL K_PUTS
 CALL K_GETKEY
 JP DEMO_MAIN

; A = speed setting. Prints one block of results. Errors end the block.
SPEED_AT:
 LD (CUR_SPEED),A
 XOR A
 LD (CREATED),A
 LD A,(CUR_SPEED)
 CALL K_SETSPEED
 LD HL,MSG_CPU
 CALL K_PUTS
 LD A,(CUR_SPEED)
 ADD A,A
 LD E,A
 LD D,0
 LD HL,SPEED_NAMES
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL K_PUTS
 ; pattern data in the scratch page
 LD E,PG_DATA
 LD A,055H
 CALL K_PAGEFILL
 ; --- write 64K ---
 LD A,'W'
 LD (STEP),A
 LD HL,FNAME
 LD B,FA_CREATE_NEW
 CALL K_FOPEN
 JP C,SPEED_ERR
 LD (HANDLE),A
 LD A,1                 ; only a file created here is deleted later
 LD (CREATED),A
 LD A,1
 CALL K_TIMED
 CALL K_FRAMESRESET
 LD B,8
SPEED_W:
 PUSH BC
 CALL CHUNK_WRITE
 POP BC
 JP C,SPEED_ERR_CLOSE
 DJNZ SPEED_W
 LD HL,MSG_W64
 CALL SHOW
 XOR A
 CALL K_TIMED
 LD A,(HANDLE)
 CALL K_FCLOSE
 JP C,SPEED_ERR
 ; --- reopen for reading ---
 LD A,'O'
 LD (STEP),A
 LD HL,FNAME
 LD B,FA_READ
 CALL K_FOPEN
 JP C,SPEED_ERR
 LD (HANDLE),A
 LD A,1
 CALL K_TIMED
 LD A,'R'
 LD (STEP),A
 ; 8K
 CALL K_FRAMESRESET
 CALL CHUNK_READ
 JP C,SPEED_ERR_CLOSE
 LD HL,MSG_R8
 CALL SHOW
 ; 24K
 CALL REWIND
 JP C,SPEED_ERR_CLOSE
 CALL K_FRAMESRESET
 LD B,3
 CALL READ_N
 JP C,SPEED_ERR_CLOSE
 LD HL,MSG_R24
 CALL SHOW
 ; 64K
 CALL REWIND
 JP C,SPEED_ERR_CLOSE
 CALL K_FRAMESRESET
 LD B,8
 CALL READ_N
 JP C,SPEED_ERR_CLOSE
 LD HL,MSG_R64
 CALL SHOW
 ; 1M = 16 x 64K
 CALL K_FRAMESRESET
 LD B,16
SPEED_1M:
 PUSH BC
 CALL REWIND
 JR C,SPEED_1M_ERR
 LD B,8
 CALL READ_N
SPEED_1M_ERR:
 POP BC
 JP C,SPEED_ERR_CLOSE
 DJNZ SPEED_1M
 LD HL,MSG_R1M
 CALL SHOW
 XOR A
 CALL K_TIMED
 LD A,(HANDLE)
 CALL K_FCLOSE
 JP REMOVE_CREATED

; B = number of 8K reads.
READ_N:
 PUSH BC
 CALL CHUNK_READ
 POP BC
 RET C
 DJNZ READ_N
 RET
CHUNK_READ:
 LD A,(HANDLE)
 LD E,PG_DATA
 LD HL,0
 LD BC,02000H
 CALL K_FREAD
 RET C
 JR CHUNK_CHECK
CHUNK_WRITE:
 LD A,(HANDLE)
 LD E,PG_DATA
 LD HL,0
 LD BC,02000H
 CALL K_FWRITE
 RET C
CHUNK_CHECK:
 LD A,B                 ; a short transfer is an error
 CP 020H
 JR NZ,CHUNK_SHORT
 LD A,C
 OR A
 RET Z
CHUNK_SHORT:
 LD A,0FCH
 SCF
 RET
REWIND:
 LD A,(HANDLE)
 LD BC,0
 LD DE,0
 JP K_FSEEK

; HL = label. Prints "label: n frames".
SHOW:
 CALL K_PUTS
 CALL K_FRAMES
 CALL K_PUTDEC
 LD HL,MSG_FRAMES
 CALL K_PUTS
 LD A,13
 JP K_PUTC

SPEED_ERR_CLOSE:
 PUSH AF
 XOR A
 CALL K_TIMED
 LD A,(HANDLE)
 CALL K_FCLOSE
 POP AF
SPEED_ERR:
 PUSH AF
 XOR A
 CALL K_TIMED
 CALL REMOVE_CREATED
 LD HL,MSG_ERR
 CALL K_PUTS
 LD A,(STEP)
 CALL K_PUTC
 LD HL,MSG_CODE
 CALL K_PUTS
 POP AF
 LD L,A
 LD H,0
 CALL K_PUTDEC
 LD A,13
 JP K_PUTC

; Delete SLIDESPD.TMP only when this run created it.
REMOVE_CREATED:
 LD A,(CREATED)
 OR A
 RET Z
 XOR A
 LD (CREATED),A
 LD HL,FNAME
 JP K_FUNLINK

MSG_SPEED: DB "SD speed test (creates and removes SLIDESPD.TMP in the current directory;",13
           DB "an existing file of that name is left untouched and the test stops)",13
           DB "Video refresh ",0
MSG_HZ:    DB " Hz. Frames are counted only during NextZXOS calls.",13,0
MSG_CPU:   DB 13,"CPU ",0
SPEED_NAMES: DW SPD0,SPD1,SPD2,SPD3
SPD0: DB "3.5MHz",13,0
SPD1: DB "7MHz",13,0
SPD2: DB "14MHz",13,0
SPD3: DB "28MHz",13,0
MSG_W64:  DB " write 64K (8 x 8K): ",0
MSG_R8:   DB " read 8K:            ",0
MSG_R24:  DB " read 24K (3 x 8K):  ",0
MSG_R64:  DB " read 64K (8 x 8K):  ",0
MSG_R1M:  DB " read 1M (128 x 8K): ",0
MSG_ERR:  DB " ERROR at step ",0
MSG_CODE: DB " code ",0
MSG_DONE: DB 13,"Done. Press a key.",13,0
FNAME:    DB "SLIDESPD.TMP",0

 ; ---------------------------------------------------------------------------
; Page map: what NextZXOS hands out (IDE_BANK, ZX memory, 8K pages). Every
; page that is not the IDE's is reserved and at once freed again: '.' it
; could be reserved (free), '#' refused, 'I' the IDE's, '!' reserved but the
; free failed, 'U' the user's (reserved by the IDE, docs/pages.md; with
; CONST __RAM2MB in the last compile also 56-185 when free). 64 pages a line.
; ---------------------------------------------------------------------------
DEMO_PAGES:
 CALL K_CLS
 LD HL,MSG_PTOTAL
 CALL K_PUTS
 LD L,0                         ; rc_bank_total
 CALL K_BANK
 JP NC,PAGES_FAIL
 LD A,E
 LD (PG_TOTAL),A
 CALL PUTDEC_A
 LD HL,MSG_PAVAIL
 CALL K_PUTS
 LD L,4                         ; rc_bank_available
 CALL K_BANK
 JP NC,PAGES_FAIL
 LD A,E
 CALL PUTDEC_A
 LD HL,MSG_PIDE                 ; the IDE's: lowest and highest
 CALL K_PUTS
 LD BC,PG_COUNT*256+0FFH        ; B = pages, C = lowest
 LD D,0                         ; D = highest
 LD E,0
PAGES_IDE:
 PUSH DE
 CALL K_PAGEPHYS
 POP DE
 CP C
 JR NC,PAGES_IDE_LO
 LD C,A
PAGES_IDE_LO:
 CP D
 JR C,PAGES_IDE_HI
 LD D,A
PAGES_IDE_HI:
 INC E
 DJNZ PAGES_IDE
 LD A,C
 CALL PUTDEC_A
 LD A,'-'
 CALL K_PUTC
 LD A,D
 CALL PUTDEC_A
 LD HL,MSG_PIDE2
 CALL K_PUTS
 LD HL,PG_COUNT
 CALL K_PUTDEC
 LD HL,MSG_PL2                  ; Layer 2: NextReg 12H, 13H (16K banks)
 CALL K_PUTS
 LD A,012H
 CALL PAGES_REG
 LD A,'/'
 CALL K_PUTC
 LD A,013H
 CALL PAGES_REG
 LD HL,MSG_PLEGEND
 CALL K_PUTS
 XOR A
 LD (PG_REFUSED),A
 CALL K_IDEBLOCK
 LD DE,IDE_WIDE
 ADD HL,DE
 LD A,(HL)
 LD (PG_WIDE),A
 LD C,0                         ; C = page
PAGES_NEXT:
 LD A,C
 AND 63
 JR NZ,PAGES_ONE
 LD A,13
 CALL K_PUTC
 LD A,C                         ; the line's first page, in 3 columns
 CP 100
 CALL C,PAGES_SPACE
 CP 10
 CALL C,PAGES_SPACE
 CALL PUTDEC_A
 CALL PAGES_SPACE
PAGES_ONE:
 CALL PAGES_ISIDE
 LD A,'I'
 JR Z,PAGES_PUT
 LD A,C
 CP PG_USER_FIRST
 JR C,PAGES_TRY
 CP PG_USER_LAST+1
 LD A,'U'
 JR C,PAGES_PUT
PAGES_TRY:
 PUSH BC
 LD E,C
 LD L,2                         ; rc_bank_reserve
 CALL K_BANK
 POP BC
 JR C,PAGES_FREE
 LD (PG_REFUSED),A              ; the last refusal's code
 LD A,'#'
 JR PAGES_PUT
PAGES_FREE:
 PUSH BC
 LD E,C
 LD L,3                         ; rc_bank_free
 CALL K_BANK
 POP BC
 LD A,'!'
 JR NC,PAGES_PUT
 LD A,(PG_WIDE)                 ; free: the user's for a 2MB program?
 OR A
 JR Z,PAGES_DOT
 LD A,C
 CP PG_WIDE_FIRST
 JR C,PAGES_DOT
 CP PG_WIDE_LAST+1
 LD A,'U'
 JR C,PAGES_PUT
PAGES_DOT:
 LD A,'.'
PAGES_PUT:
 CALL K_PUTC
 INC C
 LD A,(PG_TOTAL)
 CP C
 JR NZ,PAGES_NEXT
 LD HL,MSG_PCODE
 CALL K_PUTS
 LD A,(PG_REFUSED)
 CALL PUTDEC_A
 LD HL,MSG_PAVAIL2
 CALL K_PUTS
 LD L,4
 CALL K_BANK
 JR NC,PAGES_FAIL
 LD A,E
 CALL PUTDEC_A
 JR PAGES_DONE
PAGES_FAIL:
 PUSH AF
 LD HL,MSG_CODE
 CALL K_PUTS
 POP AF
 CALL PUTDEC_A
PAGES_DONE:
 LD HL,MSG_DONE
 CALL K_PUTS
 CALL K_GETKEY
 JP DEMO_MAIN
; C = page -> Z when it is one of the IDE's. Keeps BC.
PAGES_ISIDE:
 PUSH BC
 LD D,C
 LD B,PG_COUNT
 LD E,0
PAGES_ISIDE_NEXT:
 PUSH DE
 CALL K_PAGEPHYS
 POP DE
 CP D
 JR Z,PAGES_ISIDE_END
 INC E
 DJNZ PAGES_ISIDE_NEXT
 OR 1                           ; NZ: not the IDE's
PAGES_ISIDE_END:
 POP BC
 RET
; A = Next register: its value in decimal.
PAGES_REG:
 PUSH BC
 LD BC,0243BH
 OUT (C),A
 INC B
 IN A,(C)
 POP BC
 JR PUTDEC_A
PAGES_SPACE:
 PUSH AF
 LD A,' '
 CALL K_PUTC
 POP AF
 RET
PUTDEC_A:
 PUSH HL
 LD L,A
 LD H,0
 CALL K_PUTDEC
 POP HL
 RET

MSG_PTOTAL:   DB "8K pages of ZX memory (IDE_BANK): total ",0
MSG_PAVAIL:   DB ", available ",0
MSG_PIDE:     DB 13,"The IDE's pages: ",0
MSG_PIDE2:    DB ", ",0
MSG_PL2:      DB 13,"Layer 2 16K banks (NextReg 12H/13H): ",0
MSG_PLEGEND:  DB 13,"Reserved and freed again: . free  # refused  I the IDE's  U the user's  ! kept",0
MSG_PCODE:    DB 13,"Last refusal code: ",0
MSG_PAVAIL2:  DB ". Available after the map: ",0

PG_TOTAL:  DB 0
PG_REFUSED: DB 0
PG_WIDE:   DB 0
OLD_SPEED: DB 0
CUR_SPEED: DB 0
HANDLE:    DB 0
CREATED:   DB 0
STEP:      DB 0
TEXTBUF:   DS 70
DEMO_END:
 DS 0A000H-$
 END
