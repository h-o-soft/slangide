; All MMU accesses run with interrupts disabled. References include the
; caller's hardware map and all three IOCS maps. Only claim FREE/GFREE.
InitPages:
 IN A,(0B4H)
 LD (SavedIndex),A
 XOR A
 OUT (0B4H),A
 LD HL,References
 LD BC,08B5H
 INIR
 LD HL,0570H
 LD DE,References+8
 LD BC,24
 LDIR
 RET

; A = compiler page -> A = physical block. Preserve BC,DE,HL,IX,IY.
GetPage:
 CP PG_RAW
 JR NZ,PageId
 LD A,(RawPage)
PageId:
 CP PG_MAX
 JP NC,NoSpace
 PUSH HL
 PUSH DE
 PUSH BC
 LD E,A
 LD D,0
 LD HL,PageTable
 ADD HL,DE
 LD A,(HL)
 OR A
 JR NZ,HavePage
 LD A,E
 LD (Requested),A
 PUSH HL
 LD D,1
FindPage:
 LD A,D
 CP 32
 LD E,40H
 JR C,TryPage
 LD A,(AllowVideo)
 OR A
 JP Z,Reclaim
 LD E,20H
TryPage:
 LD H,5
 LD A,D
 ADD A,40H
 LD L,A
 LD A,(HL)
 CP E
 JR NZ,NextPage
 LD BC,References
 PUSH HL
 LD H,32
CheckRef:
 LD A,(BC)
 AND 3FH
 CP D
 JR Z,InUse
 INC BC
 DEC H
 JR NZ,CheckRef
 POP HL
 LD A,E
 ADD A,98H
 LD (HL),A
 JR AssignPage
InUse:
 POP HL
NextPage:
 INC D
 LD A,D
 CP 48
 JR C,FindPage
Reclaim:
 CALL EvictModule
AssignPage:
 POP HL
 LD (HL),D
 LD A,(Requested)
 CP PG_MOD0
 CALL NC,RestoreModule
 LD A,D
HavePage:
 POP BC
 POP DE
 POP HL
 RET

RestoreMap:
 LD HL,References
 XOR A
 OUT (0B4H),A
 LD B,8
RestoreSlot:
 LD A,(HL)
 OUT (0B5H),A
 INC HL
 DJNZ RestoreSlot
 LD A,(SavedIndex)
 OUT (0B4H),A
 RET
; PG_MAP borrows the original A000H block, owned by the slashAPP.
; Drop this alias before freeing any entries in the page table.
DropMap:
 XOR A
 LD (PageTable+PG_MAP),A
 JP RestoreMap
ReleasePages:
 CALL DropMap
 LD DE,PageTable
 LD B,PG_MAX
 JR FreeOne

; Once compilation ends, retain only the main and module output pages.
ReleaseWork:
 CALL DropMap
 LD DE,PageTable
 LD B,PG_OUT0+2
 CALL FreeOne
 LD DE,PageTable+PG_OUT0+PG_OUTN
 LD B,PG_MOD0-PG_OUT0-PG_OUTN
FreeOne:
 LD A,(DE)
 PUSH AF
 XOR A
 LD (DE),A
 POP AF
 INC DE
 OR A
 JR Z,FreeNext
 ADD A,40H
 LD L,A
 LD H,5
 CP 60H
 LD C,40H
 JR C,Owner
 LD C,20H
Owner:
 LD A,C
 ADD A,98H
 CP (HL)
 JR NZ,FreeNext
 LD (HL),C
FreeNext:
 DJNZ FreeOne
 RET

; Map one 8 KiB block at A000H. The visible window is authoritative.
; Map HL (byte offset from logical page A) and return its window address.
MapOffset:
 CALL PageOffset
 JR MapPage
PageOffset:
 PUSH BC
 LD C,A
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,C
 LD C,A
 LD A,H
 AND 1FH
 OR WIN_HI
 LD H,A
 LD A,C
 POP BC
 RET
MapPage:
 DI
 PUSH BC
 CALL GetPage
 LD B,A
 LD A,5
 OUT (0B4H),A
 LD A,B
 OUT (0B5H),A
 POP BC
 OR A
 RET
ReadBlock:
 CALL Transfer
 LDIR
 JR EndTransfer
WriteBlock:
 CALL Transfer
 EX DE,HL
 LDIR
EndTransfer:
 LD A,5
 OUT (0B4H),A
 LD A,(OldWindow)
 OUT (0B5H),A
 OR A
 RET
Transfer:
 DI
 PUSH AF
 LD A,5
 OUT (0B4H),A
 IN A,(0B5H)
 LD (OldWindow),A
 POP AF
 CALL MapPage
 RES 6,H
 SET 7,H
 SET 5,H
 RET
FillPage:
 PUSH AF
 LD A,E
 LD HL,0
 CALL Transfer
 POP AF
 LD (HL),A
 LD DE,0A001H
 LD BC,01FFFH
 LDIR
 JR EndTransfer

; The first two compressed pages are below C000H. Decode them through
; slot 6, then reuse the consumed prefix at 4000H for the remaining pages.
Unpack:
 LD HL,Packed
NextBlock:
 LD A,(HL)
 INC HL
 CP 255
 JR Z,AllLoaded
 CALL GetPage
 LD C,A
 LD A,H
 CP 60H
 LD A,6
 JR C,UpperSlot
 OUT (0B4H),A
 LD A,(References+6)
 OUT (0B5H),A
 LD A,2
UpperSlot:
 OUT (0B4H),A
 ADD A,A
 ADD A,A
 ADD A,A
 ADD A,A
 ADD A,A
 LD D,A
 LD E,0
 LD A,C
 OUT (0B5H),A
Group:
 LD C,(HL)
 INC HL
 LD B,8
Token:
 SRL C
 JR C,BackRef
 LD A,(HL)
 LD (DE),A
 INC HL
 INC DE
 JR Advance
BackRef:
 PUSH BC
 LD C,(HL)
 INC HL
 LD A,(HL)
 INC HL
 PUSH HL
 LD H,D
 LD L,E
 PUSH AF
 AND 15
 LD B,A
 OR A
 SBC HL,BC
 POP AF
 AND 0F0H
 RRCA
 RRCA
 RRCA
 RRCA
 ADD A,3
 LD C,A
 LD B,0
 LDIR
 POP HL
 POP BC
Advance:
 LD A,D
 AND 1FH
 OR E
 JR Z,NextBlock
 DJNZ Token
 JR Group
AllLoaded:
 CALL RestoreMap
 ; Copy the resident and helper into the original slashAPP slots.
 ; Neither needs backing storage after startup.
 LD A,PG_COMP0
 LD HL,0
 LD DE,COMP_BASE
 LD BC,02000H
 CALL ReadBlock
 LD A,PG_COMP1
 LD HL,0
 LD DE,06000H
 LD BC,02000H
 CALL ReadBlock
 LD A,PG_COMPX
 LD HL,0
 LD DE,0C000H
 LD BC,02000H
 CALL ReadBlock
 ; The initial A000H block held packed data. It is now available as
 ; backing for the map cache, which is only used during compilation.
 LD A,(References+5)
 AND 3FH
 LD (PageTable+PG_MAP),A
 LD DE,PageTable+PG_COMP0
 LD B,1
 CALL FreeOne
 LD DE,PageTable+PG_COMPX
 LD B,1
 JP FreeOne
SavedIndex: DB 0
References: DS 32
PageTable: DS PG_MAX
AllowVideo: DB 0
OldWindow: DB 0

; -ve uses 32 independent EMM slots. Otherwise pack pages 0..7 into one block.
; Each logical page has a 1 KiB slot of (count,value) pairs, 0 means 256.
; Never evict the live A000H window. A failed compression leaves it intact.
EvictModule:
 CALL RememberWindow
 LD C,0
Victim:
 LD B,0
 LD HL,PageTable+PG_MOD0
 ADD HL,BC
 LD A,(ScratchMap)
 AND 3FH
 CP (HL)
 JR Z,SkipVictim
 LD A,(HL)
 OR A
 JR Z,SkipVictim
 PUSH HL
 PUSH BC
 CALL ScratchPage
 LD A,(EmActive)
 OR A
 JR Z,PackVictim
 LD A,1
 CALL EmPage
 POP BC
 POP HL
 LD D,(HL)
 LD (HL),0
 LD HL,Stored
 ADD HL,BC
 INC (HL)
 JP RecoverWindow
PackVictim:
 CALL CompressPage
 POP BC
 POP HL
 JR C,SkipVictim
 LD D,(HL)
 LD (HL),0
 LD HL,Stored
 ADD HL,BC
 INC (HL)
 LD A,(PageTable+PG_STORE)
 OR A
 JR NZ,StoreVictim
 LD A,D
 LD (PageTable+PG_STORE),A
 LD D,0
StoreVictim:
 CALL ScratchPage
 CALL SlotAddress
 EX DE,HL
 LD HL,Stage
 LD BC,1024
 LDIR
 EX DE,HL
 ; SlotAddress preserves D in VictimBlock.
 LD A,(VictimBlock)
 LD D,A
 OR A
 JP NZ,RecoverWindow
 LD C,0
 JR Victim
SkipVictim:
 INC C
 LD A,(EmActive)
 OR A
 LD A,C
 JR Z,ShortList
 CP 32
 JR C,Victim
 JR Exhausted
ShortList:
 CP 8
 JR C,Victim
Exhausted:
 CALL RecoverWindow
 JP NoSpace

RestoreModule:
 SUB PG_MOD0
 LD C,A
 LD B,0
 LD HL,Stored
 ADD HL,BC
 LD A,(HL)
 OR A
 RET Z
 DEC (HL)
 CALL RememberWindow
 LD A,(EmActive)
 OR A
 JR Z,FromStore
 PUSH DE
 LD A,D
 CALL ScratchPage
 XOR A
 CALL EmPage
 POP DE
 JP RecoverWindow
FromStore:
 LD A,(PageTable+PG_STORE)
 CALL ScratchPage
 CALL SlotAddress
 LD DE,Stage
 LD BC,1024
 LDIR
 LD A,(VictimBlock)
 PUSH AF
 CALL ScratchPage
 LD HL,Stage
 LD DE,WIN_BASE
ExpandRun:
 LD B,(HL)
 INC HL
 LD A,(HL)
 INC HL
ExpandByte:
 LD (DE),A
 INC DE
 DJNZ ExpandByte
 LD A,D
 CP WIN_HI+32
 JR NZ,ExpandRun
 POP AF
 LD D,A
RecoverWindow:
 LD A,(ScratchMap)
ScratchPage:
 PUSH AF
 LD A,5
 OUT (0B4H),A
 POP AF
 OUT (0B5H),A
 RET
RememberWindow:
 LD A,5
 OUT (0B4H),A
 IN A,(0B5H)
 LD (ScratchMap),A
 RET
SlotAddress:
 LD A,D
 LD (VictimBlock),A
 LD A,C
 ADD A,A
 ADD A,A
 ADD A,WIN_HI
 LD H,A
 LD L,0
 RET
CompressPage:
 LD HL,WIN_BASE
 LD DE,Stage
PackRun:
 LD A,(HL)
 LD C,A
 LD B,0
CountRun:
 INC HL
 INC B
 JR Z,EndRun
 LD A,H
 CP WIN_HI+32
 JR Z,EndRun
 LD A,C
 CP (HL)
 JR Z,CountRun
EndRun:
 LD A,B
 LD (DE),A
 INC DE
 LD A,C
 LD (DE),A
 INC DE
 LD A,H
 CP WIN_HI+32
 RET Z
 LD A,D
 CP 0F6H
 JR C,PackRun
 SCF
 RET
Requested: DB 0
ScratchMap: DB 0
VictimBlock: DB 0
Stored EQU Unpack+80
Stage EQU 0F200H
