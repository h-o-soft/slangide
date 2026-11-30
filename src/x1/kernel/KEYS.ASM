; x1 kernel - the keyboard. The sub CPU (80C49) is asked for
; the key down now (command E6H): it answers a flags byte (0 = down: bit0
; CTRL, bit1 SHIFT, bit2 kana, bit3 CAPS, bit4 GRPH, bit5 repeat, bit6 no
; key, bit7 function/keypad) and the ASCII code. The order is SLANG's
; runtime/libx1native_input.asm sGETKY (X1_compatible_rom KBHIT). Each wait
; gives up after 65536 tries (K_SCANKEY then answers 0).

; The editor's key codes (src/common/editor/EVARS.inc EK_*).
EK_LEFT         EQU 008H
EK_RIGHT        EQU 009H
EK_DOWN         EQU 00AH
EK_UP           EQU 00BH
EK_BACK         EQU 00CH
EK_ENTER        EQU 00DH
EK_EXT          EQU 01CH
EK_EDIT         EQU 00EH            ; HOME: line start / end
EK_PGUP         EQU 00FH            ; SHIFT + up
EK_PGDN         EQU 010H            ; SHIFT + down
EK_FDEL         EQU 011H            ; INS: the character at the cursor (the
                                    ;  editor always inserts)
EK_BREAK        EQU 01BH            ; BREAK (13H; 03H with SHIFT / CTRL)
EK_TAB          EQU 013H            ; TAB (09H: the editor's 09H is right)
EK_F1           EQU 001H            ; F1-F5 (the X1's only: the editor's host
EK_F5           EQU 005H            ;  makes them EXTEND and a letter)
KB_F1           EQU 071H            ; the sub CPU's F1 (with bit7 of the flags 0);
                                    ;  F2-F5 the next four (to be measured: the
                                    ;  X1's usual values)

; -> A = the key down now (a character or EK_*), 0 = none. No wait.
K_SCANKEY:
 PUSH BC
 PUSH DE
 PUSH HL
 CALL F_FORGET                  ; (a key: the disk may be another)
 CALL KB_WAITW
 JR C,K_SCANKEY_NONE
 LD BC,SUB_DATA
 LD A,SUB_KEY
 OUT (C),A
 CALL KB_WAITW
 JR C,K_SCANKEY_NONE
 CALL KB_READ                   ; flags
 JR C,K_SCANKEY_NONE
 LD H,A
 CALL KB_READ                   ; ASCII
 JR C,K_SCANKEY_NONE
 LD L,A
 BIT 6,H
 JR NZ,K_SCANKEY_NONE           ; no key
 BIT 7,H                        ; function / keypad: F1-F5 are EK_F1-EK_F5;
 JR NZ,K_SCANKEY_ASCII          ;  the keypad's keys are their characters
 LD A,L
 SUB KB_F1
 JR C,K_SCANKEY_ASCII
 CP 10                          ; F1-F10
 JR NC,K_SCANKEY_ASCII
 CP EK_F5-EK_F1+1
 JR NC,K_SCANKEY_NONE           ; F6-F10: nothing
 ADD A,EK_F1
 JR K_SCANKEY_END
K_SCANKEY_ASCII:
 BIT 1,H                        ; SHIFT (0: held) + up / down: a page
 JR NZ,K_SCANKEY_NOSHIFT
 LD A,L
 CP 01EH
 LD A,EK_PGUP
 JR Z,K_SCANKEY_END
 LD A,L
 CP 01FH
 LD A,EK_PGDN
 JR Z,K_SCANKEY_END
K_SCANKEY_NOSHIFT:
 LD A,L                         ; the ASCII code
 LD HL,KB_TABLE
K_SCANKEY_FIND:
 LD C,A
 LD A,(HL)
 CP 0FFH
 LD A,C
 JR Z,K_SCANKEY_PLAIN           ; not in the table
 CP (HL)
 INC HL
 JR Z,K_SCANKEY_FOUND
 INC HL
 JR K_SCANKEY_FIND
K_SCANKEY_FOUND:
 LD A,(HL)
 JR K_SCANKEY_END
K_SCANKEY_PLAIN:
 CP ' '
 JR C,K_SCANKEY_NONE            ; other control codes: none for now
 CP 07FH
 JR C,K_SCANKEY_END
K_SCANKEY_NONE:
 XOR A
K_SCANKEY_END:
 POP HL
 POP DE
 POP BC
 RET

; X1 code -> editor code; 0FFH ends.
KB_TABLE:
 DB 01CH,EK_RIGHT, 01DH,EK_LEFT, 01EH,EK_UP, 01FH,EK_DOWN
 DB 01BH,EK_EXT, 008H,EK_BACK, 00DH,EK_ENTER
 DB 00BH,EK_EDIT, 012H,EK_FDEL                ; HOME, INS
 DB 013H,EK_BREAK, 003H,EK_BREAK               ; BREAK; SHIFT/CTRL+BREAK, CTRL+C
 DB 00EH,EK_PGUP, 00FH,EK_PGDN                 ; ROLL UP, ROLL DOWN (CSCP)
 DB 009H,EK_TAB                                ; TAB (a TAB into the text)
 DB 0FFH

; Wait until the sub CPU takes a byte (8255 B bit6 = 0). CF: gave up.
KB_WAITW:
 LD BC,PPI_B
 LD DE,0
KB_WAITW_NEXT:
 IN A,(C)
 AND 040H
 RET Z
 DEC DE
 LD A,D
 OR E
 JR NZ,KB_WAITW_NEXT
 SCF
 RET

; -> A = the sub CPU's next byte (when 8255 B bit5 = 0). CF: gave up.
KB_READ:
 LD BC,PPI_B
 LD DE,0
KB_READ_NEXT:
 IN A,(C)
 AND 020H
 JR Z,KB_READ_GOT
 DEC DE
 LD A,D
 OR E
 JR NZ,KB_READ_NEXT
 SCF
 RET
KB_READ_GOT:
 LD BC,SUB_DATA
 IN A,(C)
 OR A                           ; NC
 RET

; ---- the sub CPU's key interrupt ------------------------------
; LSX-Dodgers has the sub CPU send each change of the key as an interrupt
; (vector LSX_KEYVEC: its vector, flags and ASCII wait at 1900H). With
; interrupts off, the sub CPU then waits and takes no command: E6H gets no
; answer from the first key on (X1CHECK on the X1turboZIII; the emulator
; goes on answering). While the IDE runs, that interrupt is off (E4H 00H, as
; on an X1 started without LSX); a run and LSX have it again (E4H C8H).

; Interrupts allowed (I and IM 2 must be LSX's: a change the sub CPU began
; to send goes to LSX's handler), E4H 00H, the 00H taken and a moment more
; (about 3ms: an interrupt it had begun), then interrupts off. CF: the sub
; CPU did not take it. Keeps BC, DE, HL.
K_KEYSOFF:
 PUSH BC
 PUSH DE
 PUSH HL
 EI
 LD A,(K_SUBARG)                ; (an E4H not followed by its vector: the
 OR A                           ;  vector alone)
 JR NZ,K_KEYSOFF_VEC
 LD A,SUB_SETVEC
 CALL KB_OUT
 JR C,K_KEYSOFF_END
 LD A,1
 LD (K_SUBARG),A
 LD (K_VECOFF),A
K_KEYSOFF_VEC:
 XOR A
 CALL KB_OUT
 JR C,K_KEYSOFF_END
 XOR A
 LD (K_SUBARG),A
 CALL KB_WAITW
 JR C,K_KEYSOFF_END
 LD B,0
K_KEYSOFF_WAIT:
 EX (SP),HL
 EX (SP),HL
 DJNZ K_KEYSOFF_WAIT
 OR A
K_KEYSOFF_END:
 DI
 POP HL
 POP DE
 POP BC
 RET

; E4H C8H: LSX's key interrupt again, the C8H taken (a
; sub CPU that stops after the E4H leaves it unread). Interrupts
; allowed meanwhile (I and IM 2 LSX's: a key it sends as soon as it has the
; vector goes to LSX's handler), off after. After an E4H whose vector was not
; taken (K_SUBARG 1), the vector alone: an E4H now would be read as the
; vector. CF: not taken. Keeps BC, DE, HL.
K_KEYSON:
 PUSH BC
 PUSH DE
 EI
 LD A,(K_SUBARG)
 OR A
 JR NZ,K_KEYSON_VEC
 LD A,SUB_SETVEC
 CALL KB_OUT
 JR C,K_KEYSON_END
 LD A,1
 LD (K_SUBARG),A
K_KEYSON_VEC:
 LD A,LSX_KEYVEC
 CALL KB_OUT
 JR C,K_KEYSON_END
 XOR A
 LD (K_SUBARG),A
 CALL KB_WAITW                  ; (taken)
 JR C,K_KEYSON_END
 XOR A                          ; (LSX's again)
 LD (K_VECOFF),A
K_KEYSON_END:
 DI
 POP DE
 POP BC
 RET
K_SUBARG:    DB 0                   ; 1: E4H sent, its vector not yet
K_VECOFF:    DB 0                   ; 1: an E4H sent since LSX's C8H was last taken

; A = a byte to the sub CPU, when it takes one. CF: it did not (KB_WAITW).
; BC, DE changed.
KB_OUT:
 PUSH AF
 CALL KB_WAITW
 POP BC                         ; (B = the byte; the flags are KB_WAITW's)
 RET C
 LD A,B
 LD BC,SUB_DATA
 OUT (C),A
 OR A
 RET

; -> A = a key, once it is pressed (after the one down before is let go).
K_GETKEY:
 CALL K_PRESENT                 ; what a component wrote, before the wait
K_GETKEY_UP:                    ;  (the compiler's errors: CSCP)
 CALL K_SCANKEY
 OR A
 JR NZ,K_GETKEY_UP
K_GETKEY_IDLE:
 CALL K_SCANKEY
 OR A
 JR Z,K_GETKEY_IDLE
 RET
