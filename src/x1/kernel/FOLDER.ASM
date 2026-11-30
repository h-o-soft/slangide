; x1 kernel - the current folder and paths. LSX's own current
; folder stays the IDE's; the kernel keeps the editor's current folder as a
; path (K_CWDDRV, K_CWD: "/A/B", "/" the root, capitals) and, for each call,
; finds the folder from the drive's root again (a cluster kept would point
; at another folder after a disk change). A name call then names
; that folder by FCB+0EH = its cluster + 1 (K_BDOSCALL puts F_TGT there; LSX-
; Dodgers 1.62c, CSCP), and LSX writing another value there
; afterwards means it searched elsewhere (it falls back to the root when it
; cannot read the folder: Q5): the call fails. Open files stay with their
; folder (Q2). The IDE's folder too is found by its path each time (another
; disk may have it elsewhere); only "X:NAME" goes the way it
; did (F_TGT 0: LSX's current folder of that drive).

; The IDE's folder as the current folder (K_HOME's K_ABS, "\A\B").
F_CWDHOME:
 LD A,(K_CURDRV)
 LD (K_CWDDRV),A
 LD HL,K_ABS
 LD DE,K_CWD
F_CWDHOME_CH:
 LD A,(HL)
 CP 05CH
 JR NZ,F_CWDHOME_PUT
 LD A,'/'
F_CWDHOME_PUT:
 LD (DE),A
 INC HL
 INC DE
 OR A
 JR NZ,F_CWDHOME_CH
 RET

; HL = path: to F_RESDRV (0 = A:) and F_NPATH ("/A/B", "/" the root: "."
; and ".." taken, capitals). "X:" names the drive, else the current folder's
; drive; the path is from the root ("\" and "/" alike). CF: too long, a part
; too long, not a drive, a ":" elsewhere (A = FE_BADNAME).
F_NORM:
 CALL F_COLONS
 RET C
 LD A,(K_CWDDRV)
 LD (F_RESDRV),A
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'
 JR NZ,F_NORM_ROOT
 LD A,(HL)
 AND 0DFH
 SUB 'A'
 CP 8
 JR NC,F_NORM_BAD
 LD (F_RESDRV),A
 INC HL
 INC HL
F_NORM_ROOT:
 LD DE,F_NPATH
 LD A,'/'
 LD (DE),A
 INC DE
 XOR A
 LD (DE),A                      ; DE = the path's end (its NUL)
F_NORM_NEXT:
 LD A,(HL)
 OR A
 RET Z                          ; (NC)
 CALL F_ISSEP
 JR NZ,F_NORM_PART
 INC HL
 JR F_NORM_NEXT
F_NORM_PART:                    ; the part to F_PART (12 at most)
 PUSH DE
 LD DE,F_PART
 LD B,13
F_NORM_CH:
 LD A,(HL)
 OR A
 JR Z,F_NORM_PEND
 CALL F_ISSEP
 JR Z,F_NORM_PEND
 CP 'a'
 JR C,F_NORM_UP
 CP 'z'+1
 JR NC,F_NORM_UP
 SUB 020H
F_NORM_UP:
 LD (DE),A
 INC DE
 INC HL
 DJNZ F_NORM_CH
 POP DE
F_NORM_BAD:
 LD A,FE_BADNAME
 SCF
 RET
F_NORM_PEND:
 XOR A
 LD (DE),A
 POP DE
 LD A,(F_PART)                  ; ".": nothing
 CP '.'
 JR NZ,F_NORM_ADD
 LD A,(F_PART+1)
 OR A
 JR Z,F_NORM_NEXT
 CP '.'                         ; "..": the last part goes (at the root: stays)
 JR NZ,F_NORM_ADD
 LD A,(F_PART+2)
 OR A
 JR NZ,F_NORM_ADD
F_NORM_BACK:
 DEC DE
 LD A,(DE)
 CP '/'
 JR NZ,F_NORM_BACK
 PUSH HL
 LD HL,F_NPATH
 OR A
 SBC HL,DE
 POP HL
 JR NZ,F_NORM_CUT
 INC DE                         ; (the root's "/" stays)
F_NORM_CUT:
 XOR A
 LD (DE),A
 JR F_NORM_NEXT
F_NORM_ADD:                     ; "/" (not after the root's) and the part
 PUSH HL
 LD HL,F_NPATH+1
 OR A
 SBC HL,DE
 POP HL
 JR Z,F_NORM_COPY
 LD A,'/'
 LD (DE),A
 INC DE
F_NORM_COPY:
 PUSH HL
 LD HL,F_PART
F_NORM_COPYCH:
 LD A,(HL)
 LD (DE),A
 OR A
 JR Z,F_NORM_COPIED
 INC HL
 INC DE
 JR F_NORM_COPYCH
F_NORM_COPIED:
 POP HL
 PUSH HL
 LD HL,F_NPATH+K_PATH_MAX
 OR A
 SBC HL,DE
 POP HL
 JR C,F_NORM_BAD                ; too long
 JP F_NORM_NEXT
; HL = name or path: a ":" only as its second character ("X:")? CF, A =
; FE_BADNAME: one elsewhere (a part or a name with a drive in it would pass
; the filer's checks of names). Keeps HL.
F_COLONS:
 PUSH BC
 PUSH HL
 LD B,0FFH
F_COLONS_NEXT:
 LD A,(HL)
 OR A
 JR Z,F_COLONS_END              ; (NC)
 INC HL
 INC B
 CP ':'
 JR NZ,F_COLONS_NEXT
 DEC B
 JR Z,F_COLONS_NEXT
 LD A,FE_BADNAME
 SCF
F_COLONS_END:
 POP HL
 POP BC
 RET
; A: "/" or "\"? Z: yes.
F_ISSEP:
 CP '/'
 RET Z
 CP 05CH
 RET

; F_RESDRV, F_NPATH -> F_RESCL: the folder's start cluster (0: the root), found
; a part at a time from the root (11H, folders, in the folder above it: LSX
; searched that one), and the folder itself read (its "."; the root: any
; entry: an E: not formatted cannot be read). CF: not there, not a
; folder, could not read (A = FE_NOTFOUND, FE_IO).
; The last folder found is kept until a key is read (K_SCANKEY), a
; run comes back (K_RETURN), or a name is changed or deleted (K_FRENAME,
; K_FUNLINK): F_RCOK. Asked again for the same drive and path, it is used
; without 11H (a save asks 6-7 times; on an FD each costs ~1s: CSCP). The
; disk can be changed only while keys are typed, so a kept one is never older
; than the last key. Only a folder found is kept.
F_RESOLVE:
 LD DE,K_XFER                   ; (the DTA as after a search: callers' 11H)
 LD C,01AH
 CALL K_BDOSCALL
 LD A,(F_RCOK)
 OR A
 JR Z,F_RES_FRESH
 LD A,(F_RCDRV)
 LD B,A
 LD A,(F_RESDRV)
 CP B
 JR NZ,F_RES_FRESH
 LD HL,F_NPATH
 LD DE,F_RCPATH
F_RES_SAME:
 LD A,(DE)
 CP (HL)
 JR NZ,F_RES_FRESH
 INC HL
 INC DE
 OR A
 JR NZ,F_RES_SAME
 LD HL,(F_RCCL)                 ; kept: no search
 LD (F_RESCL),HL
 OR A
 RET
F_RES_FRESH:
 XOR A
 LD (F_RCOK),A
 LD HL,0
 LD (F_RESCL),HL
 LD HL,F_NPATH+1
F_RES_PART:
 LD A,(HL)
 OR A
 JR Z,F_RES_HERE
 LD DE,F_PART
F_RES_COPY:
 LD A,(HL)
 OR A
 JR Z,F_RES_COPIED
 INC HL
 CP '/'
 JR Z,F_RES_COPIED
 LD (DE),A
 INC DE
 JR F_RES_COPY
F_RES_COPIED:
 XOR A
 LD (DE),A
 PUSH HL
 LD HL,F_PART
 LD IX,K_FCBTMP
 CALL F_NAME
 JR C,F_RES_NOTPOP
 LD (IX+FCB_ATTRMASK),010H
 CALL F_RES_LOOK
 JR C,F_RES_IOPOP
 JR NZ,F_RES_NOTPOP
 LD A,(K_XFER+12)
 AND 010H
 JR Z,F_RES_NOTPOP              ; a file, not a folder
 LD HL,(K_XFER+DTA_CLUSTER)
 LD A,H                         ; a named folder at cluster 0 (the root's
 OR L                           ;  number: a damaged entry) is not used
 JR Z,F_RES_NOTPOP              ; 
 LD (F_RESCL),HL
 POP HL
 JR F_RES_PART
F_RES_HERE:                     ; the folder itself, read
 LD HL,(F_RESCL)
 LD A,H
 OR L
 LD HL,F_DOTFCB
 JR NZ,F_RES_TEMPLATE
 LD HL,F_ANYFCB
F_RES_TEMPLATE:
 LD DE,K_FCBTMP
 LD BC,16
 LDIR
 CALL F_RES_LOOK
 JR C,F_RES_IO
 JR Z,F_RES_OK
 LD HL,(F_RESCL)                ; not found: the root may have no entry
 LD A,H
 OR L
 JR NZ,F_RES_NOT
F_RES_OK:
 CALL F_DROPCOPY
 LD HL,F_NPATH                  ; kept until the next key (F_RCOK)
 LD DE,F_RCPATH
 LD BC,K_PATH_MAX+16
 LDIR
 LD A,(F_RESDRV)
 LD (F_RCDRV),A
 LD HL,(F_RESCL)
 LD (F_RCCL),HL
 LD A,1
 LD (F_RCOK),A
 OR A
 RET
; The kept folder forgotten. Keeps all but A and F.
F_FORGET:
 XOR A
 LD (F_RCOK),A
 RET
F_RES_NOTPOP:
 POP HL
F_RES_NOT:
 CALL F_DROPCOPY
 LD A,FE_NOTFOUND
 SCF
 RET
F_RES_IOPOP:
 POP HL
F_RES_IO:
 CALL F_DROPCOPY
 LD A,FE_IO
 SCF
 RET
; K_FCBTMP (its name, mask) on F_RESDRV, in the folder F_RESCL: 11H. Z:
; found; NZ, NC: not there; CF: could not tell, or LSX searched another
; folder (FCB+0EH).
F_RES_LOOK:
 LD A,(F_RESDRV)
 INC A
 LD (K_FCBTMP),A
 LD HL,(F_RESCL)
 INC HL
 LD (F_TGT),HL
 LD DE,K_FCBTMP
 LD C,011H
 CALL K_LOOKUP
 RET C
 PUSH AF
 LD HL,(K_FCBTMP+FCB_RECSIZE)
 LD DE,(F_TGT)
 OR A
 SBC HL,DE
 JR NZ,F_RES_ELSEWHERE
 POP AF
 RET
F_RES_ELSEWHERE:
 POP AF
 SCF
 RET
; LSX's copy of the entry 11H found: dropped (5FH).
F_DROPCOPY:
 LD BC,0FF5FH
 LD D,0FFH
 JP K_BDOSCALL
F_DOTFCB:    DB 0,".          ",0,010H,0,0
F_ANYFCB:    DB 0,"???????????",0,0FFH,0,0

; HL = name, IX = FCB: the FCB made (F_NAME) for the folder it is in, F_TGT
; and F_WANTCL set for the name calls (K_FOPEN, K_FUNLINK, K_FRENAME).
; "NAME.EXT": the current folder; "X:NAME.EXT": LSX's current folder of X:
; (the IDE's drive: the IDE's folder), as before; "X:/A/B/NAME.EXT" (or
; "/A/B/NAME.EXT": the current folder's drive): that folder. The IDE's folder
; goes the way it did (F_TGT 0). CF: A = FE_* (not a name, no folder).
F_NAMEAT:
 CALL F_COLONS
 RET C
 LD (F_SRC),HL
 LD DE,0                        ; the last "/" or "\"
F_NAMEAT_SCAN:
 LD A,(HL)
 OR A
 JR Z,F_NAMEAT_SCANNED
 CALL F_ISSEP
 JR NZ,F_NAMEAT_ON
 LD D,H
 LD E,L
F_NAMEAT_ON:
 INC HL
 JR F_NAMEAT_SCAN
F_NAMEAT_SCANNED:
 LD A,D
 OR E
 JR NZ,F_NAMEAT_PATH
 LD HL,(F_SRC)                  ; no folder in it
 INC HL
 LD A,(HL)
 CP ':'
 JR Z,F_NAMEAT_OLD
 LD HL,K_CWD                    ; the current folder
 LD DE,F_NPATH
 LD BC,K_PATH_MAX+1
 LDIR
 LD A,(K_CWDDRV)
 LD (F_RESDRV),A
 LD HL,(F_SRC)
 JR F_NAMEAT_FIND
F_NAMEAT_PATH:                  ; DE = the last "/": the folder part to F_PBUF
 INC DE
 PUSH DE                        ; (the name)
 LD HL,(F_SRC)
 EX DE,HL
 OR A
 SBC HL,DE                      ; its length (with the "/")
 LD A,H
 OR A
 JR NZ,F_NAMEAT_LONG
 LD A,L
 CP K_PATH_MAX+4                ; ("X:", the folder, "/")
 JR NC,F_NAMEAT_LONG
 LD B,H
 LD C,L
 EX DE,HL                       ; HL = the path
 LD DE,F_PBUF
 LDIR
 XOR A
 LD (DE),A
 LD HL,F_PBUF
 CALL F_NORM
 POP HL
 RET C
F_NAMEAT_FIND:                  ; HL = the name; F_RESDRV, F_NPATH
 PUSH HL
 PUSH IX                        ; (F_RESOLVE uses IX)
 CALL F_RESOLVE
 POP IX
 POP HL
 RET C
 CALL F_NAME
 LD A,FE_BADNAME
 RET C
 LD A,(F_RESDRV)
 INC A
 LD (IX+0),A
 LD HL,(F_RESCL)
 LD (F_WANTCL),HL
 INC HL
 LD (F_TGT),HL
 OR A
 RET
F_NAMEAT_LONG:
 POP HL
 LD A,FE_BADNAME
 SCF
 RET
F_NAMEAT_OLD:                   ; "X:NAME": LSX's current folder there
 LD HL,(F_SRC)
 LD DE,0
 LD (F_TGT),DE
 LD DE,(K_HOMECL)
 LD (F_WANTCL),DE
 CALL F_NAME
 LD A,FE_BADNAME                ; (CF as F_NAME said)
 RET

; HL = path: the current folder from now (a folder that is there and could
; be read: nothing changes otherwise). CF: A = FE_*.
K_CHDIR:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 PUSH HL
 CALL F_NORM
 CALL NC,F_RESOLVE
 POP HL
 JR C,K_CHDIR_END
 LD A,(F_RESDRV)
 LD (K_CWDDRV),A
 LD HL,F_NPATH
 LD DE,K_CWD
 LD BC,K_PATH_MAX+1
 LDIR
 XOR A
K_CHDIR_END:
 PUSH AF
 LD HL,0
 LD (F_TGT),HL
 POP AF
 POP IX
 POP HL
 POP DE
 POP BC
 RET

; HL = path, B = the Next's flags: that folder's list (K_READDIR) from now:
; found and read here once (the list keeps it; the IDE's folder too, not by
; the cluster the start found: another disk). -> A = a handle the filer
; gives to K_FCLOSE (which says it is not open). CF: A = FE_*.
K_OPENDIR:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 CALL F_NORM
 JR C,K_CHDIR_END
 CALL F_RESOLVE
 JR C,K_CHDIR_END
 LD A,(F_RESDRV)
 LD (F_LISTDRV),A
 LD HL,(F_RESCL)
 LD (F_LISTCL),HL
 LD HL,0
 LD (F_LISTN),HL
 XOR A
 LD (F_LISTGO),A
 LD A,0FEH
 OR A
 JR K_CHDIR_END

; A = handle, E = page, HL = offset: the list's next entry there (attribute,
; "NAME.EXT" NUL, time, date, size: the Next's F_READDIR). 11H for the first
; (the folder K_OPENDIR found, all attributes), 12H then; another search in
; between (any name call: K_BDOSCALL makes F_LISTGO 0) and 11H again, the
; entries given passed over. -> A = 0: no more. CF: A = FE_IO.
K_READDIR:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 LD A,E
 LD (F_CWDPG),A
 LD (F_CWDAT),HL
 LD DE,K_XFER
 LD C,01AH
 CALL K_BDOSCALL
 LD A,(F_LISTGO)                ; (0: LSX's search is not the list's)
 OR A
 JR Z,K_READDIR_FIRST
 CALL F_NEXT12
 JP C,K_READDIR_IO
 JR K_READDIR_GOT
K_READDIR_FIRST:
 LD HL,F_ANYFCB
 LD DE,K_FCBTMP
 LD BC,16
 LDIR
 LD A,(F_LISTDRV)
 LD (F_RESDRV),A
 LD HL,(F_LISTCL)
 LD (F_RESCL),HL
 CALL F_RES_LOOK
 JP C,K_READDIR_IO              ; Z: 11H found the first entry
 LD A,0FFH
 JR NZ,K_READDIR_GOT            ; (none: the list is empty)
 LD A,1
 LD (F_LISTGO),A
 LD BC,(F_LISTN)
K_READDIR_PASS:                 ; the ones given before: 12H past them
 XOR A
 LD A,B
 OR C
 JR Z,K_READDIR_GOT             ; (A = 0: this one)
 PUSH BC
 CALL F_NEXT12
 POP BC
 JR C,K_READDIR_IO
 DEC BC
 OR A
 JR Z,K_READDIR_PASS
K_READDIR_GOT:
 PUSH AF
 LD HL,0
 LD (F_TGT),HL
 POP AF
 OR A
 LD A,0
 JR NZ,K_READDIR_END            ; no more (NC)
 LD DE,K_XFER+040H              ; the record
 LD A,(K_XFER+12)
 LD (DE),A
 INC DE
 LD HL,K_XFER+1
 LD B,8
 CALL F_DIRNAME
 LD A,(K_XFER+9)
 CP ' '
 JR Z,K_READDIR_NOEXT
 LD A,'.'
 LD (DE),A
 INC DE
 LD HL,K_XFER+9
 LD B,3
 CALL F_DIRNAME
K_READDIR_NOEXT:
 XOR A
 LD (DE),A
 INC DE
 LD HL,K_XFER+23                ; time, date
 LD BC,4
 LDIR
 LD HL,K_XFER+29                ; the size (the start cluster left out)
 LD C,4
 LDIR
 EX DE,HL
 LD DE,K_XFER+040H
 OR A
 SBC HL,DE
 LD B,H
 LD C,L
 LD A,(F_CWDPG)
 LD HL,(F_CWDAT)
 CALL K_SWRITE
 JR C,K_READDIR_LOST
 LD HL,(F_LISTN)                ; given: counted
 INC HL
 LD (F_LISTN),HL
 LD A,1
 OR A
 JR K_READDIR_END
K_READDIR_LOST:                 ; not given, or LSX's search where it should
K_READDIR_IO:                   ;  not be: the next call starts again and passes
 XOR A                          ;  over the F_LISTN given
 LD (F_LISTGO),A
 LD HL,0
 LD (F_TGT),HL
 LD A,FE_IO
 SCF
K_READDIR_END:
 PUSH AF                        ; its 11H / 12H leave LSX's copy of an entry:
 CALL F_FORGET                  ;  the next name call resolves its folder
 POP AF                         ;  again, and drops it
 POP IX
 POP HL
 POP DE
 POP BC
 RET
; 12H: the list's next entry. Z: found. NZ: no more (NC), or LSX could not
; read the folder (CF: _DBDRV is 0FFH after a read error, the drive after a
; read: as K_LOOKUP).
F_NEXT12:
 LD C,012H
 CALL K_BDOSCALL
 OR A
 RET Z
 LD A,(LSX_DBDRV)
 LD HL,F_LISTDRV
 CP (HL)
 LD A,0FFH
 SCF
 RET NZ
 OR A
 RET

; HL = B characters of a directory entry's name (spaces after): to DE, the
; spaces left out.
F_DIRNAME:
 LD A,(HL)
 CP ' '
 RET Z
 LD (DE),A
 INC HL
 INC DE
 DJNZ F_DIRNAME
 RET

K_CWDDRV:    DB 0                   ; the current folder's drive (0 = A:)
K_CWD:       DS K_PATH_MAX+1        ; its path: "/A/B", "/" the root
F_TGT:       DW 0                   ; K_BDOSCALL: FCB+0EH for name calls (0: LSX's
                                    ;  current folder of the drive)
F_WANTCL:    DW 0                   ; the folder the name calls are in (checked)
F_SRC:       DW 0
F_RESDRV:    DB 0
F_RESCL:     DW 0
F_NPATH:     DS K_PATH_MAX+16       ; (a part past the end, then refused)
F_RCOK:      DB 0                   ; 1: F_RCDRV, F_RCPATH -> F_RCCL kept (F_RESOLVE)
F_RCDRV:     DB 0
F_RCCL:      DW 0
F_RCPATH:    DS K_PATH_MAX+16
F_PBUF:      DS K_PATH_MAX+4
F_PART:      DS 14
F_LISTDRV:   DB 0
F_LISTCL:    DW 0
F_LISTN:     DW 0
F_LISTGO:    DB 0
