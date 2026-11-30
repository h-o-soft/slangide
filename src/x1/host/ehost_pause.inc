; Editor host: E_PAUSE's body (common/editor/EKEYS.ASM): the wait between
; two scans of the keys. x1: to the next vertical blank's start
; (8255 port B, I/O 1A01H, bit 7 from 1 to 0: as the runtime's VSYNC_CHECK),
; so a scan is a frame and E_DELAY / E_RATE count frames; the editor's work
; after a key takes no frame more than it needs. At most about a frame of
; polling (E_FRAME_LOOPS): a machine (or the tests' model) whose bit does not
; move waits about a frame all the same. Then the key down now (K_SCANKEY, as
; it is: E_SCANKEY's function keys are never a held key): not the one held
; (let go, or another, during the wait): no key held and its count 0, so a
; key let go is not repeated after it (E_GETKEY_HELD scanned before the
; wait), and pressed again it is a new key. Keeps DE, HL.
 PUSH DE
 LD DE,E_FRAME_LOOPS
 LD BC,PPI_B
E_PAUSE_BLANK:                  ; in a blank (bit 7 0): until it ends
 IN A,(C)
 RLA
 JR C,E_PAUSE_SHOWN
 DEC DE
 LD A,D
 OR E
 JR NZ,E_PAUSE_BLANK
 JR E_PAUSE_END
E_PAUSE_SHOWN:                  ; until the next blank starts
 IN A,(C)
 RLA
 JR NC,E_PAUSE_END
 DEC DE
 LD A,D
 OR E
 JR NZ,E_PAUSE_SHOWN
E_PAUSE_END:
 PUSH HL
 CALL K_SCANKEY
 LD B,A
 LD A,(E_HELD)
 CP B
 JR Z,E_PAUSE_HELD
 LD HL,0                        ; no key held, its count 0 (E_HELDN, the next
 LD (E_HELD),HL                 ;  2 bytes, is at most E_DELAY+E_RATE: its high
                                ;  byte 0): pressed again, a new key
E_PAUSE_HELD:
 POP HL
 POP DE
 RET
