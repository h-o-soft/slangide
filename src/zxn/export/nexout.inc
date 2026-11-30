; Editor, zxn: writing the stand-alone NEX (EXTEND W).
; Included by common/editor/EFILE.ASM at its end (the same bytes as before).

; ---------------------------------------------------------------------------
; EXTEND W came back compiled for a stand-alone NEX: NAME.NEX next to the
; edited file (docs/nex.md). The V1.2 header is made in PG_DATA; banks 2 and
; 0 are U4..U7 (8000H-FFFFH), then the banks of //#PAGE data and of
; #MODULEs, in bank order (E_NEXBANK); a half with neither is 0. Written by the safe steps (an old NAME.NEX stays until
; the new one is complete).
E_WRITENEX:
 CALL E_DRAW
 LD HL,E_NAME
 LD (E_DEST),HL
 LD DE,E_NEXNAME
 LD HL,E_EXT_NEX
 CALL E_SAVENAME                ; NAME.NEX
 LD HL,E_NEXNAME
 LD (E_DEST),HL
 CALL E_SAMENAME                ; not the edited file itself
 JR Z,E_WRITENEX_BADNAME
 LD HL,E_NEXNAME                ; there already? Overwrite (Y/N)?
 LD B,FA_READ
 CALL K_FOPEN
 JR C,E_WRITENEX_HEAD
 CALL K_FCLOSE
 LD HL,E_MSG_FOVERQ
 CALL E_SETMSG
 LD HL,E_NEXNAME
 CALL E_APPENDMSG
 LD HL,E_MSG_FYN
 CALL E_FASK
 JR Z,E_WRITENEX_HEAD
 XOR A
 LD (E_MSG),A
 RET
E_WRITENEX_BADNAME:
 LD HL,E_MSG_NEXBAD
 JP E_SETMSG
E_WRITENEX_HEAD:
 LD E,PG_DATA
 XOR A
 CALL K_PAGEFILL
 LD E,PG_DATA
 CALL E_MAP7
 LD HL,E_NEXMAGIC
 LD DE,WIN_BASE
 LD BC,8
 LDIR
 CALL K_IDEBLOCK
 PUSH HL
 POP IX
 LD A,(IX+IDE_WIDE)             ; +8: 1 = 1792K (CONST __RAM2MB)
 LD (WIN_BASE+8),A
 LD A,1                         ; banks 0 and 2
 LD (WIN_BASE+18+0),A
 LD (WIN_BASE+18+2),A
 LD C,2                         ; +9: two 16K banks and the data's
 LD B,PG_USER_FIRST/2           ; (and the modules')
E_WRITENEX_FLAGS:
 LD A,B
 CALL E_NEXBANK
 JR Z,E_WRITENEX_FLAG0
 LD HL,WIN_BASE+18
 LD E,B
 LD D,0
 ADD HL,DE
 LD (HL),1
 INC C
E_WRITENEX_FLAG0:
 INC B
 LD A,B
 CP PG_WIDE_LAST/2+1
 JR NZ,E_WRITENEX_FLAGS
 LD A,C
 LD (E_NEXBANKS),A
 LD (WIN_BASE+9),A
 LD A,7                         ; +11: a white border
 LD (WIN_BASE+11),A
 LD L,(IX+IDE_SP)
 LD H,(IX+IDE_SP+1)
 LD (WIN_BASE+12),HL                 ; +12: SP
 LD L,(IX+IDE_PC)
 LD H,(IX+IDE_PC+1)
 LD (WIN_BASE+14),HL                 ; +14: PC
 LD HL,WIN_BASE+135               ; core 3.1.10, as the IDE
 LD (HL),3
 INC HL
 LD (HL),1
 INC HL
 LD (HL),10
 CALL E_OPENTMP
 JR C,E_WRITENEX_FAIL
 LD E,PG_DATA
 LD HL,512
 CALL E_WRITEPAGES
 JR C,E_WRITENEX_CLOSE
 LD E,PG_U4                     ; bank 2 (U4, U5), then bank 0 (U6, U7)
 LD HL,08000H
 CALL E_WRITEPAGES
 JR C,E_WRITENEX_CLOSE
 LD E,PG_DATA                   ; 8K of 0 for a half without data or module
 XOR A
 CALL K_PAGEFILL
 LD B,PG_USER_FIRST/2           ; then the data's banks, 8K at a time
E_WRITENEX_DATA:
 LD A,B
 CALL E_NEXBANK
 JR Z,E_WRITENEX_DATA0
 PUSH BC
 LD A,B
 ADD A,A
 CALL E_WRITEHALF
 POP BC
 JR C,E_WRITENEX_CLOSE
 PUSH BC
 LD A,B
 ADD A,A
 INC A
 CALL E_WRITEHALF
 POP BC
 JR C,E_WRITENEX_CLOSE
E_WRITENEX_DATA0:
 INC B
 LD A,B
 CP PG_WIDE_LAST/2+1
 JR NZ,E_WRITENEX_DATA
 CALL E_SAVEFILE_SYNC
 JR C,E_WRITENEX_FAIL
E_WRITENEX_DONE:                ; NAME.NEX is in place (tests log it here)
 LD HL,E_MSG_WROTE
 CALL E_SETMSG
 LD HL,E_NEXNAME
 CALL E_APPENDMSG
 LD HL,E_MSG_NEXSIZE
 CALL E_APPENDMSG
 LD A,(E_NEXBANKS)
 LD L,A
 LD H,0
 CALL E_APPENDDEC
 LD HL,E_MSG_NEXBANKS
 JP E_APPENDMSG
E_WRITENEX_CLOSE:
 CALL E_SAVEFILE_FAIL
E_WRITENEX_FAIL:
 LD HL,E_MSG_NEXFAIL
 CALL E_SETMSG
 LD HL,E_NEXNAME
 CALL E_APPENDMSG
 LD HL,E_MSG_NEXFAIL2
 JP E_APPENDMSG
; A = 16K bank -> NZ when //#PAGE data or a #MODULE is in one of its pages.
; Keeps BC.
E_NEXBANK:
 ADD A,A
 PUSH AF
 CALL E_PAGEUSED
 POP DE
 RET NZ
 LD A,D
 INC A
; A = page -> NZ: //#PAGE data (E_DATAPAGES, 30..61) or a #MODULE (
; IDE_MODPAGES, 30..189) is in it. Keeps BC.
E_PAGEUSED:
 SUB PG_USER_FIRST
 PUSH BC
 LD C,A
 AND 7
 LD B,A
 LD A,1
 JR Z,E_PAGEUSED_BIT
E_PAGEUSED_SHIFT:
 ADD A,A
 DJNZ E_PAGEUSED_SHIFT
E_PAGEUSED_BIT:
 LD B,A                         ; B = the bit, C = page - 30
 LD A,C
 RRCA
 RRCA
 RRCA
 AND 01FH
 LD E,A
 LD D,0
 CALL K_IDEBLOCK
 ADD HL,DE
 LD DE,IDE_MODPAGES
 ADD HL,DE
 LD A,(HL)
 AND B
 JR NZ,E_PAGEUSED_END
 LD A,C
 CP 32
 JR NC,E_PAGEUSED_NONE
 ADD A,PG_USER_FIRST
 CALL E_DATABIT
 AND (HL)
 JR E_PAGEUSED_END
E_PAGEUSED_NONE:
 XOR A
E_PAGEUSED_END:
 POP BC
 RET
; A = page of a NEX bank: its 8K, or 8K of 0 (PG_DATA) when neither data
; nor a module is in it. CF on failure.
E_WRITEHALF:
 PUSH AF
 CALL E_PAGEUSED
 POP DE
 LD A,D
 JR NZ,E_WRITERAW
 LD E,PG_DATA
 LD HL,02000H
 JP E_WRITEPAGES
; A = a user's page: its 8K into NAME.TMP. CF on failure.
E_WRITERAW:
 LD E,A
 CALL K_SETRAW
 LD E,PG_RAW
 LD HL,02000H
 JP E_WRITEPAGES
E_NEXMAGIC:     DB "NextV1.2"
E_MSG_WROTE:    DB "Wrote ",0
E_MSG_NEXSIZE:  DB " (",0
E_MSG_NEXBANKS: DB " banks of 16K).",0
E_MSG_NEXFAIL:  DB E_ERR,"Writing ",0
E_MSG_NEXFAIL2: DB " failed. A file of that name is as it was.",0
E_MSG_NEXBAD:   DB E_ERR,"The NEX would be the file itself: rename it (EXTEND A).",0
