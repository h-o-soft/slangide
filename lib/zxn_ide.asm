; SLANG IDE runtime for programs run from the IDE (zxn target).
;
; Same fragment format as SLANG-compiler runtime/*.asm (; @name / @calls).
; These fragments replace the zxn ones of the same name when a program is
; built to run inside the IDE (docs/memory-map.md). FOPEN__ORIG and the
; other __ORIG names are the original zxn fragments, renamed by libpack.
; Reserved-area addresses (RT_*) and RR_* come from src/zxn/layout.inc.
; Linker symbols used: __WORK__, __WORKEND__, __IYWORK, __IYEND, MAIN,
; RUNTIME_INIT, __STACKTOP (E000H unless CONST __STACKTOP). Only "symbol +- constant" words may refer to them (libpack):
; the WORK size is computed at run time. WORK is never shorter than the 19
; bytes of register works (_BC.._SP), so the LDIR count is not 0.

; @name SLANGINIT
; @calls __START
DI
LD SP,__STACKTOP
JP __START


; @name SLANGINIT__LOWRAM
; @calls __LOWRAMON,__START
; CONST __LOWRAM = page (with CONST __NOROM = 1): 0000H-3FFFH are RAM.
DI
LD SP,__STACKTOP
CALL __LOWRAMON
JP __START


; @name __START
; @calls __IYCHK,STOP
; The start of SLANGINIT and SLANGINIT__LOWRAM: the IDE's IM 2 (its table
; and handler are in the reserved area), WORK cleared, MAIN.
LD A,RT_IM2_I
LD I,A
IM 2
LD HL,__WORKEND__
LD DE,__WORK__+1
XOR A
SBC HL,DE
LD B,H
LD C,L
LD HL,__WORK__
LD (HL),A
LDIR
CALL RUNTIME_INIT
LD IY,__IYWORK
OR A
CALL __IYCHK
EI
CALL MAIN
LD A,RR_END
JP RT_RETURN


; @name STOP
; @param_count 0
LD A,RR_STOP
JP RT_RETURN


; @name __IYCHK
; Right after ADD IY,BC (carry = 16-bit wrap). The frame [IY, IY+80H) must
; end at or below __IYEND. Keeps all registers when it returns.
JR C,.over
PUSH HL
PUSH DE
PUSH IY
POP HL
LD DE,080H
ADD HL,DE
JR C,.over2
LD DE,__IYEND
OR A
SBC HL,DE
JR Z,.ok
JR NC,.over2
.ok
POP DE
POP HL
RET
.over2
POP DE
POP HL
.over
LD A,RR_FRAME
JP RT_RETURN


; @name __RTEXIT
; Leave a deferred-break section. Keeps AF, HL and the rest.
PUSH AF
XOR A
LD (RT_CRIT),A
LD A,(RT_PEND)
OR A
JR NZ,.brk
POP AF
RET
.brk
LD A,RR_BREAK
JP RT_RETURN


; @name FOPEN
; @calls FOPEN__ORIG,__RTEXIT
; As zxn FOPEN (HL = name, DE = mode -> L = handle, CF = error); the handle is
; recorded in the reserved area so the IDE can close it after the run. When
; all RT_NHANDLES slots are in use the file is not opened: CF, L = 0E7H.
LD A,1
LD (RT_CRIT),A
PUSH HL
LD HL,RT_HANDLES
LD B,RT_NHANDLES
.find
LD A,(HL)
CP 0FFH
JR Z,.slot
INC HL
DJNZ .find
POP HL
LD A,1
LD (RT_HOVER),A
LD HL,0E7H
SCF
JP __RTEXIT
.slot
LD (.slotptr),HL
POP HL
CALL FOPEN__ORIG
JR C,.done
LD A,L
PUSH HL
LD HL,(.slotptr)
LD (HL),A
POP HL
OR A
.done
JP __RTEXIT
.slotptr
DW 0


; @name FCLOSE
; @calls FCLOSE__ORIG,__RTEXIT
; As zxn FCLOSE (L = handle). A handle whose close failed stays recorded.
LD A,1
LD (RT_CRIT),A
PUSH HL
CALL FCLOSE__ORIG
POP DE
JR C,.done
PUSH HL
PUSH BC
LD C,E
LD HL,RT_HANDLES
LD B,RT_NHANDLES
.find
LD A,(HL)
CP C
JR Z,.clear
INC HL
DJNZ .find
JR .out
.clear
LD (HL),0FFH
.out
POP BC
POP HL
OR A
.done
JP __RTEXIT


; @name FREAD
; @calls FREAD__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FREAD__ORIG
JP __RTEXIT


; @name FWRITE
; @calls FWRITE__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FWRITE__ORIG
JP __RTEXIT


; @name FSEEK
; @calls FSEEK__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FSEEK__ORIG
JP __RTEXIT


; @name FSTAT
; @calls FSTAT__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FSTAT__ORIG
JP __RTEXIT


; A: a stand-alone NEX (EXTEND W) links these instead of SLANGINIT, STOP and
; __IYCHK (the compiler looks for NAME__NEX, then NAME__ORIG, then NAME).
; Like the zxn SLANGINIT, but SP from __STACKTOP. The screen starts as the
; IDE's runs see it (K_RUN_PREPARE): the ULA on, the tilemap off, no pixels,
; black on white. After MAIN, as STOP: back to NextZXOS.
; @name SLANGINIT__NEX
; @calls __NEXSTART
DI
LD SP,__STACKTOP
JP __NEXSTART


; @name SLANGINIT__NEX__LOWRAM
; @calls __LOWRAMON,__NEXSTART
; As SLANGINIT__LOWRAM in a NEX. IM 1 would run 0038H, now RAM: IM 2 with the
; IDE's table at FE00H-FF00H (0FDH bytes) and EI / RETI at FDFDH (FD00H-FFFFH
; are not the program's in a NEX either).
DI
LD SP,__STACKTOP
CALL __LOWRAMON
LD HL,$FE00
LD DE,$FE01
LD BC,256
LD (HL),$FD
LDIR
LD HL,$EDFB                     ; FB ED 4D: EI / RETI
LD ($FDFD),HL
LD A,$4D
LD ($FDFF),A
LD A,$FE
LD I,A
IM 2
JP __NEXSTART


; @name __LOWRAMON
; @calls ZXN_LOWRAM_RST8
; NextReg B9H = 0 (divMMC's entry points at 0000H-0038H only while ROM 3 is
; seen; the IDE's return restores it), MMU0 and MMU1 = pages __LOWRAM and
; __LOWRAM+1, JP ZXN_LOWRAM_RST8 at 0008H for the file functions' RST $08.
LD BC,$243B
LD A,$B9
OUT (C),A
INC B
XOR A
OUT (C),A
LD HL,__LOWRAM
DEC B
LD A,$50
OUT (C),A
INC B
OUT (C),L
INC L
DEC B
LD A,$51
OUT (C),A
INC B
OUT (C),L
LD A,$C3
LD ($0008),A
LD HL,ZXN_LOWRAM_RST8
LD ($0009),HL
RET


; @name __NEXSTART
; @calls STOP__NEX
; The start of SLANGINIT__NEX and SLANGINIT__NEX__LOWRAM.
LD BC,$243B
LD A,$6B
OUT (C),A
INC B
XOR A
OUT (C),A
DEC B
LD A,$68
OUT (C),A
INC B
XOR A
OUT (C),A
LD HL,$4000
LD DE,$4001
LD BC,$17FF
LD (HL),0
LDIR
LD HL,$5800
LD DE,$5801
LD BC,$02FF
LD (HL),$38
LDIR
LD HL,__WORKEND__
LD DE,__WORK__+1
XOR A
SBC HL,DE
LD B,H
LD C,L
LD HL,__WORK__
LD (HL),A
LDIR
CALL RUNTIME_INIT
LD IY,__IYWORK
EI
CALL MAIN
JP STOP__NEX


; @name STOP__NEX
; @param_count 0
; Back to NextZXOS by the soft reset the IDE's EXTEND Q uses (as LSX-Dodgers
; Next): the ULA on, the tilemap off, NextReg 8CH, 1FFD and 7FFD to 0, then
; NextReg 02H = 1.
DI
LD BC,$243B
LD A,$6B
OUT (C),A
INC B
XOR A
OUT (C),A
DEC B
LD A,$68
OUT (C),A
INC B
XOR A
OUT (C),A
DEC B
LD A,$8C
OUT (C),A
INC B
XOR A
OUT (C),A
LD BC,$1FFD
OUT (C),A
LD B,$7F
OUT (C),A
LD BC,$243B
LD A,2
OUT (C),A
INC B
LD A,1
OUT (C),A
.stop
HALT
JR .stop


; @name __IYCHK__NEX
RET

