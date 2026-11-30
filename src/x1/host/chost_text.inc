; Compiler host: a character of the source text.
; x1: included by common/compiler/LEX.ASM at this place (src/x1/compiler/CX1.ASM).

C_TEXTCHAR: JP X_TEXTCHAR

; ---------------------------------------------------------------------------
; Something moving while the compiler works: straight to the text
; VRAM (row 0: the title's row), not through the kernel's copy of the screen;
; at the end X_PHASE_END marks row 0, so the copy's row 0 is put out again.
; The parts' resident page: mapped all through a compile.
; ---------------------------------------------------------------------------
; Each 8 times 256 bytes are read (CX1's X_CGET_LOAD): an "o" moves one
; cell along columns 76-79 (the CG ROM shows 5CH as a yen sign: no "\" to
; turn). The other 7 only count (the compile slowed by less than 1%).
; Keeps every register.
X_SPIN:
 PUSH AF
X_SPIN_N:
 LD A,0                         ; (the reads counted, kept here)
 INC A
 LD (X_SPIN_N+1),A
 AND 7
 JR Z,X_SPIN_MOVE
 POP AF
 RET
X_SPIN_MOVE:
 PUSH BC
 PUSH DE
X_SPIN_AT:
 LD A,0                         ; (the "o"'s cell 0-3, kept here)
 INC A
 AND 3
 LD (X_SPIN_AT+1),A
 LD D,A
 LD E,4
 LD BC,TVRAM+76
X_SPIN_CELL:
 LD A,D
 OR A
 LD A,'.'
 JR NZ,X_SPIN_PUT
 LD A,'o'
X_SPIN_PUT:
 OUT (C),A
 INC C
 DEC D
 DEC E
 JR NZ,X_SPIN_CELL
 POP DE
 POP BC
 POP AF
 RET

; The stage's name at columns 40-74 of row 0: "Reading" and the #INCLUDE
; file's name (CD_STR: a length byte, the bytes), "Compiling" when it is read
; (or not), "Linking", "Writing SOURCE.MAP", "Finishing" (the output put back,
; ESC R's CRC: chost_done.inc). Each keeps every register.
X_PHASE_READ:
 PUSH HL
 PUSH DE
 LD HL,X_MSG_READING
 LD DE,CD_STR
 JR X_PHASE_SAY
X_PHASE_COMPILE:
 PUSH HL
 PUSH DE
 LD HL,X_MSG_COMPILING
 JR X_PHASE_WORDS
X_PHASE_LINK:
 PUSH HL
 PUSH DE
 LD HL,X_MSG_LINKING
 JR X_PHASE_WORDS
X_PHASE_FINISH:
 PUSH HL
 PUSH DE
 LD HL,X_MSG_FINISHING
 JR X_PHASE_WORDS
X_PHASE_MAP:
 PUSH HL
 PUSH DE
 LD HL,X_MSG_WRITING
X_PHASE_WORDS:
 LD DE,0
X_PHASE_SAY:
 CALL X_PHASE
 POP DE
 POP HL
 RET

; HL = words (0 at the end), DE = a name (length byte + bytes) or 0: at row 0
; from column 40, the rest to column 74 blank. Keeps every register.
X_PHASE:
 PUSH AF
 PUSH BC
 PUSH DE
 PUSH HL
 LD BC,TVRAM+40
X_PHASE_WORD:
 LD A,(HL)
 OR A
 JR Z,X_PHASE_NAME
 CALL X_PHASE_PUT
 INC HL
 JR X_PHASE_WORD
X_PHASE_NAME:
 LD A,D
 OR E
 JR Z,X_PHASE_PAD
 EX DE,HL
 LD D,(HL)                      ; the length
 INC D
X_PHASE_NAMENEXT:
 INC HL
 DEC D
 JR Z,X_PHASE_PAD
 LD A,(HL)
 CALL X_PHASE_PUT
 JR X_PHASE_NAMENEXT
X_PHASE_PAD:
 LD A,' '
 CALL X_PHASE_PUT
 LD A,C
 CP (TVRAM+75) & 0FFH
 JR C,X_PHASE_PAD
 POP HL
 POP DE
 POP BC
 POP AF
 RET
X_PHASE_PUT:                    ; A to the cell at BC, unless past column 74
 PUSH AF
 LD A,C
 CP (TVRAM+75) & 0FFH
 JR NC,X_PHASE_FULL
 POP AF
 OUT (C),A
 INC C
 RET
X_PHASE_FULL:
 POP AF
 RET

; The compile's end (chost_done.inc, chost_failed.inc): row 0 marked, so the
; next K_PRESENT puts the copy's row 0 out again (the marks gone). Keeps
; every register.
X_PHASE_END:
 PUSH AF
 PUSH HL
 XOR A
 CALL K_SCRADDR
 POP HL
 POP AF
 RET

X_MSG_READING: DB "Reading ",0
X_MSG_COMPILING: DB "Compiling",0
X_MSG_LINKING: DB "Linking",0
X_MSG_WRITING: DB "Writing SOURCE.MAP",0
X_MSG_FINISHING: DB "Finishing",0
