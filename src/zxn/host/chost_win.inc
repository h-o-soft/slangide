; Compiler host: the window and the overlay.
; zxn: included by common/compiler/COMP.ASM at this place (the same bytes as before).

; ---------------------------------------------------------------------------
; MMU7 window. E = logical page. Keeps BC, DE, HL.
; ---------------------------------------------------------------------------
C_WIN:
 LD A,(CV_WINPAGE)
 CP E
 RET Z
 LD A,E
 LD (CV_WINPAGE),A
 PUSH BC
 PUSH DE
 CALL K_PAGEPHYS
 LD E,A
 LD BC,NR_SELECT
 LD A,057H
 OUT (C),A
 INC B
 OUT (C),E
 POP DE
 POP BC
 RET

; MMU5 overlay: E = PG_COMP1 (front end) or PG_COMP2 (back end). Only code
; at MMU4 may switch it.
C_OVERLAY:
 LD A,E
 LD (CV_OVL),A
 CALL K_PAGEPHYS
 LD E,A
 LD BC,NR_SELECT
 LD A,055H
 OUT (C),A
 INC B
 OUT (C),E
 RET
