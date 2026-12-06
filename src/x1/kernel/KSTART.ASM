; x1 kernel - the start-up part: run once, at KS_BASE (see
; KERNEL.ASM). K_COLD, the storage's start (EM_SETUP and the RAM disk's
; search) and the swap file's making (SWP.ASM's start-up half).

; The start (K_COLD has put this part here).
KS_COLD:
 LD A,I                         ; P/V = IFF2: were interrupts allowed?
 DI
 LD A,0
 JP PO,K_COLD_DI
 INC A
K_COLD_DI:
 LD (K_IFF),A
 LD SP,K_STACK_TOP
 LD HL,0                        ; LSX's page 0, as it was
 LD DE,K_PAGE0
 LD BC,8
 LDIR
 LD HL,00066H
 LD BC,3
 LDIR
 LD A,I
 LD (K_IREG),A
 XOR A
 LD (K_STAGE),A
 CALL KS_LSXVER                 ; (LSX-Dodgers 1.62c or later for the X1: else back)
 LD HL,K_WBOOT                  ; LSX's warm boot from now: LSX's state back
 LD (00001H),HL                 ;  first
 CALL K_KEYSOFF                 ; the sub CPU's key interrupt off
 LD DE,K_MSG_NOKEYS
 JP C,K_ABORT
 CALL KS_HOMEHERE               ; no folder on the command line: LSX's
 JP C,K_ABORT                   ;  current one's path there
 CALL K_HOME                    ; the home folder
 JP C,KS_HOMEBACK
 CALL KS_HOMESAME               ; (the folder found is the one started in)
 JP C,KS_HOMEBACK
 CALL KS_DIGITAL                ; (a turboZ's palette)
 CALL S_INIT
 LD HL,K_STAGE
 SET KS_SCREEN,(HL)
 CALL EM_SETUP                  ; the storage
 JP C,K_ABORT
 LD HL,K_STAGE
 SET KS_EMM,(HL)
 LD A,(KS_HDON)                 ; (the hard disk's storage: no EMM to try)
 OR A
 CALL Z,KS_DMAPROBE             ; the turbo's DMA for the EMM
 LD E,7                         ; G: holds LSX's RAM disk (the graphics
 LD C,01BH                      ;  memory)? Then nothing clears the graphics
 CALL K_BDOSCALL                ; : FFH no disk
 INC A
 LD (K_GDISK),A
 CALL D_LOAD                    ; SLANGIDE.DAT into the storage
 JP C,K_ABORT
 LD A,(KS_HDON)                 ; the hard disk's: D_COPY as it was, the
 OR A                           ;  fill the files', the files kept from now
 CALL NZ,KS_HDAFTER
 CALL KS_LIBBGONE               ; (the built libraries' pages this DAT has not)
 CALL KS_NOMAP                  ; (no map until this start's compile)
 LD A,COMP_EDITOR               ; the editor (a DAT without it: the demo, as
 LD B,0                         ;  the tests' DATs)
 JP K_RUNCOMP


; Start-up: the storage ready, or a message for K_ABORT (DE, CF):
; the EMM as it is (an E: holding a RAM disk gets the swap file).
; The EMM is used only after the person says so, unless it starts with the
; IDE's header (EMM keeps its contents through an IPL reset, and some EMM
; keeps them with the power off: what is there may be someone's).
EM_SETUP:
 CALL EM_INIT
 CALL EM_MEASURE
 LD A,X1_HDDONLY                ; (a build to try the hard disk's form on a
 OR A                           ;  machine with an EMM: layout.inc)
 JP NZ,HD_SETUP
 LD HL,(EM_SIZE)
 LD A,(EM_SIZE+2)
 OR H
 OR L
 JP Z,HD_SETUP                  ; no EMM: a hard disk's files
 LD E,5                         ; E: holds a RAM disk: the pages in a file on it
 LD C,01BH                      ;  (no room on it, and the EMM too small even as
 CALL K_BDOSCALL                ;  it is: SW_SETUP goes to EM_SETUP_SMALL)
 CP 0FFH
 JP NZ,SW_SETUP
 CALL EM_RAWSMALL               ; enough for every page?
 JP C,EM_SETUP_SMALL
 CALL EM_HEADOK                 ; the header there already?
 JR C,EM_SETUP_ASK
 CALL EM_FINDDISK               ; the IDE's, unless E: was formatted over it
 JR Z,EM_SETUP_DISK             ;  since
 JP EM_SETUP_SAY                ; the IDE's: use it
EM_SETUP_ASK:
 CALL EM_FINDDISK
 JR Z,EM_SETUP_DISK
EM_SETUP_PLAIN:
 LD HL,K_ASK_EMM
 JR EM_SETUP_Q
EM_SETUP_DISK:
 LD HL,K_STAGE
 SET KS_DISKSEEN,(HL)
 LD HL,K_ASK_DISK
EM_SETUP_Q:
 CALL K_PUTS
 CALL K_PRESENT
EM_SETUP_KEY:
 CALL K_GETKEY
 OR 020H                        ; (letters: either case)
 CP 'n'
 LD DE,K_MSG_EMMKEPT
 SCF
 RET Z
 CP 'y'
 JR NZ,EM_SETUP_KEY
 LD HL,K_STAGE                  ; yes: a RAM disk there goes at the end
 BIT KS_DISKSEEN,(HL)
 JR Z,EM_SETUP_HEAD
 SET KS_ERASED,(HL)
EM_SETUP_HEAD:
 XOR A                          ; 0-5FFH of every 64K: 0 (a RAM disk there is
EM_SETUP_HEAD_64K:              ;  gone now, before any page is written)
 LD (EM_BANK),A
 LD HL,0
 LD E,0
 LD BC,EM_HEAD_SIZE
 CALL EM_FILL
 LD A,(EM_BANK)
 INC A
 CALL EM_BANKIN
 JR C,EM_SETUP_HEAD_64K
 LD HL,0
 XOR A
 LD DE,EM_MAGIC
 LD BC,8
 CALL EM_WRITE
EM_SETUP_SAY:                   ; said, as the SWP and the hard disk's forms (the
 LD HL,K_MSG_EMMUSE             ;  DAT's load after it is long: not a blank screen)
 CALL K_PUTS
 CALL K_PRESENT
 OR A
 RET

; The EMM as it is (EM_PT_RAW: it writes only EM_PT, which SW_SETUP and
; HD_SETUP make again for theirs) too small for every page? CF: yes.
EM_RAWSMALL:
 CALL EM_PT_RAW
 LD HL,(EM_SIZE)
 LD DE,(EM_RAWEND)
 LD A,(EM_SIZE+2)
 OR A
 SBC HL,DE
 LD HL,EM_RAWEND+2
 SBC A,(HL)
 RET

; Too small for the pages (a 320KB EMM; with E: on it, E: has no room for the
; swap file either): the hard disk's files, when the IDE's folder is on one;
; else said as the EMM's.
EM_SETUP_SMALL:
 LD HL,K_MSG_EMMHDD
 LD DE,K_MSG_SMALLEMM
; The EMM not used (too small, or no room on E:): HL said, then the hard
; disk's files (HD_SETUP; the EMM is not touched: a RAM disk on it stays).
; When the IDE's folder is not on a hard disk (or no room below LSX for its
; code), DE is the message instead of HD_SETUP's; any other refusal of the
; hard disk's is its own.
EM_SETUP_HDD:
 PUSH DE
 CALL K_PUTS
 CALL K_PRESENT
 CALL HD_SETUP
 POP HL                         ; (the message instead)
 RET NC
 PUSH HL
 LD HL,K_MSG_NOSTORE
 OR A
 SBC HL,DE
 POP HL
 SCF
 RET NZ
 EX DE,HL
 RET

; 0-5FFH of the EMM: the IDE's header, EM_MAGIC and then 0 only? CF: not.
EM_HEADOK:
 LD HL,0
EM_HEADOK_NEXT:
 PUSH HL
 XOR A
 LD DE,K_XFER
 LD BC,256
 CALL EM_READ
 POP HL
 LD A,H
 OR L
 JR NZ,EM_HEADOK_ZERO
 LD DE,K_XFER                   ; the first 256: the magic, then cleared here
 LD BC,EM_MAGIC                 ;  so that all 256 are checked for 0
EM_HEADOK_CMP:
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
 JR NZ,EM_HEADOK_CMP
EM_HEADOK_ZERO:
 LD DE,K_XFER
 LD B,0
EM_HEADOK_Z:
 LD A,(DE)
 OR A
 SCF
 RET NZ
 INC DE
 DJNZ EM_HEADOK_Z
 INC H                          ; the next 256
 LD A,H
 CP EM_HEAD_SIZE/256
 JR C,EM_HEADOK_NEXT
 OR A
 RET

; A RAM disk's marks at the start of any 64K of the EMM (LSX's EMM n moves
; E: by 64K): EM_DISKMARKS. Z: one is there; EM_DISKAT = that 64K (bits
; 16-23). The IDE's own 0-5FFH holds only its magic and 0.
EM_FINDDISK:
 XOR A
EM_FINDDISK_64K:
 LD (EM_DISKAT),A
 LD HL,EM_DISKMARKS
EM_FINDDISK_MARK:
 LD A,(HL)
 INC HL
 CP 0FFH
 JR Z,EM_FINDDISK_NEXT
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
 JR EM_FINDDISK_MARK
EM_FINDDISK_NEXT:
 LD A,(EM_DISKAT)
 INC A
 CALL EM_BANKIN
 JR C,EM_FINDDISK_64K
 OR 1                           ; NZ
 RET

; (address bits 8-15, the byte that marks a RAM disk there); 0FFH ends
EM_DISKMARKS:
 DB 000H,0EBH, 002H,0EBH, 002H,0FEH, 004H,0FEH, 0FFH

; Start-up with E: there. CF: DE = message for K_ABORT. NC: EM_PT is set.
SW_SETUP:
 LD HL,0
 LD (SW_OLDSECTORS),HL
 XOR A
 LD (SW_LEFT),A
 LD DE,SW_FCB                   ; a file of that name that is not the IDE's
 CALL SW_FCBSET                 ;  stays (and the IDE does not start)
 LD C,00FH
 CALL K_BDOSCALL
 OR A
 JR NZ,SW_SETUP_FREE_NAME
 CALL SW_READHEAD
 LD HL,K_MSG_SWPNOT
 CALL NC,SW_REUSE               ; ours: used again? (A = 0: yes, 1: no; CF
 PUSH AF                        ;  and HL: not read or written, left as it is)
 PUSH HL
 LD DE,SW_FCB
 LD C,010H
 CALL K_BDOSCALL
 POP DE
 OR A                           ; not closed (it may have been written):
 JR Z,SW_SETUP_CLOSED0          ;  left as it is
 POP AF
 LD DE,K_MSG_SWPREAD
 SCF
 RET
SW_SETUP_CLOSED0:
 POP AF
 RET C
 OR A
 JR Z,SW_SETUP_USED
 LD A,1                         ; ours, not to be used again: it may go (13H
 LD (SW_OURS),A                 ;  below)
 JR SW_SETUP_ROOM
SW_SETUP_USED:
 LD HL,K_MSG_SWPUSE
 CALL K_PUTS
 CALL K_PRESENT
 JP SW_SETUP_READY
SW_SETUP_FREE_NAME:             ; not opened: is the name free, or could it not
 XOR A                          ;  be opened? (then it is left alone)
 LD (SW_OURS),A
 LD DE,K_XFER
 LD C,01AH
 CALL K_BDOSCALL
 LD DE,SW_FCB
 CALL SW_FCBSET
 LD (IX+FCB_ATTRMASK),0FFH      ; any entry of that name (hidden, a folder...)
 LD C,011H                      ; (seen to be free: LSX's E: does not fail to
 CALL K_LOOKUP                  ;  read, but a lookup that could not tell
 PUSH AF                        ;  leaves it as it is too)
 LD BC,0FF5FH                   ; (LSX keeps 11H's entry: drop it)
 LD D,0FFH
 CALL K_BDOSCALL
 POP AF
 LD DE,K_MSG_SWPNOT
 RET C                          ; could not tell: not touched
 SCF
 RET Z                          ; it is there: not opened, not touched
SW_SETUP_ROOM:
 LD E,5                         ; room for it, in clusters (with an old one of
 LD C,01BH                      ;  ours gone first)? A = sectors a cluster,
 CALL K_BDOSCALL                ;  HL = free clusters
 LD (SW_PERCL),A
 LD (SW_FREECL),HL
 LD HL,(SW_OLDSECTORS)          ; the old file's clusters (rounded up)
 CALL SW_CLUSTERS
 LD DE,(SW_FREECL)
 ADD HL,DE
 JR NC,SW_SETUP_FREEOK
 LD HL,0FFFFH
SW_SETUP_FREEOK:
 PUSH HL
 LD HL,SW_SECTORS+1             ; the new file's clusters
 CALL SW_CLUSTERS
 EX DE,HL
 POP HL
 OR A
 SBC HL,DE
 JP C,SW_SETUP_NOROOM
 LD A,(SW_OURS)                 ; ours from before: it goes first
 OR A
 JR Z,SW_SETUP_MAKE
 LD DE,SW_FCB
 CALL SW_FCBSET
 LD C,013H
 CALL K_BDOSCALL
 OR A
 LD DE,K_MSG_SWPNOT
 SCF
 RET NZ
SW_SETUP_MAKE:
 LD A,1                         ; being made (the name is free here: an old one
 LD (SW_MAKING),A               ;  of ours is gone, another's refused): a warm
 LD DE,SW_FCB                   ;  boot from now removes it)
 CALL SW_FCBSET
 LD C,016H
 CALL K_BDOSCALL
 OR A
 LD DE,K_MSG_SWPROOM
 SCF
 RET NZ
 LD A,1
 LD (SW_OWN),A
 XOR A                          ; (ours now: no longer only being made)
 LD (SW_MAKING),A
 CALL SW_NONCE
 LD HL,K_MSG_SWPMAKE            ; (a while on a full E:: said, not silent)
 CALL K_PUTS
 CALL K_PRESENT
 CALL SW_WRITE                  ; header and tagged sectors
 LD A,0
 RLA
 LD (SW_FAILED),A               ; 1: not all written
 LD DE,SW_FCB
 LD C,010H
 CALL K_BDOSCALL
 OR A
 JR Z,SW_SETUP_CLOSED
 LD A,1                         ; not closed: not usable
 LD (SW_FAILED),A
SW_SETUP_CLOSED:
 LD BC,0FF5FH                   ; written out; LSX's buffers dropped
 LD D,0FFH
 CALL K_BDOSCALL
 OR A
 JR Z,SW_SETUP_FLUSHED
 LD A,1
 LD (SW_FAILED),A
SW_SETUP_FLUSHED:
 LD A,(SW_FAILED)
 OR A
 LD DE,K_MSG_SWPROOM
 SCF
 RET NZ
 LD HL,K_MSG_SWPFIND
 CALL K_PUTS
 CALL K_PRESENT
 CALL SW_FIND                   ; where the tags are
 LD DE,K_MSG_SWPSPLIT
 RET C
 CALL SW_TABLE                  ; the table in its header, for the next start
; Ready, made now or used again: kept from now (the next start uses it; the
; text in it can be got back after an IPL reset). SW_DONE removes nothing,
; F_SWAPNAME refuses the name always, HI_SWP (SW_OWN) 0: the editor writes
; its record as in the EMM's form. Before D_LOAD: a start that fails after
; this leaves the file (with a text to get back) as it is.
SW_SETUP_READY:
 LD A,0C9H                      ; (RET)
 LD (SW_DONE),A
 LD HL,F_SWAPNAME               ; (LD A,1 / NOP for LD A,(SW_OWN))
 LD (HL),03EH
 INC HL
 LD (HL),1
 INC HL
 LD (HL),0
 XOR A
 LD (SW_OWN),A
 RET

; The open SW_FCB's first record: the IDE's header? CF: not ours. Ours:
; SW_OLDSECTORS = its size in sectors (it goes before the new one is made).
SW_READHEAD:
 LD IX,SW_FCB
 XOR A
 LD (IX+FCB_RANDOM),A
 LD (IX+FCB_RANDOM+1),A
 LD (IX+FCB_RANDOM+2),A
 LD (IX+FCB_RANDOM+3),A
 LD DE,K_XFER
 LD C,01AH
 CALL K_BDOSCALL
 LD DE,SW_FCB
 LD HL,16
 LD C,027H
 CALL K_BDOSCALL
 OR A                           ; A = 0 and HL = 16 (a failure may leave HL
 SCF                            ;  as it was)
 RET NZ
 LD A,H
 OR A
 SCF
 RET NZ
 LD A,L
 CP 16
 SCF
 RET NZ                         ; not 16 bytes: not ours
 LD HL,K_XFER                   ; the IDE's: SW_MAGIC, a nonce, EM_NPAGES, 0 0 0
 LD DE,SW_MAGIC
 LD B,8
SW_READHEAD_CMP:
 LD A,(DE)
 CP (HL)
 SCF
 RET NZ
 INC HL
 INC DE
 DJNZ SW_READHEAD_CMP
 LD A,(K_XFER+12)              ; its pages: 1-PG_MAX (an earlier version's
 DEC A                          ;  file has another count: the IDE's too,
 CP PG_MAX                      ;  it goes)
 CCF
 RET C
 LD HL,(K_XFER+13)
 LD A,(K_XFER+15)
 OR H
 OR L
 SCF
 RET NZ
 LD HL,(SW_FCB+16)              ; its size: bytes 16-19 of the FCB
 LD A,(SW_FCB+18)
 LD B,9                         ; / 512
SW_READHEAD_DIV:
 SRL A
 RR H
 RR L
 DJNZ SW_READHEAD_DIV
 LD A,(SW_FCB+16)               ; a part sector counts as one
 OR A
 JR NZ,SW_READHEAD_UP
 LD A,(SW_FCB+17)
 AND 1
 JR Z,SW_READHEAD_SET
SW_READHEAD_UP:
 INC HL
SW_READHEAD_SET:
 LD (SW_OLDSECTORS),HL
 OR A
 RET

; The open SW_FCB, the IDE's (SW_READHEAD): used again? Its header's bytes
; 16-185 (SW_TABLE): where the header is in the EMM, EM_PT, their CRC; 186-
; 189 a count. Used when its pages and size are this IDE's, the CRC is
; right, the header is there in the EMM, and the count + 1 written through
; LSX shows there (the header there is this file's, not one left in free
; clusters by a file that was copied). A = 0: EM_PT set; A = 1:
; not (made again); CF: not read or written (left as it is), HL = message.
SW_REUSE:
 CALL SW_REUSE_TRY
 LD HL,K_MSG_SWPREAD
 RET
SW_REUSE_TRY:
 LD HL,(SW_FCB+16)              ; its size, exactly (the header and the
 LD DE,0200H+(EM_NPAGES-EM_NPAGES/8*8)*2000H ;  pages; the pages' count: below)
 OR A
 SBC HL,DE
 JP NZ,SW_REUSE_NO
 LD HL,(SW_FCB+18)
 LD DE,EM_NPAGES/8
 SBC HL,DE
 JP NZ,SW_REUSE_NO
 LD DE,SW_SECTOR
 LD C,01AH
 CALL K_BDOSCALL
 LD HL,0                        ; (SW_READHEAD left it at 16)
 LD (SW_FCB+FCB_RANDOM),HL
 LD DE,SW_FCB
 LD HL,SW_HEADLEN+4
 LD C,027H
 CALL K_BDOSCALL
 OR A
 SCF
 RET NZ
 LD DE,SW_HEADLEN+4
 OR A
 SBC HL,DE
 SCF
 RET NZ                         ; (8K or more there: not all is an error)
 LD A,(SW_SECTOR+12)
 CP EM_NPAGES
 JP NZ,SW_REUSE_NO
 CALL SW_TABCRC
 LD HL,(SW_SECTOR+SW_HEADLEN-2)
 OR A
 SBC HL,DE
 JP NZ,SW_REUSE_NO
 LD HL,(SW_SECTOR+16)           ; the header where the table says, all
 LD A,(SW_SECTOR+18)            ;  of what was read (the count too: a copy
 LD DE,SW_SECTOR+256            ;  of an older count elsewhere is not this
 LD BC,SW_HEADLEN+4             ;  one)?
 CALL EM_READ
 LD HL,SW_SECTOR
 LD DE,SW_SECTOR+256
 LD B,SW_HEADLEN+4
 CALL SW_SAME
 JR NZ,SW_REUSE_NO
 LD HL,SW_SECTOR+SW_HEADLEN+3   ; the count + 1, through LSX
 LD B,4
SW_REUSE_INC:
 INC (HL)
 JR NZ,SW_REUSE_INCD
 DEC HL
 DJNZ SW_REUSE_INC
SW_REUSE_INCD:
 LD DE,SW_SECTOR+SW_HEADLEN
 LD C,01AH
 CALL K_BDOSCALL
 LD HL,SW_HEADLEN
 LD (SW_FCB+FCB_RANDOM),HL
 LD DE,SW_FCB
 LD HL,4
 LD C,026H
 CALL K_BDOSCALL
 OR A
 SCF
 RET NZ
 LD A,H                         ; (all 4)
 OR A
 SCF
 RET NZ
 LD A,L
 CP 4
 SCF
 RET NZ
SW_REUSE_FLUSH:                 ; (after the count's 26H)
 LD BC,0FF5FH                   ; written out, LSX's buffers dropped
 LD D,0FFH
 CALL K_BDOSCALL
 OR A
 SCF
 RET NZ
SW_REUSE_LOOK:                  ; (after the count's 26H and the 5FH)
 LD HL,(SW_SECTOR+16)           ; there in the EMM?
 LD A,(SW_SECTOR+18)
 LD DE,SW_HEADLEN
 ADD HL,DE
 ADC A,0
 LD DE,SW_SECTOR+256
 LD BC,4
 CALL EM_READ
 LD HL,SW_SECTOR+SW_HEADLEN
 LD DE,SW_SECTOR+256
 LD B,4
 CALL SW_SAME
 JR NZ,SW_REUSE_NO
 LD HL,SW_SECTOR+19             ; used: its table
 LD DE,EM_PT
 LD BC,PG_MAX*3
 LDIR
 XOR A
 RET
SW_REUSE_NO:
 LD A,1
 OR A
 RET

; After SW_FIND (made now): the header's bytes 16-185 (where the header is,
; EM_PT, their CRC) written in the EMM where it is (LSX has none of it in its
; buffer: closed, 5FH; 186-189, the count, stay 0).
SW_TABLE:
 LD HL,SW_HEADAT
 LD DE,SW_SECTOR+16
 LD BC,3
 LDIR
 LD HL,EM_PT
 LD BC,PG_MAX*3
 LDIR
 CALL SW_TABCRC
 LD (SW_SECTOR+SW_HEADLEN-2),DE
 LD HL,(SW_HEADAT)
 LD A,(SW_HEADAT+2)
 LD DE,16
 ADD HL,DE
 ADC A,0
 LD DE,SW_SECTOR+16
 LD BC,SW_HEADLEN-16
 JP EM_WRITE

; DE = the CRC-16 of SW_SECTOR's bytes 16 to SW_HEADLEN-3.
SW_TABCRC:
 LD HL,SW_SECTOR+16
 LD BC,SW_HEADLEN-18
 LD DE,0FFFFH
SW_TABCRC_NEXT:
 LD A,(HL)
 CALL KS_CRC
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,SW_TABCRC_NEXT
 RET

; HL = sectors -> HL = clusters of SW_PERCL sectors, rounded up.
SW_CLUSTERS:
 LD A,(SW_PERCL)
 OR A
 RET Z                          ; (no RAM disk answer: as sectors)
 LD E,A
 LD D,0
 LD BC,0
 LD A,H
 OR L
 JR Z,SW_CLUSTERS_END
SW_CLUSTERS_NEXT:
 INC BC
 OR A
 SBC HL,DE
 JR Z,SW_CLUSTERS_END
 JR NC,SW_CLUSTERS_NEXT
SW_CLUSTERS_END:
 LD H,B
 LD L,C
 RET

; No room on E: for the swap file (nothing made yet): the hard disk's files
; when the IDE's folder is on one (EM_SETUP_HDD, returning to EM_SETUP's
; caller; E:'s files stay), said as an EMM too small even as it is (a 320KB
; one: E: on it can never hold the file) or as E: without room; with no hard
; disk, said as the EMM's or as E:'s (make room, or FORMAT E:).
SW_SETUP_NOROOM:
 CALL EM_RAWSMALL
 JP C,EM_SETUP_SMALL
 LD HL,K_MSG_EROOMHDD
 LD DE,K_MSG_SWPROOM
 JP EM_SETUP_HDD

; This start's nonce: one more than every nonce of a tag in the EMM now
; (tags of earlier starts stay in E:'s free clusters, and an IPL reset or a
; crash may leave a file's: the same nonce again would make them look like
; this start's). Bytes 4-7 after "SLSW", compared as a 32-bit number, high
; byte first (the header's "HEAD" counts too: harmless).
SW_NONCE:
 LD HL,SW_NONCEV
 LD B,4
SW_NONCE_ZERO:
 LD (HL),0
 INC HL
 DJNZ SW_NONCE_ZERO
 LD HL,0
 XOR A
SW_NONCE_NEXT:
 LD (SW_AT),HL
 LD (SW_AT+2),A
 LD DE,SW_SECTOR
 LD BC,12                       ; (a tag's nonce at 4, a header's at 8)
 CALL EM_READ
 LD HL,SW_SECTOR
 LD DE,SW_TAG
 LD B,4
 CALL SW_SAME                   ; (HL: its nonce)
 JR Z,SW_NONCE_SEEN
 LD HL,SW_SECTOR                ; a header's too (kept: they stay in free
 LD DE,SW_MAGIC                 ;  clusters)
 LD B,8
 CALL SW_SAME
 JR NZ,SW_NONCE_ON
SW_NONCE_SEEN:
 PUSH HL                        ; greater than the largest so far?
 LD DE,SW_NONCEV
 LD B,4
SW_NONCE_CMP:
 LD A,(DE)
 CP (HL)
 JR C,SW_NONCE_TAKE             ; ours < this one
 JR NZ,SW_NONCE_KEEP            ; ours > this one
 INC HL
 INC DE
 DJNZ SW_NONCE_CMP
SW_NONCE_KEEP:
 POP HL
 JR SW_NONCE_ON
SW_NONCE_TAKE:
 POP HL
 LD DE,SW_NONCEV
 LD BC,4
 LDIR
SW_NONCE_ON:
 LD HL,(SW_AT)
 LD A,(SW_AT+2)
 LD DE,512
 ADD HL,DE
 ADC A,0
 LD B,A
 LD DE,(EM_SIZE)
 PUSH HL
 OR A
 SBC HL,DE
 LD A,B
 LD DE,(EM_SIZE+2)
 SBC A,E
 POP HL
 LD A,B
 JR C,SW_NONCE_NEXT
 LD HL,SW_NONCEV+3              ; + 1
 LD B,4
SW_NONCE_INC:
 INC (HL)
 RET NZ
 DEC HL
 DJNZ SW_NONCE_INC
 RET

; The header, then SW_SECTORS sectors with their tags, through the BDOS:
; made 16 at a time (8K) in the window's RAM (nothing is in the window at
; start-up) and written with one 26H each (HL = the bytes: LSX's 26H).
; CF: the disk did not take it all.
SW_WRITE:
 LD DE,SW_BUF
 LD C,01AH
 CALL K_BDOSCALL
 LD HL,0                        ; the next sector to make (0: the header)
 LD (SW_NUM),HL
SW_WRITE_BLOCK:
 LD DE,SW_BUF
 XOR A
 LD (SW_INBUF),A
SW_WRITE_MAKE:
 PUSH DE                        ; the sector at DE: 0, then its head
 LD H,D
 LD L,E
 INC DE
 LD (HL),0
 LD BC,511
 LDIR
 POP DE
 PUSH DE
 LD HL,(SW_NUM)
 LD A,H
 OR L
 JR NZ,SW_WRITE_TAG
 LD HL,SW_MAGIC                 ; the header: magic, nonce, pages
 LD BC,8
 LDIR
 LD HL,SW_NONCEV
 LD BC,4
 LDIR
 LD A,EM_NPAGES
 LD (DE),A
 JR SW_WRITE_MADE
SW_WRITE_TAG:                   ; a sector: its tag ("SLSW", nonce, number)
 LD HL,SW_TAG
 LD BC,4
 LDIR
 LD HL,SW_NONCEV
 LD BC,4
 LDIR
 LD HL,(SW_NUM)
 EX DE,HL
 LD (HL),E
 INC HL
 LD (HL),D
SW_WRITE_MADE:
 POP DE
 INC D                          ; the next 512 bytes
 INC D
 LD HL,SW_INBUF
 INC (HL)
 LD HL,(SW_NUM)
 INC HL
 LD (SW_NUM),HL
 LD BC,SW_SECTORS+1
 OR A
 SBC HL,BC
 JR NC,SW_WRITE_OUT             ; all made
 LD A,(SW_INBUF)
 CP 16
 JR C,SW_WRITE_MAKE
SW_WRITE_OUT:
 LD A,(SW_INBUF)                ; HL = 512 * the sectors in the buffer
 ADD A,A
 LD H,A
 LD L,0
 PUSH HL
 LD DE,SW_FCB
 LD C,026H
 CALL K_BDOSCALL
 POP DE
 OR A
 SCF
 RET NZ                         ; not all written
 OR A
 SBC HL,DE                      ; the bytes written - asked
 SCF
 RET NZ
 LD HL,(SW_NUM)
 LD BC,SW_SECTORS+1
 OR A
 SBC HL,BC
 JP C,SW_WRITE_BLOCK
 OR A                           ; all of them (NC)
 RET

; Read the EMM at every 512 bytes; a tag of this start puts its sector's
; address into SW_ADDRS (3 bytes each, 0FFH in the top byte: not seen).
; Then every page's 16 sectors in a row -> EM_PT. CF: a page is not whole.
SW_FIND:
 LD HL,SW_ADDRS
 LD BC,SW_SECTORS*3
SW_FIND_CLEAR:
 LD (HL),0FFH
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,SW_FIND_CLEAR
 LD A,0FFH                      ; this start's header: not seen yet
 LD (SW_HEADAT+2),A
 LD HL,0                        ; A:HL = the address read
 XOR A
SW_FIND_NEXT:
 LD (SW_AT),HL
 LD (SW_AT+2),A
 LD DE,SW_SECTOR
 LD BC,16
 CALL EM_READ
 LD HL,SW_SECTOR                ; this start's tag?
 LD DE,SW_TAG
 LD B,4
 CALL SW_SAME
 JR NZ,SW_FIND_HEAD
 LD DE,SW_NONCEV
 LD B,4
 CALL SW_SAME
 JR NZ,SW_FIND_ON
 LD E,(HL)                      ; its number, 1..SW_SECTORS
 INC HL
 LD D,(HL)
 LD A,D
 OR E
 SCF
 RET Z
 DEC DE
 LD HL,SW_SECTORS-1
 OR A
 SBC HL,DE
 RET C                          ; (not one of ours: refused)
 LD H,D                         ; SW_ADDRS + 3 * (number - 1)
 LD L,E
 ADD HL,HL
 ADD HL,DE
 LD DE,SW_ADDRS
 ADD HL,DE
 INC HL
 INC HL
 LD A,(HL)
 CP 0FFH
 SCF
 RET NZ                         ; seen twice
 LD A,(SW_AT+2)
 LD (HL),A
 DEC HL
 LD DE,(SW_AT)
 LD (HL),D
 DEC HL
 LD (HL),E
 JR SW_FIND_ON
SW_FIND_HEAD:                   ; this start's header (once)?
 LD HL,SW_SECTOR
 LD DE,SW_MAGIC
 LD B,8
 CALL SW_SAME
 JR NZ,SW_FIND_ON
 LD DE,SW_NONCEV
 LD B,4
 CALL SW_SAME
 JR NZ,SW_FIND_ON
 LD A,(SW_HEADAT+2)
 CP 0FFH
 SCF
 RET NZ                         ; a second one
 LD HL,(SW_AT)
 LD (SW_HEADAT),HL
 LD A,(SW_AT+2)
 LD (SW_HEADAT+2),A
SW_FIND_ON:
 LD HL,(SW_AT)                  ; the next 512 bytes, to the EMM's end
 LD A,(SW_AT+2)
 LD DE,512
 ADD HL,DE
 ADC A,0
 LD B,A
 LD DE,(EM_SIZE)
 PUSH HL
 OR A
 SBC HL,DE
 LD A,B
 LD DE,(EM_SIZE+2)
 SBC A,E
 POP HL
 LD A,B
 JP C,SW_FIND_NEXT
 ; every page: its first sector's address, the other 15 at +512 each
 LD HL,EM_PT
 LD B,PG_MAX*3
SW_FIND_PTCLEAR:
 LD (HL),0FFH
 INC HL
 DJNZ SW_FIND_PTCLEAR
 LD IX,SW_ADDRS
 LD IY,EM_PAGES
SW_FIND_PAGE:
 LD A,(IY+0)
 CP 0FFH
 JR Z,SW_FIND_DONE
 LD L,(IX+0)
 LD H,(IX+1)
 LD A,(IX+2)
 CP 0FFH
 SCF
 RET Z                          ; not seen
 LD (SW_AT),HL
 LD (SW_AT+2),A
 LD B,15
SW_FIND_ROW:
 LD DE,3
 ADD IX,DE
 LD DE,512
 ADD HL,DE
 ADC A,0
 CP (IX+2)
 SCF
 RET NZ
 LD C,A
 LD A,L
 CP (IX+0)
 SCF
 RET NZ
 LD A,H
 CP (IX+1)
 SCF
 RET NZ
 LD A,C
 DJNZ SW_FIND_ROW
 LD DE,3
 ADD IX,DE
 LD E,(IY+0)                    ; EM_PT[page] = the first sector
 LD D,0
 LD H,D
 LD L,E
 ADD HL,HL
 ADD HL,DE
 LD DE,EM_PT
 ADD HL,DE
 LD DE,(SW_AT)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,(SW_AT+2)
 LD (HL),A
 INC IY
 JR SW_FIND_PAGE
SW_FIND_DONE:
 LD A,(SW_HEADAT+2)             ; its header seen
 CP 0FFH
 SCF
 RET Z
 OR A
 RET


SW_SECTOR:   DS 512
SW_HEADAT:   DS 3                   ; this start's header in the EMM (SW_FIND)
SW_HEADLEN      EQU 16+3+PG_MAX*3+2 ; the header's head read again: its 16, SW_HEADAT,
                                    ;  EM_PT, CRC (then a count of 4)

; ---- the storage in files on a hard disk ----------------------------
; No EMM: the storage in EM_NPAGES files of 8K, SLIDE00.SWP on, in the IDE's
; folder (HDDRV.ASM), when the IDE's drive is a hard disk (2MB or more) and
; LSX's BDOS leaves HDDRV.ASM room at HD_BASE. Made at each start, gone at the
; end (as the E: swap file). A file of one of those names there already:
; nothing is made or removed, the IDE does not start (it may be someone's).
; Each file made: closed, opened again (0FH) for its FCB as LSX makes it; the
; first's is HD_FCB's, each one's first cluster (FCB+26-27) goes to HD_TAB,
; and the other fields LSX's 26H and 27H use are checked to be the first's. Then each file's head is read through HD_READ (the FCB made from
; the table) and checked to be the mark written when it was made. CF: DE =
; message.
HD_SETUP:
 LD HL,(BDOS+1)                 ; room below LSX's BDOS
 LD DE,HD_END
 OR A
 SBC HL,DE
 LD DE,K_MSG_NOSTORE
 RET C
 LD C,01FH                      ; the IDE's drive (the current one): a hard
 CALL K_BDOSCALL                ;  disk? (1FH: LSX's table of the drives. Not
 CALL KS_HDSIZE                 ;  1BH: it reads the whole FAT for the free
 LD DE,K_MSG_NOSTORE            ;  clusters: about 10 seconds on 128MB)
 RET C
 LD HL,KS_HDIMG                 ; the code in place, LSX's BDOS for it, its
 LD DE,HD_BASE                  ;  FCB's drive; SW_DONE to its HD_DONE: the
 LD BC,HD_END-HD_BASE           ;  files made from now go if the start fails
 LDIR
 LD HL,(BDOS+1)
 LD (HD_SYS_CALL+1),HL
 LD A,(K_CURDRV)
 INC A
 LD (HD_FCB),A
 LD HL,SW_DONE
 LD DE,HD_DONE
 CALL KS_HDJP
 LD HL,F_SWAPNAME               ; (and the kernel's file calls refuse its files)
 LD DE,HD_SWAPNAME
 CALL KS_HDJP
 XOR A                          ; the names in the IDE's folder (11H, any
 LD (KS_HDFOUND),A              ;  entry; "could not tell" is not "free"):
HD_SETUP_FREE:                  ;  counted; none in the drive's root. One
 LD (KS_HDN),A                  ;  found: the rest counted, not searched for
 LD A,(KS_HDFOUND)              ;  (nothing is made or removed now: used
 OR A                           ;  again, each is opened by its name below,
 JR NZ,HD_SETUP_COUNT           ;  and one not there stops the start)
 CALL KS_HDFCB
 CALL F_THERE
 LD DE,K_MSG_HDTHERE
 RET C
 JR NZ,HD_SETUP_HOME
 CALL KS_HDHOME
 LD DE,K_MSG_HDTHERE
 RET C
HD_SETUP_COUNT:
 LD HL,KS_HDFOUND
 INC (HL)
 JR HD_SETUP_FREEON
HD_SETUP_HOME:
 CALL KS_HDHOME                 ; (searched in the IDE's folder: LSX searches
 LD DE,K_MSG_HDTHERE            ;  the root when it cannot read it)
 RET C
 LD HL,(K_HOMECL)               ; none in the drive's root: where LSX makes
 LD A,H                         ;  or deletes one when it cannot read the
 OR L                           ;  IDE's folder (HD_SETUP's 16H, HD_DONE's
 JR Z,HD_SETUP_FREEON           ;  13H) is never a file of that name
 LD HL,1
 LD (F_TGT),HL                  ; (K_BDOSCALL: FCB+0EH = 1, the root)
 CALL KS_HDFCB
 CALL F_THERE
 LD HL,0
 LD (F_TGT),HL
 LD DE,K_MSG_HDTHERE
 RET C
 SCF
 RET Z
 LD HL,(KS_HFCB+FCB_RECSIZE)    ; (the root searched)
 DEC HL
 LD A,H
 OR L
 SCF
 RET NZ
HD_SETUP_FREEON:
 LD A,(KS_HDN)
 INC A
 CP EM_NPAGES
 JR C,HD_SETUP_FREE
 LD A,(KS_HDFOUND)              ; none: made now; all: used again;
 LD HL,K_MSG_HDMAKE             ;  some: the rest of a start that stopped,
 LD B,1                         ;  left as they are
 OR A
 JR Z,HD_SETUP_SAID
 CP EM_NPAGES
 LD DE,K_MSG_HDPART
 SCF
 RET NZ
 LD HL,K_MSG_HDUSE
 DEC B
HD_SETUP_SAID:
 LD A,B
 LD (KS_HDFRESH),A
 CALL K_PUTS
 CALL K_PRESENT
 XOR A
; Each file: made first when they are made (8K of 0 and its tag; HD_MADE
; counts it: one being made too); then opened (0FH) for its FCB as LSX makes
; it, its size and tag checked (by that FCB, at 2000H), its first cluster to
; HD_TAB, and closed (nothing written: LSX writes nothing).
HD_SETUP_EACH:
 LD (KS_HDN),A
 CALL KS_HDTAGAT                ; (KS_HDWANT: the tag it should have)
 LD A,(KS_HDFRESH)
 OR A
 JR Z,HD_SETUP_OPEN
 LD A,(KS_HDN)
 INC A
 LD (HD_MADE),A                 ; (being made: this start's)
 LD HL,WIN_BASE                 ; 8K of 0, then the tag (the window and
 LD DE,WIN_BASE+1               ;  above: nothing in them yet)
 LD BC,01FFFH
 LD (HL),0
 LDIR
 LD HL,KS_HDWANT
 LD BC,HD_TAGLEN
 LDIR
 LD DE,WIN_BASE
 LD C,01AH
 CALL K_BDOSCALL
 CALL KS_HDFCB
 LD C,016H
 CALL K_BDOSCALL
 OR A
 JP NZ,HD_SETUP_ROOM
 CALL KS_HDHOME                 ; made in the IDE's folder? (Not: another
 JP C,HD_SETUP_BAD              ;  folder's, not touched again: HD_DONE)
 LD DE,KS_HFCB
 LD HL,HD_FILESIZE
 LD C,026H
 CALL K_BDOSCALL
 OR A
 JP NZ,HD_SETUP_ROOM
 LD DE,KS_HFCB
 LD C,010H
 CALL K_BDOSCALL
 OR A
 JP NZ,HD_SETUP_ROOM
HD_SETUP_OPEN:
 CALL KS_HDFCB                  ; opened: its FCB as LSX makes it
 LD C,00FH
 CALL K_BDOSCALL
 OR A
 JP NZ,HD_SETUP_GONE
 CALL KS_HDHOME
 JP C,HD_SETUP_NOT
 LD HL,(KS_HFCB+16)             ; its size: the page and the tag
 LD DE,HD_FILESIZE
 OR A
 SBC HL,DE
 JP NZ,HD_SETUP_NOT
 LD HL,(KS_HFCB+18)
 LD A,H
 OR L
 JP NZ,HD_SETUP_NOT
 LD A,(KS_HDN)
 OR A
 JR NZ,HD_SETUP_SAME
 LD HL,KS_HFCB+12               ; the first: the one all are made from;
 LD DE,HD_FCB+12                ;  records of 1 byte, the current record and
 LD BC,FCB_SIZE-12              ;  the random record's high bytes 0 (HD_IO
 LDIR                           ;  sets the rest)
 LD HL,1
 LD (HD_FCB+FCB_RECSIZE),HL
 DEC L
 LD (HD_FCB+FCB_RANDOM+2),HL
 LD A,L
 LD (HD_FCB+32),A
HD_SETUP_SAME:
 LD HL,KS_HDSAME                ; what 26H, 27H use but the first cluster:
HD_SETUP_FIELD:                 ;  the same as the first's
 LD A,(HL)
 OR A
 JR Z,HD_SETUP_TAG
 INC HL
 PUSH HL
 LD C,A
 LD HL,KS_HFCB
 CALL KS_HDAT
 LD B,(HL)
 LD A,C
 LD HL,HD_FCB
 CALL KS_HDAT
 LD A,(HL)
 POP HL
 CP B
 JP NZ,HD_SETUP_NOT
 JR HD_SETUP_FIELD
HD_SETUP_TAG:
 LD DE,KS_HDGOT                 ; its tag, by the FCB opened by name
 LD C,01AH
 CALL K_BDOSCALL
 LD HL,02000H
 LD (KS_HFCB+FCB_RANDOM),HL
 LD HL,0
 LD (KS_HFCB+FCB_RANDOM+2),HL
 LD DE,KS_HFCB
 LD HL,HD_TAGLEN
 LD C,027H
 CALL K_BDOSCALL
 OR A
 JP NZ,HD_SETUP_NOT
 CALL KS_HDTAGOK
 JP NZ,HD_SETUP_NOT
 LD A,(KS_HDN)                  ; its first cluster
 ADD A,A
 LD E,A
 LD D,0
 LD HL,HD_TAB
 ADD HL,DE
 EX DE,HL
 LD HL,KS_HFCB+26
 LDI
 LDI
 LD DE,KS_HFCB                  ; closed (nothing written: LSX writes nothing)
 LD C,010H
 CALL K_BDOSCALL
 OR A
 JP NZ,HD_SETUP_NOT
 LD A,(KS_HDN)
 INC A
 CP EM_NPAGES
 JP C,HD_SETUP_EACH
 LD BC,0FF5FH                   ; written out, LSX's buffers dropped
 LD D,0FFH
 CALL K_BDOSCALL
 LD HL,EM_READ                  ; the storage's reads and writes to the
 LD DE,HD_READ                  ;  files; while D_LOAD of the start runs, its
 CALL KS_HDJP                   ;  fill and copy go here first (KS_HDFILL,
 LD HL,EM_WRITE                 ;  KS_HDCOPY: a copy already there is not
 LD DE,HD_WRITE                 ;  made again)
 CALL KS_HDJP
 LD HL,EM_FILL
 LD DE,KS_HDFILL
 CALL KS_HDJP
 LD HL,D_COPY
 LD DE,KS_DCOPYKEEP
 LD BC,3
 LDIR
 LD HL,D_COPY
 LD DE,KS_HDCOPY
 CALL KS_HDJP
 LD HL,K_GATE+G_MOVE-RT_BASE
 LD DE,HD_GMOVE
 CALL KS_HDJP
 XOR A                          ; each file's tag through the table's FCB:
HD_SETUP_CHECK:                 ;  the one it has by its name? (Nothing of the
 LD (KS_HDN),A                  ;  pages is written)
 CALL KS_HDTAGAT
 LD A,(KS_HDN)
 LD HL,02000H
 LD DE,KS_HDGOT
 LD BC,HD_TAGLEN
 CALL HD_READ
 CALL KS_HDTAGOK
 JP NZ,HD_SETUP_BAD
 LD A,(KS_HDN)
 INC A
 CP EM_NPAGES
 JR C,HD_SETUP_CHECK
 LD HL,EM_PT                    ; the pages: page EM_PAGES' n in file n
 LD B,PG_MAX*3
HD_SETUP_PTCLEAR:
 LD (HL),0FFH
 INC HL
 DJNZ HD_SETUP_PTCLEAR
 LD HL,EM_PAGES
 LD C,0
HD_SETUP_PT:
 LD E,(HL)
 LD D,0
 PUSH HL
 LD H,D
 LD L,E
 ADD HL,HL
 ADD HL,DE
 LD DE,EM_PT
 ADD HL,DE
 XOR A
 LD (HL),A
 INC HL
 LD (HL),A
 INC HL
 LD (HL),C
 POP HL
 INC HL
 INC C
 LD A,C
 CP EM_NPAGES
 JR C,HD_SETUP_PT
 LD A,1
 LD (KS_HDON),A
 OR A
 RET
HD_SETUP_ROOM:
 LD DE,K_MSG_HDROOM
 SCF
 RET
HD_SETUP_GONE:                  ; one used again not opened: not there (the
 LD A,(KS_HDFRESH)              ;  others were counted when SLIDE00.SWP was
 OR A                           ;  found), or not read (the files kept: not
 JP NZ,HD_SETUP_BAD             ;  "delete them")
 CALL KS_HDFCB
 CALL F_THERE
 LD DE,K_MSG_HDTHERE            ; (could not tell: as when counted)
 RET C
 LD DE,HD_MSG_IO                ; there: a read that failed
 SCF
 RET Z
 CALL KS_HDHOME
 LD DE,K_MSG_HDTHERE
 RET C
 LD DE,K_MSG_HDPART
 SCF
 RET
HD_SETUP_NOT:                   ; a file used again that is not as the IDE
 LD A,(KS_HDFRESH)              ;  makes them: left as it is; one made now:
 OR A                           ;  the files could not be used
 LD DE,K_MSG_HDNOT
 SCF
 RET Z
HD_SETUP_BAD:
 LD DE,K_MSG_HDBAD
 SCF
 RET

; After the start's D_LOAD (KS_COLD): D_COPY as it was, the fill the
; files', the files made now the IDE's to keep (HD_DONE does not remove them
; from now); when the copy was not made, the editor's data in
; PG_EDIT1 0 (from 0 written there now: the window's RAM holds the DAT's
; contents), so that the editor starts as on every start (E_MAGIC not there).
KS_HDAFTER:
 LD HL,KS_DCOPYKEEP
 LD DE,D_COPY
 LD BC,3
 LDIR
 LD HL,EM_FILL
 LD DE,HD_FILL
 CALL KS_HDJP
 XOR A
 LD (HD_MADE),A
 LD A,(KS_HDSKIP)
 OR A
 RET Z
 LD HL,WIN_BASE
 LD DE,WIN_BASE+1
 LD BC,02000H-EDIT_CODE1-1
 LD (HL),0
 LDIR
 LD A,PG_EDIT1
 LD HL,EDIT_CODE1
 LD DE,WIN_BASE
 LD BC,02000H-EDIT_CODE1
 JP K_SWRITE

; The map of the last compile (PG_MAP: its length first, EVIEW.ASM
; E_CMD_MAP): length 0, "No map yet" until a compile, as the Next's pages at
; its start. The storage keeps its pages from start to start, and D_LOAD
; clears only the DAT's: the last session's map, or the old bytes under a new
; E:SLANGIDE.SWP, was shown by ESC M right after the start.
KS_NOMAP:
 LD A,PG_MAP
 LD HL,0
 LD DE,KS_NOMAP_ZERO
 LD BC,2
 JP K_SWRITE
KS_NOMAP_ZERO: DW 0

; The built libraries' pages (PG_LIBB.., read by the compiler as they are:
; CX1's X_LIBBYTE) that this SLANGIDE.DAT has no entry for: 0, so that a
; bundle of a DAT before does not stay (the EMM and the hard disk's files keep
; the storage from start to start).
KS_LIBBGONE:
 LD C,PG_LIBB
KS_LIBBGONE_PAGE:
 LD IX,D_TABLE
 LD A,(D_N)
 LD B,A
KS_LIBBGONE_ENTRY:
 LD A,(IX+DE_PAGE)
 CP C
 JR Z,KS_LIBBGONE_ON            ; (an entry: D_LOAD wrote it)
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 DJNZ KS_LIBBGONE_ENTRY
 PUSH BC
 LD E,C
 XOR A
 CALL K_PAGEFILL
 POP BC
KS_LIBBGONE_ON:
 INC C
 LD A,C
 CP PG_LIBB+PG_LIBBN
 JR C,KS_LIBBGONE_PAGE
 RET

; EM_FILL's place in the start's D_LOAD (its 0 first: A = the file, E = the
; value, the whole 8K). The first decides whether the copy is made
; (KS_HDDECIDE); made over files used again: the window's RAM made of the
; value and written once. Files made now are 0 already; a copy not made
; changes nothing.
KS_HDFILL:
 PUSH AF
 PUSH DE
 CALL KS_HDDECIDED
 POP DE
 LD A,(KS_HDSKIP)
 LD B,A
 LD A,(KS_HDFRESH)
 OR B
 JR NZ,KS_HDFILL_NONE
 LD HL,WIN_BASE
 LD (HL),E
 LD DE,WIN_BASE+1
 LD BC,01FFFH
 LDIR
 POP AF
 LD HL,0
 LD DE,WIN_BASE
 LD BC,02000H
 JP HD_WRITE
KS_HDFILL_NONE:
 POP AF
 RET

; D_COPY's place in the start's D_LOAD (IX = the entry): the copy not made:
; done (as D_COPY's: NC, Z); made: D_COPY's first instruction, then the rest
; of it.
KS_HDCOPY:
 CALL KS_HDDECIDED
 LD A,(KS_HDSKIP)
 OR A
 JR Z,KS_HDCOPY_MAKE
 XOR A
 RET
KS_HDCOPY_MAKE:
 LD L,(IX+DE_PLACE)
 JP D_COPY+3

; Whether the start's D_LOAD makes its copy (KS_HDSKIP 0) or not (1), once:
; not, when the files were used again and every entry of D_TABLE (D_CHECKED
; has read it) is in its page already, its page read whole into the window's
; RAM: the CRC of its bytes there is its DE_CRC, and the rest of the page is 0
; (as D_LOAD's 0 first leaves it: the compiler's pages are checked as 8K
; after a run), but in PG_EDIT1 the editor's data from EDIT_CODE1 (0 after,
; KS_HDAFTER). So the pages are checked on every start, whatever stopped
; before (a copy cut off, a read again after a run cut off). Two entries in one
; page: not the same as a single one's, so copied (as is right). Keeps IX.
KS_HDDECIDED:
 LD A,(KS_HDDONE)
 OR A
 RET NZ
 INC A
 LD (KS_HDDONE),A
 XOR A
 LD (KS_HDSKIP),A
 LD A,(KS_HDFRESH)
 OR A
 RET NZ
 PUSH IX
 LD IX,D_TABLE
 LD A,(D_N)
 LD B,A
KS_HDDECIDE_NEXT:
 PUSH BC
 LD A,(IX+DE_PAGE)
 LD HL,0
 LD DE,WIN_BASE
 LD BC,02000H
 CALL K_SREAD
 JR C,KS_HDDECIDE_NO
 LD HL,WIN_BASE                 ; before the entry: 0
 LD C,(IX+DE_OFFSET)
 LD B,(IX+DE_OFFSET+1)
 CALL KS_HDZEROS
 JR NZ,KS_HDDECIDE_NO
 LD C,(IX+DE_LENGTH)            ; HL = the entry, BC = its length
 LD B,(IX+DE_LENGTH+1)
 PUSH HL
 ADD HL,BC
 EX DE,HL                       ; DE = after it
 LD HL,WIN_BASE+02000H          ; up to the page's end, or PG_EDIT1's data
 LD A,(IX+DE_PAGE)
 CP PG_EDIT1
 JR NZ,KS_HDDECIDE_END
 LD HL,WIN_BASE+EDIT_CODE1
KS_HDDECIDE_END:
 OR A
 SBC HL,DE
 JR C,KS_HDDECIDE_POPNO         ; (an entry past PG_EDIT1's code: copied)
 PUSH BC
 LD B,H
 LD C,L
 EX DE,HL
 CALL KS_HDZEROS
 POP BC
 POP HL
 JR NZ,KS_HDDECIDE_NO
 LD DE,0FFFFH
KS_HDDECIDE_CRC:
 LD A,(HL)
 CALL KS_CRC
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,KS_HDDECIDE_CRC
 LD L,(IX+DE_CRC)
 LD H,(IX+DE_CRC+1)
 OR A
 SBC HL,DE
 JR NZ,KS_HDDECIDE_NO
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 POP BC
 DJNZ KS_HDDECIDE_NEXT
 LD A,1
 LD (KS_HDSKIP),A
 POP IX
 RET
KS_HDDECIDE_POPNO:
 POP HL
KS_HDDECIDE_NO:
 POP BC
 POP IX
 RET

; HL = RAM, BC = count (0: none): all 0? Z. HL past them.
KS_HDZEROS:
 LD A,B
 OR C
 RET Z
 LD A,(HL)
 OR A
 RET NZ
 INC HL
 DEC BC
 JR KS_HDZEROS

; A = a byte, DE = the CRC so far: DE = CRC-16/CCITT (1021H) with it, as
; SLANGIDE.DAT's (the gate's G_CRC, which is not at RT_BASE until a run).
; Keeps BC, HL.
KS_CRC:
 PUSH BC
 XOR D
 LD D,A
 RRCA
 RRCA
 RRCA
 RRCA
 AND 0FH
 XOR D
 LD D,A
 RRCA
 RRCA
 RRCA
 LD C,A
 AND 01FH
 XOR E
 LD E,A
 LD A,D
 RRCA
 RRCA
 RRCA
 RRCA
 AND 0F0H
 XOR E
 LD B,A
 LD A,C
 AND 0E0H
 XOR D
 LD E,A
 LD D,B
 POP BC
 RET

; KS_HFCB after a name call: LSX's call was in the IDE's folder (FCB+0EH:
; the folder it searched + 1)? CF: not.
KS_HDHOME:
 LD HL,(KS_HFCB+FCB_RECSIZE)
 DEC HL
 LD DE,(K_HOMECL)
 OR A
 SBC HL,DE
 RET Z
 SCF
 RET

; Before anything of LSX's is used or changed (its page 0 as it was, the
; IDE's stack): LSX-Dodgers for the X1, 1.62c or later? Its 6FH (_DOSVER)
; answers BC = 011DH, HL = 0 (the machine: the X1's build) and DE = the
; version (0162H 1.62c, 0163H 1.63, 0164H 1.64: no upper bound). The IDE
; uses LSX's work area at fixed places (_CTC EE8CH, _DBDRV EEA5H, CRTCD EEB0H,
; the IM 2 table EEC0H ...): the same from 1.62c to 1.64; the warm boot
; LSX's page 0 points at (CPM_WBOOT EE03H) is in that area, so its page EEH
; says the area is there. 6FH does not tell 1.62c from another 1.62. Not:
; interrupts as they were (before the message too: a ^C typed makes LSX's 09H
; warm boot), said, back to LSX (its warm boot: nothing of it changed).
KS_LSXVER:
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
 LD A,(K_PAGE0+2)               ; the warm boot's page: the work area's
 XOR 0EEH
 OR H
 JR NZ,KS_LSXVER_NO
 LD HL,00161H                   ; (NC from the OR) 1.62c or later:
 SBC HL,DE                      ;  DE above 0161H
 RET C
KS_LSXVER_NO:
 CALL KS_LSXVER_IFF
 LD DE,K_MSG_LSXVER
 LD C,9
 CALL BDOS
 CALL KS_LSXVER_IFF
 JP 0
KS_LSXVER_IFF:                  ; (interrupts as LSX started the COM)
 DI
 LD A,(K_IFF)
 OR A
 RET Z
 EI
 RET

; HL = a JP's place, DE = where to: JP DE there.
KS_HDJP:
 LD (HL),0C3H
 INC HL
 LD (HL),E
 INC HL
 LD (HL),D
 RET

; KS_HFCB: the drive and the name of file KS_HDN (HD_FCB's, its digits), the
; rest 0. -> DE = KS_HFCB.
KS_HDFCB:
 LD A,(KS_HDN)
 CALL HD_NAME
 LD HL,KS_HFCB
 LD DE,KS_HFCB+1
 LD BC,FCB_SIZE-1
 LD (HL),0
 LDIR
 LD HL,HD_FCB
 LD DE,KS_HFCB
 LD BC,12
 LDIR
 LD DE,KS_HFCB
 RET

; File KS_HDN's tag (after its 8K: HD_TAGLEN bytes) to KS_HDWANT: the mark,
; its number, the number of pages, 0.
KS_HDTAGAT:
 LD HL,KS_HDWANT
 LD DE,KS_HDWANT+1
 LD BC,HD_TAGLEN-1
 LD (HL),0
 LDIR
 LD HL,KS_HDTAGMARK
 LD DE,KS_HDWANT
 LD BC,8
 LDIR
 LD A,(KS_HDN)
 LD (DE),A
 INC DE
 LD A,EM_NPAGES
 LD (DE),A
 RET
; KS_HDGOT the same as KS_HDWANT? Z.
KS_HDTAGOK:
 LD HL,KS_HDGOT
 LD DE,KS_HDWANT
 LD B,HD_TAGLEN
 JP SW_SAME

; HL = an FCB, A = an offset: HL + A.
KS_HDAT:
 ADD A,L
 LD L,A
 RET NC
 INC H
 RET

; HL = LSX's table of the drives (1FH's _DEVICE: 32 bytes a drive, LSX-
; Dodgers' DPB; +7 sectors a cluster, +8-9 the clusters + 2 (FAT entries 0
; and 1), +0FH bits 0-2 a sector's bytes / 256): the IDE's drive 2MB or
; more? CF: not (or no drive: 0 there).
KS_HDSIZE:
 LD A,(K_CURDRV)
 RRCA                           ; (* 32: 0-7)
 RRCA
 RRCA
 CALL KS_HDAT
 LD DE,7
 ADD HL,DE
 LD A,(HL)                      ; sectors a cluster
 INC HL
 LD E,(HL)                      ; the clusters
 INC HL
 LD D,(HL)
 DEC DE                         ; (the clusters there)
 DEC DE
 LD BC,6
 ADD HL,BC
 LD B,(HL)
 LD L,A                         ; sectors a cluster * 256 bytes in a sector
 LD A,B
 AND 7
 SCF
 RET Z
 LD H,A
 XOR A
KS_HDSIZE_MUL:
 ADD A,L
 DEC H
 JR NZ,KS_HDSIZE_MUL
 OR A
 SCF
 RET Z
 LD B,A                         ; (256-byte units a cluster)
 LD HL,0
 LD C,H                         ; C:HL = the units in all
KS_HDSIZE_ADD:
 ADD HL,DE
 JR NC,KS_HDSIZE_ON
 INC C
KS_HDSIZE_ON:
 DJNZ KS_HDSIZE_ADD
 LD A,C
 OR A
 RET NZ                         ; (NC)
 LD A,H
 CP 020H                        ; (2000H units: 2MB)
 RET

HD_TAGLEN       EQU 16              ; a page's file: its 8K, then this tag
HD_FILESIZE     EQU 02000H+HD_TAGLEN
KS_HDON:     DB 0                   ; 1: the storage is the hard disk's files
KS_HDN:      DB 0                   ; the file (HD_SETUP)
KS_HDFOUND:  DB 0                   ; the names found in the IDE's folder
KS_HDFRESH:  DB 0                   ; 1: the files made now (0: used again)
KS_HDDONE:   DB 0                   ; 1: KS_HDDECIDED has decided
KS_HDSKIP:   DB 0                   ; 1: the start's D_LOAD makes no copy
KS_DCOPYKEEP: DS 3                  ; D_COPY's first 3 bytes
KS_HDTAGMARK: DB "SLHDSWP2"
KS_HDWANT:   DS HD_TAGLEN
KS_HDGOT:    DS HD_TAGLEN
KS_HDSAME:   DB 13,16,17,18,19,28,0   ; (the attributes, the size, the open mode)
KS_HFCB:     DS FCB_SIZE

; ---- the DMA for the EMM -----------------------------------------
; On a turbo (LSX's _CTC is its own CTC), with X1_DMA: EM_DMAON = 1 if the
; DMA copies the EMM right, here, before the storage has its contents: 512
; bytes of a pattern written by the DMA to PG_DEMO's place, a mark after
; them by the CPU, all 513 read back by the CPU; then the 512 read by the
; DMA elsewhere, the next byte by the CPU (the mark: the port moved exactly
; 512 each time: a DMA that moves N + 1 or N - 1 bytes is not used). Any
; difference, or no DMA (a plain X1: nothing answers): EM_DMAON stays 0.
KS_PROBE_A     EQU WIN_BASE          ; the pattern (512), read back (513), by DMA (512)
KS_PROBE_B     EQU WIN_BASE+0400H
KS_PROBE_C     EQU WIN_BASE+0800H
KS_DMAPROBE:
 LD A,X1_DMA
 OR A
 RET Z
 LD HL,(LSX_CTC)
 LD DE,TURBO_CTC2
 OR A
 SBC HL,DE
 RET NZ
 LD HL,KS_PROBE_A               ; the pattern: each byte its address's two
KS_PROBE_FILL:                  ;  halves added (not 0FFH: a port nobody
 LD A,H                         ;  answers reads 0FFH)
 ADD A,L
 INC A
 LD (HL),A
 INC HL
 LD A,H
 CP (KS_PROBE_A+0200H)/256
 JR NZ,KS_PROBE_FILL
 XOR A                          ; past the pattern and past where the DMA
 LD (KS_PROBE_A+0200H),A        ;  reads to: 0, not the mark (a DMA moving
 LD (KS_PROBE_C+0200H),A        ;  more than N is seen)
 LD HL,KS_PROBE_A               ; where the DMA reads to: each byte not the
 LD DE,KS_PROBE_C               ;  pattern's (a byte not written is seen)
 LD BC,0200H
KS_PROBE_NOT:
 LD A,(HL)
 CPL
 LD (DE),A
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,KS_PROBE_NOT
 CALL KS_PROBE_AT               ; and in the EMM there first, by the CPU (not
 LD DE,KS_PROBE_C               ;  the last start's pattern: a write the DMA
 LD BC,0201H                    ;  left out is seen)
 CALL EM_WRITE
 LD A,1
 LD (EM_DMAON),A
 CALL EM_FORGET
 CALL KS_PROBE_AT
 LD DE,KS_PROBE_A
 LD BC,0200H
 CALL EM_WRITE                  ; by DMA
 LD BC,EM_DATA
 LD A,05AH                      ; the mark, by the CPU
 OUT (C),A
 XOR A
 LD (EM_DMAON),A
 CALL EM_FORGET
 CALL KS_PROBE_AT
 LD DE,KS_PROBE_B
 LD BC,0201H
 CALL EM_READ                   ; all back by the CPU
 LD A,(KS_PROBE_B+0200H)
 CP 05AH
 RET NZ
 LD HL,KS_PROBE_B
 CALL KS_PROBE_SAME
 RET NZ
 LD A,1
 LD (EM_DMAON),A
 CALL EM_FORGET
 CALL KS_PROBE_AT
 LD DE,KS_PROBE_C
 LD BC,0200H
 CALL EM_READ                   ; by DMA
 LD BC,EM_DATA
 IN A,(C)                       ; the next, by the CPU: the mark
 CP 05AH
 JR NZ,KS_PROBE_NO
 LD A,(KS_PROBE_C+0200H)        ; nothing past the 512
 OR A
 JR NZ,KS_PROBE_NO
 LD HL,KS_PROBE_C
 CALL KS_PROBE_SAME
 JR NZ,KS_PROBE_NO
 JP EM_FORGET
KS_PROBE_NO:
 XOR A
 LD (EM_DMAON),A
 JP EM_FORGET
; -> A:HL = PG_DEMO's EMM address.
KS_PROBE_AT:
 LD E,PG_DEMO
 JP EM_PAGEADDR
; HL = 512 bytes: the pattern? Z: yes.
KS_PROBE_SAME:
 LD DE,KS_PROBE_A
 LD BC,0200H
KS_PROBE_SAMENEXT:
 LD A,(DE)
 CP (HL)
 RET NZ
 INC HL
 INC DE
 DEC BC
 LD A,B
 OR C
 JR NZ,KS_PROBE_SAMENEXT
 RET

; ---- the home folder when the command line names none --------
; Before K_HOME: LSX's current folder, when it holds SLANGIDE.DAT and is not
; the root, is written to the command line (0080H) as if typed (the IDE put
; in another folder and started there: before, always \SLANGIDE, whose DAT
; could be another version's); else the command line is left empty and
; K_HOME takes \SLANGIDE, as before. LSX has no call for its current
; folder's path: it is made from the names, each folder found in its parent
; by its start cluster (11H, 12H), the parent named by FCB+0EH (F_TGT: its
; cluster + 1, the root 1) and its ".." for the next: LSX's current folder
; is not moved; K_HOME moves to the path and checks it as for
; a typed one. NC: done. CF, DE = K_ABORT's message: the path not found (a
; folder not found in its parent, a read failed, more than 16 deep or
; K_HOME_MAX characters).
KS_HOMEHERE:
 XOR A
 LD (KS_HMADE),A
 LD HL,CMDLINE                  ; a folder given (K_HOME: spaces before it)
 LD B,(HL)
 INC HL
KS_HOME_GIVEN:
 LD A,B
 OR A
 JR Z,KS_HOME_NONE
 LD A,(HL)
 CP ' '
 JP NZ,KS_HOME_KEEP
 INC HL
 DJNZ KS_HOME_GIVEN
KS_HOME_NONE:
 CALL K_HERE
 JP NZ,KS_HOME_KEEP             ; the root, or could not tell
 LD (KS_HCL),HL
 LD (KS_HSTART),HL
 LD HL,KS_DATNAME
 LD IX,K_FCBTMP
 CALL F_NAME
 LD DE,K_FCBTMP
 LD C,011H
 CALL K_LOOKUP                  ; SLANGIDE.DAT here? (could not tell: as
 CALL KS_HOME_END               ;  not there, \SLANGIDE as before)
 JP NZ,KS_HOME_KEEP
 LD HL,(KS_HCL)                 ; (found here, not where LSX looked instead:
 CALL KS_HOME_INHERE            ;  the root)
 JP NZ,KS_HOME_KEEP
 LD C,019H
 CALL K_BDOSCALL
 LD (F_LISTDRV),A               ; (F_NEXT12: the drive LSX reads)
 LD HL,KS_HBUF_END
 LD (KS_HPTR),HL                ; the path, made from its end
 LD B,16
KS_HOME_UP:
 PUSH BC
 LD HL,(KS_HCL)                 ; its parent: ".." in it
 INC HL
 LD (F_TGT),HL
 LD DE,K_FCBDOTDOT
 CALL K_DOTCL
 JP NZ,KS_HOME_FAIL
 LD (KS_HPL),HL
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
 JP NZ,KS_HOME_FAIL             ; (none, or could not tell)
 LD HL,(KS_HPL)                 ; (in the parent, not elsewhere)
 CALL KS_HOME_INHERE
 JP NZ,KS_HOME_FAIL
KS_HOME_ENTRY:
 LD A,(K_XFER+1)                ; ("." and "..": not)
 CP '.'
 JR Z,KS_HOME_NEXT
 LD A,(K_XFER+12)               ; a folder
 AND 010H
 JR Z,KS_HOME_NEXT
 LD HL,(K_XFER+DTA_CLUSTER)     ; that starts where this one does
 LD DE,(KS_HCL)
 OR A
 SBC HL,DE
 JR Z,KS_HOME_FOUND
KS_HOME_NEXT:
 CALL F_NEXT12
 JP C,KS_HOME_FAIL
 JR Z,KS_HOME_ENTRY
 JP KS_HOME_FAIL                ; (not in its parent)
KS_HOME_FOUND:
 LD HL,K_XFER+1                 ; (a name as a path part can be)
 LD B,8
 CALL KS_HOME_NAMEOK
 JP NZ,KS_HOME_FAIL
 LD HL,K_XFER+9
 LD B,3
 CALL KS_HOME_NAMEOK
 JP NZ,KS_HOME_FAIL
 LD HL,K_XFER+1                 ; its name: NAME or NAME.EXT
 LD DE,KS_HNAME
 LD B,8
 CALL F_DIRNAME
 LD A,(K_XFER+9)
 CP ' '
 JR Z,KS_HOME_NAMED
 LD A,'.'
 LD (DE),A
 INC DE
 LD HL,K_XFER+9
 LD B,3
 CALL F_DIRNAME
KS_HOME_NAMED:
 EX DE,HL                       ; before the path: "\" and it
 LD DE,KS_HNAME
 OR A
 SBC HL,DE
 LD B,H
 LD C,L                         ; BC = its characters
 LD A,B                         ; (none: a broken entry; an LDDR of 0 would
 OR C                           ;  move 64K)
 JP Z,KS_HOME_FAIL
 LD HL,KS_HNAME-1
 ADD HL,BC                      ; its last
 LD DE,(KS_HPTR)
 DEC DE
 LDDR
 LD A,05CH
 LD (DE),A
 LD (KS_HPTR),DE
 LD HL,KS_HBUF_END              ; at most K_HOME_MAX characters
 OR A
 SBC HL,DE
 LD DE,K_HOME_MAX+1
 OR A
 SBC HL,DE
 JP NC,KS_HOME_FAIL
 LD HL,(KS_HPL)                 ; the parent next
 LD (KS_HCL),HL
 POP BC
 LD A,H
 OR L
 JR Z,KS_HOME_MADE              ; (it was the root)
 DEC B
 JP NZ,KS_HOME_UP
 JR KS_HOME_BAD                 ; (more than 16 deep)
KS_HOME_FAIL:
 POP BC
KS_HOME_BAD:
 CALL KS_HOME_END
 LD DE,K_MSG_NOHOME
 SCF
 RET
KS_HOME_MADE:                   ; the command line: its length, the path
 CALL KS_HOME_END
 LD A,1
 LD (KS_HMADE),A
 LD HL,KS_HBUF_END
 LD DE,(KS_HPTR)
 OR A
 SBC HL,DE
 LD B,H
 LD C,L
 LD A,C
 LD (CMDLINE),A
 EX DE,HL
 LD DE,CMDLINE+1
 LDIR
 LD A,13
 LD (DE),A
KS_HOME_KEEP:
 OR A                           ; (NC)
 RET
; After K_HOME, when KS_HOMEHERE made the path: the folder K_HOME went to
; (K_HOMECL) is the one LSX was in (KS_HSTART). Two entries of one name in a
; damaged folder could take K_HOME to the other, whose DAT D_LOAD would
; read. CF, DE: not so.
KS_HOMESAME:
 LD A,(KS_HMADE)
 OR A
 RET Z                          ; (NC: a folder given, or \SLANGIDE)
 LD HL,(K_HOMECL)
 LD DE,(KS_HSTART)
 OR A
 SBC HL,DE
 RET Z
 LD DE,K_MSG_NOHOME
 SCF
 RET

; K_HOME (or KS_HOMESAME) stopped the start, DE = the message. A path made
; here: LSX back to the folder it was in (K_HOME moved it while it checked:
; one 5AH to the path, the drive is K_ABORT's; whatever its answer, the
; start stops). Then K_ABORT.
KS_HOMEBACK:
 LD A,(KS_HMADE)
 OR A
 JP Z,K_ABORT
 PUSH DE
 LD DE,(KS_HPTR)
 LD C,05AH
 CALL K_BDOSCALL
 POP DE
 JP K_ABORT

; Before S_INIT hides the graphics (its palette 00H x 3): a turboZ's palette
; digital (1FB0H 0). One left analog (bit 7) takes S_INIT's digital palette
; nowhere: the graphics would stay seen, in the IDE and after ESC Q, which
; leaves the palette and 1FB0H as they are. A turbo only (its
; CTC is LSX's: as X_ISTURBO); a plain X1's 1FB0H is not touched.
KS_DIGITAL:
 LD HL,(LSX_CTC)
 LD DE,TURBO_CTC2
 OR A
 SBC HL,DE
 RET NZ
 LD BC,01FB0H
 XOR A
 OUT (C),A
 RET

; HL = B bytes of a directory entry's name or extension: Z when they can be
; a path's part: characters above a space, none of \ / : . * ? (as
; F_NAME_CHARS takes a typed name's: bytes from 80H too), then
; only spaces (a damaged "IDE OLD" is not "IDE").
KS_HOME_NAMEOK:
 LD A,(HL)
 CP ' '
 JR Z,KS_HOME_PAD
 JR C,KS_HOME_NAMEBAD
 PUSH HL
 PUSH BC
 LD HL,KS_HOME_SEPS
 LD BC,KS_HOME_SEPS_LEN
 CPIR
 POP BC
 POP HL
 JR Z,KS_HOME_NAMEBAD
 INC HL
 DJNZ KS_HOME_NAMEOK
 XOR A                          ; (Z: all of it a name)
 RET
KS_HOME_PAD:
 LD A,(HL)
 CP ' '
 RET NZ
 INC HL
 DJNZ KS_HOME_PAD
 RET
KS_HOME_NAMEBAD:
 OR 1                           ; (NZ: A is not 0 here)
 RET
KS_HOME_SEPS: DB 05CH,"/:.*?"
KS_HOME_SEPS_LEN EQU $-KS_HOME_SEPS

; HL = a folder's cluster: Z when the last 11H (K_FCBTMP) looked in it (LSX
; writes the folder it looked in, + 1, to FCB+0EH; it may look in the root
; instead when it cannot read a folder).
KS_HOME_INHERE:
 INC HL
 LD DE,(K_FCBTMP+FCB_RECSIZE)
 OR A
 SBC HL,DE
 RET

; F_TGT back to LSX's current folder, LSX's copy of the last entry dropped
; (5FH, as K_DOTCL). Keeps AF.
KS_HOME_END:
 PUSH AF
 LD HL,0
 LD (F_TGT),HL
 LD BC,0FF5FH
 LD D,0FFH
 CALL K_BDOSCALL
 POP AF
 RET
KS_DATNAME:  DB "SLANGIDE.DAT",0
KS_HMADE:    DB 0                   ; 1: the path made here (KS_HOMESAME)
KS_HSTART:   DW 0                   ; the folder LSX was in
KS_HCL:      DW 0                   ; the folder whose name is looked for
KS_HPL:      DW 0                   ;  and its parent
KS_HPTR:     DW 0                   ; the path's first character (made from the end)
KS_HNAME:    DS 13
KS_HBUF:     DS K_HOME_MAX+16
KS_HBUF_END: DB 0                   ; (the path's end: KS_HOMEBACK's 5AH)

; The start-up's own messages (here, not in the resident kernel:
; the kernel full). K_ABORT prints them before anything is read to 4000H.
K_MSG_SWPUSE: DB "Using E:SLANGIDE.SWP...",13,0
K_MSG_EMMUSE: DB "Using the EMM...",13,0
K_ASK_DISK: DB "The EMM holds a RAM disk (E:). Erase it for the IDE? (Y/N)",13,0
K_ASK_EMM: DB "The IDE needs the EMM; what is in it now will be lost. Go on? (Y/N)",13,0
K_MSG_SWPREAD: DB "SLANGIDE: E:SLANGIDE.SWP could not be read; it was left as it was.",13,10,"$"
K_MSG_SWPNOT: DB "SLANGIDE: E:SLANGIDE.SWP is not the IDE's; it was left as it was.",13,10,"$"
K_MSG_SWPROOM: DB "SLANGIDE: not enough room on E: (make room, or FORMAT E:).",13,10,"$"
K_MSG_SWPSPLIT: DB "SLANGIDE: E:SLANGIDE.SWP is not in a row on E: (copy E:'s files off, FORMAT E:).",13,10,"$"
K_MSG_SWPMAKE: DB "Making E:SLANGIDE.SWP (about 377KB)...",13,0
K_MSG_SWPFIND: DB "Finding it in the EMM...",13,0
K_MSG_LSXVER: DB "SLANGIDE: needs LSX-Dodgers 1.62c or later for the X1.",13,10,"$"
K_MSG_NOSTORE: DB "SLANGIDE: no EMM, and the IDE's folder is not on a hard disk (LD-hdd).",13,10,"$"
K_MSG_HDTHERE: DB "SLANGIDE: SLIDE??.SWP is in the drive's root (or the IDE's folder could not be read); it was left as it was.",13,10,"$"
K_MSG_HDPART: DB "SLANGIDE: some of SLIDE00.SWP-SLIDE46.SWP are not in the IDE's folder; the others were left as they were (delete them).",13,10,"$"
K_MSG_HDNOT: DB "SLANGIDE: SLIDE??.SWP in the IDE's folder is not the IDE's (another version?); it was left as it was.",13,10,"$"
K_MSG_HDUSE: DB "Using SLIDE??.SWP on the hard disk...",13,0
K_MSG_HDROOM: DB "SLANGIDE: not enough room on the hard disk (about 450KB).",13,10,"$"
K_MSG_HDBAD: DB "SLANGIDE: the files on the hard disk could not be used (another LSX?).",13,10,"$"
K_MSG_HDMAKE: DB "Making SLIDE??.SWP on the hard disk (about 380KB)...",13,0
K_MSG_SMALLEMM: DB "SLANGIDE: the EMM is too small (426KB or more needed),",13,10
                DB "and the IDE's folder is not on a hard disk (LD-hdd).",13,10,"$"
K_MSG_EMMHDD: DB "The EMM is too small for the IDE: the hard disk is used (slower).",13,0
K_MSG_EROOMHDD: DB "No room on E: for the IDE: the hard disk is used (slower).",13,0
K_MSG_EMMKEPT: DB "SLANGIDE: the EMM was left as it was.",13,10,"$"

; HDDRV.ASM, assembled at HD_BASE, kept here (HD_SETUP copies it there).
KS_HDIMG:
 ORG HD_BASE,KS_HDIMG-KS_BASE+K_END-K_BASE
 INCLUDE "HDDRV.ASM"
 ORG KS_HDIMG+HD_END-HD_BASE,KS_HDIMG+HD_END-HD_BASE-KS_BASE+K_END-K_BASE
