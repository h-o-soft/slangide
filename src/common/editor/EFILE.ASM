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
 INCLUDE "host/ehost_textnew.inc"  ; (x1: what was kept of the text dropped)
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
 INCLUDE "host/ehost_savemsg.inc"
 XOR A
 LD (E_DIRTY),A
 LD HL,E_MSG_SAVED
 CALL E_SETMSG
 LD HL,(E_LEN)
 CALL E_APPENDDEC
 LD HL,E_MSG_BYTES
 JP E_APPENDMSG
E_MSG_SAVEQ:    DB "Save as: ",0
E_MSG_NODIR:    DB E_ERR,"No folder for saving: open or choose a file with "
 INCLUDE "host/ehost_cmdkey.inc"
 DB " L.",0
E_MSG_NAMEONLY: DB E_ERR,"A name only. To save in another folder, open it with "
 INCLUDE "host/ehost_cmdkey.inc"
 DB " L first.",0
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
 INCLUDE "host/ehost_saveold.inc"  ; (x1: a COM not to replace)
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
 INCLUDE "host/ehost_saveundo.inc"

 INCLUDE "export/nexout.inc"
