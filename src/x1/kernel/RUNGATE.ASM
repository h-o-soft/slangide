; x1 kernel - the reserved area while a program runs (RT_BASE-RT_END,
; ~/shared/zxslang/x1-port/x1-reserved-area.md). K_RUNIMAGE (RUN.ASM) copies
; this to RT_BASE and the loader (RUNLOAD.ASM) to LOAD_AT, fills the IDE's
; fields, keeps 0100H-3FFFH (the kernel, the screen's copy, the kernel's
; stack) in PG_SAVE0.. (G_MOVE) and jumps to the loader, which puts the
; program in place over the IDE and starts it. 4000H-CCFFH need not be kept:
; K_RUNCOMP reads the editor from the storage again (its data went back to
; PG_EDIT1 before the compile), and the compiler, its data, the window and
; CX1 are not used after a run. The program comes back to G_RETURN (RT_RETURN,
; A = reason)
; or, through LSX's warm boot (Ctrl+C, JP 0, LSX's "Error!"), to G_WBOOT.
; The gate does what needs the program's memory (the stack guard, the
; close hook), reads the IDE back and goes to the kernel (K_RETURN_JP), which
; checks the IDE's parts and waits for a key on the program's screen (the
; text VRAM is not touched until then); if the IDE does not come back whole
; (its CRC differs: the program wrote the EMM), it says so and goes back to
; LSX. Only what is here is used once the program has run: nothing of the
; kernel (it is under the program then).
; Included by KERNEL.ASM, assembled at RT_BASE.

G_BDOS:      JP 0                   ; RT_BDOS: JP the BDOS ((0006H) points here)
G_RET:       JP G_RETURN            ; RT_RETURN
G_CRIT:      DB 0                   ; RT_CRIT
G_PEND:      DB 0                   ; RT_PEND
G_HOOK:      DW 0                   ; RT_CLOSEHOOK
G_FILES:     DB 0                   ; RT_FILES
; The IDE's fields (K_RUNIMAGE writes them; the kernel reads them back).
G_REASON:    DB 0FFH                ; RR_*; 0FFH: not come back yet
G_INCRIT:    DB 0                   ; RT_CRIT as it came the first time
G_STACK:     DB 0                   ; 1: the stack guard was broken
G_LEFT:      DB 0                   ; RT_FILES after the close hook
G_HOOKS:     DB 0                   ; calls of the close hook: 2 or more, a warm boot
                                    ;  came inside one (a file's close cut off)
G_IREG:      DB 0                   ; I as LSX started the IDE
G_PAGE0:     DS 8                   ; 0000H-0007H as LSX gave them, then 0066H-0068H
G_NMI:       DS 3                   ;  (the default FCB's while the program runs)
G_CTC1:      DW 0                   ; LSX's IM 2 entry of CTC channel 1 before the run
G_CTC0V:     DW 0                   ; LSX's entry of channel 0 (EEC0H) while G_TICK has
                                    ;  it (0: no CTC watch this run)
G_SUM:       DW 0                   ; the CRC of 0100H-3FFFH as kept
G_GUARD:     DW 0                   ; the stack guard's address
G_EMMSAVE:   DS PG_SAVEN*3          ; EMM address of each 8K of the kept IDE (EM_PT)
G_HOOKMAX    EQU 16                 ; the close hook called at most this often (a
                                    ;  flush that always warm boots)

; Back from the program. RT_RETURN: A = reason. The reason and RT_CRIT are
; kept the first time only: a warm boot while the gate runs (a ^C, an
; "Error!" in the close hook) comes in again and goes on.
G_WBOOT:                        ; (0001H) while the program runs: RR_WBOOT,
 LD A,RR_WBOOT                  ;  not RR_BREAK (the IDE then waits for a key,
                                ;  LSX's "Error!" stays to be read)
G_RETURN:
 DI
 LD SP,GATE_STACK               ; (the close hook and LSX's calls: room enough)
G_IN:
 EX AF,AF'                      ; (the reason kept)
 LD HL,(G_CTC0V)                ; the CTC watch off first: channel
 LD A,H                         ;  0 reset, LSX's entry back (again on a warm
 OR A                           ;  boot in the gate: the same)
 JR Z,G_IN_NOTICK
 LD (LSX_INTTAB),HL
 LD BC,CTC_CH0
 LD A,3
 OUT (C),A
G_IN_NOTICK:
 EX AF,AF'
 LD C,A
 LD A,(G_IREG)                  ; LSX's interrupts as LSX has them, before any
 LD I,A                         ;  call of LSX (it may allow them)
 IM 2
 LD A,C
 LD HL,G_REASON
 BIT 7,(HL)
 JR Z,G_AGAIN
 LD (HL),A
 LD A,(RT_CRIT)
 LD (G_INCRIT),A
 LD HL,(G_GUARD)                ; the stack guard as the program left it
 LD B,GUARD_SIZE
 LD A,0A5H
G_IN_GUARD:
 CP (HL)
 JR NZ,G_IN_BROKEN
 INC HL
 ADD A,3
 DJNZ G_IN_GUARD
 JR G_IN_TABLE
G_IN_BROKEN:
 LD A,1
 LD (G_STACK),A
G_IN_TABLE:                     ; the program's own CTC channel 1 (a PSG driver):
 LD HL,(LSX_INTTAB+2)           ;  the channel stopped, LSX's entry back
 LD DE,(G_CTC1)                 ;  (slang's (c))
 OR A
 SBC HL,DE
 JR Z,G_IN_QUIET
 LD (LSX_INTTAB+2),DE
 LD BC,CTC_CH1
 LD A,3                         ; reset
 OUT (C),A
G_IN_QUIET:                     ; the PSG quiet after every run: a driver called
 LD A,7                         ;  once a frame (no CTC) leaves its notes on
 LD E,03FH                      ;  after a BREAK. The mixer (7) 3FH: no tone, no
G_IN_PSG:                       ;  noise, ports A and B input (the joysticks; a
 LD BC,PSG_REG                  ;  player may leave B output). The volumes (8-10) 0
 OUT (C),A
 LD BC,PSG_DATA
 OUT (C),E
 LD E,0
 INC A
 CP 11
 JR C,G_IN_PSG
G_AGAIN:                        ; LSX's key buffer emptied before LSX is used:
 LD C,6                         ;  a ^C left there would warm boot (slang's (b))
 LD E,0FFH
 CALL G_BDOS
 OR A
 JR NZ,G_AGAIN
 LD HL,(RT_CLOSEHOOK)           ; the program's files (__RTCLOSE), whatever
 LD A,H                         ;  the reason (slang's (a))
 OR L
 JR Z,G_CLOSED
 LD A,(G_HOOKS)
 CP G_HOOKMAX
 JR NC,G_CLOSED                 ; (its bits stay: "files may be open")
 INC A
 LD (G_HOOKS),A
 LD DE,G_CLOSED
 PUSH DE
 JP (HL)
G_CLOSED:
 DI
 LD A,(RT_FILES)
 LD (G_LEFT),A
 LD HL,G_PAGE0                  ; LSX's warm boot and BDOS again, and
 LD DE,0                        ;  0066H-0068H
 LD BC,8
 LDIR
 LD DE,00066H
 LD C,3
 LDIR
G_READBACK:
 LD SP,RT_END                   ; (the read-back writes over GATE_STACK)
 EXX                            ; the IDE back, with its CRC
 LD DE,0FFFFH
 EXX
 LD HL,0100H
 LD DE,SAVE_END-0100H
 LD IX,G_EMMSAVE
 LD IY,G_MOVEIN
 CALL G_MOVE
 EXX
 LD HL,(G_SUM)
 OR A
 SBC HL,DE
 JP Z,K_RETURN_JP
G_LOST:                         ; (HDDRV.ASM's read-back that failed too)
 EI                             ; not whole: back to LSX as it started the IDE
                                ;  (I and IM 2 are LSX's; page 0 is LSX's again)
 LD DE,G_MSG_LOST
 LD C,9
 CALL G_BDOS
 JP 0

; The program's BDOS calls while the CTC watches (RT_BDOS goes
; here then): called with interrupts allowed, back with them allowed (LSX
; may leave them off after a write's close, and on HDD after a create:
; CSCP); called with them off: straight to LSX's.
; IFF2 read twice: an interrupt taken as LD A,I runs makes it read 0 on some
; Z80s (it was on, then: the second read sees it on again).
G_BDOSEI:
 LD A,I                         ; (P/V = IFF2)
 JP PE,G_BDOSEI_ON
 LD A,I
 JP PO,0                        ; (LSX's BDOS: K_RUNIMAGE)
G_BDOSEI_ON:
 CALL 0                         ; (the same)
 EI
 RET
; CTC channel 0, about 61 times a second while a program runs. BREAK
; (8255 port B bit 0) down: RT_PEND. RT_PEND, outside a deferred-break
; section (RT_CRIT 0), and the program itself interrupted (not the gate or
; LSX, at RT_BASE and above: the next tick then): back with RR_BREAK through
; G_WBOOT, after a RETI (the CTC's "in service" down). Else nothing changes.
G_TICK:
 PUSH AF
 PUSH HL
 LD A,01AH
 IN A,(001H)                    ; (1A01H)
 RRCA
 LD HL,G_PEND
 JR C,G_TICK_UP
 LD (HL),1
G_TICK_UP:
 LD A,(HL)
 OR A
 JR Z,G_TICK_OUT
 DEC HL                         ; (G_CRIT: just before)
 LD A,(HL)
 OR A
 JR NZ,G_TICK_OUT
 LD HL,5                        ; the interrupted address's high byte
 ADD HL,SP
 LD A,(HL)
 CP RT_BASE/256
 JR NC,G_TICK_OUT
 LD A,RR_BREAK                  ; (G_RETURN sets SP: what is under it stays;
 LD HL,G_RETURN                 ;  the CTC's BREAK, not a warm boot)
 PUSH HL
 RETI
G_TICK_OUT:
 POP HL
 POP AF
 EI
 RETI

; HL = RAM, DE = count (0: none), IX = EMM addresses of each 8K of the 64K
; (G_EMMOUT, G_EMMSAVE), IY = the loop for each page's part (G_MOVEIN: EMM
; to RAM with the CRC; the kernel's K_MOVEOUT: RAM to EMM with the CRC; the
; loader's L_MOVEIN; with BC = the EMM's data, HL = RAM, DE = count). The
; pages need not be in a row in the EMM.
G_MOVE:
 LD A,D
 OR E
 RET Z
 PUSH DE                        ; the count
 PUSH HL                        ; the RAM address
 LD A,H                         ; its 8K: the table's entry
 RLCA
 RLCA
 RLCA
 AND 7
 LD E,A
 ADD A,A
 ADD A,E
 LD E,A
 LD D,0
 PUSH IX
 POP HL
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD C,(HL)                      ; C:DE = the page's EMM address
 POP HL
 PUSH HL
 LD A,H
 AND 01FH
 LD H,A                         ; HL = the place in the page
 PUSH HL
 ADD HL,DE
 LD A,C
 ADC A,0
 LD BC,EMM_PORT                 ; the EMM's address
 OUT (C),L
 INC C
 OUT (C),H
 INC C
 OUT (C),A
 INC C                          ; BC = the EMM's data
 POP HL                         ; the bytes left in the page: 2000H - place
 XOR A
 SUB L
 LD E,A
 LD A,020H
 SBC A,H
 LD D,A
 POP HL                         ; the RAM address
 EX (SP),HL                     ; HL = the count, (SP) = the RAM address
 OR A
 SBC HL,DE
 JR NC,G_MOVE_MORE              ; more than the page has: the page's, HL left
 ADD HL,DE
 EX DE,HL                       ; DE = the count, all of it
 LD HL,0
G_MOVE_MORE:
 EX (SP),HL                     ; (SP) = left after this page, HL = RAM
 CALL G_MOVE_LOOP
 POP DE
 JR G_MOVE
G_MOVE_LOOP:
 JP (IY)
G_MOVEIN:
 IN A,(C)
 LD (HL),A
 INC HL
 EXX
 CALL G_CRC
 EXX
 DEC DE
 LD A,D
 OR E
 JR NZ,G_MOVEIN
 RET

; A = a byte, DE = the CRC so far: DE = CRC-16/CCITT (1021H) with it, as
; SLANGIDE.DAT's, without a table: x = D xor byte, x ^= x >> 4, then
; DE = (E << 8) xor (x << 12) xor (x << 5) xor x. Uses BC (called in the
; other register set).
G_CRC:
 XOR D
 LD D,A
 RRCA
 RRCA
 RRCA
 RRCA
 AND 0FH
 XOR D
 LD D,A                         ; x
 RRCA
 RRCA
 RRCA
 LD C,A                         ; x rotated right 3: x >> 3, (x << 5) and E0H
 AND 01FH
 XOR E
 LD E,A                         ; E xor (x >> 3)
 LD A,D
 RRCA
 RRCA
 RRCA
 RRCA
 AND 0F0H
 XOR E
 LD B,A                         ; the high byte
 LD A,C
 AND 0E0H
 XOR D
 LD E,A                         ; the low byte: ((x << 5) and E0H) xor x
 LD D,B
 RET

G_MSG_LOST:  DB "SLANGIDE lost; start again.",13,10,"$"
G_END:
