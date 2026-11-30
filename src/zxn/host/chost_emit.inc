; Compiler host: where the output goes (C_WINADDR) and C_EMIT.
; zxn: included by common/compiler/COMP.ASM at this place (the same bytes as before).

; HL = run address -> NC: its page at MMU7, HL = window address; CF: not in
; the output. The output is 8000H-FCFFH (U4..U7), or in a #MODULE its
; window only (PG_RAW; CV_MAPWIN 2: nowhere). Keeps BC, DE.
C_WINADDR:
 PUSH DE
 LD A,(CV_MAPWIN)
 OR A
 JR Z,C_WINADDR_MAIN
 LD E,A
 LD A,H
 AND 0E0H
 INC A
 CP E
 SCF
 JR NZ,C_WINADDR_END
 LD E,PG_RAW
 JR C_WINADDR_MAP
C_WINADDR_MAIN:
 LD A,H
 CP 080H
 JR C,C_WINADDR_END
 CP RT_BASE/256
 CCF
 JR C,C_WINADDR_END
 RLCA
 RLCA
 RLCA
 AND 3
 ADD A,PG_U4
 LD E,A
C_WINADDR_MAP:
 CALL C_WIN
 LD A,H
 OR WIN_HI                        ; NC
 LD H,A
C_WINADDR_END:
 POP DE
 RET

; ---------------------------------------------------------------------------
; Output. Code goes to U4..U7 at its run address, below RT_BASE (C_WINADDR).
; ---------------------------------------------------------------------------
; A = byte at CV_PC. Keeps BC, DE, HL.
C_EMIT:
 PUSH HL
 PUSH AF
 LD HL,(CV_PC)
 CALL C_WINADDR
 JR C,C_EMIT_OUT
 POP AF
 LD (HL),A
 LD HL,(CV_PC)
 INC HL
 LD (CV_PC),HL
 POP HL
 RET
C_EMIT_OUT:
 POP AF
 LD HL,(CV_PC)
 INC HL
 LD (CV_PC),HL
 POP HL
 LD A,(CV_OVER)
 OR A
 RET NZ
 INC A
 LD (CV_OVER),A
 PUSH BC                        ; callers such as C_EMITS rely on BC, DE, HL
 PUSH DE
 PUSH HL
 LD A,E_CODEFULL
 CALL C_REPORT
 POP HL
 POP DE
 POP BC
 RET
