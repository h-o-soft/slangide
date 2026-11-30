; Editor host: E_SAMEDRIVE (common/editor/EFILER.ASM): E_FSRC and E_FDST on
; one drive (a move is then a rename)? Z: yes.
; zxn: the drive letters (the same bytes as before).

 LD A,(E_FSRC)
 LD B,A
 LD A,(E_FDST)
 XOR B
 AND 0DFH
 RET
