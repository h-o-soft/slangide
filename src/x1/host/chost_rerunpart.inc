; Compiler host: ESC R again, in the back-end page (PG_COMP2).
; x1: included by common/compiler/COMP.ASM at this place.

; A = an offset in the IDE block -> HL = its place. Keeps BC, DE.
X_IDEAT:
 PUSH DE
 LD E,A
 LD D,0
 CALL K_IDEBLOCK
 ADD HL,DE
 POP DE
 RET

; The last compile's output again, for ESC R on the same text (chost_rerun.inc):
; IDE_MODE IDE_RUN, IDE_LINESOK 1 (the last compile a success: 0 from the
; start of each compile; the text not changed since, by the editor or the
; program: EX1's X_BKBACK; IDE_RESULT is the editor's to clear: not seen),
; IDE_LINKMODE 0 (ESC R's link, for the IDE), and the output 0100H-IDE_CODEEND with the CRC it
; had (IDE_OUTCRC: a program may have written the EMM). Then the IDE block is
; the last compile's as it is (that compile's results, the same as a compile
; would give), the start of the screen as a compile's, and K_RUNIMAGE with
; IDE_PC and IDE_RUNGUARD: it does not come back. Returns when it is not so,
; or when the run is refused (it would be again: the compile then says why).
X_RERUN:
 LD A,IDE_MODE
 CALL X_IDEAT
 LD A,(HL)
 CP IDE_RUN
 RET NZ
 LD A,IDE_RUNGUARD              ; 0: the last ESC R not to be run again
 CALL X_IDEAT                   ;  (X_RERUNSAVE: no record of the text,
 LD A,(HL)                      ;  the map not written)
 INC HL
 OR (HL)
 RET Z
 LD A,(CD_NAMESAVE+IDE_LINESOK-2)   ; (kept: chost_rerun.inc)
 DEC A
 RET NZ
 LD A,IDE_LINKMODE
 CALL X_IDEAT
 LD A,(HL)
 OR A
 RET NZ
 CALL X_OUTLEN                  ; BC = the output's length
 RET Z
 CALL X_OUTCRC
 LD A,IDE_OUTCRC
 CALL X_IDEAT
 LD A,(HL)
 CP E
 RET NZ
 INC HL
 LD A,(HL)
 CP D
 RET NZ
 LD A,2                         ; the last results back, IR_OK (as
 CALL X_IDEAT                   ;  C_COMPILED: the editor shows the run's
 EX DE,HL                       ;  end; it cleared the last result)
 LD HL,CD_NAMESAVE
 LD BC,IDE_DATAPG-2
 LDIR
 LD A,IDE_RESULT
 CALL X_IDEAT
 LD (HL),IR_OK
 CALL K_CLS
 LD HL,C_MSG_TITLE
 CALL K_PUTS
 LD HL,X_MSG_RERUN
 CALL K_PUTS
 LD A,IDE_RUNGUARD
 CALL X_IDEAT
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD A,IDE_PC
 CALL X_IDEAT
 LD A,(HL)
 INC HL
 LD H,(HL)
 LD L,A
 CALL K_RUNIMAGE                ; (returns only when the run is refused:
 LD A,2                         ;  the compile then, from no results as
 CALL X_IDEAT                   ;  C_MAIN left them, its screen too)
 LD B,IDE_DATAPG-2
X_RERUN_CLEAR:
 LD (HL),0
 INC HL
 DJNZ X_RERUN_CLEAR
 CALL K_CLS
 LD HL,C_MSG_TITLE
 JP K_PUTS
X_MSG_RERUN: DB "Compiled. No errors. (The text is the same: the last compile.)",13,0

; A compile done (chost_done.inc, this page mapped): for ESC R, its stack
; guard and the CRC of its output, for X_RERUN (guard 0 when it is not to
; be used: no record of the text, the map not written; an #INCLUDE file read
; does not matter).
X_RERUNSAVE:
 LD A,IDE_MODE
 CALL X_IDEAT
 LD A,(HL)
 CP IDE_RUN
 RET NZ
 LD DE,0                        ; (guard 0: not to be run again, X_RERUN)
 LD A,X1_BACKUP                 ; no record of the text (X1_BACKUP 0, the
 OR A                           ;  swap file): a program's change to it
 JR Z,X_RERUNSAVE_GUARD         ;  would not be seen
 CALL X_SWAPPED
 JR NZ,X_RERUNSAVE_GUARD
 LD A,IDE_MAPWARN               ; SOURCE.MAP not written: written again by
 CALL X_IDEAT                   ;  the next compile
 LD A,(HL)
 OR A
 JR NZ,X_RERUNSAVE_GUARD
 CALL X_OUTLEN
 LD DE,0FFFFH
 CALL NZ,X_OUTCRC
 LD A,IDE_OUTCRC
 CALL X_IDEAT
 LD (HL),E
 INC HL
 LD (HL),D
 LD DE,(CV_STACKLOW)            ; (not 0: the guard is in the stack's 1K)
X_RERUNSAVE_GUARD:
 LD A,IDE_RUNGUARD
 CALL X_IDEAT
 LD (HL),E
 INC HL
 LD (HL),D
 RET

; -> NZ when the storage is E:SLANGIDE.SWP (K_HOSTINFO HI_SWP). Keeps DE.
X_SWAPPED:
 PUSH DE
 CALL K_HOSTINFO
 LD DE,HI_SWP
 ADD HL,DE
 POP DE
 LD A,(HL)
 OR A
 RET

; -> BC = IDE_CODEEND - 0100H, Z when none (0100H or below).
X_OUTLEN:
 LD A,IDE_CODEEND
 CALL X_IDEAT
 LD A,(HL)
 INC HL
 LD H,(HL)
 LD L,A
 LD BC,0100H
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 JR C,X_OUTLEN_NONE
 LD A,B
 OR C
 RET
X_OUTLEN_NONE:
 XOR A
 RET

; BC = count (from 0100H) -> DE = the CRC-16/CCITT of the output's bytes
; (PG_OUT0..: run address 0000H-DFFFH, read through X_OUT; the copy is
; forgotten after: only read, the compile after starts with none).
X_OUTCRC:
 LD HL,0100H
 LD DE,0FFFFH
X_OUTCRC_NEXT:
 LD A,B
 OR C
 JR Z,X_OUTCRC_END
 PUSH HL
 PUSH DE
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_OUT0
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 PUSH IX
 LD IX,X_OUT
 CALL X_CGET
 POP IX
 LD A,(HL)
 POP DE
 PUSH BC
 CALL X_CRCBYTE
 POP BC
 POP HL
 INC HL
 DEC BC
 JR X_OUTCRC_NEXT
X_OUTCRC_END:
 LD A,0FFH
 LD (X_OUT),A
 RET
