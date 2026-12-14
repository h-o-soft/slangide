; msx kernel - the console: what the compiler prints goes to DOS's standard
; output (handle 1, so SLANG HOGE > LOG keeps it). 13 is CR LF. Nothing is
; read from the keyboard: a command-line compile never waits.

; A = character. Keeps BC, DE, HL, IX, IY.
K_PUTC:
 PUSH HL
 PUSH DE
 PUSH BC
 CP 13
 JR NZ,K_PUTC_ONE
 CALL K_PUTC_RAW
 LD A,10
K_PUTC_ONE:
 CALL K_PUTC_RAW
 POP BC
 POP DE
 POP HL
 RET
K_PUTC_RAW:
 LD (K_CHAR),A
 LD B,1
 LD DE,K_CHAR
 LD HL,1
 LD C,49H                       ; _WRITE
 JP K_DOS

; HL = NUL-terminated string. Keeps BC, DE, IX, IY.
K_PUTS:
 LD A,(HL)
 OR A
 RET Z
 CALL K_PUTC
 INC HL
 JR K_PUTS

; HL = number: in decimal. Keeps BC, DE, IX, IY.
K_PUTDEC:
 PUSH BC
 PUSH DE
 PUSH HL
 LD B,0                         ; digits put yet (no leading 0)
 LD DE,10000
 CALL K_PUTDEC_DIGIT
 LD DE,1000
 CALL K_PUTDEC_DIGIT
 LD DE,100
 CALL K_PUTDEC_DIGIT
 LD DE,10
 CALL K_PUTDEC_DIGIT
 LD A,L
 ADD A,'0'
 CALL K_PUTC
 POP HL
 POP DE
 POP BC
 RET
K_PUTDEC_DIGIT:
 LD A,'0'-1
K_PUTDEC_SUB:
 INC A
 OR A
 SBC HL,DE
 JR NC,K_PUTDEC_SUB
 ADD HL,DE
 CP '0'
 JR NZ,K_PUTDEC_PUT
 INC B
 DEC B
 RET Z                          ; a leading 0
K_PUTDEC_PUT:
 INC B
 JP K_PUTC

; HL = number: 4 hexadecimal digits. A: 2. Keep BC, DE, HL, IX, IY.
K_PUTHEX4:
 LD A,H
 CALL K_PUTHEX2
 LD A,L
K_PUTHEX2:
 PUSH AF
 RRCA
 RRCA
 RRCA
 RRCA
 CALL K_PUTHEX1
 POP AF
K_PUTHEX1:
 AND 0FH
 ADD A,'0'
 CP '9'+1
 JP C,K_PUTC
 ADD A,7
 JP K_PUTC

; Nothing to clear: the user's screen is theirs.
K_CLS:
 RET

; Never waits: A = 0 (no key).
K_GETKEY:
 XOR A
 RET

; BDOS (C = function), IX and IY kept.
K_DOS:
 PUSH IX
 PUSH IY
 CALL BDOS
 POP IY
 POP IX
 RET

K_CHAR: DB 0
