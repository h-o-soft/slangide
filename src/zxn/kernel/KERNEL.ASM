; SLANG IDE for ZX Spectrum Next - kernel K
;
; Runs at 6000-7FFF (MMU3) while the IDE is active. Components (8000H, MMU4)
; reach it only through the jump table below. All NextZXOS calls go through
; the gate (layout.inc GATE_CALL) with the host map; see docs/memory-map.md.
; The IDE runs with interrupts disabled; the keyboard is polled. User programs
; are run and returned from by RUN.ASM; autosave and session records live in
; SESSION.ASM (docs/memory-map.md).

 INCLUDE "layout.inc"

 ORG K_BASE
 JP K_COLD              ; 6000 entry from the boot loader
 JP K_PUTC              ; 6003 A = character (13 = new line)
 JP K_PUTS              ; 6006 HL = NUL-terminated string
 JP K_LOCATE            ; 6009 H = row, L = column
 JP K_CLS               ; 600C
 JP K_GETKEY            ; 600F -> A = key (upper case letter, digit, 13, 32)
 JP K_FOPEN             ; 6012 HL = name, B = mode -> A = handle, CF = error
 JP K_FCLOSE            ; 6015 A = handle
 JP K_FREAD             ; 6018 A = handle, E = page, HL = offset, BC = count
 JP K_FWRITE            ; 601B same as K_FREAD -> BC = bytes moved
 JP K_FSEEK             ; 601E A = handle, BC:DE = position from start
 JP K_FUNLINK           ; 6021 HL = name
 JP K_PAGEFILL          ; 6024 E = page, A = value
 JP K_RUNCOMP           ; 6027 A = component, B = method (never returns)
 JP K_EXIT              ; 602A never returns
 JP K_FRAMES            ; 602D -> HL = frames counted in timed calls
 JP K_SETSPEED          ; 6030 A = 0..3 (3.5/7/14/28MHz)
 JP K_PUTDEC            ; 6033 HL = unsigned value
 JP K_TIMED             ; 6036 A = 0 / 1
 JP K_GETSPEED          ; 6039 -> A
 JP K_REFRESH           ; 603C -> A = 50 or 60
 JP K_LASTMETHOD        ; 603F -> A = method used for the running component
 JP K_FRAMESRESET       ; 6042
 JP K_LOADFRAMES        ; 6045 -> HL = frames of the last file-method load
 JP K_RUNUSER           ; 6048 HL = raw binary name; returns only on failure
 JP K_RETURN            ; 604B from the reserved area (K_RETURN_VEC)
 JP K_LASTRUN           ; 604E -> HL = run result block (K_RUNINFO)
 JP K_TEXTCOPY          ; 6051 DE = dest, BC = max -> BC = copied, HL = length
 JP K_SESSION           ; 6054 -> HL = session record, A = 1 when valid
 JP K_PHYS              ; 6057 E = logical page -> A = physical page
 JP K_TEXTLOAD          ; 605A HL = file name -> CF on error (text emptied)
 JP K_RUNIMAGE          ; 605D HL = entry, DE = stack guard; returns on failure
 DS K_BASE+060H-$
 DB "SLK0"              ; 6060 magic checked by the boot loader
 JP K_FSYNC             ; 6064 A = handle: F_SYNC (before closing a written file)
 JP K_IDEBLOCK          ; 6067 -> HL = IDE hand-over block (IDE_*)
 JP K_SHOWUSER          ; 606A show the screen the last run left, until a key
 JP K_SETTEXTLEN        ; 606D HL = text length (the text is from PG_TEXT on)
 JP K_FRENAME           ; 6070 HL = old name, DE = new name -> CF on error
 JP K_OPENDIR           ; 6073 HL = folder, B = mode, C = sort/filter -> A = handle
 JP K_READDIR           ; 6076 A = handle, E = page, HL = offset -> A = 0 / 1
 JP K_CHDIR             ; 6079 HL = path (X:... also makes X the current drive)
 JP K_GETCWD            ; 607C E = page, HL = offset -> the folder there, A = drive
 JP K_BANK              ; 607F L = IDE_BANK reason, E = page -> CF=1, E; CF=0, A = error
 JP K_SETRAW            ; 6082 E = physical page: PG_RAW is that page from now on
 JP K_WIDE_TAKE         ; 6085 #MODULE: pages 56-185 reserved and kept (CF: not all; then K_WIDEFREE)
 JP K_WIDE_FREE         ; 6088 #MODULE: and given back (none held: nothing)
; Both hosts' entries (src/kapi.inc). The zxn components still use their
; own windows, keys and tilemap (src/zxn/host): the storage entries and
; K_SCANKEY are for the x1 host and say "not here" on the Next for now.
 JP K_UNSUPPORTED ; 608B K_SCANKEY
 JP K_HOSTINFO    ; 608E K_HOSTINFO
 JP K_UNSUPPORTED ; 6091 K_SREAD
 JP K_UNSUPPORTED ; 6094 K_SWRITE
 JP K_UNSUPPORTED ; 6097 K_SPEEK
 JP K_UNSUPPORTED ; 609A K_SPOKE
 JP K_UNSUPPORTED ; 609D K_SPEEKW
 JP K_UNSUPPORTED ; 60A0 K_SPOKEW
 JP K_UNSUPPORTED ; 60A3 K_SCOPY
 JP K_UNSUPPORTED ; 60A6 K_SMAP
 JP K_UNSUPPORTED ; 60A9 K_SFLUSH
 JP K_PRESENT     ; 60AC K_PRESENT
 JP K_SCRADDR     ; 60AF K_SCRADDR

; Not here: CF = 1, A = 0FFH.
K_UNSUPPORTED:
 LD A,0FFH
 SCF
 RET

; Nothing to show: the editor writes the tilemap itself.
K_PRESENT:
 OR A
 RET

; A = row -> HL = TM_MAP + row * 160 (as the editor's E_ROWADDR). Keeps BC, DE.
K_SCRADDR:
 PUSH DE
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE
 ADD HL,HL
 LD DE,TM_MAP
 ADD HL,DE
 POP DE
 RET

K_HOSTINFO:
 LD HL,K_HOSTFACTS
 RET
K_HOSTFACTS:
 DB 0,TM_COLS,TM_ROWS,3          ; HI_*: zxn, 80 x 24, folders and long names

; ---------------------------------------------------------------------------
K_COLD:
 DI
 LD SP,K_STACK_TOP
 XOR A
 LD (K_TIMEDFLAG),A
 LD (K_LASTM),A
 LD (K_RUNNING),A
 LD A,0FFH
 LD (K_RUNINFO),A       ; no run yet
 CALL K_CRC_INIT
 CALL K_TEXT_INIT
 CALL CON_INIT
 LD HL,K_TITLE
 CALL K_PUTS
 LD HL,K_DIRNAME        ; autosaves and records go here: make the folder
 CALL K_FMKDIR          ; (already there, or failing: a run says so later)
 CALL K_SESS_LOAD
 CALL K_RECOVER
 LD A,(K_IDE+IDE_HOME)
 LD B,METHOD_BANK
 JP K_RUNCOMP

K_TITLE: DB "SLANG IDE "
 INCLUDE "version.inc"
 DB " for ZX Spectrum Next",13,0
K_DIRNAME: DB "C:/SLANGIDE",0

; ---------------------------------------------------------------------------
; Gate helpers. K_GATE_OPEN maps the gate page at MMU4 (saving the previous
; page); K_GATE_CLOSE restores it. Both keep all registers and flags.
; ---------------------------------------------------------------------------
K_GATE_OPEN:
 PUSH AF
 PUSH DE
 LD A,054H
 CALL NR_RD
 LD (K_SAVE54),A
 LD A,(KD_GATEPAGE)
 LD E,A
 LD A,054H
 CALL NR_WR
 POP DE
 POP AF
 RET
K_GATE_CLOSE:
 PUSH AF
 PUSH DE
 LD A,(K_SAVE54)
 LD E,A
 LD A,054H
 CALL NR_WR
 POP DE
 POP AF
 RET

; A = hook. GA_* must already be filled (gate open). Returns with GA_* holding
; the results and AF = the host AF.
K_GATECALL:
 LD (GA_HOOK),A
 LD A,(K_TIMEDFLAG)
 LD (GA_TIMED),A
 CALL GATE_CALL
 LD HL,(GA_AF)
 PUSH HL
 POP AF
 RET

; Logical page E -> physical page A.
K_PHYS:
 PUSH HL
 PUSH DE
 LD D,0
 LD HL,KD_PAGES
 ADD HL,DE
 LD A,(HL)
 POP DE
 POP HL
 RET

; Copy the NUL-terminated name at HL into K_NAMEBUF: up to GA_NAME_MAX
; characters plus the NUL. CF when longer.
K_COPYNAME:
 LD DE,K_NAMEBUF
 LD B,GA_NAME_MAX+1
K_COPYNAME_NEXT:
 LD A,(HL)
 LD (DE),A
 OR A
 RET Z
 INC HL
 INC DE
 DJNZ K_COPYNAME_NEXT
 SCF
 RET

; Gate must be open. Copy K_NAMEBUF to GA_NAME.
K_NAMETOGATE:
 LD HL,K_NAMEBUF
 LD DE,GA_NAME
 LD BC,GA_NAME_MAX+1
 LDIR
 RET

; ---------------------------------------------------------------------------
; Files
; ---------------------------------------------------------------------------
; HL = folder, B = mode, C = sort / filter (F_OPENDIR) -> A = handle.
K_OPENDIR:
 LD A,F_OPENDIR
 JR K_FNAMEBC
K_FOPEN:
 LD A,F_OPEN
K_FNAMEBC:                      ; A = hook, HL = name, BC as the hook takes it
 LD (K_FIOHOOK),A
 PUSH BC
 CALL K_COPYNAME
 POP BC
 JR C,K_ERR_NAME
 CALL K_GATE_OPEN
 PUSH BC
 CALL K_NAMETOGATE
 POP BC
 LD (GA_BC),BC
 LD HL,GA_NAME
 LD (GA_IX),HL
 LD A,'*'
 LD (GA_AF+1),A
 LD A,0FFH
 LD (GA_WIN),A
 LD A,(K_FIOHOOK)
 CALL K_GATECALL
 JP K_GATE_CLOSE
K_ERR_NAME:
 LD A,0FEH
 SCF
 RET

K_SETTEXTLEN:
 LD (K_TEXTLEN),HL
 RET

; HL = old name, DE = new name (same directory). CF + A on error.
K_FRENAME:
 PUSH HL
 EX DE,HL
 CALL K_COPYNAME                ; the new name first, kept in K_NAMEBUF2
 POP HL
 JR C,K_ERR_NAME
 PUSH HL
 LD HL,K_NAMEBUF
 LD DE,K_NAMEBUF2
 LD BC,GA_NAME_MAX+1
 LDIR
 POP HL
 CALL K_COPYNAME
 JR C,K_ERR_NAME
 CALL K_GATE_OPEN
 CALL K_NAMETOGATE
 LD HL,K_NAMEBUF2
 LD DE,GA_NAME2
 LD BC,GA_NAME_MAX+1
 LDIR
 LD HL,GA_NAME
 LD (GA_IX),HL
 LD HL,GA_NAME2
 LD (GA_DE),HL
 LD A,'*'
 LD (GA_AF+1),A
 LD A,0FFH
 LD (GA_WIN),A
 LD A,F_RENAME
 CALL K_GATECALL
 JP K_GATE_CLOSE

; A = handle, E = page, HL = offset in it: the next entry (attribute, name,
; time, date, size; up to 270 bytes) there. -> A = 1, or 0 at the end.
K_READDIR:
 LD C,F_READDIR
 JR K_INPAGE
; E = page, HL = offset in it: the current folder of the current drive
; there (as F_GETCWD gives it). -> A = the current drive's letter.
K_GETCWD:
 PUSH DE
 PUSH HL
 XOR A                          ; M_GETSETDRV: get
 CALL K_DRIVE
 POP HL
 POP DE
 RET C
 PUSH AF
 LD A,'*'
 LD C,F_GETCWD
 CALL K_INPAGE
 POP BC
 RET C
 LD A,B                         ; bits 7-3: the letter
 RRCA
 RRCA
 RRCA
 AND 01FH
 ADD A,'A'
 RET
; IDE_BANK for ZX memory (8K pages): L = reason (0 total, 1 allocate,
; 2 reserve E, 3 free E, 4 available). -> CF=1 and E = the answer, or CF=0
; and A = the error.
K_BANK:
 CALL K_GATE_OPEN
 LD H,0
 LD (GA_ALT_HL),HL
 LD D,0
 LD (GA_ALT_DE),DE
 LD HL,IDE_BANK
 LD (GA_DE),HL
 LD HL,7
 LD (GA_BC),HL
 LD A,0FFH
 LD (GA_WIN),A
 LD A,M_P3DOS
 CALL K_GATECALL
 LD DE,(GA_DE)
 JP K_GATE_CLOSE
; //#PAGE: E = physical page -> the logical page PG_RAW is that page (for
; K_FREAD, K_FWRITE, K_PAGEFILL on the user's pages). Keeps the rest.
K_SETRAW:
 PUSH HL
 LD HL,KD_PAGES+PG_RAW
 LD (HL),E
 POP HL
 RET
; C = hook, A for it, IX = page E at offset HL (seen at A000H).
K_INPAGE:
 CALL K_GATE_OPEN
 LD (GA_AF+1),A
 PUSH DE
 LD DE,0A000H
 ADD HL,DE
 LD (GA_IX),HL
 POP DE
 CALL K_PHYS
 LD (GA_WIN),A
 LD A,C
 CALL K_GATECALL
 JP K_GATE_CLOSE
; A = 0: get the current drive, else set it (M_GETSETDRV) -> A.
K_DRIVE:
 CALL K_GATE_OPEN
 LD (GA_AF+1),A
 LD A,0FFH
 LD (GA_WIN),A
 LD A,M_GETSETDRV
 CALL K_GATECALL
 JP K_GATE_CLOSE

; HL = path: F_CHDIR (it changes that drive's folder). A path that starts
; with a drive ("D:...") also makes it the current drive.
K_CHDIR:
 PUSH HL
 LD C,F_CHDIR
 CALL K_FNAMECALL
 POP HL
 RET C
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'
 JR NZ,K_CHDIR_OK
 LD A,(HL)
 AND 0DFH                       ; the letter: bits 7-3, 1 below
 SUB 'A'
 RLCA
 RLCA
 RLCA
 OR 1
 CALL K_DRIVE
 RET C
K_CHDIR_OK:
 XOR A
 RET

; HL = name: delete the file (K_FUNLINK) or make the folder (K_FMKDIR).
K_FMKDIR:
 LD C,F_MKDIR
 JR K_FNAMECALL
K_FUNLINK:
 LD C,F_UNLINK
K_FNAMECALL:
 PUSH BC
 CALL K_COPYNAME
 POP BC
 JP C,K_ERR_NAME
 CALL K_GATE_OPEN
 PUSH BC
 CALL K_NAMETOGATE
 POP BC
 LD HL,GA_NAME
 LD (GA_IX),HL
 LD A,'*'
 LD (GA_AF+1),A
 LD A,0FFH
 LD (GA_WIN),A
 LD A,C
 CALL K_GATECALL
 JP K_GATE_CLOSE

; A failed close is tried once more before the error is returned, so that a
; transient error does not leave the handle open.
K_FCLOSE:
 LD (K_CLOSEHANDLE),A
 CALL K_FCLOSE1
 RET NC
 LD A,(K_CLOSEHANDLE)
K_FCLOSE1:
 CALL K_GATE_OPEN
 LD (GA_AF+1),A
 LD A,0FFH
 LD (GA_WIN),A
 LD A,F_CLOSE
 CALL K_GATECALL
 JP K_GATE_CLOSE

; A = handle. Write the file's buffers to the card (F_SYNC). NextZXOS may keep
; directory and FAT updates in memory after F_CLOSE; a soft reset (EXIT) would
; then lose them, so everything the kernel writes is synced before closing.
K_FSYNC:
 CALL K_GATE_OPEN
 LD (GA_AF+1),A
 LD A,0FFH
 LD (GA_WIN),A
 LD A,F_SYNC
 CALL K_GATECALL
 JP K_GATE_CLOSE

K_FSEEK:
 CALL K_GATE_OPEN
 LD (GA_AF+1),A
 LD (GA_BC),BC
 LD (GA_DE),DE
 LD HL,0
 LD (GA_IX),HL
 LD A,0FFH
 LD (GA_WIN),A
 LD A,F_SEEK
 CALL K_GATECALL
 JP K_GATE_CLOSE

K_FREAD:
 PUSH AF
 LD A,F_READ
 JR K_FIO
K_FWRITE:
 PUSH AF
 LD A,F_WRITE
K_FIO:
 LD (K_FIOHOOK),A
 ; offset + count must stay inside the 8K page
 PUSH HL
 ADD HL,BC
 JR C,K_FIO_RANGE
 PUSH DE
 LD DE,02001H
 OR A
 SBC HL,DE
 POP DE
 JR NC,K_FIO_RANGE
 POP HL
 POP AF
 CALL K_GATE_OPEN
 LD (GA_AF+1),A
 LD (GA_BC),BC
 PUSH DE
 LD DE,0A000H
 ADD HL,DE
 LD (GA_IX),HL
 POP DE
 CALL K_PHYS
 LD (GA_WIN),A
 LD A,(K_FIOHOOK)
 CALL K_GATECALL
 LD BC,(GA_BC)
 JP K_GATE_CLOSE
K_FIO_RANGE:
 POP HL
 POP AF
 LD BC,0
 LD A,0FDH
 SCF
 RET

; ---------------------------------------------------------------------------
; Pages and components
; ---------------------------------------------------------------------------
K_PAGEFILL:
 PUSH AF
 CALL K_WIN
 POP AF
 LD HL,0A000H
 LD DE,0A001H
 LD BC,01FFFH
 LD (HL),A
 LDIR
 JP K_UNWIN

; A = component id (COMP_DEMO only), B = method. Never returns.
K_RUNCOMP:
 LD SP,K_STACK_TOP
 PUSH AF
 PUSH BC
 LD A,055H              ; MMU5-7: host pages until a component maps its own
 CALL K_RET_HOSTMMU
 LD A,056H
 CALL K_RET_HOSTMMU
 LD A,057H
 CALL K_RET_HOSTMMU
 POP BC
 POP AF
 LD HL,K_COMPMAP
 CP COMP_COMPILER
 JR Z,K_RUN_COMPILER
 LD HL,K_EDITMAP
 CP COMP_EDITOR
 JR Z,K_RUN_COMPILER
 CP COMP_DEMO
 JP NZ,K_RUN_BAD
 LD A,B
 LD (K_LASTM),A
 CP METHOD_FILE
 JR NZ,K_RUN_MAP
 ; File method: clear the component page, then read it from the NEX file.
 LD E,PG_DEMO
 XOR A
 CALL K_PAGEFILL
 LD A,1
 LD (K_TIMEDFLAG),A
 CALL K_FRAMESRESET
 LD A,(KD_NEXHANDLE)
 LD BC,0
 LD DE,OFF_DEMO
 CALL K_FSEEK
 JR C,K_RUN_IOERR
 LD A,(KD_NEXHANDLE)
 LD E,PG_DEMO
 LD HL,0
 LD BC,SIZE_DEMO
 CALL K_FREAD
 JR C,K_RUN_IOERR
 LD HL,SIZE_DEMO
 OR A
 SBC HL,BC
 JR NZ,K_RUN_IOERR
 CALL K_FRAMES
 LD (K_LOADFR),HL
 XOR A
 LD (K_TIMEDFLAG),A
K_RUN_MAP:
 LD E,PG_DEMO
 CALL K_PHYS
 LD E,A
 LD A,054H
 CALL NR_WR
K_RUN_CHECKMAGIC:
 LD HL,08003H
 LD DE,K_CMAGIC
 LD B,4
K_RUN_CHECK:
 LD A,(DE)
 CP (HL)
 JR NZ,K_RUN_BAD
 INC HL
 INC DE
 DJNZ K_RUN_CHECK
 JP 08000H
; The compiler (code at MMU4-5, its data page at MMU6) and the editor (code
; and data at MMU4-5): HL = their map. Bank method only.
K_RUN_COMPILER:
 XOR A
 LD (K_LASTM),A
K_RUN_COMPMAP:
 LD A,(HL)
 OR A
 JR Z,K_RUN_CHECKMAGIC
 INC HL
 LD E,(HL)
 INC HL
 PUSH AF
 CALL K_PHYS
 LD E,A
 POP AF
 CALL NR_WR
 JR K_RUN_COMPMAP
K_COMPMAP:
 DB 054H,PG_COMP0,055H,PG_COMP1,056H,PG_CDATA,0
K_EDITMAP:
 DB 054H,PG_EDIT0,055H,PG_EDIT1,0
K_RUN_IOERR:
 XOR A
 LD (K_TIMEDFLAG),A
K_RUN_BAD:
 LD HL,K_MSG_LOADERR
 CALL K_PUTS
 CALL K_GETKEY
 JP K_EXIT
K_CMAGIC: DB "SLC0"
K_MSG_LOADERR: DB 13,"Component load failed. Press a key to exit.",13,0

K_EXIT:
 CALL K_WIDE_FREE               ; pages 56-185, if the compiler holds them (#MODULE)
 DI
 LD A,(KD_GATEPAGE)
 LD E,A
 LD A,054H
 CALL NR_WR
 JP GATE_EXIT

K_LASTMETHOD:
 LD A,(K_LASTM)
 RET
K_LOADFRAMES:
 LD HL,(K_LOADFR)
 RET

; ---------------------------------------------------------------------------
; Timing and machine settings
; ---------------------------------------------------------------------------
K_TIMED:
 LD (K_TIMEDFLAG),A
 RET
K_FRAMES:
 CALL K_GATE_OPEN
 LD HL,(GA_FRAMES)
 JP K_GATE_CLOSE
K_FRAMESRESET:
 PUSH HL
 CALL K_GATE_OPEN
 LD HL,0
 LD (GA_FRAMES),HL
 CALL K_GATE_CLOSE
 POP HL
 RET
K_SETSPEED:
 AND 3
 LD E,A
 LD A,007H
 JP NR_WR
K_GETSPEED:
 LD A,007H
 CALL NR_RD
 AND 3
 RET
K_REFRESH:
 LD A,005H
 CALL NR_RD
 AND 4
 LD A,50
 RET Z
 LD A,60
 RET

; ---------------------------------------------------------------------------
; Console: 80x24 hardware tilemap (same register setup as LSX-Dodgers Next)
; ---------------------------------------------------------------------------
CON_INIT:
 LD E,0
 LD A,06BH              ; tilemap off while the font is installed
 CALL NR_WR
 LD E,PG_RES            ; font master is at offset 0 of the resource page
 CALL K_PHYS
 LD E,A
 LD A,055H
 CALL NR_RD
 LD (K_SAVE55),A
 LD A,055H
 CALL NR_WR
 LD HL,0A000H
 LD DE,TM_FONT
 LD BC,SIZE_FONT
 LDIR
 LD A,(K_SAVE55)
 LD E,A
 LD A,055H
 CALL NR_WR
 LD E,0
 LD A,015H
 CALL NR_WR
 LD E,(TM_MAP-04000H)/256
 LD A,06EH
 CALL NR_WR
 LD E,0
 LD A,06CH
 CALL NR_WR
 LD E,(TM_FONT-04000H)/256
 LD A,06FH
 CALL NR_WR
 LD E,1
 LD A,014H
 CALL NR_WR
 LD A,043H
 CALL NR_RD
 AND 00FH
 OR 030H
 LD E,A
 LD A,043H
 CALL NR_WR
 LD E,0
 LD A,040H
 CALL NR_WR
 LD HL,CON_PALETTE
 LD B,8
CON_PALETTE_NEXT:
 LD E,0
 LD A,041H
 CALL NR_WR
 LD E,(HL)
 INC HL
 CALL NR_WR
 DJNZ CON_PALETTE_NEXT
 LD E,090H              ; ULA off; the extended keys out of the 8x5 rows
                        ;  (K_SCAN and E_SCANKEY read them from B0H / B1H)
 LD A,068H
 CALL NR_WR
 LD E,0
 LD A,02FH
 CALL NR_WR
 LD A,030H
 CALL NR_WR
 LD E,256-32            ; 24 rows centred: Y offset -32
 LD A,031H
 CALL NR_WR
 LD E,8                 ; reset the tilemap clip index
 LD A,01CH
 CALL NR_WR
 LD A,01BH
 LD E,0
 CALL NR_WR
 LD E,159
 CALL NR_WR
 LD E,32
 CALL NR_WR
 LD E,223
 CALL NR_WR
 CALL K_CLS
 LD E,0C9H              ; enable, 80 columns, attributes on
 LD A,06BH
 JP NR_WR
CON_PALETTE: DB 0,3,0E0H,0E3H,01CH,01FH,0FCH,0FFH
CON_ATTR EQU 00EH       ; white, as LSX _COLORF=7

K_CLS:
 LD HL,TM_MAP
 LD BC,TM_COLS*TM_ROWS
K_CLS_NEXT:
 LD (HL),' '
 INC HL
 LD (HL),CON_ATTR
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,K_CLS_NEXT
 LD HL,0
 LD (K_CURSOR),HL
 RET

K_LOCATE:
 LD A,H
 CP TM_ROWS
 RET NC
 LD A,L
 CP TM_COLS
 RET NC
 LD (K_CURSOR),HL       ; L = column, H = row
 RET

K_PUTS:
 LD A,(HL)
 OR A
 RET Z
 PUSH HL
 CALL K_PUTC
 POP HL
 INC HL
 JR K_PUTS

; A = character. 13 = new line. Keeps BC, DE, HL.
K_PUTC:
 PUSH BC
 PUSH DE
 PUSH HL
 CP 13
 JR Z,K_PUTC_NL
 PUSH AF
 CALL K_CELL
 POP AF
 LD (HL),A
 INC HL
 LD (HL),CON_ATTR
 LD HL,K_CURSOR
 INC (HL)
 LD A,(HL)
 CP TM_COLS
 JR C,K_PUTC_DONE
K_PUTC_NL:
 LD HL,K_CURSOR
 LD (HL),0
 INC HL
 INC (HL)
 LD A,(HL)
 CP TM_ROWS
 JR C,K_PUTC_DONE
 LD (HL),TM_ROWS-1
 CALL K_SCROLL
K_PUTC_DONE:
 POP HL
 POP DE
 POP BC
 RET

; HL = map address of the cursor cell.
K_CELL:
 LD A,(K_CURSOR+1)
 LD L,A
 LD H,0
 ADD HL,HL              ; row * 80 = row * 16 * 5
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE
 LD A,(K_CURSOR)
 LD E,A
 LD D,0
 ADD HL,DE
 ADD HL,HL              ; 2 bytes per cell
 LD DE,TM_MAP
 ADD HL,DE
 RET

K_SCROLL:
 LD HL,TM_MAP+TM_COLS*2
 LD DE,TM_MAP
 LD BC,TM_COLS*2*(TM_ROWS-1)
 LDIR
 LD B,TM_COLS
K_SCROLL_CLEAR:
 LD A,' '
 LD (DE),A
 INC DE
 LD A,CON_ATTR
 LD (DE),A
 INC DE
 DJNZ K_SCROLL_CLEAR
 RET

; HL = unsigned 16-bit value, printed without leading zeros.
K_PUTDEC:
 PUSH BC
 PUSH DE
 LD E,0                 ; E = 1 once a digit was printed
 LD BC,-10000
 CALL K_DIGIT
 LD BC,-1000
 CALL K_DIGIT
 LD BC,-100
 CALL K_DIGIT
 LD BC,-10
 CALL K_DIGIT
 LD A,L
 ADD A,'0'
 CALL K_PUTC
 POP DE
 POP BC
 RET
K_DIGIT:
 LD A,'0'-1
K_DIGIT_NEXT:
 INC A
 ADD HL,BC
 JR C,K_DIGIT_NEXT
 SBC HL,BC
 CP '0'
 JR NZ,K_DIGIT_OUT
 BIT 0,E
 RET Z
K_DIGIT_OUT:
 LD E,1
 JP K_PUTC

; ---------------------------------------------------------------------------
; Keyboard (polled). Returns the next key press after all keys were released.
; ---------------------------------------------------------------------------
K_GETKEY:
 PUSH BC
 PUSH DE
 PUSH HL
K_KEY_RELEASE:
 CALL K_SCAN
 OR A
 JR NZ,K_KEY_RELEASE
K_KEY_IDLE:
 CALL K_SCAN
 OR A
 JR Z,K_KEY_IDLE
K_KEY_GOT:
 POP HL
 POP DE
 POP BC
 RET

; -> A = key code of the first pressed key (shift keys ignored), 0 = none.
; The Next's own keys first (nextreg B1H, B0H: CON_INIT's 68H bit 4 keeps
; them out of the 8x5 rows), as the code their CAPS / SYMBOL pair gives.
K_SCAN:
 LD A,0B1H
 CALL NR_RD
 LD HL,K_KEYEXT1
 CALL K_SCANEXT
 RET NZ
 LD A,0B0H
 CALL NR_RD
 LD HL,K_KEYEXT0
 CALL K_SCANEXT
 RET NZ
 LD HL,K_KEYMAP
 LD D,0FEH              ; row select (A8..A15 low)
K_SCAN_ROW:
 LD B,D
 LD C,0FEH
 IN A,(C)
 CPL
 AND 01FH
 LD E,A
 LD B,5
K_SCAN_BIT:
 SRL E
 JR NC,K_SCAN_SKIP
 LD A,(HL)
 OR A
 RET NZ
K_SCAN_SKIP:
 INC HL
 DJNZ K_SCAN_BIT
 LD A,D
 SCF
 RLA
 LD D,A
 CP 0FFH
 JR NZ,K_SCAN_ROW
 XOR A
 RET
; A = B0H / B1H, HL = its table -> A = the code of the lowest key down that
; has one, NZ; Z when none (EXTEND alone is none, as CAPS + SYMBOL is).
K_SCANEXT:
 LD B,8
K_SCANEXT_BIT:
 RRA
 JR NC,K_SCANEXT_NEXT
 LD C,A
 LD A,(HL)
 OR A
 RET NZ
 LD A,C
K_SCANEXT_NEXT:
 INC HL
 DJNZ K_SCANEXT_BIT
 XOR A
 RET
K_KEYEXT0:                      ; B0H bit 0-7: RIGHT LEFT DOWN UP . , " ;
 DB "8567MNPO"
K_KEYEXT1:                      ; B1H bit 0-7: EXTEND CAPS-LOCK GRAPH TRUE-VIDEO
 DB 0,"2934 10"                 ;  INV-VIDEO BREAK EDIT DELETE
K_KEYMAP:
 DB 0,"ZXCV"            ; FE: CAPS SHIFT ignored
 DB "ASDFG"             ; FD
 DB "QWERT"             ; FB
 DB "12345"             ; F7
 DB "09876"             ; EF
 DB "POIUY"             ; DF
 DB 13,"LKJH"           ; BF
 DB " ",0,"MNB"         ; 7F: SYMBOL SHIFT ignored

; ---------------------------------------------------------------------------
; Data window at MMU5. K_WIN maps logical page E (K_WINPHYS: physical A);
; K_UNWIN restores the page that was there. Not nested.
; ---------------------------------------------------------------------------
K_WIN:
 CALL K_PHYS
K_WINPHYS:
 PUSH DE
 PUSH AF
 LD A,055H
 CALL NR_RD
 LD (K_SAVE55),A
 POP AF
 LD E,A
 LD A,055H
 CALL NR_WR
 POP DE
 RET
K_UNWIN:
 PUSH AF
 PUSH DE
 LD A,(K_SAVE55)
 LD E,A
 LD A,055H
 CALL NR_WR
 POP DE
 POP AF
 RET

 INCLUDE "SESSION.ASM"
 INCLUDE "RUN.ASM"

; NextReg access: A = register; NR_RD returns A, NR_WR writes E. BC kept.
NR_RD:
 PUSH BC
 LD BC,NR_SELECT
 OUT (C),A
 INC B
 IN A,(C)
 POP BC
 RET
NR_WR:
 PUSH BC
 LD BC,NR_SELECT
 OUT (C),A
 INC B
 OUT (C),E
 POP BC
 RET

K_CODE_END:

; ---------------------------------------------------------------------------
; Kernel variables
; ---------------------------------------------------------------------------
K_CURSOR:     DW 0      ; L = column, H = row
K_SAVE54:     DB 0
K_SAVE55:     DB 0
K_TMPPAGE:    DB 0
K_TIMEDFLAG:  DB 0
K_LASTM:      DB 0
K_LOADFR:     DW 0
K_FIOHOOK:    DB 0
K_NAMEBUF:    DS GA_NAME_MAX+1
K_NAMEBUF2:   DS GA_NAME_MAX+1      ; K_FRENAME: the new name
K_RUNNING:    DB 0
K_CLOSEHANDLE: DB 0
 INCLUDE "VARS.ASM"
K_VARS_END:
 DS K_STACK_TOP-K_STACK_SIZE-$  ; fails to assemble if the variables grow too far
K_STACK_LOW:
 DS K_STACK_SIZE
 DS K_DATA-$            ; hand-off block at K_DATA
 DS 08000H-$
 END
