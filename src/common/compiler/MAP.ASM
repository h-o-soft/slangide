; Compiler - the map (test C7).
;
; Plain text lines (CR) in PG_MAP from offset 2; the word at offset 0 is
; the length. The same text is written to SOURCE.MAP (the text comes
; from SOURCE.SL). A failure to write the file is only a warning.
;
;   CODE    start end       areas: start and end (end not included)
;   RUNTIME start end
;   WORK    start end       all of WORK, the IY area included
;   WORKS   start end       register works (_BC.._SP) and the runtime's @works
;   IY      start end
;   STACK   start end
;   F addr line name        function (line: where it is defined, hex)
;   V addr size line name   global variable
;   C value line name       CONST
;   R addr name             runtime name used by the code
;   P addr size name        linked runtime piece

C_MAP:
 INCLUDE "host/chost_mapstart.inc"  ; (x1: "Writing SOURCE.MAP")
 CALL K_IDEBLOCK                ; A: the entry and the stack, for a NEX
 LD DE,IDE_PC
 ADD HL,DE
 LD DE,(CV_ORG)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD DE,(CV_STACKTOP)
 LD (HL),E
 INC HL
 LD (HL),D
 LD HL,2
 LD (CV_MAPPOS),HL
 LD HL,C_MAP_TITLE
 CALL C_MAPSTR
 LD HL,C_MAP_CODE
 LD DE,(CV_ORG)
 LD BC,(CV_CODEEND)
 CALL C_MAPAREA
 LD HL,C_MAP_RT
 LD DE,(CV_CODEEND)
 LD BC,(CV_RTEND)
 CALL C_MAPAREA
 LD HL,C_MAP_WORK
 LD DE,(CV_WORK)
 LD BC,(CV_WORKEND)
 CALL C_MAPAREA
 LD HL,C_MAP_WORKS
 LD DE,(CV_WORKSFROM)
 LD BC,(CV_WORKSTO)
 CALL C_MAPAREA
 LD HL,C_MAP_IY
 LD DE,(CV_IYWORK)
 LD BC,(CV_WORKEND)
 CALL C_MAPAREA
 LD DE,(CV_STACKLOW)
 LD BC,(CV_STACKTOP)
 LD HL,C_MAP_STACK
 CALL C_MAPAREA
 ; #MODULEs: M address end page line number
 LD B,0
C_MAP_MOD:
 LD A,B
 LD HL,CV_MODN
 CP (HL)
 JR NC,C_MAP_MODDONE
 CALL C_LMREC
 PUSH BC
 LD A,'M'
 CALL C_MAPCHAR
 CALL C_MAPSPACE
 LD HL,(CV_LMREC+MR_ORG)
 CALL C_MAPHEX
 CALL C_MAPSPACE
 LD HL,(CV_LMREC+MR_END)
 CALL C_MAPHEX
 CALL C_MAPSPACE
 LD HL,(CV_LMREC+MR_PAGE)
 LD H,0
 CALL C_MAPHEX
 CALL C_MAPSPACE
 LD HL,(CV_LMREC+MR_MAINLINE)
 CALL C_MAPHEX
 CALL C_MAPSPACE
 POP BC
 LD A,B
 CALL C_MAPHEX2
 CALL C_MAPCR
 INC B
 JR C_MAP_MOD
C_MAP_MODDONE:
 ; symbols
 LD HL,CD_SYM
C_MAP_SYM:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 JR NC,C_MAP_PIECES
 PUSH HL
 CALL C_MAPSYM
 POP HL
 CALL C_SYMSKIP
 JR C_MAP_SYM
C_MAP_PIECES:
 ; one pass over the library's names: the entry of each linked piece
 LD A,6                         ; entry count is at header +6
 CALL C_SLBHDR
 LD B,D
 LD C,E
 LD A,SH_ENTRIES
 CALL C_SLBHDR
 EX DE,HL
C_MAP_ENTRY:
 LD A,B
 OR C
 JR Z,C_MAP_WRITE
 PUSH BC
 PUSH HL
 INC HL
 INC HL
 CALL C_SLBWORD                 ; string
 PUSH DE
 CALL C_SLBWORD                 ; piece
 PUSH DE
 CALL C_SLBWORD                 ; offset
 CALL C_SLBBYTE                 ; flags
 POP BC                         ; piece
 POP HL                         ; string
 AND 8                          ; an entry
 JR Z,C_MAP_ENTRY_NEXT
 LD A,D
 OR E
 JR NZ,C_MAP_ENTRY_NEXT         ; at the start of its piece
 PUSH HL
 PUSH BC
 CALL C_USEDBIT
 LD B,A
 AND (HL)
 JR Z,C_MAP_ENTRY_NO
 LD A,B
 CPL
 AND (HL)
 LD (HL),A                      ; one name per piece
 POP BC
 POP HL
 CALL C_MAPPIECE
 JR C_MAP_ENTRY_NEXT
C_MAP_ENTRY_NO:
 POP BC
 POP HL
C_MAP_ENTRY_NEXT:
 POP HL
 LD DE,10
 ADD HL,DE
 POP BC
 DEC BC
 JR C_MAP_ENTRY
C_MAP_WRITE:
 ; length at offset 0
 LD E,PG_MAP
 CALL C_WIN
 LD HL,(CV_MAPPOS)
 DEC HL
 DEC HL
 LD (WIN_BASE),HL
 ; the file, unless a file read was named SOURCE.MAP (it could be that one)
 LD A,(CV_MAPSKIP)
 OR A
 JR NZ,C_MAP_FAIL
 INCLUDE "host/chost_mapfile.inc"
C_MAP_FAIL:
 INCLUDE "host/chost_mapwarn.inc"
 LD HL,C_MAP_WARN
 JP K_PUTS
C_MAP_FILE:  DB "SOURCE.MAP",0
C_MAP_WARN:  DB "Warning: SOURCE.MAP was not written.",13,0
C_MAP_TITLE: DB "SLANG map",13,0
C_MAP_CODE:  DB "CODE    ",0
C_MAP_RT:    DB "RUNTIME ",0
C_MAP_WORK:  DB "WORK    ",0
C_MAP_IY:    DB "IY      ",0
C_MAP_WORKS: DB "WORKS   ",0
C_MAP_STACK: DB "STACK   ",0

; HL = label, DE = start, BC = end.
C_MAPAREA:
 PUSH BC
 PUSH DE
 CALL C_MAPSTR
 POP HL
 CALL C_MAPHEX
 CALL C_MAPSPACE
 POP HL
 CALL C_MAPHEX
 JP C_MAPCR

; HL = symbol: one line for the kinds the map shows.
C_MAPSYM:
 CALL C_SYMKIND
 CP SK_FUNC
 LD C,'F'
 JR Z,C_MAPSYM_FUNC
 CP SK_CONST
 LD C,'C'
 JP Z,C_MAPSYM_ADDR
 CP SK_ALIAS                    ; CONST x = #ASM label: its address
 JR Z,C_MAPSYM_ALIAS
 CP SK_ASMLABEL                 ; a #ASM label (not a .local one)
 JR NZ,C_MAPSYM_NOTLABEL
 PUSH HL
 LD DE,S_NAME
 ADD HL,DE
 LD A,(HL)
 POP HL
 CP '.'
 RET Z
 LD C,'L'
 JP C_MAPSYM_ADDR
C_MAPSYM_NOTLABEL:
 CP SK_GVAR
 JP Z,C_MAPSYM_VAR
 CP SK_RUNTIME
 RET NZ
 ; a runtime name the code used: its linked address
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD A,(HL)
 INC HL
 OR (HL)
 POP HL
 RET Z
 PUSH HL
 CALL C_SYMVALUE
 EX DE,HL
 CALL C_PLACEADDR
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 PUSH HL
 LD BC,S_COUNT
 ADD HL,BC
 LD C,(HL)
 INC HL
 LD B,(HL)
 EX DE,HL
 ADD HL,BC
 EX DE,HL
 POP HL
 LD C,'R'
 JR C_MAPSYM_LINE
; HL = variable -> DE = its address, NC; at a runtime name (SF_RTAT): its
; linked address, CF when its piece is not linked (a
; module's use only too). Keeps HL.
C_MAPVARAT:
 CALL C_SYMFLAGS
 AND SF_RTAT
 JR NZ,C_MAPVARAT_RT
 CALL C_SYMVALUE
 OR A
 RET
C_MAPVARAT_RT:
 PUSH HL
 CALL C_SYMVALUE
 EX DE,HL                       ; HL = the runtime name
 CALL C_SYMVALUE                ; DE = its piece
 LD B,D
 LD C,E
 CALL C_ISUSED
 SCF
 JR Z,C_MAPVARAT_END
 CALL C_RTVALUE
 OR A
C_MAPVARAT_END:
 POP HL
 RET

; MACHINE f at an alias of a runtime name (SF_FUNCRT): the
; alias's address. An alias bound to a runtime name (SF_RTBOUND): that
; name's linked address + n. The aliases named "+" (MACHINE f: label + n)
; are not shown.
C_MAPSYM_FUNC:
 CALL C_SYMFLAGS
 AND SF_FUNCRT
 JR Z,C_MAPSYM_ADDR
 PUSH HL
 CALL C_SYMVALUE
 EX DE,HL                       ; HL = the alias
 CALL C_MAPRTALIAS
 POP HL
 JR C_MAPSYM_LINE
C_MAPSYM_ALIAS:
 PUSH HL
 LD DE,S_NAME
 ADD HL,DE
 LD A,(HL)
 POP HL
 CP '+'
 RET Z
 CALL C_SYMFLAGS
 AND SF_RTBOUND
 JR Z,C_MAPSYM_ADDR
 CALL C_MAPRTALIAS
 JR C_MAPSYM_LINE
; HL = an alias bound to a runtime name -> DE = its address. Keeps HL, C.
C_MAPRTALIAS:
 PUSH BC
 PUSH HL
 CALL C_SYMVALUE
 PUSH DE                        ; n
 LD DE,S_COUNT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL                       ; the runtime name (its piece linked:
 CALL C_RTVALUE                 ;  SF_RTROOT)
 POP HL
 ADD HL,DE
 EX DE,HL
 POP HL
 POP BC
 RET
C_MAPSYM_ADDR:
 CALL C_SYMVALUE
C_MAPSYM_LINE:                  ; C = letter, DE = value, HL = symbol
 PUSH HL
 PUSH DE
 LD A,C
 CALL C_MAPCHAR
 CALL C_MAPSPACE
 LD A,C                         ; a FLOAT CONST: A first (AHL, 6 digits)
 CP 'C'
 JR NZ,C_MAPSYM_VALUE
 CALL C_SYMTYPE
 RRA
 JR NC,C_MAPSYM_VALUE
 PUSH HL
 LD DE,S_COUNT
 ADD HL,DE
 LD A,(HL)
 POP HL
 CALL C_MAPHEX2
C_MAPSYM_VALUE:
 POP HL
 CALL C_MAPHEX
 CALL C_MAPSPACE
 POP HL
 LD A,C
 CP 'R'
 JR Z,C_MAPSYM_NAME
C_MAPSYM_DEFLINE:               ; the line it is defined on, for the editor
 PUSH HL
 LD DE,S_LINE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL C_MAPHEX
 CALL C_MAPSPACE
 POP HL
 JR C_MAPSYM_NAME
C_MAPSYM_VAR:
 PUSH HL
 CALL C_MAPVARAT
 JR NC,C_MAPSYM_VAR_IN
 POP HL
 RET
C_MAPSYM_VAR_IN:
 PUSH DE
 LD A,'V'
 CALL C_MAPCHAR
 CALL C_MAPSPACE
 POP HL
 CALL C_MAPHEX
 CALL C_MAPSPACE
 POP HL
 PUSH HL
 CALL C_SYMTYPE                 ; a FLOAT (or FLOAT elements): 3
 OR A
 LD A,'3'
 JR NZ,C_MAPSYM_SIZE
 CALL C_SYMFLAGS
 AND SF_BYTE+SF_EBYTE           ; arrays and pointers: their elements
 LD A,'2'
 JR Z,C_MAPSYM_SIZE
 LD A,'1'
C_MAPSYM_SIZE:
 CALL C_MAPCHAR
 CALL C_MAPSPACE
 POP HL
 JR C_MAPSYM_DEFLINE
C_MAPSYM_NAME:
 LD DE,S_LEN
 ADD HL,DE
 LD B,(HL)
 INC HL
 LD A,(HL)
 DEC HL
 CP '!'                         ; a runtime name: shown without its mark
 JR NZ,C_MAPSYM_CHAR
 INC HL
 DEC B
C_MAPSYM_CHAR:
 INC HL
 LD A,(HL)
 CALL C_MAPCHAR
 DJNZ C_MAPSYM_CHAR
 JP C_MAPCR

; BC = piece, HL = its name (string offset): "P addr size name".
C_MAPPIECE:
 PUSH HL
 PUSH BC
 LD A,'P'
 CALL C_MAPCHAR
 CALL C_MAPSPACE
 POP HL
 PUSH HL
 CALL C_PLACEADDR
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 CALL C_MAPHEX
 CALL C_MAPSPACE
 POP HL
 CALL C_PIECEREC
 CALL C_SLBWORD
 EX DE,HL
 CALL C_MAPHEX
 CALL C_MAPSPACE
 POP HL
 PUSH HL
 LD A,SH_STRINGS
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 CALL C_SLBBYTE
 LD B,A
C_MAPPIECE_CHAR:
 INC HL
 CALL C_SLBBYTE
 CALL C_MAPCHAR
 DJNZ C_MAPPIECE_CHAR
 JP C_MAPCR

; Text output into the map page. Keeps BC, DE, HL.
C_MAPSTR:
 LD A,(HL)
 OR A
 RET Z
 CALL C_MAPCHAR
 INC HL
 JR C_MAPSTR
C_MAPCR:
 LD A,13
 JR C_MAPCHAR
C_MAPSPACE:
 LD A,' '
 INCLUDE "host/chost_map.inc"
; HL = value: 4 hex digits. Keeps BC, DE.
C_MAPHEX:
 LD A,H
 CALL C_MAPHEX2
 LD A,L
C_MAPHEX2:
 PUSH AF
 RRCA
 RRCA
 RRCA
 RRCA
 CALL C_MAPHEX1
 POP AF
C_MAPHEX1:
 AND 0FH
 ADD A,'0'
 CP '9'+1
 JR C,C_MAPCHAR
 ADD A,7
 JR C_MAPCHAR
