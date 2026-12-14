; The MSX-DOS 2 calls the command-line compiler stands on, checked on the
; real DOS (tests/msx/test_msx_emu.py, M6). AILZ80ASM; a COM from 0100H.
;
; PROBE          the mapper support (EXTBIO), one user segment put in page 2,
;                _READ of IN.DAT (16K) into it, _WRITE of it to OUT.DAT,
;                page 2 given back, the PROGRAM item; prints KEY=VALUE lines
; PROBE n        ends with _TERM n (n: 1 to 3 decimal digits), to see what
;                COMMAND2 says for each code
;
; Lines (each ends CR LF): DOS=hhhh (the kernel version, _DOSVER BC),
; SEGS=hh FREE=hh (EXTBIO D=4 E=2: A, C), SEG=hh (ALL_SEG), PG2=hh (GET_P2
; before), READ=hhhh WRITE=hhhh (bytes moved), BACK=hh (GET_P2 after
; PUT_P2 back), PROGRAM=... , END. A step that fails prints ERR=... and
; ends with _TERM 0.

BDOS    EQU 0005H
EXTBIO  EQU 0FFCAH
HOKVLD  EQU 0FB20H

        ORG 0100H
        LD A,(0080H)            ; the command line: a number -> _TERM n
        OR A
        JR Z,PROBE
        LD HL,0081H
        LD DE,0
.skip:  LD A,(HL)
        CP ' '
        JR NZ,.digit
        INC HL
        JR .skip
.digit: LD A,(HL)
        SUB '0'
        JR C,.term
        CP 10
        JR NC,.term
        EX DE,HL                ; DE = DE * 10 + digit
        ADD HL,HL
        LD B,H
        LD C,L
        ADD HL,HL
        ADD HL,HL
        ADD HL,BC
        LD C,A
        LD B,0
        ADD HL,BC
        EX DE,HL
        INC HL
        JR .digit
.term:  LD B,E
        LD C,62H                ; _TERM
        JP BDOS

PROBE:
        LD C,6FH                ; _DOSVER
        CALL BDOS
        PUSH BC
        LD HL,M_DOS
        CALL PUTS
        POP HL
        CALL HEX4
        CALL CRLF

        LD A,(HOKVLD)           ; the extended BIOS
        RRCA
        LD HL,E_NOEXT
        JP NC,FAIL
        XOR A
        LD DE,0402H             ; D = 4 (mapper), E = 2: the support table
        CALL EXTBIO
        LD (TABLE),HL
        PUSH BC
        PUSH AF
        LD HL,M_SEGS
        CALL PUTS
        POP AF
        CALL HEX2
        LD HL,M_FREE
        CALL PUTS
        POP BC
        LD A,C
        CALL HEX2
        CALL CRLF
        LD HL,(TABLE)
        LD A,H
        OR L
        LD HL,E_NOTABLE
        JP Z,FAIL

        LD DE,27H               ; GET_P2: the segment in page 2 now
        CALL SUPPORT
        LD (OLDP2),A
        XOR A                   ; ALL_SEG: a user segment of the primary mapper
        LD B,A
        LD DE,0                 ; (offset 0)
        CALL SUPPORT
        LD HL,E_ALLSEG
        JP C,FAIL
        LD (SEG),A
        PUSH AF
        LD HL,M_SEG
        CALL PUTS
        POP AF
        CALL HEX2
        LD HL,M_P2
        CALL PUTS
        LD A,(OLDP2)
        CALL HEX2
        CALL CRLF

        LD A,(SEG)              ; PUT_P2: the new segment in page 2
        LD DE,24H
        CALL SUPPORT
        LD HL,8000H             ; fill it with E5H, so a read that does
        LD DE,8001H             ; nothing shows
        LD BC,3FFFH
        LD (HL),0E5H
        LDIR

        LD DE,N_IN              ; _OPEN IN.DAT, read only
        LD A,1
        LD C,43H
        CALL BDOS
        LD HL,E_OPEN
        OR A
        JP NZ,FAILBACK
        LD A,B
        LD (HANDLE),A
        LD DE,8000H             ; _READ 16K into page 2
        LD HL,4000H
        LD C,48H
        CALL BDOS
        LD (MOVED),HL
        PUSH AF
        LD A,(HANDLE)
        LD B,A
        LD C,45H                ; _CLOSE
        CALL BDOS
        POP AF
        LD HL,E_READ
        OR A
        JP NZ,FAILBACK

        LD DE,N_OUT             ; _CREATE OUT.DAT
        XOR A
        LD B,A
        LD C,44H
        CALL BDOS
        LD HL,E_CREATE
        OR A
        JP NZ,FAILBACK
        LD A,B
        LD (HANDLE),A
        LD DE,8000H             ; _WRITE 16K from page 2
        LD HL,4000H
        LD C,49H
        CALL BDOS
        LD (WRITTEN),HL
        PUSH AF
        LD A,(HANDLE)
        LD B,A
        LD C,45H
        CALL BDOS
        POP AF
        LD HL,E_WRITE
        OR A
        JP NZ,FAILBACK

        CALL GIVEBACK
        LD HL,M_READ
        CALL PUTS
        LD HL,(MOVED)
        CALL HEX4
        LD HL,M_WRITE
        CALL PUTS
        LD HL,(WRITTEN)
        CALL HEX4
        CALL CRLF
        LD HL,M_BACK
        CALL PUTS
        LD DE,27H               ; GET_P2 again
        CALL SUPPORT
        CALL HEX2
        CALL CRLF

        LD HL,N_PROGRAM         ; _GENV PROGRAM
        LD DE,BUFFER
        LD B,80
        LD C,6BH
        CALL BDOS
        LD HL,E_GENV
        OR A
        JP NZ,FAIL
        LD HL,M_PROGRAM
        CALL PUTS
        LD HL,BUFFER
        CALL PUTS
        CALL CRLF
        LD HL,M_END
        CALL PUTS
        CALL CRLF
        LD B,0
        LD C,62H
        JP BDOS

; page 2 back as it was, the segment given back
GIVEBACK:
        LD A,(OLDP2)
        LD DE,24H               ; PUT_P2
        CALL SUPPORT
        LD A,(SEG)
        LD B,0
        LD DE,03H               ; FRE_SEG
        JP SUPPORT

FAILBACK:
        PUSH HL
        CALL GIVEBACK
        POP HL
FAIL:   PUSH HL
        LD HL,M_ERR
        CALL PUTS
        POP HL
        CALL PUTS
        CALL CRLF
        LD B,0
        LD C,62H
        JP BDOS

; CALL the support routine at (TABLE) + DE; A, B in, A, B, F out
SUPPORT:
        LD HL,(TABLE)
        ADD HL,DE
        JP (HL)

PUTS:   LD A,(HL)               ; HL = NUL-terminated
        OR A
        RET Z
        PUSH HL
        LD E,A
        LD C,02H
        CALL BDOS
        POP HL
        INC HL
        JR PUTS
CRLF:   LD HL,M_CRLF
        JR PUTS
HEX4:   LD A,H
        PUSH HL
        CALL HEX2
        POP HL
        LD A,L
HEX2:   PUSH AF
        RRCA
        RRCA
        RRCA
        RRCA
        CALL HEX1
        POP AF
HEX1:   AND 0FH
        ADD A,'0'
        CP '9'+1
        JR C,.out
        ADD A,7
.out:   PUSH HL
        LD E,A
        LD C,02H
        CALL BDOS
        POP HL
        RET

M_DOS:      DB "DOS=",0
M_SEGS:     DB "SEGS=",0
M_FREE:     DB " FREE=",0
M_SEG:      DB "SEG=",0
M_P2:       DB " PG2=",0
M_READ:     DB "READ=",0
M_WRITE:    DB " WRITE=",0
M_BACK:     DB "BACK=",0
M_PROGRAM:  DB "PROGRAM=",0
M_END:      DB "END",0
M_ERR:      DB "ERR=",0
M_CRLF:     DB 13,10,0
E_NOEXT:    DB "NOEXTBIO",0
E_NOTABLE:  DB "NOTABLE",0
E_ALLSEG:   DB "ALLSEG",0
E_OPEN:     DB "OPEN",0
E_READ:     DB "READ",0
E_CREATE:   DB "CREATE",0
E_WRITE:    DB "WRITE",0
E_GENV:     DB "GENV",0
N_IN:       DB "IN.DAT",0
N_OUT:      DB "OUT.DAT",0
N_PROGRAM:  DB "PROGRAM",0
TABLE:      DW 0
OLDP2:      DB 0
SEG:        DB 0
HANDLE:     DB 0
MOVED:      DW 0
WRITTEN:    DW 0
BUFFER:     DS 81
