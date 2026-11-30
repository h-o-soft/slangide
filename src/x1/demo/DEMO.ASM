; SLANG IDE for X1 - the demo component: the kernel's entries
; tried from a component that the kernel read from SLANGIDE.DAT into the
; storage and then to COMP_BASE. Q: back to LSX.

 INCLUDE "layout.inc"
 INCLUDE "kapi.inc"

DEMO_BUF        EQU CDATA_BASE      ; (the compiler's data page: free here)

 ORG COMP_BASE
 JP DEMO_MAIN
 DB "SLC0"

DEMO_MAIN:
 CALL K_CLS
 LD HL,DEMO_TITLE
 CALL K_PUTS
 ; the storage: a page through the window, then read back directly
 LD A,PG_DATA
 LD E,1
 CALL K_SMAP
 LD HL,WIN_BASE
 LD BC,02000H
DEMO_FILL:
 LD A,L
 XOR H
 LD (HL),A
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,DEMO_FILL
 CALL K_SFLUSH
 LD A,PG_TEXT                   ; another page in the window
 LD E,0
 CALL K_SMAP
 LD A,PG_DATA
 LD HL,01F00H
 LD DE,DEMO_BUF
 LD BC,0100H
 CALL K_SREAD
 LD HL,DEMO_BUF                 ; (WIN_BASE + 1F00H + i: low ^ high)
 LD B,0
 LD C,0
DEMO_CHECK:
 LD A,C
 XOR 0BFH                       ; high byte of WIN_BASE + 1F00H
 CP (HL)
 JR NZ,DEMO_BAD
 INC HL
 INC C
 DJNZ DEMO_CHECK
 LD HL,DEMO_OK
 JR DEMO_SAID
DEMO_BAD:
 LD HL,DEMO_NG
DEMO_SAID:
 CALL K_PUTS
 CALL K_PRESENT
DEMO_KEY:
 CALL K_GETKEY
 CP 'Q'
 JP Z,K_EXIT
 CP 'q'
 JP Z,K_EXIT
 LD L,A
 LD H,0
 CALL K_PUTDEC
 LD A,' '
 CALL K_PUTC
 CALL K_PRESENT
 JR DEMO_KEY

DEMO_TITLE:  DB "SLANG IDE for X1 - stage 1",13,0
DEMO_OK:     DB "storage: ok",13,0
DEMO_NG:     DB "storage: NG",13,0
DEMO_END:
