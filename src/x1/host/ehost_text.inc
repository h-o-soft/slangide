; Editor host: the text pages in the storage (x1: K_SPEEK, K_SPOKE, K_SMAP).
; Included by common/editor/ETEXT.ASM at this place.

; E = logical page in the window (WIN_BASE), to read and write. The kernel
; keeps the window and the storage the same. Keeps BC, DE, HL. (The window
; may be written: E_RDB's slots dropped.)
E_MAP7:
 CALL X_RCDROP
 PUSH DE
 LD A,E
 LD E,1
 CALL K_SMAP
 POP DE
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

; HL = buffer position -> A = byte. Keeps BC, DE, HL. Through 256 bytes
; kept (the turbo's DMA reads them at once): E_CHAR walks a line a
; character at a time (the column of a move up or down), and a K_SPEEK each
; took most of a move's time. Four slots, by the position's bits 15 and 8
; (X_RCACHE page 97H...9AH): a move down walks after the gap (high) and then,
; for the column, before it (low); a walk may go back and forth over a 256
; bytes' end; one slot would read them again each move. A slot's tag:
; X_RCTAGS + its page, the buffer position's high byte (none: X_RCDROP). Dropped
; (X_RCDROP) wherever the text's pages may be written: E_MAP7, the gap's
; moves (ehost_gap.inc: only what they write), E_ENTER (E_PALETTE), the text
; taken again (ehost_textnew.inc); E_WRB writes its byte in the slot too.
E_RDB:
 PUSH HL
 PUSH DE
 LD A,H
 RLCA
 AND 3                          ; bit 15 and bit 8
 ADD A,X_RCACHE/256
 LD E,A                         ; E = the slot's page
 LD D,X_RCTAGS/256              ; DE = its tag
 LD A,(DE)
 CP H
 JR Z,E_RDB_HAVE
E_RDB_FILL:
 LD A,H
 LD (DE),A
 PUSH DE
 PUSH BC
 PUSH HL
 LD D,E                         ; D = the slot's page (E_SPLIT keeps it)
 LD L,0
 CALL E_SPLIT                   ; E = text page, HL = offset (L 0)
 LD A,E
 LD E,L                         ; DE = the slot
 LD BC,256
 CALL K_SREAD
 POP HL
 POP BC
 POP DE
E_RDB_HAVE:
 LD H,E
 LD A,(HL)
 POP DE
 POP HL
 RET

; DE = a buffer position, BC = bytes (1 or more) to be written there: each of
; E_RDB's slots dropped if its 256 bytes are among them (a move of the gap
; writes on one side of it and only reads the other). Keeps every register.
X_RCDROPAT:
 PUSH AF
 PUSH HL
 PUSH DE
 LD H,D
 LD L,E
 ADD HL,BC
 DEC HL
 LD E,H                         ; D = the first's high byte, E = the last's
 LD HL,X_RCTAGS+X_RCACHE/256
X_RCDROPAT_SLOT:
 LD A,(HL)
 CP D
 JR C,X_RCDROPAT_KEEP           ; kept below the first
 CP E
 JR Z,X_RCDROPAT_DROP
 JR NC,X_RCDROPAT_KEEP          ; kept above the last
X_RCDROPAT_DROP:
 LD A,L
 RRCA
 LD (HL),A                      ; (none: X_RCDROP)
X_RCDROPAT_KEEP:
 INC L
 LD A,L
 CP X_RCACHE/256+4
 JR NZ,X_RCDROPAT_SLOT
 POP DE
 POP HL
 POP AF
 RET

; E_RDB's slots dropped. Keeps every register (E_SCOPY: A is K_SCOPY's).
; A slot's tag for none: a high byte that is never its own (a slot holds
; those with its bits 15 and 8; any byte may be one: the text after the gap
; ends at the buffer's top): its page turned right (RRCA) is so for 97H...9AH:
; 0CBH, 4CH, 0CCH, 4DH.
X_RCDROP:
 PUSH HL
 LD HL,04CCBH
 LD (X_RCTAGS+X_RCACHE/256),HL
 LD HL,04DCCH
 LD (X_RCTAGS+X_RCACHE/256+2),HL
 POP HL
 RET
; HL = buffer position, A = byte. Keeps BC, DE, HL. E_RDB's slot that holds
; it is written too (a typed character: the walk for the column after it
; reads the same 256 bytes).
E_WRB:
 PUSH HL
 PUSH DE
 PUSH BC
 LD C,A
 PUSH HL
 CALL E_SPLIT
 LD A,E
 LD E,C
 CALL K_SPOKE
 POP HL
 LD A,H                         ; (as E_RDB)
 RLCA
 AND 3
 ADD A,X_RCACHE/256
 LD E,A
 LD D,X_RCTAGS/256
 LD A,(DE)
 CP H
 JR NZ,E_WRB_END
 LD H,E
 LD (HL),C
E_WRB_END:
 POP BC
 POP DE
 POP HL
 RET

 INCLUDE "host/ehost_backup.inc"  ; the run's backup record
