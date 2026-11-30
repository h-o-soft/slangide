; SLANG IDE kernel - text, CRC16, autosave and session records.
;
; Autosave and session records use two slots each: C:/SLANGIDE/AUTO0.SL / AUTO1.SL and SESS0.DAT / SESS1.DAT. A new
; autosave goes to the slot the current record does not point at; a new
; record goes to the record slot that is not current. Both are read back and
; compared before a run is allowed, so the previous generation always stays
; valid until the next one is confirmed.

; ---------------------------------------------------------------------------
; Text (one page). At start the editor finds a short example in it: a
; first program that EXTEND R runs as it is (CR LF, as the samples)
; ---------------------------------------------------------------------------
K_TEXT_INIT:
 LD E,PG_TEXT
 CALL K_WIN
 LD HL,K_SAMPLE
 LD DE,0A000H
 LD BC,K_SAMPLE_END-K_SAMPLE
 LDIR
 CALL K_UNWIN
 LD HL,K_SAMPLE_END-K_SAMPLE
 LD (K_TEXTLEN),HL
 RET
K_SAMPLE:
 DB "// SLANG IDE: EXTEND R runs this program,",13,10
 DB "// EXTEND L opens a file (HELLO.SL and more).",13,10
 DB "MAIN()",13,10
 DB "VAR K;",13,10
 DB "BEGIN",13,10
 DB "  PRINT(",22H,"HELLO, SLANG!",22H,", /, ",22H,"PRESS A KEY",22H,");",13,10
 DB "  K = INKEY(1);",13,10
 DB "END;",13,10
K_SAMPLE_END:

; HL = file name: the file becomes the text (up to one page, less than
; 8K). CF on failure; the text is then empty.
K_TEXTLOAD:
 LD B,FA_READ
 CALL K_FOPEN
 JR C,K_TEXTLOAD_FAIL
 LD (K_HANDLE_TMP),A
 LD HL,0
 LD (K_TEXTLEN),HL
 LD E,PG_TEXT
K_TEXTLOAD_PAGE:
 PUSH DE
 LD A,(K_HANDLE_TMP)
 LD HL,0
 LD BC,02000H
 CALL K_FREAD
 POP DE
 JR C,K_TEXTLOAD_CLOSE
 LD HL,(K_TEXTLEN)
 ADD HL,BC
 LD (K_TEXTLEN),HL
 LD A,B
 CP 020H
 JR Z,K_TEXTLOAD_FULL
 OR A                           ; a short page: the end of the file
 JR K_TEXTLOAD_CLOSE
K_TEXTLOAD_FULL:
 INC E
 LD A,E
 CP PG_TEXT+PG_TEXTN
 JR NZ,K_TEXTLOAD_PAGE
 SCF                            ; 64K or more: too long
K_TEXTLOAD_CLOSE:
 CALL K_CLOSE_CHECKED
 JR C,K_TEXTLOAD_FAIL
 OR A                   ; success: no carry
 RET
K_TEXTLOAD_FAIL:
 LD HL,0
 LD (K_TEXTLEN),HL
 SCF
 RET

; Text in 8K chunks. K_TEXTCHUNKS: the whole text (K_TEXTLEN) from PG_TEXT.
; K_CHUNKS: E = first page, BC = length. HL = routine, called with E = page,
; BC = chunk (at most 8K); it returns CF (and A) to stop.
K_TEXTCHUNKS:
 LD E,PG_TEXT
 LD BC,(K_TEXTLEN)
K_CHUNKS:
 LD (K_CHUNKFN),HL
K_CHUNKS_NEXT:
 LD A,B
 OR C
 RET Z
 PUSH BC
 PUSH DE
 LD HL,02000H
 OR A
 SBC HL,BC
 JR NC,K_CHUNKS_LAST
 LD BC,02000H
K_CHUNKS_LAST:
 PUSH BC
 CALL K_CHUNKCALL
 POP BC
 POP DE
 POP HL
 RET C
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 INC E
 JR K_CHUNKS_NEXT
K_CHUNKCALL:
 LD HL,(K_CHUNKFN)
 JP (HL)
; write / read the page E to / from K_HANDLE_TMP. A short read fails; a
; short write only sets K_SHORTWR, so that the file is still synced.
K_WRCHUNK:
 PUSH BC
 LD A,(K_HANDLE_TMP)
 LD HL,0
 CALL K_FWRITE
 POP HL
 RET C
 OR A
 SBC HL,BC
 RET Z
 LD A,1
 LD (K_SHORTWR),A
 OR A
 RET
K_RDCHUNK:
 PUSH BC
 LD A,(K_HANDLE_TMP)
 LD HL,0
 CALL K_FREAD
 POP HL
 RET C
 OR A
 SBC HL,BC
 RET Z
 JP K_SESS_SHORT
; read the next chunk into PG_DATA and add it to K_CRCACC
K_VRCHUNK:
 LD E,PG_DATA
 CALL K_RDCHUNK
 RET C
 LD E,PG_DATA
; add the first BC bytes of page E to K_CRCACC
K_CRCCHUNK:
 CALL K_WIN
 LD HL,0A000H
 LD DE,(K_CRCACC)
 CALL K_CRC
 LD (K_CRCACC),DE
 CALL K_UNWIN
 OR A
 RET
; BC = length -> DE = CRC of the start of the text
K_TEXTCRC:
 LD HL,0FFFFH
 LD (K_CRCACC),HL
 LD E,PG_TEXT
 LD HL,K_CRCCHUNK
 CALL K_CHUNKS
 LD DE,(K_CRCACC)
 RET

; DE = destination, BC = maximum. Copies the start of the text.
; -> BC = bytes copied, HL = text length.
K_TEXTCOPY:
 PUSH DE
 LD HL,(K_TEXTLEN)
 OR A
 SBC HL,BC
 JR NC,K_TEXTCOPY_MAX
 LD BC,(K_TEXTLEN)
K_TEXTCOPY_MAX:
 PUSH BC
 LD E,PG_TEXT
 CALL K_WIN
 POP BC
 POP DE
 PUSH BC
 LD A,B
 OR C
 JR Z,K_TEXTCOPY_NONE
 LD HL,0A000H
 LDIR
K_TEXTCOPY_NONE:
 CALL K_UNWIN
 POP BC
 LD HL,(K_TEXTLEN)
 RET

K_SESSION:
 LD HL,K_SESS_REC
 LD A,(K_SESS_VALID)
 RET

; ---------------------------------------------------------------------------
; CRC-16/CCITT (poly 1021H). Tables are built at cold start.
; ---------------------------------------------------------------------------
K_CRC_INIT:
 LD HL,K_CRCHI
K_CRC_INIT_NEXT:
 LD D,L
 LD E,0
 LD B,8
K_CRC_INIT_BIT:
 SLA E
 RL D
 JR NC,K_CRC_INIT_NOX
 LD A,D
 XOR 010H
 LD D,A
 LD A,E
 XOR 021H
 LD E,A
K_CRC_INIT_NOX:
 DJNZ K_CRC_INIT_BIT
 LD (HL),D
 INC H
 LD (HL),E
 DEC H
 INC L
 JR NZ,K_CRC_INIT_NEXT
 RET

; HL = data, BC = length, DE = CRC in/out. HL advances, A destroyed.
K_CRC:
 LD A,B
 OR C
 RET Z
 LD A,(HL)
 INC HL
 PUSH HL
 XOR D
 LD L,A
 LD H,K_CRCHI/256
 LD A,(HL)
 XOR E
 LD D,A
 INC H
 LD E,(HL)
 POP HL
 DEC BC
 JR K_CRC

; E = logical page, HL = offset, BC = length -> DE = CRC (start FFFFH).
K_PAGECRC:
 PUSH HL
 PUSH BC
 CALL K_WIN
 POP BC
 POP HL
 LD DE,0A000H
 ADD HL,DE
 LD DE,0FFFFH
 CALL K_CRC
 JP K_UNWIN

; ---------------------------------------------------------------------------
; File names: HL = template with the slot digit at offset 16, A = slot.
; -> HL = K_FILENAME
; ---------------------------------------------------------------------------
K_MKNAME:
 PUSH AF
 LD DE,K_FILENAME
 LD BC,K_NAME_LEN
 LDIR
 POP AF
 ADD A,'0'
 LD (K_FILENAME+16),A
 LD HL,K_FILENAME
 RET
K_AUTONAME: DB "C:/SLANGIDE/AUTO0.SL",0
K_SESSNAME: DB "C:/SLANGIDE/SESS0.DAT",0
K_NAME_LEN EQU 22
K_RECMAGIC: DB "SLS1"

; ---------------------------------------------------------------------------
; Records
; ---------------------------------------------------------------------------
; A = slot. Reads SESSn.DAT into K_RECBUF. CF when missing or invalid.
K_READREC:
 LD HL,K_SESSNAME
 CALL K_MKNAME
 LD B,FA_READ
 CALL K_FOPEN
 RET C
 LD (K_HANDLE_TMP),A
 LD E,PG_KERNEL
 LD HL,K_RECBUF-K_BASE
 LD BC,REC_SIZE
 CALL K_FREAD
 CALL K_CLOSE_CHECKED   ; a failed close is an error, not a valid record
 RET C
 LD HL,REC_SIZE
 OR A
 SBC HL,BC
 JR NZ,K_READREC_BAD
 LD HL,K_RECBUF
 LD DE,K_RECMAGIC
 LD B,4
K_READREC_MAGIC:
 LD A,(DE)
 CP (HL)
 JR NZ,K_READREC_BAD
 INC HL
 INC DE
 DJNZ K_READREC_MAGIC
 LD HL,K_RECBUF
 LD BC,REC_RCRC
 LD DE,0FFFFH
 CALL K_CRC
 LD HL,(K_RECBUF+REC_RCRC)
 OR A
 SBC HL,DE
 RET Z                  ; NC, Z: valid
K_READREC_BAD:
 LD A,0E5H
 SCF
 RET

; Pick the valid record with the newest generation. Generations are compared
; as 16-bit sequence numbers (newer when new - current is 1..7FFFH), so the
; choice stays right when the counter wraps from 0FFFFH to 0.
K_SESS_LOAD:
 XOR A
 LD (K_SESS_VALID),A
 CALL K_TRYREC
 LD A,1
K_TRYREC:
 LD (K_SLOTTMP),A
 CALL K_READREC
 RET C
 LD A,(K_SESS_VALID)
 OR A
 JR Z,K_TRYREC_TAKE
 LD HL,(K_RECBUF+REC_GEN)
 LD DE,(K_SESS_REC+REC_GEN)
 OR A
 SBC HL,DE              ; HL = new - current
 RET Z                  ; same generation: keep the first one
 BIT 7,H
 RET NZ                 ; negative distance: the new record is older
K_TRYREC_TAKE:
 LD A,(K_SLOTTMP)
 LD (K_SESS_SLOT),A
 LD A,1
 LD (K_SESS_VALID),A
 LD HL,K_RECBUF
 LD DE,K_SESS_REC
 LD BC,REC_SIZE
 LDIR
 RET

; A = STATE_RUNNING (uses K_AUTO_*) or STATE_CLEAN (keeps the current
; autosave). Writes the next generation to the other record slot and reads it
; back. CF + A = code (K_RUNSTEP = 'S' or 'C') on failure.
K_SESS_WRITE:
 LD (K_STATETMP),A
 LD HL,K_RECBUF
 LD B,REC_SIZE
K_SESS_WRITE_CLR:
 LD (HL),0
 INC HL
 DJNZ K_SESS_WRITE_CLR
 LD HL,K_RECMAGIC
 LD DE,K_RECBUF
 LD BC,4
 LDIR
 LD HL,0
 LD A,(K_SESS_VALID)
 OR A
 JR Z,K_SESS_WRITE_GEN
 LD HL,(K_SESS_REC+REC_GEN)
K_SESS_WRITE_GEN:
 INC HL
 LD (K_RECBUF+REC_GEN),HL
 LD A,(K_STATETMP)
 LD (K_RECBUF+REC_STATE),A
 CP STATE_RUNNING
 JR NZ,K_SESS_WRITE_KEEP
 LD A,(K_AUTO_SLOT)
 LD (K_RECBUF+REC_SLOT),A
 LD HL,(K_AUTO_LEN)
 LD (K_RECBUF+REC_LEN),HL
 LD HL,(K_AUTO_CRC)
 LD (K_RECBUF+REC_CRC),HL
 JR K_SESS_WRITE_SUM
K_SESS_WRITE_KEEP:
 LD HL,K_SESS_REC+REC_SLOT
 LD DE,K_RECBUF+REC_SLOT
 LD BC,5
 LDIR
K_SESS_WRITE_SUM:
 LD HL,K_RECBUF
 LD BC,REC_RCRC
 LD DE,0FFFFH
 CALL K_CRC
 LD (K_RECBUF+REC_RCRC),DE
 LD HL,K_RECBUF
 LD DE,K_RECBUF2
 LD BC,REC_SIZE
 LDIR
 ; target slot
 XOR A
 LD HL,K_SESS_VALID
 CP (HL)
 JR Z,K_SESS_WRITE_SLOT
 LD A,(K_SESS_SLOT)
 XOR 1
K_SESS_WRITE_SLOT:
 LD (K_SLOTTMP),A
 LD A,'S'
 LD (K_RUNSTEP),A
 LD A,(K_SLOTTMP)
 LD HL,K_SESSNAME
 CALL K_MKNAME
 LD B,FA_CREATE_TRUNC
 CALL K_FOPEN
 RET C
 LD (K_HANDLE_TMP),A
 LD E,PG_KERNEL
 LD HL,K_RECBUF2-K_BASE
 LD BC,REC_SIZE
 CALL K_FWRITE
 CALL K_SYNC_CLOSE_CHECKED
 RET C
 LD HL,REC_SIZE
 OR A
 SBC HL,BC
 JP NZ,K_SESS_SHORT
 ; read back and compare
 LD A,'C'
 LD (K_RUNSTEP),A
 LD A,(K_SLOTTMP)
 CALL K_READREC
 RET C
 LD HL,K_RECBUF
 LD DE,K_RECBUF2
 LD B,REC_SIZE
K_SESS_WRITE_CMP:
 LD A,(DE)
 CP (HL)
 JP NZ,K_SESS_SHORT
 INC HL
 INC DE
 DJNZ K_SESS_WRITE_CMP
 LD HL,K_RECBUF2
 LD DE,K_SESS_REC
 LD BC,REC_SIZE
 LDIR
 LD A,(K_SLOTTMP)
 LD (K_SESS_SLOT),A
 LD A,1
 LD (K_SESS_VALID),A
 OR A
 RET
K_SESS_SHORT:
 LD A,0E4H
 SCF
 RET

; After K_FWRITE on K_HANDLE_TMP: F_SYNC, then close. Keeps BC. A failed
; write is reported as is; otherwise a failed sync or close is reported.
K_SYNC_CLOSE_CHECKED:
 JR C,K_CLOSE_CHECKED
 PUSH BC
 LD A,(K_HANDLE_TMP)
 CALL K_FSYNC
 POP BC

; After K_FREAD / K_FWRITE on K_HANDLE_TMP: close the file. Keeps BC.
; CF + A = code when either the transfer (incoming CF) or the close failed.
K_CLOSE_CHECKED:
 PUSH BC
 PUSH AF
 LD A,(K_HANDLE_TMP)
 CALL K_FCLOSE
 JR C,K_CLOSE_CHECKED_ERR
 POP AF
 POP BC
 RET
K_CLOSE_CHECKED_ERR:
 POP BC                 ; discard the transfer result, report the close
 POP BC
 RET

; ---------------------------------------------------------------------------
; Autosave the text, then record STATE_RUNNING. CF + A = code on failure,
; K_RUNSTEP = 'A' (write), 'V' (read back), 'S' / 'C' (record).
; ---------------------------------------------------------------------------
K_AUTOSAVE:
 XOR A
 LD HL,K_SESS_VALID
 CP (HL)
 JR Z,K_AUTOSAVE_SLOT
 LD A,(K_SESS_REC+REC_SLOT)
 XOR 1
K_AUTOSAVE_SLOT:
 AND 1
 LD (K_AUTO_SLOT),A
 LD A,'A'
 LD (K_RUNSTEP),A
 LD A,(K_AUTO_SLOT)
 LD HL,K_AUTONAME
 CALL K_MKNAME
 LD B,FA_CREATE_TRUNC
 CALL K_FOPEN
 RET C
 LD (K_HANDLE_TMP),A
 XOR A
 LD (K_SHORTWR),A
 LD HL,K_WRCHUNK
 CALL K_TEXTCHUNKS
 CALL K_SYNC_CLOSE_CHECKED      ; a short write is still synced and closed
 RET C
 LD A,(K_SHORTWR)
 OR A
 JP NZ,K_SESS_SHORT
 ; read back into the scratch page and compare the CRCs
 LD A,'V'
 LD (K_RUNSTEP),A
 LD A,(K_AUTO_SLOT)
 LD HL,K_AUTONAME
 CALL K_MKNAME
 LD B,FA_READ
 CALL K_FOPEN
 RET C
 LD (K_HANDLE_TMP),A
 LD HL,0FFFFH                   ; CRC of what reads back, a page at a time
 LD (K_CRCACC),HL
 LD HL,K_VRCHUNK
 CALL K_TEXTCHUNKS
 CALL K_CLOSE_CHECKED
 RET C
 LD HL,(K_CRCACC)               ; what read back, before K_TEXTCRC reuses it
 PUSH HL
 LD BC,(K_TEXTLEN)
 CALL K_TEXTCRC
 LD (K_AUTO_CRC),DE
 POP HL
 OR A
 SBC HL,DE
 JP NZ,K_SESS_SHORT
 LD HL,(K_TEXTLEN)
 LD (K_AUTO_LEN),HL
 LD A,STATE_RUNNING
 JP K_SESS_WRITE

; Load the autosave named by the current record into the text page and check
; its CRC. CF + A = code on failure (the text page may then be partial).
K_LOADAUTO:
 LD A,(K_SESS_VALID)
 OR A
 JP Z,K_SESS_SHORT
 LD HL,K_SESS_REC
; HL = record: load the autosave it names (slot, length, CRC).
K_LOADAUTO_FROM:
 LD DE,REC_SLOT
 ADD HL,DE
 LD DE,K_LA_SLOT
 LD BC,5
 LDIR
 LD A,(K_LA_SLOT)
 LD HL,K_AUTONAME
 CALL K_MKNAME
 LD B,FA_READ
 CALL K_FOPEN
 RET C
 LD (K_HANDLE_TMP),A
 LD E,PG_TEXT
 LD BC,(K_LA_LEN)
 LD HL,K_RDCHUNK
 CALL K_CHUNKS
 CALL K_CLOSE_CHECKED
 RET C
 LD BC,(K_LA_LEN)
 CALL K_TEXTCRC
 LD HL,(K_LA_CRC)
 OR A
 SBC HL,DE
 JP NZ,K_SESS_SHORT
 LD HL,(K_LA_LEN)
 LD (K_TEXTLEN),HL
 OR A
 RET

; ---------------------------------------------------------------------------
; Cold start: offer to restore the text when the last run did not return.
; ---------------------------------------------------------------------------
K_RECOVER:
 LD A,(K_SESS_VALID)
 OR A
 RET Z
 LD A,(K_SESS_REC+REC_STATE)
 CP STATE_RUNNING
 RET NZ
 LD HL,K_MSG_RECOVER
 CALL K_PUTS
K_RECOVER_KEY:
 CALL K_GETKEY
 CP 'N'
 JR Z,K_RECOVER_NO
 CP 'Y'
 JR NZ,K_RECOVER_KEY
 CALL K_LOADAUTO
 LD HL,K_MSG_RESTORED
 JR NC,K_RECOVER_SAY
K_RECOVER_FAILED:
 CALL K_TEXT_INIT       ; never leave a partial text behind
 LD HL,K_MSG_RESTFAIL
 JR K_RECOVER_SAY
K_RECOVER_NO:
 LD HL,K_MSG_NOTRESTORED
K_RECOVER_SAY:
 CALL K_PUTS
 LD A,STATE_CLEAN
 CALL K_SESS_WRITE
 LD HL,K_MSG_ANYKEY
 JR NC,K_RECOVER_DONE
 LD HL,K_MSG_SESSFAIL
K_RECOVER_DONE:
 CALL K_PUTS
 JP K_GETKEY
K_MSG_RECOVER:   DB 13,"The last run did not return to the IDE.",13
                 DB "Restore the text autosaved before it (Y/N)? ",0
K_MSG_RESTORED:  DB "Y",13,"Restored.",13,0
K_MSG_RESTFAIL:  DB "Y",13,"Restore failed. The autosave files are kept.",13,0
K_MSG_NOTRESTORED: DB "N",13,"Not restored. The autosave files are kept.",13,0
K_MSG_SESSFAIL:  DB "Warning: the session record could not be updated.",13
K_MSG_ANYKEY:    DB "Press a key.",13,0
