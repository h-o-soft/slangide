; x1 kernel - the storage. Logical
; pages (8K, the Next's numbers) live in the EMM; EM_PT gives each one's EMM
; address. The window (WIN_BASE) holds a copy of one page (K_SMAP). Direct
; reads and writes of the window's page go to the window, so both see one
; content. EM_CUR is the address the EMM's port holds now: it is set again
; only when it differs (and after any BDOS call, which may move it).
;
; The EMM used as it is (E: not formatted). The header (512
; bytes at EMM 0) marks it as the IDE's; page n of the list EM_PAGES is at
; 512 + n * 8192. The E: swap file: SWP.ASM.

EM_ADDR0        EQU EMM_PORT        ; address bits 0-7
EM_ADDR1        EQU EMM_PORT+1      ;  8-15
EM_ADDR2        EQU EMM_PORT+2      ;  16-23
EM_DATA         EQU EMM_PORT+3      ; read / write, then the address + 1
EM_HEAD_SIZE    EQU 00600H          ; 0-5FFH: the IDE's (the magic, then 0): where a
                                    ;  RAM disk's marks would be (0, 0200H, 0400H)
EM_STEP         EQU 512             ; size measured in these steps (as LSX)
EM_MAX_HI       EQU 010H            ; measured up to 1MB (address bits 16-23 below this)

; The pages the storage has, in order (n = 0, 1, ...). build.py checks that
; none is twice and that they fit.
EM_PAGES:
 DB PG_DEMO, PG_DATA, PG_COMP0, PG_COMP1
 DB PG_TEXT, PG_TEXT+1, PG_TEXT+2, PG_TEXT+3, PG_TEXT+4, PG_TEXT+5, PG_TEXT+6, PG_TEXT+7
 DB PG_EDIT0, PG_EDIT1, PG_EX1, PG_LINES, PG_MAP, PG_FILER   ; (EX1)
 DB PG_COMP2, PG_COMP3, PG_COMP4, PG_COMPX           ; the compiler
 DB PG_SLB0, PG_SLB0+1, PG_SLB0+2, PG_SLB0+3, PG_SLB0+4
 DB PG_INC, PG_INC+1, PG_INC+2, PG_INC+3, PG_ASMFIX
 DB PG_OUT0, PG_OUT0+1, PG_OUT0+2, PG_OUT0+3, PG_OUT0+4, PG_OUT0+5, PG_OUT0+6
 DB PG_SAVE0, PG_SAVE0+1                             ; a run
 DB PG_SLB0+5, PG_SLB0+6, PG_SLB0+7                  ; the SLB's last 3: at the
                                                    ;  end, so that each page before keeps its
                                                    ;  place in the EMM (a run's record)
 DB PG_LIBB, PG_LIBB+1, PG_LIBB+2                    ; the built libraries: at the end too
EM_NPAGES       EQU $-EM_PAGES
 DB 0FFH

; ---- the EMM's port -------------------------------------------------------
; A:HL = EMM address (A bits 16-23): the port to it, unless it is there.
; Keeps BC, DE, HL.
EM_SETADDR:
 PUSH BC
 LD B,A
 LD A,(EM_CUR+2)
 CP B
 JR NZ,EM_SETADDR_OUT
 LD A,(EM_CUR+1)
 CP H
 JR NZ,EM_SETADDR_OUT
 LD A,(EM_CUR)
 CP L
 JR Z,EM_SETADDR_END
EM_SETADDR_OUT:
 LD A,B
 LD (EM_CUR),HL
 LD (EM_CUR+2),A
 LD BC,EM_ADDR0
 OUT (C),L
 INC C
 OUT (C),H
 INC C
 OUT (C),A
EM_SETADDR_END:
 LD A,(EM_CUR+2)
 POP BC
 RET

; The port's address is not known (after BDOS, which may use the EMM).
EM_FORGET:
 LD A,0FFH
 LD (EM_CUR),A
 LD (EM_CUR+1),A
 LD (EM_CUR+2),A
 RET

; EM_CUR += BC (the port moved on by BC bytes).
EM_ADVANCE:
 PUSH HL
 LD HL,(EM_CUR)
 ADD HL,BC
 LD (EM_CUR),HL
 JR NC,EM_ADVANCE_END
 LD HL,EM_CUR+2
 INC (HL)
EM_ADVANCE_END:
 POP HL
 RET

; A:HL = EMM address, DE = RAM, BC = count (1-8192): EMM -> RAM.
EM_READ:
 CALL EM_SETADDR
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,079H                      ; (DMA: B->A loaded first, then A->B)
 CALL EM_DMA
 JR NC,EM_READ_END
 EX DE,HL                       ; HL = RAM
 CALL EM_COUNT                  ; D = blocks, E = the first's bytes (0: 256)
EM_READ_NEXT:
 IN A,(C)
 LD (HL),A
 INC HL
 DEC E
 JR NZ,EM_READ_NEXT
 DEC D
 JR NZ,EM_READ_NEXT
EM_READ_END:
 POP HL
 POP DE
 POP BC
 JR EM_ADVANCE

; A:HL = EMM address, DE = RAM, BC = count (1-8192): RAM -> EMM.
EM_WRITE:
 CALL EM_SETADDR
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,07DH                      ; (DMA: A->B loaded first, then B->A)
 CALL EM_DMA
 JR NC,EM_READ_END
 EX DE,HL
 CALL EM_COUNT
EM_WRITE_NEXT:
 LD A,(HL)
 OUT (C),A
 INC HL
 DEC E
 JR NZ,EM_WRITE_NEXT
 DEC D
 JR NZ,EM_WRITE_NEXT
 POP HL
 POP DE
 POP BC
 JR EM_ADVANCE

; BC = count (1-8192) -> D = the inner loops (256 bytes each, the first E
; bytes: 0 is 256), BC = EM_DATA: an 8-bit inner count.
EM_COUNT:
 LD D,B
 LD E,C
 LD BC,EM_DATA
 LD A,E
 OR A
 RET Z
 INC D
 RET

; ---- the turbo's DMA ------------------------------------------
; The EMM's port set (EM_SETADDR), DE = RAM, BC = count, A = the first WR0
; (79H: B->A, to read; 7DH: A->B, to write). With the DMA on (EM_DMAON: the
; start found it works, KSTART.ASM) and 256 bytes or more: the copy by the
; DMA, continuous (the CPU waits until it is done), the EMM's data port
; fixed, the RAM's address going up. LOAD is given in both directions, the
; one wanted last (a Z80 DMA may load the source's address only: CSCP),
; as LSX does to write. The block's length is N - 1 for
; N bytes (D2). Each byte is OUT to 1F87H with BC kept there (OTIR would
; move the port with B). CF (BC, DE as they were): not by DMA.
EM_DMA:
 LD (EM_DMACMD+1),A
 AND 4
 XOR 5
 LD (EM_DMACMD+14),A            ; the direction wanted (05H read, 01H write)
 LD A,(EM_DMAON)
 OR A
 SCF
 RET Z
 LD A,B
 CP 1
 RET C                          ; (under 256)
 LD (EM_DMACMD+11),DE           ; port B: the RAM
 DEC BC
 LD (EM_DMACMD+4),BC            ; the length - 1
 LD HL,EM_DMACMD
 LD BC,DMA_PORT
 LD E,EM_DMACMD_LEN
EM_DMA_NEXT:
 LD A,(HL)
 OUT (C),A
 INC HL
 DEC E
 JR NZ,EM_DMA_NEXT
 OR A
 RET
EM_DMAON:    DB 0                   ; 1: EM_READ, EM_WRITE use the DMA (256 or more; the start-up probe uses 512)
EM_DMACMD:   DB 0C3H                ; RESET
             DB 0, 003H, 00DH, 0, 0 ; WR0: the first direction, port A 0D03H, length
             DB 02CH                ; WR1: port A I/O, fixed
             DB 010H                ; WR2: port B memory, going up
             DB 080H                ; WR3
             DB 092H                ; WR5 (as LSX)
             DB 0ADH, 0, 0          ; WR4: continuous, port B's address
             DB 0CFH                ; LOAD
             DB 0                   ; WR0: the direction wanted
             DB 0CFH                ; LOAD
             DB 0B3H                ; FORCE READY
             DB 087H                ; ENABLE
EM_DMACMD_LEN EQU $-EM_DMACMD

; A:HL = EMM address, E = value, BC = count: fill.
EM_FILL:
 CALL EM_SETADDR
 PUSH BC
 PUSH DE
 PUSH HL
 LD H,B
 LD L,C
 LD BC,EM_DATA
EM_FILL_NEXT:
 OUT (C),E
 DEC HL
 LD A,H
 OR L
 JR NZ,EM_FILL_NEXT
 POP HL
 POP DE
 POP BC
 JP EM_ADVANCE

; A:HL = EMM address -> A = byte there.
EM_PEEK:
 CALL EM_SETADDR
 PUSH BC
 LD BC,EM_DATA
 IN A,(C)
 LD BC,1
 CALL EM_ADVANCE
 POP BC
 RET

; A:HL = EMM address, E = byte.
EM_POKE:
 CALL EM_SETADDR
 PUSH BC
 LD BC,EM_DATA
 OUT (C),E
 LD BC,1
 CALL EM_ADVANCE
 POP BC
 RET

; ---- size (as LSX-Dodgers measures it) -----------------------------------
; -> EM_SIZE (bytes, 24 bits; 0 = no EMM). The contents stay as they were:
; at every 512-byte step one byte is kept, a value written, a different
; value written at 0, the first read back, both put back.
EM_MEASURE:
 XOR A
 LD (EM_SIZE),A
 LD (EM_SIZE+1),A
 LD (EM_SIZE+2),A
 LD HL,0
 XOR A
 CALL EM_PEEK
 LD (EM_KEEP0),A
 LD E,05AH                      ; is there an EMM at all?
 XOR A
 LD HL,0
 CALL EM_POKE
 XOR A
 LD HL,0
 CALL EM_PEEK
 LD B,A
 LD A,(EM_KEEP0)
 LD E,A
 XOR A
 LD HL,0
 CALL EM_POKE
 LD A,B
 CP 05AH
 RET NZ
 LD HL,EM_STEP                  ; C:HL = the step tried
 LD C,0
EM_MEASURE_NEXT:
 LD A,C
 CALL EM_PEEK
 LD (EM_KEEPN),A
 LD E,05AH
 LD A,C
 CALL EM_POKE
 PUSH HL
 LD E,0A5H
 XOR A
 LD HL,0
 CALL EM_POKE
 POP HL
 LD A,C
 CALL EM_PEEK
 LD B,A                         ; what the step holds now
 LD A,(EM_KEEPN)
 LD E,A
 LD A,C
 CALL EM_POKE
 PUSH HL
 LD A,(EM_KEEP0)
 LD E,A
 XOR A
 LD HL,0
 CALL EM_POKE
 POP HL
 LD A,B
 CP 05AH
 JR NZ,EM_MEASURE_END           ; not there (or the same cell as 0)
 PUSH BC
 LD DE,EM_STEP
 ADD HL,DE
 JR NC,EM_MEASURE_NOCARRY
 INC C
EM_MEASURE_NOCARRY:
 LD A,C
 POP BC
 LD C,A
 CP EM_MAX_HI
 JR C,EM_MEASURE_NEXT
EM_MEASURE_END:
 LD (EM_SIZE),HL
 LD A,C
 LD (EM_SIZE+2),A
 RET

; ---- the page table --------------------------------------------------------
; E = logical page -> A:HL = its EMM address; CF: not in the storage.
; Keeps BC, DE.
EM_PAGEADDR:
 LD A,E
 CP PG_MAX
 CCF
 RET C
 PUSH DE
 LD D,0
 LD H,D
 LD L,E
 ADD HL,HL
 ADD HL,DE                      ; 3 * page
 LD DE,EM_PT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD A,(HL)
 EX DE,HL
 POP DE
 CP 0FFH
 SCF
 RET Z
 OR A
 RET

; The table for the EMM used as it is: 7 pages in each 64K, from 600H of it
; (0-5FFH of every 64K is never the IDE's data: that is where a RAM disk's
; marks are). Page n of EM_PAGES: 64K n / 7, 600H + (n mod 7) * 8K.
; EM_RAWEND = where the last page ends.
EM_PER64K       EQU 7
EM_PT_RAW:
 LD HL,EM_PT                    ; all "no page"
 LD B,PG_MAX*3
EM_PT_RAW_CLEAR:
 LD (HL),0FFH
 INC HL
 DJNZ EM_PT_RAW_CLEAR
 LD HL,EM_PAGES
 LD BC,EM_HEAD_SIZE             ; A:BC = the next page's address
 XOR A
 LD (EM_INBANK),A
EM_PT_RAW_NEXT:
 LD E,(HL)
 INC E
 RET Z                          ; 0FFH: the end of the list
 DEC E
 PUSH HL
 PUSH AF
 LD D,0
 LD H,D
 LD L,E
 ADD HL,HL
 ADD HL,DE
 LD DE,EM_PT
 ADD HL,DE
 LD (HL),C
 INC HL
 LD (HL),B
 INC HL
 POP AF
 LD (HL),A
 LD HL,02000H                   ; its end
 ADD HL,BC
 LD (EM_RAWEND),HL
 LD B,H
 LD C,L
 PUSH AF
 ADC A,0
 LD (EM_RAWEND+2),A
 POP AF
 LD HL,EM_INBANK
 INC (HL)
 LD E,A
 LD A,(HL)
 CP EM_PER64K
 LD A,E
 JR C,EM_PT_RAW_ON
 LD (HL),0                      ; the next 64K
 INC A
 LD BC,EM_HEAD_SIZE
EM_PT_RAW_ON:
 POP HL
 INC HL
 JR EM_PT_RAW_NEXT

; ---- the kernel's entries --------------------------------------------------
; HL = offset, BC = count: within a page? (CF and A = 0FDH: no, as the
; Next's K_FREAD.) Keeps all, A too when it is.
EM_RANGE:
 PUSH AF
 PUSH HL
 LD A,B
 OR C
 JR Z,EM_RANGE_BAD
 ADD HL,BC
 JR C,EM_RANGE_BAD
 PUSH DE
 LD DE,02001H
 OR A
 SBC HL,DE
 POP DE
 JR NC,EM_RANGE_BAD
 POP HL
 POP AF
 OR A
 RET
EM_RANGE_BAD:
 POP HL
 POP AF
 LD A,0FDH
 SCF
 RET

; A = page, HL = offset -> A:HL = the EMM address, and the window's address
; in IX when the page is the window's (else IX = 0). CF: no such page.
; Keeps BC, DE.
EM_WHERE:
 PUSH DE
 LD E,A
 LD IX,0
 LD A,(WIN_PAGE)
 CP E
 JR NZ,EM_WHERE_EMM
 PUSH HL                        ; the window: WIN_BASE + offset
 PUSH DE
 LD DE,WIN_BASE
 ADD HL,DE
 PUSH HL
 POP IX
 POP DE
 POP HL
EM_WHERE_EMM:
 PUSH HL
 CALL EM_PAGEADDR
 POP DE
 JR C,EM_WHERE_END
 ADD HL,DE                      ; + offset (no carry past bit 15: pages are 8K-aligned
 ADC A,0                        ;  after a 512-byte header, the sum stays in range)
 OR A
EM_WHERE_END:
 POP DE
 RET

; A = page, HL = offset, DE = RAM, BC = count: storage -> RAM.
; CF: no such page (A = 0FFH) or not within it (A = 0FDH). Keeps BC, DE, HL.
K_SREAD:
 CALL EM_RANGE
 RET C
 PUSH IX
 PUSH HL
 CALL EM_WHERE
 JR C,K_SNOPAGE
 PUSH AF
 LD A,IXH
 OR IXL
 JR Z,K_SREAD_EMM
 POP AF
 PUSH BC                        ; the window's page: from the window
 PUSH DE
 PUSH IX
 POP HL
 LDIR
 POP DE
 POP BC
 JR K_SDONE
K_SREAD_EMM:
 POP AF
 CALL EM_READ
 JR K_SDONE

; The same, RAM -> storage (the window's page: into the window, marked).
K_SWRITE:
 CALL EM_RANGE
 RET C
 PUSH IX
 PUSH HL
 CALL EM_WHERE
 JR C,K_SNOPAGE
 PUSH AF
 LD A,IXH
 OR IXL
 JR Z,K_SWRITE_EMM
 POP AF
 PUSH BC
 PUSH DE
 EX DE,HL                       ; HL = RAM
 PUSH IX
 POP DE                         ; DE = the window
 LDIR
 POP DE
 POP BC
 LD A,1
 LD (WIN_DIRTY),A
 JR K_SDONE
K_SWRITE_EMM:
 POP AF
 CALL EM_WRITE
K_SDONE:
 POP HL
 POP IX
 OR A
 RET
K_SNOPAGE:
 POP HL
 POP IX
 LD A,0FFH
 SCF
 RET

; A = page, HL = offset -> A = byte. CF: no page / out of it.
K_SPEEK:
 PUSH BC
 PUSH DE
 LD BC,1
 LD DE,EM_ONE
 CALL K_SREAD
 JR C,K_SPEEK_END               ; CF: A = the error
 LD A,(EM_ONE)
K_SPEEK_END:
 POP DE
 POP BC
 RET

; A = page, HL = offset, E = byte.
K_SPOKE:
 PUSH BC
 PUSH DE
 PUSH AF
 LD A,E
 LD (EM_ONE),A
 POP AF
 LD BC,1
 LD DE,EM_ONE
 CALL K_SWRITE
 POP DE
 POP BC
 RET

; A = page, HL = offset -> DE = word.
K_SPEEKW:
 PUSH BC
 LD BC,2
 LD DE,EM_ONE
 CALL K_SREAD
 LD DE,(EM_ONE)
 POP BC
 RET

; A = page, HL = offset, DE = word.
K_SPOKEW:
 PUSH BC
 PUSH DE
 LD (EM_ONE),DE
 LD BC,2
 LD DE,EM_ONE
 CALL K_SWRITE
 POP DE
 POP BC
 RET

; A = page, E = 0 to read / 1 to write: the window (WIN_BASE) holds the
; page. The same page again: nothing copied, but "write" marks it (a page
; opened to read and then to write keeps its changes). Another page: the
; one there goes back first if written. CF: no such page.
K_SMAP:
 PUSH BC
 PUSH DE
 PUSH HL
 LD D,A
 PUSH DE                        ; a page of the storage? (before the window's
 LD E,D                         ;  "none" (0FFH) could look like it)
 CALL EM_PAGEADDR
 POP DE
 JR C,K_SMAP_END
 LD A,(WIN_PAGE)
 CP D
 JR Z,K_SMAP_MARK
 PUSH DE
 CALL K_SFLUSH
 POP DE
 PUSH DE
 LD E,D
 CALL EM_PAGEADDR
 POP DE
 JR C,K_SMAP_END
 PUSH DE
 LD DE,WIN_BASE
 LD BC,02000H
 CALL EM_READ
 POP DE
 LD A,D
 LD (WIN_PAGE),A
 XOR A
 LD (WIN_DIRTY),A
K_SMAP_MARK:
 LD A,E
 OR A
 JR Z,K_SMAP_OK
 LD A,1
 LD (WIN_DIRTY),A
K_SMAP_OK:
 OR A
K_SMAP_END:
 POP HL
 POP DE
 POP BC
 RET

; IX = arguments: +0 the source's page, +1-2 its offset, +3 the
; destination's page, +4-5 its offset, +6-7 the count; A bit 0 = 1: from the
; back (the last 256 bytes first: a copy to a later place in the same page,
; as LDDR), 0: from the front (as LDIR). Through K_XFER, 256 bytes at a
; time; a page in the window is read and written there (K_SREAD, K_SWRITE).
; CF: a range not within its page (A = 0FDH) or no such page (A = 0FFH);
; nothing is copied then. Keeps BC, DE, HL, IX.
K_SCOPY:
 PUSH BC
 PUSH DE
 PUSH HL
 LD (SC_BACK),A
 LD C,(IX+6)
 LD B,(IX+7)
 LD A,(IX+0)                    ; both ranges first
 LD L,(IX+1)
 LD H,(IX+2)
 CALL SC_CHECK
 JR C,K_SCOPY_END
 LD A,(IX+3)
 LD L,(IX+4)
 LD H,(IX+5)
 CALL SC_CHECK
 JR C,K_SCOPY_END
K_SCOPY_NEXT:
 LD A,B
 OR C
 JR Z,K_SCOPY_END               ; (NC)
 PUSH BC                        ; BC = left; this time: up to K_XFER_SIZE
 LD HL,K_XFER_SIZE
 OR A
 SBC HL,BC
 JR NC,K_SCOPY_CHUNK
 LD BC,K_XFER_SIZE
K_SCOPY_CHUNK:
 POP HL                         ; HL = left
 OR A
 SBC HL,BC
 PUSH HL                        ; left after this one
 LD A,(SC_BACK)                 ; where in the ranges: from the back, at
 RRCA                           ;  "left after"; from the front, at the
 JR C,K_SCOPY_AT                ;  count so far
 LD L,(IX+6)
 LD H,(IX+7)
 POP DE
 PUSH DE
 OR A
 SBC HL,DE
 OR A
 SBC HL,BC
K_SCOPY_AT:                     ; HL = place in both ranges
 PUSH HL
 LD E,(IX+1)
 LD D,(IX+2)
 ADD HL,DE
 LD A,(IX+0)
 LD DE,K_XFER
 CALL K_SREAD
 POP HL
 JR C,K_SCOPY_POP
 LD E,(IX+4)
 LD D,(IX+5)
 ADD HL,DE
 LD A,(IX+3)
 LD DE,K_XFER
 CALL K_SWRITE
K_SCOPY_POP:
 POP BC                         ; left
 JR NC,K_SCOPY_NEXT
K_SCOPY_END:
 POP HL
 POP DE
 POP BC
 RET
; A = page, HL = offset, BC = count: within a page of the storage? CF, A.
SC_CHECK:
 CALL EM_RANGE
 RET C
 PUSH DE
 LD E,A
 CALL EM_PAGEADDR
 POP DE
 LD A,0FFH
 RET
SC_BACK:     DB 0

; The window back to its page if it was written. Keeps BC, DE, HL.
K_SFLUSH:
 LD A,(WIN_DIRTY)
 OR A
 RET Z
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,(WIN_PAGE)
 LD E,A
 CALL EM_PAGEADDR
 JR C,K_SFLUSH_END
 LD DE,WIN_BASE
 LD BC,02000H
 CALL EM_WRITE
 XOR A
 LD (WIN_DIRTY),A
K_SFLUSH_END:
 POP HL
 POP DE
 POP BC
 OR A
 RET

; E = page, A = value: the whole page (as the Next's K_PAGEFILL).
K_PAGEFILL:
 PUSH BC
 PUSH DE
 PUSH HL
 LD D,A
 PUSH DE
 CALL EM_PAGEADDR               ; a page of the storage? (E)
 POP DE
 JR C,K_PAGEFILL_NO
 LD A,(WIN_PAGE)
 CP E
 JR NZ,K_PAGEFILL_EMM
 LD HL,WIN_BASE                 ; the window's page: the window
 LD (HL),D
 PUSH DE
 LD DE,WIN_BASE+1
 LD BC,01FFFH
 LDIR
 POP DE
 LD A,1
 LD (WIN_DIRTY),A
 JR K_PAGEFILL_END
K_PAGEFILL_EMM:
 PUSH DE
 CALL EM_PAGEADDR
 POP DE
 JR C,K_PAGEFILL_END
 LD E,D
 LD BC,02000H
 CALL EM_FILL
K_PAGEFILL_END:
 POP HL
 POP DE
 POP BC
 OR A
 RET
K_PAGEFILL_NO:
 POP HL
 POP DE
 POP BC
 LD A,0FFH
 SCF
 RET

; Start: no window, the port's address unknown.
EM_INIT:
 LD A,0FFH
 LD (WIN_PAGE),A
 XOR A
 LD (WIN_DIRTY),A
 JP EM_FORGET

; A = a 64K: does it start within the EMM (A * 64K < EM_SIZE)? CF: yes, A
; kept. (The last 64K may be partly there.)
EM_BANKIN:
 PUSH HL
 LD L,A
 LD A,(EM_SIZE+2)
 LD H,A
 LD A,L
 CP H                           ; CF: below the size's 64K
 JR Z,EM_BANKIN_LAST
 POP HL
 RET
EM_BANKIN_LAST:                 ; the size's own 64K: in when the size goes past
 PUSH DE                        ;  its start
 LD DE,(EM_SIZE)
 LD A,D
 OR E                           ; (NC)
 POP DE
 LD A,L
 POP HL
 RET Z
 SCF
 RET

; The end: a RAM disk erased for the IDE loses its first sectors too (where
; it was found: 0-5FFH of its 64K; the IDE's magic at EMM 0 stays), so LSX
; does not see half a disk; LSX's buffers go (5FH).
EM_DONE:
 LD A,(K_STAGE)                 ; (the disk itself was made 0 when the person
 BIT KS_ERASED,A                ;  said yes: EM_SETUP_HEAD)
 RET Z
 LD BC,0FF5FH                   ; C = 5FH, B = 0FFH: every drive
 LD D,0FFH                      ; and the buffers dropped
 JP K_BDOSCALL

EM_MAGIC:    DB "SLSWHEAD"
EM_DISKAT:   DB 0                   ; where a RAM disk was found (64K, bits 16-23)
EM_BANK:     DB 0
EM_INBANK:   DB 0                   ; pages put in this 64K so far
EM_RAWEND:   DS 3                   ; the end of the last page (the EMM used as it is)
EM_EBOOT        EQU 00200H          ; where LSX's E: starts (its boot sector; CSCP)
