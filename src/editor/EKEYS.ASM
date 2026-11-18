; Editor - the keyboard (polled; the IDE runs with interrupts off).
;
; Rows FEFE..7FFE, 5 keys each (the same matrix as the kernel's). CAPS and
; SYMBOL SHIFT select the tables; both together are EXTEND. A key held down
; repeats after a delay. CAPS 2 toggles caps lock.

EK_CAPSLOCK     EQU 012H
; As FE on LSX-Dodgers (25 frames, then every 3): at 28MHz a scan is about
; 34,230 T, and a key's handling and redraw about 0.22M T, so the first
; repeat comes after E_DELAY + E_RATE scans (about 0.5 s) and then every
; E_RATE scans and a redraw (about 60 ms).
E_DELAY         EQU 360             ; scans before a held key repeats
E_RATE          EQU 43              ; then every this many scans

; -> A = key code (a character, EK_*). Waits; repeats a held key.
E_GETKEY:
 CALL E_SCANKEY
 OR A
 JR NZ,E_GETKEY_DOWN
E_KEY_IDLE:                     ; no key down (tests wait here)
 XOR A
 LD (E_HELD),A
 CALL E_PAUSE
 JR E_GETKEY
E_GETKEY_DOWN:
 LD B,A
 LD A,(E_HELD)
 CP B
 JR Z,E_GETKEY_HELD
 LD A,B
 LD (E_HELD),A
 LD HL,0
 LD (E_HELDN),HL
 JR E_GETKEY_GOT
E_GETKEY_HELD:
 CALL E_PAUSE
 LD HL,(E_HELDN)
 INC HL
 LD (E_HELDN),HL
 LD DE,E_DELAY
 OR A
 SBC HL,DE
 JR C,E_GETKEY
 LD DE,E_RATE
 OR A
 SBC HL,DE
 JR C,E_GETKEY
 LD HL,E_DELAY
 LD (E_HELDN),HL
E_GETKEY_GOT:
 LD A,(E_HELD)                  ; (E_PAUSE has used B)
E_KEY_GOT:                      ; a key is taken (tests release it here)
 CP EK_CAPSLOCK
 JR NZ,E_GETKEY_CASE
 LD A,(E_CAPSL)
 XOR 1
 LD (E_CAPSL),A
 JR E_GETKEY
E_GETKEY_CASE:
 LD C,A
 LD A,(E_CAPSL)
 OR A
 LD A,C
 RET Z
 CP 'a'
 RET C
 CP 'z'+1
 RET NC
 SUB 20H
 RET

; Until no key is down: a key that left a kernel screen is not typing.
E_KEYSUP:
 CALL E_PAUSE
 CALL E_SCANKEY
 OR A
 JR NZ,E_KEYSUP
 RET

; A short wait between scans: 1, 2, 4, 8 x 256 loops at 3.5, 7, 14, 28 MHz.
E_PAUSE:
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

; The key down now -> A (0 = none).
E_SCANKEY:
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
