; -ve: page inactive modules through ordinary IOCS files on EMM:.
; The driver region above the filesystem is never claimed or addressed.
EmOpen:
 LD HL,EmOwned
 LD B,32
 XOR A
EmClear:
 LD (HL),A
 INC HL
 DJNZ EmClear
 LD A,1
 LD (EmActive),A
 RET

; C = page number, A = 0 reload / 1 save. Borrow slot 6 for bulk IOCS.
; The compiler's slot 6 and the directory record cursor must survive.
EmPage:
 CALL Tick
 LD (EmWriting),A
 CALL EmSelect
 LD HL,(RecordNo)
 PUSH HL
 LD A,5
 OUT (0B4H),A
 IN A,(0B5H)
 LD D,A
 LD A,6
 OUT (0B4H),A
 IN A,(0B5H)
 PUSH AF
 LD A,6
 OUT (0B4H),A
 LD A,D
 OUT (0B5H),A
 LD A,(EmWriting)
 OR A
 JR Z,EmReload
 LD HL,WIN_BASE
 CALL PageCRC
 LD HL,(EmCheck)
 LD (HL),E
 INC HL
 LD (HL),D
 LD HL,EmSave
 CALL N_TRY
 JR NZ,EmDone
 LD HL,(EmOwner)
 LD (HL),1
 XOR A
 JR EmDone
EmReload:
 LD HL,EmRead
 CALL N_TRY
 JR NZ,EmDone
 LD HL,WIN_BASE
 CALL PageCRC
 LD HL,(EmCheck)
 LD A,(HL)
 CP E
 JR NZ,EmInvalid
 INC HL
 LD A,(HL)
 CP D
 JR NZ,EmInvalid
 CALL EmRemove
 JR EmDone
EmInvalid:
 LD A,1
EmDone:
 JR NZ,EmStatus
 XOR A
EmStatus:
 LD C,A
 POP AF
 LD D,A
 LD A,6
 OUT (0B4H),A
 LD A,D
 OUT (0B5H),A
 POP HL
 LD (RecordNo),HL
 LD A,C
 OR A
 RET Z
 PUSH AF
 CALL RestoreMap
 POP AF
 JP SwapFailed

EmSelect:
 LD B,0
 LD HL,EmOwned
 ADD HL,BC
 LD (EmOwner),HL
 LD HL,EmCrc
 ADD HL,BC
 ADD HL,BC
 LD (EmCheck),HL
 LD A,C
 LD B,'0'
EmDecimal:
 CP 10
 JR C,EmDigits
 SUB 10
 INC B
 JR EmDecimal
EmDigits:
 ADD A,'0'
 LD (EmName+8),A
 LD A,B
 LD (EmName+7),A
 RET
EmArgs:
 LD HL,EmName
 JP NameArgs
EmSave:
 XOR A
 LD (Found),A
 CALL EmArgs
 CALL FindArgs
 LD A,(Found)
 OR A
 JR Z,EmFree
 LD HL,EmExists
 LD (SwapReason),HL
 JP EmBad
EmFree:
 CALL EmArgs
SaveWindow:
 RST 18H
 DB 2DH
 LD A,1
 LD (0800H),A
 LD HL,0
 LD (0812H),HL
 LD (0818H),HL
 LD (081EH),HL
 LD HL,02000H
 LD (0814H),HL
 LD HL,0C000H
 LD (0816H),HL
 CALL Stamp
 CALL PublishMap
 LD DE,0C000H
 XOR A
 RST 18H
 DB 31H
 RET
EmRead:
 CALL EmArgs
 RST 18H
 DB 2DH
 RST 18H
 DB 2FH
 LD A,(0800H)
 CP 1
 JR NZ,EmBad
 LD HL,(0814H)
 LD DE,02000H
 OR A
 SBC HL,DE
 JR NZ,EmBad
 CALL PublishMap
 LD HL,0C000H
 RST 18H
 DB 30H
 RET
EmBad:
 LD A,1
 JP N_TRY_ERROR

EmRemove:
 LD HL,EmDelete
 CALL N_TRY
 RET NZ
 LD HL,(EmOwner)
 LD (HL),0
 RET
EmDelete:
 CALL EmArgs
 JP DeleteArgs
EmClose:
 LD A,(EmActive)
 OR A
 RET Z
 LD C,0
EmNext:
 PUSH BC
 CALL EmSelect
 LD HL,(EmOwner)
 LD A,(HL)
 OR A
 JR Z,EmSkip
 CALL EmRemove
 JR Z,EmSkip
 LD HL,EmError
 CALL PutString
 LD HL,1
 LD (Result),HL
EmSkip:
 POP BC
 INC C
 LD A,C
 CP 32
 JR C,EmNext
 RET
EmName: DB "EMM:SLC00.TMP",0
EmError: DB "EMM: swap error",13,0
EmActive: DB 0
EmWriting: DB 0
EmOwner: DW 0
EmCheck: DW 0
; Only -ve uses these bytes. Stage[0..63] holds swap CRCs.
EmOwned EQU Stage+64
; -ve and the -v compression workspace are mutually exclusive.
EmCrc EQU Stage
