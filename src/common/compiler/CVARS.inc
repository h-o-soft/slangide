; Compiler data page PG_CDATA, mapped at MMU6 (C000H-DFFFH) while the
; compiler runs. Everything the compiler keeps lives here; the stack is at
; the top of the page.

CD_LINE         EQU CDATA_BASE+0000H          ; current source line, NUL-terminated (256)
CD_STR          EQU CDATA_BASE+0100H          ; string token: length byte + bytes (256)
CD_NAME         EQU CDATA_BASE+0200H          ; identifier token: length + up to 32 chars + NUL
CD_NAMESAVE     EQU CDATA_BASE+0228H          ; CD_NAME kept during a runtime lookup or a peek
CD_RTNAME       EQU CDATA_BASE+0250H          ; runtime name as the library spells it (34)
CD_HASH         EQU CDATA_BASE+0400H          ; 128 symbol hash heads (word each)
CD_PLACE        EQU CDATA_BASE+0500H          ; link: address of runtime pieces 0-255 (words)
CD_PLACEHI      EQU CDATA_BASE+0000H          ;  and of 256-511: CD_LINE and CD_STR, not used
                                    ;  once the link starts (link, map)
CD_USED         EQU CDATA_BASE+0700H          ; link: used-piece bitmap (512 bits, in one 256)
CD_WORKS        EQU CDATA_BASE+0800H          ; link: address of each @works entry (128 words)
CD_PADFROM      EQU CDATA_BASE+0740H          ; link's copy: where the last piece ended (word;
                                    ;  0740H-079FH is free)
CD_NINIT        EQU CDATA_BASE+0742H          ; link: the init pieces used (word)
SLB_PIECES      EQU 512                       ; the link's tables hold this many pieces,
SLB_WORKS       EQU 128                       ;  @works (tools/build.py checks the SLBs)
; ---- #MODULE (C7A0H-C7FFH). C_MAIN clears it ------------------------------
CV_MAPWIN       EQU CDATA_BASE+07A0H          ; the module's window: (address AND 0E0H) + 1;
                                    ;  0 none (U4..U7), 2 a module not written
CV_IFDEPTH      EQU CDATA_BASE+07A1H          ; #IFs open in the text read (PREPROC.ASM)
CV_PPMOD        EQU CDATA_BASE+07A2H          ; 1: a #MODULE is open in the text read
CV_MODBASE      EQU CDATA_BASE+07A3H          ; CV_IFDEPTH at its #MODULE line
CV_HASMOD       EQU CDATA_BASE+07A4H          ; 1: the text has a #MODULE (from the prescan)
CV_MODON        EQU CDATA_BASE+07A5H          ; 1 in a #MODULE (the code pass)
CV_MODTBL       EQU CDATA_BASE+07A6H          ; link: __MODTBL (word)
CV_MODN         EQU CDATA_BASE+07A8H          ; modules read (up to L_MODULES)
CV_MODCUR       EQU CDATA_BASE+07A9H          ; the current one (its record)
CV_MODLINE      EQU CDATA_BASE+07AAH          ; its #MODULE line (word) and source
CV_MODSRC       EQU CDATA_BASE+07ACH
CV_MODORG       EQU CDATA_BASE+07ADH          ; its address (word)
CV_MODPGW       EQU CDATA_BASE+07AFH          ; its page (word, as read)
CV_MODLAST      EQU CDATA_BASE+07B1H          ; where its code starts (after its VARs) (word)
CV_MODMARK      EQU CDATA_BASE+07B3H          ; its private names start here (word)
CV_MAINPC       EQU CDATA_BASE+07B5H          ; the main program's CV_PC (word),
CV_MAINWORK     EQU CDATA_BASE+07B7H          ;  CV_WORK (word),
CV_MAINWOFF     EQU CDATA_BASE+07B9H          ;  CV_WOFF (word),
CV_MAINVSEEN    EQU CDATA_BASE+07BBH          ;  CV_VARSEEN
CV_MAINOVER     EQU CDATA_BASE+07BCH          ;  and CV_OVER
CV_MODSAVEN     EQU CDATA_BASE+07BDH          ; main chain heads kept aside (word)
CV_MODSAVEI     EQU CDATA_BASE+07BFH          ; #END: the next one to give back (word)
CV_MODFUNCN     EQU CDATA_BASE+07C1H          ; the modules' functions (word)
CV_MODRECN      EQU CDATA_BASE+07C3H          ; the modules' chains (word)
CV_MODFULL      EQU CDATA_BASE+07C5H          ; MT_REC, MT_FUNC full (reported once) (2)
CV_CALLN        EQU CDATA_BASE+07C7H          ; PG_CALLS: words (word)
CV_CALLER       EQU CDATA_BASE+07C9H          ;  the last caller (word)
CV_CALLEE       EQU CDATA_BASE+07CBH          ;  this callee (word)
CV_CALLLAST     EQU CDATA_BASE+07CDH          ;  the last callee (word)
CV_CALLFULL     EQU CDATA_BASE+07CFH          ;  1: full (the checks cannot be made)
CV_MODBAD       EQU CDATA_BASE+07D0H          ; 1: the current module is not written
CV_MODRES       EQU CDATA_BASE+07D1H          ; 1: RESIDENT on its line
CV_MODVAR       EQU CDATA_BASE+07D2H          ; 1: a VAR / ARRAY read, to check
CV_MODVLINE     EQU CDATA_BASE+07D3H          ;  its line (word) and source
CV_MODVSRC      EQU CDATA_BASE+07D5H
CV_MODFROZEN    EQU CDATA_BASE+07D6H          ; 1: its private work is complete
CV_LMI          EQU CDATA_BASE+07D7H          ; link (LINK.ASM): the module checked
CV_LMN          EQU CDATA_BASE+07D8H          ;  a count (word)
CV_LMCALLER     EQU CDATA_BASE+07DAH          ;  the caller read (word)
CV_LMREC        EQU CDATA_BASE+07E0H          ;  a module record (MR_SIZE)
CV_MODMLINE     EQU CDATA_BASE+07DCH          ; the #MODULE line in the text (an #INCLUDE's line) (word)
CV_ASMUNIT      EQU CDATA_BASE+07DEH          ; #ASM: its function, or its first label (word)
CV_CALLFROM     EQU CDATA_BASE+07F0H          ; FOP_CALL: the caller (word)
; ---- the target (C_TARGET, TARGET.ASM; from its row of targets.inc) -------
CV_TGROW        EQU CDATA_BASE+07F2H          ; the row (word)
CV_ENVTYPE      EQU CDATA_BASE+07F4H          ; #IF ENV_TYPE (word)
CV_OSTYPE       EQU CDATA_BASE+07F6H          ; #IF OS_TYPE (word)
CV_TGLIMIT      EQU CDATA_BASE+07F8H          ; the code ends below this (word)
CV_TGMIN        EQU CDATA_BASE+07FAH          ; ORG and WORK from this on (word)
CV_TGFEAT       EQU CDATA_BASE+07FCH          ; TGF_* (byte)
CV_TGSEEN       EQU CDATA_BASE+07FDH          ; 1: a // target: line was read
                                    ; C7FEH-C7FFH free
; Only the MZ-2500 layout opts into file-backed #MODULE pages.
#IF !exists(MZ25_MOD_EMBEDDED)
MZ25_MOD_EMBEDDED    EQU 0
#ENDIF
PG_MODULE       EQU PG_GSAVE        ; the module tables (MODULE.ASM)
PG_CALLS        EQU PG_DATA         ; the calls, from 0100H (MODULE.ASM)
CD_BUF          EQU CDATA_BASE+0900H          ; link and map: 256-byte buffer
CD_SYM          EQU CDATA_BASE+0A00H          ; symbol entries grow up from here
CD_SYMEND       EQU CSYM_END                  ; (the host's layout.inc: CSYM_END, CSTK_*)
CD_NEXOUT       EQU CSYM_END                  ; A: 1 = linking for a stand-alone NEX
CD_NEXNAME      EQU CSYM_END+1                ; A: a runtime name + __NEX / __ORIG (40)
CD_STACK_LOW    EQU CSTK_LOW                  ; compiler stack (the Next: D900H-DFFFH;
CD_STACK_TOP    EQU CSTK_TOP                  ;  the x1: in the screen's copy, 3780H-3EFFH)

; ---- FLOAT and the MMU5 overlay (C272H-C27FH) ---------------------------
CV_F            EQU CDATA_BASE+0272H
CV_OVL          EQU CV_F+0          ; the page at MMU5 (C_OVERLAY)
CV_FOP          EQU CV_F+1          ; C_FLOATOP: the operation
CV_TYPE         EQU CV_F+2          ; the expression's type: 0 integer, 1 FLOAT
CV_VALA         EQU CV_F+3          ; a FLOAT constant: A (CV_VAL holds HL)
CV_FNUM         EQU CV_F+4          ; T_FNUM: its f24 (L, H, A)
CV_LVALA        EQU CV_F+7          ; C_COMBINE: the left operand's A (constant)
CV_LTYPE        EQU CV_F+8          ; and its type
CV_DFLOAT       EQU CV_F+9          ; declaring: 1 FLOAT, 2 FLOAT list items
CV_PFPEND       EQU CV_F+10         ; prescan: FLOAT read before this name
CV_PFMASK       EQU CV_F+11         ; prescan: FLOAT parameters (S_TYPE)
CV_PFBYTES      EQU CV_F+12         ; prescan: bytes of the parameters
CV_MAPSKIP      EQU CV_F+13         ; 1: a file read was named SOURCE.MAP (FOP_NOTMAP)
CV_FEND         EQU CV_F+14         ; (up to C27FH)

; ---- variables (C280H-C3FFH) ------------------------------------------------
CV              EQU CDATA_BASE+0280H
CV_TOK          EQU CV+000H         ; token code (T_*)
CV_TOKVAL       EQU CV+001H         ; number value (word)
CV_LINEPTR      EQU CV+003H         ; next character in CD_LINE
CV_LINENO       EQU CV+005H         ; line number of CD_LINE (word)
CV_TEXTPOS      EQU CV+007H         ; text offset of the next line (word)
CV_TEXTLEN      EQU CV+009H         ; text length (word)
CV_LINEPOS      EQU CV+00BH         ; text offset of CD_LINE (word)
CV_COMMENT      EQU CV+00DH         ; 1 inside /* */, 2 inside (* *)
CV_EOF          EQU CV+00EH         ; 1 when the text is exhausted
CV_WINPAGE      EQU CV+00FH         ; logical page at MMU7 (0FFH = unknown)
CV_PC           EQU CV+010H         ; output address (word)
CV_ORG          EQU CV+012H         ; ORG (word)
CV_WORK         EQU CV+014H         ; WORK (word)
CV_WOFF         EQU CV+016H         ; next free byte of WORK for user globals (word)
CV_OVER         EQU CV+018H         ; 1 once the output has left the user area
CV_ERRORS       EQU CV+019H         ; number of errors
CV_ERRSP        EQU CV+01AH         ; stack at the start of the current statement
CV_SYMTOP       EQU CV+01CH         ; first free byte of the symbol area (word)
CV_LOCALMARK    EQU CV+01EH         ; symbols at or above this are local (word)
CV_PASS         EQU CV+020H         ; 1 = prescan, 2 = code
CV_CONST        EQU CV+021H         ; expression state: 1 = constant in CV_VAL
CV_VAL          EQU CV+022H         ; constant value (word)
CV_FUNC         EQU CV+024H         ; symbol of the function being compiled (word)
CV_FRAME        EQU CV+026H         ; frame size of that function
CV_NPARAM       EQU CV+027H         ; its parameter count
CV_LOCALS       EQU CV+028H         ; bytes of locals allocated so far
CV_LOOPS        EQU CV+029H         ; loop nesting
CV_CODESEEN     EQU CV+02AH         ; 1 once code or a global was placed
CV_VARSEEN      EQU CV+02BH         ; 1 once a variable was placed in WORK
CV_SCAN         EQU CV+02DH         ; prescan: VAR names counted in the current body
CV_IYSIZE       EQU CV+02EH         ; IY area size (word)
CV_STACKTOP     EQU CV+030H         ; initial SP (word)
CV_CODEEND      EQU CV+032H         ; end of user code (word)
CV_RTEND        EQU CV+034H         ; end of the runtime and RUNTIME_INIT (word)
CV_RTINIT       EQU CV+036H         ; RUNTIME_INIT address (word)
CV_WORKEND      EQU CV+038H         ; end of the works (word)
CV_IYWORK       EQU CV+03AH         ; __IYWORK (word)
CV_TMP          EQU CV+03CH         ; scratch (8 bytes)
CV_SLBNAME      EQU CV+044H         ; name C_SLBLOOKUP looks for (word)
CV_SLBFLAGS     EQU CV+046H         ; flags of the name it found
SLB_CALLEE      EQU 002H            ;  the callee clears its stack arguments
SLB_ENTRY       EQU 008H            ;  an entry point (@name, @alias)
CV_NPIECES      EQU CV+047H         ; pieces in the SLB (word)
CV_CHANGED      EQU CV+049H         ; link: closure still growing
CV_MAPPOS       EQU CV+04AH         ; map text length (word)
CV_HANDLE       EQU CV+04CH         ; file handle
CV_NINIT        EQU CV+04DH         ; runtime init calls
CV_VARIANTS     EQU CV+04EH         ; bit 0 CONST __NOROM = 1, bit 1 CONST __LOWRAM, bit 2 x1 stand-alone (X read as X__V)
CV_LOWRAM       EQU CV+04FH         ; __LOWRAM: the page at 0000H (word, high byte 0)
CV_VPIECE       EQU CV+051H         ; C_VARIANT: the piece to read (word)
CV_WORKSET      EQU CV+053H         ; 1: the program wrote WORK
CV_REGIONBAD    EQU CV+054H         ; E_REGION reported so far (the area check, WORK past FFFFH)
CV_WORKRETRY    EQU CV+055H         ; 1: this compile has WORK after the code (x1: IDE_WORKAT)
CV_WORKCHK      EQU CV+056H         ; 1: C_AREAS checks WORK now (C_AREA_BAD counts it)
                                    ; CV+057H-059H free
CV_WORKSFROM    EQU CV+05AH         ; register works and @works: start (word)
CV_WORKSTO      EQU CV+05CH         ; and end (word)
CV_STACKLOW     EQU CV+05EH         ; bottom of the checked stack = the guard (word)
CV_SLBHDR       EQU CV+060H         ; copy of the SLB header (32 bytes)
CV_END          EQU CV+080H         ; CV_END..CV_END+0FH: EXPR.ASM

; ---- sources and directives (PREPROC.ASM) --------------------------------------
CV_SRC          EQU CV+090H         ; source being read: 0 = text, k = #INCLUDE k
CV_NINC         EQU CV+091H         ; #INCLUDE lines read so far
CV_NIF          EQU CV+092H         ; #IF lines read so far (word)
CV_INCN         EQU CV+094H         ; files loaded (records)
CV_IFN          EQU CV+095H         ; #IFs decided (word)
CV_POOLTOP      EQU CV+097H         ; first free byte of the pool (word)
CV_SRCBASE      EQU CV+099H         ; pool offset of the source (word)
CV_SRCPG        EQU CV+09BH         ; its first page (PG_TEXT or PG_INC)
CV_MAINLEN      EQU CV+09CH         ; length of the text (word)
CV_PPLINE       EQU CV+09EH         ; 1: the lexer stops at the end of the line
CV_SAVEPOS      EQU CV+0A0H         ; saved reader state for C_PEEKTOK (RB_SIZE)
CV_CONSTASM     EQU CV+09FH         ; 1: this CONST was written CONST ASM (C_CONSTASM)
CV_PRESUB       EQU CV+12EH         ; prescan: a[ ] subscripts open
CV_PRENOCOUNT   EQU CV+12FH         ; prescan: the names read are ARRAYs
; CV+130H: free (once the directive deferral)
CV_INASM        EQU CV+131H         ; 1 in an #ASM block: C_ERROR only reports
CV_LABELSYM     EQU CV+132H         ; a label met in a constant (word)
CV_ALLOWLABEL   EQU CV+134H         ; 1: a constant may be a label (an address)
A_SCOPE         EQU CV+135H         ; #ASM: local labels' scope (word)
A_VARS          EQU CV+137H         ; #ASM: ASM.ASM's variables (up to CV+16BH)
CV_RTCONST      EQU CV+16CH         ; 1: a CONST's name may be the runtime's (C_CONSTS)
CV_LABELN       EQU CV+16EH         ; CONST x = label + n: n (word)
CV_LABELPOS     EQU CV+170H         ; the reader while the CONST is read again (16)
; Loops and CASEs being compiled, for EXIT and CONTINUE: L_LOOPS+1 records
; of LR_SIZE from CV_LOOPREC (record n = nesting level n, 1-based).
CV_LOOPREC      EQU CV+0B0H
LR_CONT         EQU 0               ; CONTINUE target (word), 0: not known yet, 0FFFFH: a CASE
LR_CONTCHAIN    EQU 2               ; CONTINUEs waiting for it (word)
LR_EXITCHAIN    EQU 4               ; EXITs waiting for the end (word)
LR_SIZE         EQU 6               ; (up to CV+116H; CV+120H on: STMT.ASM)
; A reader state (C_SAVEREADER): CV_TOK..CV_TEXTPOS (9 bytes), CV_LINEPOS,
; CV_COMMENT, then CV_SRC, CV_NINC, CV_NIF.
RB_SIZE         EQU 16
RB_LINENO       EQU 5
RB_SRC          EQU 12

; SLB header fields (docs/slb-format.md), relative to CV_SLBHDR
SH_NPIECES      EQU 4
SH_NWORKS       EQU 10
SH_HASH         EQU 13
SH_ENTRIES      EQU 15
SH_SYMBOLS      EQU 17
SH_WORKS        EQU 19
SH_DIR          EQU 21
SH_STRINGS      EQU 23
SH_SIZE         EQU 25              ; the SLB's size (long)
SH_VARIANTS     EQU 29              ; (X, X__V, bit) piece triples: position (word)
SH_NVARIANTS    EQU 31              ;  and count (byte)

; ---- symbols ------------------------------------------------------------------
; Runtime names (SK_RUNTIME) are stored as "!NAME": no identifier starts
; with '!', so a user name can neither hide nor clash with them.
; +0 next in the hash chain (word), +2 kind, +3 flags, +4 value (word),
; +6 aux (word), +8 count, +9 frame, +10 line defined on (word),
; +12 type (FLOAT), +13 name length, +14 name
S_NEXT          EQU 0
S_KIND          EQU 2
S_FLAGS         EQU 3
S_VALUE         EQU 4
S_AUX           EQU 6
S_COUNT         EQU 8
S_FRAME         EQU 9
S_LINE          EQU 10
S_TYPE          EQU 12          ; variables and CONSTs: bit 0 a FLOAT value, bit 1
                                ; FLOAT elements (an array or v[]); functions: bit k
                                ; = parameter k is a FLOAT value (FLOAT x[] is an
                                ; address: 0)
ST_FLOAT        EQU 1
ST_FELEM        EQU 2
S_LEN           EQU 13
S_NAME          EQU 14

SK_GVAR         EQU 1               ; value = address
SK_LVAR         EQU 2               ; value = IY offset
SK_CONST        EQU 3               ; value
SK_FUNC         EQU 4               ; value = address, aux = fixup chain
SK_LABEL        EQU 5               ; value = address, aux = fixup chain
SK_RUNTIME      EQU 6               ; value = piece, aux = fixup chain, count/frame = offset
SK_PENDING      EQU 7               ; CONST waiting for its value: aux = text position
SK_BUILTIN      EQU 8               ; TRUE/FALSE etc.
SK_ASMLABEL     EQU 10              ; #ASM label or EQU: value = address, aux = chain
SK_ALIAS        EQU 11              ; CONST x = label [+ n]: value = n, count/frame =
                                    ; the label, aux = chain (filled by A_FIXUP)
SK_REGVAR       EQU 9               ; ^BC .. ^SP: value = offset in the register
                                    ; works, aux = fixup chain (filled by the link)
SF_MACHINE      EQU 002H            ; SK_FUNC: MACHINE (arguments in HL, DE, BC)
SF_FUNCLABEL    EQU 004H            ; SK_FUNC: MACHINE f:label (value = the label)
SF_DEFER        EQU 010H            ; SK_GVAR at a label: value = the label or alias
SF_RTBOUND      EQU 020H            ; SK_ALIAS: of a runtime name (A_FIXUP: count = it, value = n)
SF_FUNCRT       EQU 008H            ; SK_FUNC: MACHINE f at such an alias (value = the alias)
SF_RTROOT       EQU 020H            ; SK_RUNTIME: linked even with no use (a CONST names it)
SF_RTAT         EQU 020H            ; SK_GVAR (with SF_DEFER) at a runtime name: value = its
                                    ;  SK_RUNTIME, whose chain the link fills
SF_FRET         EQU 001H            ; SK_FUNC: returns a FLOAT (in AHL)

SF_BYTE         EQU 001H            ; BYTE variable
SF_ARRAY        EQU 002H            ; ARRAY: value = its address
SF_PTR          EQU 004H            ; v[]: value = where the pointer is
SF_EBYTE        EQU 008H            ; array or pointer of BYTE elements
                                    ; (arrays: S_AUX = row stride, S_COUNT = 1 or 2 indexes)
SF_LIBNAME      EQU 008H            ; SK_ASMLABEL: a built library's name (kept by C_DROPLOCALS)
SF_ASMCONST     EQU 008H            ; SK_CONST, SK_PENDING: written CONST ASM (#IF does not see it)
SF_DEFINED      EQU 080H            ; function or label defined
SF_USED         EQU 040H            ; referenced (functions, runtime names)
SF_BUSY         EQU 020H            ; CONST being evaluated
SF_REACHED      EQU 020H            ; SK_FUNC, SK_ASMLABEL: reached from a #MODULE (link)

; ---- tokens -----------------------------------------------------------------
T_EOF           EQU 000H
T_NUM           EQU 001H
T_ID            EQU 002H
T_STR           EQU 003H
T_ABRACK        EQU 004H
T_FNUM          EQU 005H            ; FLOAT constant: CV_FNUM            ; '[' right after a name (array index)
T_EQEQ          EQU 080H
T_NE            EQU 081H
T_LE            EQU 082H
T_GE            EQU 083H
T_SHL           EQU 084H
T_SHR           EQU 085H
T_ANDAND        EQU 086H
T_OROR          EQU 087H
T_SMUL          EQU 088H            ; .*.
T_SDIV          EQU 089H            ; ./.
T_SMOD          EQU 08AH            ; .MOD.
T_SSHL          EQU 08BH            ; .<<.
T_SSHR          EQU 08CH            ; .>>.
T_SLT           EQU 08DH            ; .<.
T_SGT           EQU 08EH            ; .>.
T_SLE           EQU 08FH            ; .<=.
T_SGE           EQU 090H            ; .>=.
T_INC           EQU 091H            ; ++
T_DEC           EQU 092H            ; --
T_ADDEQ         EQU 093H            ; +=
T_SUBEQ         EQU 094H            ; -=
T_MULEQ         EQU 095H            ; *=
T_DIVEQ         EQU 096H            ; /=
; 097H: free (once T_DIRECTIVE, the directive deferral)
T_ASM           EQU 098H            ; #ASM: the block is read where it stands
T_MODULE        EQU 099H            ; #MODULE (its header follows as tokens)
T_MODEND        EQU 09AH            ; #MODULE: the #END / #ENDIF that closes it
; keywords (C_KEYWORDS order)
T_KW            EQU 0A0H
T_VAR           EQU 0A0H
T_CONST         EQU 0A1H
T_BEGIN         EQU 0A2H
T_END           EQU 0A3H
T_IF            EQU 0A4H
T_THEN          EQU 0A5H
T_ELSE          EQU 0A6H
T_ELSEIF        EQU 0A7H
T_EF            EQU 0A8H
T_ENDIF         EQU 0A9H
T_FOR           EQU 0AAH
T_TO            EQU 0ABH
T_DOWNTO        EQU 0ACH
T_DO            EQU 0ADH
T_NEXT          EQU 0AEH
T_WHILE         EQU 0AFH
T_WEND          EQU 0B0H
T_RETURN        EQU 0B1H
T_PRINT         EQU 0B2H
T_ORG           EQU 0B3H
T_WORK          EQU 0B4H
T_BYTE          EQU 0B5H
T_WORD          EQU 0B6H
T_AND           EQU 0B7H
T_OR            EQU 0B8H
T_XOR           EQU 0B9H
T_NOT           EQU 0BAH
T_MOD           EQU 0BBH
T_CPL           EQU 0BCH
T_HIGH          EQU 0BDH
T_LOW           EQU 0BEH
T_GOTO          EQU 0BFH
T_REPEAT        EQU 0C0H
T_UNTIL         EQU 0C1H
T_CASE          EQU 0C2H
T_OTHERS        EQU 0C3H
T_OF            EQU 0C4H
T_LOOP          EQU 0C5H
T_EXIT          EQU 0C6H
T_CONTINUE      EQU 0C7H
T_ARRAY         EQU 0C8H
T_MACHINE       EQU 0C9H
T_OFFSET        EQU 0CAH
T_CODE          EQU 0CBH
T_FLOAT         EQU 0CCH            ; FLOAT and %%

; ---- limits -------------------------------------------------------------------
L_NAME          EQU 32              ; name length
L_LOCALS        EQU 240             ; dynamic locals and parameters per function
L_PARAMS        EQU 8
L_LOOPS         EQU 16
L_ERRORS        EQU 10
STACK_SIZE      EQU 0400H           ; stack area checked by the link (1K)
STACK_MARGIN    EQU 0100H           ; the compiler stops before its own stack gets this low
