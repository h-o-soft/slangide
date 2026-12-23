; Linked after the main program. Entry + 3 holds the "MZ" signature.
; MZ_MODULE calls Switch at entry + 119.
 INCLUDE "loaderorg.inc"
 JP BeginLoad
 DB "MZ"
; 80H = defined but not yet loaded. Zero = absent.
Blocks: DS 32
Checksums: DS 64
Names: DS 18
; MZ_MODULE tail-calls this entry with A = logical page.
Switch:
 PUSH IX
 PUSH IY
 LD C,A
 LD B,0
 LD A,I
 PUSH AF
 DI
 IN A,(0B4H)
 PUSH AF
 LD IX,Blocks
 ADD IX,BC
 LD A,(IX+0)
 OR A
 LD HL,0
 JR Z,SwitchDone
 LD D,A
 LD A,6
 OUT (0B4H),A
 LD A,D
 OUT (0B5H),A
 LD A,(Shared)
 CP D
 JR NZ,Selected
 LD A,(Current)
 CP C
 JR Z,Selected
 LD A,C
 LD (Current),A
 LD HL,Checksums
 ADD HL,BC
 ADD HL,BC
 LD E,(HL)
 INC HL
 LD D,(HL)
 CALL Fetch
Selected:
 LD HL,1
SwitchDone:
 POP AF
 OUT (0B4H),A
 POP AF
 POP IY
 POP IX
 RET PO
 EI
 RET
Shared: DB 0
Current: DB 255
LastBlock: DB 0
DiskOnly: DB 0
BeginLoad:
 PUSH IX
 PUSH IY
 DI
 ; slash4000 A4 argv[1] = -d forces a single reusable block.
 LD HL,0A401H
 OR A
 SBC HL,BC
 JR NZ,AutoMode
 LD HL,02F00H
 OR A
 SBC HL,DE
 JR NZ,AutoMode
 LD A,(02F02H)
 CP 2
 JR NZ,AutoMode
 LD HL,(02F06H)
 LD A,(HL)
 CP '-'
 JR NZ,AutoMode
 INC HL
 LD A,(HL)
 OR 20H
 CP 'd'
 JR NZ,AutoMode
 INC HL
 LD A,(HL)
 OR A
 JR NZ,AutoMode
 INC A
 LD (DiskOnly),A
AutoMode:
 LD (CallerSP),SP
 LD HL,0
 ADD HL,SP
 LD DE,Frame
 LD BC,6
 LDIR
 LD SP,0FF00H
 IN A,(0B4H)
 LD (SavedIndex),A
 XOR A
 OUT (0B4H),A
 LD HL,Refs
 LD BC,08B5H
 INIR
 LD HL,0570H
 LD DE,Refs+8
 LD BC,24
 LDIR
 LD IX,Blocks
 LD IY,Checksums
 LD B,32
LoadNext:
 PUSH BC
 LD A,(IX+0)
 OR A
 LD E,(IY+0)
 LD D,(IY+1)
 CALL NZ,LoadOne
 INC IX
 INC IY
 INC IY
 POP BC
 DJNZ LoadNext
 CALL RestoreSlot
 EI
MainCall:
 CALL 0
 DI
 JR Finish
LoadError:
 LD HL,LoadMessage
 JR Report
OutOfRam:
 LD HL,RamMessage
Report:
 LD SP,0FF00H
 CALL RestoreSlot
PrintError:
 LD A,(HL)
 OR A
 JR Z,Reported
 PUSH HL
 RST 18H
 DB 3
 DI
 POP HL
 INC HL
 JR PrintError
Reported:
 LD HL,1
Finish:
 LD (ExitResult),HL
 CALL RestoreSlot
 LD B,32
 LD DE,Blocks
FreeNext:
 LD A,(DE)
 CALL FreeBlock
 INC DE
 DJNZ FreeNext
 LD HL,Frame
 LD DE,(CallerSP)
 LD BC,6
 LDIR
 LD HL,(ExitResult)
 LD SP,(CallerSP)
 POP IY
 POP IX
 EI
 RET
RestoreSlot:
 LD A,6
 OUT (0B4H),A
 LD A,(Refs+6)
 OUT (0B5H),A
 LD A,(SavedIndex)
 OUT (0B4H),A
 RET
FreeBlock:
 CP 32
 RET NC
 OR A
 RET Z
 ADD A,40H
 LD L,A
 LD H,5
 LD A,(HL)
 CP 0D8H
 RET NZ
 LD (HL),40H
 RET

; Only use FREE main RAM absent from the CPU and all three IOCS maps.
LoadOne:
 PUSH DE
 LD A,(DiskOnly)
 OR A
 JR Z,AllocateBlock
 LD A,(LastBlock)
 OR A
 JR NZ,UseShared
AllocateBlock:
 LD D,1
Candidate:
 LD H,5
 LD A,D
 ADD A,40H
 LD L,A
 LD A,(HL)
 CP 40H
 JR NZ,SkipBlock
 LD BC,Refs
 LD E,32
CheckRef:
 LD A,(BC)
 AND 3FH
 CP D
 JR Z,SkipBlock
 INC BC
 DEC E
 JR NZ,CheckRef
 LD (HL),0D8H
 LD (IX+0),D
 LD A,D
 LD (LastBlock),A
 PUSH IX
 POP HL
 LD DE,Blocks
 OR A
 SBC HL,DE
 LD A,L
 LD (Current),A
 LD D,(IX+0)
 LD A,6
 OUT (0B4H),A
 LD A,D
 OUT (0B5H),A
 POP DE
Fetch:
 PUSH DE
 LD HL,ReadModule
 CALL N_TRY
 JP NZ,LoadError
 LD HL,0C000H
 CALL PageCRC
 POP HL
 OR A
 SBC HL,DE
 JP NZ,LoadError
 RET
SkipBlock:
 INC D
 LD A,D
 CP 32
 JR C,Candidate
 LD A,(LastBlock)
 OR A
 JP Z,OutOfRam
UseShared:
 LD (Shared),A
 LD (IX+0),A
 POP DE
 RET

ReadModule:
 LD HL,Names
 LD DE,0A01H
 LD B,0
CopyArg:
 LD A,(HL)
 LD (DE),A
 OR A
 JR Z,ArgDone
 INC HL
 INC DE
 INC B
 JR CopyArg
ArgDone:
 LD A,(Current)
 LD C,'0'
Tens:
 CP 10
 JR C,Digits
 SUB 10
 INC C
 JR Tens
Digits:
 ADD A,'0'
 DEC DE
 LD (DE),A
 DEC DE
 LD A,C
 LD (DE),A
 INC DE
 INC DE
 EX DE,HL
 LD DE,0A01H
 RST 18H
 DB 2DH
 RST 18H
 DB 2FH
 LD A,(0800H)
 CP 1
 JR NZ,BadFile
 LD HL,(0814H)
 LD DE,02000H
 OR A
 SBC HL,DE
 JR NZ,BadFile
 LD HL,N_TRY_CPU
 LD DE,0578H
 LD BC,8
 LDIR
 LD HL,0C000H
 RST 18H
 DB 30H
 RET
BadFile:
 LD A,1
 JP N_TRY_ERROR
LoadMessage: DB "Module load failed",13,0
RamMessage: DB "No free 8K block",13,0
CallerSP: DW 0
ExitResult: DW 0 ; Caller frame may overlap the loader stack.
Frame: DS 6
SavedIndex: DB 0
Refs: DS 32
 INCLUDE "CRC.INC"
 INCLUDE "MZ_GUARD.INC"
