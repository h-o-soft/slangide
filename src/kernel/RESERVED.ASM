; SLANG IDE - template for the reserved area at FD00-FDFF in U7.
;
; The kernel copies these 256 bytes to U7 before every run, patches the
; RT_* bytes, and fills the IM2 table at FE00-FF00 with 0FDH. Code here runs
; with the user's memory map: it must not rely on the stack being valid
; (RT_RETURN) and must not page MMU7 (it lives there). Standard Z80 only.

 INCLUDE "../layout.inc"

 ORG RT_BASE
 JP RT_RETURN_IMPL      ; FD00 RT_RETURN
 JP RT_LAUNCH_IMPL      ; FD03 RT_LAUNCH
 DS RT_KPAGE-$
 DB 0                   ; FD10 RT_KPAGE
 DB 0FFH,0FFH,10        ; FD11 RT_HOSTMMU (patched)
 DB 0                   ; FD14 RT_UPAGE3
 DW 08000H              ; FD15 RT_ENTRY
 DB 0                   ; FD17 RT_CRIT
 DB 0                   ; FD18 RT_PEND
 DB 0                   ; FD19 RT_BRKCNT
 DB 0                   ; FD1A RT_REASON
 DB 0                   ; FD1B RT_HOVER
 DB 0                   ; FD1C RT_HOSTB9 (patched)
 DS RT_HANDLES-$
 DS RT_NHANDLES,0FFH    ; FD20 RT_HANDLES
 DS 0FD30H-$

; Back to the IDE. A = reason. Stack and MMU0-6 may be anything.
; Copper and DMA keep running under DI: stop them before anything is
; remapped or restored (a Copper move can write MMU registers).
RT_RETURN_IMPL:
 DI
 LD (RT_REASON),A
 LD BC,NR_SELECT
 LD A,062H              ; Copper control: stop
 OUT (C),A
 INC B
 XOR A
 OUT (C),A
 LD BC,0006BH           ; zxnDMA: disable
 LD A,083H
 OUT (C),A
 LD BC,NR_SELECT
 LD A,050H
 OUT (C),A
 INC B
 LD A,(RT_HOSTMMU)
 OUT (C),A
 DEC B
 LD A,051H
 OUT (C),A
 INC B
 LD A,(RT_HOSTMMU+1)
 OUT (C),A
 DEC B
 LD A,052H
 OUT (C),A
 INC B
 LD A,(RT_HOSTMMU+2)
 OUT (C),A
 DEC B
 LD A,053H
 OUT (C),A
 INC B
 LD A,(RT_KPAGE)
 OUT (C),A
 DEC B
 LD A,0B9H              ; divMMC's entry points as at launch (__LOWRAM)
 OUT (C),A
 INC B
 LD A,(RT_HOSTB9)
 OUT (C),A
 JP K_RETURN_VEC

; From the kernel: MMU4-7 already map U4-U7. Map U3 and enter the program
; with interrupts disabled. The IDE SLANGINIT sets SP, IM 2 and EI.
RT_LAUNCH_IMPL:
 LD BC,NR_SELECT
 LD A,053H
 OUT (C),A
 INC B
 LD A,(RT_UPAGE3)
 OUT (C),A
 LD SP,RT_BASE
 LD HL,(RT_ENTRY)
 JP (HL)

; Frame interrupt: watch CAPS SHIFT + SPACE (the Next BREAK key).
RT_HANDLER:
 PUSH AF
 PUSH BC
 LD BC,07FFEH           ; SPACE is bit 0 of row 7FH
 IN A,(C)
 RRA
 JR C,RT_HANDLER_UP
 LD B,0FEH              ; CAPS SHIFT is bit 0 of row FEH
 IN A,(C)
 RRA
 JR C,RT_HANDLER_UP
 LD A,(RT_BRKCNT)
 INC A
 LD (RT_BRKCNT),A
 CP RT_BREAK_FRAMES
 JR C,RT_HANDLER_DONE
 LD A,(RT_CRIT)
 OR A
 JR Z,RT_HANDLER_BREAK
 LD A,1                 ; inside a file call: break when it finishes
 LD (RT_PEND),A
 JR RT_HANDLER_DONE
RT_HANDLER_BREAK:
 LD A,RR_BREAK
 JP RT_RETURN_IMPL      ; the interrupted stack is abandoned
RT_HANDLER_UP:
 XOR A
 LD (RT_BRKCNT),A
RT_HANDLER_DONE:
 POP BC
 POP AF
 EI
 RETI
RT_CODE_END:
 DS RT_IM2_HANDLER-$
 JP RT_HANDLER          ; FDFD, reached through the table at FE00
 END
