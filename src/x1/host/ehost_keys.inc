; Editor host: reading the keyboard (x1: K_SCANKEY, the sub CPU).
; Included by common/editor/EKEYS.ASM at this place.

; The key down now -> A (0 = none). F1-F5 (EK_F1-EK_F5) are EXTEND and a
; letter (R C S L M, the whole design D5): EK_EXT first, the letter at the
; next scan, then nothing while the same function key is down (no repeat).
E_SCANKEY:
 LD A,(E_XPEND)
 OR A
 JR Z,E_SCANKEY_NOW
 LD B,A
 XOR A
 LD (E_XPEND),A
 LD A,B
 RET
E_SCANKEY_NOW:
 CALL K_SCANKEY
 LD B,A
 LD A,(E_XRAW)
 CP B
 LD A,B
 LD (E_XRAW),A
 JR Z,E_SCANKEY_SAME
 CP EK_F1
 RET C                          ; (0: none)
 CP EK_F5+1
 RET NC
 LD HL,E_FKEYS-EK_F1
 LD E,A
 LD D,0
 ADD HL,DE
 LD A,(HL)
 LD (E_XPEND),A
 LD A,EK_EXT
 RET
E_SCANKEY_SAME:                 ; held: a function key gives nothing again
 CP EK_F1
 RET C
 CP EK_F5+1
 RET NC
 XOR A
 RET
E_FKEYS:     DB "RCSLM"
