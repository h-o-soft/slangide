; Editor - the prompt line, loading and saving.
;
; Saving follows LSX-Dodgers Next (the safe steps): write the whole text to
; NAME.TMP, sync and close it; the old file becomes NAME.BAK; NAME.TMP
; becomes NAME; NAME.BAK is deleted. Until NAME.TMP is complete the old
; file is not touched, so a failure leaves it as it was.

; HL = prompt, DE = buffer (NUL, may hold a starting text), B = longest.
; Edits on the message row. ENTER: NC; BREAK: CF.
E_PROMPT:
 LD (E_TMP),HL
 LD (E_TMP+2),DE
 LD A,B
 LD (E_TMP+4),A
E_PROMPT_DRAW:
 LD A,E_ROW_MSG
 LD C,E_ATTR
 CALL E_BLANKROW
 EX DE,HL
 LD HL,(E_TMP)
 CALL E_PUTSTR
 LD HL,(E_TMP+2)
 CALL E_PUTSTR
 LD A,' '
 LD C,E_ATTR_INV
 CALL E_PUTC
 CALL E_GETKEY
 CP EK_ENTER
 RET Z                          ; NC (Z)
 CP EK_BREAK
 SCF
 RET Z
 LD HL,(E_TMP+2)
 LD C,0                         ; length
E_PROMPT_LEN:
 LD B,A
 LD A,(HL)
 OR A
 LD A,B
 JR Z,E_PROMPT_KEY
 INC HL
 INC C
 JR E_PROMPT_LEN
E_PROMPT_KEY:                   ; HL = the NUL, C = length
 CP EK_BACK
 JR NZ,E_PROMPT_CHAR
 LD A,C
 OR A
 JR Z,E_PROMPT_DRAW
 DEC HL
 LD (HL),0
 JR E_PROMPT_DRAW
E_PROMPT_CHAR:
 CP ' '
 JR C,E_PROMPT_DRAW
 CP 07FH
 JR NC,E_PROMPT_DRAW
 LD B,A
 LD A,(E_TMP+4)
 CP C
 JR Z,E_PROMPT_DRAW             ; full
 LD (HL),B
 INC HL
 LD (HL),0
 JR E_PROMPT_DRAW

; HL = string -> DE: copy with its NUL.
E_STRCPY:
 LD A,(HL)
 LD (DE),A
 INC HL
 INC DE
 OR A
 JR NZ,E_STRCPY
 RET

; The text the kernel holds -> the buffer (gap at the end, new line style).
E_REBUILD:
 LD DE,0
 LD BC,0
 CALL K_TEXTCOPY
 LD (E_LEN),HL
 LD (E_GS),HL
 LD HL,E_CAP
 LD (E_GE),HL
 JP E_NLSTYLE

; ---------------------------------------------------------------------------
; HL = name in the current folder (E_NAME and E_DIR are set by the
; caller): the file becomes the text. -> NC (the message tells how it went).
E_LOADNAME:
 CALL K_TEXTLOAD
 PUSH AF
 CALL E_REBUILD
 XOR A
 LD (E_DIRTY),A
 LD HL,0
 LD (E_SAVCUR),HL
 CALL E_GOTO
 CALL E_CHANGED_MAP
 POP AF
 LD HL,E_MSG_LOADFAIL
 JR C,E_LOADNAME_MSG
 LD HL,E_MSG_LOADED
 CALL E_SETMSG
 LD HL,(E_LEN)
 CALL E_APPENDDEC
 LD HL,E_MSG_BYTES
 CALL E_APPENDMSG
 OR A
 RET
E_LOADNAME_MSG:
 CALL E_SETMSG
 OR A
 RET
; the map and line table no longer match the text
E_CHANGED_MAP:
 CALL K_IDEBLOCK
 LD DE,IDE_LINESOK
 ADD HL,DE
 LD (HL),0
 RET
E_MSG_NOFILE:   DB E_ERR,"No such file. The text is unchanged.",0
E_MSG_LOADFAIL: DB E_ERR,"Could not load it all (64K at most): the text is empty now.",0
E_MSG_LOADED:   DB "Loaded ",0
E_MSG_BYTES:    DB " bytes.",0

; ---------------------------------------------------------------------------
E_CMD_SAVEAS:
 LD HL,E_NAME
 LD DE,E_INPUT
 CALL E_STRCPY
 LD HL,E_MSG_SAVEQ
 LD DE,E_INPUT
 LD B,E_NAMEMAX
 CALL E_PROMPT
 RET C
 LD A,(E_INPUT)
 OR A
 RET Z
 LD HL,E_INPUT                  ; a name in the file's folder (other
 CALL E_HASPATH                 ; folders through the filer)
 LD HL,E_MSG_NAMEONLY
 JP Z,E_SETMSG
 LD HL,E_INPUT
 LD DE,E_NAME
 CALL E_STRCPY
 JR E_SAVE
E_CMD_SAVE:
 LD A,(E_NAME)
 OR A
 JR Z,E_CMD_SAVEAS
E_SAVE:
 LD A,(E_DIR)                   ; no folder known: not here
 OR A
 LD HL,E_MSG_NODIR
 JP Z,E_SETMSG
 LD HL,E_NAME
 LD (E_DEST),HL
 CALL E_CURSOR
 PUSH HL
 LD HL,(E_LEN)                  ; contiguous text for writing
 CALL E_MOVEGAP
 CALL E_SAVEFILE
 POP HL
 PUSH AF
 CALL E_MOVEGAP                 ; the gap back at the cursor
 POP AF
 LD HL,E_MSG_SAVEFAIL
 JP C,E_SETMSG
 XOR A
 LD (E_DIRTY),A
 LD HL,E_MSG_SAVED
 CALL E_SETMSG
 LD HL,(E_LEN)
 CALL E_APPENDDEC
 LD HL,E_MSG_BYTES
 JP E_APPENDMSG
E_MSG_SAVEQ:    DB "Save as: ",0
E_MSG_NODIR:    DB E_ERR,"No folder for saving: open or choose a file with EXTEND L.",0
E_MSG_NAMEONLY: DB E_ERR,"A name only. To save in another folder, open it with EXTEND L first.",0
E_MSG_SAVEFAIL: DB E_ERR,"Save failed. The file on the card is as it was.",0
E_MSG_SAVED:    DB "Saved ",0

; HL = name -> Z when it is E_NAME, ignoring case.
E_SAMENAME:
 LD DE,E_NAME
E_SAMENAME_NEXT:
 LD A,(DE)
 CALL E_UPPER
 LD C,A
 LD A,(HL)
 CALL E_UPPER
 CP C
 RET NZ
 OR A
 RET Z
 INC HL
 INC DE
 JR E_SAMENAME_NEXT

; (E_DEST)'s stem + the extension at HL -> DE (NAME.SL -> NAME.NEX).
E_SAVENAME:
 PUSH HL
 LD HL,(E_DEST)
E_SAVENAME_COPY:
 LD A,(HL)
 OR A
 JR Z,E_SAVENAME_EXT
 CP '.'
 JR Z,E_SAVENAME_EXT
 LD (DE),A
 INC HL
 INC DE
 JR E_SAVENAME_COPY
E_SAVENAME_EXT:
 POP HL
 JP E_STRCPY
E_EXT_NEX: DB ".NEX",0

; Write the contiguous text by the safe steps to (E_DEST). CF on failure (the
; old file, if any, still under its name). A NEX (EXTEND W) uses the same steps:
; E_OPENTMP, E_WRITEPAGES for each part, E_SAVEFILE_SYNC. The work names
; are the filer's: the new file is a ~SLC0..9.TMP made new,
; the old one is put aside as a free ~SLB0..9.TMP. An existing file is
; never written or deleted, only files made here (E_NAME2, E_NAME3).
E_SAVEFILE:
 CALL E_OPENTMP
 RET C
 LD E,PG_TEXT
 LD HL,(E_LEN)
 CALL E_WRITEPAGES
 JP C,E_SAVEFILE_FAIL
 JP E_SAVEFILE_SYNC
; E_NAME2 = the first of ~SLC0.TMP .. ~SLC9.TMP that can be made new,
; open. CF on failure.
E_OPENTMP:
 LD HL,E_FMSG_WORK
 LD DE,E_NAME2
 CALL E_STRCPY
 LD B,'0'
E_OPENTMP_NEXT:
 LD A,B
 LD (E_NAME2+4),A
 PUSH BC
 LD HL,E_NAME2
 LD B,FA_CREATE_NEW_W
 CALL K_FOPEN
 POP BC
 JR NC,E_OPENTMP_OK
 INC B
 LD A,B
 CP '9'+1
 JR C,E_OPENTMP_NEXT
 SCF                            ; all ten are there
 RET
E_OPENTMP_OK:
 LD (E_TMP+6),A                 ; handle
 RET
; E = first page, HL = bytes (from its start, on through the next pages)
; into NAME.TMP. CF on failure or a short write.
E_WRITEPAGES:
 LD A,H
 OR L
 RET Z
 PUSH HL
 LD BC,02000H
 OR A
 SBC HL,BC
 POP HL
 JR NC,E_WRITEPAGES_FULL
 LD B,H
 LD C,L
E_WRITEPAGES_FULL:
 PUSH HL
 PUSH DE
 PUSH BC
 LD A,(E_TMP+6)
 LD HL,0
 CALL K_FWRITE
 POP HL                         ; asked
 JR C,E_WRITEPAGES_FAIL
 OR A
 SBC HL,BC
 JR NZ,E_WRITEPAGES_FAIL        ; short
 POP DE
 POP HL
 OR A
 SBC HL,BC
 INC E
 JR E_WRITEPAGES
E_WRITEPAGES_FAIL:
 POP DE
 POP HL
 SCF
 RET
E_SAVEFILE_SYNC:
 LD A,(E_TMP+6)
 CALL K_FSYNC
 JR C,E_SAVEFILE_FAIL
 LD A,(E_TMP+6)
 CALL K_FCLOSE
 JR C,E_SAVEFILE_GONE
 ; the old file, if there is one, goes aside as a free ~SLBn.TMP
 XOR A
 LD (E_TMP+7),A                 ; 1 = there is one aside
 LD HL,(E_DEST)
 LD B,FA_READ
 CALL K_FOPEN
 JR C,E_SAVEFILE_NEW
 CALL K_FCLOSE
 LD HL,E_FMSG_BAK
 LD DE,E_NAME3
 CALL E_STRCPY
 LD B,'0'
E_SAVEFILE_ASIDE:
 LD A,B
 LD (E_NAME3+4),A
 PUSH BC
 LD HL,(E_DEST)
 LD DE,E_NAME3
 CALL K_FRENAME                 ; (fails when that name is there)
 POP BC
 JR NC,E_SAVEFILE_SET
 INC B
 LD A,B
 CP '9'+1
 JR C,E_SAVEFILE_ASIDE
 JR E_SAVEFILE_GONE
E_SAVEFILE_SET:
 LD A,1
 LD (E_TMP+7),A
E_SAVEFILE_NEW:
 LD HL,E_NAME2
 LD DE,(E_DEST)
 CALL K_FRENAME
 JR C,E_SAVEFILE_UNDO
 LD A,(E_TMP+7)
 OR A
 RET Z
 LD HL,E_NAME3                  ; done: the old file goes (a failure here
 CALL K_FUNLINK                 ; is harmless: the new file is in place)
 OR A
 RET
E_SAVEFILE_UNDO:                ; the new file could not take the name
 LD A,(E_TMP+7)
 OR A
 JR Z,E_SAVEFILE_GONE
 LD HL,E_NAME3
 LD DE,(E_DEST)
 CALL K_FRENAME
 JR E_SAVEFILE_GONE
E_SAVEFILE_FAIL:
 LD A,(E_TMP+6)
 CALL K_FCLOSE
E_SAVEFILE_GONE:
 LD HL,E_NAME2
 CALL K_FUNLINK
 SCF
 RET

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
 LD DE,0E000H
 LD BC,8
 LDIR
 CALL K_IDEBLOCK
 PUSH HL
 POP IX
 LD A,(IX+IDE_WIDE)             ; +8: 1 = 1792K (CONST __RAM2MB)
 LD (0E008H),A
 LD A,1                         ; banks 0 and 2
 LD (0E000H+18+0),A
 LD (0E000H+18+2),A
 LD C,2                         ; +9: two 16K banks and the data's
 LD B,PG_USER_FIRST/2           ; (and the modules')
E_WRITENEX_FLAGS:
 LD A,B
 CALL E_NEXBANK
 JR Z,E_WRITENEX_FLAG0
 LD HL,0E000H+18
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
 LD (0E009H),A
 LD A,7                         ; +11: a white border
 LD (0E00BH),A
 LD L,(IX+IDE_SP)
 LD H,(IX+IDE_SP+1)
 LD (0E00CH),HL                 ; +12: SP
 LD L,(IX+IDE_PC)
 LD H,(IX+IDE_PC+1)
 LD (0E00EH),HL                 ; +14: PC
 LD HL,0E000H+135               ; core 3.1.10, as the IDE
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
