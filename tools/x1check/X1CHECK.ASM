; X1CHECK.COM - a check of the X1 IDE's ways with the machine, on LSX-Dodgers.
; It runs its steps in a row and prints what it saw (each step's lines are
; in the source below). Nothing is written to a disk or to the EMM.
;
; Version 2. Version 1 on the machine (keys pressed): LSX's key interrupt
; comes from the sub CPU with vector C8H; with interrupts off and E6H asked
; (the IDE's way), one key is read and then the sub CPU takes no command
; (the emulator goes on answering); the sub CPU stayed so to the end and
; LSX hung at its warm boot. Steps 1-5 need no key: what LSX has, the
; vertical sync, E6H without keys, the EMM by DMA, the CTC. From 6, keys:
; the sub CPU's key interrupt off (E4H 00H, as on a machine started without
; LSX), E6H once a frame (6) and without a pause (7); the interrupt on again
; (E4H C8H) and LSX's BDOS 06H (8); last (9), the interrupt on, interrupts
; off: the bytes the sub CPU gives without a command read (all three), then
; E6H - may leave the sub CPU stuck (an IPL reset then).
;
; Timing is by the vertical sync (8255 port B bit 7); without it, a fixed
; number of loops.

BDOS            EQU 00005H
PPI_B           EQU 01A01H          ; bit7 VSYNC, bit6 0: the sub CPU takes a byte,
                                    ;  bit5 0: the sub CPU has a byte
SUB_DATA        EQU 01900H
EMM_PORT        EQU 00D00H          ; +0..+2 address, +3 data
DMA_PORT        EQU 01F87H
CTC_CH0         EQU 01FA0H
LSX_CTC         EQU 0EE8CH          ; LSX-Dodgers 1.62c's _CTC (1FA2H: the turbo's)
LSX_KEY         EQU 0EE92H          ; its key data (the LSX runtime reads it)
LSX_CH0         EQU 0EEC0H          ; its IM 2 table's CTC channel 0 entry
LSX_KEYVEC      EQU 0C8H            ; its sub CPU key interrupt vector (version 1)

BUF_A           EQU 02400H          ; 512 bytes each: the EMM read by the CPU,
BUF_B           EQU 02600H          ;  by the DMA, by the CPU again
BUF_C           EQU 02800H

WIN_KEYS        EQU 300             ; frames: about 5 seconds
WIN_QUIET       EQU 180
WIN_READY       EQU 120

 ORG 0100H
START:
 LD A,I                         ; P/V = IFF2
 LD A,0
 JP PO,START_DI
 INC A
START_DI:
 LD (IFF0),A
 LD A,I
 LD (SAVEI),A
 CALL PRINTI
 DB 13,10,"X1CHECK 2",13,10,0
 CALL STEP1
 CALL STEP2
 CALL STEP3
 CALL STEP9
 CALL STEP10
 CALL PRINTI
 DB "== KEYS FROM HERE ==",13,10,0
 CALL KSTEP6
 CALL PRINTI
 DB "-- PHOTO 1 (10 SEC) --",13,10,0
 LD BC,600
 CALL WSTART
START_PHOTO:
 CALL TICK
 CALL WDONE
 JR NC,START_PHOTO
 CALL KSTEP7
 CALL KSTEP8
 CALL KSTEP9
 CALL PRINTI
 DB "END (PHOTO 2)",13,10,0
 JP 0
; ---- 1: what LSX has -----------------------------------------------------
STEP1:
 CALL PRINTI
 DB "1 VER=",0
 LD C,06FH
 CALL BDOS
 EX DE,HL
 CALL PHEX16
 CALL PRINTI
 DB " CTC=",0
 LD HL,(LSX_CTC)
 CALL PHEX16
 CALL PRINTI
 DB " I=",0
 LD A,(SAVEI)
 CALL PHEX8
 CALL PRINTI
 DB " EI=",0
 LD A,(IFF0)
 CALL PHEX8
 CALL CRLF
 CALL PRINTI
 DB "  TOP=",0
 LD HL,(0006H)
 CALL PHEX16
 CALL PRINTI
 DB " E:=",0
 LD E,5
 LD C,01BH
 CALL BDOS
 CALL PHEX8
 CALL PRINTI
 DB " KEY=",0
 LD A,(LSX_KEY)
 CALL PHEX8
 JP CRLF

; ---- 2: the vertical sync ------------------------------------------------
STEP2:
 CALL PRINTI
 DB "2 VSYNC=",0
 LD A,1
 LD (VSOK),A                    ; (the window ends by loops: ITERHI 1)
 CALL WSTART0
STEP2_LOOP:
 CALL TICK
 LD A,(ITERHI)
 OR A
 JR Z,STEP2_LOOP
 LD HL,(FRAMES)
 CALL PDEC
 LD A,H
 OR L
 LD (VSOK),A
 JR NZ,STEP2_OK
 CALL PRINTI
 DB " (NONE: LOOPS)",0
STEP2_OK:
 JP CRLF



; ---- 3: interrupts off, E6H without a pause, no key -----------------------
STEP3:
 CALL PRINTI
 DB "3 DI E6 (NO KEYS)",13,10,0
 XOR A
 LD BC,WIN_QUIET
 CALL POLLWIN
 EI
 CALL POLLSHOW
 JP AFTERDI

; ---- 6, 7: the key interrupt off (E4H 00H), then E6H, interrupts off -----
KSTEP6:
 CALL PRINTI
 DB "6 E4 OFF, E6 1/FRAME: PRESS A 3",13,10,0
 LD A,1
 JR OFFSTEP
KSTEP7:
 CALL PRINTI
 DB "7 E4 OFF, E6 NO PAUSE: PRESS A 3",13,10,0
 XOR A
OFFSTEP:
 PUSH AF
 CALL SUBREADY
 JR NC,OFF_READY
 POP AF
 RET
OFF_READY:
 XOR A                          ; E4H 00H (interrupts on: a key the sub CPU
 CALL SUBVEC                    ;  gives first goes to LSX)
 JR C,OFF_NO
 LD A,1
 JR OFF_SET
OFF_NO:
 XOR A
OFF_SET:
 LD (OFFOK),A
 CALL PRINTI
 DB "  OFF=",0
 LD A,(OFFOK)
 CALL PHEX8
 LD A,(OFFOK)                   ; not off: no window (an E6H then could be
 OR A                           ;  taken as the E4H's vector), C8H again
 JR NZ,OFF_GO
 POP AF
 CALL CRLF
 CALL KEYSON
 JP CRLF
OFF_GO:
 CALL GOWAIT
 LD A,1
 LD (LIVE),A
 POP AF
 LD BC,WIN_KEYS
 CALL POLLWIN
 EI
 XOR A
 LD (LIVE),A
 CALL STOPPED
 CALL POLLSHOW
 JP AFTERDI

; ---- 8: the key interrupt on again (E4H C8H), LSX's BDOS 06H ------------
KSTEP8:
 CALL PRINTI
 DB "8 E4 ON, BDOS06: PRESS A 3",13,10,0
 CALL ONREADY
 RET C
 CALL GOWAIT
 LD A,1
 LD (LIVE),A
 CALL CLRPOLL
 LD BC,WIN_KEYS
 CALL WSTART
B6_LOOP:
 CALL COUNTDOWN
 LD E,0FFH
 LD C,6
 CALL BDOS
 OR A
 JR Z,B6_NONE
 CALL ECHO
 LD E,A
 XOR A
 LD (DOWN),A
 CALL KEYDOWN
B6_NONE:
 LD A,1
 CALL WAITFR
 CALL TICK
 CALL WDONE
 JR NC,B6_LOOP
 XOR A
 LD (LIVE),A
 CALL STOPPED
 CALL PRINTI
 DB "  ",0
 CALL KEYSHOW
 JP CRLF

; KEYSON, then a line end; not taken: SKIP and CF (the window is not
; measured in another mode than the step says).
ONREADY:
 CALL KEYSON
 LD A,(ONOK)
 OR A
 RET NZ
 CALL CRLF
 CALL PRINTI
 DB "  SKIP (SUB CPU)",13,10,0
 SCF
 RET

; E4H C8H (interrupts on) -> ON= printed. After an E4H whose vector did not
; go (SUBARG 1), the vector alone.
KEYSON:
 LD A,LSX_KEYVEC
 CALL SUBVEC
 JR C,ON_NO
 LD A,1
 JR ON_SET
ON_NO:
 XOR A
ON_SET:
 LD (ONOK),A
 CALL PRINTI
 DB "  ON=",0
 LD A,(ONOK)
 JP PHEX8

; ---- 9: the key interrupt on, interrupts off: what the sub CPU gives ------
; without a command is read (three bytes, each waited for), E6H once a
; frame otherwise. Nothing printed in the window (LSX could allow
; interrupts inside a BDOS call).
KSTEP9:
 CALL PRINTI
 DB "9 E4 ON, DI, READ: PRESS A 3",13,10,0
 CALL SUBREADY
 RET C
 CALL ONREADY
 RET C
 CALL CRLF
 CALL PRINTI
 DB "  (MAY STOP HERE)",0
 CALL GOWAIT
 CALL CLRPOLL
 XOR A
 LD (NGOT3),A
 DI
 LD BC,WIN_KEYS
 CALL WSTART
K9_LOOP:
 LD BC,PPI_B
 IN A,(C)
 AND 020H
 JR NZ,K9_ASK
 LD A,(E6PEND)                  ; an E6H's answer still to come (2, 3): that
 CP 2                           ;  first, not as the sub CPU's own three
 JR C,K9_PACKET
 CALL READB
 JR C,K9_GIVE
 LD A,(E6PEND)
 CP 3
 JR Z,K9_ANSWERED
 CALL READB
 JR C,K9_GIVE
K9_ANSWERED:
 XOR A
 LD (E6PEND),A
 JR K9_NEXT
K9_PACKET:
 LD HL,GOTX                     ; (the 3rd on: read, not kept)
 LD A,(NGOT3)
 CP 2
 JR NC,K9_FULL
 LD HL,GOT3
 LD E,A                         ; the 1st or 2nd time: kept at GOT3 + 3n
 ADD A,A
 ADD A,E
 ADD A,L
 LD L,A
 ADC A,H
 SUB L
 LD H,A
K9_FULL:
 PUSH HL
 CALL READB
 POP HL
 JR C,K9_GIVE
 LD (HL),A
 INC HL
 PUSH HL
 CALL READB
 POP HL
 JR C,K9_GIVE
 LD (HL),A
 INC HL
 PUSH HL
 CALL READB
 POP HL
 JR C,K9_GIVE
 LD (HL),A
 LD HL,NGOT3
 INC (HL)
 LD A,(E6PEND)                  ; an E6H written as these came: taken after
 CP 1                           ;  them, its answer next
 JR NZ,K9_NEXT
 INC A
 LD (E6PEND),A
 JR K9_NEXT
K9_GIVE:
 LD HL,GIVER
 CALL POLL_GIVE
 JR K9_NEXT
K9_ASK:
 LD A,(E6PEND)                  ; (no new E6H while one is out)
 OR A
 CALL Z,POLL
 LD A,1
 CALL WAITFR
K9_NEXT:
 CALL TICK
 CALL WDONE
 JP NC,K9_LOOP
 EI
 CALL STOPPED
 CALL PRINTI
 DB "  3B=",0
 LD A,(NGOT3)
 CALL PDEC8
 LD HL,GOT3
 LD B,6
K9_SHOW:
 LD A,' '
 CALL PUTC
 LD A,(HL)
 CALL PHEX8
 INC HL
 DJNZ K9_SHOW
 CALL CRLF
 CALL POLLSHOW
 CALL AFTERDI
 CALL KEYSON
 JP CRLF

; The instruction is out: two seconds, then GO and the countdown.
GOWAIT:
 CALL READY
 LD A,5
 LD (SECS),A
 LD HL,0
 LD (NEXTSEC),HL
 RET

; In a window: each second (60 frames), the seconds left printed.
COUNTDOWN:
 LD A,(LIVE)
 OR A
 RET Z
 LD A,(VSOK)
 OR A
 RET Z
 LD A,(SECS)
 OR A
 RET Z
 PUSH HL
 PUSH DE
 LD HL,(FRAMES)
 LD DE,(NEXTSEC)
 OR A
 SBC HL,DE
 JR C,COUNTDOWN_END
 LD HL,(NEXTSEC)
 LD DE,60
 ADD HL,DE
 LD (NEXTSEC),HL
 LD A,' '
 CALL PUTC
 LD A,(SECS)
 ADD A,'0'
 CALL PUTC
 LD HL,SECS
 DEC (HL)
COUNTDOWN_END:
 POP DE
 POP HL
 RET

; ---- 9: the EMM read by the CPU and by the DMA (a turbo) -----------------
STEP9:
 CALL PRINTI
 DB "4 EMM",0
 CALL TURBO
 RET NZ
 DI
 LD HL,BUF_A
 CALL EMMCPU
 LD HL,BUF_B                    ; where the DMA reads to: not the bytes first
 LD DE,BUF_A
 LD BC,0200H
STEP9_NOT:
 LD A,(DE)
 CPL
 LD (HL),A
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,STEP9_NOT
 CALL EMMAT0
 LD HL,DMACMD
 LD BC,DMA_PORT
 LD E,DMACMD_LEN
STEP9_DMA:
 LD A,(HL)
 OUT (C),A
 INC HL
 DEC E
 JR NZ,STEP9_DMA
 LD HL,BUF_C
 CALL EMMCPU
 EI
 CALL PRINTI
 DB " CPU2=",0
 LD DE,BUF_C
 CALL DIFFS
 CALL PRINTI
 DB " DMA=",0
 LD DE,BUF_B
 CALL DIFFS
 CALL PRINTI
 DB " [",0
 LD A,(BUF_A)
 CALL PHEX8
 LD A,(BUF_A+1)
 CALL PHEX8
 LD A,(BUF_B)
 CALL PHEX8
 LD A,(BUF_B+1)
 CALL PHEX8
 LD A,']'
 CALL PUTC
 JP CRLF

EMMAT0:
 LD BC,EMM_PORT
 XOR A
 OUT (C),A
 INC C
 OUT (C),A
 INC C
 OUT (C),A
 RET
; HL = 512 bytes from the EMM's 0, by the CPU.
EMMCPU:
 CALL EMMAT0
 LD BC,EMM_PORT+3
 LD DE,0200H
EMMCPU_NEXT:
 IN A,(C)
 LD (HL),A
 INC HL
 DEC DE
 LD A,D
 OR E
 JR NZ,EMMCPU_NEXT
 RET
; DE = 512 bytes: how many differ from BUF_A (printed).
DIFFS:
 LD HL,BUF_A
 LD BC,0200H
 PUSH IX
 LD IX,0
DIFFS_NEXT:
 LD A,(DE)
 CP (HL)
 JR Z,DIFFS_SAME
 INC IX
DIFFS_SAME:
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,DIFFS_NEXT
 PUSH IX
 POP HL
 POP IX
 JP PDEC

; The IDE's DMA read (src/x1/kernel/EMM.ASM EM_DMA): 512 bytes to BUF_B.
DMACMD:      DB 0C3H
             DB 079H, 003H, 00DH, 0FFH, 001H
             DB 02CH
             DB 010H
             DB 080H
             DB 092H
             DB 0ADH, BUF_B&0FFH, BUF_B/256
             DB 0CFH
             DB 005H
             DB 0CFH
             DB 0B3H
             DB 087H
DMACMD_LEN   EQU $-DMACMD

; ---- 10: the CTC's channel 0 as a timer (a turbo) ------------------------
STEP10:
 CALL PRINTI
 DB "5 CTC0",0
 CALL TURBO
 RET NZ
 LD HL,0
 LD (TICKS),HL
 DI
 LD HL,(LSX_CH0)
 LD (SAVECH0),HL
 LD HL,CTCTICK
 LD (LSX_CH0),HL
 LD BC,CTC_CH0
 LD A,0A5H                      ; interrupt, timer, by 256, time constant next
 OUT (C),A
 XOR A
 OUT (C),A
 LD BC,WIN_READY
 CALL WSTART
 EI
STEP10_LOOP:
 CALL TICK
 CALL WDONE
 JR NC,STEP10_LOOP
 DI
 LD BC,CTC_CH0
 LD A,003H
 OUT (C),A
 LD HL,(SAVECH0)
 LD (LSX_CH0),HL
 EI
 CALL PRINTI
 DB " TICKS=",0
 LD HL,(TICKS)
 CALL PDEC
 CALL PRINTI
 DB " FRAMES=",0
 LD HL,(FRAMES)
 CALL PDEC
 JP CRLF

CTCTICK:
 PUSH HL
 LD HL,(TICKS)
 INC HL
 LD (TICKS),HL
 POP HL
 EI
 RETI

; NZ (printed): not a turbo.
TURBO:
 LD HL,(LSX_CTC)
 LD DE,01FA2H
 OR A
 SBC HL,DE
 RET Z
 CALL PRINTI
 DB " SKIP (NOT TURBO)",13,10,0
 OR 1
 RET

; A = byte to the sub CPU (when it takes one), then until it has taken it
; (a byte left in its latch is not taken).
; CF: it did not.
SUBOUT:
 PUSH AF
 XOR A
 LD (SUBWR),A
 CALL WAITW
 POP BC                         ; (B = the byte)
 RET C
 LD A,B
 LD BC,SUB_DATA
 OUT (C),A
 LD A,1                         ; (written: it is the sub CPU's now, taken
 LD (SUBWR),A                   ;  or not yet)
 JP WAITW

; E4H, then its vector A: SUBARG 1 from the E4H written to the vector
; written (an E4H not yet followed by its vector: the vector alone). CF: one
; not written or not taken.
SUBVEC:
 PUSH AF
 LD A,(SUBARG)
 OR A
 JR NZ,SUBVEC_VEC
 LD A,0E4H
 CALL SUBOUT
 LD A,(SUBWR)
 LD (SUBARG),A
 JR NC,SUBVEC_VEC
 POP AF
 SCF
 RET
SUBVEC_VEC:
 POP AF
 CALL SUBOUT
 PUSH AF
 LD A,(SUBWR)
 OR A
 JR Z,SUBVEC_END
 XOR A
 LD (SUBARG),A
SUBVEC_END:
 POP AF
 RET

; Before a step that sends the sub CPU a new command: an E4H whose vector
; did not go (SUBARG) gets it now (C8H). CF: still not: the step is skipped
; (a new E4H or E6H would be taken as the vector).
SUBREADY:
 LD A,(SUBARG)
 OR A
 RET Z
 CALL KEYSON
 CALL CRLF
 LD A,(SUBARG)
 OR A
 RET Z
 CALL PRINTI
 DB "  SKIP (SUB CPU)",13,10,0
 SCF
 RET

; A = a key: printed (a dot for what is not a letter).
ECHO:
 PUSH AF
 CP 020H
 JR C,ECHO_DOT
 CP 07FH
 JR C,ECHO_PUT
ECHO_DOT:
 LD A,'.'
ECHO_PUT:
 CALL PUTC
 POP AF
 RET

; ---- the sub CPU, as the IDE asks it (src/x1/kernel/KEYS.ASM) -------------
; A = frames between two questions (0: none). BC = frames. Interrupts
; off; they stay off.
POLLWIN:
 LD (RATE),A
 DI
 PUSH BC
 CALL CLRPOLL
 POP BC
 CALL WSTART
POLLLOOP:
 DI                             ; (a BDOS call printing may have allowed them)
 CALL COUNTDOWN
 CALL POLL
 LD A,(RATE)
 OR A
 CALL NZ,WAITFR
 CALL TICK
 CALL WDONE
 JR NC,POLLLOOP
 RET

; A = frames to wait (or the window's end). Without the vertical sync,
; A * 256 loops.
WAITFR:
 LD (WFN),A
 LD A,(VSOK)
 OR A
 JR Z,WAITFR_LOOPS
 LD HL,(FRAMES)
 LD A,(WFN)
 ADD A,L
 LD L,A
 ADC A,H
 SUB L
 LD H,A
 LD (WFAT),HL
WAITFR_NEXT:
 CALL TICK
 CALL WDONE
 RET C
 PUSH DE
 LD HL,(FRAMES)
 LD DE,(WFAT)
 OR A
 SBC HL,DE
 POP DE
 JR C,WAITFR_NEXT
 RET
WAITFR_LOOPS:
 LD A,(WFN)
 LD B,A
WAITFR_OUTER:
 PUSH BC
 LD B,0
WAITFR_INNER:
 CALL TICK
 DJNZ WAITFR_INNER
 POP BC
 DJNZ WAITFR_OUTER
 RET

POLL:
 CALL WAITW
 LD HL,GIVEW
 JR C,POLL_GIVE
 LD BC,SUB_DATA
 LD A,0E6H
 OUT (C),A
 CALL WAITW
 LD HL,GIVEC
 JR C,POLL_GIVEC
 CALL READB
 LD HL,GIVER
 JR C,POLL_GIVER1
 LD (LFLAGS),A
 CALL READB
 LD HL,GIVER
 JR C,POLL_GIVER2
 LD (LASCII),A
 CALL ADDPAIR
 LD HL,(POLLS)
 INC HL
 LD A,H
 OR L
 JR Z,POLL_MANY                 ; (65535 at most)
 LD (POLLS),HL
POLL_MANY:
 LD A,(LASCII)
 LD E,A
 LD A,(LFLAGS)
 BIT 6,A
 JR NZ,POLL_UP
 LD A,(DOWN)                    ; a new key: a star now, when watched
 OR A
 JR NZ,KEYDOWN
 LD A,(LIVE)
 OR A
 JR Z,KEYDOWN
 LD A,'*'
 CALL PUTC
 JR KEYDOWN
POLL_UP:
 XOR A
 LD (DOWN),A
 RET
POLL_GIVEC:                     ; how far an E6H got (step 9 reads its
 LD A,1                         ;  answer apart): 1 written,
 JR POLL_PEND                   ;  not taken; 2 taken, no answer yet; 3 its
POLL_GIVER1:                    ;  second byte not yet
 LD A,2
 JR POLL_PEND
POLL_GIVER2:
 LD A,3
POLL_PEND:
 LD (E6PEND),A
POLL_GIVE:
 INC (HL)
 JR NZ,POLL_GIVEN
 DEC (HL)
POLL_GIVEN:
 LD HL,(FIRSTG)
 LD A,H
 AND L
 INC A
 RET NZ
 LD HL,(FRAMES)
 LD (FIRSTG),HL
 RET

; LFLAGS, LASCII: kept if not seen before in this window (6 at most).
ADDPAIR:
 LD HL,PAIRS
 LD A,(NPAIRS)
 OR A
 JR Z,AP_ADD
 LD B,A
AP_CMP:
 LD A,(LFLAGS)
 CP (HL)
 INC HL
 JR NZ,AP_NEXT
 LD A,(LASCII)
 CP (HL)
 RET Z
AP_NEXT:
 INC HL
 DJNZ AP_CMP
 LD A,(NPAIRS)
 CP 6
 RET NC
AP_ADD:
 LD A,(LFLAGS)
 LD (HL),A
 INC HL
 LD A,(LASCII)
 LD (HL),A
 LD HL,NPAIRS
 INC (HL)
 RET

; E = a key down now: counted once until it goes up (up to 8 kept).
KEYDOWN:
 LD A,(DOWN)
 OR A
 RET NZ
 INC A
 LD (DOWN),A
 LD HL,NKEYS
 LD A,(HL)
 INC (HL)
 CP 8
 RET NC
 LD HL,KLIST
 ADD A,L
 LD L,A
 ADC A,H
 SUB L
 LD H,A
 LD (HL),E
 RET

; Wait until the sub CPU takes a byte. CF: gave up (65536 tries, as the IDE).
WAITW:
 LD DE,0
WAITW_NEXT:
 LD BC,PPI_B
 IN A,(C)
 AND 040H
 RET Z
 CALL TICK
 DEC DE
 LD A,D
 OR E
 JR NZ,WAITW_NEXT
 SCF
 RET
; -> A = the sub CPU's byte. CF: gave up.
READB:
 LD DE,0
READB_NEXT:
 LD BC,PPI_B
 IN A,(C)
 AND 020H
 JR Z,READB_GOT
 CALL TICK
 DEC DE
 LD A,D
 OR E
 JR NZ,READB_NEXT
 SCF
 RET
READB_GOT:
 LD BC,SUB_DATA
 IN A,(C)
 OR A
 RET

CLRPOLL:
 LD HL,PSTATE
 LD B,PSTATE_LEN
CLRPOLL_NEXT:
 LD (HL),0
 INC HL
 DJNZ CLRPOLL_NEXT
 LD HL,0FFFFH
 LD (FIRSTG),HL
 RET

; P=answers W/C/R=gave up waiting to send, after the command, to read;
; G=frame of the first give-up; K=keys (their codes); AN=the answers seen
; (flags, ASCII).
POLLSHOW:
 CALL PRINTI
 DB "  P=",0
 LD HL,(POLLS)
 CALL PDEC
 CALL PRINTI
 DB " W=",0
 LD A,(GIVEW)
 CALL PDEC8
 CALL PRINTI
 DB " C=",0
 LD A,(GIVEC)
 CALL PDEC8
 CALL PRINTI
 DB " R=",0
 LD A,(GIVER)
 CALL PDEC8
 CALL PRINTI
 DB " G=",0
 LD HL,(FIRSTG)
 LD A,H
 AND L
 INC A
 JR NZ,POLLSHOW_G
 LD A,'-'
 CALL PUTC
 JR POLLSHOW_G2
POLLSHOW_G:
 CALL PDEC
POLLSHOW_G2:
 CALL CRLF
 CALL PRINTI
 DB "  ",0
 CALL KEYSHOW
 CALL CRLF
 CALL PRINTI
 DB "  AN:",0
 LD A,(NPAIRS)
 OR A
 JR Z,POLLSHOW_END
 LD B,A
 LD HL,PAIRS
POLLSHOW_PAIR:
 LD A,' '
 CALL PUTC
 LD A,(HL)
 CALL PHEX8
 INC HL
 LD A,(HL)
 CALL PHEX8
 INC HL
 DJNZ POLLSHOW_PAIR
POLLSHOW_END:
 JP CRLF

KEYSHOW:
 CALL PRINTI
 DB "K=",0
 LD A,(NKEYS)
 CALL PDEC8
 LD A,(NKEYS)
 CP 8
 JR C,KEYSHOW_N
 LD A,8
KEYSHOW_N:
 OR A
 RET Z
 LD B,A
 LD HL,KLIST
KEYSHOW_NEXT:
 LD A,' '
 CALL PUTC
 LD A,(HL)
 CALL PHEX8
 INC HL
 DJNZ KEYSHOW_NEXT
 RET

; After a time with interrupts off: a moment with them on, then the keys
; LSX took meanwhile.
AFTERDI:
 LD BC,30
 CALL WSTART
AFTERDI_WAIT:
 CALL TICK
 CALL WDONE
 JR NC,AFTERDI_WAIT
LSXGOT:
 CALL PRINTI
 DB "  LSX GOT=",0
 LD B,0
LSXGOT_NEXT:
 PUSH BC
 LD E,0FFH
 LD C,6
 CALL BDOS
 POP BC
 OR A
 JR Z,LSXGOT_END
 INC B
 LD A,B
 CP 32
 JR C,LSXGOT_NEXT
LSXGOT_END:
 LD A,B
 CALL PDEC8
 JP CRLF

; The instruction is printed: two seconds, then GO.
READY:
 CALL CRLF
 LD BC,WIN_READY
 CALL WSTART
READY_WAIT:
 CALL TICK
 CALL WDONE
 JR NC,READY_WAIT
 CALL PRINTI
 DB "  GO",0
 RET
STOPPED:
 CALL PRINTI
 DB " STOP",13,10,0
 RET

; ---- time: frames by the vertical sync, else loops -----------------------
; BC = frames: a window starts.
WSTART:
 LD (WINF),BC
WSTART0:
 PUSH AF
 PUSH HL
 LD HL,0
 LD (FRAMES),HL
 LD (ITER),HL
 XOR A
 LD (ITERHI),A
 LD A,01AH
 IN A,(01H)
 AND 080H
 LD (LASTV),A
 POP HL
 POP AF
 RET
; CF: the window is over. Keeps BC, DE.
WDONE:
 LD A,(VSOK)
 OR A
 JR Z,WDONE_LOOPS
 PUSH BC
 LD HL,(FRAMES)
 LD BC,(WINF)
 OR A
 SBC HL,BC
 POP BC
 CCF
 RET
WDONE_LOOPS:
 LD A,(ITERHI)
 CP 1
 CCF
 RET
; A frame counted at each rise of the vertical sync bit. Keeps all but F.
TICK:
 PUSH AF
 PUSH HL
 LD HL,(ITER)
 INC HL
 LD (ITER),HL
 LD A,H
 OR L
 JR NZ,TICK_V
 LD HL,ITERHI
 INC (HL)
TICK_V:
 LD A,01AH
 IN A,(01H)
 AND 080H
 LD HL,LASTV
 CP (HL)
 JR Z,TICK_END
 LD (HL),A
 OR A
 JR Z,TICK_END
 LD HL,(FRAMES)
 INC HL
 LD (FRAMES),HL
TICK_END:
 POP HL
 POP AF
 RET

; ---- printing (BDOS 02H) -------------------------------------------------
PUTC:
 PUSH AF
 PUSH BC
 PUSH DE
 PUSH HL
 LD E,A
 LD C,2
 CALL BDOS
 POP HL
 POP DE
 POP BC
 POP AF
 RET
CRLF:
 LD A,13
 CALL PUTC
 LD A,10
 JP PUTC
; The text after the CALL (0 ends it), then on after it.
PRINTI:
 EX (SP),HL
PRINTI_NEXT:
 LD A,(HL)
 INC HL
 OR A
 JR Z,PRINTI_END
 CALL PUTC
 JR PRINTI_NEXT
PRINTI_END:
 EX (SP),HL
 RET
PHEX16:
 LD A,H
 CALL PHEX8
 LD A,L
PHEX8:
 PUSH AF
 RRCA
 RRCA
 RRCA
 RRCA
 CALL PHEX4
 POP AF
PHEX4:
 AND 0FH
 ADD A,'0'
 CP '9'+1
 JR C,PHEX4_OUT
 ADD A,7
PHEX4_OUT:
 JP PUTC
PDEC8:
 PUSH HL
 LD L,A
 LD H,0
 CALL PDEC
 POP HL
 RET
; HL in decimal (keeps HL).
PDEC:
 PUSH HL
 PUSH DE
 PUSH BC
 LD B,0                         ; digits printed
 LD DE,10000
 CALL PDEC_DIGIT
 LD DE,1000
 CALL PDEC_DIGIT
 LD DE,100
 CALL PDEC_DIGIT
 LD DE,10
 CALL PDEC_DIGIT
 LD A,L
 ADD A,'0'
 CALL PUTC
 POP BC
 POP DE
 POP HL
 RET
PDEC_DIGIT:
 LD A,'0'-1
PDEC_SUB:
 INC A
 OR A
 SBC HL,DE
 JR NC,PDEC_SUB
 ADD HL,DE
 CP '0'
 JR NZ,PDEC_PUT
 INC B
 DEC B
 RET Z
PDEC_PUT:
 INC B
 JP PUTC

; ---- data ----------------------------------------------------------------
IFF0:        DB 0
SAVEI:       DB 0
VSOK:        DB 0
RATE:        DB 0
LIVE:        DB 0
SECS:        DB 0
NEXTSEC:     DW 0
OFFOK:       DB 0
SUBARG:      DB 0                   ; 1: an E4H sent, its vector not yet
SUBWR:       DB 0                   ; SUBOUT: 1 when the byte was written
ONOK:        DB 0
NGOT3:       DB 0
GOT3:        DS 6                   ; the first two the sub CPU sent unasked
GOTX:        DS 3
WFN:         DB 0
WFAT:        DW 0
WINF:        DW 0
FRAMES:      DW 0
ITER:        DW 0
ITERHI:      DB 0
LASTV:       DB 0
TICKS:       DW 0
SAVECH0:     DW 0
PSTATE:
POLLS:       DW 0
GIVEW:       DB 0
GIVEC:       DB 0
GIVER:       DB 0
LFLAGS:      DB 0
LASCII:      DB 0
NPAIRS:      DB 0
E6PEND:      DB 0                   ; POLL_PEND
PAIRS:       DS 12
DOWN:        DB 0
NKEYS:       DB 0
KLIST:       DS 8
PSTATE_LEN   EQU $-PSTATE
FIRSTG:      DW 0
PROG_END:
