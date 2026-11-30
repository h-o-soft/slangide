; Editor, x1: data files in the user's pages (//#PAGE) are Next's: the X1
; has no such pages. A line that begins with "//#PAGE" stops R, C and W.
; Included by common/editor/EDITOR.ASM.

; The run's record after "Run ended: " (host/ehost_runflags.inc).
E_MSG_RFINFILE: DB "; in a file call",0
E_MSG_RFOPEN:   DB "; files may be open",0
E_MSG_RFSTACK:  DB "; stack overflow",0
E_MSG_MAPWARN:  DB " (SOURCE.MAP not written)",0

; -> NC: no //#PAGE line (E_DATAPAGES all 0); CF (message set) when there
; is one.
E_DATALOAD:
 XOR A
 LD HL,E_DATAPAGES
 LD (HL),A
 INC HL
 LD (HL),A
 INC HL
 LD (HL),A
 INC HL
 LD (HL),A
 LD H,A                         ; text position: a line's start
 LD L,A
E_DATALOAD_LINE:
 PUSH HL
 LD DE,E_DATATAG
 LD B,7
E_DATALOAD_TAG:
 CALL E_ISEOL
 JR Z,E_DATALOAD_SKIP
 LD C,A
 LD A,(DE)
 CP C
 JR NZ,E_DATALOAD_SKIP
 INC HL
 INC DE
 DJNZ E_DATALOAD_TAG
 POP HL
 LD HL,E_MSG_DPAGE
 CALL E_SETMSG
 SCF
 RET
E_DATALOAD_SKIP:
 POP HL
 CALL E_NEXTLINE
 JR NC,E_DATALOAD_LINE
 OR A
 RET

E_DATATAG:     DB "//#PAGE"
E_MSG_DPAGE:   DB E_ERR,"//#PAGE: not available on this target.",0

; The editor's end mark: the last bytes of its code (EDITOR.ASM includes
; this file last, then E_CODE_END). The kernel checks it where the DAT's
; PG_EDIT1 entry ends: all of the editor's code is there.
E_X1ENDMARK: DB "SLE1"
