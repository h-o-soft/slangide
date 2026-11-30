; x1 kernel - running the compiled program and coming back.
; The program is a COM at 0100H in the output pages
; (PG_OUT0..: run address 0000H-DFFFH). The IDE's 0100H-3FFFH is kept in
; PG_SAVE0.. (RUNGATE.ASM says why that is enough), the reserved area (RUNGATE.ASM) goes to RT_BASE, and the
; program runs as LSX would run it; the gate brings the IDE back and comes to
; K_RETURN (the jump table's 014BH).

; HL = entry (ORG), DE = the stack guard (CV_STACKLOW): run the image the
; compiler left. Returns only when the run is refused (K_LASTRUN: RI_REASON
; 0FEH, RI_STEP 'R', RI_CODE: 1 = not ORG 0100H, 2 = no code, 3 = a page
; is not in the storage, 4 = the sub CPU did not take LSX's key vector).
K_RUNIMAGE:
 PUSH DE
 PUSH HL
 LD HL,K_GATE                   ; the gate and the loader in place (CA00H-
 LD DE,RT_BASE                  ;  CEFFH: CX1's copies, the compiler done with
 LD BC,G_END-RT_BASE            ;  them, and free), their fields filled below
 LDIR
 LD HL,K_LOADER
 LD DE,LOAD_AT
 LD BC,G_LOAD_END-LOAD_AT
 LDIR
 POP HL
 LD B,1
 LD DE,0100H
 OR A
 SBC HL,DE
 JP NZ,K_RUN_REFUSE
 INC B
 LD HL,(K_IDEBLK+IDE_CODEEND)
 OR A
 SBC HL,DE
 JP Z,K_RUN_REFUSE
 JP C,K_RUN_REFUSE
 LD (G_LEN),HL
 LD IX,G_EMMOUT                 ; the EMM's addresses of the pages (EM_PT:
 LD E,PG_OUT0                   ;  each 8K is in a row in the EMM, the pages
 LD B,PG_OUTN                   ;  need not be)
 CALL K_RUN_PAGES
 LD B,3
 JP C,K_RUN_REFUSE
 LD IX,G_EMMSAVE
 LD E,PG_SAVE0
 LD B,PG_SAVEN
 CALL K_RUN_PAGES
 LD B,3
 JP C,K_RUN_REFUSE
 POP DE
 LD (G_GUARD),DE
 CALL K_KEYSON                  ; LSX's key interrupt for the program:
 JR NC,K_RUNIMAGE_KEYS          ;  not taken, the program does not start
 CALL K_KEYSOFF                 ; ; the IDE's keys back: the run
 LD DE,K_MSG_NOKEYS             ;  refused, code 4, the text kept (in E:'s swap
 JP C,K_ABORT                   ;  file it has no copy); else out
 PUSH DE                        ; (K_RUN_REFUSE's POP DE)
 LD B,4
 JP K_RUN_REFUSE
K_RUNIMAGE_KEYS:
 CALL K_SFLUSH                  ; the window written back, then none
 LD A,0FFH
 LD (WIN_PAGE),A
 LD DE,CMDLINE                  ; the transfer address as LSX gives a COM
 LD C,01AH                      ;  (the IDE's is K_XFER)
 CALL K_BDOSCALL
 LD HL,LSX_CRTCD                ; the screen in LSX's mode, as LSX gives a COM
 CALL S_CRTCSET                 ;  (the IDE's is 80 x 25)
                                ; (the palette as the IDE's screen has it, the
                                ;  graphics hidden: a program shows them itself,
                                ;  GRDISP(1))
 LD E,00CH                      ; and clear, LSX's cursor at the top left: the
 LD C,002H                      ;  program's output not over the editor's screen
 CALL K_BDOSCALL                ;  (as the Next's; CSCP: LSX-Dodgers' 0CH
                                ;  blanks its rows, colour 07H, cursor at 000H)
 DI
 LD HL,(BDOS+1)                 ; the gate's fields
 LD (G_BDOS+1),HL
 LD (G_BDOSEI+8),HL
 LD (G_BDOSEI_ON+1),HL
 LD HL,K_PAGE0                  ; (0000H-0007H, 0066H-0068H)
 LD DE,G_PAGE0
 LD BC,11
 LDIR
 LD HL,(LSX_INTTAB+2)
 LD (G_CTC1),HL
 LD A,(K_IREG)
 LD (G_IREG),A
 LD HL,K_RUNINFO_RUN            ; the record: no return yet (the kept IDE has
 LD DE,T_RUNINFO                ;  it, should the program never come back)
 LD BC,RI_SIZE
 LDIR
 EXX                            ; 0100H-3FFFH kept, with its CRC
 LD DE,0FFFFH
 EXX
 LD HL,0100H
 LD DE,SAVE_END-0100H
 LD IX,G_EMMSAVE
 LD IY,K_MOVEOUT
 CALL G_MOVE
 EXX
 LD (G_SUM),DE
 EXX
 LD BC,0FF5FH                   ; LSX's buffers written out and dropped: after
 LD D,0FFH                      ;  the keep (in the hard disk's files, a part of
 CALL K_BDOSCALL                ;  a sector may be left in LSX's buffer), with
                                ;  the IDE's warm boot still (one there ends
                                ;  the IDE, its files gone)
 CALL K_RUNTICK                 ; (the CTC watch. After the keep: a
                                ;  keep in the hard disk's files that fails
                                ;  ends the IDE, LSX's entry not taken yet)
 LD HL,RT_BASE                  ; page 0 for the program: the BDOS through
 LD (BDOS+1),HL                 ;  RT_BDOS, the warm boot to the gate, no
 LD HL,G_WBOOT                  ;  command line, the default FCBs with no
 LD (00001H),HL                 ;  name (0066H is in the FCB: never written
 LD HL,0005CH                   ;  as the NMI's)
 LD B,00080H-0005CH
K_RUNIMAGE_FCB:
 LD (HL),0
 INC HL
 DJNZ K_RUNIMAGE_FCB
 LD HL,0005DH
 CALL K_RUN_BLANK
 LD HL,0006DH
 CALL K_RUN_BLANK
 XOR A
 LD (00080H),A
 LD A,13
 LD (00081H),A
 LD SP,RT_END
 JP G_LOAD
K_RUN_REFUSE:                   ; B = code
 POP DE
 LD HL,T_RUNINFO
 LD (HL),0FEH                   ; RI_REASON
 INC HL
 LD (HL),0
 INC HL
 LD (HL),0
 INC HL
 LD (HL),'R'                    ; RI_STEP
 INC HL
 LD (HL),B                      ; RI_CODE
 RET
; G_MOVE's loop RAM -> EMM (BC = the EMM's data, HL = RAM, DE = count), as
; the gate's G_MOVEIN: the CRC in D'E'.
K_MOVEOUT:
 LD A,(HL)
 OUT (C),A
 INC HL
 EXX
 CALL G_CRC
 EXX
 DEC DE
 LD A,D
 OR E
 JR NZ,K_MOVEOUT
 RET

; HL = an FCB's name: 11 blanks.
K_RUN_BLANK:
 LD B,11
K_RUN_BLANK_NEXT:
 LD (HL),' '
 INC HL
 DJNZ K_RUN_BLANK_NEXT
 RET
; E = the first page, B = how many, IX = where their EMM addresses go.
; CF: one is not in the storage.
K_RUN_PAGES:
K_RUN_PAGES_NEXT:
 CALL EM_PAGEADDR
 RET C
 LD (IX+0),L
 LD (IX+1),H
 LD (IX+2),A
 INC IX
 INC IX
 INC IX
 INC E
 DJNZ K_RUN_PAGES_NEXT
 RET

; Back from the gate (K_RETURN_JP): the IDE's 0100H-3FFFH is in place again
; as it was kept, with interrupts off; the text VRAM is the program's. The
; record (K_LASTRUN) from the gate's fields, the IDE's drive and folder, the
; parts in the storage checked (K_CHECKPARTS) while the program's screen is
; shown, then a key (one let go first), the parts read from
; SLANGIDE.DAT again if one differs (the program wrote the EMM),
; the IDE's screen, and the component that started
; the run (the editor). A warm boot until it starts: K_RETURN_LSX.
K_RETURN:
 DI
 LD SP,K_STACK_TOP
 LD A,SCR_ROWS                  ; (the kept copy had the compiler's rows; its
 LD (S_ROWS),A                  ;  stack's in the rest, blanked before the
 LD HL,CSTK_LOW                 ;  copy is shown again: K_BACKSCREEN)
 LD B,SCR_ROWS-C_ROWS
 CALL S_BLANK
 CALL F_FORGET                  ; (the program may have changed folders)
 XOR A                          ; the IDE's screen not yet back (each run)
 LD (K_RETBACK),A
 LD HL,K_RETURN_LSX             ; a warm boot from now to the editor (a write
 LD (00001H),HL                 ;  that fails): said, then out
 LD A,1
 LD (K_AFTERRUN),A
 CALL EM_FORGET                 ; (the gate moved the EMM's port)
 LD A,0FFH
 LD (WIN_PAGE),A
 XOR A
 LD (WIN_DIRTY),A
 LD HL,G_REASON
 LD DE,T_RUNINFO
 LDI                            ; RI_REASON
 LD C,0
 LD A,(G_STACK)
 OR A
 JR Z,K_RETURN_INFILE
 LD C,RF_STACK
K_RETURN_INFILE:
 LD A,(G_INCRIT)
 OR A
 JR Z,K_RETURN_OPEN
 LD A,C                         ; a warm boot inside a file function: a close
 OR RF_INFILE+RF_OPEN           ;  may have been cut off (FOPEN on an open
 LD C,A                         ;  fnum clears its bit first)
K_RETURN_OPEN:
 LD A,(G_LEFT)
 LD (T_RUNINFO+RI_CLOSED),A     ; (RT_FILES after the close)
 OR A
 JR NZ,K_RETURN_LEFT
 LD A,(G_HOOKS)                 ; a close cut off by a warm boot (its bit was
 CP 2                           ;  cleared before the close)
 JR C,K_RETURN_FLAGS
K_RETURN_LEFT:
 LD A,C
 OR RF_OPEN
 LD C,A
K_RETURN_FLAGS:
 LD A,C
 LD (T_RUNINFO+RI_FLAGS),A
 LD HL,K_PAGE0+8                ; 0066H-0068H as they were (the default FCB's
 LD DE,00066H                   ;  while the program ran)
 LD BC,3
 LDIR
 CALL K_REHOME                  ; the IDE's drive and folder (the program may
                                ;  have moved)
 CALL K_KEYSOFF                 ; the sub CPU's key interrupt off again (the
 LD DE,K_MSG_NOKEYS             ;  gate gave I and IM 2 back to LSX's)
 JP C,K_ABORT
 CALL K_SCANKEY                 ; a key down now is the program's (BREAK): it
 SUB 1                          ;  does not count until let go (K_RETPOLL)
 SBC A,A
 AND 1
 LD (K_RETSTATE),A
 CALL K_CHECKPARTS
 SBC A,A
 LD (K_PARTSBAD),A
 LD A,(T_RUNINFO+RI_REASON)     ; stopped by BREAK (RR_BREAK: the CTC's
 CP RR_BREAK                    ;  watch, the runtime's checks): back without
 JR NZ,K_RETURN_CHECKED         ;  a key (the program's screen with
 LD A,(G_HOOKS)                 ;  no word looked like a lost key); not when a
 CP 2                           ;  warm boot came in the close after it (LSX's
 JR C,K_RETURN_PRESSED          ;  "Error!" stays to be read)
K_RETURN_CHECKED:
 LD A,(K_RETSTATE)              ; a key pressed while they were checked: that
 CP 2                           ;  is the key back (CSCP: it was lost)
 JR Z,K_RETURN_PRESSED
 DEC A                          ; none down since the check began: a key down
 JR Z,K_RETURN_WAIT             ;  now is new
K_RETURN_UP0:                   ; the program's screen until a key: the one
 CALL K_SCANKEY                 ;  down now let go first
 OR A
 JR NZ,K_RETURN_UP0
K_RETURN_WAIT:
 CALL K_SCANKEY
 OR A
 JR Z,K_RETURN_WAIT
K_RETURN_PRESSED:
 CALL K_BACKSCREEN              ; the IDE's screen again (if not already)
K_RETURN_UP:                    ; the key that ended the wait let go
 CALL K_SCANKEY
 OR A
 JR NZ,K_RETURN_UP
 LD A,(K_PARTSBAD)
 OR A
 JR Z,K_RETURN_HOME
 LD HL,K_MSG_REREAD            ; (said: it takes a while)
 CALL K_PUTS
 LD A,1                         ; SLANGIDE.DAT again, the editor's data kept
 LD (D_KEEPDATA),A              ;  (as K_RUNCOMP_BAD)
 CALL D_LOAD
 LD A,0
 LD (D_KEEPDATA),A
 JP C,K_ABORT
K_RETURN_HOME:
 LD A,(K_IDEBLK+IDE_HOME)
 LD B,METHOD_BANK
 JP K_RUNCOMP
; LSX warm booted while the IDE came back (a disk it could not write: its
; 5FH, 0EH, 5AH): the warm boot LSX's again, said, and the IDE ends.
; It stays the warm boot through K_ABORT's own calls: a second one (the swap
; file's removal, say) puts back the drive LSX had (K_DRIVEBACK),
; a third goes straight on; then page 0 as LSX gave it and LSX
;.
K_RETURN_LSX:
 DI
 LD SP,K_STACK_TOP
 LD HL,K_LSXSEEN
 LD A,(HL)
 INC (HL)
 OR A
 JR Z,K_RETURN_LSX_FIRST
 DEC A
 JP NZ,K_ABORT_RESTORE
 CALL K_DRIVEBACK
 JP K_ABORT_RESTORE
K_RETURN_LSX_FIRST:
 LD DE,K_MSG_RETLSX
 LD C,9
 CALL BDOS
 DI
 LD DE,0
 JP K_ABORT
K_MSG_RETLSX: DB "SLANGIDE: LSX stopped after the run (a disk error?); the IDE ends.",13,10,"$"

; The IDE's parts in the storage (the editor's code, the compiler's pages,
; SLANGX1.SLB's) against their CRCs as the build made
; them (edsize.inc): CF when one differs. Each is read into the window's RAM
; (none in it after a run). The compiler's only when SLANGIDE.DAT has it; a
; part of no bytes (an SLB page past its end) is passed over.
K_CHECKPARTS:
 LD IX,K_PARTS
K_CHECKPARTS_NEXT:
 LD A,(IX+0)
 CP 0FFH
 RET Z                          ; (NC)
 CP 0FEH
 JR NZ,K_CHECKPARTS_ONE
 LD A,COMP_COMPILER
 CALL K_COMPLEN
 RET Z                          ; (NC: Z from K_COMPLEN, carry clear)
 INC IX
 JR K_CHECKPARTS_NEXT
K_CHECKPARTS_ONE:
 LD C,(IX+1)
 LD B,(IX+2)
 LD A,B
 OR C
 JR Z,K_CHECKPARTS_SKIP
 LD A,(IX+0)                    ; (the page)
 PUSH BC
 LD HL,0
 LD DE,WIN_BASE
 CALL K_SREAD
 POP BC
 RET C
 LD HL,WIN_BASE
 CALL K_CODECRC
 LD L,(IX+3)
 LD H,(IX+4)
 OR A
 SBC HL,DE
 SCF
 RET NZ
K_CHECKPARTS_SKIP:
 LD DE,5
 ADD IX,DE
 JR K_CHECKPARTS_NEXT
K_PARTS:     ; page, length, CRC; 0FEH: the compiler's from here; 0FFH ends
 DB PG_EDIT0
 DW 02000H,K_EDIT0_CRC
 DB PG_EDIT1
 DW K_EDIT1_LEN,K_EDIT1_CRC
 DB PG_EX1                        ; (the editor's helper part)
 DW K_EX1_LEN,K_EX1_CRC
 DB 0FEH
 DB PG_COMP0
 DW 02000H,K_COMP0_CRC
 DB PG_COMP1
 DW 02000H,K_COMP1_CRC
 DB PG_COMP2
 DW 02000H,K_COMP2_CRC
 DB PG_COMP3
 DW 02000H,K_COMP3_CRC
 DB PG_COMP4
 DW 02000H,K_COMP4_CRC
 DB PG_COMPX
 DW K_COMPX_LEN,K_COMPX_CRC
 DB PG_SLB0
 DW K_SLB0_LEN,K_SLB0_CRC
 DB PG_SLB0+1
 DW K_SLB1_LEN,K_SLB1_CRC
 DB PG_SLB0+2
 DW K_SLB2_LEN,K_SLB2_CRC
 DB PG_SLB0+3
 DW K_SLB3_LEN,K_SLB3_CRC
 DB PG_SLB0+4
 DW K_SLB4_LEN,K_SLB4_CRC
 DB PG_SLB0+5
 DW K_SLB5_LEN,K_SLB5_CRC
 DB PG_SLB0+6
 DW K_SLB6_LEN,K_SLB6_CRC
 DB PG_SLB0+7
 DW K_SLB7_LEN,K_SLB7_CRC
 DB 0FFH
K_PARTSBAD:  DB 0                   ; 0FFH: a part differs (K_CHECKPARTS)
K_RETSTATE:  DB 0                   ; K_RETPOLL: 0 a key down from before, 1 none
                                    ;  down since, 2 a key pressed since

; While the parts are checked after a run (K_CODECRC, every 1K): a key let go
; and then pressed is kept as the key back (K_RETSTATE 2). Keeps BC, DE, HL,
; IX.
K_RETPOLL:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 CALL K_SCANKEY
 LD HL,K_RETSTATE
 OR A
 JR NZ,K_RETPOLL_DOWN
 LD A,(HL)                      ; none down: a key from before is let go
 OR A
 JR NZ,K_RETPOLL_END
 INC (HL)
 JR K_RETPOLL_END
K_RETPOLL_DOWN:
 LD A,(HL)
 DEC A
 JR NZ,K_RETPOLL_END
 LD (HL),2
 CALL K_BACKSCREEN              ; the key back: the IDE's screen now, the check
                                ;  goes on (it did not look stuck)
K_RETPOLL_END:
 POP IX
 POP HL
 POP DE
 POP BC
 RET
K_LSXSEEN:   DB 0                   ; K_RETURN_LSX's entries so far

; The key that ends the program's screen: the IDE's screen again, once a run
; (K_RETBACK), a line said under what the compiler left. Keeps BC, DE, HL,
; IX (S_AGAIN: the CRTC, the palette, the text VRAM only: a CRC under way
; is not touched).
K_BACKSCREEN:
 LD A,(K_RETBACK)
 OR A
 RET NZ
 INC A
 LD (K_RETBACK),A
 PUSH BC
 PUSH DE
 PUSH HL
 LD HL,K_MSG_BACK
 CALL K_PUTSQ
 CALL S_AGAIN
 POP HL
 POP DE
 POP BC
 RET
K_RETBACK:   DB 0                   ; 1: K_BACKSCREEN done this run
K_MSG_BACK:  DB "Back to the IDE...",13,0
K_MSG_REREAD: DB "Reading SLANGIDE.DAT again...",13,0

; The record while the program runs: no return yet.
K_RUNINFO_RUN: DB 0FFH,0,0,0,0,0,0,0

; On a turbo (LSX's _CTC its own CTC), with X1_CTCBREAK:
; the gate's G_TICK on CTC channel 0 (timer, 256 x 256 clocks: about 61 a
; second; its vector is LSX's, EEC0H), RT_BDOS through G_BDOSEI. Else
; G_CTC0V 0 and RT_BDOS straight to LSX's (as before). Interrupts
; are off: the first tick comes after the loader's EI.
K_RUNTICK:
 LD HL,0
 LD (G_CTC0V),HL
 LD A,X1_CTCBREAK
 OR A
 RET Z
 LD HL,(LSX_CTC)
 LD DE,TURBO_CTC2
 OR A
 SBC HL,DE
 RET NZ
 LD HL,G_BDOSEI
 LD (G_BDOS+1),HL
 LD HL,(LSX_INTTAB)
 LD (G_CTC0V),HL
 LD HL,G_TICK
 LD (LSX_INTTAB),HL
 LD BC,CTC_CH0
 LD A,0A5H                      ; interrupt, timer, by 256, time constant next
 OUT (C),A
 XOR A                          ; 256
 OUT (C),A
 RET
