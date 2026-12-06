; x1 kernel - calling LSX-Dodgers' BDOS.
;
; The IDE runs with interrupts off. A BDOS call leaves LSX's interrupt set-up
; as it is (I = EEH, IM 2), but LSX may allow interrupts inside (11H, 15H,
; 10H after writing, 5FH): back from it, interrupts go off at once, the keys
; LSX took meanwhile are thrown away (06H, E = 0FFH, until none), and the
; EMM port's address is no longer known (LSX's E: moves it). The call's own
; results (AF, BC, DE, HL) come back as the call left them.

K_BDOSCALL:
 PUSH AF                        ; FCB+0EH-0FH: LSX-Dodgers' "folder's cluster
 PUSH HL                        ;  + 1" for 0FH, 11H, 13H, 16H, 17H (0: the
 LD HL,FCB_RECSIZE              ;  current folder; a found entry leaves the
 ADD HL,DE                      ;  folder it was in there), the record size for
 LD A,C                         ;  26H, 27H (1 byte; LSX's LDFCB.TXT, CSCP)
 CP 026H
 JR Z,K_BDOSCALL_REC1
 CP 027H
 JR Z,K_BDOSCALL_REC1
 CP 00FH
 JR Z,K_BDOSCALL_HERE
 CP 011H
 JR Z,K_BDOSCALL_HERE
 CP 013H
 JR Z,K_BDOSCALL_HERE
 CP 016H
 JR Z,K_BDOSCALL_HERE
 CP 017H
 JR NZ,K_BDOSCALL_GO
K_BDOSCALL_HERE:                ; (the folder F_TGT names; 0 as
 PUSH DE                        ;  before: LSX's current folder)
 LD DE,(F_TGT)
 LD (HL),E
 INC HL
 LD (HL),D
 POP DE
 XOR A                          ; (LSX's search is another's now: a list
 LD (F_LISTGO),A                ;  starts again)
 JR K_BDOSCALL_GO
K_BDOSCALL_REC1:
 LD (HL),1
 INC HL
 LD (HL),0
K_BDOSCALL_GO:
 POP HL
 POP AF
 PUSH IX                        ; (LSX may use IX and IY)
 PUSH IY
 CALL BDOS
 DI
 LD (BD_HL),HL
 PUSH AF
 POP HL
 LD (BD_AF),HL
 LD (BD_BC),BC
 LD (BD_DE),DE
 CALL EM_FORGET
 LD B,16                        ; LSX's type-ahead: at most 16 keys
K_BDOSCALL_KEY:
 PUSH BC
 LD C,6
 LD E,0FFH
 CALL BDOS
 DI
 POP BC
 OR A
 JR Z,K_BDOSCALL_DONE
 DJNZ K_BDOSCALL_KEY
K_BDOSCALL_DONE:
 CALL EM_FORGET
 LD BC,(BD_BC)
 LD DE,(BD_DE)
 LD HL,(BD_AF)
 PUSH HL
 POP AF
 LD HL,(BD_HL)
 POP IY
 POP IX
 RET

BD_AF:       DW 0
BD_BC:       DW 0
BD_DE:       DW 0
BD_HL:       DW 0

; ---- files ---------------------------------------------------
; Four handles, an FCB each (MSX-DOS1's, 37 bytes, as SLANG's liblsx_file).
; Names are NAME.EXT (or X:NAME.EXT) in the home folder; folders in names
; come with the filer. Reads and writes go between the file and
; the storage (E = page, HL = offset, BC = count) through K_XFER, with the
; random block calls and records of 1 byte.

FCB_SIZE        EQU 37
FCB_ATTRMASK    EQU 13              ; LSX's 11H: the attributes it may show (OR E1H)
                                    ;  (CSCP; 0 is files only)
LSX_DBDRV       EQU 0EEA5H            ; LSX-Dodgers 1.62c-1.64's _DBDRV (K_LOOKUP)
DTA_CLUSTER     EQU 27              ; 11H's entry in the DTA: the drive, then the 32-byte
                                    ;  entry (its start cluster at +26)
FCB_RECSIZE     EQU 14
FCB_RANDOM      EQU 33
FCB_SLOT        EQU FCB_SIZE+2      ; F_FCBS: an FCB, then its folder + 1 (as LSX wrote at open)
K_NFILES        EQU 4
FE_NOTFOUND     EQU 0FFH            ; K_FOPEN's errors (A, CF)
FE_BADNAME      EQU 0FEH
FE_NOHANDLE     EQU 0FCH
FE_EXISTS       EQU 012H            ; (18, as the Next's F_OPEN)
FE_MODE         EQU 0FBH            ; not a mode, or writing a file opened to read
FE_IO           EQU 0FFH            ; the BDOS failed (K_FREAD, K_FWRITE, K_FCLOSE)
FU_READ         EQU 1               ; F_USED: open to read
FU_WRITE        EQU 2               ;  open to write
FU_STALE        EQU 3               ;  a write whose close failed: K_FCLOSE may
                                    ;  try again; K_FOPEN takes it when no
                                    ;  handle is free

; HL = name (NUL-terminated), IX = FCB: drive, 8 + 3, upper case; the rest
; 0. CF: not a plain name (a folder, a wildcard, too long, empty).
F_NAME:
 PUSH IX
 POP DE
 PUSH DE
 LD B,FCB_SIZE
F_NAME_CLEAR:
 XOR A
 LD (DE),A
 INC DE
 DJNZ F_NAME_CLEAR
 POP DE
 INC DE
 PUSH DE
 LD B,11
F_NAME_SPACES:
 LD A,' '
 LD (DE),A
 INC DE
 DJNZ F_NAME_SPACES
 POP DE                         ; DE = FCB+1
 INC HL                         ; "X:"?
 LD A,(HL)
 DEC HL
 CP ':'
 JR NZ,F_NAME_PART
 LD A,(HL)
 AND 0DFH
 SUB 'A'-1
 CP 9
 JR NC,F_NAME_BAD
 LD (IX+0),A
 INC HL
 INC HL
F_NAME_PART:
 LD B,8
 CALL F_NAME_CHARS
 RET C
 LD A,(HL)
 OR A
 JR Z,F_NAME_END
 CP '.'
 JR NZ,F_NAME_BAD
 INC HL
 LD A,(HL)                      ; "NAME." is NAME's other spelling: refused
 OR A                           ;  (the filer compares the texts)
 JR Z,F_NAME_BAD
 PUSH IX
 POP DE
 LD A,E
 ADD A,9
 LD E,A
 JR NC,F_NAME_EXT
 INC D
F_NAME_EXT:
 LD B,3
 CALL F_NAME_CHARS
 RET C
 LD A,(HL)
 OR A
 JR NZ,F_NAME_BAD
F_NAME_END:
 LD A,(IX+1)
 CP ' '
 JR Z,F_NAME_BAD                ; no name
 OR A
 RET
F_NAME_BAD:
 SCF
 RET
; up to B characters from HL to DE (upper case) until NUL or '.'
F_NAME_CHARS:
 LD A,(HL)
 OR A
 RET Z
 CP '.'
 RET Z
 CP ' '+1
 JR C,F_NAME_BAD
 CP 05CH
 JR Z,F_NAME_BAD
 CP '/'
 JR Z,F_NAME_BAD
 CP '*'
 JR Z,F_NAME_BAD
 CP '?'
 JR Z,F_NAME_BAD
 CP ':'
 JR Z,F_NAME_BAD
 CP 'a'
 JR C,F_NAME_STORE
 CP 'z'+1
 JR NC,F_NAME_STORE
 SUB 020H
F_NAME_STORE:
 INC B
 DEC B
 JR Z,F_NAME_BAD                ; too long
 LD (DE),A
 INC DE
 INC HL
 DEC B
 JR F_NAME_CHARS

; A = handle -> IX = its FCB (open or not).
F_FCBOF:
 PUSH DE
 PUSH HL
 LD HL,F_FCBS
 LD DE,FCB_SLOT
 OR A
F_FCBOF_NEXT:
 JR Z,F_FCBOF_END
 ADD HL,DE
 DEC A
 JR F_FCBOF_NEXT
F_FCBOF_END:
 PUSH HL
 POP IX
 POP HL
 POP DE
 RET

; A = handle -> HL = its "in use" byte. Keeps BC, DE.
F_USEDOF:
 PUSH DE
 LD E,A
 LD D,0
 LD HL,F_USED
 ADD HL,DE
 POP DE
 RET

; A = handle -> IX = its FCB; CF (A = 0FFH): not an open handle. Keeps BC,
; DE, HL.
F_OPENFCB:
 CP K_NFILES
 JR NC,F_OPENFCB_BAD
 PUSH HL
 PUSH AF
 CALL F_USEDOF
 LD L,(HL)
 POP AF
 INC L
 DEC L
 POP HL
 JR Z,F_OPENFCB_BAD
 CALL F_FCBOF
 OR A
 RET
F_OPENFCB_BAD:
 LD A,0FFH
 SCF
 RET

; HL = name, B = mode (FA_*) -> A = handle; CF: A = FE_*.
K_FOPEN:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 LD A,B
 LD (F_MODE),A
 CP FA_READ                     ; a mode this kernel has, before anything
 JR Z,K_FOPEN_MODEOK
 CP FA_CREATE_TRUNC
 JR Z,K_FOPEN_MODEOK
 CP FA_CREATE_NEW_W
 LD A,FE_MODE
 JP NZ,K_FOPEN_FAIL
K_FOPEN_MODEOK:
 XOR A                          ; a free handle
K_FOPEN_FREE:
 LD (F_HANDLE),A
 PUSH HL
 CALL F_USEDOF
 LD B,(HL)
 POP HL
 INC B
 DEC B
 JR Z,K_FOPEN_GOT
 INC A
 CP K_NFILES
 JR C,K_FOPEN_FREE
 XOR A                          ; none free: a stale one (a write whose close
K_FOPEN_STALE:                  ;  failed) is given up and taken
 LD (F_HANDLE),A
 PUSH HL
 CALL F_USEDOF
 LD B,(HL)
 POP HL
 LD C,A
 LD A,B
 CP FU_STALE
 LD A,C
 JR Z,K_FOPEN_ABANDON
 INC A
 CP K_NFILES
 JR C,K_FOPEN_STALE
 LD A,FE_NOHANDLE
 JP K_FOPEN_FAIL
K_FOPEN_ABANDON:                ; the stale write is given up: the handle is
 PUSH HL                        ;  free before its FCB is made again (a close
 CALL F_USEDOF                  ;  of it says "not open", never another
 LD (HL),0                      ;  file's FCB)
 POP HL
K_FOPEN_GOT:
 CALL F_FCBOF
 CALL F_NAMEAT                  ; (its folder)
 JP C,K_FOPEN_FAIL
 CALL F_SWAPNAME                ; the IDE's own swap file, in use
 LD A,FE_BADNAME
 JP C,K_FOPEN_FAIL
 PUSH IX
 POP DE                         ; DE = FCB
 LD A,(F_MODE)
 CP FA_READ
 JR Z,K_FOPEN_OPEN
 CP FA_CREATE_NEW_W
 JR Z,K_FOPEN_NEW
 JR K_FOPEN_MAKE                 ; FA_CREATE_TRUNC: 16H makes an existing file
                                ;  empty in the one call (no delete first: a
                                ;  failed 16H then leaves it as it was)
K_FOPEN_NEW:                    ; FA_CREATE_NEW_W: there already -> refused.
 CALL F_TARGETED                ;  (a folder named by its path: checked by
 JR NZ,K_FOPEN_NEWHERE          ;  FCB+0EH, any drive)
 LD A,(IX+0)                    ;  16H empties a file that is there, so the
 OR A                           ;  name must be seen to be free in the folder
 JR Z,K_FOPEN_NEWHERE           ;  meant: only in the IDE's folder (the
 DEC A                          ;  current drive's current folder), which is
 LD HL,K_CURDRV                 ;  checked before and after the lookups (LSX
 CP (HL)                        ;  searches the root when it cannot read the
 LD A,FE_MODE                   ;  folder). A lookup that could not
 JP NZ,K_FOPEN_FAIL             ;  read the folder fails
K_FOPEN_NEWHERE:
 CALL F_INFOLDER
 JR C,K_FOPEN_NEWIO
 PUSH IX
 POP DE
 LD C,00FH
 CALL K_LOOKUP
 JR Z,K_FOPEN_THERE
 JR C,K_FOPEN_NEWIO
 CALL F_SEARCHEDHOME
 JR C,K_FOPEN_NEWIO
 PUSH IX
 POP DE
 CALL F_THERE                   ; not opened: any entry of that name?
 LD A,FE_EXISTS
 JP Z,K_FOPEN_FAIL
 JR C,K_FOPEN_NEWIO
 CALL F_SEARCHEDHOME
 JR C,K_FOPEN_NEWIO
 CALL F_INFOLDER
 JR NC,K_FOPEN_MAKE
K_FOPEN_NEWIO:
 LD A,FE_IO
 JP K_FOPEN_FAIL
K_FOPEN_THERE:
 PUSH IX
 POP DE
 LD C,010H
 CALL K_BDOSCALL
 LD A,FE_EXISTS
 JP K_FOPEN_FAIL
K_FOPEN_MAKE:
 PUSH IX                        ; (the FCB again: 13H / 0FH used it)
 CALL F_FCBCLEAR
 POP IX
 LD C,016H
 JR K_FOPEN_CALL
K_FOPEN_OPEN:
 LD C,00FH
K_FOPEN_CALL:
 PUSH IX
 POP DE
 CALL K_BDOSCALL
 OR A
 LD A,FE_NOTFOUND
 JR NZ,K_FOPEN_FAIL
 CALL F_TARGETED                ; a folder named by its path (any drive), or
 JR NZ,K_FOPEN_CHECK            ;  on the IDE's drive: opened or made in the
 CALL F_ONHOMEDRIVE             ;  folder meant? LSX writes where at FCB+0EH:
 JR NZ,K_FOPEN_PLACED           ;  the root, when it could not read the folder
K_FOPEN_CHECK:
 CALL F_SEARCHEDHOME
 JR NC,K_FOPEN_PLACED
 PUSH IX                        ; not: closed and failed (what was made there
 POP DE                         ;  stays: LSX could not read the IDE's
 LD C,010H                      ;  folder, a rare thing)
 CALL K_BDOSCALL
 LD A,FE_IO
 JR K_FOPEN_FAIL
K_FOPEN_PLACED:
 LD A,(IX+FCB_RECSIZE)          ; the folder it is in (F_RELEASE)
 LD (IX+FCB_SIZE),A
 LD A,(IX+FCB_RECSIZE+1)
 LD (IX+FCB_SIZE+1),A
 XOR A                          ; from the start
 LD (IX+FCB_RANDOM),A
 LD (IX+FCB_RANDOM+1),A
 LD (IX+FCB_RANDOM+2),A
 LD (IX+FCB_RANDOM+3),A
 LD A,(F_MODE)                  ; how it is open
 CP FA_READ
 LD A,FU_READ
 JR Z,K_FOPEN_USE
 LD A,FU_WRITE
K_FOPEN_USE:
 PUSH AF
 LD A,(F_HANDLE)
 CALL F_USEDOF
 POP AF
 LD (HL),A
 LD A,(F_HANDLE)
 OR A
 JR K_FOPEN_END
K_FOPEN_FAIL:
 SCF
K_FOPEN_END:
 PUSH AF
 LD HL,0                        ; (F_TGT back to LSX's current folder)
 LD (F_TGT),HL
 POP AF
 POP IX
 POP HL
 POP DE
 POP BC
 RET

; IX = FCB: the fields after the name back to 0 (the sector index FCB+12
; and the current record FCB+32 must be 0 for 0FH / 16H, as liblsx_file).
F_FCBCLEAR:
 LD (IX+12),0
 LD (IX+32),0
 RET

; IX = FCB: the IDE's swap file while it is in use (E:SLANGIDE.SWP, E: given
; or the current drive)? CF: yes. Keeps BC, DE, HL, IX.
F_SWAPNAME:
 LD A,(SW_OWN)
 OR A
 RET Z
 LD A,(IX+0)
 OR A
 JR NZ,F_SWAPNAME_DRIVE
 LD A,(K_CURDRV)
 INC A
F_SWAPNAME_DRIVE:
 CP 5
 JR NZ,F_SWAPNAME_NO
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 POP HL
 INC HL
 LD DE,F_SWAPFCBNAME
 LD B,11
 CALL SW_SAME
 POP HL
 POP DE
 POP BC
 SCF
 RET Z
F_SWAPNAME_NO:
 OR A
 RET
F_SWAPFCBNAME: DB "SLANGIDESWP"

; F_OLDFCB's file (deleted): every handle open on it is freed.
F_RELEASE:
 XOR A
F_RELEASE_NEXT:
 LD (F_HANDLE),A
 CALL F_USEDOF
 LD A,(HL)
 OR A
 JR Z,F_RELEASE_ON
 LD A,(F_HANDLE)
 CALL F_FCBOF                   ; IX = its FCB
 CALL F_SAMEFILE
 JR NZ,F_RELEASE_ON
 LD A,(F_HANDLE)
 CALL F_USEDOF
 LD (HL),0
F_RELEASE_ON:
 LD A,(F_HANDLE)
 INC A
 CP K_NFILES
 JR C,F_RELEASE_NEXT
 RET
; IX = an open file's FCB: the same drive, name and folder (F_WANTCL) as
; F_OLDFCB? Z: yes.
F_SAMEFILE:
 LD A,(IX+0)
 CALL F_DRIVEOF
 LD B,A
 LD A,(F_OLDFCB)
 CALL F_DRIVEOF
 CP B
 RET NZ
 PUSH IX
 POP HL
 INC HL
 LD DE,F_OLDFCB+1
 LD B,11
F_SAMEFILE_CH:
 LD A,(DE)
 CP (HL)
 RET NZ
 INC HL
 INC DE
 DJNZ F_SAMEFILE_CH
 LD L,(IX+FCB_SIZE)
 LD H,(IX+FCB_SIZE+1)
 DEC HL
 LD DE,(F_WANTCL)
 OR A
 SBC HL,DE
 RET
; A = an FCB's drive byte -> A = the drive (1 = A:), the current one for 0.
F_DRIVEOF:
 OR A
 RET NZ
 LD A,(K_CURDRV)
 INC A
 RET

; IX = FCB: on the IDE's drive (no drive, or it named)? Z: yes.
F_ONHOMEDRIVE:
 LD A,(IX+0)
 OR A
 RET Z
 DEC A
 PUSH HL
 LD HL,K_CURDRV
 CP (HL)
 POP HL
 RET


; IX = FCB after a lookup that did not find its name: LSX searched the
; IDE's folder (the folder meant: F_WANTCL)? It writes the folder
; it searched (its cluster + 1, the root 1) at FCB+0EH-0FH, found or not;
; when it cannot read the folder's first sector it searches the root and
; writes 1 (CSCP). CF: not that folder.
F_SEARCHEDHOME:
 LD L,(IX+FCB_RECSIZE)
 LD H,(IX+FCB_RECSIZE+1)
 DEC HL
 LD DE,(F_WANTCL)
 OR A
 SBC HL,DE
 RET Z
 SCF
 RET

; F_TGT not 0 (a folder named by its path)? NZ: yes. Keeps HL.
F_TARGETED:
 PUSH HL
 LD HL,(F_TGT)
 LD A,H
 OR L
 POP HL
 RET
; The current folder still the IDE's (K_INHOME), when the name calls go to
; LSX's current folder (F_TGT 0); a folder named by its path: NC (FCB+0EH
; is checked instead). CF: not.
F_INFOLDER:
 CALL F_TARGETED
 JP Z,K_INHOME
 OR A
 RET

; DE = FCB: is an entry of that name there (11H, any attributes)? As
; K_LOOKUP: Z there, NC not, CF could not tell. LSX's copy of the entry 11H
; found is dropped (5FH): a later open or delete would use it. Keeps DE.
F_THERE:
 PUSH DE
 LD DE,K_XFER
 LD C,01AH
 CALL K_BDOSCALL
 POP DE
 PUSH DE
 LD HL,FCB_ATTRMASK             ; any entry of that name: hidden, system,
 ADD HL,DE                      ;  a folder too
 LD (HL),0FFH
 PUSH HL
 LD C,011H
 CALL K_LOOKUP
 POP HL
 LD (HL),0                      ; (back to 0 before the FCB is used again)
 PUSH AF
 LD BC,0FF5FH
 LD D,0FFH
 CALL K_BDOSCALL
 POP AF
 POP DE
 RET

; DE = FCB, C = 0FH or 11H: a lookup that says whether LSX read the folder.
; LSX answers a read error the same as "not there" (A = 0FFH, every register
; the same). Its work area _DBDRV (LSX_DBDRV) is 0FFH after 5FH and the
; drive (0 = A:) once a sector was read, 0FFH after a read error (slang, from
; LSX-Dodgers' source, and on the emulator). Both are checked each time, so
; an LSX that keeps it elsewhere is "could not tell", never "not there".
; -> A = 0, Z: found. NZ, NC: not there (the folder was read). NZ, CF: could
; not tell.
K_LOOKUP:
 PUSH BC
 PUSH DE
 LD A,(DE)                      ; the drive: the FCB's, or the current one
 DEC A
 JP P,K_LOOKUP_DRV
 LD C,019H
 CALL K_BDOSCALL
K_LOOKUP_DRV:
 LD (K_LKDRV),A
 LD BC,0FF5FH                   ; LSX's buffers dropped: the lookup reads
 LD D,0FFH
 CALL K_BDOSCALL
 LD A,(LSX_DBDRV)
 LD (K_LKPRE),A
 POP DE
 POP BC
 CALL K_BDOSCALL
 OR A
 RET Z                          ; found
 LD A,(K_LKPRE)                 ; 0FFH after 5FH,
 INC A
 JR NZ,K_LOOKUP_UNSURE
 LD A,(K_LKDRV)                 ;  the drive after the lookup
 LD B,A
 LD A,(LSX_DBDRV)
 CP B
 JR NZ,K_LOOKUP_UNSURE
 LD A,0FFH                      ; not there (NZ, NC)
 OR A
 RET
K_LOOKUP_UNSURE:
 LD A,0FFH
 OR A
 SCF
 RET

; A = handle. CF: not open.
K_FCLOSE:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 LD (F_HANDLE),A
 CALL F_OPENFCB
 JR C,K_FCLOSE_END
 PUSH IX
 POP DE
 LD C,010H
 CALL K_BDOSCALL
 LD (F_STATUS),A
 LD A,(F_HANDLE)
 CALL F_USEDOF
 LD A,(F_STATUS)
 OR A
 JR Z,K_FCLOSE_FREE
 LD A,(HL)                      ; not closed: a file open to write keeps its
 CP FU_READ                     ;  handle (try again; stale, so K_FOPEN may
 JR Z,K_FCLOSE_READ             ;  take it back); one open to read has
 LD (HL),FU_STALE               ;  nothing to write back, its handle is freed
 JR K_FCLOSE_FAILED
K_FCLOSE_READ:
 LD (HL),0
K_FCLOSE_FAILED:
 LD A,FE_IO
 SCF
 JR K_FCLOSE_END
K_FCLOSE_FREE:
 LD (HL),0
K_FCLOSE_END:
 POP IX
 POP HL
 POP DE
 POP BC
 RET

; A = handle, BC:DE = position from the start.
K_FSEEK:
 PUSH IX
 CALL F_OPENFCB
 JR C,K_FSEEK_END
 LD (IX+FCB_RANDOM),E
 LD (IX+FCB_RANDOM+1),D
 LD (IX+FCB_RANDOM+2),C
 LD (IX+FCB_RANDOM+3),B
 OR A
K_FSEEK_END:
 POP IX
 RET

; A = handle: nothing to do on LSX (what was written is in place when the
; file is closed).
K_FSYNC:
 PUSH IX
 CALL F_OPENFCB
 POP IX
 RET C
 XOR A
 RET

; A = handle, E = page, HL = offset, BC = count -> BC = bytes moved (fewer
; at the file's end). CF: A = 0FDH (not within the page), 0FFH (not open,
; no such page). Keeps DE, HL.
K_FREAD:
 LD (F_HANDLE),A
 XOR A
 JR F_MOVE
K_FWRITE:
 LD (F_HANDLE),A
 LD A,1
F_MOVE:
 LD (F_WRITING),A
 LD A,E
 LD (F_PAGE),A
 LD (F_OFFSET),HL
 LD (F_LEFT),BC
 PUSH DE
 PUSH HL
 PUSH IX
 LD HL,0
 LD (F_MOVED),HL
 LD A,(F_HANDLE)                ; all checked before the file is touched
 CALL F_OPENFCB
 JP C,F_MOVE_REFUSED
 LD HL,(F_OFFSET)
 CALL EM_RANGE
 JP C,F_MOVE_REFUSED
 LD A,(F_PAGE)                  ; a page of the storage
 LD E,A
 CALL EM_PAGEADDR
 LD A,0FFH
 JP C,F_MOVE_REFUSED
 LD A,(F_WRITING)               ; writing: only a file open to write
 OR A
 JR Z,F_MOVE_MODEOK
 LD A,(F_HANDLE)
 CALL F_USEDOF
 LD A,(HL)
 CP FU_WRITE
 LD A,FE_MODE
 JP NZ,F_MOVE_REFUSED
F_MOVE_MODEOK:
 LD A,(F_HANDLE)
 CALL F_OPENFCB
 LD DE,K_XFER                   ; the BDOS's records go through K_XFER
 LD C,01AH
 CALL K_BDOSCALL
F_MOVE_NEXT:
 LD HL,(F_LEFT)
 LD A,H
 OR L
 JP Z,F_MOVE_OK
 LD BC,K_XFER_SIZE              ; this time: K_XFER_SIZE or what is left
 OR A
 SBC HL,BC
 JR NC,F_MOVE_CHUNK
 LD BC,(F_LEFT)
F_MOVE_CHUNK:
 LD (F_CHUNK),BC
 LD A,(F_WRITING)
 OR A
 LD C,027H                      ; read
 JR Z,F_MOVE_BLOCK
 LD A,(F_PAGE)                  ; write: the storage to K_XFER first
 LD HL,(F_OFFSET)
 LD DE,K_XFER
 LD BC,(F_CHUNK)
 CALL K_SREAD
 JP C,F_MOVE_IO
 LD C,026H
F_MOVE_BLOCK:
 PUSH IX
 POP DE
 LD HL,(F_CHUNK)
 CALL K_BDOSCALL                ; HL = records (bytes) done, A = 0 all, 1 fewer
 LD (F_STATUS),A
 CP 2                           ; the BDOS failed: K_XFER and HL are not used
 JP NC,F_MOVE_IO
 LD A,(F_CHUNK+1)               ; (never more than asked)
 CP H
 JR C,F_MOVE_CLAMP
 JR NZ,F_MOVE_GOTOK
 LD A,(F_CHUNK)
 CP L
 JR NC,F_MOVE_GOTOK
F_MOVE_CLAMP:
 LD HL,(F_CHUNK)
F_MOVE_GOTOK:
 LD (F_GOT),HL
 LD A,H
 OR L
 JR Z,F_MOVE_STATUS
 LD A,(F_WRITING)
 OR A
 JR NZ,F_MOVE_COUNT
 LD A,(F_PAGE)                  ; read: K_XFER to the storage
 LD HL,(F_OFFSET)
 LD DE,K_XFER
 LD BC,(F_GOT)
 CALL K_SWRITE
 JP C,F_MOVE_IO
F_MOVE_COUNT:                   ; what was done counts, even when it is short
 LD BC,(F_GOT)
 LD HL,(F_MOVED)
 ADD HL,BC
 LD (F_MOVED),HL
 LD HL,(F_OFFSET)
 ADD HL,BC
 LD (F_OFFSET),HL
 LD HL,(F_LEFT)
 OR A
 SBC HL,BC
 LD (F_LEFT),HL
F_MOVE_STATUS:
 LD A,(F_STATUS)
 OR A
 JP Z,F_MOVE_NEXT               ; all of it: go on
 CP 2
 JR NC,F_MOVE_IO                ; the BDOS failed
 LD A,(F_WRITING)               ; fewer: the file's end when reading,
 OR A                           ;  a failure (the disk full) when writing
 JR NZ,F_MOVE_IO
F_MOVE_OK:
 LD BC,(F_MOVED)
 OR A
 JR F_MOVE_END
F_MOVE_REFUSED:                 ; A = the error; nothing moved
 LD BC,0
 SCF
 JR F_MOVE_END
F_MOVE_IO:                      ; BC = what was moved (committed) before it
 LD BC,(F_MOVED)
 LD A,FE_IO
 SCF
F_MOVE_END:
 POP IX
 POP HL
 POP DE
 RET

; ---- delete and rename ----------------------------------------------
; Only in the IDE's folder (the current drive's current folder; another
; drive: FE_MODE), as FA_CREATE_NEW_W. LSX's 13H and 17H act on its copy of
; the entry an 11H found until 5FH, and LSX answers a read error like "not
; there" and may search the root instead of the folder (docs/x1.md): the
; name is found in the IDE's folder (11H, LSX writes the folder it searched
; at FCB+0EH), the copy dropped (5FH), then 13H / 17H by the name, 5FH, and
; the folder checked again (after: told, not undone). CF and A on error:
; FE_NOTFOUND (not there), FE_EXISTS (rename: the new name is there),
; FE_BADNAME, FE_MODE, FE_IO.

; HL = name.
K_FUNLINK:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 LD IX,F_OLDFCB
 CALL F_HEREFCB                 ; HL -> F_OLDFCB, the IDE's folder now
 JP C,F_CHANGE_END
 CALL F_HEREOLD                 ; and the name there
 JP C,F_CHANGE_END
 CALL F_FORGETDIR
 LD C,013H
 JP F_CHANGE_DO

; HL = old name, DE = new name.
K_FRENAME:
 PUSH BC
 PUSH DE
 PUSH HL
 PUSH IX
 PUSH HL
 EX DE,HL
 LD IX,F_NEWFCB
 CALL F_HEREFCB                 ; the new name first
 POP HL
 JP C,F_CHANGE_END
 LD A,(F_NEWFCB)                ; (its drive and folder)
 CALL F_DRIVEOF
 LD (F_NEWDRV),A
 LD DE,(F_WANTCL)
 LD (F_NEWCL),DE
 LD IX,F_OLDFCB
 CALL F_HEREFCB
 JP C,F_CHANGE_END
 LD HL,(F_NEWCL)                ; both in one folder: LSX's 17H renames in
 LD DE,(F_WANTCL)               ;  the old name's folder only (CSCP);
 OR A                           ;  the filer copies to another
 SBC HL,DE
 LD A,FE_MODE
 JP NZ,F_CHANGE_FAIL
 LD A,(F_OLDFCB)
 CALL F_DRIVEOF
 LD HL,F_NEWDRV
 CP (HL)
 LD A,FE_MODE
 JP NZ,F_CHANGE_FAIL
 LD DE,F_NEWFCB                 ; the new name: not there, for certain
 LD C,00FH                      ;  (LSX read the folder, and it was the
 CALL K_LOOKUP                  ;  IDE's)
 JP Z,F_RENAME_OPENED
 JP C,F_CHANGE_IO
 LD IX,F_NEWFCB
 CALL F_SEARCHEDHOME
 JP C,F_CHANGE_IO
 LD DE,F_NEWFCB
 CALL F_THERE
 LD A,FE_EXISTS
 JP Z,F_CHANGE_FAIL
 JP C,F_CHANGE_IO
 CALL F_SEARCHEDHOME
 JP C,F_CHANGE_IO
 CALL F_HEREOLD
 JP C,F_CHANGE_END
 CALL F_FORGETDIR
 LD HL,F_NEWFCB+1               ; the new name into the old FCB's second
 LD DE,F_OLDFCB+17              ;  half; its drive as the old one's (LSX
 LD BC,11                       ;  compares with its copy: slang)
 LDIR
 LD A,(F_OLDFCB)
 LD (F_OLDFCB+16),A
 LD HL,(F_TGT)                  ; and its folder: LSX looks for the new name
 LD (F_OLDFCB+30),HL            ;  with FCB+16 as an FCB (NAME), in the folder
 LD C,017H                      ;  its +14-15 name (0: LSX's current one)
F_CHANGE_DO:                    ; C = 13H / 17H on F_OLDFCB
 LD A,C
 LD (F_CHANGEFN),A
 PUSH BC
 LD BC,0FF5FH                   ; LSX's copy of an entry: dropped
 LD D,0FFH
 CALL K_BDOSCALL
 POP BC
 LD DE,F_OLDFCB
 CALL K_BDOSCALL
 PUSH AF
 LD BC,0FF5FH                   ; written out
 LD D,0FFH
 CALL K_BDOSCALL
 POP AF
 OR A
 JP NZ,F_CHANGE_IO
 LD IX,F_OLDFCB                 ; LSX made it in the folder meant (it writes
 CALL F_SEARCHEDHOME            ;  the folder at FCB+0EH; the root when it
 JP C,F_CHANGE_IO               ;  could not read it)
 ; LSX says done. The folder meant is read again: deleted, the old name
 ; is not there; renamed, the new name is. A check that cannot read the
 ; folder (or that LSX made in another) is not a failure (the
 ; change was made where it was meant)
 LD A,(F_CHANGEFN)
 CP 017H
 LD IX,F_OLDFCB
 JR NZ,F_CHANGE_CHECK
 LD IX,F_NEWFCB
F_CHANGE_CHECK:
 PUSH IX
 POP DE
 CALL F_THERE
 JP C,F_CHANGE_DONE
 LD B,A                         ; (0: there)
 CALL F_SEARCHEDHOME
 JP C,F_CHANGE_DONE
 LD A,(F_CHANGEFN)
 CP 017H
 LD A,B
 JR Z,F_CHANGE_SEEN
 CPL                            ; deleted: not there is right
F_CHANGE_SEEN:
 OR A
 JP NZ,F_CHANGE_IO
F_CHANGE_DONE:
 LD A,(F_CHANGEFN)              ; deleted: a handle the name still had (a
 CP 013H                        ;  write whose close failed: K_FCLOSE keeps
 CALL Z,F_RELEASE               ;  it) is freed: the file is gone
 XOR A
 JP F_CHANGE_END
F_RENAME_OPENED:                ; (0FH opened it: closed again)
 LD DE,F_NEWFCB
 LD C,010H
 CALL K_BDOSCALL
 LD A,FE_EXISTS
 JP F_CHANGE_FAIL
F_CHANGE_IO:
 LD A,FE_IO
F_CHANGE_FAIL:
 SCF
F_CHANGE_END:
 PUSH AF
 LD HL,0                        ; (F_TGT back to LSX's current folder)
 LD (F_TGT),HL
 POP AF
 POP IX
 POP HL
 POP DE
 POP BC
 RET

; HL = name, IX = FCB: the FCB made; a plain name on the current drive (or
; it named), not the swap file in use; the current folder is the IDE's.
; CF and A on error.
F_HEREFCB:
 CALL F_NAMEAT                  ; (its folder)
 RET C
 CALL F_SWAPNAME
 LD A,FE_BADNAME
 RET C
 CALL F_TARGETED                ; a folder named by its path: any drive,
 RET NZ                         ;  checked by FCB+0EH (NC)
 LD A,(IX+0)
 OR A
 JR Z,F_HEREFCB_DRIVE
 DEC A
 LD HL,K_CURDRV
 CP (HL)
 LD A,FE_MODE
 SCF
 RET NZ
F_HEREFCB_DRIVE:
 CALL K_INHOME
 LD A,FE_IO
 RET
; F_OLDFCB's name is in the IDE's folder: 11H (any attributes) finds it,
; and the folder LSX searched (FCB+0EH - 1) is the IDE's. CF and A: not.
F_HEREOLD:
 LD DE,F_OLDFCB
 CALL F_THERE
 LD A,FE_NOTFOUND
 JR NZ,F_HEREOLD_NOT
 LD HL,(F_OLDFCB+FCB_RECSIZE)
 DEC HL
 LD DE,(F_WANTCL)
 OR A
 SBC HL,DE
 RET Z
 LD A,FE_IO
 SCF
 RET
; The entry F_HEREOLD found (the DTA) a folder: what is kept of folders is
; forgotten before it is renamed or deleted (a file's change keeps
; it: a save changes names 3 times in one folder). Keeps all but A and F.
F_FORGETDIR:
 LD A,(K_XFER+12)
 AND 010H
 RET Z
 JP F_FORGET
F_HEREOLD_NOT:                  ; not there (NC), or could not tell (CF)
 CCF
 RET C
 LD A,FE_IO
 SCF
 RET
F_CHANGEFN:  DB 0
F_NEWDRV:    DB 0
F_NEWCL:     DW 0
F_OLDFCB:    DS FCB_SIZE
F_NEWFCB:    DS FCB_SIZE

; ---- the filer's current folder (K_GETCWD; K_CHDIR, K_OPENDIR, K_READDIR in
; FOLDER.ASM) -------------------------------------------------------

; E = page, HL = offset in it: the IDE's folder there ("/A/B", as the Next's
; F_GETCWD). -> A = the drive's letter.
K_GETCWD:
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,E
 LD (F_CWDPG),A
 LD (F_CWDAT),HL
 LD HL,K_CWD                    ; the current folder ("/A/B") into K_XFER
 LD DE,K_XFER
 LD BC,0
K_GETCWD_CH:
 LD A,(HL)
 CP 05CH
 JR NZ,K_GETCWD_PUT
 LD A,'/'
K_GETCWD_PUT:
 LD (DE),A
 INC HL
 INC DE
 INC BC
 OR A
 JR NZ,K_GETCWD_CH
 LD A,(F_CWDPG)                 ; BC = its bytes, the NUL too
 LD HL,(F_CWDAT)
 LD DE,K_XFER
 CALL K_SWRITE
 POP HL
 POP DE
 POP BC
 RET C
 LD A,(K_CWDDRV)
 ADD A,'A'
 OR A
 RET
F_CWDPG:     DB 0
F_CWDAT:     DW 0

; ---- the home folder ----------
; The command line (0080H), or \SLANGIDE on the current drive: "X:" selects
; the drive (0EH; the drive LSX had comes back at the end), "\" starts at
; the root, the parts are \ or / apart. Each part is looked for as a folder
; (11H, attribute 10H) before 5AH moves there, because 5AH answers 0 also
; for a folder that is not there. 5FH at the end: LSX keeps the last 11H's
; entry, which a later open or delete would use instead of the disk's.
; CF: DE = message for K_ABORT.
K_HOME:
 LD C,019H
 CALL K_BDOSCALL
 LD (K_DRIVE0),A
 LD (K_CURDRV),A
 LD HL,K_STAGE
 SET KS_DRIVE,(HL)
 LD HL,CMDLINE+1                ; the command line, without spaces before
 LD A,(CMDLINE)
 LD B,A
 LD DE,K_PATH
 LD C,0                         ; characters copied
K_HOME_SKIP:
 LD A,B
 OR A
 JR Z,K_HOME_COPIED
 LD A,(HL)
 CP ' '
 JR NZ,K_HOME_COPY
 INC HL
 DEC B
 JR K_HOME_SKIP
K_HOME_COPY:
 LD A,(HL)
 CP ' '+1
 JR C,K_HOME_COPIED
 LD (DE),A
 INC HL
 INC DE
 INC C
 LD A,C
 CP K_PATH_MAX
 JP NC,K_HOME_BAD
 DJNZ K_HOME_COPY
K_HOME_COPIED:
 XOR A
 LD (DE),A
 LD A,C
 OR A
 JR NZ,K_HOME_PATH
 LD HL,K_HOME_DEFAULT
 LD DE,K_PATH
 LD BC,K_HOME_DEFAULT_LEN
 LDIR
K_HOME_PATH:
 LD HL,K_PATH
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'
 JR NZ,K_HOME_ROOT
 LD A,(HL)
 AND 0DFH
 SUB 'A'
 CP 8
 JP NC,K_HOME_BAD
 LD E,A
 PUSH AF
 PUSH HL
 LD C,00EH
 CALL K_BDOSCALL
 LD C,019H                      ; did LSX take it? (no such drive: it keeps its
 CALL K_BDOSCALL                ;  own)
 POP HL
 POP BC                         ; B = the drive asked for
 CP B
 JP NZ,K_HOME_BAD
 LD (K_CURDRV),A
 INC HL
 INC HL
; The folder is reached twice, and both must be the same folder (the start
; cluster of its "."): once by its absolute path in one 5AH (\A\B: LSX takes
; a named absolute path even right after a COM starts), and once from the
; root (K_TOROOT) a part at a time, each step checked. LSX searches the root
; when it cannot read the current folder's first sector, so a lookup alone
; cannot say where it looked. The path is always from the root, and
; it names a folder (the root is not the IDE's folder).
K_HOME_ROOT:
 LD (K_PATHREST),HL
 LD DE,K_ABS                    ; K_ABS = "\" and the parts (capitals), "\" between
 LD C,0
K_HOME_ABS_NEXT:
 LD A,(HL)
 OR A
 JR Z,K_HOME_ABS_END
 INC HL
 CP 05CH
 JR Z,K_HOME_ABS_NEXT
 CP '/'
 JR Z,K_HOME_ABS_NEXT
 DEC HL
 LD A,05CH                      ; a part
 LD (DE),A
 INC DE
 INC C
K_HOME_ABS_CH:
 LD A,(HL)
 OR A
 JR Z,K_HOME_ABS_NEXT
 CP 05CH
 JR Z,K_HOME_ABS_NEXT
 CP '/'
 JR Z,K_HOME_ABS_NEXT
 CP ':'                         ; a drive only at the start
 JP Z,K_HOME_BAD
 CP 'a'
 JR C,K_HOME_ABS_PUT
 CP 'z'+1
 JR NC,K_HOME_ABS_PUT
 SUB 020H
K_HOME_ABS_PUT:
 LD (DE),A
 INC DE
 INC HL
 JR K_HOME_ABS_CH
K_HOME_ABS_END:
 XOR A
 LD (DE),A
 OR C
 JP Z,K_HOME_BAD                ; no part: the root
 EX DE,HL                       ; at most K_HOME_MAX characters (the
 LD DE,K_ABS+K_HOME_MAX+1       ;  editor's paths)
 OR A
 SBC HL,DE
 JP NC,K_HOME_BAD
 LD DE,K_ABS
 LD C,05AH
 CALL K_BDOSCALL
 OR A
 JP NZ,K_HOME_BAD
 CALL K_HERE                 ; where it went
 JP NZ,K_HOME_BAD
 LD (K_ABSCL),HL
 CALL K_TOROOT                  ; and again from the root
 JP C,K_HOME_BAD
 LD HL,0
 LD (K_PARENTCL),HL
 LD HL,(K_PATHREST)
K_HOME_PART:
 LD A,(HL)
 OR A
 JP Z,K_HOME_DONE
 LD DE,K_COMP                   ; one part into K_COMP
 LD B,13
K_HOME_PARTCH:
 LD A,(HL)
 OR A
 JR Z,K_HOME_PARTEND
 CP ':'                         ; a drive only at the start
 JP Z,K_HOME_BAD
 INC HL
 CP 05CH
 JR Z,K_HOME_PARTEND
 CP '/'
 JR Z,K_HOME_PARTEND
 LD (DE),A
 INC DE
 DJNZ K_HOME_PARTCH
 JR K_HOME_BAD
K_HOME_PARTEND:
 XOR A
 LD (DE),A
 LD A,(K_COMP)
 OR A
 JR Z,K_HOME_PART               ; (\ twice, or one at the end)
 PUSH HL
 LD HL,K_COMP
 LD IX,K_FCBTMP
 CALL F_NAME
 JR C,K_HOME_POPBAD
 LD (IX+FCB_ATTRMASK),010H      ; 11H: folders too (LSX skips entries whose
                                ;  attributes are not in FCB+0DH OR E1H)
 LD DE,K_XFER
 LD C,01AH
 CALL K_BDOSCALL
 LD DE,K_FCBTMP
 LD C,011H
 CALL K_BDOSCALL
 OR A
 JR NZ,K_HOME_POPBAD
 LD A,(K_XFER+12)
 AND 010H
 JR Z,K_HOME_POPBAD             ; a file, not a folder
 LD HL,(K_FCBTMP+FCB_RECSIZE)   ; found in the folder meant: LSX wrote the
 DEC HL                         ;  cluster + 1 of the folder it searched there
 LD DE,(K_PARENTCL)             ;  (the root: 1). Not so when it searched the
 OR A                           ;  root for a folder it could not read, or
 SBC HL,DE                      ;  the climb ended short of the root
 JR NZ,K_HOME_POPBAD
 LD HL,(K_XFER+DTA_CLUSTER)     ; the folder's start cluster
 LD (K_WANTCL),HL
 LD DE,K_COMP
 LD C,05AH
 CALL K_BDOSCALL
 OR A
 JR NZ,K_HOME_POPBAD
 CALL K_HERE                 ; moved into it: LSX is in that cluster
 JR NZ,K_HOME_POPBAD
 LD DE,(K_WANTCL)
 SBC HL,DE                      ; (NC from K_DOTCL)
 JR NZ,K_HOME_POPBAD
 LD (K_PARENTCL),DE             ; the next part is looked up in this one
 POP HL
 JP K_HOME_PART
K_HOME_POPBAD:
 POP HL
K_HOME_BAD:
 CALL K_HOME_FLUSH
 LD DE,K_MSG_NOHOME
 SCF
 RET
K_HOME_DONE:                    ; the same folder both ways
 LD HL,(K_WANTCL)
 LD DE,(K_ABSCL)
 OR A
 SBC HL,DE
 JR NZ,K_HOME_BAD
 ADD HL,DE
 LD (K_HOMECL),HL
 CALL K_HOME_FLUSH
 CALL F_CWDHOME                 ; the editor's current folder: it
 OR A
 RET

; Is the current folder (of the current drive, the home drive) still the
; IDE's folder? Its "." has K_HOMECL. CF: not, or could not tell.
K_INHOME:
 CALL K_HERE
 SCF
 RET NZ
 LD DE,(K_HOMECL)
 OR A
 SBC HL,DE
 RET Z
 SCF
 RET
; After a run (K_RETURN): the drive and the folder the IDE had (a program
; may change both: 0EH, 5AH), checked as K_INHOME checks. Not there: the IDE
; cannot go on (K_ABORT).
K_REHOME:
 LD A,(K_CURDRV)
 LD E,A
 LD C,00EH
 CALL K_BDOSCALL
 LD C,019H                      ; did LSX take it? (as K_HOME)
 CALL K_BDOSCALL
 LD HL,K_CURDRV
 CP (HL)
 JR NZ,K_REHOME_BAD
 LD DE,K_ABS
 LD C,05AH
 CALL K_BDOSCALL
 CALL K_HOME_FLUSH
 CALL K_INHOME
 RET NC
K_REHOME_BAD:
 LD DE,K_MSG_NOHOME
 JP K_ABORT
K_HOME_FLUSH:
 LD BC,0FF5FH
 LD D,0FFH
 JP K_BDOSCALL

; To the current drive's root by "..": right after a COM starts, LSX's 5AH
; to the root ("\") does not move (it looks at a flag a named folder sets;
; CSCP), ".." does. A folder that is not the root has "." and ".."
; (11H, attribute 10H); their start clusters are the folder's and its
; parent's (0: the root). Each step up is checked: "." where it went is the
; cluster ".." named. The root is where the folder was read and has no "."
; (K_LOOKUP: LSX answers a read error like "not there"). CF: a step failed,
; it could not tell, or 16 steps.
K_TOROOT:
 LD B,16
K_TOROOT_NEXT:
 PUSH BC
 CALL K_HERE
 POP BC
 RET NZ                         ; the root (NC), or could not tell (CF)
 PUSH BC
 LD DE,K_FCBDOTDOT              ; the parent's cluster
 CALL K_DOTCL
 JR NZ,K_TOROOT_FAIL
 LD (K_WANTCL),HL
 LD DE,K_DOTDOT
 LD C,05AH
 CALL K_BDOSCALL
 OR A
 JR NZ,K_TOROOT_FAIL
 LD HL,(K_WANTCL)
 LD A,H
 OR L
 JR Z,K_TOROOT_ATROOT
 CALL K_HERE                 ; up one: LSX is in the parent's cluster
 JR NZ,K_TOROOT_FAIL
 LD DE,(K_WANTCL)
 SBC HL,DE
 JR NZ,K_TOROOT_FAIL
 POP BC
 DJNZ K_TOROOT_NEXT
 SCF
 RET
K_TOROOT_ATROOT:                ; the parent was the root: no "." now (NC)
 CALL K_HERE
 POP BC
 RET NZ                         ; (NC, or CF: could not tell)
 SCF
 RET
K_TOROOT_FAIL:
 POP BC
 SCF
 RET

; Where is the current folder? 11H of "." (K_LOOKUP). Z: found (not the
; root), HL = the folder's cluster: from FCB+0EH-0FH, which LSX sets to the
; cluster + 1 of the folder it searched. Not the "." entry's own cluster:
; LSX's MKDIR.COM writes FFDFH there (CSCP). NZ, NC: no "."
; (the root). NZ, CF: could not tell.
K_HERE:
 LD DE,K_FCBDOT
 CALL K_DOTCL
 LD HL,(K_FCBDOT+FCB_RECSIZE)
 DEC HL
 RET

; DE = an FCB of "." or "..": 11H (K_LOOKUP). Z: found, HL = the start
; cluster in its entry (right for "..": the parent's, 0 the root). NZ, NC:
; not there. NZ, CF: could not tell.
K_DOTCL:
 PUSH DE
 LD DE,K_XFER
 LD C,01AH
 CALL K_BDOSCALL
 POP DE
 LD C,011H
 CALL K_LOOKUP
 LD HL,(K_XFER+DTA_CLUSTER)
 PUSH AF
 PUSH HL
 LD BC,0FF5FH                   ; (LSX's copy of the entry: dropped)
 LD D,0FFH
 CALL K_BDOSCALL
 POP HL
 POP AF
 RET
K_FCBDOT:    DB 0,".          ",0,010H   ; "." of this folder, folders only
             DS FCB_SIZE-14
K_FCBDOTDOT: DB 0,"..         ",0,010H   ; ".." of this folder
             DS FCB_SIZE-14
K_WANTCL:    DW 0
K_ABSCL:     DW 0
K_PARENTCL:  DW 0
K_HOMECL:    DW 0
K_PATHREST:  DW 0
K_ABS:       DS K_PATH_MAX+3
K_LKDRV:     DB 0
K_LKPRE:     DB 0
K_DOTDOT:    DB "..",0

; The end: the drive LSX had.
K_DRIVEBACK:
 LD A,(K_STAGE)
 BIT KS_DRIVE,A
 RET Z
 LD A,(K_DRIVE0)
 LD E,A
 LD C,00EH
 JP K_BDOSCALL

K_HOME_DEFAULT: DB 05CH,"SLANGIDE",0
K_HOME_DEFAULT_LEN EQU $-K_HOME_DEFAULT
K_PATH_MAX      EQU 63
K_HOME_MAX      EQU 48              ; the folder's path ("\A\B"): the editor's
                                    ;  paths are "X:", it, "/" and an 8.3 name
                                    ;  in E_PATHMAX (63): 63 - 2 - 1 - 12
K_PATH:      DS K_PATH_MAX+1
K_COMP:      DS 14
K_FCBTMP:    DS FCB_SIZE
K_DRIVE0:    DB 0
K_CURDRV:    DB 0                   ; the current drive while the IDE runs (0 = A)

F_HANDLE:    DB 0
F_MODE:      DB 0
F_WRITING:   DB 0
F_PAGE:      DB 0
F_OFFSET:    DW 0
F_LEFT:      DW 0
F_CHUNK:     DW 0
F_GOT:       DW 0
F_STATUS:    DB 0
F_MOVED:     DW 0
F_USED:      DS K_NFILES
F_FCBS:      DS K_NFILES*FCB_SLOT
