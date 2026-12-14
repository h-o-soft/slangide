; Compiler, msx: the compiler's helper CMX at C000H-CBFFH (PG_COMPX; put
; there by the kernel from SLANG.DAT before each compile). The msx chost*.inc
; jump here. Included by host/chost_parts.inc at the end of COMP.ASM: one
; assembly with the compiler, so the names are shared.
;
; The storage is the mapper's segments, reached by the kernel through page 2
; (K_SREAD / K_SWRITE copy, K_SMAP puts an even page's segment there): the
; compiler's byte at a time readers and writers each keep a copy of 256 bytes
; of one page, as the X1's CX1 (common/compiler/XCACHE.inc, shared with it).
; An overlay (C_OVERLAY) is a copy too, read in by K_SREAD.

 ORG 0C000H,0A000H

X_OUTBUF        EQU CMX_BUFS        ; the copies: 256-byte blocks, not in the image
X_MAPBUF        EQU CMX_BUFS+0100H
X_TEXTBUF       EQU CMX_BUFS+0200H
X_SLBBUF        EQU CMX_BUFS+0300H
M_SLBBUF1       EQU CMX_BUFS+0400H  ; the runtime library's three more
M_SLBBUF2       EQU CMX_BUFS+0500H
M_SLBBUF3       EQU CMX_BUFS+0600H
X_END           EQU CMX_END

 INCLUDE "common/compiler/XCACHE.inc"  ; the copies and their users (x1 and msx)

; X_SPIN polls the keyboard. XCACHE.inc calls it before it loads a block
; into a copy (the X1 shows something moving there), and C_FLOATOP before
; each FLOAT operation. The compiler runs with interrupts off (C_MAIN's DI),
; so neither the BIOS nor DOS reads the keys while it works; the keyboard's
; matrix is read here instead (the PPI: port AAH's low 4 bits choose the row,
; A9H reads it, 0 = held). With CTRL+C held, it ends with _TERM 9EH (.CTRLC).
; With CTRL+STOP held, it ends with _TERM 9FH (.STOP). These are the codes
; DOS ends a program with when it finds the keys itself, so COMMAND2 says "*** Ctrl-C pressed" (or
; "*** Ctrl-STOP pressed") whichever of the two found the keys first, and in
; a batch file asks whether to end it. DOS calls the kernel's abort routine
; first (K_ABORTED: the segments given back, page 2 as it was).
; Neither output file has been opened at these points: NAME.MAP is written
; at the end of the map without loading a block (X_MAPWRITE), and NAME.COM
; by the kernel after the compiler. With no such keys held, every register
; and the flags are kept, and port AAH is put back as it was (its high bits:
; the CAPS lamp, the cassette, the click).
X_SPIN:
 PUSH AF
 PUSH BC
 IN A,(0AAH)
 LD B,A                         ; port AAH as it was
 AND 0F0H
 LD C,A
 OR 6                           ; row 6: CTRL, bit 1
 OUT (0AAH),A
 IN A,(0A9H)
 AND 2
 JR NZ,X_SPIN_KEPT
 LD A,C
 OR 3                           ; row 3: C, bit 0
 OUT (0AAH),A
 IN A,(0A9H)
 RRCA
 LD A,09EH                      ; (.CTRLC; LD keeps the flags)
 JR NC,X_SPIN_STOP
 LD A,C
 OR 7                           ; row 7: STOP, bit 4
 OUT (0AAH),A
 IN A,(0A9H)
 AND 010H
 LD A,09FH                      ; (.STOP)
 JR Z,X_SPIN_STOP
X_SPIN_KEPT:
 LD A,B
 OUT (0AAH),A
 POP BC
 POP AF
 RET
X_SPIN_STOP:                    ; A = the code
 LD C,B
 LD B,A
 LD A,C
 OUT (0AAH),A                   ; port AAH as it was
 LD C,62H                       ; _TERM B
 JP BDOS

;
; C_SLBBYTE (host/chost_slb.inc): HL = SLB offset -> A = byte. Keeps BC, DE,
; HL. The runtime library has four copies of 256 bytes, not one: the linker
; goes between the SLB's index and the pieces it takes, and one copy was read
; anew again and again (HELLO: 597 times, 41 blocks). X_SLB is the first of
; them (XCACHE.inc's X_WIN and X_MAPWRITE know it; the window never shows a
; page of the SLB, and after X_MAPWRITE the SLB is not read); the others are
; only read here. M_ORDER: the four, the one used last first; a block in none
; of them is read into the last (X_CGET: the library is only read, never
; written back).
M_SLBBYTE:
 PUSH HL
 PUSH DE
 LD A,H                         ; E = the page, H = the block in it (X_SLBBYTE)
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_SLB0
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 PUSH IX
 LD IX,(M_ORDER)                ; the one used last
 LD A,(IX+XC_PAGE)
 CP E
 JR NZ,M_SLB_FIND
 LD A,(IX+XC_HI)
 CP H
 JR NZ,M_SLB_FIND
 LD H,(IX+XC_BUF)
M_SLB_BYTE:
 POP IX
 LD A,(HL)
 POP DE
 POP HL
 RET
M_SLB_FIND:                     ; the other three, else the oldest
 PUSH BC
 PUSH HL
 LD HL,M_ORDER+2
 LD D,3
M_SLB_NEXT:
 LD C,(HL)
 INC HL
 LD B,(HL)                      ; BC = a copy, HL = its high byte in M_ORDER
 LD A,(BC)                      ; (XC_PAGE)
 CP E
 JR NZ,M_SLB_NOT
 INC BC
 LD A,(BC)                      ; (XC_HI)
 DEC BC
 EX (SP),HL
 CP H
 EX (SP),HL
 JR Z,M_SLB_FRONT
M_SLB_NOT:
 INC HL
 DEC D
 JR NZ,M_SLB_NEXT
 DEC HL                         ; none: the last (BC), read in anew
M_SLB_FRONT:                    ; the ones before it one place later, it first
 PUSH DE
 PUSH BC
 LD D,H
 LD E,L
 LD BC,M_ORDER+1
 OR A
 SBC HL,BC                      ; the bytes before it
 LD B,H
 LD C,L
 LD H,D
 LD L,E
 DEC HL
 DEC HL
 LDDR
 POP BC
 LD (M_ORDER),BC
 POP DE
 POP HL
 POP BC
 LD IX,(M_ORDER)
 CALL X_CGET
 JR M_SLB_BYTE

M_ORDER: DW X_SLB,M_SLB1,M_SLB2,M_SLB3
M_SLB1: DB 0FFH,0,0,M_SLBBUF1/256  ; (as XCACHE.inc's copies)
M_SLB2: DB 0FFH,0,0,M_SLBBUF2/256
M_SLB3: DB 0FFH,0,0,M_SLBBUF3/256

X_EXTREAD: DB 0                 ; 1: a file besides the text was read
X_TOUCHED: DS 28                ; the output's blocks written (0000H-DFFFH)
                                ;  (CMX is put in for each compile: 0)

; The end mark: CMX's last bytes. The kernel checks it where the build says
; CMX ends (K_COMPX_LEN): all of CMX came from SLANG.DAT.
X_ENDMARK: DB "SLM1"
X_CODE_END:
