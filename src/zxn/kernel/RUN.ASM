; SLANG IDE kernel - running a user program and coming back (docs/memory-map.md).
;
; K_RUNUSER loads a raw binary at USER_BASE into U4..U7, autosaves the text
; and records STATE_RUNNING (refusing the run on any failure), snapshots what
; the program may damage, installs the reserved area in U7 and enters the
; program through RT_LAUNCH. The program comes back through RT_RETURN to
; K_RETURN, which restores and checks everything before the IDE resumes.

; HL = entry, DE = stack guard (16-byte aligned, below RT_BASE): run the
; image the compiler left in U4..U7. Returns only when the run is refused,
; like K_RUNUSER.
K_RUNIMAGE:
 POP BC                 ; the caller's stack may be in a page the run maps
 LD SP,K_STACK_TOP      ; over (the compiler's is at MMU6): use the kernel's
 PUSH BC
 LD (K_RUN_ENTRY),HL
 LD (K_RUN_GUARD),DE
 CALL K_RUN_CLRINFO
 CALL K_WIDE_TAKE
 JP C,K_RUN_REFUSE
 JP K_RUNUSER_LOADED_OK

; B: CONST __RAM2MB (IDE_WIDE) reserves pages 56-185 for the run
; (docs/pages.md), before the autosave marks it RUNNING. CF, A = IDE_BANK's
; error when one cannot be (step 'P'). K_WIDE_FREE gives them back: on any
; refusal and on any return.
K_WIDE_TAKE:
 LD A,(K_IDE+IDE_WIDE)
 OR A
 RET Z
 LD A,(K_WIDE_N)                ; held already (the compiler, a #MODULE at
 OR A                           ; page 56 or more: K_WIDEHOLD)
 RET NZ
 LD A,'P'
 LD (K_RUNSTEP),A
 LD E,PG_WIDE_FIRST
K_WIDE_TAKE_NEXT:
 PUSH DE
 LD L,2                         ; rc_bank_reserve
 CALL K_BANK
 POP DE
 CCF
 RET C
 LD HL,K_WIDE_N
 INC (HL)
 INC E
 LD A,E
 CP PG_WIDE_LAST+1
 JR NZ,K_WIDE_TAKE_NEXT
 OR A
 RET
; Keeps AF.
K_WIDE_FREE:
 PUSH AF
 LD A,(K_WIDE_N)
 OR A
 JR Z,K_WIDE_FREE_DONE
 LD B,A
 LD E,PG_WIDE_FIRST
K_WIDE_FREE_NEXT:
 PUSH BC
 PUSH DE
 LD L,3                         ; rc_bank_free
 CALL K_BANK
 POP DE
 POP BC
 INC E
 DJNZ K_WIDE_FREE_NEXT
 XOR A
 LD (K_WIDE_N),A
K_WIDE_FREE_DONE:
 POP AF
 RET

K_RUN_CLRINFO:
 LD HL,K_RUNINFO
 LD B,RI_SIZE
K_RUNUSER_CLR:
 LD (HL),0
 INC HL
 DJNZ K_RUNUSER_CLR
 RET

; HL = file name. Returns only when the run is refused: CF, A = code,
; K_RUNINFO holds RI_REASON = 0FEH, RI_STEP and RI_CODE.
K_RUNUSER:
 PUSH HL
 LD HL,USER_BASE
 LD (K_RUN_ENTRY),HL
 LD HL,GUARD_ADDR
 LD (K_RUN_GUARD),HL
 CALL K_RUN_CLRINFO
 LD A,'L'
 LD (K_RUNSTEP),A
 LD E,PG_U4
 CALL K_RUN_CLEARPAGE
 LD E,PG_U5
 CALL K_RUN_CLEARPAGE
 LD E,PG_U6
 CALL K_RUN_CLEARPAGE
 LD E,PG_U7
 CALL K_RUN_CLEARPAGE
 POP HL
 LD B,FA_READ
 CALL K_FOPEN
 JP C,K_RUN_REFUSE
 LD (K_HANDLE_TMP),A
 LD E,PG_U4
K_RUNUSER_LOAD:
 LD BC,02000H
 LD A,E
 CP PG_U7
 JR NZ,K_RUNUSER_READ
 LD BC,RT_BASE-0E000H   ; the reserved area is not loadable
K_RUNUSER_READ:
 PUSH DE
 PUSH BC
 LD A,(K_HANDLE_TMP)
 LD HL,0
 CALL K_FREAD
 POP HL                 ; HL = requested
 POP DE
 JR C,K_RUNUSER_IOERR
 OR A
 SBC HL,BC
 JR NZ,K_RUNUSER_LOADED ; short read: end of file
 INC E
 LD A,E
 CP PG_U7+1
 JR NZ,K_RUNUSER_LOAD
 ; everything up to RT_BASE is full: there must be nothing more
 LD A,(K_HANDLE_TMP)
 LD E,PG_DATA
 LD HL,0
 LD BC,1
 CALL K_FREAD
 JR C,K_RUNUSER_IOERR
 LD A,B
 OR C
 JR Z,K_RUNUSER_LOADED
 LD A,(K_HANDLE_TMP)
 CALL K_FCLOSE
 LD A,0E1H              ; image too large
 JP K_RUN_REFUSE_SCF
K_RUNUSER_IOERR:
 PUSH AF
 LD A,(K_HANDLE_TMP)
 CALL K_FCLOSE
 POP AF
 JP K_RUN_REFUSE
K_RUNUSER_LOADED:
 LD A,(K_HANDLE_TMP)
 CALL K_FCLOSE
 JP C,K_RUN_REFUSE
K_RUNUSER_LOADED_OK:
 ; autosave + STATE_RUNNING (sets K_RUNSTEP itself)
 CALL K_AUTOSAVE
 JP C,K_RUN_REFUSE
 JP K_RUN_PREPARE
K_RUN_REFUSE_SCF:
 SCF
K_RUN_REFUSE:
 LD (K_RUNINFO+RI_CODE),A
 CALL K_WIDE_FREE
 LD A,(K_RUNSTEP)
 LD (K_RUNINFO+RI_STEP),A
 LD A,0FEH
 LD (K_RUNINFO+RI_REASON),A
 LD A,(K_RUNINFO+RI_CODE)
 SCF
 RET

K_RUN_CLEARPAGE:
 XOR A
 JP K_PAGEFILL

; Snapshot, install the reserved area and enter the program.
K_RUN_PREPARE:
 LD E,PG_RES
 LD HL,0
 LD BC,SIZE_FONT
 CALL K_PAGECRC
 LD (K_CRC_RES),DE
 ; the code pages (demo, compiler, runtime library)
 LD HL,K_CODEPAGES
 LD BC,K_CRC_CODE
K_PREP_CODE:
 LD A,(HL)
 CP 0FFH
 JR Z,K_PREP_CODE_DONE
 PUSH BC
 CALL K_CODECRC
 POP BC
 LD A,E
 LD (BC),A
 INC BC
 LD A,D
 LD (BC),A
 INC BC
 LD DE,6
 ADD HL,DE
 JR K_PREP_CODE
K_PREP_CODE_DONE:
 LD BC,(K_TEXTLEN)
 CALL K_TEXTCRC
 LD (K_CRC_TEXT),DE
 ; the gate page: copy to PG_GSAVE
 CALL K_GATE_OPEN
 LD E,PG_GSAVE
 CALL K_WIN
 LD HL,08000H
 LD DE,0A000H
 LD BC,02000H
 LDIR
 LD HL,08000H
 LD BC,02000H
 LD DE,0FFFFH
 CALL K_CRC
 LD (K_CRC_GATE),DE
 CALL K_UNWIN
 CALL K_GATE_CLOSE
 ; sysvars
 LD HL,SYS_SAVE
 LD DE,K_SYSSAVE
 LD BC,SYS_SAVE_LEN
 LDIR
 ; reserved area in U7 (seen at A000 + (address - E000))
 LD E,PG_U7
 CALL K_WIN
 LD HL,K_RTTEMPLATE
 LD DE,0A000H+(RT_BASE-0E000H)
 LD BC,256
 LDIR
 LD E,PG_KERNEL
 CALL K_PHYS
 LD (0A000H+(RT_KPAGE-0E000H)),A
 LD HL,KD_HOSTMMU       ; host MMU0..3 -> RT_HOSTMMU and RT_UPAGE3
 LD DE,0A000H+(RT_HOSTMMU-0E000H)
 LD BC,4
 LDIR
 LD HL,(K_RUN_ENTRY)
 LD (0A000H+(RT_ENTRY-0E000H)),HL
 LD A,0B9H
 CALL NR_RD
 LD (0A000H+(RT_HOSTB9-0E000H)),A
 LD HL,0A000H+(RT_IM2_TABLE-0E000H)
 LD (HL),RT_IM2_HANDLER/256
 LD DE,0A000H+(RT_IM2_TABLE-0E000H)+1
 LD BC,256
 LDIR
 LD HL,0A000H+(RT_IM2_TABLE-0E000H)+257
 LD (HL),0
 LD DE,0A000H+(RT_IM2_TABLE-0E000H)+258
 LD BC,254
 LDIR
 CALL K_UNWIN
 ; stack guard
 CALL K_GUARDWIN
 CALL K_GUARD_FILL
 CALL K_UNWIN
 ; ULA screen for the program
 LD E,0
 LD A,06BH
 CALL NR_WR
 LD A,068H
 CALL NR_WR
 LD HL,04000H
 LD DE,04001H
 LD BC,017FFH
 LD (HL),0
 LDIR
 LD HL,05800H
 LD DE,05801H
 LD BC,002FFH
 LD (HL),038H
 LDIR
 LD A,1
 LD (K_RUNNING),A
 DI
 LD E,PG_U4
 LD A,054H
 CALL K_MAPU
 LD E,PG_U5
 LD A,055H
 CALL K_MAPU
 LD E,PG_U6
 LD A,056H
 CALL K_MAPU
 LD E,PG_U7
 LD A,057H
 CALL K_MAPU
 JP RT_LAUNCH

; A = MMU register, E = logical page.
K_MAPU:
 PUSH AF
 CALL K_PHYS
 LD E,A
 POP AF
 JP NR_WR

; HL = guard address (through a window).
K_GUARD_FILL:
 LD B,GUARD_SIZE
 LD A,0A5H
K_GUARD_FILL_NEXT:
 LD (HL),A
 INC HL
 ADD A,3
 DJNZ K_GUARD_FILL_NEXT
 RET

; ---------------------------------------------------------------------------
; Back from the program (RT_RETURN): MMU0-3 are host/host/host/kernel, the
; rest of the machine is whatever the program left.
; ---------------------------------------------------------------------------
K_RETURN:
 DI
 LD SP,K_STACK_TOP
 ; 1. the gate page comes back from the snapshot
 LD A,(KD_GATEPAGE)
 LD (K_SAVE54),A
 LD E,A
 LD A,054H
 CALL NR_WR
 LD E,PG_GSAVE
 CALL K_PHYS
 LD E,A
 LD A,055H
 CALL NR_WR
 LD HL,08000H
 LD BC,02000H
 LD DE,0FFFFH
 CALL K_CRC
 LD HL,(K_CRC_GATE)
 OR A
 SBC HL,DE
 JR Z,K_RETURN_GATE_OK
 LD HL,K_RUNINFO+RI_FLAGS
 SET 0,(HL)             ; RF_GATE
K_RETURN_GATE_OK:
 LD HL,0A000H
 LD DE,08000H
 LD BC,02000H
 LDIR
 ; 2. host pages and sysvars. The 7FFD/1FFD paging ports are NOT rewritten
 ; from BANKM/BANK678: under NextZXOS 2.10 (CSpect) doing so made every
 ; later write to the card get lost while reads still came back from the
 ; cache. A program that changes 7FFD/1FFD is outside the guarantee (7FFD
 ; also repages MMU6/7), like one that repages MMU7.
 LD A,055H
 CALL K_RET_HOSTMMU
 LD HL,K_SYSSAVE
 LD DE,SYS_SAVE
 LD BC,SYS_SAVE_LEN
 LDIR
 LD A,056H
 CALL K_RET_HOSTMMU
 LD A,057H
 CALL K_RET_HOSTMMU
 ; 3. what the reserved area recorded
 LD E,PG_U7
 CALL K_WIN
 LD A,(0A000H+(RT_REASON-0E000H))
 LD (K_RUNINFO+RI_REASON),A
 LD A,(0A000H+(RT_HOVER-0E000H))
 OR A
 JR Z,K_RETURN_NOHOVER
 LD HL,K_RUNINFO+RI_FLAGS
 SET 5,(HL)             ; RF_HOVER
K_RETURN_NOHOVER:
 LD HL,0A000H+(RT_HANDLES-0E000H)
 LD DE,K_RTHANDLES
 LD BC,RT_NHANDLES
 LDIR
 CALL K_UNWIN
 ; keep the ULA screen the program left (shown again by K_SHOWUSER)
 LD E,PG_USCREEN
 CALL K_WIN
 LD HL,04000H
 LD DE,0A000H
 LD BC,01B00H
 LDIR
 CALL K_UNWIN
 ; 4. files the program left open (before anything that may end the IDE)
 CALL K_CLOSE_USER
 CALL K_WIDE_FREE
 ; 5. hardware state the IDE depends on, then the IDE pages
 CALL K_HW_RESET
 CALL K_CHECK_PAGES
 CALL CON_INIT
 ; 6. stack guard
 CALL K_GUARDWIN
 LD B,GUARD_SIZE
 LD A,0A5H
K_RETURN_GUARD:
 CP (HL)
 JR NZ,K_RETURN_GUARD_BAD
 INC HL
 ADD A,3
 DJNZ K_RETURN_GUARD
 JR K_RETURN_GUARD_DONE
K_RETURN_GUARD_BAD:
 LD HL,K_RUNINFO+RI_FLAGS
 SET 4,(HL)             ; RF_STACK
K_RETURN_GUARD_DONE:
 CALL K_UNWIN
 ; 7. the run is over: STATE_CLEAN
 LD A,STATE_CLEAN
 CALL K_SESS_WRITE
 JR NC,K_RETURN_CLEAN
 LD HL,K_RUNINFO+RI_FLAGS
 SET 7,(HL)             ; RF_SESSION
K_RETURN_CLEAN:
 XOR A
 LD (K_RUNNING),A
 LD A,(K_IDE+IDE_HOME)          ; back to the component that started the run
 LD B,METHOD_BANK
 JP K_RUNCOMP

K_IDEBLOCK:
 LD HL,K_IDE
 RET

; The screen of the last run (PG_USCREEN), with the tilemap off, until a
; key; then the IDE console again (the caller redraws).
K_SHOWUSER:
 LD E,0
 LD A,06BH
 CALL NR_WR
 LD A,068H              ; ULA on (CON_INIT turns it off again)
 CALL NR_WR
 LD E,PG_USCREEN
 CALL K_WIN
 LD HL,0A000H
 LD DE,04000H
 LD BC,01B00H
 LDIR
 CALL K_UNWIN
 CALL K_GETKEY
 JP CON_INIT

; A = MMU register 55H..57H: map the host page saved at boot.
; Map the page of the stack guard (K_RUN_GUARD) at MMU5 -> HL = its address.
K_GUARDWIN:
 LD HL,(K_RUN_GUARD)
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 3                  ; 8000H-FFFFH: U4..U7
 ADD A,PG_U4
 LD E,A
 CALL K_WIN
 LD A,H
 AND 01FH
 OR 0A0H
 LD H,A
 RET

K_RET_HOSTMMU:
 PUSH AF
 SUB 050H
 LD E,A
 LD D,0
 LD HL,KD_HOSTMMU
 ADD HL,DE
 LD E,(HL)
 POP AF
 JP NR_WR

; Reload damaged IDE pages: resources and the component from the NEX file,
; the text from the autosave. A failure to reload code is fatal.
K_CHECK_PAGES:
 LD E,PG_RES
 LD HL,0
 LD BC,SIZE_FONT
 CALL K_PAGECRC
 LD HL,(K_CRC_RES)
 OR A
 SBC HL,DE
 JR Z,K_CHECK_DEMO
 LD A,PG_RES
 LD HL,OFF_FONT
 LD BC,SIZE_FONT
 CALL K_RELOAD
 JP C,K_FATAL
 LD HL,K_RUNINFO+RI_FLAGS
 SET 1,(HL)             ; RF_RES
K_CHECK_DEMO:
 ; code pages: a page whose CRC changed is read again from the NEX
 LD HL,K_CODEPAGES
 LD BC,K_CRC_CODE
K_CHECK_CODE:
 LD A,(HL)
 CP 0FFH
 JR Z,K_CHECK_TEXT
 PUSH BC
 CALL K_CODECRC                 ; DE = now
 EX (SP),HL                     ; HL = slot, (SP) = entry
 LD A,(HL)
 INC HL
 CP E
 JR NZ,K_CHECK_CODE_BAD
 LD A,(HL)
 CP D
 JR Z,K_CHECK_CODE_OK
K_CHECK_CODE_BAD:
 EX (SP),HL                     ; HL = entry, (SP) = slot + 1
 PUSH HL
 LD A,(HL)                      ; page
 INC HL
 LD E,(HL)
 INC HL
 LD D,(HL)                      ; offset 0-15
 INC HL
 LD C,(HL)                      ; offset 16-23
 INC HL
 PUSH BC
 LD C,(HL)
 INC HL
 LD B,(HL)                      ; size
 EX DE,HL
 EX (SP),HL                     ; HL = high byte in L, (SP) = offset
 LD H,0
 LD (K_RELOAD_HIGH),HL
 POP HL
 CALL K_RELOAD
 JP C,K_FATAL
 LD HL,K_RUNINFO+RI_FLAGS
 SET 2,(HL)             ; RF_DEMO: a code page was reloaded
 POP HL                         ; entry
 EX (SP),HL                     ; HL = slot + 1, (SP) = entry
K_CHECK_CODE_OK:
 INC HL
 LD B,H
 LD C,L                         ; next slot
 POP HL
 LD DE,6
 ADD HL,DE
 JR K_CHECK_CODE
K_CHECK_TEXT:
 LD BC,(K_TEXTLEN)
 CALL K_TEXTCRC
 LD HL,(K_CRC_TEXT)
 OR A
 SBC HL,DE
 RET Z
 CALL K_LOADAUTO
 JR C,K_CHECK_TEXT_LOST
 LD HL,K_RUNINFO+RI_FLAGS
 SET 3,(HL)             ; RF_TEXT
 RET
K_CHECK_TEXT_LOST:
 LD A,1
 LD (K_RUNINFO+RI_TEXTLOST),A
 RET

; HL = code page entry -> DE = CRC of that page now. Keeps HL.
K_CODECRC:
 PUSH HL
 LD E,(HL)
 INC HL
 INC HL
 INC HL
 INC HL
 LD C,(HL)
 INC HL
 LD B,(HL)
 LD HL,0
 CALL K_PAGECRC
 POP HL
 RET

; Code pages kept by CRC around a run: logical page, NEX offset (24 bits),
; size. The compiler and the library are past 64K in the NEX.
K_CODEPAGES:
 DB PG_DEMO
 DW OFF_DEMO&0FFFFH
 DB OFF_DEMO>>16
 DW SIZE_DEMO
 DB PG_COMP0
 DW OFF_COMP&0FFFFH
 DB OFF_COMP>>16
 DW 02000H
 DB PG_COMP1
 DW (OFF_COMP+02000H)&0FFFFH
 DB (OFF_COMP+02000H)>>16
 DW 02000H
 DB PG_COMP2
 DW (OFF_COMP+04000H)&0FFFFH
 DB (OFF_COMP+04000H)>>16
 DW 02000H
 DB PG_COMP3
 DW (OFF_COMP+06000H)&0FFFFH
 DB (OFF_COMP+06000H)>>16
 DW 02000H
 DB PG_COMP4
 DW (OFF_COMP+08000H)&0FFFFH
 DB (OFF_COMP+08000H)>>16
 DW 02000H
 DB PG_SLB0
 DW OFF_SLB&0FFFFH
 DB OFF_SLB>>16
 DW 02000H
 DB PG_SLB1
 DW (OFF_SLB+02000H)&0FFFFH
 DB (OFF_SLB+02000H)>>16
 DW 02000H
 DB PG_SLB2
 DW (OFF_SLB+04000H)&0FFFFH
 DB (OFF_SLB+04000H)>>16
 DW 02000H
 DB PG_EDIT0
 DW OFF_EDIT&0FFFFH
 DB OFF_EDIT>>16
 DW 02000H
 DB PG_EDIT1                    ; only the code part: the editor's data follows
 DW (OFF_EDIT+02000H)&0FFFFH
 DB (OFF_EDIT+02000H)>>16
 DW EDIT_CODE1
 DB 0FFH
K_CODEPAGES_N EQU 11

; A = logical page, HL = NEX offset (bits 16-23 in K_RELOAD_HIGH, cleared
; after use), BC = size. Reads from the open NEX handle. CF on failure.
K_RELOAD:
 LD (K_RELOAD_PAGE),A
 LD (K_RELOAD_SIZE),BC
 EX DE,HL
 LD BC,(K_RELOAD_HIGH)
 LD HL,0
 LD (K_RELOAD_HIGH),HL
 LD A,(KD_NEXHANDLE)
 CALL K_FSEEK
 RET C
 LD A,(K_RELOAD_PAGE)
 LD E,A
 LD A,(KD_NEXHANDLE)
 LD HL,0
 LD BC,(K_RELOAD_SIZE)
 CALL K_FREAD
 RET C
 LD HL,(K_RELOAD_SIZE)
 OR A
 SBC HL,BC
 RET Z
 SCF
 RET

K_FATAL:
 CALL CON_INIT
 LD HL,K_MSG_FATAL
 CALL K_PUTS
 CALL K_GETKEY
 JP K_EXIT
K_MSG_FATAL: DB "The program damaged the IDE and it could not be reloaded.",13
             DB "Your text is in C:/SLANGIDE/AUTO0.SL or AUTO1.SL. Press a key to exit.",13,0

; Close every handle the IDE runtime recorded.
K_CLOSE_USER:
 LD HL,K_RTHANDLES
 LD B,RT_NHANDLES
K_CLOSE_USER_NEXT:
 LD A,(HL)
 CP 0FFH
 JR Z,K_CLOSE_USER_SKIP
 PUSH HL
 PUSH BC
 CALL K_FSYNC           ; the program may have written to it
 POP BC
 POP HL
 PUSH AF
 LD A,(HL)
 PUSH HL
 PUSH BC
 CALL K_FCLOSE
 POP BC
 POP HL
 JR C,K_CLOSE_USER_FAIL
 POP AF                 ; the close worked: report a failed sync
 JR NC,K_CLOSE_USER_OK
 JR K_CLOSE_USER_ERR
K_CLOSE_USER_FAIL:
 POP AF
K_CLOSE_USER_ERR:
 LD A,(K_RUNINFO+RI_FLAGS)
 OR RF_CLOSEERR
 LD (K_RUNINFO+RI_FLAGS),A
K_CLOSE_USER_OK:
 LD A,(K_RUNINFO+RI_CLOSED)
 INC A
 LD (K_RUNINFO+RI_CLOSED),A
 LD (HL),0FFH
K_CLOSE_USER_SKIP:
 INC HL
 DJNZ K_CLOSE_USER_NEXT
 RET

; Known values for the state the IDE depends on (not a restore of what the
; host had: the display is the IDE's own).
K_HW_RESET:
 LD HL,K_HW_REGS
K_HW_RESET_NEXT:
 LD A,(HL)
 CP 0FFH
 JR Z,K_HW_RESET_SOUND
 INC HL
 LD E,(HL)
 INC HL
 CALL NR_WR
 JR K_HW_RESET_NEXT
K_HW_RESET_SOUND:
 LD A,0FFH              ; three AY chips: mixer off, volumes 0
K_HW_RESET_AY:
 LD BC,0FFFDH
 OUT (C),A
 PUSH AF
 LD D,7
 LD E,03FH
 CALL K_AY_WRITE
 LD D,8
 LD E,0
 CALL K_AY_WRITE
 LD D,9
 CALL K_AY_WRITE
 LD D,10
 CALL K_AY_WRITE
 POP AF
 DEC A
 CP 0FCH
 JR NZ,K_HW_RESET_AY
 LD BC,0006BH           ; zxnDMA: disable
 LD A,083H
 OUT (C),A
 LD A,0C3H              ; and reset (no prescaler left for the next run: PCM_PLAY sets one)
 OUT (C),A
 LD BC,0FFDFH           ; the DAC (PCM) back to 80H, silence
 LD A,080H
 OUT (C),A
 XOR A
 OUT (0FEH),A           ; border
 LD BC,0303BH           ; sprites: byte 3 of all 128 is 0 (hidden)
 OUT (C),A
 LD B,A
K_HW_RESET_SPRITE:
 OUT (057H),A           ; A = 0: port 0057H
 OUT (057H),A
 DJNZ K_HW_RESET_SPRITE
 RET
K_AY_WRITE:
 LD BC,0FFFDH
 OUT (C),D
 LD B,0BFH
 OUT (C),E
 RET
K_HW_REGS:
 DB 007H,3              ; 28MHz
 DB 069H,0              ; Layer 2 and shadow screen off
 DB 062H,0              ; Copper stopped
 DB 022H,0              ; line interrupt off
 DB 04CH,00FH           ; tilemap transparency index
 DB 016H,0,017H,0       ; Layer 2 scroll
 DB 026H,0,027H,0       ; ULA scroll
 DB 0C0H,0              ; IM2 vectors: legacy mode
 DB 0C4H,081H           ; ULA frame interrupt enabled
 DB 0C5H,0,0C6H,0       ; CTC and UART interrupts off
 DB 0FFH

K_LASTRUN:
 LD HL,K_RUNINFO
 RET

K_RTTEMPLATE:
 INCLUDE "RESERVED.bin",B
K_RELOAD_PAGE: DB 0
K_RELOAD_SIZE: DW 0
