; x1 kernel - the storage as a file on LSX's E:.
; When E: holds a RAM disk (1BH with E = 5 does not
; answer 0FFH), the pages live in E:SLANGIDE.SWP and E: keeps its files.
;
; Every start makes the file again (13H, 16H) and writes it through the BDOS:
; a 512-byte header, then each 512-byte sector starting with a 16-byte tag
; ("SLSW", this start's nonce, the sector's number). Then the EMM is read
; every 512 bytes: where the tags are is where the file is. A page (16
; sectors) is used only if its 16 tags are each found once, 512 bytes
; apart: a page split over clusters that are not in a row is not written
; directly (it could be another file's). The file is removed at the end.
; The IDE does not read LSX's FAT or folder: only the tags.

SW_SECTORS      EQU EM_NPAGES*16    ; tagged sectors (after the header)
SW_BUF          EQU WIN_BASE        ; SW_WRITE: 16 sectors made here (start-up only)
SW_ADDRS        EQU OVL_BASE        ; start-up only: each sector's EMM address (3 bytes),
                                    ;  where no component is yet (SW_SECTORS*3 bytes)
; LSX-Dodgers' 26H / 27H do not use FCB+0EH: records are always 1 byte and
; HL is the count of bytes (CSCP). 16H sets FCB+0EH to 1.

; DE = SW_FCB: "E:SLANGIDE.SWP", records of a sector, at 0.
SW_FCBSET:
 PUSH DE
 LD HL,SW_NAME
 PUSH DE
 POP IX
 CALL F_NAME
 POP DE
 RET

; B bytes at HL and DE the same? Z. HL and DE move past them.
SW_SAME:
 LD C,0
SW_SAME_NEXT:
 LD A,(DE)
 CP (HL)
 JR Z,SW_SAME_ON
 LD C,1
SW_SAME_ON:
 INC HL
 INC DE
 DJNZ SW_SAME_NEXT
 LD A,C
 OR A
 RET

; The end (and a failed start): the file goes, if this start made it. In
; LSX's current folder of E: as it was made (F_TGT 0, not the folder of
; whatever a warm boot cut off), LSX's buffers and found entry dropped first
;. One being made (SW_MAKING: a warm boot between
; its 16H and SW_OWN): removed if it is there, nothing said if not.
SW_DONE:
 LD A,(SW_OWN)
 LD B,A
 LD A,(SW_MAKING)
 OR B
 RET Z
 LD HL,0
 LD (F_TGT),HL
 LD BC,0FF5FH
 LD D,0FFH
 CALL K_BDOSCALL
 LD A,(SW_OWN)
 OR A
 JR NZ,SW_DONE_OURS
 LD (SW_MAKING),A
 LD DE,SW_FCB
 CALL SW_FCBSET
 LD C,013H
 CALL K_BDOSCALL
 JR SW_DONE_FLUSH
SW_DONE_OURS:
 LD B,2                         ; it stays ours until it is gone
SW_DONE_TRY:
 PUSH BC
 LD DE,SW_FCB
 CALL SW_FCBSET
 LD C,013H
 CALL K_BDOSCALL
 POP BC
 OR A
 JR Z,SW_DONE_GONE
 DJNZ SW_DONE_TRY
 LD A,1                         ; left behind: said at the end (K_ABORT)
 LD (SW_LEFT),A
 JR SW_DONE_FLUSH
SW_DONE_GONE:
 XOR A
 LD (SW_OWN),A
SW_DONE_FLUSH:
 LD BC,0FF5FH
 LD D,0FFH
 JP K_BDOSCALL

SW_MAKING:   DB 0                   ; 1: its 16H called, SW_OWN not yet (SW_DONE)
SW_MAGIC:    DB "SLIDSWP1"             ; the swap file's header (not "SLSW": no tag)
SW_NAME:     DB "E:SLANGIDE.SWP",0
SW_TAG:      DB "SLSW"
SW_OURS:     DB 0                   ; 1: a file of that name was the IDE's (header seen)
SW_LEFT:     DB 0                   ; 1: it could not be removed at the end
SW_FAILED:   DB 0
SW_PERCL:    DB 0                   ; E:'s sectors a cluster
SW_FREECL:   DW 0
SW_NONCEV:   DS 4
SW_NUM:      DW 0
SW_INBUF:    DB 0                   ; SW_WRITE: sectors made in SW_BUF
SW_AT:       DS 3
SW_OLDSECTORS: DW 0
SW_FCB:      DS FCB_SIZE
