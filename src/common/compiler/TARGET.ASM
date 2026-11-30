; Compiler - the target (docs/compiler.md, targets/targets.json).
;
; In the back end (PG_COMP2), called by C_MAIN before the prescan. The
; target is this host's first row of targets.inc, or the row named by a
; "// target: name" line (spaces after "//" and ":" as you like) among the
; lines the text starts with: lines that
; begin with "//" and empty lines. Its row gives ORG, WORK, the IY area,
; __STACKTOP, the #IF values ENV_TYPE and OS_TYPE, the limit of the code
; and the features.

 INCLUDE "targets.inc"

C_TARGET:
 CALL C_SELECTSRC               ; the text (C_TEXTCHAR)
 LD HL,C_TARGETS - TG_SIZE      ; the host's first row
C_TARGET_DEFAULT:
 LD DE,TG_SIZE
 ADD HL,DE
 PUSH HL
 LD DE,TG_HOST
 ADD HL,DE
 LD A,(HL)
 POP HL
 OR A
 JR Z,C_TARGET_DEFAULT
 CALL C_TG_SET
 LD HL,0                        ; the head of the text, line 1
 LD (CV_TEXTPOS),HL
 INC HL
 LD (CV_LINENO),HL
 XOR A
 LD (CV_TGSEEN),A
C_TG_LINE:
 LD HL,(CV_TEXTPOS)
 CALL C_TG_CHAR
 RET C                          ; the end of the text
 CP 13
 JP Z,C_TG_NEXT
 CP 10
 JP Z,C_TG_NEXT
 CP '/'
 RET NZ                         ; the head of the text ends here
 INC HL
 CALL C_TG_CHAR
 RET C
 CP '/'
 RET NZ
 INC HL
 CALL C_TG_SPACES
 LD DE,C_TG_WORD                ; "target:" (the word in any case)
C_TG_WORDCMP:
 LD A,(DE)
 OR A
 JR Z,C_TG_NAME
 CALL C_TG_CHAR
 JP C,C_TG_NEXT
 CALL C_TG_LOWER
 EX DE,HL
 CP (HL)
 EX DE,HL
 JP NZ,C_TG_NEXT                ; another comment
 INC HL
 INC DE
 JR C_TG_WORDCMP
C_TG_NAME:                      ; the name into CD_NAME: length, characters
 CALL C_TG_SPACES
 LD DE,CD_NAME+1
 LD B,0
C_TG_NAMECH:
 CALL C_TG_CHAR
 JR C,C_TG_NAMEEND
 CALL C_TG_LOWER
 CP '_'
 JR Z,C_TG_NAMEOK
 CP '0'
 JR C,C_TG_NAMEEND
 CP '9'+1
 JR C,C_TG_NAMEOK
 CP 'a'
 JR C,C_TG_NAMEEND
 CP 'z'+1
 JR NC,C_TG_NAMEEND
C_TG_NAMEOK:
 LD (DE),A
 INC DE
 INC HL
 INC B
 LD A,B
 CP 16
 JP NC,C_TG_UNKNOWN             ; longer than any name
 JR C_TG_NAMECH
C_TG_NAMEEND:
 LD A,B
 LD (CD_NAME),A
 CALL C_TG_SPACES               ; then only spaces to the line's end
 CALL C_TG_CHAR
 JP C,C_TG_FIND
 CP 13
 JP Z,C_TG_FIND
 CP 10
 JP NZ,C_TG_UNKNOWN
C_TG_FIND:
 LD A,(CV_TGSEEN)
 OR A
 LD HL,C_TG_MSGTWO
 JP NZ,C_TG_ERROR
 INC A
 LD (CV_TGSEEN),A
 LD HL,C_TARGETS
C_TG_ROW:
 LD A,(HL)
 OR A
 JP Z,C_TG_UNKNOWN              ; the end of the table
 LD A,(CD_NAME)
 CP (HL)
 JR NZ,C_TG_ROWNEXT
 PUSH HL
 LD B,A
 LD DE,CD_NAME+1
 INC HL
C_TG_ROWCMP:
 LD A,(DE)
 CP (HL)
 JR NZ,C_TG_ROWDIFF
 INC DE
 INC HL
 DJNZ C_TG_ROWCMP
 POP HL
 PUSH HL
 LD DE,TG_HOST
 ADD HL,DE
 LD A,(HL)
 POP HL
 OR A
 LD DE,C_TG_MSGHOST
 EX DE,HL
 JP Z,C_TG_ERROR
 EX DE,HL
 CALL C_TG_SET
 JP C_TG_NEXT
C_TG_ROWDIFF:
 POP HL
C_TG_ROWNEXT:
 LD DE,TG_SIZE
 ADD HL,DE
 JR C_TG_ROW
C_TG_UNKNOWN:
 LD HL,C_TG_MSGNAME
 JP C_TG_ERROR

; To the next line (CR, LF or CR LF ends one).
C_TG_NEXT:
 LD HL,(CV_TEXTPOS)
C_TG_NEXTCH:
 CALL C_TG_CHAR
 RET C
 INC HL
 CP 13
 JR Z,C_TG_CR
 CP 10
 JR NZ,C_TG_NEXTCH
 JR C_TG_NEWLINE
C_TG_CR:
 CALL C_TG_CHAR
 JR C,C_TG_NEWLINE
 CP 10
 JR NZ,C_TG_NEWLINE
 INC HL
C_TG_NEWLINE:
 LD (CV_TEXTPOS),HL
 LD HL,(CV_LINENO)
 INC HL
 LD (CV_LINENO),HL
 JP C_TG_LINE

; HL = text offset -> A = its character; CF at the end of the text. Keeps
; BC, DE, HL.
C_TG_CHAR:
 PUSH DE
 LD DE,(CV_TEXTLEN)
 OR A
 SBC HL,DE
 ADD HL,DE
 POP DE
 CCF
 RET C
 CALL C_TEXTCHAR
 SCF
 CCF
 RET

; Skip spaces and tabs at HL.
C_TG_SPACES:
 CALL C_TG_CHAR
 RET C
 CP ' '
 JR Z,C_TG_SPACE
 CP 9
 RET NZ
C_TG_SPACE:
 INC HL
 JR C_TG_SPACES

; A -> lower case (letters only).
C_TG_LOWER:
 CP 'A'
 RET C
 CP 'Z'+1
 RET NC
 OR 020H
 RET

; HL = row: the target's values.
C_TG_SET:
 LD (CV_TGROW),HL
 LD DE,TG_ORG
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 INC HL
 LD (CV_ORG),DE
 LD (CV_PC),DE
 LD (CV_TGMIN),DE
 LD DE,CV_TGLIMIT
 LD BC,2
 LDIR
 LD DE,CV_WORK
 LD C,2
 LDIR
 LD DE,CV_IYSIZE
 LD C,2
 LDIR
 LD DE,CV_STACKTOP
 LD C,2
 LDIR
 LD DE,CV_ENVTYPE               ; ENV_TYPE, OS_TYPE (CV_OSTYPE follows)
 LD C,4
 LDIR
 LD A,(HL)
 LD (CV_TGFEAT),A
 RET

; HL = message: "Line n: message" for the line read, counted as an error.
C_TG_ERROR:
 PUSH HL
 LD A,(CV_ERRORS)               ; the first error: its line for the editor
 OR A
 JR NZ,C_TG_ERRHEAD
 LD DE,(CV_LINENO)
 CALL K_IDEBLOCK
 LD BC,IDE_ERRLINE
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
C_TG_ERRHEAD:
 CALL C_LINEHEAD
 POP HL
 CALL K_PUTS
 PUSH BC
 JP C_REPORT_CR                 ; CR, the count; returns to our caller

C_TG_WORD:      DB "target:",0
C_TG_MSGNAME:   DB "// target: no such target",0
C_TG_MSGHOST:   DB "// target: not for this IDE",0
C_TG_MSGTWO:    DB "Two // target: lines",0
