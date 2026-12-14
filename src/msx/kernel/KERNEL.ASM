; SLANG for MSX-DOS 2 / Nextor - the kernel of the command-line compiler
; (host msx): SLANG.COM itself, 0100H its entry. The jump table has the
; Next's numbering (src/kapi.inc); an entry this kernel does not have, or
; another host's, answers "not here" (K_UNSUPPORTED). docs/msx.md.
;
;   SLANG [/M] NAME[.EXT]   compiles NAME.EXT (NAME.SL when no extension is
;                           given) into NAME.COM in the same folder; /M also
;                           writes the map, NAME.MAP.
;
; It starts: MSX-DOS 2 or later, the BDOS entry high enough, the mapper
; support; the command line; SLANG.DAT (the compiler's pages, its helper CMX
; and the runtime library) from PROGRAM's folder into the storage (mapper
; segments, STORE.ASM); the source into PG_TEXT; then the compiler, which
; comes back through K_RUNCOMP (IDE_HOME = COMP_KERNEL): K_FINISH writes
; NAME.COM and ends with _TERM 0, or says why not and ends with _TERM 1.
; Whatever way it ends (_TERM, an abort), K_CLEANUP has given the segments
; back, put page 2 as it was and removed a NAME.COM half written.

 INCLUDE "layout.inc"
 INCLUDE "edsize.inc"           ; K_COMPX_LEN (written by tools/build.py)

 ORG K_BASE
 JP K_COLD              ; 0100 the COM's entry
 JP K_PUTC              ; 0103 K_PUTC
 JP K_PUTS              ; 0106 K_PUTS
 JP K_UNSUPPORTED       ; 0109 K_LOCATE
 JP K_CLS               ; 010C K_CLS
 JP K_GETKEY            ; 010F K_GETKEY
 JP K_FOPEN             ; 0112 K_FOPEN
 JP K_FCLOSE            ; 0115 K_FCLOSE
 JP K_FREAD             ; 0118 K_FREAD
 JP K_FWRITE            ; 011B K_FWRITE
 JP K_UNSUPPORTED       ; 011E K_FSEEK
 JP K_UNSUPPORTED       ; 0121 K_FUNLINK
 JP K_PAGEFILL          ; 0124 K_PAGEFILL
 JP K_RUNCOMP           ; 0127 K_RUNCOMP
 JP K_EXIT              ; 012A K_EXIT
 JP K_UNSUPPORTED       ; 012D K_FRAMES
 JP K_UNSUPPORTED       ; 0130 K_SETSPEED
 JP K_PUTDEC            ; 0133 K_PUTDEC
 JP K_UNSUPPORTED       ; 0136 K_TIMED
 JP K_UNSUPPORTED       ; 0139 K_GETSPEED
 JP K_UNSUPPORTED       ; 013C K_REFRESH
 JP K_UNSUPPORTED       ; 013F K_LASTMETHOD
 JP K_UNSUPPORTED       ; 0142 K_FRAMESRESET
 JP K_UNSUPPORTED       ; 0145 K_LOADFRAMES
 JP K_UNSUPPORTED       ; 0148 K_RUNUSER
 JP K_UNSUPPORTED       ; 014B (the X1's K_RETURN)
 JP K_LASTRUN           ; 014E K_LASTRUN
 JP K_TEXTCOPY          ; 0151 K_TEXTCOPY
 JP K_UNSUPPORTED       ; 0154 K_SESSION
 JP K_UNSUPPORTED       ; 0157 K_PAGEPHYS
 JP K_UNSUPPORTED       ; 015A K_TEXTLOAD (the kernel's own: T_LOAD)
 JP K_UNSUPPORTED       ; 015D K_RUNIMAGE (never a run here)
 DS K_BASE+060H-$
 DB "SLK0"              ; 0160 the kernel's mark (as the Next's)
 JP K_FSYNC             ; 0164 K_FSYNC
 JP K_IDEBLOCK          ; 0167 K_IDEBLOCK
 JP K_UNSUPPORTED       ; 016A K_SHOWUSER
 JP K_SETTEXTLEN        ; 016D K_SETTEXTLEN
 JP K_UNSUPPORTED       ; 0170 K_FRENAME
 JP K_UNSUPPORTED       ; 0173 K_OPENDIR
 JP K_UNSUPPORTED       ; 0176 K_READDIR
 JP K_UNSUPPORTED       ; 0179 K_CHDIR
 JP K_UNSUPPORTED       ; 017C K_GETCWD
 JP K_UNSUPPORTED       ; 017F K_BANK
 JP K_UNSUPPORTED       ; 0182 K_SETRAW
 JP K_UNSUPPORTED       ; 0185 K_WIDEHOLD
 JP K_UNSUPPORTED       ; 0188 K_WIDEFREE
 JP K_UNSUPPORTED       ; 018B K_SCANKEY
 JP K_HOSTINFO          ; 018E K_HOSTINFO
 JP K_SREAD             ; 0191 K_SREAD
 JP K_SWRITE            ; 0194 K_SWRITE
 JP K_SPEEK             ; 0197 K_SPEEK
 JP K_SPOKE             ; 019A K_SPOKE
 JP K_SPEEKW            ; 019D K_SPEEKW
 JP K_SPOKEW            ; 01A0 K_SPOKEW
 JP K_UNSUPPORTED       ; 01A3 K_SCOPY
 JP K_SMAP              ; 01A6 K_SMAP
 JP K_SFLUSH            ; 01A9 K_SFLUSH
 JP K_UNSUPPORTED       ; 01AC K_PRESENT
 JP K_UNSUPPORTED       ; 01AF K_SCRADDR
K_TABLE_END:

; Not here: CF = 1, A = 0FFH.
K_UNSUPPORTED:
 LD A,0FFH
 SCF
 RET

 INCLUDE "CONSOLE.ASM"
 INCLUDE "STORE.ASM"
 INCLUDE "FILE.ASM"
 INCLUDE "DAT.ASM"
 INCLUDE "ARGS.ASM"

; ---------------------------------------------------------------------------
; The start.
K_COLD:                         ; (on DOS's stack, at the TPA's top, until the
 LD B,0                         ;  TPA is known to reach K_STACK_TOP)
 LD C,6FH                       ; _DOSVER (MSX-DOS 1 leaves B as it is)
 CALL BDOS
 LD A,B
 CP 2
 JR NC,K_COLD_DOS2
 LD DE,K_MSG_DOS1               ; (MSX-DOS 1: no _TERM; its message call)
 LD C,09H
 CALL BDOS
 JP 0
K_COLD_DOS2:
 LD HL,(00006H)                 ; the BDOS entry: the top of the TPA
 LD DE,TPA_MIN
 OR A
 SBC HL,DE
 JR NC,K_COLD_TPA
 LD DE,K_MSG_TPA
 LD C,09H
 CALL BDOS
 LD B,1
 LD C,62H                       ; _TERM 1
 JP BDOS
K_COLD_TPA:
 LD SP,K_STACK_TOP
 LD DE,K_ABORTED                ; _DEFAB: K_CLEANUP on any end
 LD C,63H
 CALL K_DOS
 CALL S_INIT                    ; the mapper support (or K_FAIL)
 CALL A_PARSE                   ; the command line (or K_FAIL)
 CALL D_LOAD                    ; SLANG.DAT into the storage (or K_FAIL)
 CALL T_LOAD                    ; the source into PG_TEXT (or K_FAIL)
 LD HL,K_IDEBLK                 ; the hand-over block: a compile only, back
 LD B,IDE_SIZE                  ;  here at its end
K_COLD_CLEAR:
 LD (HL),0
 INC HL
 DJNZ K_COLD_CLEAR
 LD A,COMP_KERNEL
 LD (K_IDEBLK+IDE_HOME),A
 LD A,IDE_COMPILEONLY
 LD (K_IDEBLK+IDE_MODE),A
 LD A,(A_MAPWANT)
 OR A
 JR Z,K_COLD_GO
 LD HL,A_MAPBASE                ; NAME.MAP (K_FOPEN puts the source's folder before it)
 LD DE,K_IDEBLK+IDE_MAPNAME
 LD BC,64
 LDIR
K_COLD_GO:
 LD A,COMP_COMPILER
 LD B,METHOD_BANK
 ; (on into K_RUNCOMP)

; A = component, B = method: the compiler (COMP_COMPILER: its first two pages
; and CMX from the storage, their marks checked, then to it), or back to the
; kernel (COMP_KERNEL, the compiler's IDE_HOME: K_FINISH). Never returns.
K_RUNCOMP:
 LD SP,K_STACK_TOP
 CP COMP_COMPILER
 JP NZ,K_FINISH
 LD A,PG_COMP1                  ; the front end at OVL_BASE (CV_OVL: PG_COMP1)
 LD HL,0
 LD DE,OVL_BASE
 LD BC,02000H
 CALL K_SREAD
 JR C,K_RUNCOMP_BAD
 LD A,PG_COMPX                  ; CMX, all of it: its end mark (X_ENDMARK)
 LD HL,0
 LD DE,CMX_BASE
 LD BC,K_COMPX_LEN
 CALL K_SREAD
 JR C,K_RUNCOMP_BAD
 LD HL,CMX_BASE+K_COMPX_LEN-4
 LD DE,K_CMXMARK
 LD B,4
 CALL K_SAME
 JR NZ,K_RUNCOMP_BAD
 LD A,PG_COMP0                  ; the resident page: JP, then "SLC0"
 LD HL,0
 LD DE,COMP_BASE
 LD BC,02000H
 CALL K_SREAD
 JR C,K_RUNCOMP_BAD
 LD HL,COMP_BASE+3
 LD DE,K_COMPMARK
 LD B,4
 CALL K_SAME
 JR NZ,K_RUNCOMP_BAD
 LD A,(COMP_BASE)
 CP 0C3H
 JR NZ,K_RUNCOMP_BAD
 LD A,0FFH                      ; the window: nothing in it yet
 LD (S_WINPAGE),A
 JP COMP_BASE
K_RUNCOMP_BAD:
 LD HL,K_MSG_DAMAGED
 JP K_FAIL

; HL, DE = B bytes -> Z: the same.
K_SAME:
 LD A,(DE)
 CP (HL)
 RET NZ
 INC HL
 INC DE
 DJNZ K_SAME
 RET

; The compiler is done (K_RUNCOMP to IDE_HOME). Compiled: NAME.COM is the
; output from 0100H to IDE_CODEEND (PG_OUT0 on), written whole or removed;
; else the count of errors (the compiler printed them).
K_FINISH:
 LD A,(K_IDEBLK+IDE_RESULT)
 CP IR_OK
 JR Z,K_FINISH_OK
 CP IR_ERRORS
 LD HL,K_MSG_FAILED
 JP NZ,K_FAIL
 LD HL,K_MSG_FAILEDN
 CALL K_PUTS
 LD A,(K_IDEBLK+IDE_ERRORS)
 LD L,A
 LD H,0
 CALL K_PUTDEC
 LD HL,K_MSG_ERRORS
 CALL K_PUTS
 JP K_END1
K_FINISH_OK:
 LD HL,(K_IDEBLK+IDE_PC)        ; a COM starts at 0100H
 LD DE,00100H
 OR A
 SBC HL,DE
 LD HL,K_MSG_ORG
 JP NZ,K_FAIL
 LD HL,(K_IDEBLK+IDE_CODEEND)
 OR A
 SBC HL,DE
 LD HL,K_MSG_EMPTY
 JP Z,K_FAIL
 JP C,K_FAIL
 LD A,(F_COMHIT)                ; a file read was named NAME.COM: not
 OR A                           ;  written (it could be that file)
 JR Z,K_FINISH_WRITE
 LD HL,A_OUT
 CALL K_PUTS
 LD HL,K_MSG_COMREAD
 CALL K_PUTS
 JP K_END1
K_FINISH_WRITE:
 CALL F_WRITEOUT                ; NAME.COM (CF: removed, A = DOS's error)
 JR NC,K_FINISH_SAY
 PUSH AF
 LD HL,A_OUT
 CALL K_PUTS
 LD HL,K_MSG_NOTWRITTEN
 CALL K_PUTS
 POP AF
 CALL K_PUTHEX2
 LD HL,K_MSG_CLOSE
 CALL K_PUTS
 JP K_END1
K_FINISH_SAY:                   ; "NAME.COM: n bytes (0100H-xxxxH)"
 LD HL,A_OUT
 CALL K_PUTS
 LD HL,K_MSG_COLON
 CALL K_PUTS
 LD HL,(K_IDEBLK+IDE_CODEEND)
 LD DE,00100H
 OR A
 SBC HL,DE
 CALL K_PUTDEC
 LD HL,K_MSG_BYTES
 CALL K_PUTS
 LD HL,(K_IDEBLK+IDE_CODEEND)
 DEC HL
 CALL K_PUTHEX4
 LD HL,K_MSG_HEND
 CALL K_PUTS
 ; (on into K_EXIT)

; The end, all well: _TERM 0.
K_EXIT:
 LD B,0
 JR K_ENDB
; HL = message: said, then the end with _TERM 1.
K_FAIL:
 LD SP,K_STACK_TOP
 CALL K_PUTS
K_END1:
 LD B,1                         ; (1-31: COMMAND2 adds nothing)
K_ENDB:
 PUSH BC
 CALL K_CLEANUP
 POP BC
 LD C,62H                       ; _TERM
 CALL BDOS
 JP 0                           ; (not reached)

; DOS's abort routine (_DEFAB): called at every end, _TERM's too. A, B: the
; error codes, given back as they came.
K_ABORTED:
 PUSH AF
 PUSH BC
 CALL K_CLEANUP
 POP BC
 POP AF
 RET

; Everything given back, once: a NAME.COM or NAME.MAP half written closed
; and removed, the segments given back, page 2 as DOS gave it.
K_CLEANUP:
 CALL F_DROPOUT
 CALL F_DROPMAP
 JP S_DONE

; -> HL = the IDE hand-over block (IDE_*).
K_IDEBLOCK:
 LD HL,K_IDEBLK
 RET

; -> HL = the host's facts (HI_*).
K_HOSTINFO:
 LD HL,K_HOSTFACTS
 RET

; -> HL = the last run's record: never a run here.
K_LASTRUN:
 LD HL,K_RUNINFO
 RET

K_COMPMARK:     DB "SLC0"
K_CMXMARK:      DB "SLM1"
K_HOSTFACTS:    DB 2,80,24,0     ; HI_HOST 2 (msx), the console's columns and rows, no flags
K_RUNINFO:      DB 0FFH
                DS RI_SIZE-1
K_IDEBLK:       DS IDE_SIZE

K_MSG_DOS1:     DB "SLANG: needs MSX-DOS 2 or Nextor.",13,10,"$"
K_MSG_TPA:      DB "SLANG: not enough memory (the TPA ends too low).",13,10,"$"
K_MSG_DAMAGED:  DB "SLANG: SLANG.DAT is damaged or not of this SLANG.COM.",13,0
K_MSG_FAILED:   DB "Compile failed.",13,0
K_MSG_FAILEDN:  DB "Compile failed: ",0
K_MSG_ERRORS:   DB " error(s).",13,0
K_MSG_ORG:      DB "SLANG: not a COM: ORG is not 0100H.",13,0
K_MSG_EMPTY:    DB "SLANG: no code to write.",13,0
K_MSG_NOTWRITTEN: DB " was not written (error ",0
K_MSG_COMREAD:  DB " was not written: the compile read a file of that name.",13,0
K_MSG_CLOSE:    DB "H).",13,0
K_MSG_COLON:    DB ": ",0
K_MSG_BYTES:    DB " bytes (0100H-",0
K_MSG_HEND:     DB "H)",13,0

K_END:                          ; (tools/build.py: by K_BASE+K_CODE_MAX)
