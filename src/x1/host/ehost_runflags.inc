; Editor host: after "Run ended: " and the reason (common/editor/EDITOR.ASM),
; what else the run's record says (K_LASTRUN RI_FLAGS, x1 kernel RUN.ASM):
; it ended inside a file function, a file may be left open (the close did
; not clear it), the stack guard was broken.
 CALL E_APPENDMSG
 CALL K_LASTRUN
 INC HL
 LD C,(HL)                      ; RI_FLAGS
 LD HL,E_MSG_RFINFILE
 LD A,C
 AND RF_INFILE
 CALL NZ,E_APPENDMSG
 LD HL,E_MSG_RFOPEN
 LD A,C
 AND RF_OPEN
 CALL NZ,E_APPENDMSG
 LD HL,E_MSG_RFSTACK
 LD A,C
 AND RF_STACK
 JR NZ,E_RF_LAST                ; (the JP E_APPENDMSG after this)
 RET
E_RF_LAST:                      ; (the messages: export/EDATA.ASM)
