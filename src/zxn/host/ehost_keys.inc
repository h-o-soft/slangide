; Editor host: reading the keyboard and the key tables.
; zxn: included by common/editor/EKEYS.ASM at this place.

; The key down now -> A (0 = none).
;
; The Next's own keys first (nextreg B1H, then B0H: the kernel's CON_INIT
; sets 68H bit 4, which keeps them out of the 8x5 rows), as the code their
; CAPS / SYMBOL pair gives (E_KEYS_EXT0 / 1).
E_SCANKEY:
 LD BC,NR_SELECT
 LD A,0B1H
 OUT (C),A
 INC B
 IN A,(C)
 LD HL,E_KEYS_EXT1
 OR A
 JR NZ,E_SCANKEY_EXTBIT
 DEC B
 LD A,0B0H
 OUT (C),A
 INC B
 IN A,(C)
 LD HL,E_KEYS_EXT0
 OR A
 JR Z,E_SCANKEY_MATRIX
E_SCANKEY_EXTBIT:
 RRA
 JR C,E_SCANKEY_EXTGOT
 INC HL
 JR E_SCANKEY_EXTBIT
E_SCANKEY_EXTGOT:
 LD A,(HL)
 RET
E_SCANKEY_MATRIX:
 LD BC,0FEFEH
 IN A,(C)
 CPL
 AND 1
 LD D,A                         ; D = CAPS
 LD B,07FH
 IN A,(C)
 CPL
 AND 2
 LD E,A                         ; E = SYMBOL
 LD A,D
 OR A
 JR Z,E_SCANKEY_KEYS
 LD A,E
 OR A
 LD A,EK_EXT
 RET NZ
E_SCANKEY_KEYS:
 LD BC,0FEFEH
 LD L,0                         ; key index = row * 5 + bit
E_SCANKEY_ROW:
 IN A,(C)
 CPL
 AND 01FH
 LD H,A
 LD A,L
 OR A
 JR NZ,E_SCANKEY_NOTCAPS
 RES 0,H                        ; CAPS is a shift
E_SCANKEY_NOTCAPS:
 CP 35
 JR NZ,E_SCANKEY_NOTSYM
 RES 1,H                        ; so is SYMBOL
E_SCANKEY_NOTSYM:
 LD A,H
 OR A
 JR NZ,E_SCANKEY_FOUND
 LD A,L
 ADD A,5
 LD L,A
 RLC B
 JR C,E_SCANKEY_ROW
 XOR A
 RET
E_SCANKEY_FOUND:
 RRA
 JR C,E_SCANKEY_INDEX
 INC L
 JR E_SCANKEY_FOUND
E_SCANKEY_INDEX:
 LD A,L
 LD HL,E_KEYS_BASE
 INC E
 DEC E
 JR Z,E_SCANKEY_NOSYM
 LD HL,E_KEYS_SYM
 JR E_SCANKEY_TABLE
E_SCANKEY_NOSYM:
 INC D
 DEC D
 JR Z,E_SCANKEY_TABLE
 LD HL,E_KEYS_CAPS
E_SCANKEY_TABLE:
 ADD A,L
 LD L,A
 JR NC,E_SCANKEY_LOAD
 INC H
E_SCANKEY_LOAD:
 LD A,(HL)
 RET

E_KEYS_EXT0:                    ; B0H bit 0-7: RIGHT LEFT DOWN UP . , " ;
 DB EK_RIGHT,EK_LEFT,EK_DOWN,EK_UP,".",",",22H,";"
E_KEYS_EXT1:                    ; B1H bit 0-7: EXTEND CAPS-LOCK GRAPH TRUE-VIDEO
                                ;  INV-VIDEO BREAK EDIT DELETE
 DB EK_EXT,EK_CAPSLOCK,EK_FDEL,EK_PGUP,EK_PGDN,EK_BREAK,EK_EDIT,EK_BACK
E_KEYS_BASE:
 DB 0,"zxcv"
 DB "asdfg"
 DB "qwert"
 DB "12345"
 DB "09876"
 DB "poiuy"
 DB 13,"lkjh"
 DB " ",0,"mnb"
E_KEYS_CAPS:
 DB 0,"ZXCV"
 DB "ASDFG"
 DB "QWERT"
 DB EK_EDIT,EK_CAPSLOCK,EK_PGUP,EK_PGDN,EK_LEFT
 DB EK_BACK,EK_FDEL,EK_RIGHT,EK_UP,EK_DOWN
 DB "POIUY"
 DB 13,"LKJH"
 DB EK_BREAK,0,"MNB"
E_KEYS_SYM:
 DB 0,":`?/"
 DB "~|",5CH,"{}"
 DB "<>=<>"
 DB "!@#$%"
 DB "_)('&"
 DB 22H,";",27H,"]["
 DB 13,"=+-^"
 DB " ",0,".,*"
