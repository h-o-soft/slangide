; Compiler - reading the runtime library SLANGZXN.SLB (docs/slb-format.md).
; Resident: the code pass looks names up (C_RTSYM), the link reads pieces.

 INCLUDE "host/chost_slb.inc"



; HL = SLB offset -> DE = word, HL += 2. Keeps BC.
C_SLBWORD:
 CALL C_SLBBYTE
 LD E,A
 INC HL
 CALL C_SLBBYTE
 LD D,A
 INC HL
 RET

; Copy the SLB header and check it.
C_SLBOPEN:
 LD HL,0
 LD DE,CV_SLBHDR
 LD B,32
C_SLBOPEN_NEXT:
 CALL C_SLBBYTE
 LD (DE),A
 INC HL
 INC DE
 DJNZ C_SLBOPEN_NEXT
 LD HL,CV_SLBHDR
 LD DE,C_SLBMAGIC
 LD B,4
C_SLBOPEN_CHECK:
 LD A,(DE)
 CP (HL)
 JR NZ,C_SLBOPEN_BAD
 INC HL
 INC DE
 DJNZ C_SLBOPEN_CHECK
 LD HL,(CV_SLBHDR+SH_NPIECES)   ; within the link's tables: 1-512 pieces
 DEC HL                         ;  (CD_PLACE, CD_USED), 128 @works (CD_WORKS)
 LD DE,SLB_PIECES
 OR A
 SBC HL,DE
 JR NC,C_SLBOPEN_BAD
 LD HL,(CV_SLBHDR+SH_NWORKS)
 LD DE,SLB_WORKS+1
 OR A
 SBC HL,DE
 RET C
C_SLBOPEN_BAD:
 LD A,E_LIBRARY
 CALL C_REPORT
 JP C_FAILED
C_SLBMAGIC: DB "SLB2"                ; (2: alignments)

; Header word at offset A -> DE.
C_SLBHDR:
 LD HL,CV_SLBHDR
 ADD A,L
 LD L,A
 LD E,(HL)
 INC HL
 LD D,(HL)
 RET

; HL = name (length byte + chars) -> DE = piece, BC = offset, NC; CF when
; the library does not have it. For a stand-alone NEX (A) NAME__NEX, then
; NAME__ORIG, are taken before NAME: the IDE's SLANGINIT, STOP, __IYCHK and
; file functions need the IDE's reserved area.
C_SLBLOOKUP:
 LD A,(CD_NEXOUT)
 OR A
 JR Z,C_SLBFIND
 PUSH HL
 LD DE,C_SFX_NEX
 CALL C_SLBSUFFIX
 JR NC,C_SLBLOOKUP_SFX
 POP HL
 PUSH HL
 LD DE,C_SFX_ORIG
 CALL C_SLBSUFFIX
 POP HL
 JR C,C_SLBFIND
 RET
C_SLBLOOKUP_SFX:
 POP HL
 RET
C_SFX_NEX:  DB 5,"__NEX"
C_SFX_ORIG: DB 6,"__ORIG"
; HL = name, DE = suffix: look up name+suffix (in CD_NEXNAME).
C_SLBSUFFIX:
 PUSH DE
 LD DE,CD_NEXNAME
 LD C,(HL)
 LD B,0
 INC C
 LDIR
 POP HL
 LD A,(HL)
 LD C,A
 INC HL
 LDIR
 LD HL,CD_NEXNAME
 ADD A,(HL)
 LD (HL),A
C_SLBFIND:
 LD (CV_SLBNAME),HL
 CALL C_HASHNAME
 AND 03FH
 ADD A,A
 LD L,A
 LD H,0
 PUSH HL
 LD A,SH_HASH
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 CALL C_SLBWORD                 ; DE = first entry
C_SLBLOOKUP_NEXT:
 LD A,D
 AND E
 INC A
 SCF
 RET Z                          ; 0FFFFH: not found
 ; entry address = entries + 10 * index
 EX DE,HL
 ADD HL,HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE
 PUSH HL
 LD A,SH_ENTRIES
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 PUSH HL                        ; entry
 CALL C_SLBWORD                 ; next
 PUSH DE
 CALL C_SLBWORD                 ; string offset
 EX DE,HL
 CALL C_SLBNAMEIS
 POP DE                         ; next
 POP HL                         ; entry
 JR NZ,C_SLBLOOKUP_NEXT
 INC HL
 INC HL
 INC HL
 INC HL
 CALL C_SLBWORD
 PUSH DE                        ; piece
 CALL C_SLBWORD
 LD B,D
 LD C,E                         ; offset
 CALL C_SLBBYTE                 ; its flags (docs/slb-format.md)
 LD (CV_SLBFLAGS),A
 POP DE
 OR A
 RET

; HL = string offset (relative to the string area): Z when it is CD_NAME.
C_SLBNAMEIS:
 PUSH HL
 LD A,SH_STRINGS
 CALL C_SLBHDR
 POP HL
 ADD HL,DE
 LD DE,(CV_SLBNAME)
 CALL C_SLBBYTE
 LD B,A
 INC B                          ; length byte, then the characters
C_SLBNAMEIS_NEXT:
 CALL C_SLBBYTE
 EX DE,HL
 CP (HL)
 EX DE,HL
 RET NZ
 INC HL
 INC DE
 DJNZ C_SLBNAMEIS_NEXT
 RET

