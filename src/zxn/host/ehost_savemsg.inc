; Editor host: the message of a failed save (CF).
; zxn: included by common/editor/EFILE.ASM at this place (the same bytes as before).
 LD HL,E_MSG_SAVEFAIL
 JP C,E_SETMSG
