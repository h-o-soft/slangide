; Editor - the keyboard (polled; the IDE runs with interrupts off).
;
; Rows FEFE..7FFE, 5 keys each (the same matrix as the kernel's). CAPS and
; SYMBOL SHIFT select the tables; both together are EXTEND. A key held down
; repeats after a delay. CAPS 2 toggles caps lock.

EK_CAPSLOCK     EQU 012H
; E_DELAY and E_RATE (the repeat) are the host's: host/ehost.inc.

; -> A = key code (a character, EK_*). Waits; repeats a held key.
E_GETKEY:
 INCLUDE "host/ehost_present.inc"  ; (the screen shown before waiting)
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

; The wait between scans: the host's (zxn: a short loop; x1: to the next
; vertical blank).
E_PAUSE:
 INCLUDE "host/ehost_pause.inc"

 INCLUDE "host/ehost_keys.inc"
