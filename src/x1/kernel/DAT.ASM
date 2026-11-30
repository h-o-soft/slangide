; x1 kernel - SLANGIDE.DAT into the storage. The header and the
; table are checked whole before anything is copied: the magic, the
; version (the COM's), 1-32 entries, the table's CRC; every entry within one
; page of the storage, within the file, and not over another; then each
; entry's contents are copied with its CRC checked, and a file that ends
; early stops it. The file is read once: a wrong CRC is found after its
; entry is written, and the IDE stops (at start-up, and when K_RUNCOMP or
; K_RETURN reads it again): what it leaves is only in the components' pages
; (D_PAGESOK), read again from the DAT at the next start. The text is never
; written. The editor's data (PG_EDIT1 from EDIT_CODE1) is kept when the
; running IDE reads it again (D_KEEPDATA); at start-up its page is cleared
; whole, as on every start (nothing is carried over between starts).
; The header and the table come into K_XFER.

D_HEAD_SIZE     EQU 32
D_ENTRY_SIZE    EQU 16
D_ENTRIES_MAX   EQU 32
D_COUNT         EQU 12                  ; header: the number of entries
D_TCRC          EQU 13                  ;  the table's CRC16
DE_PAGE         EQU 0                   ; entry: page, offset, length, place (3), CRC
DE_OFFSET       EQU 1
DE_LENGTH       EQU 3
DE_PLACE        EQU 5
DE_CRC          EQU 8
; The contents are read 8K at a time into the window's RAM: nothing is in
; the window while SLANGIDE.DAT is read (at start-up; K_RUNCOMP empties it
; first). 27H's HL is the byte count (LSX-Dodgers).
D_BUF           EQU WIN_BASE
D_CHUNK         EQU 02000H

; Start-up: the entries into the storage. CF: DE = message for K_ABORT.
D_LOAD:
 LD DE,D_PATH                   ; "X:\A\B\SLANGIDE.DAT": the IDE's folder by
 LD A,(K_CURDRV)                ;  its path (found from the root on the disk
 ADD A,'A'                      ;  there now), not the editor's folder nor
 LD (DE),A                      ;  LSX's current one
 INC DE
 LD A,':'
 LD (DE),A
 INC DE
 LD HL,K_ABS
D_LOAD_ABS:
 LD A,(HL)
 OR A
 JR Z,D_LOAD_NAME
 LDI
 JR D_LOAD_ABS
D_LOAD_NAME:
 LD HL,D_NAME
 LD BC,D_NAME_END-D_NAME
 LDIR
 LD HL,D_PATH
 LD B,FA_READ
 CALL K_FOPEN
 LD DE,K_MSG_NODAT
 RET C
 LD (D_HANDLE),A
 CALL D_CHECKED
 PUSH AF
 PUSH DE
 LD A,(D_HANDLE)
 CALL K_FCLOSE
 POP DE
 POP AF
 RET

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
 CALL SW_SAME
 JP NZ,D_FORM
 LD DE,K_VERSION                ; the version, as this COM's
 LD B,8
 CALL SW_SAME
 LD DE,K_MSG_DATVER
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
 LD (D_TLEN),BC
 LD HL,D_HEAD_SIZE
 XOR A
 LD DE,D_TABLE
 CALL D_READ
 JP C,D_SHORT
 LD HL,0FFFFH                   ; its CRC
 LD (D_CRCV),HL
 LD HL,D_TABLE
 LD BC,(D_TLEN)
D_TCRC_NEXT:
 LD A,(HL)
 CALL D_CRC
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,D_TCRC_NEXT
 LD HL,(D_CRCV)
 LD DE,(D_WANTCRC)
 OR A
 SBC HL,DE
 JP NZ,D_BROKEN
 ; every entry, before anything is copied
 LD IX,D_TABLE
 LD A,(D_N)
 LD B,A
D_CHECK_ENTRY:
 PUSH BC
 LD L,(IX+DE_LENGTH)            ; length 1..2000H, offset + length <= 2000H
 LD H,(IX+DE_LENGTH+1)
 LD A,H
 OR L
 JP Z,D_FORM_POP
 LD E,(IX+DE_OFFSET)
 LD D,(IX+DE_OFFSET+1)
 ADD HL,DE
 JP C,D_FORM_POP
 LD DE,02001H
 OR A
 SBC HL,DE
 JP NC,D_FORM_POP
 LD A,(IX+DE_PAGE)              ; a component's page only (never the text)
 LD HL,D_PAGESOK
D_PAGEOK_NEXT:
 LD C,(HL)
 INC C
 JP Z,D_FORM_POP                ; (0FFH ends the list)
 CP (HL)
 JR Z,D_PAGEOK
 INC HL
 JR D_PAGEOK_NEXT
D_PAGEOK:
 LD HL,D_COMPNEED               ; a compiler page: one entry, from offset 0
 LD B,5                         ;  (its tail, not in the DAT, stays 0)
D_PAGEOK_COMP:
 CP (HL)
 JR NZ,D_PAGEOK_NOTCOMP
 LD C,A
 LD A,(IX+DE_OFFSET)
 OR (IX+DE_OFFSET+1)
 JP NZ,D_FORM_POP
 LD A,C
 JR D_PAGEOK_EDIT
D_PAGEOK_NOTCOMP:
 INC HL
 INC HL
 INC HL
 DJNZ D_PAGEOK_COMP
D_PAGEOK_EDIT:
 CP PG_EDIT1                    ; the editor's second page: code only, never
 JR NZ,D_PAGEOK_STORE           ;  into its data (EDIT_CODE1 on)
 LD L,(IX+DE_OFFSET)
 LD H,(IX+DE_OFFSET+1)
 LD E,(IX+DE_LENGTH)
 LD D,(IX+DE_LENGTH+1)
 ADD HL,DE
 LD DE,EDIT_CODE1+1
 OR A
 SBC HL,DE
 JP NC,D_FORM_POP
D_PAGEOK_STORE:
 LD E,(IX+DE_PAGE)              ; and of the storage
 CALL EM_PAGEADDR
 JP C,D_FORM_POP
 LD L,(IX+DE_PLACE)             ; place + length <= the file's size (24 bits)
 LD H,(IX+DE_PLACE+1)
 LD A,(IX+DE_PLACE+2)
 LD E,(IX+DE_LENGTH)
 LD D,(IX+DE_LENGTH+1)
 ADD HL,DE
 ADC A,0
 JP C,D_FORM_POP                ; past 24 bits
 LD C,A
 LD DE,(D_SIZE)
 EX DE,HL
 OR A
 SBC HL,DE
 LD A,(D_SIZE+2)
 SBC A,C
 JP C,D_FORM_POP
 CALL D_OVERLAP                 ; not over an entry before it
 JP C,D_FORM_POP
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 POP BC
 DEC B
 JP NZ,D_CHECK_ENTRY
 ; a component's first bytes must come from this DAT: an entry at offset
 ; 0 of PG_EDIT0 (the editor) or PG_DEMO (the demo, the tests' DATs), at
 ; least its JP and mark (7 bytes). Their lengths: K_RUNCOMP checks the
 ; entry jump against them, and starts the editor when there is one.
 LD HL,0
 LD (D_DEMOLEN),HL
 LD (D_EDITLEN),HL
 LD (D_EX1LEN),HL
 XOR A                          ; no compiler page seen yet
 LD B,2*D_COMPN+1
 LD DE,D_COMPGOT
D_NEED_CLEAR:
 LD (DE),A
 INC DE
 DJNZ D_NEED_CLEAR
 XOR A
 LD (D_EDIT1),A
 LD IX,D_TABLE
 LD A,(D_N)
 LD B,A
D_NEED_ENTRY:
 LD A,(IX+DE_OFFSET)
 OR (IX+DE_OFFSET+1)
 JR NZ,D_NEED_ON
 LD L,(IX+DE_LENGTH)            ; (a compiler page from offset 0: noted)
 LD H,(IX+DE_LENGTH+1)
 LD A,(IX+DE_PAGE)
 CALL D_COMPNOTE
 CP PG_EX1                      ; (the editor's helper EX1 from offset 0:
 JR NZ,D_NEED_NOTEX1            ;  its length, checked with the editor's;
 LD (D_EX1LEN),HL               ;  its CRC the build's)
 PUSH HL
 LD L,(IX+DE_CRC)
 LD H,(IX+DE_CRC+1)
 LD DE,K_EX1_CRC
 OR A
 SBC HL,DE
 POP HL
 JP NZ,D_FORM
 LD A,PG_EX1
D_NEED_NOTEX1:
 CP PG_EDIT1                    ; (PG_EDIT1 from offset 0: the editor's
 JR NZ,D_NEED_LEN               ;  second page is given: its length, for
                                ;  its end mark: K_RUNCOMP)
 LD A,1
 LD (D_EDIT1),A
 LD L,(IX+DE_LENGTH)
 LD H,(IX+DE_LENGTH+1)
 LD (D_EDIT1LEN),HL
D_NEED_LEN:
 LD L,(IX+DE_LENGTH)
 LD H,(IX+DE_LENGTH+1)
 LD A,H
 OR A
 JR NZ,D_NEED_LONG
 LD A,L
 CP 7
 JR C,D_NEED_ON
D_NEED_LONG:
 LD A,(IX+DE_PAGE)
 CP PG_DEMO
 JR NZ,D_NEED_EDIT
 LD (D_DEMOLEN),HL
D_NEED_EDIT:
 CP PG_EDIT0
 JR NZ,D_NEED_ON
 LD (D_EDITLEN),HL
D_NEED_ON:
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 DJNZ D_NEED_ENTRY
 LD HL,(D_EDITLEN)              ; the editor: all of its first page and of
 LD A,H                         ;  its second page's code (the build's
 OR L                           ;  K_EDIT1_LEN), or not at all
 JR Z,D_NEED_EDITOK
 LD DE,02000H
 OR A
 SBC HL,DE
 JP NZ,D_FORM
 LD A,(D_EDIT1)
 OR A
 JP Z,D_FORM
 LD HL,(D_EDIT1LEN)
 LD DE,K_EDIT1_LEN
 OR A
 SBC HL,DE
 JP NZ,D_FORM
 LD HL,(D_EX1LEN)               ; and its helper EX1 whole (not one left
 LD DE,K_EX1_LEN                ;  in the storage)
 OR A
 SBC HL,DE
 JP NZ,D_FORM
D_NEED_EDITOK:
 LD HL,(D_COMPGOT)              ; the compiler (PG_COMP0 from offset 0): all
 LD (D_COMPLEN),HL              ;  of its pages and the SLB's, each as long
 LD A,H                         ;  as the build made it (edsize.inc), or
 OR L                           ;  not at all
 JR Z,D_NEED_COMPOK
 LD HL,D_COMPNEED+1
 LD DE,D_COMPGOT
 LD B,2*D_COMPN
D_NEED_COMPPAGE:
 LD A,(DE)
 CP (HL)
 JP NZ,D_FORM
 INC DE
 INC HL
 BIT 0,B                        ; (after a length's high byte: past the
 JR Z,D_NEED_COMPNEXT           ;  next page's number)
 INC HL
D_NEED_COMPNEXT:
 DJNZ D_NEED_COMPPAGE
D_NEED_COMPOK:
 LD HL,(D_DEMOLEN)
 LD DE,(D_EDITLEN)
 LD A,H
 OR L
 OR D
 OR E
 JP Z,D_FORM
D_NEED_FOUND:
 ; every page an entry writes: 0 first (no older contents stay beside it)
 LD IX,D_TABLE
 LD A,(D_N)
 LD B,A
D_CLEAR_PAGE:
 PUSH BC
 LD E,(IX+DE_PAGE)
 LD A,(D_KEEPDATA)              ; read again while the IDE runs: the editor's
 OR A                           ;  data (PG_EDIT1 from EDIT_CODE1) stays, and
 JR Z,D_CLEAR_IT                ;  so its page is not cleared (its code is
 LD A,E                         ;  written again from the DAT)
 CP PG_EDIT1
 JR Z,D_CLEAR_SKIP
D_CLEAR_IT:
 XOR A
 CALL K_PAGEFILL
D_CLEAR_SKIP:
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 POP BC
 DJNZ D_CLEAR_PAGE
 ; then copy each, its CRC checked
 LD IX,D_TABLE
 LD A,(D_N)
 LD B,A
D_COPY_ENTRY:
 PUSH BC
 CALL D_COPY
 POP BC
 RET C
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 DJNZ D_COPY_ENTRY
 OR A
 RET
D_FORM_POP:
 POP BC
D_FORM:
 LD DE,K_MSG_DATFORM
 SCF
 RET
D_SHORT:
 LD DE,K_MSG_DATSHORT
 SCF
 RET
D_BROKEN:
 LD DE,K_MSG_DATBAD
 SCF
 RET

; IX = an entry: CF if its range in its page meets an earlier entry's.
D_OVERLAP:
 PUSH IX
 POP HL
 LD DE,D_TABLE
 OR A
 SBC HL,DE
 RET Z                          ; the first: nothing before it
 PUSH IX
 POP IY
 LD IX,D_TABLE
D_OVERLAP_NEXT:
 PUSH IX                        ; IX = an earlier one, IY = this one
 POP HL
 PUSH IY
 POP DE
 OR A
 SBC HL,DE
 JR Z,D_OVERLAP_NONE
 LD A,(IX+DE_PAGE)
 CP (IY+DE_PAGE)
 JR NZ,D_OVERLAP_ON
 ; [a, a + la) and [b, b + lb) meet when a < b + lb and b < a + la
 LD L,(IY+DE_OFFSET)            ; b + lb
 LD H,(IY+DE_OFFSET+1)
 LD E,(IY+DE_LENGTH)
 LD D,(IY+DE_LENGTH+1)
 ADD HL,DE
 LD E,(IX+DE_OFFSET)            ; a < b + lb ?
 LD D,(IX+DE_OFFSET+1)
 OR A
 SBC HL,DE
 JR Z,D_OVERLAP_ON
 JR C,D_OVERLAP_ON
 LD L,(IX+DE_OFFSET)            ; a + la
 LD H,(IX+DE_OFFSET+1)
 LD E,(IX+DE_LENGTH)
 LD D,(IX+DE_LENGTH+1)
 ADD HL,DE
 LD E,(IY+DE_OFFSET)            ; b < a + la ?
 LD D,(IY+DE_OFFSET+1)
 OR A
 SBC HL,DE
 JR Z,D_OVERLAP_ON
 JR C,D_OVERLAP_ON
 PUSH IY
 POP IX
 SCF
 RET
D_OVERLAP_ON:
 LD DE,D_ENTRY_SIZE
 ADD IX,DE
 JR D_OVERLAP_NEXT
D_OVERLAP_NONE:
 OR A
 RET

; IX = an entry: its contents into its page, D_CHUNK at a time through
; D_BUF; the CRC checked after. CF: DE = message.
D_COPY:
 LD L,(IX+DE_PLACE)
 LD H,(IX+DE_PLACE+1)
 LD A,(IX+DE_PLACE+2)
 LD (D_AT),HL
 LD (D_AT+2),A
 LD L,(IX+DE_OFFSET)
 LD H,(IX+DE_OFFSET+1)
 LD (D_TO),HL
 LD L,(IX+DE_LENGTH)
 LD H,(IX+DE_LENGTH+1)
 LD (D_LEFT),HL
 LD HL,0FFFFH
 LD (D_CRCV),HL
D_COPY_NEXT:
 LD HL,(D_LEFT)
 LD A,H
 OR L
 JR Z,D_COPY_DONE
 LD BC,D_CHUNK
 OR A
 SBC HL,BC
 JR NC,D_COPY_CHUNK
 LD BC,(D_LEFT)
D_COPY_CHUNK:
 PUSH BC
 LD HL,(D_AT)
 LD A,(D_AT+2)
 LD DE,D_BUF
 CALL D_READ
 POP BC
 JP C,D_SHORT
 PUSH BC
 LD HL,D_BUF                    ; its CRC
D_COPY_CRC:
 LD A,(HL)
 CALL D_CRC
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,D_COPY_CRC
 POP BC
 LD A,(IX+DE_PAGE)
 LD HL,(D_TO)
 LD DE,D_BUF
 CALL K_SWRITE
 JP C,D_FORM
 LD HL,(D_TO)
 ADD HL,BC
 LD (D_TO),HL
 LD HL,(D_LEFT)
 OR A
 SBC HL,BC
 LD (D_LEFT),HL
 LD HL,(D_AT)
 ADD HL,BC
 LD (D_AT),HL
 JR NC,D_COPY_NEXT
 LD HL,D_AT+2
 INC (HL)
 JR D_COPY_NEXT
D_COPY_DONE:
 LD L,(IX+DE_CRC)
 LD H,(IX+DE_CRC+1)
 LD DE,(D_CRCV)
 OR A
 SBC HL,DE
 JP NZ,D_BROKEN
 RET

; A:HL = place in the file, DE = RAM, BC = count (<= 512): read. CF: the file
; ends before (or the BDOS fails).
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

; A = a byte into D_CRCV (CRC-16/CCITT, poly 1021H, MSB first).
D_CRC:
 PUSH BC
 PUSH HL
 LD HL,(D_CRCV)
 XOR H
 LD H,A
 LD B,8
D_CRC_BIT:
 ADD HL,HL
 JR NC,D_CRC_NEXT
 LD A,H
 XOR 010H
 LD H,A
 LD A,L
 XOR 021H
 LD L,A
D_CRC_NEXT:
 DJNZ D_CRC_BIT
 LD (D_CRCV),HL
 POP HL
 POP BC
 RET

; A = page, HL = its entry's length (from offset 0): noted in D_COMPGOT if
; it is one of D_COMPNEED's. Keeps A, BC, HL, IX.
D_COMPNOTE:
 PUSH BC
 PUSH DE
 PUSH HL
 LD C,A
 LD HL,D_COMPNEED
 LD DE,D_COMPGOT
 LD B,D_COMPN
D_COMPNOTE_NEXT:
 LD A,(HL)
 CP C
 JR Z,D_COMPNOTE_SET
 INC HL
 INC HL
 INC HL
 INC DE
 INC DE
 DJNZ D_COMPNOTE_NEXT
 JR D_COMPNOTE_END
D_COMPNOTE_SET:
 POP HL
 PUSH HL
 EX DE,HL
 LD (HL),E
 INC HL
 LD (HL),D
D_COMPNOTE_END:
 LD A,C
 POP HL
 POP DE
 POP BC
 RET

; The compiler's pages and their lengths from offset 0 as the build made
; them: its five pages without their trailing zeros (D_CLEAR_PAGE makes the
; rest 0 before the copy), CX1, the SLB's pages (0: none).
D_COMPNEED:
 DB PG_COMP0
 DW K_COMP0_LEN
 DB PG_COMP1
 DW K_COMP1_LEN
 DB PG_COMP2
 DW K_COMP2_LEN
 DB PG_COMP3
 DW K_COMP3_LEN
 DB PG_COMP4
 DW K_COMP4_LEN
 DB PG_COMPX
 DW K_COMPX_LEN
 DB PG_SLB0
 DW K_SLB0_LEN
 DB PG_SLB0+1
 DW K_SLB1_LEN
 DB PG_SLB0+2
 DW K_SLB2_LEN
 DB PG_SLB0+3
 DW K_SLB3_LEN
 DB PG_SLB0+4
 DW K_SLB4_LEN
 DB PG_SLB0+5
 DW K_SLB5_LEN
 DB PG_SLB0+6
 DW K_SLB6_LEN
 DB PG_SLB0+7
 DW K_SLB7_LEN
D_COMPN         EQU ($-D_COMPNEED)/3

; The pages SLANGIDE.DAT may write: the components' (the demo and
; the compiler's two). Never the text or data pages: what a failed load
; leaves there is only a component's, read again from the DAT next time.
D_PAGESOK:   DB PG_DEMO, PG_COMP0, PG_COMP1, PG_COMP2, PG_COMP3, PG_COMP4, PG_COMPX
             DB PG_SLB0, PG_SLB0+1, PG_SLB0+2, PG_SLB0+3, PG_SLB0+4, PG_SLB0+5, PG_SLB0+6, PG_SLB0+7
             DB PG_EDIT0, PG_EDIT1, PG_EX1
             DB PG_LIBB, PG_LIBB+1, PG_LIBB+2, 0FFH    ; the built libraries
D_NAME:      DB 05CH,"SLANGIDE.DAT",0
D_NAME_END:
D_PATH:      DS K_PATH_MAX+20
D_MAGIC:     DB "SLD1"              ; (SLD0 up to 0.1.0: the compiler's stack in its data page)
D_HANDLE:    DB 0
D_N:         DB 0
D_SIZE:      DS 3
D_TLEN:      DW 0
D_WANTCRC:   DW 0
D_CRCV:      DW 0
D_AT:        DS 3
D_TO:        DW 0
D_LEFT:      DW 0
D_DEMOLEN:   DW 0                   ; the demo's bytes this DAT gives (from offset 0)
D_EDITLEN:   DW 0                   ; the editor's (PG_EDIT0, from offset 0)
D_EDIT1:     DB 0                   ; 1: PG_EDIT1 has an entry from offset 0
D_EDIT1LEN:  DW 0                   ;  its length
D_EX1LEN:    DW 0                   ; EX1's (PG_EX1, from offset 0)
D_COMPLEN:   DW 0                   ; the compiler's (PG_COMP0, from offset 0)
D_COMPGOT:   DS 2*D_COMPN+1         ; each D_COMPNEED page's entry length (0: none)
D_KEEPDATA:  DB 0                   ; 1: K_RUNCOMP reads it again (D_CLEAR_PAGE)
D_TABLE:     DS D_ENTRIES_MAX*D_ENTRY_SIZE
