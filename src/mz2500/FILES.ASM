; Preflight all output names before writing the first page.
; IOCS path argument in the low-memory name buffer.
OutputArgs:
 LD HL,OutputName
NameArgs:
 LD DE,0A01H
 LD B,0
NameByte:
 LD A,(HL)
 LD (DE),A
 OR A
 JR Z,NameReady
 INC HL
 INC DE
 INC B
 JR NameByte
NameReady:
 EX DE,HL
 LD DE,0A01H
 RET
TooLong:
 LD HL,SizeError
 JP FailMessage

OpenSource:
 LD HL,InputName
 CALL NameArgs
 RST 18H
 DB 2DH
 LD A,1       ; Use the same logical unit for OPEN, READ and CLOSE.
 LD D,1
 LD E,0
 RST 18H
 DB 33H
 LD A,1
 LD (IsOpen),A
 RST 18H
 DB 2EH
 LD A,(0800H)
 CP 3
 RET Z
 LD A,0F3H
 JP N_TRY_ERROR
ReadSector:
 LD A,1
 RST 18H
 DB 2EH
 LD HL,Buffer
 LD DE,0
 LD B,0
ReadByte:
 RST 18H
 DB 27H
 JR C,ReadEnd
 OR A
 JR Z,ReadEnd
 CP 1AH
 JR Z,ReadEnd
 LD (HL),A
 INC HL
 INC DE
 DJNZ ReadByte
 JR ReadReturn
ReadEnd:
 LD A,1
 LD (AtEnd),A
ReadReturn:
 LD (Count),DE
 RET
CloseSource:
 LD A,(IsOpen)
 OR A
 RET Z
 LD B,1
 RST 18H
 DB 38H
 XOR A
 LD (IsOpen),A
 RET

SaveObject:
 LD HL,(Handover+IDE_PC)
 LD DE,04000H
 OR A
 SBC HL,DE
 JP NZ,Failed
 LD HL,(Handover+IDE_CODEEND)
 LD DE,04000H
 OR A
 SBC HL,DE
 JP C,Failed
 CALL ReleaseWork
 LD HL,(Handover+IDE_CODEEND)
 LD DE,04000H
 OR A
 SBC HL,DE
 LD IX,Handover+IDE_MODPAGES
 LD A,(IX+0)
 OR (IX+1)
 OR (IX+2)
 OR (IX+3)
 CALL NZ,PackModules
 LD A,H
 CP 0A0H
 JP NC,TooLong
 LD (CodeSize),HL
 LD DE,16
 ADD HL,DE
 LD (MainSize),HL
 LD DE,0A001H
 OR A
 SBC HL,DE
 JP NC,TooLong
 CALL CheckName
 JR NewFile
CheckName:
 LD HL,FindOutput
 CALL N_TRY
 JP NZ,OutputError
 LD A,(Found)
 OR A
 RET Z
 LD HL,ExistsError
 JP FailMessage
NewFile:
 ; A footer can straddle two output pages. Advance the linear offset
 ; independently of the window, including when the code ends at 6000H.
 LD DE,Footer
 LD BC,16
 LD HL,(CodeSize)
FooterByte:
 PUSH HL
 LD A,PG_OUT0+2
 CALL MapOffset
 LD A,(DE)
 LD (HL),A
 INC DE
 DEC C
 JR Z,FooterEnd
 POP HL
 INC HL
 JR FooterByte
FooterEnd:
 POP DE
 INC L
 JR Z,Padded
 XOR A
PadSector:
 LD (HL),A
 INC L
 JR NZ,PadSector
Padded:
 CALL RestoreMap
 LD A,(Total)
 OR A
 JR Z,NoParts
 LD HL,ModulesMsg
 CALL ConsoleText
NoParts:
 LD IX,WriteModule
 CALL EachPart
 LD HL,SaveMsg
 CALL ConsoleText
 XOR A
 CALL SelectPart
 LD HL,(MainSize)
 LD (FileSize),HL
 CALL WriteFile
 XOR A
 LD (Written),A
 RET
WriteModule:
 PUSH BC
 LD A,(FileBase)
 CALL GetPage
 LD D,A
 LD A,6
 OUT (0B4H),A
 LD A,D
 OUT (0B5H),A
 LD HL,SaveModule
 CALL N_TRY
 PUSH AF
 CALL RestoreMap
 POP AF
 JP NZ,OutputError
 POP BC
 LD A,C
 INC A
 LD (Written),A
 JP PartDone
SaveModule:
 CALL OutputArgs
 JP SaveWindow
WriteFile:
 LD HL,0
 LD (Cursor),HL
 LD HL,Allocate
 CALL N_TRY
 JP NZ,OutputError
 LD HL,FindOutput
 CALL N_TRY
 JP NZ,OutputError
 LD A,(Found)
 OR A
 JP Z,OutputError
WriteNext:
 CALL Tick
 LD HL,(Cursor)
 LD A,(FileBase)
 CALL MapOffset
 LD DE,Buffer
 LD BC,256
 LDIR
 LD HL,(Cursor)
 INC H
 LD (Cursor),HL
 CALL RestoreMap
 LD HL,StoreRecord
 CALL N_TRY
 JP NZ,OutputError
 LD HL,(FileSize)
 LD DE,256
 OR A
 SBC HL,DE
 LD (FileSize),HL
 JR C,WriteDone
 JR NZ,WriteNext
WriteDone:
 XOR A
 LD (Created),A
 RET

FindOutput:
 XOR A
 LD (Found),A
 CALL OutputArgs
FindArgs:
 RST 18H
 DB 2CH
 XOR A
 RST 18H
 DB 39H
 LD HL,1000H
 LD DE,32
 LD B,64
FindEntry:
 LD A,(HL)
 OR A
 JR NZ,EntryFound
 ADD HL,DE
 DJNZ FindEntry
 JR SearchEnd
EntryFound:
 LD (Found),A
 LD DE,30
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (RecordNo),DE
SearchEnd:
 RST 18H
 DB 43H
 RET
PublishMap:
 LD HL,N_TRY_CPU
 LD DE,0578H
 LD BC,8
 LDIR
 RET
Allocate:
 CALL OutputArgs
 RST 18H
 DB 2DH
 LD A,1
 LD (0800H),A
 LD HL,0
 LD (0812H),HL
 LD (081EH),HL
 LD HL,(FileSize)
 LD (0814H),HL
 LD A,(FileBase)
 CP PG_OUT0+2
 LD HL,04000H
 JR Z,Header
 LD HL,0C000H
Header:
 LD (0816H),HL
 JR Z,Executable
 LD HL,0
Executable:
 LD (0818H),HL
 CALL Stamp
 CALL PublishMap
 LD DE,Buffer
 XOR A
 RST 18H
 DB 31H
 LD A,1
 LD (Created),A
 RET
StoreRecord:
 CALL OutputArgs
 RST 18H
 DB 2CH
 CALL PublishMap
 LD BC,(RecordNo)
 LD DE,256
 LD HL,Buffer
 LD A,2
 RST 18H
 DB 42H
 LD HL,(RecordNo)
 INC HL
 LD (RecordNo),HL
 RET
RemovePartial:
 CALL OutputArgs
DeleteArgs:
 RST 18H
 DB 2DH
 XOR A
 RST 18H
 DB 3DH
 RET

; Main suffix, including NUL. Empty for e.g. -o hello.
Suffix: DB ".OBJ",0
 DS 13,0
ExistsError: DB "Output exists",13,0
SizeError: DB "File too large",13,0
Footer: DB "slashAPP",1,0
 DW 04000H,0,0
; Argument parsing has finished before CopyName.
InputName EQU Start
; The decompressor is never entered after CopyName.
OutputName EQU Unpack
SourceSize: DW 0
CodeSize: DW 0
FileSize: DW 0
Cursor: DW 0
Count: DW 0
RecordNo: DW 0
AtEnd: DB 0
Created: DB 0
IsOpen: DB 0
Found: DB 0
Buffer EQU 0F600H


; Walk four bytes of the linker bitmap in ascending page order.
EachPart:
 LD IY,Handover+IDE_MODPAGES
 LD C,0
PartByte:
 LD A,(IY+0)
 INC IY
PartLoop:
 SRL A
 PUSH AF
 PUSH BC
 JR NC,PartSkip
 LD A,C
 LD B,'0'
PartTens:
 CP 10
 JR C,PartDigits
 SUB 10
 INC B
 JR PartTens
PartDigits:
 ADD A,'0'
 LD (Ext0+3),A
 LD A,B
 LD (Ext0+2),A
 LD A,C
 ADD A,PG_MOD0
 LD HL,Ext0
 CALL SetBase
 POP BC
 PUSH BC
 CALL InvokePart
PartSkip:
 POP BC
 INC C
 POP AF
 LD B,A
 LD A,C
 AND 7
 LD A,B
 JR NZ,PartLoop
 LD A,C
 CP 32
 JR C,PartByte
 RET
InvokePart:
 JP (IX)
SelectPart:
 LD HL,Suffix
 LD A,PG_OUT0+2
SetBase:
 LD (FileBase),A
 LD DE,(SuffixPtr)
CopySuffix:
 LD A,(HL)
 LD (DE),A
 INC HL
 INC DE
 OR A
 JR NZ,CopySuffix
 RET
Rollback:
 LD A,(Written)
 OR A
 RET Z
 LD IX,Undo
 JP EachPart
Undo:
 LD A,(Written)
 CP C
 RET C
 RET Z
 LD HL,RemovePartial
 JP N_TRY

PackModules:
 LD (CodeSize),HL
 LD HL,(SuffixPtr)
 LD DE,OutputName+14
 OR A
 SBC HL,DE
 JP NC,Usage
 LD IX,Describe
 CALL EachPart
Attach:
 XOR A
 CALL SelectPart
 ; Align to 1 KiB so the loader fits entirely in one output page.
 LD HL,(CodeSize)
 LD DE,03FFH
 ADD HL,DE
 JP C,TooLong
 LD A,H
 AND 0FCH
 CP 80H
 JP NC,TooLong
 LD H,A
 LD L,0
 LD (LoaderOffset),HL
 LD C,A
 LD HL,Relocs
FixNext:
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD A,D
 OR E
 JR Z,PatchEntry
 LD A,(DE)
 ADD A,C
 LD (DE),A
 JR FixNext
PatchEntry:
 LD A,PG_OUT0+2
 CALL MapPage
 LD HL,(WIN_BASE+1)
 LD (L_MainCall+1),HL
 LD HL,(LoaderOffset)
 LD DE,04000H
 ADD HL,DE
 LD (WIN_BASE+1),HL
 LD HL,(LoaderOffset)
 LD DE,(CodeSize)
 OR A
 SBC HL,DE
 JR Z,CopyLoader
 LD B,H
 LD C,L
 EX DE,HL
 LD A,PG_OUT0+2
 CALL MapOffset
ZeroGap:
 LD (HL),0
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,ZeroGap
CopyLoader:
 LD HL,(LoaderOffset)
 LD A,PG_OUT0+2
 CALL MapOffset
 EX DE,HL
 LD HL,LoaderImage
 LD BC,LoaderEnd-LoaderImage
 LDIR
 CALL RestoreMap
 LD HL,(LoaderOffset)
 LD DE,LoaderEnd-LoaderImage
 ADD HL,DE
 RET
Describe:
 ; The main name itself must not be one of the pages being created.
 LD A,(Suffix+1)
 AND 0DFH
 CP 'M'
 JR NZ,Distinct
 LD HL,(Suffix+2)
 LD DE,(Ext0+2)
 OR A
 SBC HL,DE
 JR NZ,Distinct
 LD A,(Suffix+4)
 OR A
 JP Z,Usage
Distinct:
 LD HL,Total
 INC (HL)
 CALL Tick
 PUSH BC
 CALL CheckName
 POP BC
 LD B,0
 LD HL,L_Blocks
 ADD HL,BC
 LD (HL),80H
 LD HL,L_Checksums
 ADD HL,BC
 ADD HL,BC
 PUSH HL
 LD DE,L_Names
 LD HL,OutputName
 ; OutputName overlays spent code. Leave loader padding zero.
CopyLoaderName:
 LD A,(HL)
 LDI
 OR A
 JR NZ,CopyLoaderName
 LD A,(FileBase)
 CALL MapPage
 LD HL,WIN_BASE
 CALL PageCRC
 POP HL
 LD (HL),E
 INC HL
 LD (HL),D
 JP RestoreMap
SuffixPtr: DW 0
MainSize: DW 0
LoaderOffset: DW 0
FileBase: DB 0
Written: DB 0
Ext0: DB ".M00",0
 INCLUDE "CRC.INC"
 INCLUDE "loader.inc"
