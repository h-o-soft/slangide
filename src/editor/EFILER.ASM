; Editor - the filer (docs/filer.md). EXTEND L opens it.
;
; The current folder of NextZXOS is the folder of the file being edited
; (E_DIR, "X:/A/B"; E_NAME is the name in it). The filer moves through
; folders with K_CHDIR (the "folder seen", E_FDIR) and, when it is left
; without opening anything, goes back to E_DIR. Paths are kept whole:
; "X:/" for a drive's root, "X:/A/B" below it, 63 characters at most.
;
; The list is in PG_FILER: one record a line, attribute (1), size (4), name
; (NUL), folders first, each sorted by NextZXOS; E_FIDX holds where each
; starts. F_READDIR and F_GETCWD write into the scratch at E_FSCRATCH.
; Copies go through PG_DATA, 4K at a time (verifying: 4K of each file).
;
; Keys: UP / DOWN / page keys choose, ENTER opens (a folder: goes in), EDIT
; goes up (as in the NextZXOS Browser; some cards list no '..'), ':' types a
; path or a name, R renames, D deletes, C copies, M moves, BREAK leaves.

E_FSCRATCH      EQU 01C00H          ; in PG_FILER: F_READDIR / F_GETCWD
E_FAREA_END     EQU 01C00H          ; records below it
E_FCHUNK        EQU 01000H          ; copying: bytes a read
E_PATHMAX       EQU 63

; ---------------------------------------------------------------------------
; EXTEND L.
E_CMD_LOAD:
 LD DE,E_FDIR
 CALL E_GETCWD                  ; where we are: normally E_DIR
 JR NC,E_FILER_IN
 LD HL,E_DIR                    ; (a folder deeper than 63 characters:
 LD A,(HL)                      ; the file's, or else C:/)
 OR A
 JR NZ,E_FILER_FROM
 LD HL,E_FROOT
 CALL K_CHDIR
 LD HL,E_FROOT
E_FILER_FROM:
 LD DE,E_FDIR
 CALL E_STRCPY
E_FILER_IN:
 LD HL,0
 LD (E_FCUR),HL
 LD HL,E_MSG_FHELP
 CALL E_SETMSG
E_FILER_READ:
 CALL E_FREAD
E_FILER_LOOP:
 CALL E_FDRAW
 CALL E_GETKEY
 CP EK_BREAK
 JP Z,E_FILER_LEAVE
 CP EK_UP
 JR Z,E_FILER_UP
 CP EK_DOWN
 JR Z,E_FILER_DOWN
 CP EK_PGUP
 JR Z,E_FILER_PGUP
 CP EK_PGDN
 JR Z,E_FILER_PGDN
 CP EK_ENTER
 JP Z,E_FILER_ENTER
 CP EK_EDIT
 JP Z,E_FILER_PARENT
 CP ':'
 JP Z,E_FILER_GOTO
 CALL E_UPPER
 CP 'R'
 JP Z,E_FILER_RENAME
 CP 'D'
 JP Z,E_FILER_DELETE
 CP 'C'
 JP Z,E_FILER_COPY
 CP 'M'
 JP Z,E_FILER_MOVE
 JR E_FILER_LOOP
E_FILER_UP:
 LD HL,(E_FCUR)
 LD A,H
 OR L
 JR Z,E_FILER_LOOP
 DEC HL
 JR E_FILER_SETCUR
E_FILER_DOWN:
 LD HL,(E_FCUR)
 INC HL
 JR E_FILER_SETCUR
E_FILER_PGUP:
 LD HL,(E_FCUR)
 LD DE,E_ROWS
 OR A
 SBC HL,DE
 JR NC,E_FILER_SETCUR
 LD HL,0
 JR E_FILER_SETCUR
E_FILER_PGDN:
 LD HL,(E_FCUR)
 LD DE,E_ROWS
 ADD HL,DE
E_FILER_SETCUR:                 ; HL = entry (kept below E_FN)
 CALL E_FCLAMP
 JR E_FILER_LOOP
E_FCLAMP:
 LD DE,(E_FN)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR C,E_FCLAMP_OK
 EX DE,HL
 LD A,H
 OR L
 JR Z,E_FCLAMP_OK
 DEC HL
E_FCLAMP_OK:
 LD (E_FCUR),HL
 RET

; BREAK: back to the folder of the file being edited.
E_FILER_LEAVE:
 XOR A
 LD (E_MSG),A
E_FILER_HOME:
 LD HL,E_DIR
 CALL K_CHDIR
 RET NC
 CALL E_FALLBACK
 LD HL,E_MSG_FGONE
 JP E_SETMSG

; The folder of the file being edited cannot be entered: no file name (a
; save asks for one), and the IDE's folder if it can be entered; else no
; folder at all (E_DIR empty: saving is refused until a file is opened).
E_FALLBACK:
 XOR A
 LD (E_NAME),A
 LD HL,E_BOOTDIR
 LD A,(HL)
 OR A
 JR Z,E_FALLBACK_NONE
 CALL K_CHDIR
 JR C,E_FALLBACK_NONE
 LD HL,E_BOOTDIR
 LD DE,E_DIR
 JP E_STRCPY
E_FALLBACK_NONE:
 XOR A
 LD (E_DIR),A
 RET

; ENTER: a folder is entered, a file opened.
E_FILER_ENTER:
 CALL E_FSELECT                 ; -> HL = name, A = attribute; CF: none
 JP C,E_FILER_LOOP
 BIT 4,A
 JR Z,E_FILER_OPEN
E_FILER_INTO:                   ; HL = a folder's name (or "..")
 LD DE,E_FSRC
 CALL E_RESOLVE
 JP C,E_FILER_LONG
 LD HL,E_FSRC
 CALL E_FCD
 JP E_FILER_LOOPMSG
E_FILER_PARENT:                 ; EDIT: up one (a drive's root stays)
 LD HL,E_FDOTDOT
 JR E_FILER_INTO
E_FILER_OPEN:
 CALL E_FOPENFILE
 RET NC                         ; opened: back in the editor
 JP E_FILER_LOOPMSG

; HL = folder (whole path): go there; E_FDIR follows. The list is read
; again; a message if it could not be done (we stay).
E_FCD:
 CALL K_CHDIR
 LD HL,E_MSG_FNOFOLDER
 JR C,E_FCD_FAIL
 LD DE,E_FDIR2
 CALL E_GETCWD
 JR NC,E_FCD_OK
 LD HL,E_FDIR                   ; too long: back where we were
 CALL K_CHDIR
 LD HL,E_MSG_FLONG
E_FCD_FAIL:
 CALL E_SETMSG
 JR E_FCD_READ
E_FCD_OK:
 LD HL,E_FDIR2
 LD DE,E_FDIR
 CALL E_STRCPY
 LD HL,0
 LD (E_FCUR),HL
E_FCD_READ:
 JP E_FREAD

; ':' a path or a name: a folder is entered, a file opened.
E_FILER_GOTO:
 XOR A
 LD (E_INPUT),A
 LD HL,E_MSG_FGOTO
 LD DE,E_INPUT
 LD B,E_PATHMAX
 CALL E_PROMPT
 JP C,E_FILER_LOOPHELP
 LD HL,E_INPUT
 LD DE,E_FSRC
 CALL E_RESOLVE
 JP C,E_FILER_LONG
 LD HL,E_FSRC                   ; a folder?
 CALL K_CHDIR
 JR C,E_FILER_GOTOFILE
 LD HL,E_FDIR                   ; (E_FCD goes there again and checks)
 CALL K_CHDIR
 LD HL,E_FSRC
 CALL E_FCD
 JP E_FILER_LOOPMSG
E_FILER_GOTOFILE:               ; a file: its folder, then the name
 LD HL,E_FSRC
 CALL E_PSPLIT                   ; -> E_FSRC = folder, HL = the name
 PUSH HL
 LD HL,E_FSRC                   ; (the folder seen: no move)
 LD DE,E_FDIR
 CALL E_PATHEQ
 LD HL,E_FSRC
 CALL NZ,K_CHDIR
 POP HL
 JR C,E_FILER_GOTONONE
 LD A,(HL)
 OR A
 JR Z,E_FILER_GOTONONE
 PUSH HL
 LD DE,E_FDIR
 CALL E_GETCWD
 POP HL
 CALL E_FOPENFILE
 RET NC
 CALL E_FREAD
 JP E_FILER_LOOPMSG
E_FILER_GOTONONE:
 LD HL,E_MSG_FNOTHERE
 CALL E_SETMSG
 JP E_FILER_LOOP

; HL = name in E_FDIR (the current folder): open it in the editor. NC:
; done; CF: not (a message is set).
E_FOPENFILE:
 PUSH HL
 CALL E_STRLEN
 POP HL
 CP E_NAMEMAX+1
 LD DE,E_MSG_FTOOLONGED
 JR NC,E_FOPEN_NO
 PUSH HL
 LD B,FA_READ                   ; there?
 CALL K_FOPEN
 JR C,E_FOPEN_NOFILE
 CALL K_FCLOSE
 CALL E_CHECKSAVED
 POP HL
 RET C
 PUSH HL
 LD DE,E_NAME
 CALL E_STRCPY
 LD HL,E_FDIR
 LD DE,E_DIR
 CALL E_STRCPY
 POP HL
 JP E_LOADNAME                  ; (NC)
E_FOPEN_NOFILE:
 POP HL
 LD DE,E_MSG_NOFILE
E_FOPEN_NO:
 EX DE,HL
 CALL E_SETMSG
 SCF
 RET

; ---------------------------------------------------------------------------
; R: rename, in the same folder.
E_FILER_RENAME:
 CALL E_FSELSRC                 ; E_FSRC = the entry; HL = name, A = attribute
 JP C,E_FILER_LOOPMSG
 PUSH AF
 LD DE,E_INPUT
 CALL E_STRCPY
 LD HL,E_MSG_FRENAMEQ
 LD DE,E_INPUT
 LD B,E_PATHMAX
 CALL E_PROMPT
 POP BC                         ; B = attribute
 JP C,E_FILER_LOOPHELP
 LD HL,E_INPUT                  ; a name, not a path
 CALL E_HASPATH
 LD HL,E_MSG_FUSEMOVE
 JP Z,E_FILER_SAY
 PUSH BC
 LD HL,E_INPUT
 LD DE,E_FDST
 CALL E_RESOLVE
 POP BC
 JP C,E_FILER_LONG
 CALL E_FCHECKMOVE              ; protected, the edited file's name
 JP C,E_FILER_LOOPMSG
 LD HL,E_FSRC
 LD DE,E_FDST
 CALL K_FRENAME
 LD HL,E_MSG_FRENFAIL
 JP C,E_FILER_SAY
 LD HL,E_INPUT                  ; the bar follows the new name
 LD DE,E_FSELBUF
 CALL E_STRCPY
 CALL E_FAFTERMOVE
 JP E_FILER_DONE

; D: delete a file.
E_FILER_DELETE:
 CALL E_FSELSRC
 JP C,E_FILER_LOOPMSG
 BIT 4,A
 LD HL,E_MSG_FNODIR
 JP NZ,E_FILER_SAY
 LD HL,E_FSRC
 CALL E_PROTFILE
 JP Z,E_FILER_PROT
 LD HL,E_MSG_FDELQ               ; "Delete NAME (Y/N)?"
 CALL E_SETMSG
 LD HL,(E_FSELNAME)
 CALL E_APPENDMSG
 LD HL,E_MSG_FYN
 CALL E_FASK
 JP NZ,E_FILER_LOOPHELP
 LD HL,E_FSRC
 CALL K_FUNLINK
 LD HL,E_MSG_FDELFAIL
 JP C,E_FILER_SAY
 LD HL,E_FSRC                   ; the file being edited: the text stays
 CALL E_ISEDITED
 LD HL,E_MSG_FDELETED
 JP NZ,E_FILER_SAYREAD
 LD A,1
 LD (E_DIRTY),A
 LD HL,E_MSG_FDELEDIT
 JP E_FILER_SAYREAD

; C / M: copy or move.
E_FILER_COPY:
 XOR A
 JR E_FILER_CM
E_FILER_MOVE:
 LD A,1
E_FILER_CM:
 LD (E_FMOVE),A
 CALL E_FSELSRC
 JP C,E_FILER_LOOPMSG
 LD (E_FATTR),A
 XOR A
 LD (E_INPUT),A
 LD HL,E_MSG_FCOPYQ
 LD A,(E_FMOVE)
 OR A
 JR Z,E_FILER_CMQ
 LD HL,E_MSG_FMOVEQ
E_FILER_CMQ:
 LD DE,E_INPUT
 LD B,E_PATHMAX
 CALL E_PROMPT
 JP C,E_FILER_LOOPHELP
 LD A,(E_INPUT)
 OR A
 JP Z,E_FILER_LOOPHELP
 LD HL,E_INPUT
 LD DE,E_FDST
 CALL E_RESOLVE
 JP C,E_FILER_LONG
 LD HL,E_FDST                   ; a folder: the same name in it
 CALL E_ISFOLDER
 JR NZ,E_FILER_CMNAME
 LD HL,(E_FSELNAME)
 LD DE,E_FDST
 CALL E_JOIN
 JP C,E_FILER_LONG
E_FILER_CMNAME:
 LD HL,E_FSRC                   ; the same file
 LD DE,E_FDST
 CALL E_PATHEQ
 LD HL,E_MSG_FSAME
 JP Z,E_FILER_SAY
 LD A,(E_FATTR)
 BIT 4,A
 JR Z,E_FILER_CMFILE
 ; a folder: moved on its drive only
 LD A,(E_FMOVE)
 OR A
 LD HL,E_MSG_FNODIR
 JP Z,E_FILER_SAY
 LD A,(E_FATTR)
 LD B,A
 CALL E_FCHECKMOVE
 JP C,E_FILER_LOOPMSG
 CALL E_SAMEDRIVE
 LD HL,E_MSG_FDIRDRIVE
 JP NZ,E_FILER_SAY
 LD HL,E_FSRC
 LD DE,E_FDST
 CALL K_FRENAME
 LD HL,E_MSG_FMOVEFAIL
 JP C,E_FILER_SAY
 JP E_FILER_DONE
E_FILER_CMFILE:
 LD A,(E_FMOVE)
 OR A
 JR Z,E_FILER_CMCHECK
 LD A,(E_FATTR)
 LD B,A
 CALL E_FCHECKMOVE              ; (the source and the edited file's name)
 JP C,E_FILER_LOOPMSG
E_FILER_CMCHECK:
 LD HL,E_FDST
 CALL E_PROTFILE
 JP Z,E_FILER_PROT
 XOR A                          ; there already? Overwrite (Y/N)?
 LD (E_FEXISTS),A
 LD HL,E_FDST
 LD B,FA_READ
 CALL K_FOPEN
 JR C,E_FILER_CMGO
 CALL K_FCLOSE
 LD HL,E_MSG_FOVERQ
 CALL E_SETMSG
 LD HL,E_FDST
 CALL E_APPENDMSG
 LD HL,E_MSG_FYN
 CALL E_FASK
 JP NZ,E_FILER_LOOPHELP
 LD A,1
 LD (E_FEXISTS),A
E_FILER_CMGO:
 LD A,(E_FMOVE)
 OR A
 JR Z,E_FILER_DOCOPY
 CALL E_SAMEDRIVE
 JR NZ,E_FILER_CROSS
 LD HL,E_FSRC                   ; the same drive: a rename
 CALL E_FINSTALL
 JP C,E_FILER_FAILED
 CALL E_FAFTERMOVE
 JP E_FILER_DONE
E_FILER_CROSS:                  ; another drive: copy, verify, delete
 LD A,1
 CALL E_FCOPY
 JP C,E_FILER_FAILED
 LD HL,E_FSRC
 CALL K_FUNLINK
 LD HL,E_MSG_FSRCSTAYS
 JP C,E_FILER_SAYREAD
 CALL E_FAFTERMOVE
 JP E_FILER_DONE
E_FILER_DOCOPY:
 XOR A
 CALL E_FCOPY
 JP C,E_FILER_FAILED
E_FILER_DONE:
 LD HL,E_MSG_FDONE
E_FILER_SAYREAD:
 CALL E_SETMSG
E_FILER_FAILED:                 ; the message is set
 CALL E_FREAD
 CALL E_FRESELECT
 JP E_FILER_LOOP

; The bar back on the name chosen (E_FSELBUF), if it is still there.
E_FRESELECT:
 LD HL,0
E_FRESELECT_NEXT:
 LD DE,(E_FN)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET NC
 PUSH HL
 CALL E_FRECORD
 LD DE,5
 ADD HL,DE
 LD DE,E_FSELBUF
 CALL E_PATHEQ
 POP HL
 JR Z,E_FRESELECT_SET
 INC HL
 JR E_FRESELECT_NEXT
E_FRESELECT_SET:
 LD (E_FCUR),HL
 RET
E_FILER_PROT:
 LD HL,E_MSG_FPROT
E_FILER_SAY:
 CALL E_SETMSG
 JP E_FILER_LOOP
E_FILER_LONG:
 LD HL,E_MSG_FLONG
 JR E_FILER_SAY
E_FILER_LOOPHELP:
 LD HL,E_MSG_FHELP
 CALL E_SETMSG
E_FILER_LOOPMSG:
 JP E_FILER_LOOP

; HL = message (with a Y/N question) appended: draw it, wait -> Z for Y.
E_FASK:
 CALL E_APPENDMSG
 CALL E_DRAWMSG
 CALL E_GETKEY
 CALL E_UPPER
 CP 'Y'
 RET

; The current entry -> E_FSRC = its whole path, HL = its name (also
; E_FSELNAME), A = attribute. CF (message set) for none or '..'.
E_FSELSRC:
 CALL E_FSELECT
 RET C
 LD (E_FSELNAME),HL
 PUSH AF
 LD A,(HL)                      ; '..' is not a file
 CP '.'
 JR NZ,E_FSELSRC_NAME
 INC HL
 LD A,(HL)
 DEC HL
 CP '.'
 JR NZ,E_FSELSRC_NAME
 POP AF
 LD HL,E_MSG_FNOTHAT
 CALL E_SETMSG
 SCF
 RET
E_FSELSRC_NAME:
 LD DE,E_FSRC
 CALL E_RESOLVE
 POP BC
 LD A,B
 LD HL,(E_FSELNAME)
 RET NC
 LD HL,E_MSG_FLONG
 CALL E_SETMSG
 SCF
 RET

; Moving or renaming E_FSRC (B = its attribute) to E_FDST: CF (message set)
; when it may not. A folder: not C:/SLANGIDE, nor the IDE's folder or the
; edited file's, nor one above them. A file: not one the IDE uses; the
; edited file keeps a name it can save to (E_NAMEMAX) in its own folder.
E_FCHECKMOVE:
 BIT 4,B
 JR Z,E_FCHECK_FILE
 LD HL,E_FSRC
 CALL E_PROTDIR
 JR E_FCHECK_PROT
E_FCHECK_FILE:
 LD HL,E_FSRC
 CALL E_PROTFILE
 JR Z,E_FCHECK_PROTMSG
 LD HL,E_FDST
 CALL E_PROTFILE
E_FCHECK_PROT:
 JR Z,E_FCHECK_PROTMSG
 LD HL,E_FSRC
 CALL E_ISEDITED
 JR NZ,E_FCHECK_OK
 CALL E_DSTINEDIR               ; staying in E_DIR: the name must fit
 JR NZ,E_FCHECK_OK
 CALL E_STRLEN
 CP E_NAMEMAX+1
 JR NC,E_FCHECK_LONG
E_FCHECK_OK:
 OR A
 RET
E_FCHECK_LONG:
 LD HL,E_MSG_FTOOLONGED
 CALL E_SETMSG
 SCF
 RET
E_FCHECK_PROTMSG:
 LD HL,E_MSG_FPROT
 CALL E_SETMSG
 SCF
 RET

; E_FSRC was moved / renamed to E_FDST: the edited file follows (in its
; folder: the new name; elsewhere: no name).
E_FAFTERMOVE:
 LD HL,E_FSRC
 CALL E_ISEDITED
 RET NZ
 CALL E_DSTINEDIR               ; -> HL = the name in E_DIR, Z
 JR NZ,E_FAFTER_AWAY
 LD DE,E_NAME
 JP E_STRCPY
E_FAFTER_AWAY:
 XOR A
 LD (E_NAME),A
 POP HL                         ; (not E_FILER_DONE's message)
 LD HL,E_MSG_FSAVEAGAIN
 JP E_FILER_SAYREAD

; Z when E_FDST is in E_DIR -> HL = its name there.
E_DSTINEDIR:
 LD HL,E_FDST
 LD DE,E_FDIR2
 CALL E_STRCPY
 LD HL,E_FDIR2
 CALL E_PSPLIT                   ; E_FDIR2 = its folder, HL = the name
 PUSH HL
 LD HL,E_FDIR2
 LD DE,E_DIR
 CALL E_PATHEQ
 POP HL
 LD A,0
 RET Z
 INC A
 RET

; HL = whole path -> Z when it is the file being edited (E_DIR + E_NAME).
E_ISEDITED:
 LD A,(E_NAME)
 OR A
 JR Z,E_ISEDITED_NO
 PUSH HL
 LD HL,E_DIR
 LD DE,E_FDIR2
 CALL E_STRCPY
 LD HL,E_NAME
 LD DE,E_FDIR2
 CALL E_JOIN
 POP HL
 JR C,E_ISEDITED_NO
 LD DE,E_FDIR2
 JP E_PATHEQ
E_ISEDITED_NO:
 OR 1
 RET

; HL = whole path: Z when the IDE uses that file (SLANGIDE.NEX anywhere, the
; autosaves and session records in C:/SLANGIDE).
E_PROTFILE:
 PUSH HL
 LD DE,E_FPROT_NEX
 CALL E_NAMEIS
 POP HL
 RET Z
 LD DE,E_FPROT_AUTO0
 LD B,4
E_PROTFILE_NEXT:
 PUSH BC
 PUSH HL
 PUSH DE
 CALL E_PATHEQ
 POP DE
 POP HL
 POP BC
 RET Z
 EX DE,HL                       ; the next one
 PUSH BC
 CALL E_STRLEN
 POP BC
 INC A
 ADD A,L
 LD L,A
 JR NC,E_PROTFILE_NC
 INC H
E_PROTFILE_NC:
 EX DE,HL
 DJNZ E_PROTFILE_NEXT
 OR 1
 RET
E_FPROT_NEX:   DB "SLANGIDE.NEX",0
E_FPROT_AUTO0: DB "C:/SLANGIDE/AUTO0.SL",0,"C:/SLANGIDE/AUTO1.SL",0
               DB "C:/SLANGIDE/SESS0.DAT",0,"C:/SLANGIDE/SESS1.DAT",0
E_FPROT_DIR:   DB "C:/SLANGIDE",0

; HL = whole path of a folder: Z when it may not be renamed or moved.
E_PROTDIR:
 PUSH HL
 LD DE,E_FPROT_DIR
 CALL E_PATHEQ
 POP HL
 RET Z
 PUSH HL
 LD DE,E_BOOTDIR
 CALL E_PATHUNDER
 POP HL
 RET Z
 LD DE,E_DIR
 JP E_PATHUNDER

; HL = whole path, DE = name: Z when the path's last part is that name.
E_NAMEIS:
 PUSH DE
 CALL E_LASTPART
 POP DE
 JP E_PATHEQ

; HL = whole path -> HL = its last part (after the last '/').
E_LASTPART:
 LD D,H
 LD E,L
E_LASTPART_NEXT:
 LD A,(HL)
 INC HL
 OR A
 JR Z,E_LASTPART_END
 CP '/'
 JR NZ,E_LASTPART_NEXT
 LD D,H
 LD E,L
 JR E_LASTPART_NEXT
E_LASTPART_END:
 EX DE,HL
 RET

; HL = whole path of a file: cut it to its folder (HL keeps the buffer);
; -> HL = the name (in a copy at E_FNAMEBUF).
E_PSPLIT:
 PUSH HL
 CALL E_LASTPART
 PUSH HL
 LD DE,E_FNAMEBUF
 CALL E_STRCPY
 POP HL
 POP DE                         ; DE = the buffer
 ; the folder: up to the '/' before the name ("X:/" keeps it)
 DEC HL
 LD (HL),0
 PUSH DE
 EX DE,HL
 CALL E_STRLEN
 POP HL
 CP 3
 JR NC,E_PSPLIT_DONE
 LD A,'/'                       ; "X:" -> "X:/"
 LD (DE),A
 INC DE
 XOR A
 LD (DE),A
E_PSPLIT_DONE:
 LD HL,E_FNAMEBUF
 RET

; Z when E_FSRC and E_FDST are on the same drive.
E_SAMEDRIVE:
 LD A,(E_FSRC)
 LD B,A
 LD A,(E_FDST)
 XOR B
 AND 0DFH
 RET

; HL = whole path: Z when it is a folder.
E_ISFOLDER:
 LD BC,09000H+080H+010H         ; long names, files out, hidden out
 CALL K_OPENDIR
 JR C,E_ISFOLDER_NO
 CALL K_FCLOSE
 XOR A
 RET
E_ISFOLDER_NO:
 OR 1
 RET

; ---------------------------------------------------------------------------
; Copying E_FSRC to E_FDST (E_FEXISTS: it is there). A = 1: verify the copy
; against the source before it is put in place (moving to another drive).
; The copy is made in a new work file in E_FDST's folder (~SLC0.TMP ..
; ~SLC9.TMP, opened as "new": an existing one is never touched), then put
; in place by E_FINSTALL. CF (message set) on failure: the source and the
; old destination stay, the work file is deleted (or kept, and named, when
; even putting the old destination back failed).
E_FCOPY:
 LD (E_FVERIFY),A
 LD A,0FFH
 LD (E_FH1),A
 LD (E_FH2),A
 LD HL,E_FWORK                  ; the work file
 LD DE,E_FMSG_WORK
 CALL E_WORKNAME
 LD HL,E_MSG_FLONG
 JP C,E_FINSTALL_MSG
 LD B,'0'
E_FCOPY_NAME:
 PUSH BC
 LD HL,(E_FDIGIT)
 LD (HL),B
 LD HL,E_FWORK
 LD B,FA_CREATE_NEW_W
 CALL K_FOPEN
 POP BC
 JR NC,E_FCOPY_OPEN
 INC B
 LD A,B
 CP '9'+1
 JR C,E_FCOPY_NAME
 LD HL,E_MSG_FNOWORK
 CALL E_SETMSG
 SCF
 RET
E_FCOPY_OPEN:
 LD (E_FH2),A
 LD HL,E_FSRC
 LD B,FA_READ
 CALL K_FOPEN
 JR C,E_FCOPY_READFAIL
 LD (E_FH1),A
E_FCOPY_CHUNK:
 LD A,(E_FH1)
 LD E,PG_DATA
 LD HL,0
 LD BC,E_FCHUNK
 CALL K_FREAD
 JR C,E_FCOPY_READFAIL
 LD A,B
 OR C
 JR Z,E_FCOPY_ALL
 PUSH BC
 LD A,(E_FH2)
 LD E,PG_DATA
 LD HL,0
 CALL K_FWRITE
 POP DE
 JR C,E_FCOPY_WRITEFAIL
 LD H,B
 LD L,C
 OR A
 SBC HL,DE
 JR NZ,E_FCOPY_WRITEFAIL        ; fewer: the card is full
 JR E_FCOPY_CHUNK
E_FCOPY_ALL:
 LD A,(E_FH2)
 CALL K_FSYNC
 JR C,E_FCOPY_WRITEFAIL
 CALL E_FCLOSEBOTH
 JR C,E_FCOPY_WRITEFAIL
 LD A,(E_FVERIFY)
 OR A
 JR Z,E_FCOPY_PUT
 CALL E_FVERIFYCOPY
 JR C,E_FCOPY_CLEAN
E_FCOPY_PUT:
 LD HL,E_FWORK
 CALL E_FINSTALL
 RET NC
 LD A,(E_FKEEP)                 ; kept on purpose (named in the message)
 OR A
 SCF
 RET NZ
 JR E_FCOPY_DROP
E_FCOPY_READFAIL:
 LD HL,E_MSG_FREADFAIL
 JR E_FCOPY_FAIL
E_FCOPY_WRITEFAIL:
 LD HL,E_MSG_FWRITEFAIL
E_FCOPY_FAIL:
 CALL E_SETMSG
E_FCOPY_CLEAN:
 CALL E_FCLOSEBOTH
E_FCOPY_DROP:
 LD HL,E_FWORK
 CALL K_FUNLINK
 SCF
 RET

; Close E_FH1 / E_FH2 if open. CF if a close failed.
E_FCLOSEBOTH:
 LD HL,E_FH1
 CALL E_FCLOSEONE
 PUSH AF
 LD HL,E_FH2
 CALL E_FCLOSEONE
 POP BC
 RET C
 PUSH BC
 POP AF
 RET
E_FCLOSEONE:
 LD A,(HL)
 CP 0FFH
 RET Z                          ; (NC)
 LD (HL),0FFH
 JP K_FCLOSE

; The work file against the source, 4K of each at a time (PG_DATA's two
; halves). CF (message set) when they differ.
E_FVERIFYCOPY:
 LD HL,E_FSRC
 LD B,FA_READ
 CALL K_FOPEN
 JR C,E_FVERIFY_FAIL
 LD (E_FH1),A
 LD HL,E_FWORK
 LD B,FA_READ
 CALL K_FOPEN
 JR C,E_FVERIFY_FAIL
 LD (E_FH2),A
E_FVERIFY_CHUNK:
 LD A,(E_FH1)
 LD E,PG_DATA
 LD HL,0
 LD BC,E_FCHUNK
 CALL K_FREAD
 JR C,E_FVERIFY_FAIL
 PUSH BC
 LD A,(E_FH2)
 LD E,PG_DATA
 LD HL,E_FCHUNK
 LD BC,E_FCHUNK
 CALL K_FREAD
 POP DE
 JR C,E_FVERIFY_FAIL
 LD H,B
 LD L,C
 OR A
 SBC HL,DE
 JR NZ,E_FVERIFY_FAIL           ; not the same length
 LD A,D
 OR E
 JR Z,E_FVERIFY_OK
 PUSH DE
 LD E,PG_DATA
 CALL E_MAP7
 POP BC
 LD HL,0E000H
 LD DE,0E000H+E_FCHUNK
E_FVERIFY_CMP:
 LD A,(DE)
 CP (HL)
 JR NZ,E_FVERIFY_FAIL
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,E_FVERIFY_CMP
 JR E_FVERIFY_CHUNK
E_FVERIFY_OK:
 JP E_FCLOSEBOTH
E_FVERIFY_FAIL:
 LD HL,E_MSG_FVERIFY
 CALL E_SETMSG
 CALL E_FCLOSEBOTH
 SCF
 RET

; HL = whole path of the new file (the work file, or the source of a move
; on the same drive): it becomes E_FDST. If E_FDST is there (E_FEXISTS), it
; is first renamed to a free ~SLB0.TMP .. ~SLB9.TMP in its folder, deleted
; after the new file is in place, or renamed back if that fails. CF
; (message set) on failure; E_FKEEP = 1 when both files were kept.
E_FINSTALL:
 LD (E_FNEW),HL
 XOR A
 LD (E_FKEEP),A
 LD A,(E_FEXISTS)
 OR A
 JR NZ,E_FINSTALL_ASIDE
 LD HL,(E_FNEW)
 LD DE,E_FDST
 CALL K_FRENAME
 RET NC
 LD HL,E_MSG_FPUTFAIL
 JR E_FINSTALL_MSG
E_FINSTALL_ASIDE:
 LD HL,E_FBAK
 LD DE,E_FMSG_BAK
 CALL E_WORKNAME
 LD HL,E_MSG_FLONG
 JR C,E_FINSTALL_MSG
 LD B,'0'
E_FINSTALL_BAK:
 PUSH BC
 LD HL,(E_FDIGIT)
 LD (HL),B
 LD HL,E_FDST
 LD DE,E_FBAK
 CALL K_FRENAME
 POP BC
 JR NC,E_FINSTALL_SET
 INC B
 LD A,B
 CP '9'+1
 JR C,E_FINSTALL_BAK
 LD HL,E_MSG_FNOASIDE
 JR E_FINSTALL_MSG
E_FINSTALL_SET:
 LD HL,(E_FNEW)
 LD DE,E_FDST
 CALL K_FRENAME
 JR C,E_FINSTALL_BACK
 LD HL,E_FBAK
 CALL K_FUNLINK
 OR A
 RET
E_FINSTALL_BACK:
 LD HL,E_FBAK
 LD DE,E_FDST
 CALL K_FRENAME
 LD HL,E_MSG_FPUTFAIL
 JR NC,E_FINSTALL_MSG
 LD A,1                         ; neither: keep both and name them
 LD (E_FKEEP),A
 LD HL,E_MSG_FKEPT
 CALL E_SETMSG
 LD HL,E_FBAK
 CALL E_APPENDMSG
 LD HL,E_MSG_FSPACE
 CALL E_APPENDMSG
 LD HL,(E_FNEW)
 CALL E_APPENDMSG
 SCF
 RET
E_FINSTALL_MSG:
 CALL E_SETMSG
 SCF
 RET

; HL = buffer, DE = a name with a digit at its 5th character ("~SLC0.TMP"):
; the buffer = E_FDST's folder + that name; E_FDIGIT = where the digit is.
E_WORKNAME:
 PUSH DE
 PUSH HL
 EX DE,HL
 LD HL,E_FDST
 CALL E_STRCPY
 POP HL
 PUSH HL
 CALL E_PSPLIT
 POP DE                         ; DE = the buffer (now the folder)
 POP HL                         ; HL = the name
 PUSH DE
 CALL E_JOIN
 POP HL
 RET C                          ; too long
 CALL E_STRLEN                  ; the digit: 5 before the end
 LD E,A
 LD D,0
 ADD HL,DE
 LD DE,-5
 ADD HL,DE
 LD (E_FDIGIT),HL
 OR A
 RET
E_FMSG_WORK: DB "~SLC0.TMP",0
E_FMSG_BAK:  DB "~SLB0.TMP",0

; ---------------------------------------------------------------------------
; Paths.

; DE = 64-byte buffer -> the current folder there as "X:/" or "X:/A/B". CF
; when it is longer than E_PATHMAX (the buffer is then empty).
E_GETCWD:
 PUSH DE
 CALL E_GETCWD1
 POP DE
 RET NC
 XOR A
 LD (DE),A
 SCF
 RET
E_GETCWD1:
 PUSH DE
 LD E,PG_FILER
 LD HL,E_FSCRATCH
 CALL K_GETCWD                  ; -> A = the drive
 POP DE
 RET C
 LD (DE),A
 INC DE
 LD A,':'
 LD (DE),A
 INC DE
 PUSH DE
 LD E,PG_FILER
 CALL E_MAP7
 POP DE
 LD HL,0E000H+E_FSCRATCH
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'                         ; (if it comes with its drive)
 JR NZ,E_GETCWD_COPY
 INC HL
 INC HL
E_GETCWD_COPY:
 LD A,(HL)
 CP '/'
 JR Z,E_GETCWD_ROOTED
 LD A,'/'
 LD (DE),A
 INC DE
E_GETCWD_ROOTED:
 LD B,E_PATHMAX-2+1
E_GETCWD_NEXT:
 LD A,(HL)
 LD (DE),A
 OR A
 JR Z,E_GETCWD_TRIM
 INC HL
 INC DE
 DJNZ E_GETCWD_NEXT
 SCF                            ; too long
 RET
E_GETCWD_TRIM:                  ; no '/' at the end, but "X:/"
 DEC DE
 LD A,(DE)
 CP '/'
 JR NZ,E_GETCWD_OK
 DEC DE
 LD A,(DE)
 INC DE
 CP ':'
 JR Z,E_GETCWD_OK
 XOR A
 LD (DE),A
 JR E_GETCWD_TRIM
E_GETCWD_OK:
 OR A
 RET

; HL = a path or name as typed, DE = 64-byte buffer -> its whole path there
; (from E_FDIR: "X:..." is a whole path, "/..." on E_FDIR's drive). '.' and
; '..' parts are taken out. CF when the result is longer than E_PATHMAX.
E_RESOLVE:
 PUSH HL
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'
 JR NZ,E_RESOLVE_REL
 LD A,(HL)                      ; "X:..."
 CALL E_UPPER
 LD (DE),A
 INC DE
 LD A,':'
 LD (DE),A
 INC DE
 LD A,'/'
 LD (DE),A
 INC DE
 XOR A
 LD (DE),A
 DEC DE
 DEC DE
 DEC DE
 POP HL
 INC HL
 INC HL
 JR E_RESOLVE_PARTS
E_RESOLVE_REL:
 PUSH DE
 LD HL,E_FDIR
 CALL E_STRCPY
 POP DE
 POP HL
 LD A,(HL)
 CP '/'
 JR NZ,E_RESOLVE_PARTS
 PUSH HL                        ; "/...": the drive's root
 LD H,D
 LD L,E
 INC HL
 INC HL
 INC HL
 LD (HL),0
 POP HL
E_RESOLVE_PARTS:                ; DE = the buffer, HL = the rest
 LD A,(HL)
 OR A
 JR Z,E_RESOLVE_DONE
 CP '/'
 JR Z,E_RESOLVE_SEP
 CP 05CH                        ; '\'
 JR NZ,E_RESOLVE_PART
E_RESOLVE_SEP:
 INC HL
 JR E_RESOLVE_PARTS
E_RESOLVE_PART:                 ; one part: up to '/' or the end
 PUSH DE
 LD DE,E_FPART
 LD B,E_PATHMAX
E_RESOLVE_COPY:
 LD A,(HL)
 OR A
 JR Z,E_RESOLVE_GOT
 CP '/'
 JR Z,E_RESOLVE_GOT
 CP 05CH
 JR Z,E_RESOLVE_GOT
 LD (DE),A
 INC HL
 INC DE
 DJNZ E_RESOLVE_COPY
 POP DE
 SCF
 RET
E_RESOLVE_GOT:
 XOR A
 LD (DE),A
 POP DE
 PUSH HL
 LD HL,E_FPART
 LD A,(HL)
 CP '.'
 JR NZ,E_RESOLVE_ADD
 INC HL
 LD A,(HL)
 OR A
 JR Z,E_RESOLVE_NEXT            ; "."
 CP '.'
 JR NZ,E_RESOLVE_ADD0
 INC HL
 LD A,(HL)
 OR A
 JR NZ,E_RESOLVE_ADD0
 CALL E_UPONE                   ; ".."
 JR E_RESOLVE_NEXT
E_RESOLVE_ADD0:
 LD HL,E_FPART
E_RESOLVE_ADD:
 PUSH DE
 CALL E_JOIN
 POP DE
 JR C,E_RESOLVE_LONG
E_RESOLVE_NEXT:
 POP HL
 JR E_RESOLVE_PARTS
E_RESOLVE_LONG:
 POP HL
 SCF
 RET
E_RESOLVE_DONE:
 OR A
 RET

; DE = whole path: its last part off ("X:/A/B" -> "X:/A", "X:/A" -> "X:/").
E_UPONE:
 PUSH DE
 EX DE,HL
 CALL E_LASTPART                ; HL = after the last '/'
 POP DE
 DEC HL                         ; the '/'
 PUSH HL
 OR A
 SBC HL,DE
 LD A,L
 POP HL
 CP 3
 JR NC,E_UPONE_CUT
 INC HL                         ; "X:/": keep the '/'
E_UPONE_CUT:
 LD (HL),0
 RET

; HL = a name, DE = whole path of a folder: DE = DE + '/' + name. CF when
; longer than E_PATHMAX (DE unchanged then).
E_JOIN:
 PUSH HL
 PUSH DE
 EX DE,HL
 CALL E_STRLEN
 LD C,A                         ; C = folder length
 POP DE
 POP HL
 PUSH HL
 PUSH DE
 CALL E_STRLEN
 ADD A,C
 INC A                          ; and the '/'
 POP DE
 POP HL
 CP E_PATHMAX+1
 CCF
 RET C
 PUSH HL
 LD L,C
 LD H,0
 ADD HL,DE                      ; the folder's end
 DEC HL
 LD A,(HL)
 INC HL
 CP '/'
 JR Z,E_JOIN_COPY
 LD (HL),'/'
 INC HL
E_JOIN_COPY:
 EX DE,HL
 POP HL
 CALL E_STRCPY
 OR A
 RET

; HL = string -> A = its length (up to 255). Keeps HL, DE.
E_STRLEN:
 PUSH HL
 LD B,0
E_STRLEN_NEXT:
 LD A,(HL)
 OR A
 JR Z,E_STRLEN_END
 INC HL
 INC B
 JR NZ,E_STRLEN_NEXT
 DEC B
E_STRLEN_END:
 LD A,B
 POP HL
 RET

; HL, DE = paths: Z when the same, ignoring case.
E_PATHEQ:
 LD A,(DE)
 CALL E_UPPER
 LD B,A
 LD A,(HL)
 CALL E_UPPER
 CP B
 RET NZ
 OR A
 RET Z
 INC HL
 INC DE
 JR E_PATHEQ

; HL = folder, DE = path: Z when DE is HL or below it (ignoring case).
E_PATHUNDER:
 LD A,(HL)
 OR A
 JR Z,E_PATHUNDER_END
 LD A,(DE)
 CALL E_UPPER
 LD B,A
 LD A,(HL)
 CALL E_UPPER
 CP B
 RET NZ
 INC HL
 INC DE
 JR E_PATHUNDER
E_PATHUNDER_END:                ; all of HL matched: DE ends or goes on
 LD A,(DE)
 OR A
 RET Z
 CP '/'
 RET Z
 DEC HL                         ; ("X:/" itself ends with '/')
 LD A,(HL)
 CP '/'
 RET

; HL = string: Z when it has '/', '\' or ':'.
E_HASPATH:
 LD A,(HL)
 OR A
 JR Z,E_HASPATH_NO
 INC HL
 CP '/'
 RET Z
 CP 05CH
 RET Z
 CP ':'
 RET Z
 JR E_HASPATH
E_HASPATH_NO:
 OR 1
 RET

; ---------------------------------------------------------------------------
; The list.

; The current folder -> PG_FILER, E_FIDX, E_FN: '..', its folders, then
; its files, each by name (ignoring case); no '.', nothing hidden. The
; folder is read once in long-name mode and sorted here: NextZXOS's own
; sort / filter mode (F_OPENDIR B bit 7) gave no entries on CSpect.
E_FREAD:
 LD HL,0
 LD (E_FN),HL
 LD (E_FPTR),HL
 XOR A
 LD (E_FFULL),A
 CALL E_FREADPASS
 CALL E_FSORT
 LD HL,(E_FCUR)
 JP E_FCLAMP
; One F_OPENDIR, every entry into the list.
E_FREADPASS:
 LD HL,E_FDIR                   ; (its whole path: NextZXOS does not take ".")
 LD B,010H                      ; long names
 CALL K_OPENDIR
 JR C,E_FREADPASS_ERR
 LD (E_FH1),A
E_FREADPASS_NEXT:
 LD A,(E_FH1)
 LD E,PG_FILER
 LD HL,E_FSCRATCH
 CALL K_READDIR
 JR C,E_FREADPASS_RERR
 OR A
 JR Z,E_FREADPASS_END
 CALL E_FADD
 JR E_FREADPASS_NEXT
E_FREADPASS_RERR:
 CALL E_FREADPASS_ERR
E_FREADPASS_END:
 LD A,(E_FH1)
 JP K_FCLOSE
E_FREADPASS_ERR:                ; A = NextZXOS's error: on the message row
 PUSH AF
 LD HL,E_MSG_FREADDIR
 CALL E_SETMSG
 POP AF
 LD L,A
 LD H,0
 CALL E_APPENDDEC
 LD HL,E_MSG_FCLOSEPAR
 JP E_APPENDMSG

; The entry at E_FSCRATCH -> a record at E_FPTR (not ".", not hidden or
; system).
E_FADD:
 LD E,PG_FILER
 CALL E_MAP7
 LD A,(0E000H+E_FSCRATCH)       ; attribute: 02H hidden, 04H system
 AND 006H
 RET NZ
 LD HL,0E000H+E_FSCRATCH+1      ; the name
 LD A,(HL)
 CP '.'
 JR NZ,E_FADD_GO
 INC HL
 LD A,(HL)
 DEC HL
 OR A
 RET Z                          ; "."
E_FADD_GO:
 CALL E_STRLEN
 LD C,A
 LD A,(E_FFULL)
 OR A
 RET NZ
 LD HL,(E_FN)                   ; room for one more?
 LD DE,E_FMAX
 OR A
 SBC HL,DE
 JR NC,E_FADD_FULL
 LD HL,(E_FPTR)
 LD DE,6
 ADD HL,DE
 LD E,C
 ADD HL,DE                      ; after this record
 LD DE,E_FAREA_END
 OR A
 SBC HL,DE
 JR NC,E_FADD_FULL
 LD HL,(E_FN)                   ; its offset
 ADD HL,HL
 LD DE,E_FIDX
 ADD HL,DE
 LD DE,(E_FPTR)
 LD (HL),E
 INC HL
 LD (HL),D
 LD HL,0E000H                   ; the record: attribute, size, name
 ADD HL,DE
 EX DE,HL                       ; DE = the record
 LD HL,0E000H+E_FSCRATCH
 LD A,(HL)
 LD (DE),A
 INC DE
 PUSH HL
 LD B,0                         ; the size: after the name and 4 bytes
 INC HL
 ADD HL,BC
 INC HL
 INC HL
 INC HL
 INC HL
 INC HL
 LD BC,4
 LDIR
 POP HL
 INC HL
 CALL E_STRCPY
 LD HL,0E000H
 EX DE,HL
 OR A
 SBC HL,DE
 LD (E_FPTR),HL
 LD HL,(E_FN)
 INC HL
 LD (E_FN),HL
 RET
E_FADD_FULL:
 LD A,1
 LD (E_FFULL),A
 RET

; E_FIDX in order (insertion sort): '..' first, folders, files, each by
; name ignoring case. PG_FILER is at MMU7.
E_FSORT:
 LD HL,1                        ; i
E_FSORT_OUTER:
 LD DE,(E_FN)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET NC
 PUSH HL
 ADD HL,HL
 LD DE,E_FIDX
 ADD HL,DE                      ; HL = &idx[i]
 LD E,(HL)
 INC HL
 LD D,(HL)
 DEC HL
 LD (E_FKEY),DE                 ; key = idx[i]
E_FSORT_INNER:                  ; while j > 0 and key < idx[j-1]
 LD DE,E_FIDX
 OR A
 SBC HL,DE
 ADD HL,DE
 JR Z,E_FSORT_PUT
 DEC HL
 LD D,(HL)
 DEC HL
 LD E,(HL)                      ; DE = idx[j-1], HL = &idx[j-1]
 PUSH HL
 PUSH DE
 LD HL,(E_FKEY)
 CALL E_FBEFORE                 ; CF: key goes before DE
 POP DE
 POP HL
 JR NC,E_FSORT_PUT2
 INC HL                         ; idx[j] = idx[j-1]
 INC HL
 LD (HL),E
 INC HL
 LD (HL),D
 DEC HL
 DEC HL
 DEC HL
 JR E_FSORT_INNER
E_FSORT_PUT2:
 INC HL
 INC HL
E_FSORT_PUT:
 LD DE,(E_FKEY)
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 INC HL
 JR E_FSORT_OUTER

; HL, DE = record offsets: CF when HL's record goes before DE's.
E_FBEFORE:
 LD BC,0E000H
 ADD HL,BC
 EX DE,HL
 ADD HL,BC
 EX DE,HL                       ; HL, DE = the records
 PUSH HL
 PUSH DE
 CALL E_FRANK                   ; 0 '..', 1 a folder, 2 a file
 LD C,A
 EX DE,HL
 CALL E_FRANK
 POP DE
 POP HL
 CP C                           ; DE's rank - HL's
 JR Z,E_FBEFORE_NAME
 CCF                            ; HL's rank lower: before (CF)
 RET
E_FBEFORE_NAME:
 LD BC,5
 ADD HL,BC
 EX DE,HL
 ADD HL,BC
 EX DE,HL
E_FBEFORE_CHAR:                 ; HL's name < DE's, ignoring case
 LD A,(DE)
 CALL E_UPPER
 LD B,A
 LD A,(HL)
 CALL E_UPPER
 CP B
 RET NZ                         ; (CF: HL's character is lower)
 OR A
 RET Z                          ; the same: not before
 INC HL
 INC DE
 JR E_FBEFORE_CHAR
; HL = record -> A = 0 for '..', 1 a folder, 2 a file.
E_FRANK:
 LD A,(HL)
 AND 010H
 LD A,2
 RET Z
 INC HL                         ; the name (after the size)
 INC HL
 INC HL
 INC HL
 INC HL
 LD A,(HL)
 CP '.'
 LD A,1
 RET NZ
 INC HL
 LD A,(HL)
 CP '.'
 LD A,1
 RET NZ
 XOR A
 RET

; HL = entry -> HL = its record (PG_FILER at MMU7). Keeps BC.
E_FRECORD:
 ADD HL,HL
 LD DE,E_FIDX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 PUSH DE
 LD E,PG_FILER
 CALL E_MAP7
 POP HL
 LD DE,0E000H
 ADD HL,DE
 RET

; The current entry -> HL = its name (copied to E_FSELBUF), A = its
; attribute. CF when the list is empty, or (message set) when the name is
; longer than E_PATHMAX.
E_FSELECT:
 LD HL,(E_FN)
 LD A,H
 OR L
 SCF
 RET Z
 LD HL,(E_FCUR)
 CALL E_FRECORD
 LD A,(HL)
 PUSH AF
 LD DE,5
 ADD HL,DE
 LD DE,E_FSELBUF
 LD B,E_PATHMAX+1
E_FSELECT_COPY:
 LD A,(HL)
 LD (DE),A
 OR A
 JR Z,E_FSELECT_DONE
 INC HL
 INC DE
 DJNZ E_FSELECT_COPY
 POP AF
 LD HL,E_MSG_FLONG
 CALL E_SETMSG
 SCF
 RET
E_FSELECT_DONE:
 POP AF
 LD HL,E_FSELBUF
 OR A
 RET

; The list on the screen, the status and message rows.
E_FDRAW:
 LD HL,(E_FCUR)                 ; the current entry on the screen
 LD DE,(E_FTOP)
 OR A
 SBC HL,DE
 JR NC,E_FDRAW_BELOW
 LD HL,(E_FCUR)
 LD (E_FTOP),HL
 JR E_FDRAW_ROWS
E_FDRAW_BELOW:
 LD DE,E_ROWS
 OR A
 SBC HL,DE
 JR C,E_FDRAW_ROWS
 LD HL,(E_FCUR)
 LD DE,E_ROWS-1
 OR A
 SBC HL,DE
 LD (E_FTOP),HL
E_FDRAW_ROWS:
 XOR A
E_FDRAW_ROW:
 LD (E_FDRAW_ROWN),A
 PUSH AF
 LD C,E_ATTR
 CALL E_BLANKROW
 EX DE,HL                       ; DE = cells
 POP AF
 PUSH AF
 LD L,A
 LD H,0
 LD BC,(E_FTOP)
 ADD HL,BC                      ; entry
 LD BC,(E_FN)
 PUSH HL
 OR A
 SBC HL,BC
 POP HL
 JR NC,E_FDRAW_EMPTY
 LD BC,(E_FCUR)
 PUSH HL
 OR A
 SBC HL,BC
 POP HL
 LD C,E_ATTR
 JR NZ,E_FDRAW_ATTR
 LD C,E_ATTR_INV
E_FDRAW_ATTR:
 PUSH DE
 CALL E_FRECORD
 POP DE
 PUSH HL
 LD A,(HL)
 PUSH AF
 INC HL
 INC HL
 INC HL
 INC HL
 INC HL
 LD B,60                        ; the name (cut at 60)
E_FDRAW_NAME:
 LD A,(HL)
 OR A
 JR Z,E_FDRAW_NAMEEND
 CALL E_PUTC
 INC HL
 DJNZ E_FDRAW_NAME
E_FDRAW_NAMEEND:
 POP AF
 POP HL
 BIT 4,A
 JR Z,E_FDRAW_SIZE
 LD A,'/'
 CALL E_PUTC
 JR E_FDRAW_EMPTY
E_FDRAW_SIZE:                   ; the size (below 64K as is, else in K)
 PUSH BC
 INC HL
 LD A,(HL)
 INC HL
 LD B,(HL)
 INC HL
 LD C,(HL)
 INC HL
 LD H,(HL)
 LD L,A                         ; H C B L = size, high to low
 LD A,H
 OR C
 JR NZ,E_FDRAW_KILO
 LD H,B
 LD D,0
 JR E_FDRAW_NUM
E_FDRAW_KILO:                   ; size / 1024 (65535K at most)
 LD L,B
 LD A,H                         ; H C L = size / 256
 LD H,C
 SRL A
 RR H
 RR L
 SRL A
 RR H
 RR L
 OR A
 JR Z,E_FDRAW_KILO_OK
 LD HL,65535
E_FDRAW_KILO_OK:
 LD D,'K'
E_FDRAW_NUM:
 POP BC
 PUSH DE                        ; (D: the suffix, as A below)
 LD A,(E_FDRAW_ROWN)
 PUSH HL
 CALL E_ROWADDR                 ; column 66
 LD DE,66*2
 ADD HL,DE
 EX DE,HL
 POP HL
 CALL E_PUTDEC
 POP AF
 OR A
 JR Z,E_FDRAW_EMPTY
 CALL E_PUTC
E_FDRAW_EMPTY:
 POP AF
 INC A
 CP E_ROWS
 JP NZ,E_FDRAW_ROW
 LD A,E_ROW_STATUS
 LD C,E_ATTR_STATUS
 CALL E_BLANKROW
 EX DE,HL
 LD HL,E_STR_FILES
 CALL E_PUTSTR
 LD HL,E_FDIR
 CALL E_PUTSTR
 LD HL,E_STR_FENTRIES
 CALL E_PUTSTR
 LD HL,(E_FN)
 CALL E_PUTDEC
 LD A,(E_FFULL)
 OR A
 LD HL,E_STR_FFULL
 CALL NZ,E_PUTSTR
 JP E_DRAWMSG
E_STR_FILES:    DB "FILES  ",0
E_STR_FENTRIES: DB "   entries: ",0
E_STR_FFULL:    DB "  List full",0

; ---------------------------------------------------------------------------
; Messages.
E_FROOT:         DB "C:/",0
E_FDOTDOT:       DB "..",0
E_MSG_FHELP:     DB "ENTER open  EDIT up  : go to  R rename  D delete  C copy  M move  BREAK back",0
E_MSG_FGONE:     DB E_ERR,"The file's folder is gone: back in the IDE's folder (save asks a name).",0
E_MSG_FNOFOLDER: DB E_ERR,"That folder cannot be opened.",0
E_MSG_FLONG:     DB E_ERR,"Path too long (63 characters at most).",0
E_MSG_FGOTO:     DB "Go to: ",0
E_MSG_FNOTHERE:  DB E_ERR,"No such file or folder.",0
E_MSG_FTOOLONGED: DB E_ERR,"Name too long for the editor (34 characters at most).",0
E_MSG_FRENAMEQ:  DB "Rename to: ",0
E_MSG_FUSEMOVE:  DB E_ERR,"A name only. To another folder: M (move).",0
E_MSG_FRENFAIL:  DB E_ERR,"Rename failed (is the name taken?).",0
E_MSG_FNODIR:    DB E_ERR,"Not for folders.",0
E_MSG_FDELQ:     DB "Delete ",0
E_MSG_FYN:       DB " (Y/N)?",0
E_MSG_FDELFAIL:  DB E_ERR,"Delete failed.",0
E_MSG_FDELETED:  DB "Deleted.",0
E_MSG_FDELEDIT:  DB "Deleted. The text stays: save it to keep it.",0
E_MSG_FCOPYQ:    DB "Copy to: ",0
E_MSG_FMOVEQ:    DB "Move to: ",0
E_MSG_FSAME:     DB E_ERR,"That is the same file.",0
E_MSG_FDIRDRIVE: DB E_ERR,"Folders move only on the same drive.",0
E_MSG_FMOVEFAIL: DB E_ERR,"Move failed (is the name taken?).",0
E_MSG_FOVERQ:    DB "Overwrite ",0
E_MSG_FSRCSTAYS: DB E_ERR,"Copied, but the source stays (it could not be deleted).",0
E_MSG_FDONE:     DB "Done.",0
E_MSG_FPROT:     DB E_ERR,"Used by the IDE: not that one.",0
E_MSG_FNOTHAT:   DB E_ERR,"Choose a file or a folder.",0
E_MSG_FSAVEAGAIN: DB "Moved. The text has no file now: save it again with EXTEND A.",0
E_MSG_FNOWORK:   DB E_ERR,"No free work name (~SLC0.TMP .. ~SLC9.TMP are all there).",0
E_MSG_FREADFAIL: DB E_ERR,"Read failed. Nothing was changed.",0
E_MSG_FWRITEFAIL: DB E_ERR,"Write failed (is the card full?). Nothing was changed.",0
E_MSG_FVERIFY:   DB E_ERR,"Verify failed. Nothing was changed.",0
E_MSG_FPUTFAIL:  DB E_ERR,"Could not put the new file in place. Nothing was changed.",0
E_MSG_FNOASIDE:  DB E_ERR,"Could not put the old file aside. Nothing was changed.",0
E_MSG_FKEPT:     DB E_ERR,"Failed. Kept: ",0
E_MSG_FSPACE:    DB " ",0
E_MSG_FREADDIR:  DB E_ERR,"Cannot read the folder (error ",0
E_MSG_FCLOSEPAR: DB ").",0
