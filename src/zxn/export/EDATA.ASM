; Editor - data files in the user's pages (//#PAGE, docs/data.md).
;
; A line of the text that begins with "//#PAGE n NAME" (a comment to the
; compilers) puts the file NAME into the 8K page n (30-55) from its start,
; on into the next pages. Before R, C and W the files are read again
; (E_DATALOAD); EXTEND W puts the 16K banks they touch into the NEX
; (E_WRITENEX). Each page goes through PG_DATA, then to the page (PG_RAW,
; set by K_SETRAW); the half of a bank no file wrote is made 0.

E_DATAMAX       EQU 16
E_DATAREC       EQU 36              ; page, name (up to 34 + NUL)

; Read the //#PAGE lines and their files. CF (message set) when a line or a
; file is wrong; nothing goes to the compiler then.
E_DATALOAD:
 CALL E_DATALIST
 RET C
 LD HL,E_DATAPAGES              ; pages and banks: none yet
 LD B,6
E_DATALOAD_CLEAR:
 LD (HL),0
 INC HL
 DJNZ E_DATALOAD_CLEAR
 LD A,(E_DATAN)
 OR A
 RET Z
 LD B,A
 LD IX,E_DATATAB
E_DATALOAD_FILE:
 PUSH BC
 PUSH IX
 CALL E_DATAFILE
 POP IX
 POP BC
 RET C
 LD DE,E_DATAREC
 ADD IX,DE
 DJNZ E_DATALOAD_FILE
 ; each bank a file wrote goes to a NEX; its other half is made 0
 LD C,PG_USER_FIRST
E_DATALOAD_HALF:
 LD A,C
 CALL E_DATABIT
 AND (HL)
 JR Z,E_DATALOAD_NEXT
 LD A,C                         ; the bank's bit
 SRL A
 SUB PG_USER_FIRST/2
 LD HL,E_DATABANKS
 CP 8
 JR C,E_DATALOAD_BANK
 SUB 8
 INC HL
E_DATALOAD_BANK:
 LD B,A
 LD A,1
 INC B
 DEC B
 JR Z,E_DATALOAD_BANKSET
E_DATALOAD_SHIFT:
 ADD A,A
 DJNZ E_DATALOAD_SHIFT
E_DATALOAD_BANKSET:
 OR (HL)
 LD (HL),A
 LD A,C                         ; the other half
 XOR 1
 LD E,A
 CALL E_DATABIT
 AND (HL)
 JR NZ,E_DATALOAD_NEXT
 PUSH BC
 CALL K_SETRAW
 LD E,PG_RAW
 XOR A
 CALL K_PAGEFILL
 POP BC
E_DATALOAD_NEXT:
 INC C
 LD A,C
 CP PG_USER_LAST+1
 JR NZ,E_DATALOAD_HALF
 OR A
 RET

; A = page (30..61) -> HL = its byte in E_DATAPAGES, A = its bit. Keeps BC, DE.
E_DATABIT:
 SUB PG_USER_FIRST
 PUSH BC
 LD B,A
 RRCA
 RRCA
 RRCA
 AND 3
 LD HL,E_DATAPAGES
 ADD A,L
 LD L,A
 JR NC,E_DATABIT_HI
 INC H
E_DATABIT_HI:
 LD A,B
 AND 7
 LD B,A
 LD A,1
 JR Z,E_DATABIT_DONE
E_DATABIT_SHIFT:
 ADD A,A
 DJNZ E_DATABIT_SHIFT
E_DATABIT_DONE:
 POP BC
 RET

; IX = a record: its file into its pages. CF (message set) on failure.
E_DATAFILE:
 LD (E_DATACUR),IX
 LD A,(IX+0)
 LD (E_DATAPG),A
 PUSH IX
 POP HL
 INC HL
 LD B,FA_READ
 CALL K_FOPEN
 LD HL,E_MSG_DREAD
 JR C,E_DATAFILE_MSG
 LD (E_DATAH),A
E_DATAFILE_CHUNK:
 LD E,PG_DATA                   ; up to 8K into PG_DATA (the rest 0)
 XOR A
 CALL K_PAGEFILL
 LD A,(E_DATAH)
 LD E,PG_DATA
 LD HL,0
 LD BC,02000H
 CALL K_FREAD
 LD HL,E_MSG_DREAD
 JR C,E_DATAFILE_CLOSE
 LD A,B
 OR C
 JR Z,E_DATAFILE_DONE           ; the end of the file
 PUSH BC
 LD A,(E_DATAPG)
 CP PG_USER_LAST+1
 LD HL,E_MSG_DLONG
 JR NC,E_DATAFILE_POPCLOSE
 CALL E_DATABIT
 LD C,A
 AND (HL)
 LD DE,E_MSG_DOVER
 JR NZ,E_DATAFILE_POPDE
 LD A,(HL)
 OR C
 LD (HL),A
 LD A,(E_DATAPG)                ; PG_DATA -> the page
 LD E,A
 CALL K_SETRAW
 LD E,PG_DATA
 CALL E_MAP6
 LD A,0FFH                      ; PG_RAW may be another page now
 LD (E_WIN7),A
 LD E,PG_RAW
 CALL E_MAP7
 LD HL,TWIN6_BASE
 LD DE,WIN_BASE
 LD BC,02000H
 LDIR
 LD HL,E_DATAPG
 INC (HL)
 POP BC
 LD A,B                         ; a whole 8K: perhaps more
 CP 020H
 JR NC,E_DATAFILE_CHUNK
E_DATAFILE_DONE:
 LD A,(E_DATAH)
 CALL K_FCLOSE
 OR A
 RET
E_DATAFILE_POPDE:
 EX DE,HL
E_DATAFILE_POPCLOSE:
 POP BC
E_DATAFILE_CLOSE:
 PUSH HL
 LD A,(E_DATAH)
 CALL K_FCLOSE
 POP HL
E_DATAFILE_MSG:                 ; "Data file NAME: ..."
 PUSH HL
 LD HL,E_MSG_DFILE
 CALL E_SETMSG
 LD HL,(E_DATACUR)
 INC HL
 CALL E_APPENDMSG
 POP HL
 CALL E_APPENDMSG
 SCF
 RET

; The //#PAGE lines of the text -> E_DATATAB, E_DATAN. CF (message set)
; when one is not "//#PAGE page name" with a page 30-55.
E_DATALIST:
 XOR A
 LD (E_DATAN),A
 LD HL,1
 LD (E_DATALN),HL
 LD HL,0                        ; text position: a line's start
E_DATALIST_LINE:
 PUSH HL
 LD DE,E_DATATAG
 LD B,7
E_DATALIST_TAG:
 CALL E_ISEOL
 JR Z,E_DATALIST_SKIP
 LD C,A
 LD A,(DE)
 CP C
 JR NZ,E_DATALIST_SKIP
 INC HL
 INC DE
 DJNZ E_DATALIST_TAG
 CALL E_DATASPACES              ; "//#PAGE " page
 JP C,E_DATALIST_BAD
 CALL E_DATANUM
 JP C,E_DATALIST_BAD
 LD A,E
 CP PG_USER_FIRST
 JP C,E_DATALIST_BAD
 CP PG_USER_LAST+1
 JP NC,E_DATALIST_BAD
 LD C,E
 CALL E_DATASPACES              ; " " name
 JP C,E_DATALIST_BAD
 LD A,(E_DATAN)
 CP E_DATAMAX
 JR NC,E_DATALIST_MANY
 PUSH HL                        ; the record: E_DATATAB + 36 * n
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE                      ; 36 * n
 LD DE,E_DATATAB
 ADD HL,DE
 LD (HL),C
 INC HL
 EX DE,HL
 POP HL
 LD B,E_NAMEMAX+1
E_DATALIST_NAME:
 CALL E_ISEOL
 JR Z,E_DATALIST_NAMEEND
 CP ' '
 JR Z,E_DATALIST_NAMEEND
 CP '/'                         ; a name only (in the edited file's folder):
 JP Z,E_DATALIST_BAD            ; no path can then be another name for
 CP 05CH                        ; NAME.TMP or NAME.BAK
 JP Z,E_DATALIST_BAD
 CP ':'
 JP Z,E_DATALIST_BAD
 LD (DE),A
 INC HL
 INC DE
 DJNZ E_DATALIST_NAME
 JP E_DATALIST_BAD              ; too long
E_DATALIST_NAMEEND:
 XOR A
 LD (DE),A
 LD A,B
 CP E_NAMEMAX+1
 JP Z,E_DATALIST_BAD            ; no name
E_DATALIST_TRAIL:               ; then only spaces to the line's end
 CALL E_ISEOL
 JR Z,E_DATALIST_OK
 CP ' '
 JP NZ,E_DATALIST_BAD
 INC HL
 JR E_DATALIST_TRAIL
E_DATALIST_OK:
 LD HL,E_DATAN
 INC (HL)
E_DATALIST_SKIP:
 POP HL
 CALL E_NEXTLINE
 JR C,E_DATALIST_END
 PUSH HL
 LD HL,(E_DATALN)
 INC HL
 LD (E_DATALN),HL
 POP HL
 JP E_DATALIST_LINE
E_DATALIST_END:
 OR A
 RET
E_DATALIST_MANY:
 POP HL
 LD HL,E_MSG_DMANY
 CALL E_SETMSG
 SCF
 RET
E_DATALIST_BAD:
 POP HL
 LD HL,E_MSG_DLINE
 CALL E_SETMSG
 LD HL,(E_DATALN)
 CALL E_APPENDDEC
 LD HL,E_MSG_DFORM
 CALL E_APPENDMSG
 SCF
 RET

; HL at one space or more -> past them. CF when there is none.
E_DATASPACES:
 CALL E_ISEOL
 JR Z,E_DATASPACES_NONE
 CP ' '
 JR NZ,E_DATASPACES_NONE
E_DATASPACES_NEXT:
 INC HL
 CALL E_ISEOL
 JR Z,E_DATASPACES_OK
 CP ' '
 JR Z,E_DATASPACES_NEXT
E_DATASPACES_OK:
 OR A
 RET
E_DATASPACES_NONE:
 SCF
 RET

; HL at decimal digits -> E = the number (up to 255), HL past them. CF
; when there are none or it is larger.
E_DATANUM:
 LD E,0
 LD C,0
E_DATANUM_NEXT:
 CALL E_ISEOL
 JR Z,E_DATANUM_END
 SUB '0'
 JR C,E_DATANUM_END
 CP 10
 JR NC,E_DATANUM_END
 LD B,A
 LD A,E
 ADD A,A
 RET C
 LD D,A
 ADD A,A
 RET C
 ADD A,A
 RET C
 ADD A,D
 RET C
 ADD A,B
 RET C
 LD E,A
 INC C
 INC HL
 JR E_DATANUM_NEXT
E_DATANUM_END:
 LD A,C
 OR A
 SCF
 RET Z
 OR A
 RET

E_DATATAG:     DB "//#PAGE"
E_MSG_DLINE:   DB E_ERR,"//#PAGE line ",0
E_MSG_DFORM:   DB ": write //#PAGE page name, page 30-55, a name only.",0
E_MSG_DMANY:   DB E_ERR,"//#PAGE: 16 lines at most.",0
E_MSG_DFILE:   DB E_ERR,"Data file ",0
E_MSG_DREAD:   DB ": cannot be read.",0
E_MSG_DLONG:   DB ": goes past page 55.",0
E_MSG_DOVER:   DB ": overlaps another //#PAGE.",0
