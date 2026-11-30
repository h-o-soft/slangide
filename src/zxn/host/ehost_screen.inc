; Editor host: the cursor palette and the screen cells.
; zxn: included by common/editor/ESCREEN.ASM at this place (the same bytes as before).

; Palette 16/17 for the cursor.
E_PALETTE:
 LD BC,NR_SELECT
 LD A,043H
 OUT (C),A
 INC B
 IN A,(C)
 AND 00FH
 OR 030H                        ; write the first tilemap palette
 OUT (C),A
 DEC B
 LD A,040H
 OUT (C),A
 INC B
 LD A,16
 OUT (C),A
 DEC B
 LD A,041H
 OUT (C),A
 INC B
 LD A,0FFH
 OUT (C),A
 XOR A
 OUT (C),A
 RET

; E_ROWREST's look at the next row's first cell: the same (no marks here).
E_ROWADDRQ      EQU E_ROWADDR

; Row A, column 0 -> HL = cell address. Keeps BC, DE.
E_ROWADDR:
 PUSH DE
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL                      ; 16 * row
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE                      ; 80 * row
 ADD HL,HL                      ; 2 bytes a cell
 LD DE,TM_MAP
 ADD HL,DE
 POP DE
 RET
