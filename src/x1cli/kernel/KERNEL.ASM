; SLANG for LSX-Dodgers (X1) - the kernel of the command-line compiler (host
; x1cli): SLANG.COM itself, 0100H its entry. The jump table has the Next's
; numbering (src/kapi.inc); an entry this kernel does not have, or another
; host's, answers "not here" (K_UNSUPPORTED). docs/x1cli.md.
;
;   SLANG [/M] NAME[.EXT]   compiles NAME.EXT (NAME.SL when no extension is
;                           given) into NAME.COM in the same folder; /M also
;                           writes the map, NAME.MAP.
;
; It starts: room below LSX-Dodgers' BDOS, LSX-Dodgers 1.62c or later for
; the X1; the command line; the folders (START.ASM); the storage (the EMM:
; START.ASM S_STORE); SLANG.DAT into the storage and RAM (DAT.ASM); the
; source into PG_TEXT; then the compiler, which comes back through
; K_RUNCOMP (IDE_HOME = COMP_KERNEL): K_FINISH writes NAME.COM, or says why
; not. LSX-Dodgers has no exit code (no _TERM): every end is LSX's warm
; boot (JP 0), after K_EXIT (or K_WBOOT, when LSX's own warm boot comes
; first) has removed a NAME.COM or NAME.MAP half written and put back what
; the start changed (page 0, the drive LSX had, interrupts). The X1 IDE's own parts do the rest, as they are: the storage
; (x1/kernel/EMM.ASM, with this host's pages: host/kpages.inc,
; host/kptraw.inc), the files and folders (x1/kernel/BDOS.ASM, FOLDER.ASM)
; and the text (x1/kernel/TEXT.ASM).

 INCLUDE "layout.inc"
 INCLUDE "edsize.inc"           ; K_COMPX_LEN, K_SLBN (written by tools/build.py)

 ORG K_BASE
 JP K_COLD              ; 0100 the COM's entry
 JP K_PUTC              ; 0103 K_PUTC
 JP K_PUTS              ; 0106 K_PUTS
 JP K_UNSUPPORTED       ; 0109 K_LOCATE
 JP K_CLS               ; 010C K_CLS
 JP K_GETKEY            ; 010F K_GETKEY
 JP C_FOPEN             ; 0112 K_FOPEN (the files read and the map noted)
 JP C_FCLOSE            ; 0115 K_FCLOSE
 JP C_FREAD             ; 0118 K_FREAD (C_LOOK first)
 JP K_FWRITE            ; 011B K_FWRITE
 JP K_FSEEK             ; 011E K_FSEEK
 JP K_FUNLINK           ; 0121 K_FUNLINK
 JP K_PAGEFILL          ; 0124 K_PAGEFILL
 JP K_RUNCOMP           ; 0127 K_RUNCOMP
 JP K_EXIT              ; 012A K_EXIT
 JP K_UNSUPPORTED       ; 012D K_FRAMES
 JP K_UNSUPPORTED       ; 0130 K_SETSPEED
 JP K_PUTDEC            ; 0133 K_PUTDEC
 JP K_UNSUPPORTED       ; 0136 K_TIMED
 JP K_GETSPEED          ; 0139 K_GETSPEED
 JP K_UNSUPPORTED       ; 013C K_REFRESH
 JP K_UNSUPPORTED       ; 013F K_LASTMETHOD
 JP K_UNSUPPORTED       ; 0142 K_FRAMESRESET
 JP K_UNSUPPORTED       ; 0145 K_LOADFRAMES
 JP K_UNSUPPORTED       ; 0148 K_RUNUSER
 JP K_STOPPED           ; 014B K_STOPPED (the compiler's X_SPIN: BREAK)
 JP K_LASTRUN           ; 014E K_LASTRUN
 JP K_TEXTCOPY          ; 0151 K_TEXTCOPY
 JP K_SESSION           ; 0154 K_SESSION
 JP K_UNSUPPORTED       ; 0157 K_PAGEPHYS
 JP K_TEXTLOAD          ; 015A K_TEXTLOAD
 JP K_UNSUPPORTED       ; 015D K_RUNIMAGE (never a run here)
 DS K_BASE+060H-$
 DB "SLK0"              ; 0160 the kernel's mark (as the Next's)
 JP K_FSYNC             ; 0164 K_FSYNC
 JP K_IDEBLOCK          ; 0167 K_IDEBLOCK
 JP K_UNSUPPORTED       ; 016A K_SHOWUSER
 JP K_SETTEXTLEN        ; 016D K_SETTEXTLEN
 JP K_FRENAME           ; 0170 K_FRENAME
 JP K_OPENDIR           ; 0173 K_OPENDIR
 JP K_READDIR           ; 0176 K_READDIR
 JP K_CHDIR             ; 0179 K_CHDIR
 JP K_GETCWD            ; 017C K_GETCWD
 JP K_UNSUPPORTED       ; 017F K_BANK
 JP K_UNSUPPORTED       ; 0182 K_SETRAW
 JP K_UNSUPPORTED       ; 0185 K_WIDEHOLD
 JP K_UNSUPPORTED       ; 0188 K_WIDEFREE
 JP K_UNSUPPORTED       ; 018B K_SCANKEY
 JP K_HOSTINFO          ; 018E K_HOSTINFO
 JP C_SREAD             ; 0191 K_SREAD (C_LOOK first)
 JP C_SWRITE            ; 0194 K_SWRITE (C_LOOK first)
 JP K_SPEEK             ; 0197 K_SPEEK
 JP K_SPOKE             ; 019A K_SPOKE
 JP K_SPEEKW            ; 019D K_SPEEKW
 JP K_SPOKEW            ; 01A0 K_SPOKEW
 JP K_SCOPY             ; 01A3 K_SCOPY
 JP C_SMAP              ; 01A6 K_SMAP (C_LOOK first)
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
 INCLUDE "x1/kernel/EMM.ASM"
 INCLUDE "x1/kernel/BDOS.ASM"
 INCLUDE "x1/kernel/FOLDER.ASM"
 INCLUDE "x1/kernel/TEXT.ASM"
 INCLUDE "DAT.ASM"
 INCLUDE "ARGS.ASM"
 INCLUDE "START.ASM"

; ---------------------------------------------------------------------------
; The start (on LSX's stack until the TPA is known to reach K_STACK_TOP).
K_COLD:
 LD A,I                         ; P/V = IFF2: were interrupts allowed?
 DI
 LD A,0
 JP PO,K_COLD_DI
 INC A
K_COLD_DI:
 LD (K_IFF),A
 LD HL,(BDOS+1)                 ; the BDOS entry: room for what SLANG.COM
 LD DE,TPA_MIN                  ;  uses below it?
 OR A
 SBC HL,DE
 JR NC,K_COLD_TPA
 LD DE,K_MSG_TPA
 LD C,9
 CALL BDOS
 JP K_END_IFF
K_COLD_TPA:
 LD SP,K_STACK_TOP
 LD HL,0                        ; LSX's page 0, as it was
 LD DE,K_PAGE0
 LD BC,8
 LDIR
 LD HL,00066H
 LD BC,3
 LDIR
 LD HL,K_LOW                    ; the buffers outside the COM: 0 (RAM as
 LD DE,K_LOW+1                  ;  something left it)
 LD BC,K_LOW_END-K_LOW-1
 LD (HL),0
 LDIR
 XOR A
 LD (K_STAGE),A
 LD A,0FFH                      ; nothing in the window, no output file
 LD (WIN_PAGE),A
 LD (F_OUTH),A
 LD (F_MAPH),A
 XOR A
 LD (WIN_DIRTY),A
 CALL S_LSXVER                  ; (LSX-Dodgers 1.62c or later for the X1, or back)
 LD HL,K_WBOOT                  ; LSX's warm boot from now: K_WBOOT's cleanup first
 LD (00001H),HL
 CALL A_PARSE                   ; the command line (or K_FAIL)
 CALL S_PLACES                  ; the folders (or K_FAIL)
 CALL S_STORE                   ; the EMM (or K_FAIL)
 CALL S_DMAPROBE                ; the turbo's DMA for the EMM
 CALL D_LOAD                    ; SLANG.DAT into the storage and RAM
 JP C,K_FAIL
 CALL T_LOAD                    ; the source into PG_TEXT (or K_FAIL)
 LD HL,K_IDEBLK                 ; the hand-over block: a compile only, back
 LD B,IDE_SIZE                  ;  here at its end
K_COLD_CLEAR:
 LD (HL),0
 INC HL
 DJNZ K_COLD_CLEAR
 LD A,COMP_KERNEL
 LD (K_IDEBLK+IDE_HOME),A
 LD A,IDE_COMPILEONLY           ; (the X1 IDE's ESC C: a stand-alone link, what
 LD (K_IDEBLK+IDE_MODE),A       ;  its ESC W writes)
 LD A,(A_MAPWANT)
 OR A
 JR Z,K_COLD_GO
 LD HL,A_MAPBASE                ; NAME.MAP (in the compiler's current folder)
 LD DE,K_IDEBLK+IDE_MAPNAME
 LD BC,64
 LDIR
K_COLD_GO:
 LD A,COMP_COMPILER
 LD B,METHOD_BANK
 ; (on into K_RUNCOMP)

; A = component, B = method: the compiler (COMP_COMPILER), or back to the
; kernel (COMP_KERNEL, the compiler's IDE_HOME: K_FINISH). The compiler: its
; front end from the storage to OVL_BASE; its resident page and CX1 are in
; RAM from SLANG.DAT (D_LOAD), and are read from it again when the compiler
; starts a second time (WORK after the code: host/chost_failed.inc), as the
; IDE reads them fresh from its storage; then their marks checked, and to it
; with the kernel's stack. Never returns.
K_RUNCOMP:
 DI
 LD SP,K_STACK_TOP
 CP COMP_COMPILER
 JP NZ,K_FINISH
 LD A,(K_RUNS)
 OR A
 JR Z,K_RUNCOMP_FIRST
 CALL C_LOOK                    ; (the second start: BREAK before and after
 CALL D_RAMAGAIN                ;  SLANG.DAT is read again)
 JP C,K_FAIL
 CALL C_LOOK
K_RUNCOMP_FIRST:
 LD HL,K_RUNS
 INC (HL)
 CALL K_SFLUSH
 LD A,0FFH                      ; the window: nothing in it now
 LD (WIN_PAGE),A
 LD A,PG_COMP1                  ; the front end at OVL_BASE (CV_OVL: PG_COMP1)
 LD HL,0
 LD DE,OVL_BASE
 LD BC,02000H
 CALL K_SREAD
 JR C,K_RUNCOMP_BAD
 LD HL,0C000H+K_COMPX_LEN-4     ; CX1, all of it: its end mark (X_ENDMARK)
 LD DE,K_COMPXEND
 LD B,4
 CALL K_SAME
 JR NZ,K_RUNCOMP_BAD
 LD HL,COMP_BASE+3              ; the resident page: JP, then "SLC0"
 LD DE,K_COMPMARK
 LD B,4
 CALL K_SAME
 JR NZ,K_RUNCOMP_BAD
 LD A,(COMP_BASE)
 CP 0C3H
 JP Z,COMP_BASE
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

; DE, HL = B bytes -> Z: the same (the X1 IDE's SW_SAME, which BDOS.ASM
; calls: its swap file's name; never in use here, SW_OWN 0). HL, DE move past
; them.
SW_SAME:
 LD C,0
SW_SAME_NEXT:
 LD A,(DE)
 CP (HL)
 JR Z,SW_SAME_ON
 LD C,1
SW_SAME_ON:
 INC HL
 INC DE
 DJNZ SW_SAME_NEXT
 LD A,C
 OR A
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
 JP K_FAIL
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
 JP K_FAIL
K_FINISH_WRITE:
 CALL F_WRITEOUT                ; NAME.COM (CF: removed, A = the error)
 JR NC,K_FINISH_SAY
 PUSH AF
 LD HL,A_OUT
 CALL K_PUTS
 LD HL,K_MSG_NOTWRITTEN
 CALL K_PUTS
 POP AF
 CALL K_PUTHEX2
 LD HL,K_MSG_CLOSE
 JP K_FAIL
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
 JP K_FAIL                      ; (said: the end as any other)

; NAME.COM (A_COMBASE, in the compiler's current folder) from PG_OUT0's
; 0100H to IDE_CODEEND, a page at a time. NC: written and closed. CF: A =
; the error (FE_*, or FE_IO for a short write), the file removed.
F_WRITEOUT:
 LD HL,A_COMBASE
 LD B,FA_CREATE_TRUNC
 CALL K_FOPEN
 RET C
 LD (F_OUTH),A
 LD HL,00100H
F_WRITEOUT_NEXT:
 LD (F_AT),HL
 LD DE,(K_IDEBLK+IDE_CODEEND)   ; left: the end - here
 EX DE,HL
 OR A
 SBC HL,DE
 JR Z,F_WRITEOUT_DONE
 LD B,H                         ; BC = left
 LD C,L
 LD A,D                         ; the page: PG_OUT0 + here / 8K
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_OUT0
 LD (F_PAGE1),A
 LD A,D                         ; HL = the offset in it
 AND 01FH
 LD H,A
 LD L,E
 PUSH HL                        ; at most to the page's end
 LD DE,02000H
 EX DE,HL
 OR A
 SBC HL,DE                      ; 2000H - offset
 OR A
 SBC HL,BC
 JR NC,F_WRITEOUT_FITS
 ADD HL,BC
 LD B,H
 LD C,L
F_WRITEOUT_FITS:
 POP HL
 LD A,(F_PAGE1)
 LD E,A
 PUSH BC
 LD A,(F_OUTH)
 CALL K_FWRITE
 POP DE                         ; DE = wanted
 JR C,F_WRITEOUT_FAIL
 LD A,B                         ; BC = written: all of it?
 CP D
 JR NZ,F_WRITEOUT_SHORT
 LD A,C
 CP E
 JR NZ,F_WRITEOUT_SHORT
 LD HL,(F_AT)
 ADD HL,DE
 JR F_WRITEOUT_NEXT
F_WRITEOUT_DONE:
 LD A,(F_OUTH)
 CALL K_FSYNC
 JR C,F_WRITEOUT_FAIL
 LD A,(F_OUTH)
 CALL K_FCLOSE
 JR C,F_WRITEOUT_FAIL
 LD A,0FFH                      ; closed: kept
 LD (F_OUTH),A
 OR A
 RET
F_WRITEOUT_SHORT:
 LD A,FE_IO
F_WRITEOUT_FAIL:
 PUSH AF
 CALL F_DROPOUT
 POP AF
 SCF
 RET

; A NAME.COM being written (F_OUTH): closed and removed. Keeps nothing.
F_DROPOUT:
 LD A,(F_OUTH)
 CP 0FFH
 RET Z
 CALL K_FCLOSE
 LD A,0FFH
 LD (F_OUTH),A
 LD HL,A_COMBASE
 JP K_FUNLINK

; A NAME.MAP the compiler made and has not closed (F_MAPH): closed and
; removed. Keeps nothing.
F_DROPMAP:
 LD A,(F_MAPH)
 CP 0FFH
 RET Z
 CALL K_FCLOSE
 LD A,0FFH
 LD (F_MAPH),A
 LD HL,A_MAPBASE
 JP K_FUNLINK

; K_FOPEN for the compiler (HL = name, B = mode -> A = handle; CF: A =
; FE_*): a file read whose name (without its folder; capitals or not) is
; NAME.COM or NAME.MAP is noted (F_COMHIT, IDE_MAPHIT: neither is written
; then; the msx host's); a file it makes is its NAME.MAP, removed if the
; compile ends before it is closed (C_FCLOSE). Keeps BC, DE, HL.
C_FOPEN:
 CALL K_FOPEN
 RET C
 PUSH AF
 LD A,B
 CP FA_READ
 JR NZ,C_FOPEN_MADE
 PUSH BC
 PUSH DE
 PUSH HL
 CALL C_BASE                    ; HL = the name without its folder
 PUSH HL
 LD DE,A_COMBASE
 CALL C_SAMENAME
 JR NZ,C_FOPEN_NOTCOM
 LD A,1
 LD (F_COMHIT),A
C_FOPEN_NOTCOM:
 POP HL
 LD DE,A_MAPBASE
 CALL C_SAMENAME
 JR NZ,C_FOPEN_NOTMAP
 LD A,1
 LD (K_IDEBLK+IDE_MAPHIT),A
C_FOPEN_NOTMAP:
 POP HL
 POP DE
 POP BC
 POP AF
 OR A
 RET
C_FOPEN_MADE:
 POP AF
 LD (F_MAPH),A
 OR A
 RET

; K_FREAD, K_SREAD, K_SWRITE, K_SMAP for the compiler: BREAK is looked at
; first (C_LOOK), then the kernel's entry. The compiler's X_SPIN looks
; before a block, a FLOAT operation and each 256th byte put out; between
; those, it can read a big #INCLUDE file a page at a time, or copy 8K
; overlays and pages between RAM and the EMM, a tenth of a second each by
; the CPU. Each keeps the registers its kernel entry keeps.
C_FREAD:
 CALL C_LOOK
 JP K_FREAD
C_SREAD:
 CALL C_LOOK
 JP K_SREAD
C_SWRITE:
 CALL C_LOOK
 JP K_SWRITE
C_SMAP:
 CALL C_LOOK
 JP K_SMAP

; SHIFT+BREAK held (1A01H bit 0 low, as the compiler's X_SPIN reads it):
; K_STOPPED; not while the compiler writes NAME.MAP (F_MAPH: a stop then
; would leave half of it, and an older one is gone already). Keeps every
; register and the flags.
C_LOOK:
 PUSH AF
 LD A,(F_MAPH)
 INC A
 JR NZ,C_LOOK_NOT
 PUSH BC
 LD BC,PPI_B
 IN A,(C)
 POP BC
 RRCA
 JP NC,K_STOPPED
C_LOOK_NOT:
 POP AF
 RET

; K_FCLOSE for the compiler: the map is no longer half written once its
; close has come back (well or not). Keeps BC, DE, HL; A, CF as K_FCLOSE.
C_FCLOSE:
 LD (C_HANDLE),A
 CALL K_FCLOSE
 PUSH AF
 PUSH HL
 LD HL,F_MAPH
 LD A,(C_HANDLE)
 CP (HL)
 JR NZ,C_FCLOSE_END
 LD (HL),0FFH
C_FCLOSE_END:
 POP HL
 POP AF
 RET

; HL = a name -> HL = its part after the last "\", "/" or ":". DE: not kept.
C_BASE:
 LD D,H
 LD E,L
C_BASE_NEXT:
 LD A,(HL)
 OR A
 JR Z,C_BASE_END
 INC HL
 CP 05CH
 JR Z,C_BASE_SEP
 CP '/'
 JR Z,C_BASE_SEP
 CP ':'
 JR NZ,C_BASE_NEXT
C_BASE_SEP:
 LD D,H
 LD E,L
 JR C_BASE_NEXT
C_BASE_END:
 EX DE,HL
 RET

; HL, DE = two names (NUL at the end) -> Z: the same, capitals or not.
C_SAMENAME:
 LD A,(DE)
 CALL C_UPPER
 LD C,A
 LD A,(HL)
 CALL C_UPPER
 CP C
 RET NZ
 OR A
 RET Z
 INC HL
 INC DE
 JR C_SAMENAME
C_UPPER:
 CP 'a'
 RET C
 CP 'z'+1
 RET NC
 SUB 020H
 RET

; ---------------------------------------------------------------------------
; The compile stopped by BREAK (the compiler's X_SPIN, C_LOOK): what it was
; writing removed (nothing yet: see host/chost_text.inc), the keys LSX took
; while it was held thrown away (not left for LSX's prompt), the end. Nothing
; is said: LSX's own BREAK would end any console output with its warm boot
; at once (CSCP), so a stop is only LSX's prompt again (manual-x1).
K_STOPPED:
 DI
 LD SP,K_STACK_TOP
 CALL K_CLEANUP
 LD B,32
K_STOPPED_KEYS:
 PUSH BC
 LD C,6
 LD E,0FFH
 CALL BDOS
 DI
 POP BC
 OR A
 JR Z,K_EXIT
 DJNZ K_STOPPED_KEYS
 JR K_EXIT

; HL = message: said, then the end.
K_FAIL:
 DI
 LD SP,K_STACK_TOP
 CALL K_PUTS
 ; (on into K_EXIT)

; The end (the compiler's K_EXIT too): what the start changed put back, then
; LSX's warm boot.
K_EXIT:
 DI
 LD SP,K_STACK_TOP
 LD HL,K_WBSEEN                 ; (a warm boot from now: straight out)
 LD (HL),1
 CALL K_CLEANUP
 CALL K_DRIVEBACK
K_END_RESTORE:
 LD HL,K_PAGE0                  ; LSX's page 0 as it was (its warm boot)
 LD DE,0
 LD BC,8
 LDIR
 LD DE,00066H
 LD BC,3
 LDIR
K_END_IFF:
 LD A,(K_IFF)
 OR A
 JR Z,K_END_GO
 EI
K_END_GO:
 JP 0

; DE = '$'-terminated message (0: none): the IDE's K_ABORT, which the
; X1 kernel's parts call (K_HOME: never here). Said, the end.
K_ABORT:
 DI
 LD SP,K_STACK_TOP
 LD A,D
 OR E
 JR Z,K_EXIT
 LD C,9
 CALL BDOS
 JR K_EXIT

; LSX's warm boot while SLANG.COM runs (LSX's CTRL+C at a console output, a
; disk it could not write: LSX's "Error!"): what the start changed put back
; (the first time; a warm boot in that: straight out), then LSX's.
K_WBOOT:
 DI
 LD SP,K_STACK_TOP
 LD HL,K_WBSEEN
 LD A,(HL)
 LD (HL),1
 OR A
 JR NZ,K_END_RESTORE
 CALL K_CLEANUP
 CALL K_DRIVEBACK
 JR K_END_RESTORE

; A NAME.COM or NAME.MAP half written: closed and removed, once.
K_CLEANUP:
 CALL F_DROPOUT
 JP F_DROPMAP

; -> HL = the IDE hand-over block (IDE_*).
K_IDEBLOCK:
 LD HL,K_IDEBLK
 RET

; -> HL = the host's facts (HI_*).
K_HOSTINFO:
 LD HL,K_HOSTFACTS
 RET

K_COMPMARK:     DB "SLC0"
K_COMPXEND:     DB "SLX1"
K_HOSTFACTS:    DB 1,80,25,0        ; HI_HOST 1 (as the x1), the console, no flags
SW_OWN:         DB 0                ; (BDOS.ASM: no swap file of the IDE's in use)
K_VERSION:
 INCLUDE "version.inc"
 DS K_VERSION+8-$                   ; (the DAT's header has 8 bytes)

K_MSG_TPA:      DB "SLANG: too much is resident above the TPA.",13,10,"$"
K_MSG_LSXVER:   DB "SLANG: needs LSX-Dodgers 1.62c or later for the X1.",13,0
K_MSG_NOHERE:   DB "SLANG: the current folder could not be read.",13,0
K_MSG_NOSRCDIR: DB "SLANG: the source's folder is not there.",13,0
K_MSG_NOHOME:   DB "SLANG: the folder is not there.",13,10,"$"
K_MSG_NODAT:    DB "SLANG: SLANG.DAT is not in the current folder, ",05CH,"SLANGIDE or the PATH.",13,0
K_MSG_DATVER:   DB "SLANG: SLANG.DAT is of another version.",13,0
K_MSG_DATFORM:  DB "SLANG: SLANG.DAT is not in the right form.",13,0
K_MSG_DATSHORT: DB "SLANG: SLANG.DAT ends too early.",13,0
K_MSG_DATBAD:   DB "SLANG: SLANG.DAT is damaged.",13,0
K_MSG_DAMAGED:  DB "SLANG: SLANG.DAT is damaged or not of this SLANG.COM.",13,0
K_MSG_NOEMM:    DB "SLANG: no EMM. SLANG needs an EMM of 312KB or more.",13
                DB "(SLANGIDE runs on a hard disk without one.)",13,0
K_MSG_EDISK:    DB "SLANG: E: is a RAM disk on the EMM, so SLANG cannot use the EMM.",13
                DB "Without E: (do not FORMAT E:), a 320KB EMM is enough.",13,0
K_MSG_SMALLEMM: DB "SLANG: the EMM is too small. SLANG needs an EMM of 312KB or more.",13
                DB "(SLANGIDE runs on a hard disk without one.)",13,0
K_MSG_EMMKEPT:  DB "SLANG: the EMM was left as it was.",13,0
K_ASK_DISK:     DB "The EMM holds a RAM disk (E:). Erase it for the compiler? (Y/N)",13,0
K_ASK_EMM:      DB "The compiler needs the EMM; what is in it now will be lost. Go on? (Y/N)",13,0
T_MSG_NOSRC:    DB "SLANG: the source is not there.",13,0
T_MSG_READ:     DB "SLANG: the source could not be read.",13,0
T_MSG_LONG:     DB "SLANG: the source is 64K or longer.",13,0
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

; ---- variables ----------------------------------------------------------
; The buffers are in K_LOW-K_LOW_END: the X1 IDE's screen copy (SCR_SHADOW,
; its C_ROWS rows), which this kernel does not have, below the compiler's
; stack (CSTK_LOW; tools/build.py checks); never in the COM.
K_LOW           EQU SCR_SHADOW
; D_CRCTAB (DAT.ASM: start-up and D_RAMAGAIN), D_TABLE (DAT.ASM), A_SRC ...
; (ARGS.ASM), S_HNAME ... (START.ASM)
KS_EMM          EQU 1               ; K_STAGE bits (the IDE's numbers)
KS_DISKSEEN     EQU 2
KS_ERASED       EQU 3
KS_DRIVE        EQU 4               ;  K_DRIVE0 holds the drive LSX had
K_STAGE:     DB 0
K_IFF:       DB 0                   ; 1: interrupts were allowed at start
K_PAGE0:     DS 11                  ; 0000H-0007H, 0066H-0068H
K_RUNS:      DB 0                   ; the compiler's starts
K_WBSEEN:    DB 0                   ; 1: the end under way (K_WBOOT, K_EXIT)
F_OUTH:      DB 0FFH                ; NAME.COM's handle while it is written
F_MAPH:      DB 0FFH                ; NAME.MAP's while the compiler writes it
F_COMHIT:    DB 0                   ; 1: a file read was named NAME.COM
F_AT:        DW 0
F_PAGE1:     DB 0
C_HANDLE:    DB 0
K_IDEBLK:    DS IDE_SIZE            ; the hand-over block
EM_CUR:      DS 3                   ; the EMM port's address now (0FFFFFFH: not known)
EM_SIZE:     DS 3                   ; the EMM's size (bytes)
EM_KEEP0:    DB 0
EM_KEEPN:    DB 0
EM_ONE:      DW 0
WIN_PAGE:    DB 0FFH                ; the page in the window (0FFH: none)
WIN_DIRTY:   DB 0                   ; 1: written since it came
EM_PT:       DS PG_MAX*3            ; page -> EMM address (0FFH in bits 16-23: none)
K_END:                              ; (tools/build.py: by K_XFER)
