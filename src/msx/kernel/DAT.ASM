; msx kernel - SLANG.DAT into the storage, and the source into PG_TEXT.
;
; SLANG.DAT is in the folder of the running SLANG.COM (the PROGRAM item
; COMMAND2 gives a program; checked on the real DOS: M6), else in the
; current folder. Its form is the X1's SLANGIDE.DAT (tools/build.py
; make_dat): a 32-byte header ("SLD1", the version in 8 bytes, the count of
; entries at +12, the table's CRC-16 at +13), 16-byte entries (page, offset
; in it, length, place in the file in 3 bytes, CRC-16 of the contents), then
; the contents. Each is read straight into its page and its CRC checked
; there. The table is read into CDATA_BASE (the compiler's, not running yet).

D_COUNT         EQU 12
D_TCRC          EQU 13
D_HEAD_SIZE     EQU 32
D_ENTRIES_MAX   EQU 32
D_TAB           EQU CDATA_BASE

D_LOAD:
 CALL D_CRCMAKE
 LD HL,D_ITEM                   ; PROGRAM: where SLANG.COM is
 LD DE,D_NAME
 LD B,D_NAME_ROOM
 LD C,6BH                       ; _GENV
 CALL K_DOS
 LD DE,D_NAME
 OR A
 JR NZ,D_LOAD_HERE              ; (none: the current folder)
 LD HL,D_NAME
D_LOAD_SCAN:                    ; DE = after the last "\" or ":"
 LD A,(HL)
 OR A
 JR Z,D_LOAD_HERE
 INC HL
 CP 05CH
 JR Z,D_LOAD_SEP
 CP ':'
 JR NZ,D_LOAD_SCAN
D_LOAD_SEP:
 LD D,H
 LD E,L
 JR D_LOAD_SCAN
D_LOAD_HERE:
 LD HL,D_FILE
 LD BC,D_FILE_LEN
 LDIR
 LD DE,D_NAME
 LD A,FA_READ
 CALL F_OPENRAW
 LD HL,D_MSG_NODAT
 JP C,K_FAIL
 LD (D_HANDLE),A
 LD DE,K_XFER                   ; the header
 LD HL,D_HEAD_SIZE
 CALL D_READ
 LD HL,K_XFER
 LD DE,D_MAGIC
 LD B,4
 CALL K_SAME
 JP NZ,D_DAMAGED
 LD DE,K_VERSION                ; the version, as this COM's
 LD B,8
 CALL K_SAME
 JP NZ,D_DAMAGED
 LD A,(K_XFER+D_COUNT)
 LD (D_N),A
 OR A
 JP Z,D_DAMAGED
 CP D_ENTRIES_MAX+1
 JP NC,D_DAMAGED
 LD HL,(K_XFER+D_TCRC)
 LD (D_WANT),HL
 LD L,A                         ; the table: 16 * n bytes after the header
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 PUSH HL
 LD DE,D_TAB
 CALL D_READ
 POP BC
 LD HL,D_TAB
 CALL D_CRC
 LD HL,(D_WANT)
 OR A
 SBC HL,DE
 JP NZ,D_DAMAGED
 LD IX,D_TAB
D_LOAD_ENTRY:
 LD A,(IX+0)                    ; the page
 CP PG_MAX
 JP NC,D_DAMAGED
 LD L,(IX+1)                    ; within it: a length not 0, offset + length
 LD H,(IX+2)                    ;  up to 2000H (no wrap)
 LD E,(IX+3)
 LD D,(IX+4)
 LD A,D
 OR E
 JP Z,D_DAMAGED
 ADD HL,DE
 JP C,D_DAMAGED
 LD DE,02001H
 OR A
 SBC HL,DE
 JP NC,D_DAMAGED
 LD A,(D_HANDLE)                ; to its place in the file
 LD B,A
 LD L,(IX+5)
 LD H,(IX+6)
 LD E,(IX+7)
 LD D,0
 XOR A                          ; (from the start)
 LD C,4AH                       ; _SEEK
 CALL K_DOS
 OR A
 JP NZ,D_DAMAGED
 LD A,(D_HANDLE)
 LD E,(IX+0)
 LD L,(IX+1)
 LD H,(IX+2)
 LD C,(IX+3)
 LD B,(IX+4)
 PUSH BC
 CALL K_FREAD
 POP HL
 JP C,D_DAMAGED
 OR A
 SBC HL,BC                      ; all of it?
 JP NZ,D_DAMAGED
 LD A,(IX+0)                    ; its CRC, where it is now
 CALL S_MAP
 LD E,(IX+1)
 LD D,(IX+2)
 ADD HL,DE
 LD C,(IX+3)
 LD B,(IX+4)
 CALL D_CRC
 LD L,(IX+8)
 LD H,(IX+9)
 OR A
 SBC HL,DE
 JP NZ,D_DAMAGED
 LD A,(IX+0)                    ; the rest of the page 0 (the build leaves the
 CALL S_MAP                     ;  0s at a page's end out)
 LD E,(IX+1)
 LD D,(IX+2)
 ADD HL,DE
 LD E,(IX+3)
 LD D,(IX+4)
 ADD HL,DE                      ; past the entry
 CALL D_ZEROREST
 LD DE,16
 ADD IX,DE
 LD HL,D_N
 DEC (HL)
 JP NZ,D_LOAD_ENTRY
 LD A,(D_HANDLE)
 JP K_FCLOSE                    ; (read only: an error does not matter)
D_DAMAGED:
 LD HL,K_MSG_DAMAGED
 JP K_FAIL

; HL = in page 2 past an entry: 0 to the end of its 8K page (none when
; the entry ends it).
D_ZEROREST:
 LD A,H                         ; BC = 2000H - HL's place in its page
 AND 01FH
 LD B,A
 OR L
 RET Z                          ; on the page's end
 XOR A
 SUB L
 LD C,A
 LD A,020H
 SBC A,B
 LD B,A
 LD (HL),0
 DEC BC
 LD A,B
 OR C
 RET Z
 LD D,H
 LD E,L
 INC DE
 LDIR
 RET

; DE = RAM, HL = count: SLANG.DAT's next bytes, all of them (or K_FAIL).
D_READ:
 PUSH HL
 LD A,(D_HANDLE)
 LD B,A
 LD C,48H                       ; _READ
 CALL K_DOS
 POP DE
 OR A
 JP NZ,D_DAMAGED
 SBC HL,DE
 JP NZ,D_DAMAGED
 RET

; HL = bytes, BC = count -> DE = their CRC-16/CCITT (1021H, from 0FFFFH, as
; tools/build.py crc16), a byte at a time through D_CRCTAB (made by
; D_CRCMAKE). Keeps IX, IY; not BC, HL, BC', DE', HL'. The bytes in DE, the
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

; ---------------------------------------------------------------------------
; The source (A_SRC) into PG_TEXT (up to 64K - 1); K_FAIL when it cannot be
; read or is too long.
T_LOAD:
 LD DE,A_SRC
 LD A,FA_READ
 CALL F_OPENRAW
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

; DE = destination, BC = maximum: copies the start of the text (from its
; first page: at most 8K). -> BC = bytes copied, HL = text length. (The
; compiler asks for 0 bytes: the length.)
K_TEXTCOPY:
 LD HL,(T_TEXTLEN)
 OR A
 SBC HL,BC
 JR NC,K_TEXTCOPY_MAX
 LD BC,(T_TEXTLEN)
K_TEXTCOPY_MAX:
 LD HL,02000H
 OR A
 SBC HL,BC
 JR NC,K_TEXTCOPY_PAGE
 LD BC,02000H
K_TEXTCOPY_PAGE:
 LD A,B
 OR C
 JR Z,K_TEXTCOPY_NONE
 PUSH BC
 LD A,PG_TEXT
 LD HL,0
 CALL K_SREAD
 POP BC
K_TEXTCOPY_NONE:
 LD HL,(T_TEXTLEN)
 RET

; HL = the text's length.
K_SETTEXTLEN:
 LD (T_TEXTLEN),HL
 RET

D_MAGIC:     DB "SLD1"
D_ITEM:      DB "PROGRAM",0
D_FILE:      DB "SLANG.DAT",0
D_FILE_LEN   EQU 10
D_NAME_ROOM  EQU 128
D_NAME:      DS D_NAME_ROOM+D_FILE_LEN
D_HANDLE:    DB 0
D_N:         DB 0
D_WANT:      DW 0
T_TEXTLEN:   DW 0
T_HANDLE:    DB 0
K_VERSION:
 INCLUDE "version.inc"
 DS K_VERSION+8-$                   ; (the DAT's header has 8 bytes)

D_MSG_NODAT:  DB "SLANG: SLANG.DAT is not beside SLANG.COM.",13,0
T_MSG_NOSRC:  DB "SLANG: the source is not there.",13,0
T_MSG_READ:   DB "SLANG: the source could not be read.",13,0
T_MSG_LONG:   DB "SLANG: the source is 64K or longer.",13,0
