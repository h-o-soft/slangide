; msx kernel - the storage: 8K pages (PG_*) in the mapper's 16K segments,
; borrowed from MSX-DOS 2's mapper support (ALL_SEG, user segments) when a
; page is first used and given back at the end. Page p is half p AND 1 of the
; segment of pair p / 2; the kernel reaches it by putting that segment in
; page 2 (PUT_P2: DOS's record of page 2 kept right). Pages 0, 1 and 3 are
; never switched. The window (K_SMAP) is page 2 itself: an even page's
; segment put there, so the page is at WIN_BASE (8000H); after a copy that
; put another segment there, the window's is put back (S_WINBACK).

S_PAIRS         EQU (PG_MAX+1)/2

; The mapper support's routines (offsets in its jump table); their JPs are
; made at the start (S_INIT).
M_ALLSEG:  JP 0                 ; A = 0 (user), B = 0 (primary) -> A = segment, CF: none
M_FRESEG:  JP 0                 ; A = segment, B = 0
M_PUTP2:   JP 0                 ; A = segment into page 2
M_GETP2:   JP 0                 ; -> A = page 2's segment

; The mapper support, page 2's segment kept; K_FAIL when there is none.
S_INIT:
 LD A,(HOKVLD)                  ; the extended BIOS
 RRCA
 JR NC,S_INIT_NONE
 LD HL,0
 XOR A
 LD DE,0402H                    ; D = 4 (the mapper), E = 2: its support's table
 PUSH IX
 PUSH IY
 CALL EXTBIO
 POP IY
 POP IX
 LD A,H
 OR L
 JR Z,S_INIT_NONE
 LD DE,00H                      ; ALL_SEG
 LD BC,M_ALLSEG+1
 CALL S_INIT_JP
 LD DE,03H                      ; FRE_SEG
 LD BC,M_FRESEG+1
 CALL S_INIT_JP
 LD DE,24H                      ; PUT_P2
 LD BC,M_PUTP2+1
 CALL S_INIT_JP
 LD DE,27H                      ; GET_P2
 LD BC,M_GETP2+1
 CALL S_INIT_JP
 CALL M_GETP2
 LD (S_P2),A
 LD A,1
 LD (S_READY),A
 RET
S_INIT_NONE:
 LD HL,S_MSG_NOMAPPER
 JP K_FAIL
; HL = the table, DE = an offset, BC = where its address goes. Keeps HL.
S_INIT_JP:
 PUSH HL
 ADD HL,DE
 LD A,L
 LD (BC),A
 INC BC
 LD A,H
 LD (BC),A
 POP HL
 RET

; The end: every segment given back, page 2 as DOS gave it (at most once).
S_DONE:
 LD A,(S_READY)
 OR A
 RET Z
 XOR A
 LD (S_READY),A
 LD (S_WINPAGE),A               ; (no window: nothing put back below)
 DEC A
 LD (S_WINPAGE),A
 LD A,(S_P2)
 CALL M_PUTP2
 LD HL,S_HAVE
 LD DE,S_SEG
 LD B,S_PAIRS
S_DONE_PAIR:
 LD A,(HL)
 OR A
 JR Z,S_DONE_NEXT
 LD (HL),0
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,(DE)
 LD B,0
 CALL M_FRESEG
 POP HL
 POP DE
 POP BC
S_DONE_NEXT:
 INC HL
 INC DE
 DJNZ S_DONE_PAIR
 RET

; A = page -> its segment in page 2, HL = where the page is (8000H or
; A000H), A as it came, NC; CF when it is not a page (PG_MAX on). A pair
; first used is borrowed; none left: K_FAIL. Keeps BC, DE.
S_MAP:
 CP PG_MAX
 CCF
 RET C
 PUSH BC
 PUSH DE
 LD C,A
 SRL A
 LD E,A
 LD D,0
 LD HL,S_HAVE
 ADD HL,DE
 LD A,(HL)
 OR A
 JR NZ,S_MAP_HAVE
 PUSH BC
 PUSH DE
 PUSH HL
 XOR A                          ; a user segment of the primary mapper
 LD B,A
 CALL M_ALLSEG
 POP HL
 POP DE
 POP BC
 JR C,S_MAP_NONE
 LD (HL),1
 LD HL,S_SEG
 ADD HL,DE
 LD (HL),A
 CALL M_PUTP2                   ; (not made 0: as the X1's EMM, a page holds what
 JR S_MAP_AT                    ;  was there until written; SLANG.DAT's pages are
                                ;  made whole by D_LOAD)
S_MAP_HAVE:
 LD HL,S_SEG
 ADD HL,DE
 LD A,(HL)
 CALL M_PUTP2
S_MAP_AT:
 LD HL,08000H
 BIT 0,C
 JR Z,S_MAP_LOW
 LD H,0A0H
S_MAP_LOW:
 LD A,C
 POP DE
 POP BC
 OR A
 RET
S_MAP_NONE:
 LD HL,S_MSG_FULL
 JP K_FAIL

; The window's segment in page 2 again (after a copy). Keeps every register.
S_WINBACK:
 PUSH AF
 LD A,(S_WINPAGE)
 CP 0FFH
 JR Z,S_WINBACK_NONE
 PUSH HL
 CALL S_MAP
 POP HL
S_WINBACK_NONE:
 POP AF
 RET

; DE = RAM, BC = count: the RAM is not in page 2 (the kernel's own
; mistake: K_FAIL). Keeps every register.
S_NOTP2:
 PUSH AF
 PUSH HL
 LD A,D
 CP 0C0H
 JR NC,S_NOTP2_END              ; starts at C000H or above
 LD H,D
 LD L,E
 DEC HL
 ADD HL,BC                      ; the last byte
 LD A,H
 CP 080H
 JR C,S_NOTP2_END               ; ends below 8000H
 LD HL,S_MSG_INTERNAL
 JP K_FAIL
S_NOTP2_END:
 POP HL
 POP AF
 RET

; K_SREAD: A = page, HL = offset, DE = RAM, BC = count: storage -> RAM (on
; through the next pages). K_SWRITE: RAM -> storage. CF, A = 0FFH: not a
; page; 0FDH: the offset outside a page. Keeps BC, DE, HL, IX, IY (as the
; X1's: CX1's and CMX's X_MAPWRITE count on BC).
K_SREAD:
 PUSH HL
 PUSH DE
 PUSH BC
 PUSH AF
 XOR A
 JR S_COPY
K_SWRITE:
 PUSH HL
 PUSH DE
 PUSH BC
 PUSH AF
 LD A,1
S_COPY:
 LD (S_DIR),A
 POP AF
 CALL S_NOTP2
 LD (S_PAGE),A
 LD A,H
 CP 020H
 LD A,0FDH
 JR NC,S_COPY_FAIL
S_COPY_NEXT:
 LD A,B
 OR C
 JR Z,S_COPY_END
 PUSH BC                        ; this page's part: the count, or up to its end
 PUSH HL
 LD A,020H
 SUB H
 LD H,A
 LD A,0
 SUB L
 LD L,A
 JR NC,S_COPY_NOBORROW
 DEC H
S_COPY_NOBORROW:                ; HL = 2000H - offset
 OR A
 SBC HL,BC
 JR NC,S_COPY_ALL
 ADD HL,BC
 LD B,H
 LD C,L
S_COPY_ALL:
 POP HL
 PUSH BC                        ; the part
 PUSH HL
 LD A,(S_PAGE)
 CALL S_MAP
 JR C,S_COPY_NOPAGE
 POP BC                         ; the offset
 ADD HL,BC
 POP BC
 LD A,(S_DIR)
 OR A
 JR NZ,S_COPY_WRITE
 PUSH BC
 LDIR                           ; HL (page) -> DE (RAM)
 POP BC
 JR S_COPY_DONE
S_COPY_WRITE:
 EX DE,HL
 PUSH BC
 LDIR                           ; HL (RAM) -> DE (page)
 POP BC
 EX DE,HL
S_COPY_DONE:
 POP HL                         ; the count
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 LD HL,S_PAGE
 INC (HL)
 LD HL,0
 JR S_COPY_NEXT
S_COPY_END:
 CALL S_WINBACK
 POP BC
 POP DE
 POP HL
 OR A
 RET
S_COPY_NOPAGE:
 POP HL
 POP BC
 POP BC
 CALL S_WINBACK
 LD A,0FFH
S_COPY_FAIL:
 POP BC
 POP DE
 POP HL
 SCF
 RET

; K_SPEEK: A = page, HL = offset -> A. K_SPOKE: E = the byte.
; K_SPEEKW: -> DE = word. K_SPOKEW: DE = word. CF: not a page. Keep BC, HL.
K_SPEEK:
 PUSH HL
 CALL S_POINT
 JR C,S_POINT_END
 LD A,(HL)
 JR S_POINT_OK
K_SPOKE:
 PUSH HL
 CALL S_POINT
 JR C,S_POINT_END
 LD (HL),E
 JR S_POINT_OK
K_SPEEKW:
 PUSH HL
 CALL S_POINT
 JR C,S_POINT_END
 LD E,(HL)
 INC HL
 LD D,(HL)
 JR S_POINT_OK
K_SPOKEW:
 PUSH HL
 CALL S_POINT
 JR C,S_POINT_END
 LD (HL),E
 INC HL
 LD (HL),D
S_POINT_OK:
 CALL S_WINBACK
 OR A
S_POINT_END:
 POP HL
 RET
; A = page, HL = offset -> HL = its byte in page 2, NC; CF: not a page, or
; the offset past the page. Keeps A, BC, DE.
S_POINT:
 PUSH AF
 LD A,H
 CP 020H
 JR NC,S_POINT_BAD
 POP AF
 PUSH BC
 LD B,H
 LD C,L
 CALL S_MAP
 JR C,S_POINT_NOPAGE
 ADD HL,BC
 POP BC
 RET
S_POINT_NOPAGE:
 POP BC
 RET
S_POINT_BAD:
 POP AF
 SCF
 RET

; E = page, A = value: all of the page. CF: not a page. Keeps BC, DE, HL,
; IX, IY (as the X1's).
K_PAGEFILL:
 PUSH BC
 PUSH DE
 PUSH HL
 LD C,A
 LD A,E
 CALL S_MAP
 JR C,K_PAGEFILL_END
 LD (HL),C
 LD D,H
 LD E,L
 INC DE
 LD BC,01FFFH
 LDIR
 CALL S_WINBACK
 OR A
K_PAGEFILL_END:
 POP HL
 POP DE
 POP BC
 RET

; A = page, E = 0 read / 1 write: the page in the window (WIN_BASE). CF:
; not a page the window can show (odd, or not a page). Keeps BC, DE, HL.
K_SMAP:
 BIT 0,A
 SCF
 RET NZ
 PUSH HL
 CALL S_MAP
 POP HL
 RET C
 LD (S_WINPAGE),A
 RET

; The window back to its page: it is the page itself here.
K_SFLUSH:
 OR A
 RET

S_READY:   DB 0                 ; 1: S_INIT done, S_DONE not yet
S_P2:      DB 0                 ; page 2's segment as DOS gave it
S_WINPAGE: DB 0FFH              ; the window's page (0FFH: none)
S_DIR:     DB 0
S_PAGE:    DB 0
S_HAVE:    DS S_PAIRS           ; 1: pair borrowed
S_SEG:     DS S_PAIRS           ;  its segment

S_MSG_NOMAPPER: DB "SLANG: no mapper support (MSX-DOS 2's).",13,0
S_MSG_FULL:     DB "SLANG: not enough memory (the mapper).",13,0
S_MSG_INTERNAL: DB "SLANG: internal error (page 2).",13,0
