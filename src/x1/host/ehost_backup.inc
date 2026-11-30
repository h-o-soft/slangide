; Editor host (x1): the run's backup record (layout.inc BK_*), in
; the helper part EX1 (src/x1/editor/EX1.ASM: the editor's pages are full).
; Included by ehost_text.inc (code). X_BKRUN before ESC R's compile,
; X_BKBACK after the result, X_BKSTART at the first start; all three do
; nothing when X1_BACKUP is 0.

; CF: not to run (the message set).
X_BKRUN:
 LD A,X1_BACKUP
 OR A
 RET Z
 XOR A
 CALL X_EX1
 RET NC
 CALL E_SETMSG
 SCF
 RET

X_BKBACK:
 LD A,(X_BKNL)                  ; a restored text: its new lines' form after
 OR A                           ;  E_ENTER's guess
 JR Z,X_BKBACK_RUN
 LD (E_NL),A
 XOR A
 LD (X_BKNL),A
X_BKBACK_RUN:
 LD A,(X_BKPEND)                ; 1: ESC R wrote a record (0 when X1_BACKUP
 DEC A                          ;  is 0: never set)
 RET NZ
 LD (X_BKPEND),A
 LD A,3
 CALL X_EX1
 RET C
 LD A,H
 OR L
 RET Z
 LD A,2                         ; 2: BK_SAY to add after the result's message
 LD (X_BKPEND),A
 RET

X_BKSAID:
 LD A,(X_BKPEND)
 CP 2
 RET NZ
 XOR A
 LD (X_BKPEND),A
 LD HL,BK_SAY
 JP E_APPENDMSG

X_BKSTART:
 LD A,X1_BACKUP
 OR A
 RET Z
 LD A,6
 CALL X_EX1
 RET C
 LD A,H
 OR L
 RET Z
 JP E_SETMSG

; After E_ENTER's backup check: when ESC R ran the program (its
; result IR_OK in IDE_RUN), the screen made the IDE's whatever the program
; left (EX1 +13: the CRTC's R12-R15, the priority, the turbo's 1FB0H, the
; text past the IDE's rows, the graphics). Once per ESC R.
X_SCRBACK:
 LD A,(X_SCRPEND)
 OR A
 RET Z
 XOR A
 LD (X_SCRPEND),A
 LD A,13                        ; (EX1 looks at IDE_MODE, IDE_RESULT)
 JP X_EX1

; ESC Q, before K_EXIT (ehost_quit.inc): LSX's CRTC table back as it was at
; the first start, the standard palette, the priority (EX1 +19).
X_SCRQUIT:
 LD A,19
 JP X_EX1

; A = EX1's entry (0, 3, 6, 13, 16, 19): the part read from PG_EX1 and called; CF and HL
; as the entry says. Not there (its mark): CF, HL = a message.
X_EX1:
 PUSH AF
 XOR A                          ; (EX1 may show the kernel's screens: the next
 LD (X_MIRRORED),A              ;  X_PRESENT puts every row out)
 LD (X_EX1HERE),A               ; (not there until read and its mark found)
 LD A,PG_EX1
 LD HL,0
 LD DE,EX1_BASE
 LD BC,EX1_MAX
 CALL K_SREAD
 POP BC
 JR C,X_EX1_NONE
 LD HL,EX1_BASE+9
 LD DE,X_EX1MARK
 LD C,4
X_EX1_MARK:
 LD A,(DE)
 CP (HL)
 JR NZ,X_EX1_NONE
 INC HL
 INC DE
 DEC C
 JR NZ,X_EX1_MARK
 INC C                          ; (C 0 here: 1)
 LD A,C
 LD (X_EX1HERE),A
 LD L,B
 LD H,EX1_BASE/256
 JP (HL)
X_EX1_NONE:
 LD HL,X_EX1MSG
 SCF
 RET
X_EX1MARK:   DB "SLE2"
X_EX1MSG:    DB E_ERR,"A part of the IDE (EX1) is damaged: start the IDE again.",0
