; Editor, x1: writing the stand-alone program (EXTEND W): NAME.COM.
; Included by common/editor/EFILE.ASM at its end.

; ---------------------------------------------------------------------------
; EXTEND W came back compiled (IR_OK): NAME.COM next to the edited file, the
; output from IDE_PC (0100H) to IDE_CODEEND, out of PG_OUT0.. (run address
; 0000H on: the first page from 0100H). Written by the safe steps (an old
; NAME.COM stays until the new one is complete). Not the edited file and
; not the IDE's own SLANGIDE.COM. A COM starts at 0100H: another ORG is
; refused.
E_WRITENEX:
 CALL E_DRAW
 CALL K_IDEBLOCK
 LD DE,IDE_PC
 ADD HL,DE
 LD A,(HL)
 OR A
 JR NZ,E_WRITENEX_ORG
 INC HL
 LD A,(HL)
 DEC A
 JR NZ,E_WRITENEX_ORG
 LD HL,E_NAME
 LD (E_DEST),HL
 LD DE,E_NEXNAME
 LD HL,E_EXT_COM
 CALL E_SAVENAME                ; NAME.COM
 LD HL,E_NEXNAME
 LD (E_DEST),HL
 CALL E_SAMENAME                ; not the edited file itself
 JR Z,E_WRITENEX_BADNAME
 LD HL,E_NEXNAME
 LD DE,E_IDECOM
 CALL E_SAMENAME_NEXT           ; nor the IDE
 JR Z,E_WRITENEX_IDE
 LD HL,E_NEXNAME                ; there already? Overwrite (Y/N)?
 LD B,FA_READ
 CALL K_FOPEN
 JR NC,E_WRITENEX_THERE
 LD A,1                         ; not seen: the save may replace nothing
 JR E_WRITENEX_SEEN
E_WRITENEX_THERE:
 CALL K_FCLOSE                  ; (A = the handle)
 LD HL,E_MSG_FOVERQ
 CALL E_SETMSG
 LD HL,E_NEXNAME
 CALL E_APPENDMSG
 LD HL,E_MSG_FYN
 CALL E_FASK
 LD A,0
 JR Z,E_WRITENEX_SEEN
 LD (E_MSG),A
 RET
E_WRITENEX_BADNAME:
 LD HL,E_MSG_NEXBAD
 JP E_SETMSG
E_WRITENEX_IDE:
 LD HL,E_MSG_COMIDE
 JP E_SETMSG
E_WRITENEX_ORG:
 LD HL,E_MSG_COMORG
 JP E_SETMSG
E_WRITENEX_SEEN:
 LD (E_COMNEW),A
 CALL K_IDEBLOCK                ; the length: IDE_CODEEND - IDE_PC
 PUSH HL
 POP IX
 LD L,(IX+IDE_CODEEND)
 LD H,(IX+IDE_CODEEND+1)
 LD E,(IX+IDE_PC)
 LD D,(IX+IDE_PC+1)
 OR A
 SBC HL,DE
 LD (E_COMLEN),HL
 CALL E_OPENTMP
 JR C,E_WRITENEX_FAIL
 LD HL,(E_COMLEN)               ; the first page, from IDE_PC (0100H)
 LD BC,02000H-0100H
 PUSH HL
 OR A
 SBC HL,BC
 POP HL
 JR NC,E_WRITENEX_FIRST
 LD B,H
 LD C,L
E_WRITENEX_FIRST:
 PUSH BC
 LD A,(E_TMP+6)
 LD E,PG_OUT0
 LD HL,0100H
 CALL K_FWRITE
 POP HL                         ; asked
 JR C,E_WRITENEX_CLOSE
 OR A
 SBC HL,BC
 JR NZ,E_WRITENEX_CLOSE         ; short
 LD HL,(E_COMLEN)               ; then the next pages from their starts
 OR A
 SBC HL,BC
 LD E,PG_OUT0+1
 CALL E_WRITEPAGES
 JR C,E_WRITENEX_CLOSE
 CALL E_SAVEFILE_SYNC
 JR C,E_WRITENEX_FAIL
E_WRITENEX_DONE:                ; NAME.COM is in place (tests log it here)
 XOR A
 LD (E_COMNEW),A
 LD HL,E_MSG_WROTE
 CALL E_SETMSG
 LD HL,E_NEXNAME
 CALL E_APPENDMSG
 LD HL,E_MSG_NEXSIZE
 CALL E_APPENDMSG
 LD HL,(E_COMLEN)
 CALL E_APPENDDEC
 LD HL,E_MSG_COMBYTES
 JP E_APPENDMSG
E_WRITENEX_CLOSE:
 CALL E_SAVEFILE_FAIL
E_WRITENEX_FAIL:
 XOR A
 LD (E_COMNEW),A
 LD A,(E_XKEPT)                 ; both files kept (host/ehost_saveundo.inc):
 OR A                           ;  where they are
 JR NZ,E_WRITENEX_KEPT
 LD HL,E_MSG_NEXFAIL
 CALL E_SETMSG
 LD HL,E_NEXNAME
 CALL E_APPENDMSG
 LD HL,E_MSG_NEXFAIL2
 JP E_APPENDMSG

E_WRITENEX_KEPT:
 XOR A
 LD (E_XKEPT),A
 LD HL,E_MSG_COMKEPT
 CALL E_SETMSG
 LD HL,E_NAME3
 CALL E_APPENDMSG
 LD HL,E_MSG_XKEPT2
 CALL E_APPENDMSG
 LD HL,E_NAME2
 CALL E_APPENDMSG
 LD HL,E_MSG_XKEPT3
 JP E_APPENDMSG

E_EXT_COM:      DB ".COM",0
E_IDECOM:       DB "SLANGIDE.COM",0
E_MSG_WROTE:    DB "Wrote ",0
E_MSG_NEXSIZE:  DB " (",0
E_MSG_COMBYTES: DB " bytes).",0
E_MSG_NEXFAIL:  DB E_ERR,"Writing ",0
E_MSG_NEXFAIL2: DB " failed. A file of that name is as it was.",0
E_MSG_NEXBAD:   DB E_ERR,"The COM would be the file itself: rename it (EXTEND A).",0
E_MSG_COMIDE:   DB E_ERR,"The COM would be SLANGIDE.COM: rename the file (EXTEND A).",0
E_MSG_COMORG:   DB E_ERR,"A COM starts at 0100H: no ORG for EXTEND W.",0
E_MSG_COMKEPT:  DB E_ERR,"Writing the COM failed. The old COM is in ",0
