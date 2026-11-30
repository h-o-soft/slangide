; x1 editor helper (EX1): code the editor does not keep in its two
; pages, read from PG_EX1 into EX1_BASE (CDATA_BASE's page: the compiler's,
; free while the editor runs) when it is called (ehost_backup.inc X_EX1).
; Now: the run's backup record (layout.inc BK_*), in the EMM form only (the
; storage is the EMM as it is: its text pages stay through an IPL reset; the
; record in PG_SAVE0 0000H-007FH). The SWP form (the storage in
; E:SLANGIDE.SWP, made again at each start) has none: nothing is written,
; nothing asked. X_BKRUN before ESC R's compile, X_BKBACK after the result,
; X_BKSTART at the first start. Its work RAM is BK_TAB.. (above the part).

 INCLUDE "layout.inc"
 INCLUDE "kapi.inc"
 INCLUDE "common/editor/EVARS.inc"
 INCLUDE "host/ehost.inc"

 ORG EX1_BASE
 JP X_BKRUN                     ; +0
 JP X_BKBACK                    ; +3
 JP X_BKSTART                   ; +6
 DB "SLE2"                      ; +9: the part's mark (X_EX1 checks it)
 JP X_SCRBACK                   ; +13: after a run
 JP X_SCRSAVE                   ; +16: the first start
 JP X_SCRQUIT                   ; +19: ESC Q
 JP X_SCROLLGO                  ; +22: a line's scroll (called straight
                                ;  while EX1 is there: ehost_screen.inc X_SCROLL)
 JP X_ENTERED                   ; +25: at each E_ENTER (E_PALETTE)

; ---- the screen -----------------------------------------------
; Before a run the IDE touches nothing; back in the IDE the screen
; is made whole whatever the program left; ESC Q gives LSX its screen as it
; was at the IDE's start (LSX's table, from which its warm boot sets the
; CRTC); the palette as the IDE's screen has it.

; After a run (the kernel's S_AGAIN has set R0-R11, the mode and drawn the
; IDE's 25 rows): R12-R15, the priority, the turbo's 1FB0H; the text past
; the IDE's rows; the graphics (both banks on a turbo).
X_SCRBACK:
 CALL K_IDEBLOCK                ; only when ESC R ran the program (the result
 INC HL                         ;  IR_OK; here from the editor's
 LD A,(HL)                      ;  X_SCRBACK)
 CP IDE_RUN
 RET NZ
 INC HL
 LD A,(HL)
 CP IR_OK
 RET NZ
 CALL X_SCRREGS
 CALL X_PALHIDE                 ; again: the kernel's S_AGAIN wrote it while a
                                ;  turboZ's analog mode (1FB0H bit 7) could take
                                ;  it
 LD BC,TVRAM+SCR_ROWS*SCR_COLS+SCR_COLS   ; (row 24 is the kernel's: S_ROW24)
 LD DE,0800H-(SCR_ROWS+1)*SCR_COLS
 LD A,' '
 CALL X_SCRFILL
 LD BC,AVRAM+SCR_ROWS*SCR_COLS+SCR_COLS
 LD DE,0800H-(SCR_ROWS+1)*SCR_COLS
 LD A,007H                      ; (white, as the kernel's row 24)
 CALL X_SCRFILL
 CALL X_GDISK                   ; G: (LSX's RAM disk) in the graphics:
 RET NZ                         ;  kept
 CALL X_GRCLEAR                 ; bank 0 (the one LSX and the IDE use)
 CALL X_ISTURBO
 RET NZ
 CALL X_CRTMODE                 ; bank 1 as well (1FD0H bit 4: the bank the
 OR 010H                        ;  CPU reaches; bit 3 is the one shown),
                                ;  then bank 0 again
 LD BC,CRT_MODE
 OUT (C),A
 CALL X_GRCLEAR
 CALL X_CRTMODE
 LD BC,CRT_MODE
 OUT (C),A
 RET

; The first start: LSX's CRTC table (it sets the CRTC from it at its warm
; boot) as it is before anything ran.
X_SCRSAVE:
 LD HL,LSX_CRTCD
 LD DE,X_LSXCRTC
 LD BC,16
 LDIR
 LD A,(LSX_HEIGHT)              ; (WIDTH sets it too)
 LD (X_LSXHEIGHT),A
 LD A,1
 LD (X_LSXSAVED),A
 RET

; ESC Q: the text's registers (X_TEXTREGS) and LSX's table back (a
; program's WIDTH changed it). Not kept: LSX's table as it is (its warm
; boot, JP 0). The graphics not touched: the palette as the
; IDE's screen has it, the graphics hidden (before, the standard one,
; which showed a real X1's graphics, what was drawn there, over LSX's text);
; the priority and the turbo's 1FB0H as they are (back in the editor after
; a run X_SCRBACK made them 0; a turboZ's 1FB0H made digital again would
; show its digital palette).
X_SCRQUIT:
 CALL X_TEXTREGS
 LD A,(X_LSXSAVED)
 OR A
 RET Z
 LD HL,X_LSXCRTC
 LD DE,LSX_CRTCD
 LD BC,16
 LDIR
 LD A,(X_LSXHEIGHT)
 LD (LSX_HEIGHT),A
 RET

; NZ: G: holds LSX's RAM disk (K_HOSTINFO HI_GDISK, found at the start).
X_GDISK:
 CALL K_HOSTINFO
 LD DE,HI_GDISK
 ADD HL,DE
 LD A,(HL)
 OR A
 RET

; CRTC R12-R15 0 (the display's start, the cursor), the priority 0, the
; turbo's 1FB0H 0 (Z compatible: SLANG's GRDISP writes the same).
X_SCRREGS:
 CALL X_TEXTREGS
 LD BC,01300H                   ; the priority
 XOR A
 OUT (C),A
 CALL X_ISTURBO
 RET NZ
 LD BC,01FB0H                   ; the turboZ's mode: digital palette
 XOR A
 OUT (C),A
 RET

; The text's registers (ESC Q too): R12-R15 (the
; display's start, the cursor) 0; a turbo's text transparency (1FE0H) off
; and its Kanji selectors 0.
X_TEXTREGS:
 LD A,12
X_TEXTREGS_NEXT:
 LD BC,CRTC_ADDR
 OUT (C),A
 INC C
 LD E,0
 OUT (C),E
 INC A
 CP 16
 JR NZ,X_TEXTREGS_NEXT
 CALL X_ISTURBO
 RET NZ
 LD BC,01FE0H                   ; the turbo's text transparency off
 XOR A
 OUT (C),A
 LD BC,03800H                   ; the turbo's Kanji selectors 0 (a cell with
 LD DE,0800H                    ;  bit 7 shows a Kanji; a plain X1
 JP X_SCRFILL                   ;  has its text there again: turbo only)

; The palette all black (the graphics hidden, as the kernel's S_GHIDE).
X_PALHIDE:
 LD BC,PALETTE_B
 XOR A
 OUT (C),A
 INC B
 OUT (C),A
 INC B
 OUT (C),A
 RET

; Z: a turbo (LSX's _CTC is the turbo's CTC: as KSTART.ASM KS_DMAPROBE).
X_ISTURBO:
 LD HL,(LSX_CTC)
 LD DE,TURBO_CTC2
 OR A
 SBC HL,DE
 RET

; -> A = the mode the kernel's S_AGAIN wrote (SCREEN.ASM S_C8025L / H).
X_CRTMODE:
 LD BC,CRT_SWITCH
 IN A,(C)
 RRCA
 LD A,020H
 RET C
 LD A,023H
 RET

; BC = I/O address, DE = count, A = value.
X_SCRFILL:
 OUT (C),A
 INC BC
 DEC DE
 LD H,A
 LD A,D
 OR E
 LD A,H
 JR NZ,X_SCRFILL
 RET

; The graphics' three planes (I/O 4000H-FFFFH) 0.
X_GRCLEAR:
 LD BC,04000H
 XOR A
X_GRCLEAR_NEXT:
 OUT (C),A
 INC BC
 CP B                           ; (B 00H: past FFFFH)
 JR NZ,X_GRCLEAR_NEXT
 RET

; Before ESC R's compile (the text contiguous: E_LEAVE): the record (state
; 1). The SWP form: none. CF: not to run, HL = the message.
X_BKRUN:
 CALL X_BKSWP
 RET NZ                         ; (NC)
 CALL X_BKTABLE
 LD HL,BK_REC                   ; the record: 0 first, then its fields
 LD DE,BK_REC+1
 LD BC,BK_SIZE-1
 LD (HL),0
 LDIR
 LD HL,X_BKMAGIC
 LD DE,BK_REC
 LD BC,4
 LDIR
 LD A,1
 LD (BK_REC+BK_STATE),A
 LD HL,(E_LEN)
 LD (BK_REC+BK_LEN),HL
 CALL X_BKTEXT
 LD (BK_REC+BK_CRC),DE
 LD A,(E_NL)
 LD (BK_REC+BK_NL),A
 LD A,(E_DIRTY)
 LD (BK_REC+BK_DIRTY),A
 LD HL,(E_SAVCUR)
 LD (BK_REC+BK_CUR),HL
 LD HL,E_NAME
 LD DE,BK_REC+BK_NAME
 LD BC,39                       ; (the 40th stays 0)
 LDIR
 LD HL,E_DIR
 LD DE,BK_REC+BK_DIR
 LD BC,63
 LDIR
 CALL X_BKPUT
 LD HL,X_BKMSG_FAIL
 RET C
 LD A,1
 LD (X_BKPEND),A
 OR A
 RET

; After a result (E_RESULT): the record this run wrote (state 1): the text
; checked against it ("changed by the program"), and it is marked done.
; -> HL = what to add to the message (X_BKSAY), or 0.
X_BKBACK:
 XOR A
 LD (X_BKSAY),A
 CALL X_BKTABLE
 CALL X_BKGET                   ; the record gone or not "a run" (the program
 JR C,X_BKBACK_UNSURE           ;  wrote the EMM): the text cannot be checked:
 LD A,(BK_REC+BK_STATE)         ;  taken as changed
 DEC A
 JR NZ,X_BKBACK_UNSURE
 LD HL,(E_LEN)
 LD DE,(BK_REC+BK_LEN)
 OR A
 SBC HL,DE
 JR NZ,X_BKBACK_CHANGED
 CALL X_BKTEXT                  ; (the editor's gap is at the cursor by now:
 LD HL,(BK_REC+BK_CRC)          ;  the text in its order)
 OR A
 SBC HL,DE
 JR Z,X_BKBACK_DONE
X_BKBACK_CHANGED:
 LD HL,X_BKMSG_CHANGED
X_BKBACK_MARK:                  ; (the editor: changed, and the map and the
 PUSH HL                        ;  line table not of this text: as
 LD A,1                         ;  E_CHANGED)
 LD (E_DIRTY),A
 CALL K_IDEBLOCK
 LD DE,IDE_LINESOK
 ADD HL,DE
 LD (HL),0
 POP HL
 CALL X_BKADD
X_BKBACK_DONE:
 LD A,2
 LD (BK_REC+BK_STATE),A
 CALL X_BKPUT
 LD HL,X_BKMSG_NOTDONE
 CALL C,X_BKADD
X_BKBACK_SAID:
 LD HL,X_BKSAY
 LD A,(HL)
 OR A
 RET NZ
 LD H,A
 LD L,A
 RET

X_BKBACK_UNSURE:
 LD HL,X_BKMSG_UNSURE
 JR X_BKBACK_MARK

; HL = a message's part, added to X_BKSAY.
X_BKADD:
 LD DE,X_BKSAY
X_BKADD_END:
 LD A,(DE)
 OR A
 JR Z,X_BKCAT
 INC DE
 JR X_BKADD_END
; HL = a string, DE = where: copied with its NUL -> DE at that NUL.
X_BKCAT:
 LD A,(HL)
 LD (DE),A
 OR A
 RET Z
 INC HL
 INC DE
 JR X_BKCAT

; The first start (E_FIRST, before E_ENTER): a run that never came back (an
; IPL reset): its text offered back. The SWP form: never (the storage is
; made again). -> HL = a message to show, or 0.
X_BKSTART:
 CALL X_BKSWP
 JP NZ,X_BKSTART_QUIET
 CALL X_BKTABLE
 CALL X_BKGET
 JP C,X_BKSTART_QUIET
 LD A,(BK_REC+BK_STATE)
 DEC A
 JP NZ,X_BKSTART_QUIET
 LD HL,(BK_REC+BK_LEN)
 LD A,H
 OR L
 JP Z,X_BKSTART_QUIET           ; nothing to give back
 LD B,H                         ; the text pages: the run's text?
 LD C,L
 LD HL,0
 LD DE,0FFFFH
 CALL X_BKRANGE
 LD HL,(BK_REC+BK_CRC)
 OR A
 SBC HL,DE
 JP NZ,X_BKSTART_QUIET          ; not the text the run had
 CALL K_CLS
 LD HL,X_BKMSG_ASK1
 CALL K_PUTS
 LD HL,BK_REC+BK_NAME
 LD A,(HL)
 OR A
 JR NZ,X_BKSTART_NAMED
 LD HL,X_BKMSG_NONAME
X_BKSTART_NAMED:
 CALL K_PUTS
 LD HL,X_BKMSG_ASK2
 CALL K_PUTS
X_BKSTART_KEY:                  ; Y or N only (another key: asked on)
 CALL K_GETKEY
 AND 0DFH
 CP 'N'
 JR Z,X_BKSTART_NO
 CP 'Y'
 JR NZ,X_BKSTART_KEY
 LD HL,(BK_REC+BK_LEN)          ; Y: the text, the cursor, its new lines'
 CALL K_SETTEXTLEN              ;  form (after E_ENTER's guess);
 LD HL,(BK_REC+BK_CUR)          ;  marked changed (the file may differ)
 LD (E_SAVCUR),HL
 LD A,(BK_REC+BK_NL)
 LD (X_BKNL),A
 LD A,1
 LD (E_DIRTY),A
 XOR A                          ; not its name: the disk now in the drive
 LD (E_NAME),A                  ;  may not be the one it was from, and ESC S
 LD A,2                         ;  would write over a file of that name
 LD (BK_REC+BK_STATE),A         ;  there (E_FIRST gave it
 CALL X_BKPUT                   ;  SOURCE.SL): said, EXTEND A saves it
 LD HL,X_BKMSG_DIR1
 LD DE,BK_BUF
 CALL X_BKCAT
 LD HL,BK_REC+BK_NAME
 LD A,(HL)
 OR A
 JR NZ,X_BKSTART_SAYNAME
 LD HL,X_BKMSG_NONAME
X_BKSTART_SAYNAME:
 CALL X_BKCAT
 LD HL,X_BKMSG_DIR2
 CALL X_BKCAT
 LD HL,BK_REC+BK_DIR
 CALL X_BKCAT
 LD HL,X_BKMSG_DIR3
 CALL X_BKCAT
 LD HL,BK_BUF
 JR X_BKSTART_SAY
X_BKSTART_NO:                   ; N: an empty text
 LD HL,0
 CALL K_SETTEXTLEN
 LD A,2
 LD (BK_REC+BK_STATE),A
 CALL X_BKPUT
 LD HL,X_BKMSG_NOTDONE+2        ; (without "; ")
 JR C,X_BKSTART_SAY
X_BKSTART_QUIET:
 LD HL,0
X_BKSTART_SAY:
 OR A                           ; (NC: CF is the part not being there)
 RET

; -> Z: the EMM form, NZ: the SWP form (HI_SWP).
X_BKSWP:
 CALL K_HOSTINFO
 LD DE,HI_SWP
 ADD HL,DE
 LD A,(HL)
 OR A
 RET

; The record (PG_SAVE0 0000H-007FH) to BK_REC, checked. CF: none good.
X_BKGET:
 LD A,PG_SAVE0
 LD HL,0
 LD DE,BK_REC
 LD BC,BK_SIZE
 CALL K_SREAD
 RET C
 JP X_BKCHECK

; BK_REC (its state set) to PG_SAVE0, its CRC first. CF: not written.
X_BKPUT:
 LD HL,BK_REC
 LD BC,BK_RCRC
 LD DE,0FFFFH
 CALL X_BKCRCBUF
 LD (BK_REC+BK_RCRC),DE
 LD A,PG_SAVE0
 LD HL,0
 LD DE,BK_REC
 LD BC,BK_SIZE
 JP K_SWRITE


; BK_REC: a good record? CF: not.
X_BKCHECK:
 LD HL,BK_REC
 LD DE,X_BKMAGIC
 LD B,4
X_BKCHECK_MAGIC:
 LD A,(DE)
 CP (HL)
 SCF
 RET NZ
 INC HL
 INC DE
 DJNZ X_BKCHECK_MAGIC
 LD HL,BK_REC
 LD BC,BK_RCRC
 LD DE,0FFFFH
 CALL X_BKCRCBUF
 LD HL,(BK_REC+BK_RCRC)
 OR A
 SBC HL,DE
 SCF
 RET NZ
 LD A,(BK_REC+BK_STATE)         ; 1 or 2
 DEC A
 CP 2
 CCF
 RET C
 LD HL,(BK_REC+BK_LEN)          ; (any length: the text pages hold 64K - 1)
 LD DE,(BK_REC+BK_CUR)          ;  the cursor within it
 OR A
 SBC HL,DE
 RET C
 LD A,(BK_REC+BK_NL)            ; 1-3
 DEC A
 CP 3
 CCF
 RET C
 LD HL,BK_REC+BK_NAME           ; a name (or none), its NUL within 40
 LD B,40
 CALL X_BKCHECK_NUL
 RET C
 LD HL,BK_REC+BK_DIR            ; the folder's within 64
 LD B,64
X_BKCHECK_NUL:
 LD A,(HL)
 OR A
 RET Z                          ; (NC)
 INC HL
 DJNZ X_BKCHECK_NUL
 SCF
 RET

; The editor's text in its order (around the gap: E_GS, E_GE) -> DE = its
; CRC (after E_ENTER the gap is at the cursor).
X_BKTEXT:
 LD DE,0FFFFH
 LD HL,0
 LD BC,(E_GS)
 CALL X_BKRANGE
 LD HL,(E_LEN)
 LD BC,(E_GS)
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 LD HL,(E_GE)
; HL = buffer position, BC = count, DE = CRC -> DE: the bytes from the text
; pages (PG_TEXT..), 256 at most at a time and not across a page.
X_BKRANGE:
 LD (X_BKAT),HL
 LD (X_BKLEFT),BC
X_BKRANGE_NEXT:
 LD HL,(X_BKLEFT)
 LD A,H
 OR L
 RET Z
 PUSH DE
 LD HL,(X_BKAT)
 CALL X_BKSPLIT                 ; E = page, HL = offset
 PUSH HL                        ; the room to the page's end
 LD BC,02000H
 EX DE,HL                       ; (D = 0: the offset < 2000H)
 LD H,B
 LD L,C
 OR A
 SBC HL,DE
 POP DE
 EX DE,HL                       ; HL = offset, DE = room
 LD A,(X_BKLEFT+1)              ; BC = min(256, left, room)
 OR A
 LD BC,(X_BKLEFT)
 JR Z,X_BKRANGE_LEFT
 LD BC,256
X_BKRANGE_LEFT:
 LD A,B                         ; (BC <= 256 here)
 OR A
 JR NZ,X_BKRANGE_ROOM
 LD A,D
 OR A
 JR NZ,X_BKRANGE_N
 LD A,E
 CP C
 JR NC,X_BKRANGE_N
 LD C,E
 JR X_BKRANGE_N
X_BKRANGE_ROOM:                 ; (BC = 256)
 LD A,D
 OR A
 JR NZ,X_BKRANGE_N
 LD B,0
 LD C,E
X_BKRANGE_N:
 LD A,(X_BKPG)
 PUSH BC
 LD DE,BK_BUF
 CALL K_SREAD
 POP BC
 POP DE
 LD HL,(X_BKAT)
 ADD HL,BC
 LD (X_BKAT),HL
 LD HL,(X_BKLEFT)
 OR A
 SBC HL,BC
 LD (X_BKLEFT),HL
 LD HL,BK_BUF
 CALL X_BKCRCBUF
 JR X_BKRANGE_NEXT

; HL = bytes, BC = count (1-256: 256 as 0 in C with B 1), DE = CRC -> DE
; (CRC-16/CCITT by the table). About 75 T a byte.
X_BKCRCBUF:
 LD A,B
 OR C
 RET Z
 PUSH IY
 LD A,C                         ; IYL = count (0: 256)
 LD IYL,A
 LD B,BK_TAB/256
X_BKCRCBUF_NEXT:
 LD A,(HL)
 XOR D
 LD C,A
 LD A,(BC)                      ; the high byte's
 XOR E
 LD D,A
 INC B
 LD A,(BC)                      ; the low byte's
 LD E,A
 DEC B
 INC HL
 DEC IYL
 JR NZ,X_BKCRCBUF_NEXT
 POP IY
 RET

; The table at BK_TAB: the high bytes, then (BK_TAB+256) the low bytes.
X_BKTABLE:
 LD HL,BK_TAB
X_BKTABLE_NEXT:
 LD D,L
 LD E,0
 LD B,8
X_BKTABLE_BIT:
 SLA E
 RL D
 JR NC,X_BKTABLE_NOX
 LD A,D
 XOR 010H
 LD D,A
 LD A,E
 XOR 021H
 LD E,A
X_BKTABLE_NOX:
 DJNZ X_BKTABLE_BIT
 LD (HL),D
 INC H
 LD (HL),E
 DEC H
 INC L
 JR NZ,X_BKTABLE_NEXT
 RET

X_BKMAGIC:       DB "SLB1"
X_BKMSG_FAIL:    DB E_ERR,"Not run: the backup record before the run could not be written.",0
X_BKMSG_CHANGED: DB "; the text was changed by the program",0
X_BKMSG_NOTDONE: DB "; the backup record not updated",0
X_BKMSG_UNSURE:  DB "; the text may have been changed",0
X_BKMSG_ASK1:    DB "The IDE stopped while a program ran.",13,13,"Get its text back (",0
X_BKMSG_ASK2:    DB ")? (Y/N)",0
X_BKMSG_DIR1:    DB "The text is back: save it with EXTEND A (",0
X_BKMSG_DIR2:    DB " in ",0
X_BKMSG_DIR3:    DB ").",0                  ; (the command first: a long folder is cut)
X_BKMSG_NONAME:  DB "no name",0
X_BKLEFT        EQU BK_REC+BK_SIZE  ; (work RAM, not the part's page: K_CHECKPARTS
X_BKAT          EQU X_BKLEFT+2      ;  checks it after a run)
X_BKPG          EQU X_BKAT+2        ; the page X_BKSPLIT gave
X_BKSAY         EQU BK_SAY


; HL = buffer position -> E = its page, HL = offset in the page (as the
; editor's E_SPLIT: the text is contiguous here).
X_BKSPLIT:
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_TEXT
 LD E,A
 LD (X_BKPG),A
 LD A,H
 AND 01FH
 LD H,A
 RET
; ---- the editor's screen -------------------------------------
; At each E_ENTER (the editor's E_PALETTE, through X_EX1, the mirror unknown
; and E_RDB's slots dropped): the attribute table (X_ATTRS, as the kernel's
; S_ATTRS) to X_ATTRTAB, where the editor's X_PUTATTR reads it (its pages
; are full), and X_ATTROK 1 (until then X_PRESENT keeps the mirror unknown:
; the kernel's K_PRESENT, with its own table). Once (the
; editor's data stays; 0 at the IDE's start): whether X_SCROLLGO may use the
; turbo's DMA to scroll down a line (X_SCRDMAOK 1; 2: not): that move tried
; as it is (X_SHIFT: the copy, the mirror, both VRAM planes, all their
; bytes checked), then the copy blank again and shown
; (K_CLS, K_PRESENT: nothing of the try left on the screen). Up a
; line (the addresses going down) never uses the DMA (a DMA
; that did not count down would write over the stack and the code).
; A plain X1 (its DMA ports not touched) or
; X1_SCRDMA 0: not.
X_ENTERED:
 LD HL,X_ATTRS
 LD DE,X_ATTRTAB
 LD BC,32
 LDIR
 LD A,1
 LD (X_ATTROK),A
 LD A,(X_SCRDMAOK)
 OR A
 RET NZ                         ; (tried at the first E_ENTER)
 LD A,X1_SCRDMA
 OR A
 JR Z,X_ENTERED_NOT
 CALL X_ISTURBO
 JR NZ,X_ENTERED_NOT
 LD A,1                         ; (X_SHIFT by the DMA while tried)
 LD (X_SCRDMAOK),A
 CALL X_DMATRY
 PUSH AF
 CALL K_CLS
 CALL K_PRESENT
 POP AF
 RET Z
X_ENTERED_NOT:
 LD A,2
 LD (X_SCRDMAOK),A
 RET

; The scroll's move tried. First a block of 16 (memory: in E_RDB's slots,
; free now; I/O: in the text VRAM's row 0) moved and checked (X_DIRTRY), so
; that a DMA whose addresses go the other way writes nowhere else).
; Then rows 0-21 of the copy, the mirror (memory) and both VRAM
; planes (I/O) filled (X_PSET: the byte at address a = a's low + high byte:
; unlike in each region), moved down a line as X_SCROLLGO does,
; checked. Z: every byte as it should be (a byte lost, one more, one less,
; another region's: not).
X_DMATRY:
 LD HL,X_RCACHE
 LD A,X_DMA_MEMUP
 CALL X_DIRTRY
 RET NZ
 LD HL,TVRAM
 LD A,X_DMA_MEMUP+X_DMA_IO
 CALL X_DIRTRY
 RET NZ
 CALL X_PFILL
 LD HL,SCR_SHADOW+SCR_COLS*2
 LD DE,SCR_SHADOW
 LD A,X_DMA_MEMUP
 CALL X_SHIFT
 LD HL,SCR_SHADOW
 CALL X_PRAM
 RET NZ
 LD HL,SCR_MIRROR
 CALL X_PRAM
 RET NZ
 LD HL,TVRAM
 CALL X_PVRAM
 RET NZ
 LD HL,AVRAM
X_PVRAM:
 LD BC,E_ROWS*SCR_COLS
 LD DE,SCR_COLS
 LD A,X_DMA_IO
 JR X_PREGION
X_PRAM:
 LD BC,E_ROWS*SCR_COLS*2
 LD DE,SCR_COLS*2
 XOR A
; HL = a region, BC = its bytes, DE = a row's (m), A = its kind: after the
; move, bytes 0 to len - m hold what was filled at m to len, the last row
; as filled.
X_PREGION:
 LD (X_TRYKIND),A
 LD (X_PM),DE
 PUSH HL
 LD H,B
 LD L,C
 OR A
 SBC HL,DE
 LD B,H
 LD C,L                         ; BC = len - m
 POP HL
 PUSH HL
 ADD HL,DE
 EX DE,HL                       ; DE = the region + m
 POP HL
 CALL X_PSEG
 RET NZ
 LD D,H                         ; the last row as it was
 LD E,L
 LD BC,(X_PM)
; HL = where, BC = bytes (1 or more), DE = the address whose bytes they
; should be (the byte at a: a's low + high): Z when so. X_TRYKIND: memory
; or I/O.
X_PSEG:
 LD A,(X_TRYKIND)
 AND X_DMA_IO
 JR NZ,X_PSEG_IO
X_PSEG_MEM:
 LD A,(HL)
 SUB E
 SUB D
 RET NZ
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,X_PSEG_MEM
 RET
X_PSEG_IO:
 PUSH BC
 LD B,H
 LD C,L
 IN A,(C)
 POP BC
 SUB E
 SUB D
 RET NZ
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,X_PSEG_IO
 RET

; The copy's rows 0-21, the mirror's, and both VRAM planes' rows 0-21: the
; byte at address a = a's low + high byte.
X_PFILL:
 LD HL,SCR_SHADOW
 CALL X_PFILLRAM
 LD HL,SCR_MIRROR
 CALL X_PFILLRAM
 LD HL,TVRAM
 CALL X_PFILLVRAM
 LD HL,AVRAM
X_PFILLVRAM:
 LD BC,E_ROWS*SCR_COLS
 LD A,X_DMA_IO
 JR X_PSET
X_PFILLRAM:
 LD BC,E_ROWS*SCR_COLS*2
 XOR A
X_PSET:                         ; (A: 0 memory, else I/O)
 OR A
 JR NZ,X_PSET_IO
X_PSET_MEM:
 LD A,L
 ADD A,H
 LD (HL),A
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,X_PSET_MEM
 RET
X_PSET_IO:
 PUSH BC
 LD B,H
 LD C,L
 LD A,L
 ADD A,H
 OUT (C),A
 POP BC
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,X_PSET_IO
 RET
; HL = a 256-aligned place to write over, A = a kind going up: 48 bytes there
; filled (X_PSET), 16 moved by the DMA from + 0 to + 32, checked: Z when
; they came (a DMA whose addresses went down wrote below + 32, there).
X_DIRTRY:
 LD (X_TRYKIND),A
 PUSH HL
 AND X_DMA_IO
 LD BC,48
 CALL X_PSET
 POP HL
 PUSH HL
 LD D,H
 LD E,32
 LD BC,16
 LD A,(X_TRYKIND)
 CALL X_DMA
 POP DE                         ; (what + 0 held)
 LD H,D
 LD L,32
 LD BC,16
 JP X_PSEG
X_TRYKIND:   DB 0
X_PM:        DW 0

; The editor's attributes -> X1 attributes: the kernel's S_ATTRS
; (src/x1/kernel/SCREEN.ASM), the same bytes (tests/x1 check it; the kernel
; has no room to give its address).
X_ATTRS:
 DB 7,7,7,7,2,7,3,7             ; 04 red, 06 magenta
 DB 7,7,5,7,6,7,7,7             ; 0A cyan, 0C yellow, 0E white
 DB 00FH,00FH,7,7,7,7,7,7       ; 10/11 the cursor: reverse white
 DB 7,7,7,7,7,7,7,7

; E_DRAW_ALL's start (the editor's X_SCROLL): the view moved by
; one line because the cursor did (the text as when last drawn), so the rows
; the screen keeps are moved by a row instead of drawn again. Z: done, A =
; the row the editor draws from its kept line start (E_DRAWROWAT): down 20
; (as after a move; its next line's start is row 21's, which the editor
; draws), up 0 (the cursor's). NZ: not so (E_DRAW_ALL as always). Each of:
; the mirror known; a move (E_REDRAW 1 and the length as when drawn:
; E_ROWINS / E_ROWDEL change it); E_HS as drawn; 22 rows of lines; no row
; 0-21 marked (the copy has nothing not yet shown); the cursor on the same
; row as before, 21 down (with E_TOP the line row 1 had) or 0 up.
; The copy's rows (and, the DMA there: X_SCRDMAOK 1, the mirror's and the VRAM's) and
; E_ROWPOS move; without the DMA rows 0-21 are marked and X_PRESENT puts
; out the cells that differ. Up: the cursor's old cell (row 1 now) gets its
; attribute back in the copy, row 1 marked.
X_SCROLLGO_NOT:                 ; (within a JR of the first checks)
 OR 1                           ; NZ
 RET
X_SCROLLGO:
 LD A,(X_MIRRORED)
 OR A
 JR Z,X_SCROLLGO_NOT
 LD A,(E_REDRAW)
 OR A
 JR Z,X_SCROLLGO_NOT
 LD HL,(E_LEN)
 LD DE,(E_LASTLEN)
 OR A
 SBC HL,DE
 JR NZ,X_SCROLLGO_NOT
 LD HL,(E_HS)
 LD DE,(E_LASTHS)
 OR A
 SBC HL,DE
 JR NZ,X_SCROLLGO_NOT
 LD A,(E_LASTROWS)
 CP E_ROWS
 JR NZ,X_SCROLLGO_NOT
 LD HL,(X_DIRTYAT)              ; (X_PRESENT took it: the mirror is known)
 LD A,(HL)
 INC HL
 OR (HL)
 INC HL
 LD B,A
 LD A,(HL)
 AND 03FH                       ; rows 16-21
 OR B
 JR NZ,X_SCROLLGO_NOT
 LD A,(E_LASTCURROW)
 LD B,A
 LD A,(E_CURROW)
 CP B
 JP NZ,X_SCROLLGO_NO
 LD HL,(E_TOPLINE)
 LD DE,(E_LASTTOPLINE)
 OR A
 SBC HL,DE
 LD A,H
 OR A
 JR NZ,X_SCROLLGO_UP
 DEC L
 JP NZ,X_SCROLLGO_NO
 LD A,B                         ; down a line
 CP E_ROWS-1
 JR NZ,X_SCROLLGO_NO
 LD HL,(E_ROWPOS+2)
 LD DE,(E_TOP)
 OR A
 SBC HL,DE
 JR NZ,X_SCROLLGO_NO
 LD HL,SCR_SHADOW+SCR_COLS*2
 LD DE,SCR_SHADOW
 LD A,X_DMA_MEMUP
 CALL X_SHIFT
 LD HL,E_ROWPOS+2
 LD DE,E_ROWPOS
 LD BC,(E_ROWS-1)*2
 LDIR
 LD A,E_ROWS-2
 JR X_SCROLLGO_DONE
X_SCROLLGO_UP:
 INC A                          ; (H 0FFH)
 JR NZ,X_SCROLLGO_NO
 INC L
 JR NZ,X_SCROLLGO_NO
 LD A,B
 OR A
 JR NZ,X_SCROLLGO_NO
 LD HL,SCR_SHADOW+(E_ROWS-1)*SCR_COLS*2-1
 LD DE,SCR_SHADOW+E_ROWS*SCR_COLS*2-1
 LD A,X_DMA_MEMDOWN
 CALL X_SHIFT
 LD HL,E_ROWPOS+(E_ROWS-1)*2-1
 LD DE,E_ROWPOS+E_ROWS*2-1
 LD BC,(E_ROWS-1)*2
 LDDR
 LD HL,(E_TOP)
 LD (E_ROWPOS),HL
 LD HL,(X_CURCELL)              ; the cursor's old cell, a row down now
 LD DE,SCR_COLS*2
 ADD HL,DE
 LD A,(X_CURATTR)
 LD (HL),A
 LD HL,(X_DIRTYAT)
 SET 1,(HL)                     ; row 1
 XOR A                          ; row 0
X_SCROLLGO_DONE:
 LD HL,(E_TOP)
 LD (E_LASTTOP),HL
 LD HL,(E_TOPLINE)
 LD (E_LASTTOPLINE),HL
 CP A                           ; Z
 RET
X_SCROLLGO_NO:
 OR 1                           ; NZ
 RET

; Rows 0-21 of the copy moved by a row: HL = from, DE = to (the first byte
; up, the last down), A = X_DMA_MEMUP / X_DMA_MEMDOWN. Up (down a line)
; with the DMA (X_SCRDMAOK 1): the mirror's rows and the VRAM's (text and
; attributes) too; else LDIR / LDDR and rows 0-21 marked (the mirror as it
; was: X_PRESENT compares them).
X_SHIFT:
 LD BC,(E_ROWS-1)*SCR_COLS*2
 LD (X_SHIFTKIND),A
 OR A
 JR Z,X_SHIFT_CPU               ; (down: never the DMA)
 LD A,(X_SCRDMAOK)
 DEC A
 JR NZ,X_SHIFT_CPU
 LD A,X_DMA_MEMUP               ; (only down a line: HL, DE as below)
 CALL X_DMA                     ; the copy
 LD HL,SCR_MIRROR+SCR_COLS*2
 LD DE,SCR_MIRROR
 LD BC,(E_ROWS-1)*SCR_COLS*2
 LD A,X_DMA_MEMUP
 CALL X_DMA                     ; the mirror
 LD HL,TVRAM+SCR_COLS
 LD DE,TVRAM
 LD BC,(E_ROWS-1)*SCR_COLS
 LD A,X_DMA_MEMUP+X_DMA_IO
 CALL X_DMA                     ; the text
 LD HL,AVRAM+SCR_COLS
 LD DE,AVRAM
 LD BC,(E_ROWS-1)*SCR_COLS
 LD A,X_DMA_MEMUP+X_DMA_IO
 JR X_DMA                       ; the attributes
X_SHIFT_CPU:
 LD A,(X_SHIFTKIND)
 OR A
 JR Z,X_SHIFT_DOWN
 LDIR
 JR X_SHIFT_MARK
X_SHIFT_DOWN:
 LDDR
X_SHIFT_MARK:
 LD HL,(X_DIRTYAT)
 LD A,0FFH
 LD (HL),A
 INC HL
 LD (HL),A
 INC HL
 LD A,(HL)
 OR 03FH                        ; rows 16-21
 LD (HL),A
 RET

; The turbo's DMA: BC bytes (1 or more) from HL (port A) to DE (port B), A =
; their kind: X_DMA_MEMUP, X_DMA_MEMDOWN, or with X_DMA_IO (both I/O). The
; same commands as the kernel's EM_DMA (EMM.ASM: LOAD with each direction,
; for a DMA that loads only the source's counter; the length N - 1), each
; time from RESET. The CPU waits until it is done (the continuous mode).
X_DMA_MEMUP     EQU 010H        ; (WR2's bits: memory, the address going up;
X_DMA_MEMDOWN   EQU 000H        ;  WR1 the same OR 4)
X_DMA_IO        EQU 008H
X_DMA:
 LD (X_DMA_A),HL
 LD (X_DMA_B),DE
 DEC BC
 LD (X_DMA_N),BC
 LD (X_DMA_WR2),A
 OR 004H
 LD (X_DMA_WR1),A
 LD HL,X_DMACMD
 LD BC,DMA_PORT
 LD E,X_DMACMD_LEN
X_DMA_NEXT:
 LD A,(HL)
 OUT (C),A
 INC HL
 DEC E
 JR NZ,X_DMA_NEXT
 RET
X_DMACMD:    DB 0C3H                ; RESET
             DB 079H                ; WR0: B to A first, port A's address, the length
X_DMA_A:     DW 0
X_DMA_N:     DW 0
X_DMA_WR1:   DB 0                   ; WR1: port A
X_DMA_WR2:   DB 0                   ; WR2: port B
             DB 080H                ; WR3
             DB 092H                ; WR5 (as LSX)
             DB 0ADH                ; WR4: continuous, port B's address
X_DMA_B:     DW 0
             DB 0CFH                ; LOAD
             DB 005H                ; WR0: A to B
             DB 0CFH                ; LOAD
             DB 0B3H                ; FORCE READY
             DB 087H                ; ENABLE
X_DMACMD_LEN EQU $-X_DMACMD
X_SHIFTKIND: DB 0
X_CODE_END:
