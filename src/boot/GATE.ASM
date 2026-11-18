; SLANG IDE for ZX Spectrum Next - boot loader and host gate (bank 2, 8000H)
;
; NextZXOS loads this 16K bank at 8000-BFFF and enters BOOT with the open NEX
; handle in C. Everything here lives in 8000-9FFF (physical page 4) so that
; A000-BFFF (MMU5) can be used as a load window. After boot the same page is
; the host gate: the kernel maps it at MMU4 only for NextZXOS calls.
; Host-map rule (same as LSX-Dodgers Next): while calling RST 08H, MMU0-3 and
; MMU6-7 hold the host pages saved at entry, MMU5 is the host page or a data
; window, IY=5C3AH. Only standard Z80 instructions are used.

 INCLUDE "../layout.inc"

 ORG 08000H
 JP BOOT                ; 8000 NEX entry
 JP GATE_CALL_IMPL      ; 8003 GATE_CALL
 JP GATE_EXIT_IMPL      ; 8006 GATE_EXIT

; ---------------------------------------------------------------------------
; Boot
; ---------------------------------------------------------------------------
BOOT:
 DI
 LD SP,G_STACK_TOP
 LD A,C                 ; the open NEX handle arrives in C
 LD (G_ENTRY_C),A
 LD B,0                 ; clear the argument block 9A00-9AFF
 LD HL,G_ARGS
BOOT_CLEAR:
 LD (HL),0
 INC HL
 DJNZ BOOT_CLEAR
 LD HL,G_VARS
 LD BC,G_VARS_END-G_VARS
BOOT_CLEARV:
 LD (HL),0
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,BOOT_CLEARV
 LD A,(G_ENTRY_C)
 LD (G_NEXHANDLE),A
 ; Save the host MMU map.
 LD HL,G_HOSTMMU
 LD D,050H
 LD B,8
BOOT_SAVE_MMU:
 LD A,D
 CALL NR_RD
 LD (HL),A
 INC HL
 INC D
 DJNZ BOOT_SAVE_MMU
 LD IY,05C3AH
 ; Core 3.1.10 or later.
 LD A,1
 CALL NR_RD
 CP 031H
 JP C,BOOT_FAIL
 JR NZ,BOOT_CORE_OK
 LD A,00EH
 CALL NR_RD
 CP 10
 JP C,BOOT_FAIL
BOOT_CORE_OK:
 ; NextZXOS 2.08 or later.
 RST 8
 DB M_DOSVERSION
 DI
 JP C,BOOT_FAIL
 OR A
 JP NZ,BOOT_FAIL
 LD A,B
 CP 'N'
 JP NZ,BOOT_FAIL
 LD A,C
 CP 'X'
 JP NZ,BOOT_FAIL
 LD A,D
 CP 2
 JP C,BOOT_FAIL
 JR NZ,BOOT_VERSION_OK
 LD A,E
 CP 008H
 JP C,BOOT_FAIL
BOOT_VERSION_OK:
 ; CPU speed: remember the host setting, run the IDE at 28MHz.
 LD A,007H
 CALL NR_RD
 AND 3
 LD (G_SPEED),A
 LD A,1
 LD (G_SPEED_SAVED),A
 LD E,3
 LD A,007H
 CALL NR_WR
 CALL G_PALETTE_SAVE
 ; IM2 frame counter (only enabled inside timed gate calls).
 LD HL,G_IM2_TABLE
 LD B,0
BOOT_IM2:
 LD (HL),G_IM2_HANDLER/256
 INC HL
 DJNZ BOOT_IM2
 LD (HL),G_IM2_HANDLER/256
 LD A,G_IM2_TABLE/256
 LD I,A
 IM 2
 ; B: reserve the user's pages first (docs/pages.md). Then the IDE's own,
 ; handed out from the top, must all lie above them.
 LD E,PG_USER_FIRST
BOOT_USER:
 LD L,2                 ; rc_bank_reserve
 CALL G_BANKE
 JP NC,BOOT_FAIL
 LD HL,G_URES
 INC (HL)
 INC E
 LD A,E
 CP PG_USER_LAST+1
 JR NZ,BOOT_USER
 ; Allocate PG_COUNT 8K pages through IDE_BANK.
 LD HL,G_PAGES
 LD B,PG_COUNT
BOOT_ALLOC:
 PUSH BC
 PUSH HL
 EXX
 LD HL,1                ; allocate one ZX 8K page
 EXX
 CALL G_BANK
 POP HL
 POP BC
 JP NC,BOOT_FAIL
 LD (HL),E
 INC HL
 LD A,(G_ALLOC)
 INC A
 LD (G_ALLOC),A
 LD A,E                 ; 0 to PG_USER_LAST are never the IDE's
 CP PG_USER_LAST+1
 JP C,BOOT_FAIL
 PUSH BC
 PUSH HL
 LD A,E                 ; clear the new page through the MMU5 window
 CALL G_WINDOW
 LD HL,0A000H
 LD DE,0A001H
 LD BC,01FFFH
 LD (HL),0
 LDIR
 CALL G_WINDOW_HOST     ; restore MMU5 before the next +3DOS call
 POP HL
 POP BC
 DJNZ BOOT_ALLOC
 ; Load the payload from the open NEX handle.
 LD HL,OFF_KERNEL
 LD BC,SIZE_KERNEL
 LD A,PG_KERNEL
 CALL BOOT_LOAD
 JP C,BOOT_FAIL
 LD HL,OFF_FONT
 LD BC,SIZE_FONT
 LD A,PG_RES
 CALL BOOT_LOAD
 JP C,BOOT_FAIL
 LD HL,OFF_DEMO
 LD BC,SIZE_DEMO
 LD A,PG_DEMO
 CALL BOOT_LOAD
 JP C,BOOT_FAIL
 ; The compiler and the runtime library follow without a gap: read on.
 LD HL,BOOT_NEXT
BOOT_MORE:
 LD A,(HL)
 CP 0FFH
 JR Z,BOOT_LOADED
 INC HL
 PUSH HL
 LD BC,02000H
 CALL BOOT_READ
 POP HL
 JP C,BOOT_FAIL
 JR BOOT_MORE
BOOT_NEXT:
 DB PG_COMP0,PG_COMP1,PG_COMP2,PG_COMP3,PG_COMP4,PG_SLB0,PG_SLB1,PG_SLB2,PG_EDIT0,PG_EDIT1,0FFH
BOOT_LOADED:
 ; Verify the kernel and demo magic words.
 LD A,(G_PAGES+PG_KERNEL)
 CALL G_WINDOW
 LD HL,0A000H+K_MAGIC_OFFSET
 LD DE,K_MAGIC
 CALL BOOT_CHECK4
 JP NZ,BOOT_FAIL_HOST5
 ; Fill the kernel hand-off block (still mapped at A000).
 LD HL,G_PAGES
 LD DE,0A000H+(KD_PAGES-K_BASE)
 LD BC,PG_MAX
 LDIR
 LD HL,G_HOSTMMU
 LD DE,0A000H+(KD_HOSTMMU-K_BASE)
 LD BC,8
 LDIR
 LD A,(G_NEXHANDLE)
 LD (0A000H+(KD_NEXHANDLE-K_BASE)),A
 LD A,(G_HOSTMMU+4)
 LD (0A000H+(KD_GATEPAGE-K_BASE)),A
 LD A,(G_PAGES+PG_DEMO)
 CALL G_WINDOW
 LD HL,0A000H+C_MAGIC_OFFSET
 LD DE,C_MAGIC
 CALL BOOT_CHECK4
 JP NZ,BOOT_FAIL_HOST5
 CALL G_WINDOW_HOST
 ; Enter the kernel at MMU3 (6000H). MMU4 keeps the gate until the kernel
 ; maps a component there.
 LD A,(G_PAGES+PG_KERNEL)
 LD E,A
 LD A,053H
 CALL NR_WR
 JP K_BASE

BOOT_FAIL_HOST5:
 CALL G_WINDOW_HOST
BOOT_FAIL:
 DI
 LD SP,G_STACK_TOP
 CALL G_HOSTMAP
 CALL G_SHUTDOWN
 LD E,0                 ; show the ULA screen for the ROM message
 LD A,06BH
 CALL NR_WR
 LD A,068H
 CALL NR_WR
 LD HL,G_FAILURE
BOOT_FAIL_PRINT:
 LD A,(HL)
 OR A
 JR Z,BOOT_FAIL_STOP
 PUSH HL
 RST 010H
 POP HL
 INC HL
 JR BOOT_FAIL_PRINT
BOOT_FAIL_STOP:
 DI
 HALT
 JR BOOT_FAIL_STOP

; HL = file offset (16 bits: only the parts below 64K are sought), BC = size,
; A = logical page. Seek the NEX handle and read into the page. CF on error.
BOOT_LOAD:
 PUSH BC
 PUSH AF
 LD D,H
 LD E,L                 ; DE = offset
 LD A,(G_NEXHANDLE)
 LD BC,0
 LD IX,0
 RST 8
 DB F_SEEK
 DI
 POP DE                 ; D = logical page
 POP BC
 RET C
 LD A,D
; A = logical page, BC = size: read from the current position of the NEX.
BOOT_READ:
 LD E,A
 LD D,0
 LD HL,G_PAGES
 ADD HL,DE
 LD A,(HL)
 LD (BOOT_PAGE),A
 CALL G_WINDOW
 LD (G_WANTED),BC
 LD A,(G_NEXHANDLE)
 LD IX,0A000H
 RST 8
 DB F_READ
 DI
 PUSH AF
 CALL G_WINDOW_HOST
 POP AF
 RET C
 LD HL,(G_WANTED)       ; a short read is an error
 OR A
 SBC HL,BC
 RET Z
 SCF
 RET
BOOT_PAGE: DB 0

; Compare 4 bytes at HL with DE. Z when equal.
BOOT_CHECK4:
 LD B,4
BOOT_CHECK4_NEXT:
 LD A,(DE)
 CP (HL)
 RET NZ
 INC HL
 INC DE
 DJNZ BOOT_CHECK4_NEXT
 RET

K_MAGIC: DB "SLK0"
C_MAGIC: DB "SLC0"
K_MAGIC_OFFSET EQU 060H
C_MAGIC_OFFSET EQU 003H
G_FAILURE: DB 13,"SLANG IDE: startup failed",13
 DB "(core, NextZXOS version, memory, pages 30-55 or NEX file).",13
 DB "Reset to return to NextZXOS.",13,0

; ---------------------------------------------------------------------------
; Gate call (from the kernel). The kernel has mapped this page at MMU4 and
; filled GA_*. MMU3 (the kernel) is replaced by the host page during the call,
; so this code switches to its own stack and returns only after restoring it.
; ---------------------------------------------------------------------------
GATE_CALL_IMPL:
 DI
 LD (G_KSP),SP
 LD SP,G_STACK_TOP
 LD A,053H
 CALL NR_RD
 LD (G_IDEMMU+3),A
 LD A,055H
 CALL NR_RD
 LD (G_IDEMMU+5),A
 LD A,056H
 CALL NR_RD
 LD (G_IDEMMU+6),A
 LD A,057H
 CALL NR_RD
 LD (G_IDEMMU+7),A
 CALL G_HOSTMAP
 LD A,(GA_WIN)
 CP 0FFH
 CALL NZ,G_WINDOW
 LD A,(GA_HOOK)
 LD (GATE_HOOK),A
 LD A,(GA_TIMED)
 OR A
 LD A,0                 ; NOP
 JR Z,GATE_SET_EI
 LD A,0FBH              ; EI
GATE_SET_EI:
 LD (GATE_EI),A
 LD A,G_IM2_TABLE/256
 LD I,A
 IM 2
 EXX
 LD HL,(GA_ALT_HL)
 LD DE,(GA_ALT_DE)
 EXX
 LD IY,05C3AH
 LD IX,(GA_IX)
 LD BC,(GA_BC)
 LD DE,(GA_DE)
 LD HL,(GA_AF)
 PUSH HL
 LD HL,(GA_HL)
 POP AF
GATE_EI:
 NOP                    ; patched: NOP or EI
 RST 8
GATE_HOOK:
 DB 0
 DI
 LD (GA_HL),HL
 LD (GA_DE),DE
 LD (GA_BC),BC
 LD (GA_IX),IX
 PUSH AF
 POP HL
 LD (GA_AF),HL
 ; Restore the IDE map for MMU3, MMU5-7.
 LD A,(G_IDEMMU+3)
 LD E,A
 LD A,053H
 CALL NR_WR
 LD A,(G_IDEMMU+5)
 LD E,A
 LD A,055H
 CALL NR_WR
 LD A,(G_IDEMMU+6)
 LD E,A
 LD A,056H
 CALL NR_WR
 LD A,(G_IDEMMU+7)
 LD E,A
 LD A,057H
 CALL NR_WR
 LD SP,(G_KSP)
 RET

; ---------------------------------------------------------------------------
; Gate exit (from the kernel, never returns): release everything and perform
; the same soft reset as LSX-Dodgers Next.
; ---------------------------------------------------------------------------
GATE_EXIT_IMPL:
 DI
 LD SP,G_STACK_TOP
 CALL G_HOSTMAP
 CALL G_SHUTDOWN
 LD E,0
 LD A,06BH
 CALL NR_WR
 LD A,068H
 CALL NR_WR
 LD A,08CH
 CALL NR_WR
 LD BC,01FFDH
 XOR A
 OUT (C),A
 LD BC,07FFDH
 OUT (C),A
 LD E,1
 LD A,2
 CALL NR_WR
 DI
GATE_EXIT_STOP:
 HALT
 JR GATE_EXIT_STOP

; Close the NEX handle, stop video, restore palette and speed, free pages.
; Requires the host map. Safe to call more than once.
G_SHUTDOWN:
 LD IY,05C3AH
 LD A,(G_NEXHANDLE)
 CP 0FFH
 JR Z,G_SHUT_NOHANDLE
 RST 8
 DB F_CLOSE
 DI
 LD A,0FFH
 LD (G_NEXHANDLE),A
G_SHUT_NOHANDLE:
 LD E,0
 LD A,06BH
 CALL NR_WR
 CALL G_PALETTE_RESTORE
 LD A,(G_SPEED_SAVED)
 OR A
 JR Z,G_SHUT_FREE
 LD A,(G_SPEED)
 LD E,A
 LD A,007H
 CALL NR_WR
 XOR A
 LD (G_SPEED_SAVED),A
G_SHUT_FREE:
 LD A,(G_ALLOC)
 OR A
 JR Z,G_SHUT_USER
 LD B,A
 LD HL,G_PAGES
G_SHUT_FREE_NEXT:
 PUSH BC
 PUSH HL
 LD E,(HL)
 LD D,0
 PUSH DE
 EXX
 POP DE
 LD HL,3                ; free page E'
 EXX
 CALL G_BANK
 POP HL
 POP BC
 INC HL
 DJNZ G_SHUT_FREE_NEXT
 XOR A
 LD (G_ALLOC),A
G_SHUT_USER:                    ; and the user's pages reserved so far
 LD A,(G_URES)
 OR A
 JR Z,G_SHUT_DONE
 LD B,A
 LD E,PG_USER_FIRST
G_SHUT_USER_NEXT:
 LD L,3                 ; rc_bank_free
 CALL G_BANKE
 INC E
 DJNZ G_SHUT_USER_NEXT
 XOR A
 LD (G_URES),A
G_SHUT_DONE:
 IM 1
 RET

; IDE_BANK with L = reason and E = page. Keeps BC and E. CF=1 success.
G_BANKE:
 PUSH BC
 PUSH DE
 LD H,0
 LD D,H
 PUSH HL
 PUSH DE
 EXX
 POP DE
 POP HL
 EXX
 CALL G_BANK
 POP DE
 POP BC
 RET
; IDE_BANK through M_P3DOS. Reason/page in HL'/DE'. Returns E, CF=1 success.
G_BANK:
 LD DE,IDE_BANK
 LD C,7
 RST 8
 DB M_P3DOS
 DI
 RET

; Host map for MMU0-3 and MMU5-7 (MMU4 keeps the gate).
G_HOSTMAP:
 LD HL,G_HOSTMMU
 LD D,050H
 LD B,8
G_HOSTMAP_NEXT:
 LD A,D
 CP 054H
 JR Z,G_HOSTMAP_SKIP
 LD E,(HL)
 CALL NR_WR
G_HOSTMAP_SKIP:
 INC HL
 INC D
 DJNZ G_HOSTMAP_NEXT
 RET

; Map physical page A at MMU5 (A000H).
G_WINDOW:
 LD E,A
 LD A,055H
 JP NR_WR
G_WINDOW_HOST:
 LD A,(G_HOSTMMU+5)
 JR G_WINDOW

G_PALETTE_SAVE:
 LD A,014H
 CALL NR_RD
 LD (G_OLD14),A
 LD A,040H
 CALL NR_RD
 LD (G_OLD40),A
 LD A,043H
 CALL NR_RD
 LD (G_OLD43),A
 AND 08FH
 OR 030H                ; read/write the first tilemap palette
 LD E,A
 LD A,043H
 CALL NR_WR
 LD HL,G_PALETTE
 LD D,0
 LD B,16
G_PALETTE_SAVE_NEXT:
 LD E,D
 LD A,040H
 CALL NR_WR
 LD A,041H
 CALL NR_RD
 LD (HL),A
 INC HL
 LD A,044H
 CALL NR_RD
 LD (HL),A
 INC HL
 INC D
 DJNZ G_PALETTE_SAVE_NEXT
 LD A,(G_OLD43)
 LD E,A
 LD A,043H
 CALL NR_WR
 LD A,1
 LD (G_PALSAVED),A
 RET
G_PALETTE_RESTORE:
 LD A,(G_PALSAVED)
 OR A
 RET Z
 LD A,043H
 CALL NR_RD
 AND 08FH
 OR 030H
 LD E,A
 LD A,043H
 CALL NR_WR
 LD HL,G_PALETTE
 LD D,0
 LD B,16
G_PALETTE_RESTORE_NEXT:
 LD E,D
 LD A,040H
 CALL NR_WR
 LD E,(HL)
 INC HL
 LD A,044H
 CALL NR_WR
 LD E,(HL)
 INC HL
 CALL NR_WR
 INC D
 DJNZ G_PALETTE_RESTORE_NEXT
 LD A,(G_OLD14)
 LD E,A
 LD A,014H
 CALL NR_WR
 LD A,(G_OLD43)
 LD E,A
 LD A,043H
 CALL NR_WR
 LD A,(G_OLD40)
 LD E,A
 LD A,040H
 CALL NR_WR
 XOR A
 LD (G_PALSAVED),A
 RET

; NextReg access: A = register; NR_RD returns A, NR_WR writes E. BC kept.
NR_RD:
 PUSH BC
 LD BC,NR_SELECT
 OUT (C),A
 INC B
 IN A,(C)
 POP BC
 RET
NR_WR:
 PUSH BC
 LD BC,NR_SELECT
 OUT (C),A
 INC B
 OUT (C),E
 POP BC
 RET

GATE_CODE_END:

; ---------------------------------------------------------------------------
; Gate variables (cleared at boot except G_ENTRY_C).
; ---------------------------------------------------------------------------
 DS 09900H-$
G_ENTRY_C:      DB 0FFH         ; NEX handle captured before clearing
G_VARS:
G_NEXHANDLE:    DB 0
G_HOSTMMU:      DS 8
G_PAGES:        DS PG_MAX
G_IDEMMU:       DS 8
G_ALLOC:        DB 0
G_URES:         DB 0            ; user's pages reserved (from PG_USER_FIRST)
G_SPEED:        DB 0
G_SPEED_SAVED:  DB 0
G_PALSAVED:     DB 0
G_OLD14:        DB 0
G_OLD40:        DB 0
G_OLD43:        DB 0
G_KSP:          DW 0
G_WANTED:       DW 0
G_PALETTE:      DS 32
G_VARS_END:

; Argument block (layout.inc G_ARGS) lives at 9A00-9AFF.
 DS G_IM2_HANDLER-$
; IM2 handler: count frames for timed calls.
 PUSH HL
 LD HL,(GA_FRAMES)
 INC HL
 LD (GA_FRAMES),HL
 POP HL
 EI
 RETI
 DS 0C000H-$
 END
