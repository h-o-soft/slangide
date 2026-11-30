; x1 kernel - the storage in files on a hard disk: the IDE with no EMM.
; Each page of the storage (EM_PAGES' n) is a file of 8K, SLIDEnn.SWP, in the
; IDE's folder. Assembled at HD_BASE (0CF00H: below LSX's BDOS when LD-hdd is
; there, and never given to a program, which sees RT_BASE as its top). The
; start-up part (KSTART.ASM HD_SETUP) copies it there, makes the files and puts
; a JP here at the head of EM_READ, EM_WRITE, EM_FILL, G_MOVE (in K_GATE) and
; SW_DONE: nothing of the resident kernel refers to it.
; A page's storage address (EM_PT) is A = its file's number, HL = 0: A:HL is
; the file and the place in it.
; A file's FCB is made in HD_FCB: SLIDE00.SWP's as LSX's 0FH left it (the
; drive, the attributes, the size, its folder entry's place; the start checks
; that each file's attributes, size and open mode are the same), with the
; file's own first cluster (FCB+26-27) from HD_TAB. Only 26H and 27H within
; the file's 8K use it (they read FCB+0, +13, +16-19, +26-28, +32-36: LDFILE2.ASM
; _SYS26, _SYS27). LSX writes a folder entry from an FCB only at a close, when
; a write makes the file longer (never here), or when a write fails (_SYS26
; closes the FCB then): that entry is SLIDE00.SWP's place (its FCB+25, +29,
; +30-31), so nothing but the IDE's own files' entries can be written over
; (a file's place is not kept: +30-31 differ when the folder's entries are in
; more than one cluster). The IDE's close and delete are by name (HD_DONE).

HD_FCB:      DB 0,"SLIDE00 SWP"      ; the drive (the start); FCB+12 on: SLIDE00.SWP's
             DS FCB_SIZE-12
HD_TAB:      DS EM_NPAGES*2         ; each file's first cluster (FCB+26-27)
HD_MADE:     DB 0                   ; files 0 to this - 1 are this start's (being made too)
HD_FN:       DB 0                   ; 26H or 27H
HD_MSG_IO:   DB "SLANGIDE: disk error.",13,10,"$"

; EM_READ's and EM_WRITE's place: A = the file, HL = the place in it, DE = RAM,
; BC = count (1-8192, within the file). Keeps BC, DE, HL. After a write, LSX's
; buffers written out and dropped (5FH): LSX's 26H and 27H move whole sectors
; straight between the disk and RAM, past its one sector buffer, so a part of
; a sector written (left in the buffer) would not be seen by a read of that
; whole sector, and a whole sector written would leave an old copy in the
; buffer for a later part read (LDFILE2.ASM RBRB, DRDC). The transfer address
; back to K_XFER after (the kernel's: F_MOVE reads into it between storage
; calls). A call that fails: the IDE ends (a storage it cannot read or write).
HD_READ:
 PUSH AF
 LD A,027H
 JR HD_RW
HD_WRITE:
 PUSH AF
 LD A,026H
HD_RW:
 LD (HD_FN),A
 POP AF
 PUSH BC
 PUSH DE
 PUSH HL
 CALL HD_IO
 OR A
 JR NZ,HD_FAIL
 LD A,(HD_FN)                   ; a write (26H: bit 0 clear)?
 RRA
 LD BC,0FF5FH                   ; (every drive, the buffers dropped too)
 LD D,0FFH
 CALL NC,HD_SYS
 LD DE,K_XFER
 CALL HD_DTA
 POP HL
 POP DE
 POP BC
 RET
HD_FAIL:
 LD DE,HD_MSG_IO
 JP K_ABORT

; EM_FILL's place (K_PAGEFILL: A = the file, E = the value, the whole 8K;
; it keeps its own BC, DE, HL): K_XFER made of the value and written 32 times.
HD_FILL:
 LD HL,K_XFER                   ; (256 bytes from xx00H)
HD_FILL_SET:
 LD (HL),E
 INC L
 JR NZ,HD_FILL_SET
 EX DE,HL                       ; DE = K_XFER (L 0)
 LD BC,K_XFER_SIZE
 LD H,C                         ; HL = 0 (C 0)
 LD L,C
HD_FILL_NEXT:
 PUSH AF
 CALL HD_WRITE
 POP AF
 INC H
 BIT 5,H                        ; (2000H: done)
 JR Z,HD_FILL_NEXT
 RET

; A = the file, HL = the place, DE = RAM, BC = count, HD_FN: HD_FCB made for
; the file (its first cluster, the random record; the rest as HD_SETUP set it:
; records of 1 byte, the current record and the random record's high bytes 0,
; which 26H and 27H within 8K do not change), the transfer address DE, the
; call. -> A = LSX's answer (0: done). (The name stays: LSX's 26H, 27H do not
; read it.)
HD_IO:
 PUSH BC
 PUSH DE
 LD (HD_FCB+FCB_RANDOM),HL
 ADD A,A
 LD E,A
 LD D,0
 LD HL,HD_TAB
 ADD HL,DE
 LD DE,HD_FCB+26
 LDI
 LDI
 POP DE
 CALL HD_DTA
 POP HL
 LD DE,HD_FCB
 LD A,(HD_FN)
 LD C,A
; LSX's BDOS itself (page 0 may be the program's: HD_GMOVE), interrupts off
; after, IX, IY and D'E' (a CRC under way) kept.
HD_SYS:
 PUSH IX
 PUSH IY
 EXX
 PUSH DE
 EXX
HD_SYS_CALL:
 CALL 0                         ; (the start puts LSX's BDOS entry here)
 DI
 EXX
 POP DE
 EXX
 POP IY
 POP IX
 RET
; DE = the transfer address.
HD_DTA:
 LD C,01AH
 JR HD_SYS

; A = a file's number (0-99): its two digits in HD_FCB's name. Uses B.
HD_NAME:
 LD B,'0'-1
HD_NAME_TEN:
 INC B
 SUB 10
 JR NC,HD_NAME_TEN
 ADD A,'0'+10
 LD (HD_FCB+7),A
 LD A,B
 LD (HD_FCB+6),A
 RET

; G_MOVE's place: HL = RAM (in the 8K of IX's first entry: 0100H for every
; caller), DE = count, IX = each 8K's storage address (as EM_PT: +2 the file),
; IY = the loop G_MOVE would take, told by its high byte: the kernel's
; K_MOVEOUT (below 4000H): RAM -> files, and the CRC (D'E') of what was
; written; the loader's L_MOVEIN (LOAD_AT's): files -> RAM; the gate's
; G_MOVEIN: files -> RAM, and the CRC of what was read. Each 8K's part in one
; call, on the gate's stack (GATE_STACK: in the program's stack, outside
; 0100H-3FFFH, so what is written is what is counted, and free while the
; program does not run); LSX's BDOS itself; the transfer address 0080H after
; (as a program has it). A call that fails: before the run, the IDE ends
; (K_ABORT: the kernel is whole); in the program's load, back as by a warm
; boot (the gate reads the IDE back); in the read-back, the gate's "lost" (to
; LSX: the kernel is not whole).
HD_GMOVE:
 POP BC                         ; (its return address, on the gate's stack:
 LD SP,GATE_STACK               ;  every caller sets its own stack later, or
 PUSH BC                        ;  never returns: K_RUNIMAGE, G_LOAD, G_READBACK)
HD_GMOVE_NEXT:
 LD A,D
 OR E
 JR Z,HD_GMOVE_END
 PUSH DE                        ; the count
 PUSH HL                        ; the RAM
 LD A,H
 AND 01FH
 LD H,A                         ; the place in the 8K
 XOR A                          ; its bytes left: 2000H - the place
 SUB L
 LD C,A
 LD A,020H
 SBC A,H
 LD B,A
 EX DE,HL                       ; DE = the place, HL = the count
 OR A
 SBC HL,BC
 JR NC,HD_GMOVE_PART            ; (to the 8K's end: BC)
 ADD HL,BC
 LD B,H
 LD C,L                         ; (all that is left)
HD_GMOVE_PART:
 POP HL                         ; the RAM
 PUSH HL
 PUSH BC
 EX DE,HL                       ; HL = the place, DE = the RAM
 LD A,IYH
 CP 040H
 LD A,027H
 SBC A,0                        ; (K_MOVEOUT: 26H)
 LD (HD_FN),A
 LD A,(IX+2)
 CALL HD_IO
 OR A
 JR NZ,HD_GMOVE_FAIL
 INC IX                         ; (the next 8K's)
 INC IX
 INC IX
 POP BC                         ; the part
 POP HL                         ; its RAM
 LD A,IYH
 CP LOAD_AT/256
 JR NZ,HD_GMOVE_CRC
 ADD HL,BC
 JR HD_GMOVE_ON
HD_GMOVE_CRC:
 PUSH BC
HD_GMOVE_BYTE:
 LD A,(HL)
 EXX
 CALL G_CRC
 EXX
 INC HL
 DEC BC
 LD A,B
 OR C
 JR NZ,HD_GMOVE_BYTE
 POP BC
HD_GMOVE_ON:
 EX (SP),HL                     ; HL = the count, the RAM next kept
 OR A
 SBC HL,BC
 EX DE,HL
 POP HL
 JR HD_GMOVE_NEXT
HD_GMOVE_END:
 LD DE,CMDLINE
 JP HD_DTA
HD_GMOVE_FAIL:
 LD A,IYH
 CP 040H
 JP C,HD_FAIL
 CP LOAD_AT/256
 JP Z,G_WBOOT
 JP G_LOST

; SW_DONE's place (the end, a start that fails, LSX's warm boot): the files
; this start made (HD_MADE: one being made too) go, by name, in the IDE's
; folder named (F_TGT: whatever LSX's current folder is then), each only when
; 11H finds it there (FCB+0EH after it: the folder LSX searched; it searches
; the root when it cannot read the folder). Each name until it is not there
; (two entries of one name: a write LSX could not do closes the FCB made from
; SLIDE00.SWP's, its entry then SLIDEnn.SWP's: HDDRV.ASM's head). One that
; does not go stays: the next start says so.
HD_DONE:
 LD HL,(K_HOMECL)
 INC HL
 LD (F_TGT),HL
HD_DONE_NEXT:
 LD A,(HD_MADE)
 OR A
 RET Z
 DEC A
 CALL HD_NAME
 LD DE,HD_FCB
 CALL F_THERE
 JR NZ,HD_DONE_ON               ; (not there, or could not tell)
 LD HL,(HD_FCB+FCB_RECSIZE)
 DEC HL
 LD BC,(K_HOMECL)
 SBC HL,BC                      ; (NC: F_THERE's Z)
 JR NZ,HD_DONE_ON
 LD C,013H                      ; (DE: F_THERE keeps it)
 CALL K_BDOSCALL
 OR A
 JR Z,HD_DONE_NEXT              ; (gone: again, the same name)
HD_DONE_ON:
 LD HL,HD_MADE
 DEC (HL)
 JR HD_DONE_NEXT

; F_SWAPNAME's place (K_FOPEN, the rename and the delete, after F_NAMEAT:
; IX = the FCB with its drive, F_WANTCL its folder): SLIDE??.SWP in the IDE's
; folder, or in the drive's root (where LSX makes or deletes one when it cannot
; read the IDE's folder: HD_DONE)? CF: yes (refused). Uses BC, DE, HL (K_FOPEN
; and F_HEREFCB set what they use again after it; the swap file's F_SWAPNAME
; keeps them).
HD_SWAPNAME:
 LD A,(IX+0)                    ; the IDE's drive
 LD HL,HD_FCB
 CP (HL)
 JR NZ,HD_SWN_NO
 LD HL,(F_WANTCL)               ; the root, or the IDE's folder
 LD A,H
 OR L
 JR Z,HD_SWN_NAME
 LD DE,(K_HOMECL)
 SBC HL,DE                      ; (NC: OR)
 JR NZ,HD_SWN_NO
HD_SWN_NAME:
 PUSH IX
 POP HL
 LD DE,HD_FCB
 LD B,11
HD_SWN_NEXT:
 INC HL
 INC DE
 LD A,B
 SUB 5
 CP 2
 JR C,HD_SWN_ON                 ; (B 6, 5: the number's digits)
 LD A,(DE)
 CP (HL)
 JR NZ,HD_SWN_NO
HD_SWN_ON:
 DJNZ HD_SWN_NEXT
 SCF
 RET
HD_SWN_NO:
 OR A
 RET
HD_END:
