; x1cli kernel - SLANG.DAT into the storage and RAM.
;
; SLANG.DAT is looked for in LSX-Dodgers' current folder, then in \SLANGIDE
; of the current drive (START.ASM S_PLACES, S_DATAT). Its form is the X1 IDE's SLANGIDE.DAT
; (tools/build.py make_dat): a 32-byte header ("SLD1", the version in 8
; bytes, the count of entries at +12, the table's CRC-16 at +13), 16-byte
; entries (page, offset in it, length, place in the file in 3 bytes, CRC-16
; of the contents), then the contents. The header and the table are checked
; whole before anything is copied: the magic, the version (this COM's), 1-32
; entries, the table's CRC; every entry within its page, within the file,
; one per page and from offset 0, and its page one of D_PAGES. The
; compiler's resident page (PG_COMP0) and CX1 (PG_COMPX) are not pages of
; the storage: they go to RAM (COMP_BASE, C000H), where nothing else comes
; while SLANG.COM runs; every other entry goes to its page, written whole
; (the rest of the page 0). Each entry's CRC is checked as it is read. The table stays
; (D_TABLE): K_RUNCOMP reads the two RAM entries again (D_RAMAGAIN) when
; the compiler starts a second time (chost_failed.inc).

D_HEAD_SIZE     EQU 32
D_ENTRY_SIZE    EQU 16
D_ENTRIES_MAX   EQU 32
D_COUNT         EQU 12
D_TCRC          EQU 13
DE_PAGE         EQU 0
DE_OFFSET       EQU 1
DE_LENGTH       EQU 3
DE_PLACE        EQU 5
DE_CRC          EQU 8
D_BUF           EQU WIN_BASE        ; (nothing in the window while the DAT is read)
D_CRCTAB        EQU K_LOW           ; 512 bytes (D_CRCMAKE; KERNEL.ASM K_LOW)
D_CHUNK         EQU 02000H

; Start-up: SLANG.DAT (S_DATNAME: its path) into the storage and RAM. CF:
; HL = message.
D_LOAD:
 CALL D_CRCMAKE
 CALL D_OPEN
 RET C
 CALL D_CHECKED
 JR C,D_LOAD_CLOSE
 XOR A                          ; all of them
 CALL D_COPYALL
D_LOAD_CLOSE:
 PUSH AF
 PUSH HL
 LD A,(D_HANDLE)
 CALL K_FCLOSE
 POP HL
 POP AF
 RET

; The compiler starts again: its resident page and CX1 from SLANG.DAT
; again (the table checked at the start; the file found again by its path).
; CF: HL = message.
D_RAMAGAIN:
 CALL D_CRCMAKE
 CALL D_OPEN
 RET C
 LD A,1                         ; the RAM ones only
 CALL D_COPYALL
 JR D_LOAD_CLOSE

; S_DATNAME opened. CF: HL = message.
D_OPEN:
 LD HL,S_DATNAME
 LD B,FA_READ
 CALL K_FOPEN
 LD HL,K_MSG_NODAT
 RET C
 LD (D_HANDLE),A
 RET

; A = 0: every entry, 1: the RAM ones only: copied, each CRC checked. CF:
; HL = message.
D_COPYALL:
 LD (D_RAMONLY),A
 LD IX,D_TABLE
 LD A,(D_N)
 LD B,A
D_COPYALL_NEXT:
 PUSH BC
 LD E,(IX+DE_PAGE)
 CALL D_INRAM
 JR NC,D_COPYALL_ONE            ; a RAM one: always
 LD A,(D_RAMONLY)               ; a storage page: not when RAM ones only
 OR A
 JR NZ,D_COPYALL_ON
D_COPYALL_ONE:
 CALL D_COPY
 JR C,D_COPYALL_FAIL
D_COPYALL_ON:
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 POP BC
 DJNZ D_COPYALL_NEXT
 OR A
 RET
D_COPYALL_FAIL:
 POP BC
 RET

; E = page -> NC: a RAM one, HL = its address in RAM; CF: a storage page.
; Keeps BC, DE.
D_INRAM:
 LD A,E
 LD HL,COMP_BASE
 CP PG_COMP0
 RET Z                          ; (NC: Z after CP equal)
 LD HL,0C000H
 CP PG_COMPX
 RET Z
 SCF
 RET

; The header and the table into K_XFER and D_TABLE, checked. CF: HL =
; message.
D_CHECKED:
 LD A,(D_HANDLE)                ; the file's size (FCB+16..18)
 CALL F_OPENFCB
 LD L,(IX+16)
 LD H,(IX+17)
 LD A,(IX+18)
 LD (D_SIZE),HL
 LD (D_SIZE+2),A
 LD HL,0                        ; the header
 XOR A
 LD DE,K_XFER
 LD BC,D_HEAD_SIZE
 CALL D_READ
 JP C,D_SHORT
 LD HL,K_XFER                   ; "SLD1"
 LD DE,D_MAGIC
 LD B,4
 CALL K_SAME
 JP NZ,D_FORM
 LD DE,K_VERSION                ; the version, as this COM's
 LD B,8
 CALL K_SAME
 LD HL,K_MSG_DATVER
 SCF
 RET NZ
 LD A,(K_XFER+D_COUNT)
 LD (D_N),A
 OR A
 JP Z,D_FORM
 CP D_ENTRIES_MAX+1
 JP NC,D_FORM
 LD HL,(K_XFER+D_TCRC)
 LD (D_WANTCRC),HL
 LD A,(D_N)                     ; the table: 16 * n bytes after the header
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 LD B,H
 LD C,L
 PUSH BC
 LD HL,D_HEAD_SIZE
 XOR A
 LD DE,D_TABLE
 CALL D_READ
 POP BC
 JP C,D_SHORT
 LD HL,D_TABLE                  ; its CRC
 CALL D_CRC
 LD HL,(D_WANTCRC)
 OR A
 SBC HL,DE
 JP NZ,D_BROKEN
 LD HL,D_SEEN                   ; no page seen yet
 LD B,D_NPAGES
D_SEEN_CLEAR:
 LD (HL),0
 INC HL
 DJNZ D_SEEN_CLEAR
 LD IX,D_TABLE                  ; every entry, before anything is copied
 LD A,(D_N)
 LD B,A
D_CHECK_ENTRY:
 PUSH BC
 LD A,(IX+DE_OFFSET)            ; from offset 0, 1..2000H bytes
 OR (IX+DE_OFFSET+1)
 JP NZ,D_FORM_POP
 LD L,(IX+DE_LENGTH)
 LD H,(IX+DE_LENGTH+1)
 LD A,H
 OR L
 JP Z,D_FORM_POP
 LD DE,02001H
 OR A
 SBC HL,DE
 JP NC,D_FORM_POP
 LD A,(IX+DE_PAGE)              ; one of D_PAGES, once
 LD HL,D_PAGES
 LD BC,D_NPAGES
 CPIR
 JP NZ,D_FORM_POP
 LD DE,D_PAGES+1                ; HL - (D_PAGES + 1): its index
 OR A
 SBC HL,DE
 LD DE,D_SEEN
 ADD HL,DE
 LD A,(HL)
 OR A
 JP NZ,D_FORM_POP
 INC (HL)
 LD E,(IX+DE_PAGE)              ; a storage page there?
 CALL D_INRAM
 JR NC,D_CHECK_RAM
 CALL EM_PAGEADDR
 JP C,D_FORM_POP
 JR D_CHECK_PLACE
D_CHECK_RAM:                    ; RAM: CX1 as long as the build made it (C000H
 LD A,E                         ;  on: not past it, where the BDOS may be; the
 CP PG_COMPX                    ;  resident page has its 8K at COMP_BASE)
 JR NZ,D_CHECK_PLACE
 LD L,(IX+DE_LENGTH)
 LD H,(IX+DE_LENGTH+1)
 LD DE,K_COMPX_LEN
 OR A
 SBC HL,DE
 JP NZ,D_FORM_POP
D_CHECK_PLACE:
 LD L,(IX+DE_PLACE)             ; place + length <= the file's size (24 bits)
 LD H,(IX+DE_PLACE+1)
 LD A,(IX+DE_PLACE+2)
 LD E,(IX+DE_LENGTH)
 LD D,(IX+DE_LENGTH+1)
 ADD HL,DE
 ADC A,0
 JP C,D_FORM_POP
 LD C,A
 LD DE,(D_SIZE)
 EX DE,HL
 OR A
 SBC HL,DE
 LD A,(D_SIZE+2)
 SBC A,C
 JP C,D_FORM_POP
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 POP BC
 DEC B
 JP NZ,D_CHECK_ENTRY
 LD HL,D_SEEN                   ; every page given (an SLB page past its end
 LD B,D_NNEED                   ;  is not: D_PAGES' last ones)
D_NEED_NEXT:
 LD A,(HL)
 OR A
 JP Z,D_FORM
 INC HL
 DJNZ D_NEED_NEXT
 OR A
 RET
D_FORM_POP:
 POP BC
D_FORM:
 LD HL,K_MSG_DATFORM
 SCF
 RET
D_SHORT:
 LD HL,K_MSG_DATSHORT
 SCF
 RET
D_BROKEN:
 LD HL,K_MSG_DATBAD
 SCF
 RET

; IX = an entry: its contents to its page (or RAM), D_CHUNK at a time
; through D_BUF (a storage page) or straight (RAM); the CRC checked after.
; CF: HL = message.
D_COPY:
 LD L,(IX+DE_PLACE)
 LD H,(IX+DE_PLACE+1)
 LD A,(IX+DE_PLACE+2)
 LD (D_AT),HL
 LD (D_AT+2),A
 LD L,(IX+DE_LENGTH)
 LD H,(IX+DE_LENGTH+1)
 LD B,H
 LD C,L
 LD E,(IX+DE_PAGE)
 CALL D_INRAM
 JR C,D_COPY_STORE
 EX DE,HL                       ; DE = RAM
 LD HL,(D_AT)
 LD A,(D_AT+2)
 PUSH DE
 PUSH BC
 CALL D_READ
 POP BC
 POP HL
 JP C,D_SHORT
 CALL D_CRC
 JR D_COPY_DONE
D_COPY_STORE:                   ; (an entry is at most D_CHUNK: one read)
 PUSH BC                        ; the page as the EMM has it now (the last
 LD A,(IX+DE_PAGE)              ;  run's): when its first bytes have the
 LD HL,0                        ;  entry's CRC and the rest is 0, nothing is
 LD DE,D_BUF                    ;  read (D_KEEP: not a floppy's 112K each time)
 LD BC,02000H
 CALL K_SREAD
 POP BC
 JR C,D_COPY_READ
 CALL D_KEEP
 RET Z
D_COPY_READ:
 LD HL,(D_AT)
 LD A,(D_AT+2)
 LD DE,D_BUF
 PUSH BC
 CALL D_READ
 POP BC
 JP C,D_SHORT
 PUSH BC
 LD HL,D_BUF
 CALL D_CRC
 POP BC
 PUSH DE
 LD HL,D_BUF                    ; the rest of the page: 0 (the whole page
 ADD HL,BC                      ;  written: nothing older stays beside it)
 LD D,H
 LD E,L
 LD HL,D_BUF+02000H
 OR A
 SBC HL,DE
 LD B,H
 LD C,L
 LD H,D
 LD L,E
 LD A,B
 OR C
 JR Z,D_COPY_FULL
 LD (HL),0
 DEC BC
 LD A,B
 OR C
 JR Z,D_COPY_FULL
 INC DE
 LDIR
D_COPY_FULL:
 LD A,(IX+DE_PAGE)
 LD HL,0
 LD DE,D_BUF
 LD BC,02000H
 CALL K_SWRITE
 POP DE
 JP C,D_FORM
D_COPY_DONE:                    ; DE = the CRC
 LD L,(IX+DE_CRC)
 LD H,(IX+DE_CRC+1)
 OR A
 SBC HL,DE
 JP NZ,D_BROKEN
 RET

; IX = an entry, BC = its length, D_BUF = its page as the EMM has it ->
; Z: the page holds the entry: the CRC of its first BC bytes is the
; entry's CRC in the table, and every byte after them is 0. The page is
; then kept (D_KEPT counts them). Keeps BC, IX.
D_KEEP:
 PUSH BC
 LD HL,D_BUF
 CALL D_CRC                     ; DE = the CRC of its first BC bytes
 POP BC
 LD L,(IX+DE_CRC)
 LD H,(IX+DE_CRC+1)
 OR A
 SBC HL,DE
 RET NZ
 LD HL,D_BUF                    ; the rest: 0
 ADD HL,BC
 PUSH BC
 EX DE,HL
 LD HL,D_BUF+02000H
 OR A
 SBC HL,DE                      ; HL = the rest's length (DE: its start)
 LD B,H
 LD C,L
 EX DE,HL
D_KEEP_ZERO:
 LD A,B
 OR C
 JR Z,D_KEEP_YES
 LD A,(HL)
 OR A
 JR NZ,D_KEEP_NO
 INC HL
 DEC BC
 JR D_KEEP_ZERO
D_KEEP_YES:
 LD HL,D_KEPT
 INC (HL)
 XOR A                          ; (Z)
D_KEEP_NO:
 POP BC
 RET

; A:HL = place in the file, DE = RAM, BC = count: read. CF: the file ends
; before (or the BDOS fails). (The X1 IDE's D_READ.)
D_READ:
 PUSH IX
 PUSH BC
 PUSH DE
 PUSH AF
 PUSH HL
 LD A,(D_HANDLE)
 CALL F_OPENFCB
 POP HL
 POP AF
 LD (IX+FCB_RANDOM),L
 LD (IX+FCB_RANDOM+1),H
 LD (IX+FCB_RANDOM+2),A
 LD (IX+FCB_RANDOM+3),0
 POP DE
 PUSH DE
 LD C,01AH
 CALL K_BDOSCALL
 PUSH IX
 POP DE
 POP HL                         ; (DE pushed above: drop it)
 POP HL                         ; HL = count
 PUSH HL
 LD C,027H
 CALL K_BDOSCALL
 POP DE                         ; DE = wanted
 OR A                           ; A = 0: all of it came (a failure may leave
 JR NZ,D_READ_BAD               ;  HL as it was)
 SBC HL,DE                      ; got - wanted: 0 when all came
 POP IX
 RET Z
 SCF
 RET
D_READ_BAD:
 POP IX
 SCF
 RET

; HL = bytes, BC = count -> DE = their CRC-16/CCITT (1021H, from 0FFFFH, as
; tools/build.py crc16), a byte at a time through D_CRCTAB (made by
; D_CRCMAKE: the msx host's). Keeps IX, IY; not BC, HL, BC', DE', HL'. The bytes in DE, the
; CRC in BC, the table in HL; the count in the other registers: count mod 8
; bytes one at a time (D'), then 8 at a time (B' a pass's, C' the passes).
D_CRC:
 LD DE,0FFFFH
 LD A,B
 OR C
 RET Z
 PUSH BC
 EXX
 POP BC
 LD A,C
 AND 7
 LD D,A                         ; D' = the bytes one at a time
 SRL B                          ; BC' = the 8s
 RR C
 SRL B
 RR C
 SRL B
 RR C
 LD A,C                         ; B' = their low byte (DJNZ), C' = their high
 LD C,B                         ;  byte, + 1 when the low is not 0 (0: none)
 LD B,A
 OR A
 JR Z,D_CRC_START
 INC C
D_CRC_START:
 EXX
 EX DE,HL                       ; DE = the bytes, BC = 0FFFFH
 LD B,H
 LD C,L
 LD H,D_CRCTAB/256
D_CRC_ONE:
 EXX
 LD A,D
 OR A
 JR Z,D_CRC_EIGHTS
 DEC D
 EXX
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 JR D_CRC_ONE
D_CRC_EIGHTS:
 LD A,C
 OR A
 JR Z,D_CRC_END
 EXX
D_CRC_EIGHT:
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 LD A,(DE)                      ; the table's index: the CRC's high byte and the byte
 INC DE
 XOR B
 LD L,A
 LD A,(HL)                      ; the new high byte: the table's, and the old low byte
 XOR C
 LD B,A
 INC H
 LD C,(HL)                      ; the new low byte: the table's
 DEC H
 EXX
 DJNZ D_CRC_PASS
 DEC C
 JR Z,D_CRC_END
D_CRC_PASS:
 EXX
 JP D_CRC_EIGHT
D_CRC_END:
 EXX
 LD D,B
 LD E,C
 RET

; D_CRCTAB: for each byte n, the CRC step of n * 256 (the high bytes, then
; at D_CRCTAB + 256 the low bytes).
D_CRCMAKE:
 LD C,0
D_CRCMAKE_NEXT:
 LD D,C
 LD E,0
 LD B,8
D_CRCMAKE_BIT:
 SLA E
 RL D
 JR NC,D_CRCMAKE_NOXOR
 LD A,D
 XOR 010H
 LD D,A
 LD A,E
 XOR 021H
 LD E,A
D_CRCMAKE_NOXOR:
 DJNZ D_CRCMAKE_BIT
 LD L,C
 LD H,D_CRCTAB/256
 LD (HL),D
 INC H
 LD (HL),E
 INC C
 JR NZ,D_CRCMAKE_NEXT
 RET

; The pages SLANG.DAT gives: the first D_NNEED always (the compiler's, the
; SLB's first ones, the built libraries), then the SLB's later pages, which
; a shorter SLB has not (tools/build.py: the SLB's pages and K_SLBN).
D_PAGES:     DB PG_COMP0, PG_COMP1, PG_COMP2, PG_COMP3, PG_COMP4, PG_COMPX
             DB PG_LIBB, PG_LIBB+1, PG_LIBB+2
             DB PG_SLB0, PG_SLB0+1, PG_SLB0+2, PG_SLB0+3, PG_SLB0+4, PG_SLB0+5, PG_SLB0+6
D_NPAGES        EQU $-D_PAGES
D_NNEED         EQU 9+K_SLBN       ; (K_SLBN: edsize.inc)
D_MAGIC:     DB "SLD1"
D_HANDLE:    DB 0
D_N:         DB 0
D_RAMONLY:   DB 0
D_KEPT:      DB 0                   ; storage pages the EMM had already (D_KEEP)
D_SIZE:      DS 3
D_WANTCRC:   DW 0
D_AT:        DS 3
D_SEEN:      DS D_NPAGES
D_TABLE         EQU K_LOW+0200H