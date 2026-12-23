; Compiler host: F_LIBSWAP, for an #INCLUDE file just read
; (docs/libbin.md).
; x1cli (as the x1): included by common/compiler/COMP.ASM in the back end's page (PG_COMP2;
; chost_incload.inc maps it for the call): once an #INCLUDE, so it lives in
; an overlay (CX1 has the parts each name looks up). Its variables are
; scratch of this one call (an overlay's own bytes).
;
; F_LIBSWAP (chost_incload.inc): the file just read (record CV_NINC, pool
; IR_BASE..CV_POOLTOP, name CD_STR) is a built library's .LIB: its name's
; last part, its length and its CRC are the built one's, its assumed names
; are as when built, and this compile has not taken it yet. The pool gets
; the bundle's text for it instead; CX1 notes the source's item (X_LIBSRC,
; X_LIBSTATE, X_LIBITEM) and ORs its names' marks into X_LIBBLOOM.
F_LIBSWAP:
 LD A,(CV_PPMOD)                ; (a #MODULE: not there; none on the X1)
 OR A
 RET NZ
 CALL X_LIBDIRCHECK
 RET C
 LD HL,CD_STR+1                 ; DE = the name's last part
 LD D,H
 LD E,L
X_LS_PART:
 LD A,(HL)
 OR A
 JR Z,X_LS_FIND
 INC HL
 CP '/'
 JR Z,X_LS_CUT
 CP 05CH                        ; (a backslash)
 JR Z,X_LS_CUT
 CP ':'
 JR NZ,X_LS_PART
X_LS_CUT:
 LD D,H
 LD E,L
 JR X_LS_PART
X_LS_FIND:
 LD HL,LB_N
 CALL X_LIBBYTE
 LD B,A
 LD C,0                         ; C = the item
 LD HL,LB_DIR
X_LS_ENTRY:
 PUSH BC
 PUSH DE
 PUSH HL
 LD B,12
X_LS_CMP:
 LD A,(DE)
 CALL C_UPPER
 LD C,A
 CALL X_LIBBYTE
 CP C
 JR NZ,X_LS_DIFF
 OR A
 JR Z,X_LS_SAME                 ; both end here
 INC HL
 INC DE
 DJNZ X_LS_CMP
 LD A,(DE)                      ; 12 characters: the name ends too
 OR A
 JR Z,X_LS_SAME
X_LS_DIFF:
 POP HL
 LD DE,LE_SIZEOF
 ADD HL,DE
 POP DE
 POP BC
 INC C
 DJNZ X_LS_ENTRY
 RET                            ; not a built one
X_LS_SAME:
 POP HL                         ; HL = the entry
 POP DE
 POP BC
 LD A,C
 LD (X_LIBCUR),A
 CALL X_LIBSTATEAT
 LD A,(DE)
 OR A
 RET NZ                         ; this compile has it already: from the source
 LD (X_LIBENTRY),HL
 LD A,(CV_NINC)                 ; the file's pool place and length
 CALL C_INCREC
 LD DE,IR_BASE
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD (X_LIBPOOL),DE
 LD HL,(CV_POOLTOP)
 OR A
 SBC HL,DE
 LD B,H
 LD C,L                         ; BC = its length
 LD HL,(X_LIBENTRY)
 LD DE,LE_SIZE
 CALL X_ITEMWORD
 EX DE,HL
 OR A
 SBC HL,BC
 RET NZ                         ; another length
 LD HL,(X_LIBENTRY)
 LD DE,LE_AT
 CALL X_ITEMWORD
 LD (X_LIBAT),DE
 PUSH BC
 LD HL,(X_LIBENTRY)             ; the item within the bundle, the bundle
 LD DE,LE_LEN                   ;  within its pages
 CALL X_ITEMWORD
 LD HL,(X_LIBAT)
 ADD HL,DE
 JR C,X_LS_BAD
 PUSH HL
 LD HL,LB_LEN
 CALL X_LIBWORD                 ; DE = the bundle's length
 LD HL,PG_LIBBN*02000H
 OR A
 SBC HL,DE
 POP HL
 JR C,X_LS_BAD
 EX DE,HL
 OR A
 SBC HL,DE                      ; the length - the item's end
 JR C,X_LS_BAD
 LD HL,(X_LIBENTRY)             ; the item's own CRC first (a run may have
 LD DE,LE_LEN                   ;  written the bundle's pages): its fields
 CALL X_ITEMWORD                ;  are read only then
 LD B,D
 LD C,E
 LD HL,(X_LIBAT)
 CALL X_LIBCRC
 LD HL,(X_LIBENTRY)
 LD DE,LE_ICRC
 CALL X_ITEMWORD
 LD HL,(X_CRC)
 OR A
 SBC HL,DE
 POP BC
 RET NZ
 JR X_LS_GOOD
X_LS_BAD:
 POP BC
 RET
X_LS_GOOD:
 CALL X_LIBVALID                ; (a bundle not as libbin makes it: not
 RET C                          ;  taken)
 LD HL,(X_LIBAT)                ; its text no longer than the file: the
 LD DE,LI_TEXTLEN               ;  copy stays in the file's own place in
 CALL X_ITEMWORD                ;  the pool
 LD H,B
 LD L,C
 OR A
 SBC HL,DE
 RET C
 CALL X_LIBASSUMED
 RET NZ
 LD HL,(X_LIBPOOL)              ; the file's CRC
 CALL X_POOLCRC
 LD (X_CRC),DE
 LD HL,(X_LIBENTRY)
 LD DE,LE_CRC
 CALL X_ITEMWORD
 LD HL,(X_CRC)
 OR A
 SBC HL,DE
 RET NZ                         ; another text
 LD HL,(X_LIBENTRY)             ; and its second check (a same-length
 LD DE,LE_FLET                  ;  change matching the CRC-16 too is far
 CALL X_ITEMWORD                ;  less likely)
 LD HL,(X_FL)
 OR A
 SBC HL,DE
 RET NZ
 LD HL,(X_LIBAT)                ; the text into the pool
 LD DE,LI_TEXTLEN
 CALL X_ITEMWORD
 LD B,D
 LD C,E
 LD DE,LI_TEXT
 CALL X_ITEMWORD
 ADD HL,DE                      ; HL = the text in the bundle
 LD DE,(X_LIBPOOL)
X_LS_COPY:
 LD A,B
 OR C
 JR Z,X_LS_COPIED
 CALL X_LIBBYTE
 PUSH HL
 EX DE,HL
 PUSH HL
 PUSH AF
 CALL X_POOL
 POP AF
 LD (HL),A
 LD A,1
 LD (X_TEXT+XC_DIRTY),A
 POP HL
 INC HL
 EX DE,HL
 POP HL
 INC HL
 DEC BC
 JR X_LS_COPY
X_LS_COPIED:
 LD (CV_POOLTOP),DE
 PUSH IX
 LD IX,X_TEXT
 CALL X_CDROPNOW                ; (written back now: chost_incload drops it)
 POP IX
 LD A,(X_LIBCUR)                ; this source is the item's
 INC A
 LD HL,X_LIBSRC
 LD DE,(CV_NINC)
 LD D,0
 ADD HL,DE
 LD (HL),A
 CALL X_LIBSTATEAT
 LD A,1
 LD (DE),A
 LD A,(X_LIBCUR)                ; its place in the bundle
 ADD A,A
 LD E,A
 LD D,0
 LD HL,X_LIBITEM
 ADD HL,DE
 LD DE,(X_LIBAT)
 LD (HL),E
 INC HL
 LD (HL),D
 LD HL,X_LIBANY
 INC (HL)
 LD HL,(X_LIBAT)                ; its names' marks
 LD DE,LI_BLOOM
 CALL X_ITEMWORD
 ADD HL,DE
 LD DE,X_LIBBLOOM
 LD B,64
X_LS_BLOOM:
 CALL X_LIBBYTE
 EX DE,HL
 OR (HL)
 LD (HL),A
 EX DE,HL
 INC HL
 INC DE
 DJNZ X_LS_BLOOM
 RET

; The item X_LIBAT (X_LIBLEN bytes, its CRC right) as libbin makes it ->
; NC; CF when not: every table and record within it, its text too;
; 1 to XL_SEGS segments, each aligned to 1..256, whose chunks (0 end, 1
; bytes, 2 a fill) add up to its length; relocations of kind 0..2 between
; them; outside names, assumed names and its last label's name of 1 to
; L_NAME characters; 128 chains whose links go down (no loop). What the
; compiler reads from an item after this stays within it and ends. Keeps BC.
X_LIBVALID:
 PUSH BC
 CALL X_LV
 POP BC
 RET
X_LV:
 LD HL,(X_LIBENTRY)
 LD DE,LE_LEN
 CALL X_ITEMWORD
 LD (X_LIBLEN),DE
 LD HL,0                        ; its head whole
 LD DE,LI_LAST+2
 CALL X_VSPAN
 RET C
 LD DE,LI_TEXT                  ; the text
 CALL X_VW
 PUSH DE
 LD DE,LI_TEXTLEN
 CALL X_VW
 POP HL
 CALL X_VSPAN
 RET C
 LD DE,LI_NSEGS                 ; the segments
 CALL X_VW
 LD A,E
 DEC A
 CP XL_SEGS
 CCF
 RET C
 INC A
 LD (X_VSEGS),A
 LD B,A
 LD DE,LI_SEGS
 CALL X_VW
 EX DE,HL                       ; HL = the first entry
X_LV_SEG:
 PUSH BC
 LD DE,5
 CALL X_VSPAN
 JR C,X_LV_SEGBAD
 CALL X_VB                      ; align: 2 to the 0..8
 CP 9
 CCF
 JR C,X_LV_SEGBAD
 CALL X_VWN                     ; DE = its length
 LD (X_VSLEN),DE
 PUSH HL
 LD A,(X_VSEGS)                 ; (kept: segment = segments - B)
 SUB B
 ADD A,A
 LD L,A
 LD H,0
 PUSH DE
 LD DE,X_VLENS
 ADD HL,DE
 POP DE
 LD (HL),E
 INC HL
 LD (HL),D
 POP HL
 CALL X_VWN                     ; DE = its chunks
 PUSH HL
 EX DE,HL
 LD DE,0                        ; DE = the chunks' lengths
X_LV_CHUNK:
 PUSH DE                        ; (every byte read within the item)
 LD DE,1
 CALL X_VSPAN
 POP DE
 JR C,X_LV_CHUNKBAD
 CALL X_VB
 OR A
 JR Z,X_LV_CHUNKEND
 CP 3
 CCF
 JR C,X_LV_CHUNKBAD
 PUSH AF
 PUSH DE
 LD DE,3                        ; its count and its value (a fill)
 CALL X_VSPAN
 POP DE
 JR C,X_LV_CHUNKBADAF
 PUSH DE
 CALL X_VWN                     ; DE = how many
 EX (SP),HL                     ; HL = so far, (SP) = after the count
 ADD HL,DE
 EX DE,HL                       ; DE = so far + this
 POP HL
 JR C,X_LV_CHUNKBADAF
 POP AF
 CP 1
 JR Z,X_LV_BYTES
 INC HL                         ; a fill: its value
 JR X_LV_CHUNK
X_LV_BYTES:
 PUSH DE
 LD DE,(X_VLAST)                ; (its count again)
 CALL X_VSPAN
 ADD HL,DE
 POP DE
 JR C,X_LV_CHUNKBAD
 JR X_LV_CHUNK
X_LV_CHUNKEND:
 LD HL,(X_VSLEN)                ; they add up to its length
 OR A
 SBC HL,DE
 JR NZ,X_LV_CHUNKBAD
 POP HL
 POP BC
 DJNZ X_LV_SEG
 JR X_LV_RELS
X_LV_CHUNKBADAF:
 POP AF
X_LV_CHUNKBAD:
 POP HL
X_LV_SEGBAD:
 POP BC
 SCF
 RET
X_LV_RELS:
 LD DE,LI_NREL                  ; relocations: 7 bytes each
 CALL X_VW
 PUSH DE
 LD DE,LI_REL
 CALL X_VW
 EX DE,HL                       ; HL = the first
 POP BC                         ; BC = how many
X_LV_REL:
 LD A,B
 OR C
 JR Z,X_LV_EXTS
 LD DE,7
 CALL X_VSPAN
 RET C
 PUSH HL                        ; kind 0..2 (a word, a byte, a byte)
 INC HL
 INC HL
 INC HL
 CALL X_VB
 POP HL
 CP 3
 CCF
 RET C
 SUB 1
 LD A,1                         ; its size
 ADC A,0
 CALL X_VPLACE                  ; its segment, its place in it
 RET C
 INC HL                         ; (the kind)
 CALL X_VSEGOK                  ; the segment it points into
 RET C
 INC HL
 INC HL
 DEC BC
 JR X_LV_REL
X_LV_EXTS:
 LD DE,LI_NEXT                  ; outside names: segment, offset, + n, name
 CALL X_VW
 PUSH DE
 LD DE,LI_EXT
 CALL X_VW
 EX DE,HL
 POP BC
 LD DE,0                        ; the first place one may be at: segment 0,
 LD (X_VNEXT),DE                ;  offset 0
 XOR A
 LD (X_VNEXTSEG),A
X_LV_EXT:
 LD A,B
 OR C
 JR Z,X_LV_NAMES
 LD DE,5                        ; segment, offset, + n
 CALL X_VSPAN
 RET C
 CALL X_VB                      ; in order, not over the one before
 DEC HL
 PUSH HL
 LD HL,X_VNEXTSEG
 CP (HL)
 POP HL
 RET C                          ; (an earlier segment)
 PUSH AF
 JR NZ,X_LV_EXTSEG              ; a later one: any offset
 PUSH HL
 INC HL
 CALL X_VWN
 LD HL,(X_VNEXT)
 EX DE,HL
 OR A
 SBC HL,DE                      ; offset - the first place
 POP HL
 JR C,X_LV_EXTBAD
X_LV_EXTSEG:
 POP AF
 LD (X_VNEXTSEG),A
 LD A,2
 CALL X_VPLACE                  ; its segment, a word in it
 RET C
 PUSH HL
 LD HL,(X_VLAST)                ; (its offset) + 2: the next one's first place
 LD (X_VPOS),HL
 INC HL
 INC HL
 LD (X_VNEXT),HL
 POP HL
 CALL X_VINBYTES                ; both bytes in one chunk of bytes
 RET C
 INC HL                         ; + n
 INC HL
 CALL X_VNAME
 RET C
 DEC BC
 JR X_LV_EXT
X_LV_EXTBAD:
 POP AF
 SCF
 RET
X_LV_NAMES:
 LD DE,LI_BLOOM                 ; the marks
 CALL X_VW
 EX DE,HL
 LD DE,64
 CALL X_VSPAN
 RET C
 LD DE,LI_BUCKETS               ; the chains
 CALL X_VW
 EX DE,HL                       ; HL = the heads
 LD DE,256
 CALL X_VSPAN
 RET C
 LD B,128
X_LV_BUCKET:
 PUSH BC
 CALL X_VWN                     ; DE = the first
 PUSH HL
 LD HL,(X_LIBLEN)               ; (each link below the one before)
X_LV_ENTRY:
 LD A,D
 OR E
 JR Z,X_LV_BUCKETDONE
 PUSH DE
 EX DE,HL
 SBC HL,DE                      ; (CF clear: from the test or the ADD)
 EX DE,HL
 POP HL
 JR NC,X_LV_ENTRYBAD            ; not below: a loop, or past the item
 PUSH DE                        ; (its fixed part within)
 LD DE,6
 CALL X_VSPAN
 POP DE
 JR C,X_LV_ENTRYBAD
 PUSH HL                        ; (this entry: the bound for the next)
 CALL X_VWN                     ; DE = the next
 PUSH DE
 CALL X_VB                      ; kind 0 or 1
 CP 2
 JR NC,X_LV_ENTRYBAD2
 OR A
 JR NZ,X_LV_ENTRYVAL
 CALL X_VSEGOK                  ; a label: its segment
 JR C,X_LV_ENTRYBAD2
 DEC HL
X_LV_ENTRYVAL:
 LD DE,3                        ; past the segment and the value: the name
 ADD HL,DE
 CALL X_VNAME
 JR C,X_LV_ENTRYBAD2
 POP DE                         ; the next
 POP HL                         ; this one
 OR A
 JR X_LV_ENTRY
X_LV_BUCKETDONE:
 POP HL
 POP BC
 DJNZ X_LV_BUCKET
 JR X_LV_ASSUMED
X_LV_ENTRYBAD2:
 POP DE
 POP HL
X_LV_ENTRYBAD:
 POP HL
 POP BC
 SCF
 RET
X_LV_ASSUMED:
 LD DE,LI_NASSUME               ; assumed names: name, value
 CALL X_VW
 LD B,E
 LD DE,LI_ASSUME
 CALL X_VW
 EX DE,HL
 INC B
 JR X_LV_ASSUMEON
X_LV_ASSUME:
 CALL X_VNAME
 RET C
 LD DE,2
 CALL X_VSPAN
 RET C
 INC HL
 INC HL
X_LV_ASSUMEON:
 DJNZ X_LV_ASSUME
 LD DE,LI_LAST                  ; its last label's name, if any
 CALL X_VW
 LD A,D
 OR E
 RET Z                          ; (NC)
 EX DE,HL
 JP X_VNAME

; DE = an offset in the item -> DE = the word there (its byte: E).
X_VW:
 LD HL,(X_LIBAT)
 ADD HL,DE
 CALL X_LIBWORD
 RET
; HL = an offset in the item -> A = the byte there, HL past it. Keeps BC, DE.
X_VB:
 PUSH HL
 PUSH DE
 LD DE,(X_LIBAT)
 ADD HL,DE
 CALL X_LIBBYTE
 POP DE
 POP HL
 INC HL
 RET
; HL = an offset in the item -> DE = the word there (also X_VLAST), HL past
; it. Keeps BC.
X_VWN:
 CALL X_VB
 LD E,A
 CALL X_VB
 LD D,A
 LD (X_VLAST),DE
 RET
; HL = an offset in the item, DE = a size: CF when HL + DE is past the item
; (or past 64K). Keeps BC, DE, HL.
X_VSPAN:
 PUSH HL
 ADD HL,DE
 JR C,X_VSPAN_END
 CALL X_VEND
X_VSPAN_END:
 POP HL
 RET

; The outside name's word (segment X_VSEG, offset X_VPOS) within one chunk
; of bytes of its segment (the emitter takes it from there) -> CF
; when not. Keeps BC, HL.
X_VINBYTES:
 PUSH HL
 PUSH BC
 LD DE,LI_SEGS
 CALL X_VW                      ; DE = the segment table
 LD A,(X_VSEG)
 LD C,A
 ADD A,A
 ADD A,A
 ADD A,C
 LD L,A
 LD H,0
 ADD HL,DE
 INC HL
 INC HL
 INC HL
 CALL X_VWN                     ; DE = its chunks
 EX DE,HL
 LD DE,0
 LD (X_VCS),DE                  ; (the chunk's start in the segment)
X_VIB_NEXT:
 CALL X_VB                      ; its kind
 OR A
 JR Z,X_VIB_BAD                 ; (past the last: the segments' check says not)
 LD C,A
 CALL X_VWN                     ; DE = its count
 PUSH HL
 LD HL,(X_VCS)
 ADD HL,DE
 LD (X_VCE),HL                  ; (its end)
 LD DE,(X_VPOS)
 OR A
 SBC HL,DE                      ; end - the word's offset
 JR Z,X_VIB_ON
 JR C,X_VIB_ON                  ; (it ends at the word or before)
 LD A,C                         ; the word starts in it: bytes, both in it
 CP 1
 JR NZ,X_VIB_BADPOP
 DEC HL
 LD A,H
 OR L
 JR Z,X_VIB_BADPOP
 POP HL
 POP BC
 POP HL
 OR A
 RET
X_VIB_ON:
 LD HL,(X_VCE)
 LD (X_VCS),HL
 POP HL
 LD A,C
 CP 1
 JR Z,X_VIB_BYTES
 INC HL                         ; a fill's value
 JR X_VIB_NEXT
X_VIB_BYTES:
 LD DE,(X_VLAST)                ; past its bytes
 ADD HL,DE
 JR X_VIB_NEXT
X_VIB_BADPOP:
 POP HL
X_VIB_BAD:
 POP BC
 POP HL
 SCF
 RET

; HL = an offset in the item (an end): CF when past the item. Keeps BC, DE, HL.
X_VEND:
 PUSH DE
 PUSH HL
 EX DE,HL
 LD HL,(X_LIBLEN)
 OR A
 SBC HL,DE
 POP HL
 POP DE
 RET
; HL = an offset in the item: a segment's byte, then an offset in it (a
; word); A = the size there -> CF when the segment is not one or the place
; with that size is past its length (X_VLENS); HL past both, X_VLAST the
; offset. Keeps BC.
X_VPLACE:
 LD (X_VSIZE),A
 CALL X_VB                      ; the segment
 LD (X_VSEG),A
 PUSH HL
 LD HL,X_VSEGS
 CP (HL)
 POP HL
 CCF
 RET C                          ; (not one)
 PUSH HL
 ADD A,A
 LD E,A
 LD D,0
 LD HL,X_VLENS
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)                      ; DE = its length
 POP HL
 PUSH DE
 CALL X_VWN                     ; DE = the offset, HL past it
 EX (SP),HL                     ; HL = the length, (SP) = past
 PUSH HL
 LD A,(X_VSIZE)
 ADD A,E
 LD L,A
 LD A,D
 ADC A,0
 LD H,A                         ; HL = offset + size (CF: past 64K)
 POP DE                         ; DE = the length
 JR C,X_VPLACE_END
 EX DE,HL
 OR A
 SBC HL,DE                      ; length - (offset + size): CF when past
X_VPLACE_END:
 POP HL
 RET

; HL = an offset in the item: its byte a segment (below X_VSEGS) -> CF
; when not; HL past it. Keeps BC, DE.
X_VSEGOK:
 CALL X_VB
 PUSH BC
 LD B,A
 LD A,(X_VSEGS)
 DEC A
 CP B
 POP BC
 RET
; HL = an offset in the item: a name (length 1..L_NAME, characters) within
; it -> HL past it; CF when not. Keeps BC.
X_VNAME:
 LD DE,1
 CALL X_VSPAN
 RET C
 CALL X_VB
 DEC A
 CP L_NAME
 CCF
 RET C
 INC A
 LD E,A
 LD D,0
 ADD HL,DE
 JP X_VEND

; HL = pool offset -> HL = that byte in the text's copy. Keeps BC, DE.
X_POOL:
 PUSH DE
 LD A,H
 RLCA
 RLCA
 RLCA
 AND 7
 ADD A,PG_INC
 LD E,A
 LD A,H
 AND 01FH
 LD H,A
 PUSH IX
 LD IX,X_TEXT
 CALL X_CGET
 POP IX
 POP DE
 RET

; HL = pool offset, BC = count -> DE = the CRC of those bytes (a block of
; the text's copy at a time), X_FL their second check (8-bit sums s1, s2:
; libbin.fletcher).
X_POOLCRC:
 LD DE,0
 LD (X_FL),DE
 LD DE,0FFFFH
X_PCRC_BLOCK:
 LD A,B
 OR C
 RET Z
 PUSH HL                        ; (the offset's low byte is the copy's)
 PUSH DE
 CALL X_POOL
 POP DE
X_PCRC_BYTE:
 LD A,(HL)
 PUSH HL
 PUSH AF
 LD HL,(X_FL)                   ; s1 += byte, s2 += s1
 ADD A,L
 LD L,A
 ADD A,H
 LD H,A
 LD (X_FL),HL
 POP AF
 POP HL
 PUSH BC
 CALL X_CRCBYTE
 POP BC
 DEC BC
 INC L
 JR Z,X_PCRC_NEXT               ; the block's end
 LD A,B
 OR C
 JR NZ,X_PCRC_BYTE
X_PCRC_NEXT:
 POP HL
 INC H
 LD L,0
 JR X_PCRC_BLOCK

; A = a byte, DE = a CRC-16/CCITT -> DE with it: x = high XOR byte, x =
; x XOR x >> 4, CRC = CRC << 8 XOR x << 12 XOR x << 5 XOR x. Keeps B, HL.
X_CRCBYTE:
 XOR D
 LD C,A
 RRCA
 RRCA
 RRCA
 RRCA
 AND 0FH
 XOR C
 LD C,A                         ; C = x
 RRCA
 RRCA
 RRCA                           ; x ROR 3: x >> 3 and (x << 5) AND 0E0H
 LD D,A
 AND 01FH
 XOR E
 LD E,A                         ; (CRC << 8 XOR x << 5): its high byte
 LD A,C
 RLCA
 RLCA
 RLCA
 RLCA
 AND 0F0H                       ; XOR x << 12
 XOR E
 LD E,A
 LD A,D
 AND 0E0H
 XOR C                          ; the low byte: (x << 5) XOR x
 LD D,E
 LD E,A
 RET

; HL = bundle offset, BC = count -> X_CRC = the CRC of those bytes.
X_LIBCRC:
 LD DE,0FFFFH
X_LIBCRC_NEXT:
 LD A,B
 OR C
 JR Z,X_LIBCRC_END
 CALL X_LIBBYTE
 PUSH BC
 CALL X_CRCBYTE
 POP BC
 INC HL
 DEC BC
 JR X_LIBCRC_NEXT
X_LIBCRC_END:
 LD (X_CRC),DE
 RET

; The bundle's directory checked once a compile -> NC when good. A bad one:
; no built library this compile (X_LIBDIR is CX1's: kept between files).
X_LIBDIRCHECK:
 LD A,(X_LIBDIR)
 CP 1
 RET Z                          ; (NC)
 CCF
 RET C                          ; (2: bad)
 LD A,2
 LD (X_LIBDIR),A
 LD HL,0
 LD DE,X_LIBMAGIC
 LD B,4
X_LDC_MAGIC:
 CALL X_LIBBYTE
 EX DE,HL
 CP (HL)
 EX DE,HL
 SCF
 RET NZ
 INC HL
 INC DE
 DJNZ X_LDC_MAGIC
 CALL X_LIBBYTE                 ; items: 1 to XL_ITEMS
 DEC A
 CP XL_ITEMS
 CCF
 RET C
 INC A
 LD B,A
 LD DE,LE_SIZEOF
 LD HL,0
X_LDC_LEN:
 ADD HL,DE
 DJNZ X_LDC_LEN
 LD B,H
 LD C,L
 LD HL,LB_DIR
 CALL X_LIBCRC
 LD HL,LB_DCRC
 CALL X_LIBWORD
 LD HL,(X_CRC)
 OR A
 SBC HL,DE
 SCF
 RET NZ
 LD A,1
 LD (X_LIBDIR),A
 OR A
 RET
X_LIBMAGIC: DB "SLL1"

; The item X_LIBAT's assumed names as #IF sees them now -> Z when each is
; as when built: a name not known, a CONST ASM, or a CONST with that value
; (a CONST whose value is not known yet: no). CD_NAME is kept. Keeps BC.
X_LIBASSUMED:
 PUSH BC
 LD HL,CD_NAME
 LD DE,X_NAMESAVE
 LD BC,L_NAME+2
 LDIR
 LD HL,(X_LIBAT)
 LD DE,LI_NASSUME
 ADD HL,DE
 CALL X_LIBBYTE
 LD B,A
 LD HL,(X_LIBAT)
 LD DE,LI_ASSUME
 CALL X_ITEMWORD
 ADD HL,DE                      ; HL = the first
X_LA_NEXT:
 LD A,B
 OR A
 JR Z,X_LA_END                  ; (Z: all hold)
 CALL X_LIBNAMETO               ; CD_NAME; HL past it
 CALL X_LIBWORD                 ; DE = the value then
 PUSH HL
 PUSH DE
 PUSH BC
 CALL X_IFVALUE                 ; DE = the value now
 POP BC
 POP HL
 JR C,X_LA_NO
 OR A
 SBC HL,DE
 JR NZ,X_LA_NO
 POP HL
 DEC B
 JR X_LA_NEXT
X_LA_NO:
 POP HL
 OR 1                           ; (NZ)
X_LA_END:
 PUSH AF
 LD HL,X_NAMESAVE
 LD DE,CD_NAME
 LD BC,L_NAME+2
 LDIR
 POP AF
 POP BC
 RET

; CD_NAME as #IF reads it -> DE = its value (0: not a known CONST, or a
; CONST ASM); CF: a CONST whose value is not known yet.
X_IFVALUE:
 CALL C_FINDHERE
 JR C,X_IV_ZERO
 CALL C_SYMKIND
 LD C,A
 CALL C_SYMFLAGS
 AND SF_ASMCONST
 JR NZ,X_IV_ZERO
 LD A,C
 CP SK_PENDING
 SCF
 RET Z
 CP SK_CONST
 JR NZ,X_IV_ZERO
 CALL C_SYMVALUE
 OR A
 RET
X_IV_ZERO:
 LD DE,0
 OR A
 RET

X_CRC:       DW 0
X_FL:        DW 0               ; the file's second check
X_LIBENTRY:  DW 0               ; the directory's entry
X_LIBAT:     DW 0               ; the item
X_LIBPOOL:   DW 0               ; the file in the pool
X_NAMESAVE:  DS L_NAME+2
X_LIBLEN:    DW 0               ; X_LIBVALID: the item's length, its segments,
X_VSEGS:     DB 0               ;  the one at hand's length, the last word read
X_VSLEN:     DW 0
X_VLAST:     DW 0
X_VLENS:     DS 2*XL_SEGS       ;  the segments' lengths
X_VNEXT:     DW 0               ;  the first place the next outside name may be at
X_VNEXTSEG:  DB 0
X_VSIZE:     DB 0
X_VSEG:      DB 0               ;  an outside name's segment and offset, a chunk's
X_VPOS:      DW 0               ;  start and end
X_VCS:       DW 0
X_VCE:       DW 0
