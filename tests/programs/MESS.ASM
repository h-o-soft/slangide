; Changes the display/speed/interrupt registers, then remaps MMU0-6 from code
; copied into U7 and returns through RT_RETURN (R2, R3).
 INCLUDE "HEAD.inc"
MAIN:
 LD HL,REGS
MESS_NEXT:
 LD A,(HL)
 CP 0FFH
 JR Z,MESS_PALETTE
 INC HL
 LD E,(HL)
 INC HL
 CALL NR
 JR MESS_NEXT
MESS_PALETTE:
 LD A,043H
 LD E,030H
 CALL NR
 LD A,040H
 LD E,0
 CALL NR
 LD B,8
MESS_PAL:
 LD A,041H
 LD E,0AAH
 CALL NR
 DJNZ MESS_PAL
 LD A,2
 OUT (0FEH),A
 LD HL,STUB
 LD DE,0F000H
 LD BC,STUB_END-STUB
 LDIR
 JP 0F000H
; Position independent: remaps MMU0-6 to pages 32-38 and leaves.
STUB:
 LD BC,NR_SELECT
 LD D,050H
 LD E,32
STUB_NEXT:
 OUT (C),D
 INC B
 OUT (C),E
 DEC B
 INC D
 INC E
 LD A,D
 CP 057H
 JR NZ,STUB_NEXT
 LD A,RR_STOP
 JP RT_RETURN
STUB_END:
REGS:
; The Copper gets a one-instruction list (HALT) before it is started: CSpect
; stops in its debugger when the Copper runs uninitialised memory.
 DB 061H,0, 062H,0, 060H,0FFH, 060H,0FFH
 DB 007H,0, 069H,080H, 015H,001H, 06BH,0, 062H,0C0H, 04CH,0, 022H,006H
 DB 0C4H,0, 014H,0, 068H,0, 0C0H,0E1H
 DB 0FFH
 INCLUDE "TAIL.inc"
