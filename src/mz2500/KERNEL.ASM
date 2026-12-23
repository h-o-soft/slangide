; slash4000 CLI host. The boot image is loaded into the six A4 pages.
 INCLUDE "layout.inc"
 INCLUDE "kapi.inc"
 ORG 04000H
 JP Start
Packed:
 INCLUDE "data.bin",B
PackedEnd:
 ORG K_BASE
 JP Start
 JP PutChar
 JP CompilerText
 JP Unsupported
 JP Nothing
 JP Nothing
 JP MZ25_FILE_CODE
 JP MZ25_FILE_CODE+3
 JP MZ25_FILE_CODE+6
 JP Unsupported
 JP Unsupported
 JP Unsupported
 JP FillPage
 JP Finished
 JP Failed
; Use only unused MZ jump table slots. build_mz2500 checks each gap.
LastChar: DB 13
Ticks: DB 0
Total: DB 0
Done: DB 0
Before_PUTDEC:
 ORG K_PUTDEC
 JP PutNumber
ConsoleText:
 CALL EndLine
 JP PutString
EndLine:
 PUSH AF
 LD A,(LastChar)
 CP 13
 JR Z,LineDone
 LD A,13
 CALL PutChar
LineDone:
 POP AF
 RET
Before_STOPPED:
 ORG K_STOPPED
 JP TooLong
 ORG K_TEXTCOPY
 JP TextSize
SaveMsg: DB "Save OBJ",0
; A page allocation can abort a read without returning to PREPROC.
; Do not enter the helper before it has been unpacked.
CloseInclude:
 LD A,(MZ25_FILE_ACTIVE)
 OR A
 RET Z
 JP K_FCLOSE
Before_IDEBLOCK:
 ORG MZ25_FILE_ACTIVE
 DB 0
 ORG K_IDEBLOCK
 JP GetIDE
; One dot per eight coarse events. Preserve the caller's flags and
; registers. Never print inside a sector transfer or an MMU index/data pair.
Tick:
 PUSH AF
 PUSH HL
 LD HL,Ticks
 INC (HL)
 LD A,(HL)
 AND 7
 JR NZ,TickDone
 LD A,'.'
 CALL PutChar
TickDone:
 POP HL
 POP AF
 RET
Before_SETRAW:
 ORG K_SETRAW
 JP SelectModule
ModulesMsg: DB "Modules",0
CallerSP: DW 0
Result: DW 0
Before_SREAD:
 ORG K_SREAD
 JP ReadBlock
 JP WriteBlock
 JP PeekByte
 JP PokeByte
 JP PeekWord
 JP PokeWord
 JP Unsupported
 JP MapPage
 JP Nothing

SelectModule:
 CALL Tick
 LD A,E
 CP PG_USER_LAST+1
 JP NC,Failed
 ADD A,PG_MOD0
 LD (RawPage),A
 RET
RawPage: DB 0
PeekByte:
 PUSH HL
 CALL Transfer
 LD A,(HL)
 POP HL
 PUSH AF
 CALL EndTransfer
 POP AF
 RET
PokeByte:
 PUSH HL
 CALL Transfer
 LD (HL),E
 POP HL
 JP EndTransfer
Unsupported:
 SCF
 RET
Nothing:
 XOR A
 RET
TextSize:
 LD HL,CompileMsg
 CALL PutString
 LD HL,(SourceSize)
 RET
GetIDE:
 LD HL,Handover
 RET
PeekWord:
 PUSH HL
 CALL Transfer
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 JP EndTransfer
PokeWord:
 PUSH HL
 CALL Transfer
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 JP EndTransfer

BeforeStartup:
 ORG MZ25_FILE_CTX
Start:
 ; An A4 caller may use our stack range. Move its return address
 ; before the first push. CallerSP is the SP expected after RET.
 DI
 POP HL
 LD (CallerSP),SP
 LD SP,CALLER_TOP
 PUSH HL
 PUSH IX
 PUSH IY
 PUSH BC
 PUSH DE
 CALL InitPages
 POP DE
 POP BC
 LD HL,0A401H
 OR A
 SBC HL,BC
 JP NZ,Usage
 LD HL,02F00H
 OR A
 SBC HL,DE
 JP NZ,Usage
 LD HL,(02F00H)
 LD DE,03441H
 OR A
 SBC HL,DE
 JP NZ,Usage
 ; A4 argv[1..argc-1]. Parse before Unpack reuses the startup code.
 LD A,(02F02H)
 CP 2
 JP C,Usage
 CP 6
 JP NC,Usage
 DEC A
 LD B,A
 LD IX,02F06H
ArgLoop:
 CALL NextArg
 LD A,(HL)
 CP '-'
 JR Z,Option
 LD A,(SourceArg+1)
 OR A
 JP NZ,Usage
 LD (SourceArg),HL
 JR ArgNext
Option:
 CALL ParseOption
ArgNext:
 DJNZ ArgLoop
 LD HL,(SourceArg)
 LD A,H
 OR A
 JP Z,Usage
 LD A,(AllowVideo)
 OR A
 JR Z,GotName
 PUSH HL
 LD HL,HideGraphics
 CALL N_TRY
 ; No filename yet: OutputName still contains the unpacker.
 JP NZ,IOErrorCode
 POP HL
 JR GotName
NextArg:
 LD L,(IX+0)
 LD H,(IX+1)
 INC IX
 INC IX
 LD A,(HL)
 OR A
 JP Z,Usage
 RET
SourceArg: DW 0
GotName:
 PUSH HL
 CALL Unpack
 ; Reclaim dead decompressor bytes after the filename and RTC scratch.
 LD HL,Stored
 LD B,32
 XOR A
ClearStored:
 LD (HL),A
 INC HL
 DJNZ ClearStored
 POP HL
 CALL CopyName
 XOR A
 LD HL,CDATA_BASE
 LD (HL),A
 LD DE,CDATA_BASE+1
 LD BC,01FFFH
 LDIR
 LD HL,ReadMsg
 CALL PutString
 CALL LoadSource
 CALL EndLine
 ; The SOURCE context can overwrite Start (including InputName) now.
 LD HL,Handover
 LD DE,Handover+1
 LD BC,IDE_SIZE-1
 LD (HL),0
 LDIR
 LD A,IDE_COMPILEONLY
 LD (Handover+IDE_MODE),A
 JP COMP_BASE

HideGraphics:
 LD A,1
 LD HL,0
 OR A
 RST 18H
 DB 53H
 RET
ReadMsg: DB "Read",0
 ; The main BSD reader runs once, before any external source opens.
LoadSource:
 LD HL,OpenSource
 CALL N_TRY
 JP NZ,InputError
ReadMore:
 CALL Tick
 LD HL,ReadSector
 CALL N_TRY
 JP NZ,InputError
 LD HL,(SourceSize)
 LD BC,(Count)
 LD A,B
 OR C
 JR Z,ReadDone
 ; All non-final reads are 256 bytes, so no copy crosses an 8K window.
 PUSH HL
 ADD HL,BC
 JP C,TooLong
 LD (SourceSize),HL
 POP HL
 LD A,PG_TEXT
 CALL PageOffset
 LD DE,Buffer
 CALL WriteBlock
 LD A,(AtEnd)
 OR A
 JR Z,ReadMore
ReadDone:
 LD HL,CloseSource
 CALL N_TRY
 JP NZ,InputError
 LD HL,(SourceSize)
 LD A,H
 OR L
 JP Z,Failed
 RET
StartupEnd:
UsageText: DB "Usage: slc [-v|-ve] [-o NAME] NAME.SL",13,0
Finished:
 LD SP,CSTK_TOP
 LD A,(Handover+IDE_RESULT)
 CP IR_OK
 JP NZ,Failed
 CALL SaveObject
 LD HL,Saved
 CALL ConsoleText
 LD HL,OutputName
 CALL PutString
 LD A,13
 CALL PutChar
 LD HL,0
 JR Leave
NoSpace:
 LD HL,SpaceError
 JR FailMessage
Usage:
 LD HL,UsageText
 JR FailMessage
OutputError:
 LD HL,OutputName
 JR NamedIOError
InputError:
 LD HL,InputName
NamedIOError:
 CALL EndLine
 PUSH AF
 CALL PutString
 LD A,32
 CALL PutChar
 POP AF
IOErrorCode:
 CP 174
 LD HL,ProtectedText
 JR Z,FailTail
 PUSH AF
 LD HL,IOText
ShowIO:
 CALL PutString
 POP AF
 LD L,A
 LD H,0
 CALL PutNumber
 LD HL,Newline
 JR FailTail
Failed:
 LD HL,CompileError
FailMessage:
 CALL EndLine
FailTail:
 LD SP,CSTK_TOP
 CALL PutString
 LD HL,1
Leave:
 LD (Result),HL
 CALL CloseInclude
 LD HL,CloseSource
 CALL N_TRY
 LD A,(Created)
 OR A
 JR Z,ReturnShell
 LD HL,RemovePartial
 CALL N_TRY
ReturnShell:
 CALL Rollback
 DI
 CALL ReleasePages
 CALL EmClose
 LD HL,(Result)
 LD SP,CSTK_TOP
 POP IY
 POP IX
 POP DE
 LD SP,(CallerSP)
 PUSH DE
 EI
 RET

PutString:
 LD A,(HL)
 OR A
 RET Z
 CALL PutChar
 INC HL
 JR PutString
PutChar:
 LD (LastChar),A
 PUSH AF
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 PUSH IY
 RST 18H
 DB 3
 ; IOCS can enable interrupts. Keep MMU index/data pairs atomic.
 DI
 POP IY
 POP IX
 POP HL
 POP DE
 POP BC
 POP AF
 RET
PutNumber:
 LD BC,10
 LD DE,0
Divide:
 OR A
 SBC HL,BC
 JR C,Digit
 INC DE
 JR Divide
Digit:
 ADD HL,BC
 PUSH HL
 EX DE,HL
 LD A,H
 OR L
 CALL NZ,PutNumber
 POP HL
 LD A,L
 ADD A,'0'
 JR PutChar

Saved: DB "Saved ",0
SpaceError: DB "No free 8K block",13,0
IOText: DB "IOCS error ",0
ProtectedText: DB "Write protected (174)"
Newline: DB 13,0
CompileError: DB "Compile failed",13,0
CompileMsg: DB "Compile.",0
; Slot 6 is restored before every return from module I/O.
Handover EQU MZ25_FILE_BUF+256
CompilerText:
 LD A,(LastChar)
 CP '.'
 JP NZ,PutString
 JP ConsoleText
; Written is the rollback page cursor, not a count (PAGE can be sparse).
; Report completed writes in groups of four, plus the last one.
PartDone:
 LD HL,Done
 INC (HL)
 LD A,(Total)
 CP (HL)
 JR Z,Report
 LD A,(HL)
 AND 3
 RET NZ
Report:
 LD A,32
 CALL PutChar
 LD A,(Done)
 CALL PrintCount
 LD A,'/'
 CALL PutChar
 LD A,(Total)
PrintCount:
 LD L,A
 LD H,0
 JP PutNumber
 INCLUDE "EMM.ASM"
 INCLUDE "PAGES.ASM"
 INCLUDE "FILES.ASM"
 INCLUDE "MZ_GUARD.INC"
; The name is still in EmName. 132 can mean either resource ran out.
; Count entries before EmClose releases this build's spill files.
SwapReason: DW 0
EmExists: DB " exists",13,0
SwapFailed:
 CALL EndLine
 LD HL,(SwapReason)
 PUSH HL
 LD HL,EmName
 PUSH AF
 CALL PutString
 POP AF
 POP HL
 LD B,A
 LD A,H
 OR L
 JP NZ,FailTail
 LD A,B
 CP 132
 JR NZ,SwapCode
 LD HL,CountDir
 CALL N_TRY
 JR NZ,SwapUnknown
 LD A,(DirUsed)
 CP 63
 LD HL,NoSlots
 JP NC,FailTail
 LD HL,SpaceHint
 JP FailTail
SwapUnknown:
 LD A,132
SwapCode:
 CP 1
 JP Z,SwapInvalid
 PUSH AF
 LD HL,SwapIO
 JP ShowIO
CountDir:
 LD HL,AllEm
 CALL NameArgs
 RST 18H
 DB 2CH
 XOR A
 RST 18H
 DB 39H
 LD HL,1000H
 LD DE,32
 LD BC,4000H
CountNext:
 LD A,(HL)
 OR A
 JR Z,CountSkip
 INC C
CountSkip:
 ADD HL,DE
 DJNZ CountNext
 LD A,C
 LD (DirUsed),A
 RST 18H
 DB 43H
 RET
DirUsed EQU Unpack+76

SwapIO: DB " swap IOCS ",0
KernelEnd:
; Startup only. Leave the first 96 bytes for EMM CRCs and ownership.
; Compression can reuse all of Stage after the source name is copied.
 ORG Stage+96
 INCLUDE "ARGS.ASM"
ArgsEnd:
 ORG 0F700H
ExtraStart:
AllEm: DB "EMM:*",0
SwapInvalid:
 LD HL,EmError+4
 JP FailTail
; IOCS 79h returns units first. Pack YY, MM:5 DD:6 HH:6 MI:7 in BCD.
; Reuse dead unpacker bytes beyond OutputName. Called under N_TRY.
Stamp:
 LD A,4
 LD DE,Unpack+64
 RST 18H
 DB 79H
 XOR A
 LD DE,Unpack+70
 RST 18H
 DB 79H
 LD HL,Unpack+69
 CALL Bcd
 LD (081AH),A
 CALL Bcd
 LD D,A
 CALL Bcd
 ADD A,A
 ADD A,A
 LD E,A
 LD B,3
StampShift:
 SLA E
 RL D
 DJNZ StampShift
 LD A,D
 LD (081BH),A
 LD HL,Unpack+75
 CALL Bcd
 LD C,0
 SRL A
 RR C
 OR E
 LD (081CH),A
 CALL Bcd
 OR C
 LD (081DH),A
 RET
Bcd:
 LD A,(HL)
 DEC HL
 RLCA
 RLCA
 RLCA
 RLCA
 OR (HL)
 DEC HL
 RET
SpaceHint: DB " check space (132)",13,0
NoSlots: DB " dir full (132)",13,0
ExtraEnd:
 ORG 0FFF0H
 DB "slashAPP",1,0
 DW 04000H,0,0
