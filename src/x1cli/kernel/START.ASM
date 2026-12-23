; x1cli kernel - the start: LSX-Dodgers' version, the folders (where
; SLANG.DAT is, the source's folder as the compiler's current folder), the
; storage (the EMM), the source into PG_TEXT. Each part ends with K_FAIL
; (or its own message and back to LSX) when it cannot go on.

; ---- LSX-Dodgers 1.62c or later for the X1 ----------------------------------
; As the IDE's KS_LSXVER (src/x1/kernel/KSTART.ASM): 6FH answers BC = 011DH,
; HL = 0 (the X1's build) and DE = the version (0162H 1.62c, 0163H, 0164H:
; no upper bound); the warm boot's page (K_PAGE0+2) is EEH, LSX's work area
; the kernel's file calls use (_DBDRV EEA5H). Not: said, back to LSX.
S_LSXVER:
 LD C,06FH
 CALL BDOS
 DI
 LD A,B
 XOR 001H
 OR H
 OR L
 LD H,A
 LD A,C
 XOR 01DH
 OR H
 LD H,A
 LD A,(K_PAGE0+2)
 XOR 0EEH
 OR H
 JR NZ,S_LSXVER_NO
 LD HL,00161H                   ; (NC from the OR) 1.62c or later:
 SBC HL,DE                      ;  DE above 0161H
 RET C
S_LSXVER_NO:
 LD HL,K_MSG_LSXVER
 JP K_FAIL

; ---- the folders ------------------------------------------------------------
; LSX has no call for its current folder's path: it is made from the names
; (S_WALK). The current drive's folder (S_HERE0) is where SLANG.DAT is
; looked for first, then \SLANGIDE of that drive, then LSX's PATH
; (S_DATNAME: the one found). The source's
; folder (A_DIR: "", "X:", a path from the root, or one from the current
; folder of its drive) becomes the compiler's current folder (K_CHDIR:
; K_CWDDRV, K_CWD), so that its names (the source, #INCLUDE, NAME.COM,
; NAME.MAP) are there, as the IDE's are in the edited file's folder. A
; source on another drive (B:HELLO) has that drive's current folder: LSX's
; current drive is that drive while it is walked, and the one LSX had again
; at the end (K_DRIVEBACK). CF on the way: K_FAIL.
S_PLACES:
 LD C,019H
 CALL K_BDOSCALL
 LD (K_DRIVE0),A
 LD (K_CURDRV),A
 LD (K_CWDDRV),A
 CALL S_WALK                    ; the current folder: "/A/B" in S_PATH
 LD HL,K_MSG_NOHERE
 JP C,K_FAIL
 LD HL,S_PATH                   ; SLANG.DAT here?
 LD DE,S_HERE0
 LD BC,K_PATH_MAX+1
 LDIR
 LD HL,S_HERE0
 CALL S_DATAT
 JR NC,S_PLACES_DAT
 LD HL,S_HOMEPATH               ; else \SLANGIDE
 CALL S_DATAT
 CALL C,S_DATPATH               ; else LSX's PATH
 LD HL,K_MSG_NODAT
 JP C,K_FAIL
S_PLACES_DAT:
 LD HL,A_DIR                    ; the source's drive
 LD A,(HL)
 OR A
 JR Z,S_PLACES_REL              ; "": the current folder
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'
 JR NZ,S_PLACES_NODRV
 LD A,(HL)
 AND 0DFH
 SUB 'A'
 CP 8
 LD HL,K_MSG_NOSRCDIR
 JP NC,K_FAIL
 LD HL,K_DRIVE0
 CP (HL)
 JR Z,S_PLACES_SAMEDRV
 LD E,A                         ; another drive: LSX's current drive while
 PUSH AF                        ;  its folder is walked
 LD HL,K_STAGE
 SET KS_DRIVE,(HL)
 LD C,00EH
 CALL K_BDOSCALL
 LD C,019H                      ; (no such drive: LSX keeps its own)
 CALL K_BDOSCALL
 POP BC
 CP B
 LD HL,K_MSG_NOSRCDIR
 JP NZ,K_FAIL
 LD (K_CURDRV),A
 CALL S_WALK
 LD HL,K_MSG_NOSRCDIR
 JP C,K_FAIL
S_PLACES_SAMEDRV:
 LD A,(K_CURDRV)
 LD (K_CWDDRV),A
 LD HL,A_DIR+2                  ; (after "X:")
 JR S_PLACES_PATH
S_PLACES_NODRV:
 LD HL,A_DIR
S_PLACES_PATH:                  ; HL = the folder's part: from the root, or
 LD A,(HL)                      ;  from S_PATH (the drive's current folder)
 CP 05CH
 JR Z,S_PLACES_ABS
 CP '/'
 JR Z,S_PLACES_ABS
 PUSH HL                        ; S_PATH, "/", the part
 LD HL,S_PATH
 CALL S_PUTDRIVE
 CALL S_CATZ
 LD A,'/'
 LD (DE),A
 INC DE
 POP HL
 CALL S_CATZ
 JR S_PLACES_GO
S_PLACES_ABS:
 PUSH HL
 LD HL,S_EMPTY
 CALL S_PUTDRIVE
 POP HL
 CALL S_CATZ
 JR S_PLACES_GO
S_PLACES_REL:
 LD HL,S_PATH
 CALL S_PUTDRIVE
 CALL S_CATZ
S_PLACES_GO:                    ; S_DIRBUF: "X:/A/B..." (a "\" or "/" at the
 LD HL,S_DIRBUF                 ;  end too: F_NORM takes it)
 CALL K_CHDIR
 LD HL,K_MSG_NOSRCDIR
 JP C,K_FAIL
 RET

; HL = a path ("/A/B", "/" the root, no drive) -> S_DATNAME = "X:", it,
; "/SLANG.DAT" (X: the current drive). NC: a file there (opened, closed).
S_DATAT:
 PUSH HL
 LD HL,S_EMPTY
 CALL S_PUTDRIVEAT
 POP HL
 CALL S_CATZ
 LD HL,S_DATFILE
 CALL S_CATZ
 LD HL,S_DIRBUF
 LD DE,S_DATNAME
 LD BC,K_PATH_MAX+16
 LDIR
 LD HL,S_DATNAME
 LD B,FA_READ
 CALL K_FOPEN
 RET C
 JP K_FCLOSE

; ---- LSX's PATH -------------------------------------------------------------
; LSX_PATHP: LSX's _PATH, the address of the string the PATH command keeps
; ("A:\LD;B:\LD" as it was given; a NUL ends it). The same on 1.62c, 1.63
; and 1.64 (CSCP); the string itself is not (ED68H on 1.62c, ED5CH after) and
; holds 59 characters at most (1.62c) or 64.
LSX_PATHP       EQU 0EFF2H
LSX_PATH_MAX    EQU 64

; SLANG.DAT in each of LSX's PATH folders in turn -> S_DATNAME. Each is a path
; from the root of its drive (the current drive when it has no "X:"); "X:"
; alone is LSX's current folder of X:. One that is not there or not a path is
; passed over. NC: found (opened, closed). CF: in none.
S_DATPATH:
 LD HL,(LSX_PATHP)
 LD C,LSX_PATH_MAX              ; C: the characters left
S_DATPATH_ONE:
 LD A,(HL)
 CP 020H
 RET C                          ; the end
 CP ';'
 JR Z,S_DATPATH_SKIP            ; (an empty one)
 INC HL
 LD A,(HL)
 DEC HL
 LD DE,S_DIRBUF
 CP ':'
 CALL NZ,S_PUTDRIVEAT           ; no "X:": the current drive's
S_DATPATH_CH:
 LD A,(HL)
 CP 020H
 JR C,S_DATPATH_TRY
 CP ';'
 JR Z,S_DATPATH_TRY
 LD (DE),A
 INC HL
 INC DE
 DEC C
 JR NZ,S_DATPATH_CH
S_DATPATH_TRY:                  ; S_DIRBUF: the folder (room for all 64 and
 PUSH HL                        ;  "X:/SLANG.DAT")
 PUSH BC
 DEC DE
 LD A,(DE)
 INC DE
 LD HL,S_DATFILE                ; "/SLANG.DAT", or "SLANG.DAT" after a ":",
 CP ':'                         ;  "\" or "/"
 JR Z,S_DATPATH_SEP
 CALL F_ISSEP
 JR NZ,S_DATPATH_CAT
S_DATPATH_SEP:
 INC HL
S_DATPATH_CAT:
 CALL S_CATZ
 LD HL,S_DIRBUF
 LD DE,S_DATNAME
 LD BC,K_PATH_MAX+16
 LDIR
 LD HL,S_DATNAME
 LD B,FA_READ
 CALL K_FOPEN
 POP BC
 POP HL
 JP NC,K_FCLOSE
 LD A,C                         ; the next one
 OR A
 SCF
 RET Z
 LD A,(HL)
 CP ';'
 SCF
 RET NZ
S_DATPATH_SKIP:
 INC HL
 DEC C
 JR NZ,S_DATPATH_ONE
 SCF
 RET

; HL = a string: S_DIRBUF = "X:" (K_CURDRV) and DE at its end, then the
; string after it (S_CATZ). S_PUTDRIVEAT: the same with DE at S_DIRBUF.
S_PUTDRIVE:
S_PUTDRIVEAT:
 LD DE,S_DIRBUF
 LD A,(K_CURDRV)
 ADD A,'A'
 LD (DE),A
 INC DE
 LD A,':'
 LD (DE),A
 INC DE
 XOR A
 LD (DE),A
 RET

; HL = a NUL-terminated string: put at DE (NUL after it, DE at the NUL);
; refused (K_FAIL) past S_DIRBUF's room.
S_CATZ:
 LD A,(HL)
 LD (DE),A
 OR A
 RET Z
 INC HL
 INC DE
 PUSH HL
 LD HL,S_DIRBUF_END
 OR A
 SBC HL,DE
 POP HL
 JR NC,S_CATZ
 LD HL,K_MSG_NOSRCDIR
 JP K_FAIL

; LSX's current folder of the current drive as a path from the root: S_PATH
; = "/A/B" ("/" the root); K_HOMECL = its cluster (0 the root), which the
; X1 kernel's "X:NAME" (LSX's current folder of X:) checks the folder LSX
; looked in against (the IDE's: its own folder's). As the IDE's KS_HOMEHERE (src/x1/kernel/
; KSTART.ASM): each folder is found in its parent by its start cluster (11H,
; 12H), the parent named by FCB+0EH (F_TGT: its cluster + 1, the root 1) and
; its ".." for the next; LSX's current folder is not moved. CF: the path not
; found (a folder not found in its parent, a read failed, more than 16 deep
; or K_HOME_MAX characters).
S_WALK:
 LD HL,S_ROOTPATH
 LD DE,S_PATH
 LD BC,2
 LDIR
 CALL K_HERE
 JR Z,S_WALK_SUB
 RET C                          ; (could not tell)
 LD HL,0                        ; the root ("." is not in it): its cluster 0
 LD (K_HOMECL),HL
 OR A
 RET
S_WALK_SUB:
 LD (K_HOMECL),HL               ; (BDOS.ASM: LSX's current folder of this drive,
 LD (S_HCL),HL                  ;  for "X:NAME": FOLDER.ASM F_NAMEAT_OLD)
 LD (S_HSTART),HL
 LD C,019H
 CALL K_BDOSCALL
 LD (F_LISTDRV),A               ; (F_NEXT12: the drive LSX reads)
 LD HL,S_HBUF_END
 LD (HL),0                      ; (its end)
 LD (S_HPTR),HL                 ; the path, made from its end
 LD B,16
S_WALK_UP:
 PUSH BC
 LD HL,(S_HCL)                  ; its parent: ".." in it
 INC HL
 LD (F_TGT),HL
 LD DE,K_FCBDOTDOT
 CALL K_DOTCL
 JP NZ,S_WALK_FAIL
 LD (S_HPL),HL
 INC HL                         ; the parent's entries (the root: 1)
 LD (F_TGT),HL
 LD HL,F_ANYFCB
 LD DE,K_FCBTMP
 LD BC,16
 LDIR
 LD A,010H                      ; (folders too)
 LD (K_FCBTMP+FCB_ATTRMASK),A
 LD DE,K_XFER
 LD C,01AH
 CALL K_BDOSCALL
 LD DE,K_FCBTMP
 LD C,011H
 CALL K_LOOKUP
 JP NZ,S_WALK_FAIL              ; (none, or could not tell)
 LD HL,(S_HPL)                  ; (in the parent, not elsewhere)
 CALL S_INHERE
 JP NZ,S_WALK_FAIL
S_WALK_ENTRY:
 LD A,(K_XFER+1)                ; ("." and "..": not)
 CP '.'
 JR Z,S_WALK_NEXT
 LD A,(K_XFER+12)               ; a folder
 AND 010H
 JR Z,S_WALK_NEXT
 LD HL,(K_XFER+DTA_CLUSTER)     ; that starts where this one does
 LD DE,(S_HCL)
 OR A
 SBC HL,DE
 JR Z,S_WALK_FOUND
S_WALK_NEXT:
 CALL F_NEXT12
 JP C,S_WALK_FAIL
 JR Z,S_WALK_ENTRY
 JP S_WALK_FAIL                 ; (not in its parent)
S_WALK_FOUND:
 LD HL,K_XFER+1                 ; (a name as a path part can be)
 LD B,8
 CALL S_NAMEOK
 JP NZ,S_WALK_FAIL
 LD HL,K_XFER+9
 LD B,3
 CALL S_NAMEOK
 JP NZ,S_WALK_FAIL
 LD HL,K_XFER+1                 ; its name: NAME or NAME.EXT
 LD DE,S_HNAME
 LD B,8
 CALL F_DIRNAME
 LD A,(K_XFER+9)
 CP ' '
 JR Z,S_WALK_NAMED
 LD A,'.'
 LD (DE),A
 INC DE
 LD HL,K_XFER+9
 LD B,3
 CALL F_DIRNAME
S_WALK_NAMED:
 EX DE,HL                       ; before the path: "/" and it
 LD DE,S_HNAME
 OR A
 SBC HL,DE
 LD B,H
 LD C,L                         ; BC = its characters
 LD A,B                         ; (none: a broken entry; an LDDR of 0 would
 OR C                           ;  move 64K)
 JP Z,S_WALK_FAIL
 LD HL,S_HNAME-1
 ADD HL,BC                      ; its last
 LD DE,(S_HPTR)
 DEC DE
 LDDR
 LD A,'/'
 LD (DE),A
 LD (S_HPTR),DE
 LD HL,S_HBUF_END               ; at most K_HOME_MAX characters
 OR A
 SBC HL,DE
 LD DE,K_HOME_MAX+1
 OR A
 SBC HL,DE
 JP NC,S_WALK_FAIL
 LD HL,(S_HPL)                  ; the parent next
 LD (S_HCL),HL
 POP BC
 LD A,H
 OR L
 JR Z,S_WALK_MADE               ; (it was the root)
 DEC B
 JP NZ,S_WALK_UP
 JR S_WALK_BAD                  ; (more than 16 deep)
S_WALK_FAIL:
 POP BC
S_WALK_BAD:
 CALL S_WALK_END
 SCF
 RET
S_WALK_MADE:                    ; S_PATH = the path
 CALL S_WALK_END
 LD HL,S_HBUF_END
 LD DE,(S_HPTR)
 OR A
 SBC HL,DE
 LD B,H
 LD C,L
 INC BC                         ; (its NUL)
 EX DE,HL
 LD DE,S_PATH
 LDIR
 OR A
 RET

; F_TGT back to LSX's current folder, LSX's copy of the last entry dropped
; (5FH, as K_DOTCL). Keeps AF.
S_WALK_END:
 PUSH AF
 LD HL,0
 LD (F_TGT),HL
 LD BC,0FF5FH
 LD D,0FFH
 CALL K_BDOSCALL
 POP AF
 RET

; HL = a folder's cluster: Z when the last 11H (K_FCBTMP) looked in it.
S_INHERE:
 INC HL
 LD DE,(K_FCBTMP+FCB_RECSIZE)
 OR A
 SBC HL,DE
 RET

; HL = B bytes of a directory entry's name or extension: Z when they can be
; a path's part (as the IDE's KS_HOME_NAMEOK).
S_NAMEOK:
 LD A,(HL)
 CP ' '
 JR Z,S_NAMEOK_PAD
 JR C,S_NAMEOK_BAD
 PUSH HL
 PUSH BC
 LD HL,S_SEPS
 LD BC,S_SEPS_LEN
 CPIR
 POP BC
 POP HL
 JR Z,S_NAMEOK_BAD
 INC HL
 DJNZ S_NAMEOK
 XOR A
 RET
S_NAMEOK_PAD:
 LD A,(HL)
 CP ' '
 RET NZ
 INC HL
 DJNZ S_NAMEOK_PAD
 RET
S_NAMEOK_BAD:
 OR 1
 RET
S_SEPS: DB 05CH,"/:.*?"
S_SEPS_LEN EQU $-S_SEPS

; ---- the storage: the EMM ------------------------------------------------------
; The EMM as it is, its pages packed (host/kptraw.inc). It is used only
; after the person says so, unless it starts with the IDE's header (the IDE
; and this compiler share it; an EMM keeps its contents through an IPL
; reset, and some EMM with the power off: what is there may be someone's).
; As the IDE's EM_SETUP (src/x1/kernel/KSTART.ASM), but only the EMM as it
; is: no swap file on E:, none on a hard disk (the IDE has both). An E: that
; holds a RAM disk (whatever room it has: on a 320KB EMM the pages never fit
; in it), no EMM, an EMM too small: K_FAIL, saying what to do.
S_STORE:
 CALL EM_INIT
 CALL EM_MEASURE
 LD HL,(EM_SIZE)
 LD A,(EM_SIZE+2)
 OR H
 OR L
 LD HL,K_MSG_NOEMM
 JP Z,K_FAIL
 LD E,5                         ; E: holds a RAM disk?
 LD C,01BH
 CALL K_BDOSCALL
 CP 0FFH
 LD HL,K_MSG_EDISK
 JP NZ,K_FAIL
 CALL EM_PT_RAW                 ; the pages' places; the EMM big enough?
 LD HL,(EM_SIZE)
 LD DE,(EM_RAWEND)
 LD A,(EM_SIZE+2)
 OR A
 SBC HL,DE
 LD HL,EM_RAWEND+2
 SBC A,(HL)
 LD HL,K_MSG_SMALLEMM
 JP C,K_FAIL
 CALL S_HEADOK                  ; the header there already?
 JR C,S_STORE_ASK
 CALL S_FINDDISK                ; the IDE's, unless E: was formatted over it
 RET NZ                         ;  since
 JR S_STORE_DISK
S_STORE_ASK:
 CALL S_FINDDISK
 JR Z,S_STORE_DISK
 LD HL,K_ASK_EMM
 JR S_STORE_Q
S_STORE_DISK:
 LD HL,K_ASK_DISK
S_STORE_Q:
 CALL K_PUTS
S_STORE_KEY:
 LD C,007H                      ; a key (not shown; LSX's 07H waits for one;
 CALL K_BDOSCALL                ;  the keys typed before were thrown away)
 OR 020H                        ; (letters: either case)
 CP 'n'
 LD HL,K_MSG_EMMKEPT
 JP Z,K_FAIL
 CP 'y'
 JR NZ,S_STORE_KEY
 XOR A                          ; 0-5FFH of every 64K: 0 (a RAM disk there is
S_STORE_HEAD_64K:               ;  gone now, before any page is written)
 LD (EM_BANK),A
 LD HL,0
 LD E,0
 LD BC,EM_HEAD_SIZE
 CALL EM_FILL
 LD A,(EM_BANK)
 INC A
 CALL EM_BANKIN
 JR C,S_STORE_HEAD_64K
 LD HL,0
 XOR A
 LD DE,EM_MAGIC
 LD BC,8
 CALL EM_WRITE
 RET

; 0-5FFH of the EMM: the IDE's header, EM_MAGIC and then 0 only? CF: not.
; (The IDE's EM_HEADOK.)
S_HEADOK:
 LD HL,0
S_HEADOK_NEXT:
 PUSH HL
 XOR A
 LD DE,K_XFER
 LD BC,256
 CALL EM_READ
 POP HL
 LD A,H
 OR L
 JR NZ,S_HEADOK_ZERO
 LD DE,K_XFER                   ; the first 256: the magic, then cleared here
 LD BC,EM_MAGIC                 ;  so that all 256 are checked for 0
S_HEADOK_CMP:
 LD A,(BC)
 EX DE,HL
 CP (HL)
 LD (HL),0
 EX DE,HL
 SCF
 RET NZ
 INC DE
 INC BC
 LD A,E
 CP K_XFER+8 & 0FFH
 JR NZ,S_HEADOK_CMP
S_HEADOK_ZERO:
 LD DE,K_XFER
 LD B,0
S_HEADOK_Z:
 LD A,(DE)
 OR A
 SCF
 RET NZ
 INC DE
 DJNZ S_HEADOK_Z
 INC H                          ; the next 256
 LD A,H
 CP EM_HEAD_SIZE/256
 JR C,S_HEADOK_NEXT
 OR A
 RET

; A RAM disk's marks at the start of any 64K of the EMM (LSX's EMM n moves
; E: by 64K). Z: one is there. (The IDE's EM_FINDDISK.)
S_FINDDISK:
 XOR A
S_FINDDISK_64K:
 LD (EM_DISKAT),A
 LD HL,S_DISKMARKS
S_FINDDISK_MARK:
 LD A,(HL)
 INC HL
 CP 0FFH
 JR Z,S_FINDDISK_NEXT
 PUSH HL
 LD H,A
 LD L,0
 LD A,(EM_DISKAT)
 CALL EM_PEEK
 LD C,A
 POP HL
 LD A,(HL)
 INC HL
 CP C
 RET Z
 JR S_FINDDISK_MARK
S_FINDDISK_NEXT:
 LD A,(EM_DISKAT)
 INC A
 CALL EM_BANKIN
 JR C,S_FINDDISK_64K
 OR 1                           ; NZ
 RET

; (address bits 8-15, the byte that marks a RAM disk there); 0FFH ends
S_DISKMARKS:
 DB 000H,0EBH, 002H,0EBH, 002H,0FEH, 004H,0FEH, 0FFH

; ---- the DMA for the EMM -----------------------------------------
; This is the X1 IDE's KS_DMAPROBE (src/x1/kernel/KSTART.ASM), with PG_DATA's
; place in the EMM where the IDE uses PG_DEMO's. On a turbo (LSX's _CTC is
; its own CTC), with X1_DMA: EM_DMAON = 1 if the DMA copies the EMM right,
; here, before the storage has its contents. The DMA writes 512 bytes of a
; pattern to PG_DATA's place, and the CPU writes a mark after them; all 513 read back by the CPU; then the 512 read by the
; DMA elsewhere, the next byte by the CPU (the mark: the port moved exactly
; 512 each time: a DMA that moves N + 1 or N - 1 bytes is not used). Any
; difference, or no DMA (a plain X1: nothing answers): EM_DMAON stays 0.
S_PROBE_A     EQU WIN_BASE          ; the pattern (512), read back (513), by DMA (512)
S_PROBE_B     EQU WIN_BASE+0400H
S_PROBE_C     EQU WIN_BASE+0800H
S_DMAPROBE:
 LD A,X1_DMA
 OR A
 RET Z
 LD HL,(LSX_CTC)
 LD DE,TURBO_CTC2
 OR A
 SBC HL,DE
 RET NZ
 LD HL,S_PROBE_A               ; the pattern: each byte its address's two
S_PROBE_FILL:                  ;  halves added (not 0FFH: a port nobody
 LD A,H                         ;  answers reads 0FFH)
 ADD A,L
 INC A
 LD (HL),A
 INC HL
 LD A,H
 CP (S_PROBE_A+0200H)/256
 JR NZ,S_PROBE_FILL
 XOR A                          ; past the pattern and past where the DMA
 LD (S_PROBE_A+0200H),A        ;  reads to: 0, not the mark (a DMA moving
 LD (S_PROBE_C+0200H),A        ;  more than N is seen)
 LD HL,S_PROBE_A               ; where the DMA reads to: each byte not the
 LD DE,S_PROBE_C               ;  pattern's (a byte not written is seen)
 LD BC,0200H
S_PROBE_NOT:
 LD A,(HL)
 CPL
 LD (DE),A
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,S_PROBE_NOT
 CALL S_PROBE_AT               ; and in the EMM there first, by the CPU (not
 LD DE,S_PROBE_C               ;  the last start's pattern: a write the DMA
 LD BC,0201H                    ;  left out is seen)
 CALL EM_WRITE
 LD A,1
 LD (EM_DMAON),A
 CALL EM_FORGET
 CALL S_PROBE_AT
 LD DE,S_PROBE_A
 LD BC,0200H
 CALL EM_WRITE                  ; by DMA
 LD BC,EM_DATA
 LD A,05AH                      ; the mark, by the CPU
 OUT (C),A
 XOR A
 LD (EM_DMAON),A
 CALL EM_FORGET
 CALL S_PROBE_AT
 LD DE,S_PROBE_B
 LD BC,0201H
 CALL EM_READ                   ; all back by the CPU
 LD A,(S_PROBE_B+0200H)
 CP 05AH
 RET NZ
 LD HL,S_PROBE_B
 CALL S_PROBE_SAME
 RET NZ
 LD A,1
 LD (EM_DMAON),A
 CALL EM_FORGET
 CALL S_PROBE_AT
 LD DE,S_PROBE_C
 LD BC,0200H
 CALL EM_READ                   ; by DMA
 LD BC,EM_DATA
 IN A,(C)                       ; the next, by the CPU: the mark
 CP 05AH
 JR NZ,S_PROBE_NO
 LD A,(S_PROBE_C+0200H)        ; nothing past the 512
 OR A
 JR NZ,S_PROBE_NO
 LD HL,S_PROBE_C
 CALL S_PROBE_SAME
 JR NZ,S_PROBE_NO
 JP EM_FORGET
S_PROBE_NO:
 XOR A
 LD (EM_DMAON),A
 JP EM_FORGET
; -> A:HL = PG_DATA's EMM address.
S_PROBE_AT:
 LD E,PG_DATA
 JP EM_PAGEADDR
; HL = 512 bytes: the pattern? Z: yes.
S_PROBE_SAME:
 LD DE,S_PROBE_A
 LD BC,0200H
S_PROBE_SAMENEXT:
 LD A,(DE)
 CP (HL)
 RET NZ
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,S_PROBE_SAMENEXT
 RET

; ---- the source ------------------------------------------------------------------
; The source (its name in the compiler's current folder: A_START) into
; PG_TEXT (up to 64K - 1); K_FAIL when it cannot be read or is too long.
T_LOAD:
 LD HL,(A_START)
 LD B,FA_READ
 CALL K_FOPEN
 LD HL,T_MSG_NOSRC
 JP C,K_FAIL
 LD (T_HANDLE),A
 LD HL,0
 LD (T_TEXTLEN),HL
 LD E,PG_TEXT
T_LOAD_PAGE:
 PUSH DE
 LD A,(T_HANDLE)
 LD HL,0
 LD BC,02000H
 CALL K_FREAD
 POP DE
 LD HL,T_MSG_READ
 JP C,K_FAIL
 LD HL,(T_TEXTLEN)
 ADD HL,BC
 LD (T_TEXTLEN),HL
 LD A,B
 CP 020H
 JR NZ,T_LOAD_END               ; a short page: the end of the file
 INC E
 LD A,E
 CP PG_TEXT+PG_TEXTN
 JR NZ,T_LOAD_PAGE
 LD HL,T_MSG_LONG               ; 64K or more
 JP K_FAIL
T_LOAD_END:
 LD A,(T_HANDLE)
 JP K_FCLOSE

S_ROOTPATH:  DB "/",0
S_EMPTY:     DB 0
S_HOMEPATH:  DB "/SLANGIDE",0
S_DATFILE:   DB "/SLANG.DAT",0
S_HSTART:    DW 0                   ; the folder LSX was in
S_HCL:       DW 0                   ; the folder whose name is looked for
S_HPL:       DW 0                   ;  and its parent
S_HPTR:      DW 0                   ; the path's first character (made from the end)
S_HNAME         EQU A_COMBASE+64
S_HBUF          EQU S_HNAME+13
S_HBUF_END      EQU S_HBUF+K_HOME_MAX+16    ; (a NUL there: S_WALK)
S_PATH          EQU S_HBUF_END+1    ; S_WALK's path ("/A/B")
S_HERE0         EQU S_PATH+K_HOME_MAX+18    ; the current drive's current folder
S_DATNAME       EQU S_HERE0+K_PATH_MAX+1    ; "X:/A/B/SLANG.DAT" (D_RAMAGAIN too)
S_DIRBUF        EQU S_DATNAME+K_PATH_MAX+16
S_DIRBUF_END    EQU S_DIRBUF+K_PATH_MAX+16
K_LOW_END       EQU S_DIRBUF_END+1  ; (tools/build.py: by CSTK_LOW)
