; SLANG IDE for X1 - the kernel (host x1). A COM for LSX-Dodgers: 0100H is
; its entry. The jump table has the Next's numbering (src/kapi.inc); an entry
; this kernel does not have yet, or another host's, answers "not here"
; (K_UNSUPPORTED). docs/x1.md.

 INCLUDE "layout.inc"
 INCLUDE "edsize.inc"           ; K_EDIT1_LEN, K_COMPX_LEN (written by tools/build.py)

 ORG K_BASE
 JP K_COLD              ; 0100 the COM's entry
 JP K_PUTC              ; 0103 K_PUTC
 JP K_PUTS              ; 0106 K_PUTS
 JP K_LOCATE            ; 0109 K_LOCATE
 JP K_CLS               ; 010C K_CLS
 JP K_GETKEY            ; 010F K_GETKEY
 JP K_FOPEN             ; 0112 K_FOPEN
 JP K_FCLOSE            ; 0115 K_FCLOSE
 JP K_FREAD             ; 0118 K_FREAD
 JP K_FWRITE            ; 011B K_FWRITE
 JP K_FSEEK             ; 011E K_FSEEK
 JP K_FUNLINK          ; 0121 K_FUNLINK
 JP K_PAGEFILL          ; 0124 K_PAGEFILL
 JP K_RUNCOMP           ; 0127 K_RUNCOMP
 JP K_EXIT              ; 012A K_EXIT
 JP K_UNSUPPORTED      ; 012D K_FRAMES
 JP K_UNSUPPORTED      ; 0130 K_SETSPEED
 JP K_PUTDEC            ; 0133 K_PUTDEC
 JP K_UNSUPPORTED      ; 0136 K_TIMED
 JP K_GETSPEED         ; 0139 K_GETSPEED
 JP K_UNSUPPORTED      ; 013C K_REFRESH
 JP K_UNSUPPORTED      ; 013F K_LASTMETHOD
 JP K_UNSUPPORTED      ; 0142 K_FRAMESRESET
 JP K_UNSUPPORTED      ; 0145 K_LOADFRAMES
 JP K_UNSUPPORTED      ; 0148 K_RUNUSER
 JP K_RETURN           ; 014B K_RETURN (from the reserved area: K_RETURN_JP)
 JP K_LASTRUN          ; 014E K_LASTRUN
 JP K_TEXTCOPY         ; 0151 K_TEXTCOPY
 JP K_SESSION          ; 0154 K_SESSION
 JP K_UNSUPPORTED      ; 0157 K_PAGEPHYS
 JP K_TEXTLOAD         ; 015A K_TEXTLOAD
 JP K_RUNIMAGE         ; 015D K_RUNIMAGE
 DS K_BASE+060H-$
 DB "SLK0"              ; 0160 the kernel's mark (as the Next's)
 JP K_FSYNC             ; 0164 K_FSYNC
 JP K_IDEBLOCK          ; 0167 K_IDEBLOCK
 JP K_UNSUPPORTED      ; 016A K_SHOWUSER
 JP K_SETTEXTLEN       ; 016D K_SETTEXTLEN
 JP K_FRENAME          ; 0170 K_FRENAME
 JP K_OPENDIR          ; 0173 K_OPENDIR
 JP K_READDIR          ; 0176 K_READDIR
 JP K_CHDIR            ; 0179 K_CHDIR
 JP K_GETCWD           ; 017C K_GETCWD
 JP K_UNSUPPORTED      ; 017F K_BANK
 JP K_UNSUPPORTED      ; 0182 K_SETRAW
 JP K_UNSUPPORTED      ; 0185 K_WIDEHOLD
 JP K_UNSUPPORTED      ; 0188 K_WIDEFREE
 JP K_SCANKEY           ; 018B K_SCANKEY
 JP K_HOSTINFO          ; 018E K_HOSTINFO
 JP K_SREAD             ; 0191 K_SREAD
 JP K_SWRITE            ; 0194 K_SWRITE
 JP K_SPEEK             ; 0197 K_SPEEK
 JP K_SPOKE             ; 019A K_SPOKE
 JP K_SPEEKW            ; 019D K_SPEEKW
 JP K_SPOKEW            ; 01A0 K_SPOKEW
 JP K_SCOPY            ; 01A3 K_SCOPY
 JP K_SMAP              ; 01A6 K_SMAP
 JP K_SFLUSH            ; 01A9 K_SFLUSH
 JP K_PRESENT           ; 01AC K_PRESENT
 JP K_SCRADDR           ; 01AF K_SCRADDR
K_TABLE_END:

; Not here: CF = 1, A = 0FFH.
K_UNSUPPORTED:
 LD A,0FFH
 SCF
 RET

 INCLUDE "SCREEN.ASM"
 INCLUDE "KEYS.ASM"
 INCLUDE "EMM.ASM"
 INCLUDE "BDOS.ASM"
 INCLUDE "FOLDER.ASM"
 INCLUDE "SWP.ASM"
 INCLUDE "DAT.ASM"
 INCLUDE "TEXT.ASM"
 INCLUDE "RUN.ASM"

; A = component, B = method (the Next's; one way here): its pages from the
; storage to COMP_BASE (and OVL_BASE), then to it with the kernel's stack
; (K_STACK_TOP: below the components, so the reads cannot touch it). The
; editor's data (OVL_BASE+EDIT_CODE1 on: in PG_EDIT1) goes back to PG_EDIT1
; first when the editor is what is running (the Next maps the page; here it
; is a copy). The compiler: PG_COMP0 at COMP_BASE, PG_COMP1 at OVL_BASE and
; CX1 (PG_COMPX) at C000H, its end mark checked. A component SLANGIDE.DAT
; does not have gives the editor again, with no result (IDE_RESULT stays
; IR_NONE). A
; component whose mark or entry is wrong is read from SLANGIDE.DAT again,
; once; then, or when a write-back or a read fails, K_ABORT: never the
; component that was running. Never returns.
K_RUNCOMP:
 DI
 LD SP,K_STACK_TOP
 LD C,A
 CP COMP_COMPILER               ; the compiler: said before its parts are read
 JR NZ,K_RUNCOMP_SAID           ;  (the screen does not look stuck)
 LD HL,K_MSG_COMPILING
 CALL K_STATUS
K_RUNCOMP_SAID:
 LD A,(K_RUNNING)
 CP COMP_EDITOR
 JR NZ,K_RUNCOMP_NOBACK
 PUSH BC
 LD A,PG_EDIT1                  ; the editor's data back to its page
 LD HL,EDIT_CODE1
 LD DE,OVL_BASE+EDIT_CODE1
 LD BC,02000H-EDIT_CODE1
 CALL K_SWRITE
 POP BC
 LD DE,K_MSG_NOCOMP
 JP C,K_ABORT
K_RUNCOMP_NOBACK:
 LD A,C
 CALL K_COMPLEN                 ; one SLANGIDE.DAT has?
 JR NZ,K_RUNCOMP_HAVE
 LD A,COMP_EDITOR               ; no: the editor, or the demo
 CALL K_COMPLEN
 JR NZ,K_RUNCOMP_HAVE
 LD A,COMP_DEMO
 CALL K_COMPLEN
 LD DE,K_MSG_NOCOMP
 JP Z,K_ABORT
K_RUNCOMP_HAVE:
 LD (K_RUNNING),A
 CALL K_SFLUSH
 LD A,0FFH                      ; the window: nothing in it now
 LD (WIN_PAGE),A
 XOR A
 LD (K_RELOADED),A
K_RUNCOMP_READ:
 LD A,(K_RUNNING)
 CP COMP_COMPILER
 JP Z,K_RUNCOMP_COMPILER
 CP COMP_EDITOR
 LD A,PG_DEMO
 JR NZ,K_RUNCOMP_FIRST
 LD A,PG_EDIT1                  ; the editor: its second page first
 LD HL,0
 LD DE,OVL_BASE
 LD BC,02000H
 CALL K_SREAD
 LD DE,K_MSG_NOCOMP
 JP C,K_ABORT
 LD HL,OVL_BASE+K_EDIT1_LEN-4   ; all of its code: its end mark (src/x1/
 LD DE,K_EDITEND                ;  export/EDATA.ASM, the last thing of the
                                ;  editor) where the build says
 LD B,4
 CALL SW_SAME
 JP NZ,K_RUNCOMP_BAD
 LD A,PG_EDIT0
K_RUNCOMP_FIRST:
 LD HL,0
 LD DE,COMP_BASE
 LD BC,02000H
 CALL K_SREAD
 LD DE,K_MSG_NOCOMP
 JP C,K_ABORT
 LD HL,COMP_BASE+3              ; its mark, and a JP into what SLANGIDE.DAT gave
 LD DE,K_COMPMARK               ; 
 LD B,4
 CALL SW_SAME
 JR NZ,K_RUNCOMP_BAD
 LD A,(COMP_BASE)
 CP 0C3H
 JR NZ,K_RUNCOMP_BAD
 LD HL,(COMP_BASE+1)            ; COMP_BASE + 7 <= the target < COMP_BASE + length
 LD DE,COMP_BASE+7
 OR A
 SBC HL,DE
 JR C,K_RUNCOMP_BAD
 LD A,(K_RUNNING)
 CALL K_COMPLEN
 EX DE,HL
 LD HL,(COMP_BASE+1)
 LD BC,COMP_BASE
 OR A
 SBC HL,BC
 OR A
 SBC HL,DE
 JP C,K_RUNCOMP_GO
K_RUNCOMP_BAD:
 LD A,(K_RELOADED)
 OR A
 LD DE,K_MSG_NOCOMP
 JP NZ,K_ABORT
 INC A
 LD (K_RELOADED),A
 LD (D_KEEPDATA),A              ; (the editor's data in PG_EDIT1 kept)
 CALL D_LOAD
 LD A,0
 LD (D_KEEPDATA),A
 JP C,K_ABORT
 JP K_RUNCOMP_READ
; After a run (K_AFTERRUN, set by K_RETURN): LSX's warm boot again only now,
; as the component starts (K_RETURN_LSX takes one until then).
K_RUNCOMP_GO:
 LD A,(K_RUNNING)               ; the copy's rows: the compiler's stack is in
 CP COMP_COMPILER               ;  the rest of it (layout.inc CSTK_LOW)
 LD A,SCR_ROWS
 JR NZ,K_RUNCOMP_ROWS
 LD A,C_ROWS
K_RUNCOMP_ROWS:
 LD (S_ROWS),A
 LD A,(K_AFTERRUN)
 OR A
 JP Z,COMP_BASE
 XOR A
 LD (K_AFTERRUN),A
 LD (K_LSXSEEN),A
 LD HL,K_WBOOT                  ; (the warm boot the IDE's again)
 LD (00001H),HL
 JP COMP_BASE
; HL = RAM, BC = count -> DE = its CRC (G_CRC, the reserved area's: still
; there after a run).
; Every 1K a key is looked at (K_RETPOLL: the check after a run).
K_CODECRC:
 LD DE,0FFFFH
K_CODECRC_NEXT:
 LD A,C
 OR A
 JR NZ,K_CODECRC_BYTE
 LD A,B
 AND 3
 CALL Z,K_RETPOLL
K_CODECRC_BYTE:
 LD A,(HL)
 PUSH BC
 CALL G_CRC
 POP BC
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,K_CODECRC_NEXT
 RET
K_RUNCOMP_COMPILER:             ; the front end and CX1, then PG_COMP0
 LD A,PG_COMP1
 LD HL,0
 LD DE,OVL_BASE
 LD BC,02000H
 CALL K_SREAD
 JR C,K_RUNCOMP_FAIL
 LD A,PG_COMPX
 LD DE,0C000H
 LD BC,K_COMPX_LEN
 CALL K_SREAD
 JR C,K_RUNCOMP_FAIL
 LD HL,0C000H+K_COMPX_LEN-4     ; all of CX1: its end mark (X_ENDMARK)
 LD DE,K_COMPXEND
 LD B,4
 CALL SW_SAME
 JP NZ,K_RUNCOMP_BAD
 LD A,PG_COMP0
 JP K_RUNCOMP_FIRST
K_RUNCOMP_FAIL:
 LD DE,K_MSG_NOCOMP
 JP K_ABORT

; A = component -> HL = the bytes of its first page SLANGIDE.DAT gives from
; offset 0 (D_DEMOLEN, D_EDITLEN, D_COMPLEN), Z: none (or not a component). Keeps A.
K_COMPLEN:
 LD HL,(D_DEMOLEN)
 CP COMP_DEMO
 JR Z,K_COMPLEN_GOT
 LD HL,(D_EDITLEN)
 CP COMP_EDITOR
 JR Z,K_COMPLEN_GOT
 LD HL,(D_COMPLEN)
 CP COMP_COMPILER
 JR Z,K_COMPLEN_GOT
 LD HL,0
K_COMPLEN_GOT:
 PUSH BC
 LD B,A
 LD A,H
 OR L
 LD A,B
 POP BC
 RET

; -> HL = the IDE hand-over block (IDE_*).
K_IDEBLOCK:
 LD HL,K_IDEBLK
 RET

; Back to LSX: what start-up did is undone (K_STAGE), page 0 and I as they
; were, interrupts as LSX started the COM.
K_EXIT:
 LD DE,0                        ; no message
; DE = '$'-terminated message (0: none): start-up failed. The one way out.
K_ABORT:
 DI
 LD SP,K_STACK_TOP
 LD A,SCR_ROWS                  ; (the compiler's stack no longer in the
 LD (S_ROWS),A                  ;  copy: S_DONE clears all of it)
 PUSH DE
 CALL SW_DONE
 CALL EM_DONE
 CALL K_DRIVEBACK
 LD A,(K_STAGE)
 BIT KS_SCREEN,A
 CALL NZ,S_DONE
 POP DE
 LD A,D
 OR E
 JR Z,K_ABORT_QUIET
 LD C,9
 CALL BDOS
 DI
K_ABORT_QUIET:
 LD A,(SW_LEFT)                 ; the swap file could not be removed: say so
 OR A
 JR Z,K_ABORT_RESTORE
 LD DE,K_MSG_SWPLEFT
 LD C,9
 CALL BDOS
 DI
K_ABORT_RESTORE:
 LD HL,K_PAGE0
 LD DE,0
 LD BC,8
 LDIR
 LD DE,00066H
 LD BC,3
 LDIR
 CALL K_KEYSON                  ; LSX's key interrupt as LSX had it
 JR NC,K_ABORT_KEYS
 LD A,(K_VECOFF)                ; not taken, and the IDE had changed it: said
 OR A                           ;  (LSX's keys may not work)
 JR Z,K_ABORT_KEYS
 LD DE,K_MSG_KEYSLOST
 LD C,9
 CALL BDOS
 DI
K_ABORT_KEYS:
 LD A,(K_IREG)
 LD I,A
 LD A,(K_IFF)
 OR A
 JR Z,K_ABORT_GO
 EI
K_ABORT_GO:
 JP 0

; LSX's warm boot while the IDE runs (a disk it could not write, say; not a
; program's: the gate's, nor one as the IDE comes back: K_RETURN_LSX): what
; the IDE changed is LSX's again (page 0, the palette, the sub CPU's key
; interrupt: K_ABORT_RESTORE), then LSX's warm boot (else
; LSX was left with the graphics hidden and the keys off).
K_WBOOT:
 DI
 LD SP,K_STACK_TOP
 LD HL,K_WBSEEN                 ; the first: the swap file this IDE made goes
 LD A,(HL)                      ;  (one being made would be "not the IDE's" at
 INC (HL)                       ;  the next start); a
 OR A                           ;  warm boot in that: straight out
 CALL Z,SW_DONE
 JP K_ABORT_RESTORE
K_WBSEEN:    DB 0                   ; K_WBOOT's entries

; The reserved area's code and fields (RUNGATE.ASM), assembled at RT_BASE and
; kept here in the COM (K_GATE), from where K_RUNIMAGE copies it.
K_GATE:
 ORG RT_BASE,K_GATE-K_BASE
 INCLUDE "RUNGATE.ASM"
 ORG K_GATE+G_END-RT_BASE,K_GATE+G_END-RT_BASE-K_BASE
K_LOADER:
 ORG LOAD_AT,K_LOADER-K_BASE
 INCLUDE "RUNLOAD.ASM"
 ORG K_LOADER+G_LOAD_END-LOAD_AT,K_LOADER+G_LOAD_END-LOAD_AT-K_BASE

K_HOSTINFO:
 LD HL,K_HOSTFACTS
 RET
K_HOSTFACTS:
 DB 1,SCR_COLS,SCR_ROWS,0       ; HI_*: x1, 80 x 24, no folders made, 8.3 names
SW_OWN:      DB 0               ; HI_SWP: 1 = this start made E:SLANGIDE.SWP (the
                                ;  storage is in it; it goes at the end: SWP.ASM)
K_GDISK:     DB 0               ; HI_GDISK: G: holds a RAM disk (KSTART.ASM)
             DW S_DIRTY             ; HI_DIRTY: for the editor's own K_PRESENT
                                    ;  (X_PRESENT)

K_COMPMARK:  DB "SLC0"
K_EDITEND:   DB "SLE1"
K_COMPXEND:  DB "SLX1"
K_VERSION:
 INCLUDE "version.inc"
 DS K_VERSION+8-$                   ; (the DAT's header has 8 bytes)
K_MSG_TPA:   DB "SLANGIDE: too much is resident above the TPA.",13,10,"$"
K_MSG_NOHOME: DB "SLANGIDE: the IDE's folder is not there (default ",05CH,"SLANGIDE).",13,10,"$"
K_MSG_SWPLEFT: DB "SLANGIDE: E:SLANGIDE.SWP could not be removed; delete it.",13,10,"$"
K_MSG_NODAT: DB "SLANGIDE: SLANGIDE.DAT is not in the IDE's folder.",13,10,"$"
K_MSG_DATVER: DB "SLANGIDE: SLANGIDE.DAT is of another version.",13,10,"$"
K_MSG_DATFORM: DB "SLANGIDE: SLANGIDE.DAT is not in the right form.",13,10,"$"
K_MSG_COMPILING: DB "Compiling...",0
K_MSG_NOKEYS: DB "SLANGIDE: the keyboard (sub CPU) does not answer.",13,10,"$"
K_MSG_KEYSLOST: DB "SLANGIDE: LSX's keys could not be set again; turn the power off and on.",13,10,"$"
K_MSG_DATSHORT: DB "SLANGIDE: SLANGIDE.DAT ends too early.",13,10,"$"
K_MSG_DATBAD: DB "SLANGIDE: SLANGIDE.DAT is damaged.",13,10,"$"
K_MSG_NOCOMP: DB "SLANGIDE: a part of the IDE is damaged.",13,10,"$"

; ---- variables ----------------------------------------------------------
KS_SCREEN       EQU 0               ; K_STAGE bits: what start-up has done
KS_EMM          EQU 1               ;  the storage is ready
KS_DISKSEEN     EQU 2               ;  the EMM held a RAM disk's marks
KS_ERASED       EQU 3               ;  ...and it was erased for the IDE
KS_DRIVE        EQU 4               ;  K_DRIVE0 holds the drive LSX had
K_STAGE:     DB 0
K_IFF:       DB 0                   ; 1: interrupts were allowed at start
K_IREG:      DB 0
K_PAGE0:     DS 11                  ; 0000H-0007H, 0066H-0068H
K_RUNNING:   DB 0FFH                ; the component running (0FFH: none yet)
K_RELOADED:  DB 0                   ; 1: read from SLANGIDE.DAT again once
K_AFTERRUN:  DB 0                   ; 1: back from a run, the editor not checked yet
K_IDEBLK:    DS IDE_SIZE            ; the IDE hand-over block
S_CURSOR:    DW 0                   ; column, row (K_LOCATE: H row, L column)
S_DIRTY:     DS 3                   ; a bit per row: changed since K_PRESENT
S_ROWS:      DB SCR_ROWS            ; the copy's rows in use (C_ROWS: the compiler's)
EM_CUR:      DS 3                   ; the EMM port's address now (0FFFFFFH: not known)
EM_SIZE:     DS 3                   ; the EMM's size (bytes)
EM_KEEP0:    DB 0
EM_KEEPN:    DB 0
EM_ONE:      DW 0
WIN_PAGE:    DB 0                   ; the page in the window (0FFH: none)
WIN_DIRTY:   DB 0                   ; 1: written since it came
EM_PT:       DS PG_MAX*3            ; page -> EMM address (0FFH in bits 16-23: none)

; The COM's entry (0100H JP K_COLD): the start-up part to KS_BASE, then it.
K_COLD:
 LD HL,(BDOS+1)                 ; the BDOS entry: room for the reserved area
 LD DE,TPA_MIN                  ;  (and the start-up part, below it: before
 OR A                           ;  it is copied there)? Not:
 SBC HL,DE                      ;  said, back to LSX
 LD DE,K_MSG_TPA
 LD C,9
 JP C,BDOS
 LD HL,K_END+KS_END-KS_START-1  ; (from its end: the COM's copy, from K_END,
 LD DE,KS_END-1                 ;  may run past KS_BASE with the hard disk's
 LD BC,KS_END-KS_START          ;  code in it)
 LDDR
 JP KS_COLD
K_END:

; ---- the start-up part ---------------------------------------
; Code used only while the IDE starts, out of the resident kernel: in the
; COM right after the resident part (LSX reads it with the COM, at K_END),
; run at KS_BASE (where nothing is yet: the components come there once the
; start is over; SW_ADDRS is above it). K_COLD copies it there and goes to
; KS_COLD; nothing else of the resident kernel uses it (tools/build.py
; checks).
 ORG KS_BASE,K_END-K_BASE
KS_START:
 INCLUDE "KSTART.ASM"
KS_END:
