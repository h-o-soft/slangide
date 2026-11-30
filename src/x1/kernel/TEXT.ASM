; x1 kernel - the text (PG_TEXT .. PG_TEXT+PG_TEXTN-1, in the storage), the
; last run and the session. The Next's src/zxn/kernel/
; SESSION.ASM: the same entries and answers. The autosave and the session
; records come with the run: the Next makes them before a run.

; HL = file name: the file becomes the text (up to 64K - 1). CF on failure;
; the text is then empty.
K_TEXTLOAD:
 LD B,FA_READ
 CALL K_FOPEN
 JR C,K_TEXTLOAD_FAIL
 LD (T_HANDLE),A
 LD HL,0
 LD (T_TEXTLEN),HL
 LD E,PG_TEXT
K_TEXTLOAD_PAGE:
 PUSH DE
 LD A,(T_HANDLE)
 LD HL,0
 LD BC,02000H
 CALL K_FREAD
 POP DE
 JR C,K_TEXTLOAD_CLOSE
 LD HL,(T_TEXTLEN)
 ADD HL,BC
 LD (T_TEXTLEN),HL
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
 PUSH AF
 LD A,(T_HANDLE)
 CALL K_FCLOSE
 POP BC                         ; B = the read's A, C = its flags
 JR C,K_TEXTLOAD_FAIL           ; the close failed
 BIT 0,C
 JR NZ,K_TEXTLOAD_FAIL          ; the read failed, or too long
 OR A
 RET
K_TEXTLOAD_FAIL:
 LD HL,0
 LD (T_TEXTLEN),HL
 SCF
 RET

; DE = destination, BC = maximum: copies the start of the text (from its
; first page: at most 8K). -> BC = bytes copied, HL = text length.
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
 LD A,PG_TEXT
 LD HL,0
 CALL K_SREAD
K_TEXTCOPY_NONE:
 LD HL,(T_TEXTLEN)
 RET

; HL = the text's length (the editor, as it leaves).
K_SETTEXTLEN:
 LD (T_TEXTLEN),HL
 RET

; -> HL = the session record, A = 0: none yet.
K_SESSION:
 LD HL,T_SESSREC
 XOR A
 RET

; -> HL = the last run's record (RI_*): none yet.
K_LASTRUN:
 LD HL,T_RUNINFO
 RET

; -> A = the CPU's speed as the Next's (0-3): the X1's one speed.
K_GETSPEED:
 XOR A
 RET

T_TEXTLEN:   DW 0
T_HANDLE:    DB 0
T_RUNINFO:   DB 0FFH,0,0,0,0,0,0,0   ; no run yet (RUN.ASM)
             DS 7
T_SESSREC:   DS 16
