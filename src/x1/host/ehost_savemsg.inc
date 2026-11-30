; Editor host: the message of a failed save (CF). x1: when both files were
; kept (host/ehost_saveundo.inc), where the texts are.
; Included by common/editor/EFILE.ASM at this place.
 JR NC,E_SAVEMSG_DONE
 LD HL,E_MSG_SAVEFAIL
 LD A,(E_XKEPT)
 OR A
 JP Z,E_SETMSG
 XOR A
 LD (E_XKEPT),A
 LD HL,E_MSG_XKEPT
 CALL E_SETMSG
 LD HL,E_NAME3
 CALL E_APPENDMSG
 LD HL,E_MSG_XKEPT2
 CALL E_APPENDMSG
 LD HL,E_NAME2
 CALL E_APPENDMSG
 LD HL,E_MSG_XKEPT3
 JP E_APPENDMSG
E_MSG_XKEPT:  DB E_ERR,"Save failed. The old text is in ",0
E_MSG_XKEPT2: DB ", the new in ",0
E_MSG_XKEPT3: DB ".",0
E_SAVEMSG_DONE:
