; Editor host: the text pages through the windows (map, split, read and write a byte).
; zxn: included by common/editor/ETEXT.ASM at this place (the same bytes as before).

; E = logical page at MMU6 / MMU7. Keep BC, DE, HL.
E_MAP6:
 LD A,(E_WIN6)
 CP E
 RET Z
 LD A,E
 LD (E_WIN6),A
 LD A,056H
 JR E_MAPWIN
E_MAP7:
 LD A,(E_WIN7)
 CP E
 RET Z
 LD A,E
 LD (E_WIN7),A
 LD A,057H
E_MAPWIN:
 PUSH BC
 PUSH DE
 PUSH AF
 CALL K_PAGEPHYS
 LD E,A
 POP AF
 LD BC,NR_SELECT
 OUT (C),A
 INC B
 OUT (C),E
 POP DE
 POP BC
 RET

; HL = buffer position -> E = its page, HL = offset in the page.
E_SPLIT:
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_TEXT
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 RET

; HL = buffer position -> A = byte. Keeps BC, DE, HL.
E_RDB:
 PUSH HL
 PUSH DE
 CALL E_SPLIT
 CALL E_MAP7
 LD A,H
 OR WIN_HI
 LD H,A
 LD A,(HL)
 POP DE
 POP HL
 RET
; HL = buffer position, A = byte. Keeps BC, DE, HL.
E_WRB:
 PUSH HL
 PUSH DE
 PUSH AF
 CALL E_SPLIT
 CALL E_MAP7
 LD A,H
 OR WIN_HI
 LD H,A
 POP AF
 LD (HL),A
 POP DE
 POP HL
 RET
