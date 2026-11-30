; SLANG IDE runtime for programs run from the IDE (x1 target, LSX-Dodgers COM).
;
; Same fragment format as SLANG-compiler runtime/*.asm (; @name / @calls).
; These fragments replace the x1 ones of the same name when a program is
; built to run inside the IDE. FOPEN__ORIG and the other __ORIG names are the
; original x1 fragments, renamed by libpack.
; Reserved-area names (RT_*) and RR_* are filled in from the x1 layout when
; libpack builds the SLB; only the names are written here.
; Linker symbols used: __WORK__, __WORKEND__, __IYWORK, __IYEND, MAIN,
; RUNTIME_INIT. Only "symbol +- constant" words may refer to them (libpack):
; the WORK size is computed at run time. SLANGINIT always brings sWORK, so
; WORK is longer than one byte and the LDIR count is not 0.
;
; The IDE sets SP (below RT_BASE), points the warm boot at its return gate and
; clears RT_CRIT, RT_PEND, RT_CLOSEHOOK and RT_FILES before it jumps to the
; program. A warm boot (LSX's Ctrl+C, the program's own JP 0) comes back to
; the gate, which counts it as RR_BREAK.
;
; BREAK: there is no periodic interrupt to rely on, so INKEY and PRT look at
; the key after the original has run (__RTBRK), and VSYNC in its wait too.
; File functions are a
; deferred-break section (RT_CRIT); a BREAK seen inside one is kept in
; RT_PEND, and __RTEXIT takes it, or a BREAK that is down then, at the end of
; the section. Ctrl+C in line input (sGETL) also goes back with RR_BREAK.
; A Ctrl+C that LSX itself takes is a warm boot, which the gate counts as
; RR_BREAK.
; A warm boot that comes while RT_CRIT is not 0 came from inside a file
; function (LSX's disk write error: "Error!").
;
; Files: FOPEN and FCLOSE keep one bit per open fnum (0-7) in RT_FILES. A
; program that uses FOPEN writes __RTCLOSE to RT_CLOSEHOOK in RUNTIME_INIT;
; the gate calls it for RR_END, RR_STOP, RR_BREAK and RR_FRAME (__IYCHK
; stops before the frame is used, so the program's memory is intact).
;
; LSX's page is EEH (LSX-Dodgers 1.62c/1.63: _CTCVEC EEC0H, CRTCD EEB0H). The
; runtime finds it from the warm boot address at 0001H, which the IDE points
; at its gate, so SLANGINIT and WIDTH write the fixed addresses.
;
; The wrappers return what the original returns: AF, BC, DE and HL as
; X__ORIG leaves them (libmag looks at A after FOPEN). FCLOSE returns HL and
; A (CF on failure) as the original and keeps BC and DE.
;
; Every close goes through __RTFCLOSE: FCLOSE, FOPEN on an fnum that is
; open, and the gate's __RTCLOSE.

; @name SLANGINIT
; @resident local
; @calls sWORK,LSXCALLS,__IYCHK
; As the x1 SLANGINIT (WORK cleared, RUNTIME_INIT, _CTCVEC, IY, MAIN), with
; the IY check, and back to the IDE with RR_END. It does not save the warm
; boot address (WBOOTBK) and does not set SP: both are the IDE's.
LD HL,__WORKEND__
LD DE,__WORK__+1
XOR A
SBC HL,DE
LD B,H
LD C,L
LD HL,__WORK__
LD (HL),A
LDIR
CALL RUNTIME_INIT
LD HL,0EEC0H                    ; LSX-Dodgers 1.62c/1.63
LD (_CTCVEC),HL
LD IY,__IYWORK
OR A
CALL __IYCHK
CALL MAIN
LD A,RR_END
JP RT_RETURN


; @name STOP
; @param_count 0
LD A,RR_STOP
JP RT_RETURN


; @name __IYCHK
; Right after ADD IY,BC (carry = 16-bit wrap). The frame [IY, IY+80H) must
; end at or below __IYEND. Keeps all registers and flags when it returns.
JR C,.over
PUSH AF
PUSH HL
PUSH DE
PUSH IY
POP HL
LD DE,080H
ADD HL,DE
JR C,.over2
LD DE,__IYEND
OR A
SBC HL,DE
JR Z,.ok
JR NC,.over2
.ok
POP DE
POP HL
POP AF
RET
.over2
POP DE
POP HL
POP AF
.over
LD A,RR_FRAME
JP RT_RETURN


; @name __RTEXIT
; @calls __RTBRK
; Leave a deferred-break section: back to the IDE with RR_BREAK when a BREAK
; came inside it (RT_PEND) or BREAK is down now. Keeps AF, HL and the rest.
PUSH AF
XOR A
LD (RT_CRIT),A
LD A,(RT_PEND)
OR A
JR NZ,.brk
POP AF
JP __RTBRK
.brk
LD A,RR_BREAK
JP RT_RETURN


; @name __RTBRK
; BREAK: bit 0 of 8255 port B (1A01H) is 0 while the key is down. Outside a
; deferred-break section, back to the IDE with RR_BREAK; inside one
; (RT_CRIT not 0), RT_PEND = 1 and the section's __RTEXIT takes it.
; Keeps all registers and flags when it returns.
PUSH AF
LD A,1AH
IN A,(01H)
RRCA
JR NC,.down
POP AF
RET
.down
LD A,(RT_CRIT)
OR A
JR NZ,.pend
LD A,RR_BREAK
JP RT_RETURN
.pend
LD A,1
LD (RT_PEND),A
POP AF
RET


; @name __RTFBIT
; E = fnum (0-7) -> A = its bit in RT_FILES. Keeps BC, DE and HL.
PUSH BC
LD B,E
INC B
LD A,80H
.shl
RLCA
DJNZ .shl
POP BC
RET


; @name __RTFLUSH
; BDOS 5FH: write LSX's buffers (FAT, directory) out. LSX keeps a sector it
; has changed and writes it before its next read, maybe of another drive, so
; without this a write error would come in a later, unrelated call (as LSX's
; "Error!", a warm boot). Keeps BC, DE and HL.
PUSH BC
PUSH DE
PUSH HL
PUSH IY
LD C,5FH
CALL 0005H
POP IY
POP HL
POP DE
POP BC
RET


; @name __RTFCLOSE
; @calls FCLOSE__ORIG,LSXFILE,__RTFLUSH
; @works __RTFCB:37
; E = fnum (0-7) -> HL = FCLOSE__ORIG's result; Z, A = 0 when it closed,
; NZ, CF, A = FFH when it did not. LSX's buffers are written out before the
; FCB is touched (the writes of earlier calls) and after a close (this one's).
; The FCB is copied and put back when the close fails: LSX's 10H marks the
; FCB closed before it reads the directory, so without this a retry would do
; nothing. Keeps DE.
CALL __RTFLUSH
PUSH DE
LD L,E
LD H,0
CALL LSXCALCFCB                 ; HL = fnum's FCB (keeps BC, DE)
LD DE,__RTFCB
LD BC,37
LDIR
POP DE
PUSH DE
LD L,E
LD H,0
CALL FCLOSE__ORIG
LD A,H
OR L
JR NZ,.fail
CALL __RTFLUSH
POP DE
XOR A
RET
.fail
POP DE
PUSH DE
PUSH HL
LD L,E
LD H,0
CALL LSXCALCFCB
EX DE,HL                        ; DE = fnum's FCB
LD HL,__RTFCB
LD BC,37
LDIR
POP HL
POP DE
SCF
SBC A,A
RET


; @name __RTCLOSE
; @calls __RTFCLOSE,__RTFBIT,__RTFLUSH
; @init_code
LD HL,__RTCLOSE
LD (RT_CLOSEHOOK),HL
RET
; @end_init
; Called by the IDE's return gate (RR_END, RR_STOP, RR_BREAK, RR_FRAME) when
; RT_CLOSEHOOK is not 0. For each fnum whose bit is set in RT_FILES: clear
; the bit, close it (__RTFCLOSE), and set the bit again when the close fails.
; A warm boot from inside a close (LSX's disk write error) comes back to the
; gate with that file's bit already clear, so the gate's next call goes on
; with the files after it. An FCB without a bit is never closed: LSX's close
; of an FCB that was not opened could write a broken directory entry.
; LSX's buffers are written out first, before any bit is cleared: a write
; error of an earlier call then comes back to the gate with every bit still
; set, and the gate's next call starts again. RT_CLOSEHOOK is cleared at the
; end. Keeps no registers.
CALL __RTFLUSH
LD E,0
.loop
CALL __RTFBIT
LD HL,RT_FILES
AND (HL)
JR Z,.next
XOR (HL)
LD (HL),A
CALL __RTFCLOSE
JR Z,.next
CALL __RTFBIT
LD HL,RT_FILES
OR (HL)
LD (HL),A
.next
INC E
LD A,E
CP 8
JR C,.loop
LD HL,0
LD (RT_CLOSEHOOK),HL
RET


; @name FOPEN
; @calls FOPEN__ORIG,__RTEXIT,__RTFBIT,__RTFCLOSE,__RTCLOSE,__RTFLUSH
; As the x1 FOPEN (HL = fnum, DE = name, BC = mode -> HL = 0 / 255). For fnum
; 0-7: when it returns 0, fnum's bit is set in RT_FILES. When fnum is already
; open (its bit is set), that file is closed first (FOPEN__ORIG would
; overwrite its FCB before BDOS answers): LSX's buffers are written out
; (with the bit still set), the bit is cleared, the file is closed, and when
; the close fails the bit is set again and FOPEN returns 255 (A = FFH, CF)
; without opening. For an fnum of 8 or more FOPEN__ORIG
; returns 255 and touches no FCB.
LD A,1
LD (RT_CRIT),A
LD A,H
OR A
JR NZ,.call
LD A,L
CP 8
JR NC,.call
PUSH DE
LD E,L
CALL __RTFBIT
POP DE
PUSH HL
LD HL,RT_FILES
AND (HL)
JR Z,.free
PUSH AF
CALL __RTFLUSH
POP AF
XOR (HL)
LD (HL),A                       ; the bit is cleared before the close
POP HL
PUSH HL
PUSH DE
PUSH BC
LD E,L
CALL __RTFCLOSE
POP BC
POP DE
JR Z,.free
POP HL                          ; the close failed: the file stays open
PUSH DE
LD E,L
CALL __RTFBIT
LD HL,RT_FILES
OR (HL)
LD (HL),A
POP DE
LD HL,255
SCF
SBC A,A
JP __RTEXIT
.free
POP HL
.call
PUSH HL
CALL FOPEN__ORIG
EX (SP),HL                      ; HL = fnum, (SP) = result
PUSH AF
PUSH DE
LD A,H
OR A
JR NZ,.out
LD A,L
CP 8
JR NC,.out
LD E,A                          ; E = fnum
LD HL,4
ADD HL,SP                       ; HL -> result
LD A,(HL)
INC HL
OR (HL)
JR NZ,.out
CALL __RTFBIT
LD HL,RT_FILES
OR (HL)
LD (HL),A
.out
POP DE
POP AF
POP HL
JP __RTEXIT


; @name FCLOSE
; @calls __RTFCLOSE,__RTEXIT,__RTFBIT
; As the x1 FCLOSE (HL = fnum -> HL = 0 / 255), but BDOS is called only for
; an fnum whose bit is set, through __RTFCLOSE (the FCB is kept for a retry
; when the close fails, and LSX's buffers are written out after a close).
; When it closes, the bit is cleared; a file whose close failed keeps its
; bit, so the gate's __RTCLOSE tries again. An fnum without a bit (not
; opened, or already closed) returns 0 with A = 0, as LSX's close of an FCB
; that is not open for writing. An fnum of 8 or more returns 255 with A = FFH
; and CF (FCLOSE__ORIG does not check the number and would pass an FCB
; outside the table).
LD A,1
LD (RT_CRIT),A
LD A,H
OR A
JR NZ,.range
LD A,L
CP 8
JR NC,.range
PUSH BC
PUSH DE
LD E,L
CALL __RTFBIT
LD HL,RT_FILES
AND (HL)
JR Z,.notopen
CALL __RTFCLOSE
JR NZ,.done
CALL __RTFBIT
CPL
LD HL,RT_FILES
AND (HL)
LD (HL),A
.notopen
LD HL,0
XOR A
.done
POP DE
POP BC
JP __RTEXIT
.range
LD HL,255
SCF
SBC A,A
JP __RTEXIT


; @name FREAD
; @calls FREAD__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FREAD__ORIG
JP __RTEXIT


; @name FWRITE
; @calls FWRITE__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FWRITE__ORIG
JP __RTEXIT


; @name FSEEK
; @calls FSEEK__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FSEEK__ORIG
JP __RTEXIT


; @name FGETC
; @calls FGETC__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FGETC__ORIG
JP __RTEXIT


; @name FPUTC
; @calls FPUTC__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FPUTC__ORIG
JP __RTEXIT


; @name FDELETE
; @calls FDELETE__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FDELETE__ORIG
JP __RTEXIT


; @name FRENAME
; @calls FRENAME__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FRENAME__ORIG
JP __RTEXIT


; @name FFIRST
; @calls FFIRST__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FFIRST__ORIG
JP __RTEXIT


; @name FNEXT
; @calls FNEXT__ORIG,__RTEXIT
LD A,1
LD (RT_CRIT),A
CALL FNEXT__ORIG
JP __RTEXIT


; @name INKEY
; @calls INKEY__ORIG,__RTBRK
CALL INKEY__ORIG
JP __RTBRK


; @name VSYNC
; @calls VSYNC_CHECK,__RTBRK
; As the x1 VSYNC (HL = frames to wait), looking at BREAK in the wait too.
.loop
LD A,(VSYNCCOUNTER)
CP L
JR NC,.over
PUSH HL
CALL VSYNC_CHECK
POP HL
CALL __RTBRK
JR .loop
.over
XOR A
LD (VSYNCCOUNTER),A
JP __RTBRK


; @name PRT
; @calls PRT__ORIG,__RTBRK
; PRINT and the other print fragments come through here. PHEX runs into
; PRT__ORIG (its next fragment in the file) and does not look at BREAK.
CALL PRT__ORIG
JP __RTBRK


; PCHR and CRDISP jump to PRT with JR in the x1 runtime. libpack does not join
; fragments of different files by a JR, so these two come here with JP; the
; code is the same otherwise.
; @name PCHR
; @calls PRT
LD A,H
OR A
CALL NZ,PRT
LD A,L
OR A
JP NZ,PRT
RET


; @name CRDISP
; @calls PRT
LD A,$0D
JP PRT


; @name WIDTH
; As the x1 WIDTH, but LSX's CRTCD and _HEIGHT are at their LSX-Dodgers 1.62c/1.63
; addresses (EEB0H, EE97H): the original finds LSX's page from 0001H, which
; points at the IDE's gate while the program runs.
; @resident shared
; @param_count 1
; @calls sWORK,X1WORK,CTRL0C
PUSH	BC
PUSH	DE
PUSH	HL

LD A,L
LD	BC,$01FF0
CP	41
JR	C,.WIDTH40
IN	A,(C)
RRCA
LD	HL,_C8025L
JR	C,.SETCRTC
LD	HL,_C8025H
JR	.SETCRTC
.WIDTH40
IN	A,(C)
RRCA
LD	HL,_C4025L
JR	C,.SETCRTC
LD	HL,_C4025H
.SETCRTC
LD	DE,_CRTCD
LD	BC,16
LDIR

LD	HL,_CRTCD
XOR	A
.SETCRT1
LD	BC,01800H
OUT	(C),A
INC	C
INC	B
OUTI
INC	A
CP	12
JR	NZ,.SETCRT1
INC	HL
INC	HL
LD	BC,01A03H+00100H
OUTI
LD	BC,01FD0H+00100H
OUTI

CALL	CTRL0C

POP	HL
POP	DE
POP	BC

; LSX-Dodgers の CRTCD 領域 (LSX_base + $B0, 16 byte) を同期する。
; これにより LSX 内部の _WIDTH ($+$B1), _PAGE_MINUS ($+$BA),
; _WIDTH_MINUS ($+$BC), WK1FD0 ($+$BF) が一括更新され、プログラム終了後
; に LSX がプロンプト再描画で CRTC を再設定しても画面が崩れない。
; ※ 本実装は LSX_HEIGHT を 25 に固定して運用する (X1 CRTC が 25 行表示
;   なので物理画面を使い切れる形)。LSX デフォルト (24) から 25 に書き換え
;   られるので、WIDTH 呼出し以降 LSX 内部の HEIGHT も 25 になる点に注意。
LD	HL,0EEB0H		; LSX-Dodgers 1.62c/1.63 の CRTCD
EX	DE,HL			; DE = dest (LSX CRTCD)
LD	HL,_CRTCD		; HL = source (ローカル 16 byte)
LD	BC,16
LDIR

; LSX の _HEIGHT ($+$97) を 25 に書き込む。
; テンプレート側の _PAGE_MINUS = -WIDTH*25 と整合が取れ、LSX が 25 行目も
; 使い切るようになる。
LD	HL,0EE97H		; LSX-Dodgers 1.62c/1.63 の _HEIGHT
LD	(HL),25

LD	A,(WK1FD0)
LD	(_WK1FD0),A
LD	A,(_CRTCD+1)
LD	(AT_WIDTH),A
AND	A
RET


; @name sGETL
; As the x1 sGETL, but Ctrl+C goes back to the IDE with RR_BREAK instead of
; returning ESC: in LSX's line input (the warm boot it points at .zgetlbrk),
; and a Ctrl+C that was waiting before it: sFGETL reads the first waiting
; key (CF, A = 03H for Ctrl+C), and the rest of the key buffer is emptied
; here instead of by sKYBFC, looking for 03H (sKYBFC would drop it).
; @resident shared
; @param_count 0
; @calls sPRINT,sWORK,sFGETL,sSYSTEM
PUSH	BC
PUSH	HL
PUSH	DE

;----------------
;Breakを抑制
LD	HL,($0001)
LD	(WBOOTBK),HL
LD	HL,.zgetlbrk
LD	(00001H),HL
LD	(sSPBK),SP
;----------------

CALL	sFGETL
JR	NC,.zgetl2
CP	3		; sFGETL が溜まっていた Ctrl+C を読んだ (CF, A = 03H): IDE へ
JR	Z,.zgetlbrk
; sKYBFC の写し (キーの緩衝を空にする)。途中に Ctrl+C (03H) があれば IDE へ
LD	HL,0
LD	(sSUBPS),HL
.kbc
LD	E,$FF
LD	C,$06
CALL	sSYSTEM
OR	A
JR	Z,.kbcend
CP	3
JR	Z,.zgetlbrk
JR	.kbc
.kbcend

LD	DE,sKBFAD0
LD	A,80
LD	(DE),A
LD	C,GETS
CALL	sSYSTEM
.zgetl2
JR	.zgetnobrk

;----------------
;Break押されて飛んできた: SP とウォームブートの飛び先を戻して IDE へ (RR_BREAK)
.zgetlbrk
LD	HL,(sSPBK)
LD	SP,HL
LD	HL,(WBOOTBK)
LD	(00001H),HL
LD	A,RR_BREAK
JP	RT_RETURN
;----------------
.zgetnobrk

; WBOOTアドレスを戻す
LD	HL,(WBOOTBK)
LD	(00001H),HL

POP	DE
PUSH	DE
LD	B,80
LD	A,(sKBFADX)	;break
CP	$0D
JR	Z,.getp0
CP	9
JR	Z,.getp0
CP	$20
JR	NC,.getp0
LD	A,$1B
LD	(DE),A
INC	DE
DEC	B
JR	.getl2
.getp0
LD	A,(sXYADR)
OR	A
JR	Z,.getl0
LD	C,A
LD	HL,sPRBF
.getp1
LD	A,(HL)
INC	HL
LD	(DE),A
INC	DE
DEC	B
JR	Z,.getl3
DEC	C
JR	NZ,.getp1
.getl0
LD	HL,sKBFADX
.getl1
LD	A,(HL)
INC	HL
CP	9
JR	NZ,.getlt
LD	A,$20
JR	.getlt2
.getlt
CP	$20
JR	C,.getl2
.getlt2
LD	(DE),A
INC	DE
DJNZ	.getl1
JR	.getl3
.getl2
XOR	A
LD	(DE),A
INC	DE
DJNZ	.getl2
.getl3
POP	DE
POP	HL
POP	BC
LD	A,$0D
JP	sPRINT


; A COM the IDE writes (ESC W) and the output of ESC C run on their own, as
; slangc's: the compiler links them reading, for every fragment above that
; replaces one of the x1 runtime, the original (kept as NAME__ORIG by
; libpack) in its place. The frame check does nothing there.

; @name __IYCHK__ORIG
RET
