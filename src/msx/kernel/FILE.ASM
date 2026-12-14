; msx kernel - files, through MSX-DOS 2's handles. The compiler's names
; (#INCLUDE, NAME.MAP) without a drive or a root are the source's folder's
; (A_DIR, as slangc's); "/" is "\". K_FREAD and K_FWRITE move between a file
; and the storage's pages, straight into and out of the page's segment in
; page 2 (checked on the real DOS: tests/msx/test_msx_emu.py M6).

; HL = name (NUL), B = FA_* -> A = handle, NC; CF, A = DOS's error. Keeps
; BC, DE, HL (as the X1's). A file made (FA_CREATE_TRUNC: the compile's
; NAME.MAP) is kept in mind until K_FCLOSE: if the run ends before that (DOS's
; abort: CTRL+C or CTRL+STOP in a DOS call), K_CLEANUP removes it (F_DROPMAP).
; A name not 8.3 (A_CHECK83) is not given to DOS: CF, A = .IFNM (0DAH).
K_FOPEN:
 CALL A_CHECK83                 ; not 8.3 (#INCLUDE "LONGNAME1.SL"): DOS would
 JR C,K_FOPEN_NOT83             ;  open another file (the part cut off)
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,B
 CP FA_READ
 CALL Z,F_MAPHIT
 PUSH BC
 CALL F_NAME                    ; -> DE = the name to give DOS (F_PATH)
 POP BC
 LD A,B
 PUSH AF
 CALL F_OPENRAW
 POP BC                         ; B = FA_*
 JR C,K_FOPEN_END
 LD C,A                         ; the handle
 LD A,B
 CP FA_CREATE_TRUNC
 JR NZ,K_FOPEN_OK
 LD A,C
 LD (F_MAPHANDLE),A
 LD A,1
 LD (F_MAPOPEN),A
K_FOPEN_OK:
 LD A,C
 OR A                           ; NC
K_FOPEN_END:
 POP HL
 POP DE
 POP BC
 RET
K_FOPEN_NOT83:
 LD A,0DAH                      ; .IFNM (CF)
 RET
; DE = name as DOS takes it, A = FA_* -> the same.
F_OPENRAW:
 CP FA_READ
 JR Z,F_OPEN_READ
 LD B,0                         ; FA_CREATE_TRUNC: made, or made empty
 CP FA_CREATE_TRUNC
 JR Z,F_OPEN_CREATE
 LD B,080H                      ; FA_CREATE_NEW_W: fails when it is there
 CP FA_CREATE_NEW_W
 JR Z,F_OPEN_CREATE
 LD A,0FFH
 SCF
 RET
F_OPEN_READ:
 LD A,1                         ; no writes
 LD C,43H                       ; _OPEN
 JR F_OPEN_DOS
F_OPEN_CREATE:
 XOR A                          ; read and write
 LD C,44H                       ; _CREATE
F_OPEN_DOS:
 CALL K_DOS
 OR A
 SCF
 RET NZ
 LD A,B
 OR A
 RET

; HL = a name the compile reads (#INCLUDE, INCLUDE "f",B): when its last
; part is NAME.COM (A_COMBASE, no case), F_COMHIT = 1 (NAME.COM is then not
; written: it could be that file); when /M and it is NAME.MAP (A_MAPBASE),
; IDE_MAPHIT = 1 (the map is then not written). Keeps BC, DE, HL.
F_MAPHIT:
 PUSH BC
 PUSH DE
 PUSH HL
 LD D,H                         ; DE = the last part
 LD E,L
F_MAPHIT_SCAN:
 LD A,(HL)
 INC HL
 OR A
 JR Z,F_MAPHIT_CMP
 CP '/'
 JR Z,F_MAPHIT_PART
 CP 05CH
 JR Z,F_MAPHIT_PART
 CP ':'
 JR NZ,F_MAPHIT_SCAN
F_MAPHIT_PART:
 LD D,H
 LD E,L
 JR F_MAPHIT_SCAN
F_MAPHIT_CMP:
 LD HL,A_COMBASE
 CALL F_SAMENAME
 JR NZ,F_MAPHIT_MAP
 LD A,1
 LD (F_COMHIT),A
F_MAPHIT_MAP:
 LD A,(A_MAPWANT)
 OR A
 JR Z,F_MAPHIT_END
 LD HL,A_MAPBASE
 CALL F_SAMENAME
 JR NZ,F_MAPHIT_END
 LD A,1
 LD (K_IDEBLK+IDE_MAPHIT),A
F_MAPHIT_END:
 POP HL
 POP DE
 POP BC
 RET
; DE, HL = two names (NUL): Z when they are the same (no case). Keeps DE.
F_SAMENAME:
 PUSH DE
F_SAMENAME_CHAR:
 LD A,(DE)
 CALL F_UPPER
 LD C,A
 LD A,(HL)
 CALL F_UPPER
 CP C
 JR NZ,F_SAMENAME_END
 OR A
 JR Z,F_SAMENAME_END            ; both ended (Z)
 INC DE
 INC HL
 JR F_SAMENAME_CHAR
F_SAMENAME_END:
 POP DE
 RET
F_COMHIT:  DB 0                 ; 1: a file read was named NAME.COM
; A -> A in capitals (a-z only).
F_UPPER:
 CP 'a'
 RET C
 CP 'z'+1
 RET NC
 SUB 020H
 RET

; HL = name -> DE = F_PATH: the source's folder (A_DIR) before it, unless it
; has a drive or starts at the root; "/" as "\". Too long: the name as it
; came (DOS says it is not there).
F_NAME:
 LD DE,F_PATH
 LD A,(HL)
 CP 05CH
 JR Z,F_NAME_COPY
 CP '/'
 JR Z,F_NAME_COPY
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'
 JR Z,F_NAME_COPY
 PUSH HL
 LD HL,A_DIR
 CALL F_NAME_PART
 POP HL
F_NAME_COPY:
 CALL F_NAME_PART
 XOR A
 LD (DE),A
 LD DE,F_PATH
 RET
; HL = NUL-terminated part, DE = where -> DE past it (at most to F_PATH's end).
F_NAME_PART:
 LD A,(HL)
 OR A
 RET Z
 CP '/'
 JR NZ,F_NAME_CHAR
 LD A,05CH
F_NAME_CHAR:
 PUSH HL
 LD HL,F_PATH+F_PATH_MAX
 OR A
 SBC HL,DE
 POP HL
 RET Z                          ; (full: the rest dropped)
 LD (DE),A
 INC HL
 INC DE
 JR F_NAME_PART

; A = handle. CF, A = DOS's error (a handle written: closing writes).
; Keeps BC, DE, HL. The file K_FOPEN made (NAME.MAP) stays to be removed
; until _CLOSE has come back (DOS's abort in it: F_DROPMAP removes it).
K_FCLOSE:
 PUSH BC
 LD B,A
 PUSH BC
 LD C,45H                       ; _CLOSE
 CALL F_DOSCALL
 POP BC                         ; B = the handle
 PUSH AF
 LD A,(F_MAPOPEN)
 OR A
 JR Z,K_FCLOSE_END
 LD A,(F_MAPHANDLE)
 CP B
 JR NZ,K_FCLOSE_END
 XOR A
 LD (F_MAPOPEN),A
K_FCLOSE_END:
 POP AF
 POP BC
 RET

; A = handle: what DOS keeps of it written out (_ENSURE). CF, A = error.
; Keeps BC, DE, HL.
K_FSYNC:
 PUSH BC
 LD C,46H                       ; _ENSURE
 CALL F_DOSCALL
 POP BC
 RET

; A = handle, C = the function -> CF, A = DOS's error. Keeps DE, HL.
F_DOSCALL:
 PUSH DE
 PUSH HL
 LD B,A
 CALL K_DOS
 POP HL
 POP DE
 OR A
 RET Z
 SCF
 RET

; A = handle, E = page, HL = offset in it, BC = count: the file's next bytes
; into the pages from there on (K_FREAD), or the pages' bytes into the file
; (K_FWRITE). -> BC = bytes moved, NC; CF, A = DOS's error (or 0FFH: not a
; page). K_FREAD: fewer than asked at the end of the file (not an error).
; K_FWRITE: fewer than asked is an error (CF, A = 0FFH if DOS said none).
; Keep DE, HL, IX, IY (as the X1's).
K_FREAD:
 PUSH HL
 PUSH DE
 LD D,48H                       ; _READ
 JR F_MOVE
K_FWRITE:
 PUSH HL
 PUSH DE
 LD D,49H                       ; _WRITE
F_MOVE:
 LD (F_HANDLE),A
 LD A,D
 LD (F_CALL),A
 LD A,E
 LD (F_PAGE),A
 LD (F_LEFT),BC
 LD (F_ASKED),BC
 LD BC,0
 LD (F_MOVED),BC
F_MOVE_NEXT:
 LD BC,(F_LEFT)
 LD A,B
 OR C
 JR Z,F_MOVE_END
 PUSH HL                        ; this page's part: up to its end
 LD A,020H
 SUB H
 LD H,A
 LD A,0
 SUB L
 LD L,A
 JR NC,F_MOVE_NOBORROW
 DEC H
F_MOVE_NOBORROW:
 OR A
 SBC HL,BC
 JR NC,F_MOVE_ALL
 ADD HL,BC
 LD B,H
 LD C,L
F_MOVE_ALL:
 POP HL
 LD A,(F_PAGE)
 PUSH HL
 CALL S_MAP
 POP DE
 JR C,F_MOVE_NOPAGE
 ADD HL,DE
 EX DE,HL                       ; DE = where in page 2
 LD H,B                         ; HL = the part
 LD L,C
 PUSH HL
 LD A,(F_HANDLE)
 LD B,A
 LD A,(F_CALL)
 LD C,A
 CALL K_DOS                     ; -> HL = bytes moved, A = error
 POP BC                         ; the part asked
 OR A
 JR Z,F_MOVE_GOT
 CP 0C7H                        ; .EOF: none read (the end)
 JR NZ,F_MOVE_ERROR
 LD HL,0
F_MOVE_GOT:
 PUSH HL
 LD DE,(F_MOVED)
 ADD HL,DE
 LD (F_MOVED),HL
 LD HL,(F_LEFT)
 POP DE
 OR A
 SBC HL,DE
 LD (F_LEFT),HL
 EX DE,HL                       ; HL = moved this time
 OR A
 SBC HL,BC
 JR NZ,F_MOVE_SHORT             ; fewer than asked: the end (or full)
 LD HL,F_PAGE
 INC (HL)
 LD HL,0
 JR F_MOVE_NEXT
F_MOVE_SHORT:
 LD A,(F_CALL)
 CP 49H
 JR NZ,F_MOVE_END
 LD A,0FFH                      ; a write short: the disk full, say
 JR F_MOVE_ERROR
F_MOVE_END:
 CALL S_WINBACK
 LD BC,(F_MOVED)
 POP DE
 POP HL
 OR A
 RET
F_MOVE_NOPAGE:
 LD A,0FFH
F_MOVE_ERROR:
 CALL S_WINBACK
 LD BC,(F_MOVED)
 POP DE
 POP HL
 SCF
 RET

; NAME.COM: the output, 0100H to IDE_CODEEND, written whole: every byte
; written, _ENSURE and _CLOSE without an error. Else closed (if it can be)
; and removed: CF, A = the first error.
F_WRITEOUT:
 LD DE,A_OUT
 LD A,FA_CREATE_TRUNC
 CALL F_OPENRAW
 RET C
 LD (F_OUTHANDLE),A
 LD A,1
 LD (F_OUTOPEN),A
 LD HL,(K_IDEBLK+IDE_CODEEND)
 LD DE,00100H
 OR A
 SBC HL,DE
 LD B,H
 LD C,L
 LD A,(F_OUTHANDLE)
 LD E,PG_OUT0
 LD HL,00100H
 CALL K_FWRITE
 JR C,F_WRITEOUT_FAIL
 LD A,(F_OUTHANDLE)
 CALL K_FSYNC
 JR C,F_WRITEOUT_FAIL
 LD A,(F_OUTHANDLE)             ; (still to be removed until _CLOSE has come
 CALL K_FCLOSE                  ;  back: DOS's abort in it, F_DROPOUT)
 JR C,F_WRITEOUT_CLOSE
 XOR A
 LD (F_OUTOPEN),A               ; whole
 RET
F_WRITEOUT_CLOSE:
 PUSH AF                        ; the close failed: it may not be whole
 LD A,2
 LD (F_OUTOPEN),A               ;  (closed or not: removed)
 CALL F_DROPOUT
 POP AF
 SCF
 RET
F_WRITEOUT_FAIL:
 PUSH AF
 CALL F_DROPOUT
 POP AF
 SCF
 RET

; A NAME.COM half written (F_OUTOPEN): closed (1: still open) and removed.
; Nothing else. Keeps nothing.
F_DROPOUT:
 LD A,(F_OUTOPEN)
 OR A
 RET Z
 PUSH AF
 XOR A
 LD (F_OUTOPEN),A
 POP AF
 DEC A
 JR NZ,F_DROPOUT_REMOVE
 LD A,(F_OUTHANDLE)
 LD B,A
 LD C,45H                       ; _CLOSE (an error: removed all the same)
 CALL K_DOS
F_DROPOUT_REMOVE:
 LD DE,A_OUT
 LD C,4DH                       ; _DELETE
 JP K_DOS

; The file K_FOPEN made (NAME.MAP), not closed yet: closed and removed. Its
; name is still in F_PATH: the compile opens nothing else while it writes the
; map (chost_mapfile.inc: K_FOPEN, the writes, K_FSYNC, K_FCLOSE). Keeps
; nothing.
F_DROPMAP:
 LD A,(F_MAPOPEN)
 OR A
 RET Z
 XOR A
 LD (F_MAPOPEN),A
 LD A,(F_MAPHANDLE)
 LD B,A
 LD C,45H                       ; _CLOSE (an error: removed all the same)
 CALL K_DOS
 LD DE,F_PATH
 LD C,4DH                       ; _DELETE
 JP K_DOS

F_PATH_MAX      EQU 127
F_PATH:      DS F_PATH_MAX+1
F_HANDLE:    DB 0
F_CALL:      DB 0
F_PAGE:      DB 0
F_LEFT:      DW 0
F_ASKED:     DW 0
F_MOVED:     DW 0
F_OUTHANDLE: DB 0
F_OUTOPEN:   DB 0               ; NAME.COM: 1 open, 2 closed but to be removed
F_MAPHANDLE: DB 0
F_MAPOPEN:   DB 0               ; 1: the file K_FOPEN made is open (F_DROPMAP)
