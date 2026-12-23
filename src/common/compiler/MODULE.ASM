; Compiler - #MODULE $addr PAGE n (docs/memory-map.md). On the FLOAT page
; (PG_COMP4), reached through C_FLOATOP as FLOAT.ASM is.
;
; A module's code is written at its run address (its 8K window) into its
; page, through PG_RAW (C_WINADDR, CV_MAPWIN). Its private VARs come first,
; from the window's start; the code follows them.
;
; Forward references chain through the code (S_AUX), by address: two
; modules in one window would mix. So at #MODULE the main program's chain
; heads are kept aside (MT_SAVE) and S_AUX cleared: the module's chains hold
; only its own addresses. At #END those are recorded with the module
; (MT_REC) and the main heads come back; the link fills the records with the
; module's page mapped (C_LINKMODREFS).
;
; PG_MODULE (PG_GSAVE: free while the compiler runs; the kernel copies the
; gate page there just before a run) holds:
MT_MODS         EQU WIN_BASE          ; module records (MR_*), 32 + one spare
MT_SAVE         EQU WIN_BASE+0210H          ; kept main chain heads: symbol, head
MT_SAVEMAX      EQU 636
MT_FUNC         EQU WIN_BASE+0C00H          ; the modules' functions: symbol, module
MT_FUNCMAX      EQU 256
MT_REC          EQU WIN_BASE+0F00H          ; the modules' chains: symbol, head, module
MT_RECMAX       EQU 870
; A module record:
MR_ORG          EQU 0               ; #MODULE's address (word)
MR_PAGE         EQU 2
MR_FLAGS        EQU 3               ; bit 0: not written (an error at #MODULE)
MR_END          EQU 4               ; the end of its code (word)
MR_LINE         EQU 6               ; the #MODULE line (word) and its source
MR_SRC          EQU 8
MR_MAINLINE     EQU 9               ; the text's line it comes from (the map) (word)
MR_SIZE         EQU 16
L_MODULES       EQU 32
; PG_CALLS (PG_DATA from 0100H; the #INCLUDE reader uses its byte 0): the
; calls, for the checks at the link. Per caller: 0, the caller, the callees
; (symbols; 0001H for the runtime's ZXN_MODULE).
CT_BASE         EQU WIN_BASE+0100H
CT_MAX          EQU (02000H-0100H)/2

; ---------------------------------------------------------------------------
; FOP_PPDIR (C_DIRECTIVE, the lexer): A = 4 #MODULE, 6 #ENDIF, 7 #END, after
; the name -> A = the token for the code pass, or 0: on to the next token
; (the prescan reads past these lines).
; #ENDIF / #END close the #MODULE opened at this #IF depth, else an #IF; with
; none open, T_MODEND (C_TOP: an #END alone).
F_PPDIR:
 CP 4
 JR Z,F_PPDIR_MODULE
 LD HL,CV_IFDEPTH
 LD A,(CV_PPMOD)                ; the #MODULE's depth + 1 (0: none)
 DEC A
 CP (HL)
 JR Z,F_PPDIR_MODEND
 LD A,(HL)
 SUB 1
 JR C,F_PPDIR_MODEND
 LD (HL),A
 JR F_PPDIR_SKIP
F_PPDIR_MODEND:
 XOR A
 LD (CV_PPMOD),A
 CALL C_PPEOL
 LD A,T_MODEND
 JR F_PPDIR_TOKEN
F_PPDIR_MODULE:
 LD A,(CV_IFDEPTH)
 INC A
 LD (CV_PPMOD),A
 LD A,T_MODULE                  ; its header: tokens for C_TOP
F_PPDIR_TOKEN:
 LD B,A
 LD A,(CV_PASS)
 DEC A
 LD A,B
 RET NZ
F_PPDIR_SKIP:
 CALL C_PPEOL
 XOR A
 RET

; ---------------------------------------------------------------------------
; The #MODULE header (C_TOP_MODULE): FOP_MODHEAD at T_MODULE, FOP_MODPAGE
; after the address, FOP_MODSTART after the page.

; FOP_MODHEAD: the #MODULE line, for its messages and its one-line header.
F_MODHEAD:
 CALL C_MAINLINE
 LD (CV_MODMLINE),HL
 LD HL,(CV_LINENO)
 LD (CV_MODLINE),HL
 LD A,(CV_SRC)
 LD (CV_MODSRC),A
 XOR A
 LD (CV_MODBAD),A
 LD A,(CV_TGFEAT)               ; a target without #MODULE: read, written nowhere
 AND TGF_MODULE
 RET NZ
 LD A,E_TARGET
 JP F_MODERR

; FOP_MODPAGE: HL = the address. -> NC: PAGE is the token, on the line;
; CF: it is not (reported; HL = 0).
F_MODPAGE:
 LD (CV_MODORG),HL
 CALL F_ONLINE
 JR NZ,F_MODPAGE_NONE
 LD A,(CV_TOK)
 CP T_ID
 JR NZ,F_MODPAGE_NONE
 LD HL,F_NAME_PAGE
 CALL F_ISNAME
 RET Z
F_MODPAGE_NONE:
 LD A,E_MODPAGE
 CALL F_MODERR
 LD HL,0
 SCF
 RET

; FOP_MODSTART: HL = the page. The rest of the line (RESIDENT, nothing
; else), the checks that need nothing from the link, then the module starts.
; -> CF: RESIDENT is the token (the front end reads past it).
; A module with an error is read, but written nowhere (CV_MAPWIN = 2).
F_MODSTART:
 LD (CV_MODPGW),HL
 XOR A
 LD (CV_MODRES),A
 CALL F_ONLINE
 JR NZ,F_MS_NEST
 LD A,(CV_TOK)
 CP T_ID
 JR NZ,F_MS_HEAD
 LD HL,F_NAME_RESIDENT          ; RESIDENT: the runtime is in the main
 CALL F_ISNAME                  ; program anyway
 JR NZ,F_MS_HEAD
 LD A,1
 LD (CV_MODRES),A
 JR F_MS_NEST
F_MS_HEAD:
 LD A,1                         ; the front end reads past it too
 LD (CV_MODRES),A
 LD A,E_MODHEAD
 CALL F_MODERR
F_MS_NEST:
 LD A,(CV_MODON)
 OR A
 JR Z,F_MS_COUNT
 LD A,E_MODNEST                 ; the open one goes on (this #END is its)
 CALL F_MODREPORT
 JP F_MS_RET
F_MS_COUNT:
 LD A,(CV_MODBAD)
 OR A
 JP NZ,F_MS_CHECKED
 LD A,(CV_MODN)
 CP L_MODULES
 LD A,E_MODMANY
 JP NC,F_MS_BAD
 ; the page: 30-55, 56-185 with CONST __RAM2MB
 LD HL,(CV_MODPGW)
 LD A,H
 OR A
 JR NZ,F_MS_RANGE
 LD A,L
 CP PG_USER_FIRST
 JR C,F_MS_RANGE
 CP PG_USER_LAST+1
 JR C,F_MS_USED
 CP PG_WIDE_LAST+1
 JR NC,F_MS_RANGE
 CALL K_IDEBLOCK
 LD DE,IDE_WIDE
 ADD HL,DE
 LD A,(HL)
 OR A
 JR NZ,F_MS_USED
F_MS_RANGE:
 LD A,E_MODRANGE
 JP F_MS_BAD
F_MS_USED:                      ; not another module's
 LD A,(CV_MODN)
 OR A
 JR Z,F_MS_DATA
 LD B,A
 LD HL,MT_MODS+MR_PAGE
 CALL F_MAPMODS
 LD A,(CV_MODPGW)
F_MS_USED_NEXT:
 CP (HL)
 JR Z,F_MS_USEDBY
 LD DE,MR_SIZE
 ADD HL,DE
 DJNZ F_MS_USED_NEXT
 JR F_MS_DATA
F_MS_USEDBY:
 LD A,E_MODUSED
 JP F_MS_BAD
F_MS_DATA:                      ; nor //#PAGE data (before the page is cleared)
 LD A,(CV_MODPGW)
 SUB PG_USER_FIRST
 CP 32
 JR NC,F_MS_WINDOW
 LD C,A
 SRL A
 SRL A
 SRL A
 LD E,A
 LD D,0
 CALL K_IDEBLOCK
 ADD HL,DE
 LD DE,IDE_DATAPG
 ADD HL,DE
 LD A,C
 AND 7
 LD B,A
 LD A,(HL)
 INC B
F_MS_DATA_BIT:
 RRCA
 DJNZ F_MS_DATA_BIT
 JR NC,F_MS_WINDOW
 LD A,E_MODDATA
 JR F_MS_BAD
F_MS_WINDOW:                    ; 0000H-3FFFH or 8000H-DFFFH (not 4000H-5FFFH:
 LD HL,(CV_MODORG)              ; docs/pages.md)
#IF MZ25_MOD_EMBEDDED == 1
 ; slash4000: one execution window, backed by 32 logical pages.
 LD A,H
 CP 0C0H
 JR NZ,F_MS_WINBAD
 LD A,L
 OR A
 JR Z,F_MS_HOLD
 JR F_MS_WINBAD
#ELSE
 LD A,H
 AND 0E0H
 CP 040H
 JR Z,F_MS_WINBAD
 CP 060H
 JR Z,F_MS_WINBAD
 CP 0E0H
 JR Z,F_MS_WINBAD
 OR A
 JR NZ,F_MS_HOLD
 LD A,H                         ; 0000H-1FFFH: from 0010H
 OR A
 JR NZ,F_MS_HOLD
 LD A,L
 CP 010H
 JR NC,F_MS_HOLD
 LD A,E_MODLOW0
 JR F_MS_BAD
#ENDIF
F_MS_WINBAD:
 LD A,E_MODWIN
 JR F_MS_BAD
F_MS_HOLD:                      ; 56-185: the kernel holds them all from now
 LD A,(CV_MODPGW)
 CP PG_WIDE_FIRST
 JR C,F_MS_CHECKED
 CALL K_WIDEHOLD
 JR NC,F_MS_CHECKED
 CALL K_WIDEFREE
 LD A,E_MODFREE
F_MS_BAD:
 CALL F_MODERR
F_MS_CHECKED:
 ; the record (a module past 32 uses the spare one)
 LD A,(CV_MODN)
 CP L_MODULES
 JR C,F_MS_INDEX
 LD A,L_MODULES
F_MS_INDEX:
 LD (CV_MODCUR),A
 CALL F_MODREC
 LD DE,(CV_MODORG)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,(CV_MODPGW)
 LD (HL),A
 INC HL
 LD A,(CV_MODBAD)
 LD (HL),A
 INC HL
 LD (HL),E                      ; (the end: #END)
 INC HL
 LD (HL),D
 INC HL
 LD DE,(CV_MODLINE)
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD A,(CV_MODSRC)
 LD (HL),A
 INC HL
 LD DE,(CV_MODMLINE)
 LD (HL),E
 INC HL
 LD (HL),D
 LD A,(CV_MODN)
 CP L_MODULES
 JR NC,F_MS_STATE
 INC A
 LD (CV_MODN),A
F_MS_STATE:                     ; the main program's output, WORK, scope
 LD HL,(CV_PC)
 LD (CV_MAINPC),HL
 LD HL,(CV_WORK)
 LD (CV_MAINWORK),HL
 LD HL,(CV_WOFF)
 LD (CV_MAINWOFF),HL
 LD A,(CV_VARSEEN)
 LD (CV_MAINVSEEN),A
 LD A,(CV_OVER)                 ; (past the window: C_EMIT reports it,
 LD (CV_MAINOVER),A             ; "Code does not fit")
 LD A,1
 LD (CV_MODON),A
 LD HL,(CV_MODORG)
 LD (CV_PC),HL
#IF MZ25_MOD_EMBEDDED == 1
 ; MZ: names remain private, storage stays in the shared WORK arena.
 LD (CV_MODLAST),HL
#ELSE
 LD (CV_WORK),HL
 LD (CV_MODLAST),HL
 LD HL,0
 LD (CV_WOFF),HL
#ENDIF
 XOR A
 LD (CV_MODVAR),A
 LD (CV_MODFROZEN),A
 LD HL,(CV_SYMTOP)
 LD (CV_LOCALMARK),HL
 LD (CV_MODMARK),HL
 ; the main program's chains aside
 LD HL,0
 LD (CV_MODSAVEN),HL
 LD HL,CD_SYM
F_MS_SAVE:
 CALL F_SYMEND
 JR NC,F_MS_SAVED
 CALL F_LIVE
 JR NZ,F_MS_SAVE_NEXT
 PUSH HL
 LD DE,S_AUX
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD A,D
 OR E
 JR Z,F_MS_SAVE_NONE
 XOR A
 LD (HL),A
 DEC HL
 LD (HL),A
 POP HL
 PUSH HL
 CALL F_SAVEPUT                 ; HL = symbol, DE = head
F_MS_SAVE_NONE:
 POP HL
F_MS_SAVE_NEXT:
 CALL C_SYMSKIP
 JR F_MS_SAVE
F_MS_SAVED:
 ; the page: cleared, then the output's window
 LD A,(CV_MODBAD)
 OR A
 JR Z,F_MS_PAGE
 LD (CV_OVER),A                 ; written nowhere: nothing more to report
 LD A,2
 JR F_MS_MAP
F_MS_PAGE:
 LD A,(CV_MODPGW)
 LD E,A
 CALL K_SETRAW
 LD A,0FFH
 LD (CV_WINPAGE),A
 LD E,PG_RAW
 CALL C_WIN
 LD HL,WIN_BASE
 LD DE,WIN_BASE+1
 LD BC,01FFFH
 LD (HL),0
 LDIR
 LD A,(CV_MODORG+1)
 AND 0E0H
 INC A
F_MS_MAP:
 LD (CV_MAPWIN),A
F_MS_RET:
 LD A,(CV_MODRES)
 RRA
 RET

; HL = symbol, DE = head: kept in MT_SAVE (more than MT_SAVEMAX cannot be:
; fewer symbols fit in CD_SYM; if so, the compile stops).
F_SAVEPUT:
 PUSH HL
 LD HL,(CV_MODSAVEN)
 PUSH HL
 INC HL
 LD (CV_MODSAVEN),HL
 LD BC,MT_SAVEMAX+1
 OR A
 SBC HL,BC
 POP HL
 JR NC,F_SAVEPUT_FULL
 ADD HL,HL
 ADD HL,HL
 LD BC,MT_SAVE
 ADD HL,BC
 CALL F_MAPMODS
 POP BC                         ; symbol
 LD (HL),C
 INC HL
 LD (HL),B
 INC HL
 LD (HL),E
 INC HL
 LD (HL),D
 RET
F_SAVEPUT_FULL:
 POP HL
 LD A,E_MODNAMES
 CALL F_MODREPORT
 JP C_FAILED

; ---------------------------------------------------------------------------
; FOP_MODTOP (C_TOP, before each top-level item): in a #MODULE, its VARs and
; ARRAYs come first, without = or :, in its window; then the code, after
; them. From its first function on, WORK is the main program's again (the
; functions' static arrays go there). No #ASM block at its top level. The
; end of the text before #END.
F_MODTOP:
 LD A,(CV_MODON)
 OR A
 RET Z
 LD A,(CV_MODVAR)
 OR A
 CALL NZ,F_MODVARDONE
 LD A,(CV_TOK)
 CP T_VAR
 JR Z,F_MODTOP_VAR
 CP T_ARRAY
 JR Z,F_MODTOP_VAR
 CP T_BYTE
 JR Z,F_MODTOP_VAR
 CP T_WORD
 JR Z,F_MODTOP_VAR
 CP T_FLOAT
 JR Z,F_MODTOP_VAR
 CP T_ASM
 JR Z,F_MODTOP_ASM
 CP T_ID                        ; a function, #END, the end: the private work
 JR Z,F_MODFREEZE               ; is complete
 CP T_MODEND
 JR Z,F_MODFREEZE
 OR A
 RET NZ
 CALL F_MODFREEZE
 JR F_MODTOP_EOF
F_MODTOP_VAR:
 LD HL,(CV_LINENO)
 LD (CV_MODVLINE),HL
 LD A,(CV_SRC)
 LD (CV_MODVSRC),A
 LD A,(CV_MODFROZEN)            ; after a function: an error now
 OR A
 JR NZ,F_MODTOP_LATE
 CALL F_PCMOVED
 JR NZ,F_MODTOP_LATE
 LD A,1
 LD (CV_MODVAR),A
 RET
F_MODTOP_LATE:
 LD A,E_MODVAR
 JP C_REPORT
F_MODTOP_ASM:
 LD A,E_MODASM
 JP C_REPORT
F_MODTOP_EOF:
 XOR A
 LD (CV_MODON),A
 LD A,E_MODOPEN
 JP F_MODREPORT

; The private work is complete: WORK is the main program's again.
F_MODFREEZE:
 LD A,(CV_MODFROZEN)
 OR A
 RET NZ
 INC A
 LD (CV_MODFROZEN),A
#IF MZ25_MOD_EMBEDDED == 0
 LD HL,(CV_MAINWORK)
 LD (CV_WORK),HL
 LD HL,(CV_MAINWOFF)
 LD (CV_WOFF),HL
 LD A,(CV_MAINVSEEN)
 LD (CV_VARSEEN),A
#ENDIF
 RET

; Z: no code since the last VAR (CV_PC = CV_MODLAST).
F_PCMOVED:
 LD HL,(CV_PC)
 LD DE,(CV_MODLAST)
 OR A
 SBC HL,DE
 RET

; The VAR / ARRAY just read: CV_PC did not move (no = data), each private
; name is in the private work (no : address), the window holds it. The code
; starts after it.
F_MODVARDONE:
 XOR A
 LD (CV_MODVAR),A
 CALL F_PCMOVED
 JR NZ,F_MVD_BAD
 LD HL,(CV_WORK)
 LD DE,(CV_WOFF)
 ADD HL,DE
 LD (CV_MODLAST),HL
 LD HL,(CV_MODMARK)
F_MVD_SYM:
 CALL F_SYMEND
 JR NC,F_MVD_FIT
 CALL C_SYMKIND
 CP SK_GVAR
 JR NZ,F_MVD_NEXT
 CALL C_SYMFLAGS
 AND SF_DEFER
 JR NZ,F_MVD_BAD
 CALL C_SYMVALUE
 PUSH HL
 LD HL,(CV_WORK)
 SCF
 SBC HL,DE                      ; CF: value >= CV_WORK
 POP HL
 JR NC,F_MVD_BAD
 PUSH HL
 LD HL,(CV_MODLAST)
 SCF
 SBC HL,DE                      ; CF: value >= the end
 POP HL
 JR C,F_MVD_BAD
F_MVD_NEXT:
 CALL C_SYMSKIP
 JR F_MVD_SYM
F_MVD_FIT:
#IF MZ25_MOD_EMBEDDED == 1
 ; Keep the next declaration check anchored at the code origin.
 LD HL,(CV_PC)
 LD (CV_MODLAST),HL
 RET
#ELSE
 LD A,(CV_MODBAD)
 OR A
 JR NZ,F_MVD_SET
 LD HL,(CV_MODLAST)
 CALL F_FITS
 JR NC,F_MVD_SET
 LD A,1                         ; reported once (the code after it: not
 LD (CV_MODBAD),A               ; "Code does not fit" again)
 LD (CV_OVER),A
 LD A,E_MODFIT
 CALL F_MODVREPORT
F_MVD_SET:
 LD HL,(CV_MODLAST)
 LD (CV_PC),HL
 RET
#ENDIF
F_MVD_BAD:
 LD A,E_MODVAR
 CALL F_MODVREPORT
 LD HL,(CV_PC)                  ; the code goes on from here
 LD (CV_MODLAST),HL
 RET

; HL = an end (exclusive) in the current module -> CF: past its window (or
; before its start).
F_FITS:
 EX DE,HL
 LD HL,(CV_MODORG)
 LD A,H
 AND 0E0H
 ADD A,020H
 LD H,A
 LD L,0                         ; HL = the window's end (0 for E000H: none)
 OR A
 SBC HL,DE                      ; CF: end > window end
 RET C
 LD HL,(CV_MODORG)
 EX DE,HL
 OR A
 SBC HL,DE                      ; CF: end < start
 RET

; ---------------------------------------------------------------------------
; FOP_MODEND (C_TOP, T_MODEND).
F_MODEND:
 LD A,(CV_MODON)
 OR A
 LD A,E_MODEND
 JP Z,C_REPORT
 ; the window holds it (not checked again for a module with an error, or
 ; whose code went past the window: C_EMIT reported it as it went, and
 ; CV_PC may have come round past FFFFH)
 LD A,(CV_MODBAD)
 LD HL,CV_OVER
 OR (HL)
 JR NZ,F_ME_FITS
 LD HL,(CV_PC)
 CALL F_FITS
 JR NC,F_ME_FITS
 LD A,E_MODFIT
 CALL C_REPORT
F_ME_FITS:
 LD A,(CV_MODCUR)
 CALL F_MODREC
 LD DE,MR_END
 ADD HL,DE
 LD DE,(CV_PC)
 LD (HL),E
 INC HL
 LD (HL),D
 ; the main program's output again (its chains are filled below)
 XOR A
 LD (CV_MAPWIN),A
 ; the private names go
 LD HL,(CV_MODMARK)
 LD (CV_LOCALMARK),HL
 CALL C_DROPLOCALS
 ; the module's chains recorded, the main program's back
 LD HL,0
 LD (CV_MODSAVEI),HL
 LD HL,CD_SYM
F_ME_SYM:
 CALL F_SYMEND
 JP NC,F_ME_FUNCS
 CALL F_CHAINKIND
 JP NZ,F_ME_NEXT
 PUSH HL
 CALL F_SAVEGET                 ; DE = the main head kept for it (or 0)
 POP HL
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR Z,F_ME_LIVE
 LD A,D                         ; defined in the module: the main program's
 OR E                           ; references to it
 JR Z,F_ME_NEXT
 PUSH HL
 PUSH DE
 CALL C_SYMVALUE
 POP HL
 CALL C_RESOLVE
 POP HL
 JR F_ME_NEXT
F_ME_LIVE:
 PUSH HL
 PUSH DE
 LD DE,S_AUX
 ADD HL,DE
 LD C,(HL)
 INC HL
 LD B,(HL)                      ; BC = the module's chain
 POP DE
 LD (HL),D                      ; the main one back
 DEC HL
 LD (HL),E
 POP HL
 LD A,B
 OR C
 JR Z,F_ME_NEXT
 LD A,(CV_MODBAD)               ; (a module not written: nothing to fill)
 OR A
 JR NZ,F_ME_NEXT
 CALL C_SYMKIND                 ; a runtime name: the link places its piece
 CP SK_RUNTIME
 LD A,SF_DEFER
 CALL Z,C_SETFLAG
 PUSH HL
 CALL F_RECPUT                  ; HL = symbol, BC = chain
 POP HL
F_ME_NEXT:
 CALL C_SYMSKIP
 JP F_ME_SYM
F_ME_FUNCS:
 ; its functions, for the call checks: defined in [MR_ORG, CV_PC), not an
 ; earlier module's
 LD A,(CV_MODBAD)
 OR A
 JR NZ,F_ME_STATE
 LD HL,CD_SYM
F_ME_FUNC:
 CALL F_SYMEND
 JR NC,F_ME_STATE
 CALL C_SYMKIND                 ; (and its #ASM labels: a MACHINE f:label
 CP SK_FUNC                     ; is the label's module's, FOP_FUNCLABEL)
 JR Z,F_ME_FUNC_KIND
 CP SK_ASMLABEL
 JR NZ,F_ME_FUNC_NEXT
F_ME_FUNC_KIND:
 CALL C_SYMFLAGS
 AND SF_DEFINED
 JR Z,F_ME_FUNC_NEXT
 CALL C_SYMVALUE
 PUSH HL
 LD HL,(CV_MODORG)
 EX DE,HL
 OR A
 SBC HL,DE                      ; value - start
 JR C,F_ME_FUNC_NOT
 ADD HL,DE
 LD DE,(CV_PC)
 OR A
 SBC HL,DE                      ; value - end
 JR NC,F_ME_FUNC_NOT
 POP HL
 PUSH HL
 CALL F_FUNCOF                  ; CF: not in MT_FUNC yet
 CALL C,F_FUNCPUT
F_ME_FUNC_NOT:
 POP HL
F_ME_FUNC_NEXT:
 CALL C_SYMSKIP
 JR F_ME_FUNC
F_ME_STATE:                     ; (WORK: F_MODFREEZE)
 LD HL,(CV_MAINPC)
 LD (CV_PC),HL
 LD A,(CV_MAINOVER)
 LD (CV_OVER),A
 XOR A
 LD (CV_MODON),A
 RET

; HL = symbol -> DE = the main chain head kept for it at #MODULE, or 0.
; MT_SAVE is in symbol order: CV_MODSAVEI walks it along CD_SYM.
F_SAVEGET:
 LD DE,0
 PUSH HL
 LD HL,(CV_MODSAVEI)
 LD BC,(CV_MODSAVEN)
 OR A
 SBC HL,BC
 POP BC                         ; BC = symbol
 RET NC
 LD HL,(CV_MODSAVEI)
 ADD HL,HL
 ADD HL,HL
 LD DE,MT_SAVE
 ADD HL,DE
 CALL F_MAPMODS
 LD A,(HL)
 INC HL
 CP C
 JR NZ,F_SAVEGET_NONE
 LD A,(HL)
 CP B
 JR NZ,F_SAVEGET_NONE
 INC HL
 LD E,(HL)
 INC HL
 LD D,(HL)
 LD HL,(CV_MODSAVEI)
 INC HL
 LD (CV_MODSAVEI),HL
 RET
F_SAVEGET_NONE:
 LD DE,0
 RET

; HL = symbol, BC = the module's chain head: recorded (MT_REC).
F_RECPUT:
 PUSH HL
 LD HL,(CV_MODRECN)
 LD DE,MT_RECMAX
 OR A
 SBC HL,DE
 JR NC,F_RECPUT_FULL
 ADD HL,DE
 PUSH HL
 INC HL
 LD (CV_MODRECN),HL
 POP HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,HL
 ADD HL,DE                      ; * 5
 LD DE,MT_REC
 ADD HL,DE
 CALL F_MAPMODS
 POP DE
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 LD (HL),C
 INC HL
 LD (HL),B
 INC HL
 LD A,(CV_MODCUR)
 LD (HL),A
 RET
F_RECPUT_FULL:
 POP HL
 LD A,(CV_MODFULL)              ; once
 OR A
 RET NZ
 INC A
 LD (CV_MODFULL),A
 LD A,E_MODREFS
 JP C_REPORT

; HL = function -> CF: not in MT_FUNC; else A = its module. Keeps HL.
F_FUNCOF:
 PUSH HL
 LD B,H
 LD C,L
 LD HL,(CV_MODFUNCN)
 LD A,H
 OR L
 SCF
 JR Z,F_FUNCOF_END
 EX DE,HL                       ; DE = count
 LD HL,MT_FUNC
 CALL F_MAPMODS
F_FUNCOF_NEXT:
 LD A,(HL)
 INC HL
 CP C
 JR NZ,F_FUNCOF_SKIP
 LD A,(HL)
 CP B
 JR NZ,F_FUNCOF_SKIP
 INC HL
 LD A,(HL)
 OR A                           ; NC
 JR F_FUNCOF_END
F_FUNCOF_SKIP:
 INC HL
 INC HL
 DEC DE
 LD A,D
 OR E
 JR NZ,F_FUNCOF_NEXT
 SCF
F_FUNCOF_END:
 POP HL
 RET

; FOP_FUNCLABEL (A_FIXUP, MACHINE f:label): HL = the function, DE = the
; label or its alias. The label's module, if any, is the function's.
F_FUNCLABEL:
 EX DE,HL
 CALL C_SYMKIND
 CP SK_ALIAS                    ; an alias: the label (or alias) it names
 EX DE,HL
 JR NZ,F_FUNCLABEL_LABEL
 PUSH HL
 EX DE,HL
 LD DE,S_COUNT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 POP HL
 JR F_FUNCLABEL
F_FUNCLABEL_LABEL:
 EX DE,HL                       ; f "calls" its label
 CALL F_CALLEDGE
 EX DE,HL
 PUSH HL
 EX DE,HL
 CALL F_FUNCOF                  ; A = the label's module, CF: none
 POP HL
 RET C
 JR F_FUNCPUTA

; HL = function (or #ASM label) of the current module: into MT_FUNC.
F_FUNCPUT:
 LD A,(CV_MODCUR)
; A = module.
F_FUNCPUTA:
 PUSH AF
 PUSH HL
 LD HL,(CV_MODFUNCN)
 LD DE,MT_FUNCMAX
 OR A
 SBC HL,DE
 JR NC,F_FUNCPUT_FULL
 ADD HL,DE
 PUSH HL
 INC HL
 LD (CV_MODFUNCN),HL
 POP HL
 LD D,H
 LD E,L
 ADD HL,HL
 ADD HL,DE                      ; * 3
 LD DE,MT_FUNC
 ADD HL,DE
 CALL F_MAPMODS
 POP DE
 LD (HL),E
 INC HL
 LD (HL),D
 INC HL
 POP AF
 LD (HL),A
 RET
F_FUNCPUT_FULL:
 POP HL
 POP AF
 LD A,(CV_MODFULL+1)            ; once
 OR A
 RET NZ
 INC A
 LD (CV_MODFULL+1),A
 LD A,E_MODFUNCS
 JP C_REPORT

; ---------------------------------------------------------------------------
; FOP_MODMAP: A = module + 1, or 0: the output is that module's window (its
; page at PG_RAW; nowhere for a module not written), or the main program's.
; Keeps BC, DE, HL.
F_MODMAP:
 PUSH HL
 PUSH DE
 PUSH BC
 OR A
 JR Z,F_MODMAP_SET
 DEC A
 CALL F_MODREC
 INC HL
 LD D,(HL)                      ; the address's high byte
 INC HL
 LD E,(HL)                      ; the page
 INC HL
 LD A,(HL)
 OR A
 LD A,2
 JR NZ,F_MODMAP_SET
 CALL K_SETRAW
 LD A,0FFH
 LD (CV_WINPAGE),A
 LD A,D
 AND 0E0H
 INC A
F_MODMAP_SET:
 LD (CV_MAPWIN),A
 POP BC
 POP DE
 POP HL
 RET

; ---------------------------------------------------------------------------
; FOP_CALL: HL = the function (SK_FUNC), #ASM label (or alias) or runtime
; name called in the code pass, by the function being compiled (CV_FUNC):
; into PG_CALLS for the checks at the link (C_LINKCALLS). Only functions,
; labels and the runtime's ZXN_MODULE. Keeps every register.
F_CALL:
 PUSH AF
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,(CV_PASS)
 CP 2
 JP NZ,F_CALL_END
 LD A,(CV_CALLFULL)
 OR A
 JP NZ,F_CALL_END
 LD DE,(CV_FUNC)                ; the caller: the function, or in #ASM its
 LD A,(CV_INASM)                ; block's unit (CV_ASMUNIT)
 OR A
 JR Z,F_CALL_FROM
 LD DE,(CV_ASMUNIT)
F_CALL_FROM:                    ; (DE = the caller: FOP_CALLBY)
 LD (CV_CALLFROM),DE
 LD A,D
 OR E
 JR Z,F_CALL_END
F_CALL_KIND:
 CALL C_SYMKIND
 CP SK_ALIAS                    ; an alias: the #ASM label it names
 JR NZ,F_CALL_NOTALIAS
 LD DE,S_COUNT
 ADD HL,DE
 LD E,(HL)
 INC HL
 LD D,(HL)
 EX DE,HL
 JR F_CALL_KIND
F_CALL_NOTALIAS:
 CP SK_FUNC
 JR Z,F_CALL_FUNC
 CP SK_ASMLABEL                 ; (a #MODULE's labels are in MT_FUNC)
 JR Z,F_CALL_FUNC
 CP SK_RUNTIME
 JR NZ,F_CALL_END
 LD DE,S_LEN                    ; "!ZXN_MODULE": 0001H (runtime names move)
 ADD HL,DE
 LD DE,F_NAME_MODMAP
 ; Compare the length byte and the name (!MZ_MODULE or !ZXN_MODULE).
#IF MZ25_MOD_EMBEDDED == 1
 LD B,11
#ELSE
 LD B,12
#ENDIF
F_CALL_NAME:
 LD A,(DE)
 CP (HL)
 JR NZ,F_CALL_END
 INC HL
 INC DE
 DJNZ F_CALL_NAME
 LD HL,1
F_CALL_FUNC:
 LD (CV_CALLEE),HL
 LD HL,(CV_CALLN)               ; room for 0, caller, callee
 LD DE,CT_MAX-3
 OR A
 SBC HL,DE
 JR C,F_CALL_ROOM
 LD A,1
 LD (CV_CALLFULL),A
 JR F_CALL_END
F_CALL_ROOM:
 LD E,PG_CALLS
 CALL C_WIN
 LD HL,(CV_CALLFROM)
 LD DE,(CV_CALLER)
 OR A
 SBC HL,DE
 JR Z,F_CALL_SAME
 LD HL,0
 CALL F_CALLPUT
 LD HL,(CV_CALLFROM)
 LD (CV_CALLER),HL
 CALL F_CALLPUT
 LD HL,0
 LD (CV_CALLLAST),HL
F_CALL_SAME:
 LD HL,(CV_CALLEE)
 LD DE,(CV_CALLLAST)
 OR A
 SBC HL,DE
 JR Z,F_CALL_END
 ADD HL,DE
 LD (CV_CALLLAST),HL
 CALL F_CALLPUT
F_CALL_END:
 POP HL
 POP DE
 POP BC
 POP AF
 RET
; FOP_CALLBY (A_EQU): DE = the caller (NAME EQU f: NAME), HL = what it
; names; as FOP_CALL. Keeps every register.
F_CALLBY:
 PUSH AF
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,(CV_PASS)
 CP 2
 JP NZ,F_CALL_END
 LD A,(CV_CALLFULL)
 OR A
 JP NZ,F_CALL_END
 JP F_CALL_FROM

; DE = caller, HL = callee (a function or #ASM label): one more call.
; Keeps every register.
F_CALLEDGE:
 PUSH AF
 PUSH BC
 PUSH DE
 PUSH HL
 LD A,(CV_CALLFULL)
 OR A
 JR NZ,F_CALL_END
 LD (CV_CALLFROM),DE
 JR F_CALL_FUNC

; FOP_ASMLABEL (A_HERE, the code pass): HL = a #ASM label placed. A block
; and its function are one: the label "calls" the function (or, at the top
; level, the block's first label), and the block's CALLs are that one's
; (CV_ASMUNIT, set by A_BLOCK).
F_ASMLABEL:
 LD DE,(CV_ASMUNIT)
 LD A,D
 OR E
 JR Z,F_ASMLABEL_FIRST
 EX DE,HL
 JR F_CALLEDGE
F_ASMLABEL_FIRST:
 LD (CV_ASMUNIT),HL
 RET

; HL = a word into PG_CALLS (mapped).
F_CALLPUT:
 EX DE,HL
 LD HL,(CV_CALLN)
 PUSH HL
 INC HL
 LD (CV_CALLN),HL
 POP HL
 ADD HL,HL
 LD BC,CT_BASE
 ADD HL,BC
 LD (HL),E
 INC HL
 LD (HL),D
 RET

; ---------------------------------------------------------------------------
; Helpers.

; A = module -> HL = its record, PG_MODULE mapped. Keeps BC, DE.
F_MODREC:
 LD L,A
 LD H,0
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 ADD HL,HL
 PUSH DE
 LD DE,MT_MODS
 ADD HL,DE
 POP DE
; PG_MODULE at MMU7. Keeps every register but F.
F_MAPMODS:
 PUSH DE
 LD E,PG_MODULE
 CALL C_WIN
 POP DE
 RET

; Z: the current token is on the #MODULE line.
F_ONLINE:
 LD A,(CV_SRC)
 LD HL,CV_MODSRC
 CP (HL)
 RET NZ
 LD HL,(CV_LINENO)
 LD DE,(CV_MODLINE)
 OR A
 SBC HL,DE
 RET

; HL = name (length byte + chars) -> Z: CD_NAME is it. NC.
F_ISNAME:
 LD DE,CD_NAME
 LD B,(HL)
 INC B
F_ISNAME_NEXT:
 LD A,(DE)
 XOR (HL)
 RET NZ
 INC HL
 INC DE
 DJNZ F_ISNAME_NEXT
 RET

; HL = symbol -> NC at the end of the symbols (CV_SYMTOP).
F_SYMEND:
 LD DE,(CV_SYMTOP)
 OR A
 SBC HL,DE
 ADD HL,DE
 RET

; HL = symbol -> Z: its S_AUX chains the references to it until it is
; placed: a runtime name, ^r, a VAR at a #ASM label, a function, a #ASM
; label or its alias. Keeps HL.
F_CHAINKIND:
 CALL C_SYMKIND
 CP SK_GVAR
 JR Z,F_CHAINKIND_VAR
 CP SK_RUNTIME
 RET Z
 CP SK_REGVAR
 RET Z
 CP SK_FUNC
 RET Z
 CP SK_ASMLABEL
 RET Z
 CP SK_ALIAS
 RET
F_CHAINKIND_VAR:                ; (at a runtime name, SF_RTAT: its uses are
 CALL C_SYMFLAGS                ;  on the runtime name's chain, S_AUX is
 AND SF_DEFER+SF_RTAT           ;  a[i][j]'s row stride)
 XOR SF_DEFER
 RET
; Z: and not placed yet (its chain is live). Keeps HL.
F_LIVE:
 CALL F_CHAINKIND
 RET NZ
 CALL C_SYMFLAGS
 AND SF_DEFINED
 RET

; A = error, at the #MODULE line; the module is not written.
F_MODERR:
 LD B,A
 LD A,1
 LD (CV_MODBAD),A
 LD A,B
; A = error, at the #MODULE line.
F_MODREPORT:
 LD HL,(CV_MODLINE)
 LD DE,(CV_MODSRC)
 JR F_REPORTAT
; A = error, at the VAR line just read.
F_MODVREPORT:
 LD HL,(CV_MODVLINE)
 LD DE,(CV_MODVSRC)
; A = error, HL = line, E = source.
F_REPORTAT:
 LD B,A
 PUSH HL
 LD HL,(CV_LINENO)
 EX (SP),HL
 LD (CV_LINENO),HL
 LD A,(CV_SRC)
 PUSH AF
 LD A,E
 LD (CV_SRC),A
 LD A,B
 CALL C_REPORT
 POP AF
 LD (CV_SRC),A
 POP HL
 LD (CV_LINENO),HL
 RET

F_NAME_PAGE:     DB 4,"PAGE"
F_NAME_RESIDENT: DB 8,"RESIDENT"
#IF MZ25_MOD_EMBEDDED == 1
F_NAME_MODMAP:   DB 10,"!MZ_MODULE"
#ELSE
F_NAME_MODMAP:   DB 11,"!ZXN_MODULE"
#ENDIF
