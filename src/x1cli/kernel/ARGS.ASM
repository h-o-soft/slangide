; x1cli kernel - the command line: SLANG [/M] NAME[.EXT] (the msx host's,
; with LSX-Dodgers' 8.3 in the message)
;
; A_SRC   the source as given, .SL added when it has no extension
; A_DIR   its folder as given (the drive and path before the name; "" for
;         the current folder): the kernel makes it the compiler's current
;         folder (START.ASM S_PLACES: K_CWDDRV, K_CWD), where its names start
; A_OUT   NAME.COM, A_MAPBASE NAME.MAP without A_DIR (K_FOPEN adds it),
;         A_COMBASE NAME.COM without A_DIR (the files read are compared
;         with it: KERNEL.ASM C_FOPEN)
; A source whose extension is COM or MAP is refused before anything is
; opened: NAME.COM (and NAME.MAP) are made from the source's name, and must
; never be the source. So is a name, or a folder in it, not 8.3 (A_CHECK83):
; LSX-Dodgers' FCB takes 8 + 3 and the kernel's F_NAME refuses more, but a
; name refused there would only say "not found" (as MSX-DOS, which would cut
; it off and open another file: SLANG MSXSPDRV2 compiled MSXSPDRV.SL). A
; name longer than A_NAME_MAX is refused as it is copied (A_USAGE), never cut
; off.

A_NAME_MAX      EQU 63

A_PARSE:
 LD HL,CMDLINE
 LD B,(HL)                      ; the length
 INC HL
A_PARSE_NEXT:
 CALL A_SKIP
 JR Z,A_PARSE_DONE
 CP '/'
 JR NZ,A_PARSE_NAME
 INC HL                         ; /M (or /m)
 DEC B
 JP Z,A_USAGE
 LD A,(HL)
 AND 0DFH
 CP 'M'
 JP NZ,A_USAGE
 LD (A_MAPWANT),A
 INC HL
 DEC B
 JR Z,A_PARSE_DONE
 LD A,(HL)
 CP ' '+1
 JP NC,A_USAGE                  ; (/MX)
 JR A_PARSE_NEXT
A_PARSE_NAME:
 LD A,(A_SRC)
 OR A
 JP NZ,A_USAGE                  ; a second name
 LD DE,A_SRC
 LD C,0
A_PARSE_CHAR:
 LD A,(HL)
 CP ' '+1
 JR C,A_PARSE_END
 LD (DE),A
 INC DE
 INC C
 LD A,C
 CP A_NAME_MAX+1
 JP NC,A_USAGE                  ; too long
 INC HL
 DJNZ A_PARSE_CHAR
A_PARSE_END:
 XOR A
 LD (DE),A
 LD A,B
 OR A
 JR NZ,A_PARSE_NEXT
A_PARSE_DONE:
 LD A,(A_SRC)
 OR A
 JP Z,A_USAGE
 LD HL,A_SRC                    ; DE = the name's start: after the last "\", "/", ":"
 LD D,H
 LD E,L
A_SPLIT:
 LD A,(HL)
 OR A
 JR Z,A_SPLIT_END
 INC HL
 CP 05CH
 JR Z,A_SPLIT_DIR
 CP '/'
 JR Z,A_SPLIT_DIR
 CP ':'
 JR NZ,A_SPLIT
A_SPLIT_DIR:
 LD D,H
 LD E,L
 JR A_SPLIT
A_SPLIT_END:
 LD (A_START),DE
 EX DE,HL                       ; A_DIR: A_SRC up to the name's start
 LD BC,A_SRC
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 LD HL,A_SRC
 LD DE,A_DIR
 CALL A_COPY
 XOR A
 LD (DE),A
 LD HL,(A_START)                ; DE = the name's last dot (0: none)
 LD DE,0
A_FINDDOT:
 LD A,(HL)
 OR A
 JR Z,A_FINDDOT_END
 CP '.'
 JR NZ,A_FINDDOT_NEXT
 LD D,H
 LD E,L
A_FINDDOT_NEXT:
 INC HL
 JR A_FINDDOT
A_FINDDOT_END:                  ; HL = the end (its NUL)
 LD A,D
 OR E
 JR NZ,A_HAVE_EXT
 LD D,H                         ; none: .SL added (A_SRC has room)
 LD E,L
 PUSH DE
 LD HL,A_SL
 LD BC,4
 LDIR
 POP DE
A_HAVE_EXT:
 LD (A_DOT),DE
 LD HL,A_SRC                    ; every part 8.3 (.SL added)
 CALL A_CHECK83
 JP C,A_NOT83
 EX DE,HL                       ; the extension: COM or MAP refused
 INC HL
 LD DE,A_EXTCOM
 CALL A_SAMEEXT
 JP Z,A_REFUSE
 LD DE,A_EXTMAP
 CALL A_SAMEEXT
 JP Z,A_REFUSE
 LD HL,(A_DOT)                  ; A_OUT: A_SRC up to the dot, .COM
 LD BC,A_SRC
 OR A
 SBC HL,BC
 LD B,H
 LD C,L
 LD HL,A_SRC
 LD DE,A_OUT
 CALL A_COPY
 LD HL,A_DOTCOM
 LD BC,5
 LDIR
 LD HL,(A_DOT)                  ; A_MAPBASE: the name's start to the dot, .MAP
 LD DE,(A_START)
 OR A
 SBC HL,DE
 LD B,H
 LD C,L
 EX DE,HL
 LD DE,A_MAPBASE
 CALL A_COPY
 LD HL,A_DOTMAP
 LD BC,5
 LDIR
 LD HL,(A_DOT)                  ; A_COMBASE: the same, .COM
 LD DE,(A_START)
 OR A
 SBC HL,DE
 LD B,H
 LD C,L
 EX DE,HL
 LD DE,A_COMBASE
 CALL A_COPY
 LD HL,A_DOTCOM
 LD BC,5
 LDIR
 RET

; HL -> DE, BC bytes (none when BC is 0). DE past them.
A_COPY:
 LD A,B
 OR C
 RET Z
 LDIR
 RET
A_REFUSE:
 LD HL,A_MSG_SOURCE
 JP K_FAIL
A_NOT83:
 LD HL,A_MSG_NOT83
 CALL K_PUTS
 LD HL,A_SRC
 CALL K_PUTS
 LD HL,A_MSG_EOL
 JP K_FAIL

; HL = a name (NUL at its end) -> NC: each of its parts (between "\", "/"
; and ":") is 8.3 (1-8 characters, at most one ".", 0-3 after it), "." or
; "..", or empty (a root, after a drive); a part before ":" is one
; character (a drive). CF: not. Keeps BC, DE, HL.
A_CHECK83:
 PUSH BC
 PUSH DE
 PUSH HL
A_C83_PART:
 LD BC,0                        ; B = the characters before a dot, C = after
 LD DE,0                        ; D = the dots, E = all the part's characters
A_C83_CHAR:
 LD A,(HL)
 OR A
 JR Z,A_C83_END
 CP 05CH
 JR Z,A_C83_END
 CP '/'
 JR Z,A_C83_END
 CP ':'
 JR Z,A_C83_DRIVE
 INC E
 INC HL
 CP '.'
 JR Z,A_C83_DOT
 LD A,D
 OR A
 JR NZ,A_C83_EXT
 INC B
 JR A_C83_CHAR
A_C83_EXT:
 INC C
 JR A_C83_CHAR
A_C83_DOT:
 INC D
 JR A_C83_CHAR
A_C83_DRIVE:
 DEC E
 JR NZ,A_C83_BAD                ; (not one character)
 INC HL
 JR A_C83_PART
A_C83_END:
 LD A,E
 OR A
 JR Z,A_C83_NEXT                ; empty
 LD A,B
 OR A
 JR NZ,A_C83_NAME
 OR C                           ; no name before a dot: "." or ".." only
 JR NZ,A_C83_BAD
 LD A,D
 CP 3
 JR NC,A_C83_BAD
 JR A_C83_NEXT
A_C83_NAME:
 CP 9
 JR NC,A_C83_BAD
 LD A,D
 CP 2
 JR NC,A_C83_BAD
 LD A,C
 CP 4
 JR NC,A_C83_BAD
A_C83_NEXT:
 LD A,(HL)
 INC HL
 OR A                           ; (NC)
 JR NZ,A_C83_PART
 POP HL
 POP DE
 POP BC
 RET
A_C83_BAD:
 POP HL
 POP DE
 POP BC
 SCF
 RET
A_USAGE:
 LD HL,A_MSG_USAGE
 JP K_FAIL

; HL = an extension (NUL-terminated), DE = 3 capital letters -> Z: the same.
A_SAMEEXT:
 PUSH HL
 LD B,3
A_SAMEEXT_CHAR:
 LD A,(HL)
 AND 0DFH
 EX DE,HL
 CP (HL)
 EX DE,HL
 JR NZ,A_SAMEEXT_END
 INC HL
 INC DE
 DJNZ A_SAMEEXT_CHAR
 LD A,(HL)                      ; and nothing after
 OR A
A_SAMEEXT_END:
 POP HL
 RET

; HL = the command line, B = what is left of it -> the next character not a
; space (A, HL at it), NZ; Z: nothing left.
A_SKIP:
 LD A,B
 OR A
 RET Z
 LD A,(HL)
 CP ' '+1
 JR NC,A_SKIP_FOUND
 INC HL
 DEC B
 JR A_SKIP
A_SKIP_FOUND:
 OR A                           ; (NZ: A is not 0)
 RET

A_SL:        DB ".SL",0
A_DOTCOM:    DB ".COM",0
A_DOTMAP:    DB ".MAP",0
A_EXTCOM:    DB "COM"
A_EXTMAP:    DB "MAP"
A_MAPWANT:   DB 0               ; not 0: /M
A_DOT:       DW 0
A_START:     DW 0
A_SRC           EQU K_LOW+0400H
A_DIR           EQU A_SRC+A_NAME_MAX+5
A_OUT           EQU A_DIR+A_NAME_MAX+1
A_MAPBASE       EQU A_OUT+A_NAME_MAX+5  ; (IDE_MAPNAME's 64 bytes)
A_COMBASE       EQU A_MAPBASE+64
A_MSG_USAGE:  DB "SLANG [/M] NAME[.SL]: NAME.COM from NAME.SL (/M: NAME.MAP too).",13,0
A_MSG_SOURCE: DB "SLANG: the source must not be a .COM or .MAP file.",13,0
A_MSG_NOT83:  DB "SLANG: not an 8.3 name: ",0
A_MSG_EOL:    DB 13,0
