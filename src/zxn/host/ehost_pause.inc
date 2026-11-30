; Editor host: E_PAUSE's body (common/editor/EKEYS.ASM): the wait between
; two scans of the keys. zxn: 1, 2, 4, 8 x 256 loops at 3.5, 7, 14, 28 MHz
; (the same bytes as before).
 CALL K_GETSPEED
 LD B,1
E_PAUSE_SPEED:
 OR A
 JR Z,E_PAUSE_GO
 SLA B
 DEC A
 JR E_PAUSE_SPEED
E_PAUSE_GO:
 LD C,0
E_PAUSE_LOOP:
 DEC C
 JR NZ,E_PAUSE_LOOP
 DJNZ E_PAUSE_LOOP
 RET
