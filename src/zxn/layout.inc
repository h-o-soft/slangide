; SLANG IDE for ZX Spectrum Next - shared layout
; Every component includes this file. Change addresses only here.

; ---- SLANGIDE.NEX file layout -------------------------------------------
; 512-byte NEX header, bank 2 (16K, loaded by NextZXOS at 8000-BFFF),
; then a payload that the boot loader reads through the open NEX handle.
OFF_KERNEL      EQU 04200H          ; kernel K image (8K, runs at 6000H)
OFF_FONT        EQU 06200H          ; tilemap font (2K)
OFF_DEMO        EQU 06A00H          ; demo component (8K, runs at 8000H)
OFF_COMP        EQU 08A00H          ; compiler component (40K: 8000H, then four pages at A000H)
OFF_SLB         EQU 12A00H          ; runtime library SLANGZXN.SLB (24K, 3 pages)
OFF_EDIT        EQU 18A00H          ; editor component (16K, runs at 8000H, MMU4-5)
OFF_END         EQU 1CA00H
SIZE_KERNEL     EQU 02000H
SIZE_FONT       EQU 00800H
SIZE_DEMO       EQU 02000H
SIZE_COMP       EQU 0A000H
SIZE_SLB        EQU 06000H
SIZE_EDIT       EQU 04000H
EDIT_CODE1      EQU 01000H          ; editor code in its second page (A000-AFFF);
                                    ; its data and stack follow at B000H

; ---- Logical pages (index into G_PAGES / K_PAGES) -----------------------
PG_KERNEL       EQU 0               ; kernel K, mapped at MMU3 while the IDE runs
PG_RES          EQU 1               ; resources: font master at offset 0
PG_DEMO         EQU 2               ; demo component code (bank method)
PG_DATA         EQU 3               ; scratch data page (speed test, read-back checks)
PG_USCREEN      EQU 4               ; the user's ULA screen kept after a run
PG_GSAVE        EQU 5               ; copy of the gate page taken before each run
PG_U4           EQU 6               ; user pages U4..U7 (8000-FFFF while running).
PG_U5           EQU 7               ; MMU3 keeps the host page 11 while a user
PG_U6           EQU 8               ; program runs, exactly like a stand-alone
PG_U7           EQU 9               ; NEX (see docs/memory-map.md).
PG_COMP0        EQU 10              ; compiler code (8000-9FFF)
PG_COMP1        EQU 11              ; compiler front end (A000-BFFF): passes 1 and 2
PG_CDATA        EQU 12              ; compiler data and stack (C000-DFFF)
PG_SLB0         EQU 13              ; runtime library, 3 pages
PG_SLB1         EQU 14
PG_SLB2         EQU 15
PG_MAP          EQU 16              ; map text of the last compile
PG_TEXT         EQU 17              ; source text: PG_TEXTN pages in a row
PG_TEXTN        EQU 8
TEXT_MAX        EQU 0FFFFH          ; longest text (bytes)
PG_EDIT0        EQU 25              ; editor code (8000-9FFF)
PG_EDIT1        EQU 26              ; editor code, data and stack (A000-BFFF)
PG_LINES        EQU 27              ; compiler: first code address of each line
PG_COMP2        EQU 28              ; compiler back end (A000-BFFF): link and map
PG_INC          EQU 29              ; compiler: #INCLUDE files, PG_INCN pages in a row
PG_INCN         EQU 5               ;  (the last is PG_FILER's)
PG_FILER        EQU 33              ; editor: the filer's folder list (read again each time
                                    ;  the filer opens; a compile's #INCLUDE pool too)
PG_COMP3        EQU 34              ; compiler: the #ASM assembler (A000-BFFF)
PG_ASMFIX       EQU 35              ; compiler: #ASM forward references
PG_COMP4        EQU 36              ; compiler: FLOAT (A000-BFFF)
PG_COUNT        EQU 37
PG_MAX          EQU 48              ; size of the page tables
; B: the user's 8K pages, reserved at start-up (docs/pages.md). 16K aligned.
PG_USER_FIRST   EQU 30
PG_USER_LAST    EQU 55
; B: with CONST __RAM2MB (a 2MB Next only), reserved for each run.
PG_WIDE_FIRST   EQU 56
PG_WIDE_LAST    EQU 185
; //#PAGE: a free slot of the page table, set to a physical page by K_SETRAW.
PG_RAW          EQU 47

; ---- Component ids --------------------------------------------------------
COMP_DEMO       EQU 0
COMP_COMPILER   EQU 1
COMP_EDITOR     EQU 2

; ---- IDE hand-over block (K_IDEBLOCK -> HL) ----------------------------------
IDE_HOME        EQU 0               ; component to come back to after a run or compile
IDE_MODE        EQU 1               ; for the compiler: IDE_RUN / IDE_COMPILEONLY
IDE_RESULT      EQU 2               ; from the compiler: IR_*
IDE_ERRORS      EQU 3               ; number of errors
IDE_ERRLINE     EQU 4               ; line of the first error (word)
IDE_LINESOK     EQU 6               ; 1 = PG_LINES and PG_MAP are from the text as it is
IDE_WIDE        EQU 7               ; from the compiler: 1 = CONST __RAM2MB (pages 56-185)
IDE_PC          EQU 8               ; from the compiler: ORG, the entry (word; A: the NEX)
IDE_SP          EQU 10              ; from the compiler: __STACKTOP (word)
IDE_DATAPG      EQU 12              ; #MODULE, from the editor: //#PAGE pages (bit = page 30..61), 4 bytes
IDE_MODPAGES    EQU 16              ; #MODULE, from the compiler: #MODULE pages (bit = page 30..189)
IDE_MODPAGESN   EQU 20
IDE_SIZE        EQU 36
IDE_RUN         EQU 0
IDE_COMPILEONLY EQU 1
IDE_NEXOUT      EQU 2               ; A: compile for a stand-alone NEX (EXTEND W)
IR_NONE         EQU 0
IR_OK           EQU 1               ; compiled (and run, in IDE_RUN mode)
IR_ERRORS       EQU 2
IR_REFUSED      EQU 3               ; compiled, but the run was refused
METHOD_BANK     EQU 0
METHOD_FILE     EQU 1

; ---- Gate page: host bank 2 lower half (physical page 4) at 8000-9FFF ----
; The gate is mapped at MMU4 only while the boot loader runs or while the
; kernel calls NextZXOS. See docs/memory-map.md.
GATE_CALL       EQU 08003H          ; K -> gate host call
GATE_EXIT       EQU 08006H          ; K -> gate shutdown (never returns)
G_ARGS          EQU 09A00H          ; argument/result block (see GATE.ASM)
G_IM2_HANDLER   EQU 09B9BH          ; IM2 handler (vector byte 9BH)
G_IM2_TABLE     EQU 09C00H          ; 257 bytes of 9BH
G_STACK_TOP     EQU 09FE0H          ; gate/boot stack (same as NEX SP)

; ---- Where the components see their pages (the host's addresses) --------
; The editor and the compiler (src/common) use these names, not numbers.
; WIN_BASE, OVL_BASE and CDATA_BASE are on 8K boundaries: the components
; make a window address with OR WIN_HI.
COMP_BASE       EQU 08000H          ; component code (MMU4)
OVL_BASE        EQU 0A000H          ; compiler overlay, editor's second page (MMU5)
CDATA_BASE      EQU 0C000H          ; compiler data page PG_CDATA (MMU6)
CSYM_END        EQU CDATA_BASE+18D7H ; the compiler's symbols end here (CVARS.inc CD_SYMEND),
CSTK_LOW        EQU CDATA_BASE+1900H ;  its stack (CD_STACK_LOW, CD_STACK_TOP): after them in
CSTK_TOP        EQU CDATA_BASE+2000H ;  its data page
TWIN6_BASE      EQU 0C000H          ; editor: the second window (MMU6)
TWIN6_HI        EQU 0C0H
WIN_BASE        EQU 0E000H          ; the window (MMU7)
WIN_HI          EQU 0E0H

; ---- Kernel page (MMU3, 6000-7FFF) ---------------------------------------
K_BASE          EQU 06000H
K_DATA          EQU 07E00H          ; boot-provided data block (see KDATA below)
K_STACK_TOP     EQU 07E00H          ; kernel stack grows down from here

; Boot -> kernel hand-off block at K_DATA
KD_PAGES        EQU K_DATA+000H     ; PG_MAX physical page numbers
KD_HOSTMMU      EQU K_DATA+030H     ; 8 host MMU values at NEX entry
KD_NEXHANDLE    EQU K_DATA+038H     ; open NEX handle (0FFH = closed)
KD_GATEPAGE     EQU K_DATA+039H     ; physical page of the gate (host MMU4)

; ---- IDE reserved area in U7 (FD00-FFFF) while a user program runs -------
; Installed by the kernel before every run (src/zxn/kernel/RESERVED.ASM). The
; user image, WORK and stack must stay below RT_BASE. Return is guaranteed
; only while MMU7 maps U7 and this area is intact (docs/memory-map.md).
RT_BASE         EQU 0FD00H
RT_RETURN       EQU 0FD00H          ; JP: A = reason, never returns to the caller
RT_LAUNCH       EQU 0FD03H          ; JP: kernel -> user program
RT_KPAGE        EQU 0FD10H          ; kernel physical page
RT_HOSTMMU      EQU 0FD11H          ; host MMU0..2
RT_UPAGE3       EQU 0FD14H          ; physical page for MMU3 at launch (host page 11)
RT_ENTRY        EQU 0FD15H          ; user entry address (word)
RT_CRIT         EQU 0FD17H          ; 1 = inside a deferred-break section
RT_PEND         EQU 0FD18H          ; 1 = break requested inside a section
RT_BRKCNT       EQU 0FD19H          ; frames the break keys have been held
RT_REASON       EQU 0FD1AH          ; reason passed to RT_RETURN
RT_HOVER        EQU 0FD1BH          ; 1 = a file could not be tracked
RT_HOSTB9       EQU 0FD1CH          ; NextReg B9H at launch (CONST __LOWRAM sets it to 0)
RT_HANDLES      EQU 0FD20H          ; RT_NHANDLES slots, 0FFH = free
RT_NHANDLES     EQU 8
RT_IM2_HANDLER  EQU 0FDFDH          ; 3-byte JP, reached through the table
RT_IM2_TABLE    EQU 0FE00H          ; 257 bytes of 0FDH
RT_IM2_I        EQU 0FEH
RT_BREAK_FRAMES EQU 25              ; CAPS SHIFT + SPACE held this long

; Return reasons
RR_END          EQU 0               ; MAIN returned
RR_STOP         EQU 1               ; STOP()
RR_BREAK        EQU 2               ; break keys
RR_FRAME        EQU 3               ; IY frame overflow (__IYCHK)

; ---- Tilemap text screen (inside physical page 10 = bank 5 lower) --------
TM_FONT         EQU 04000H          ; 256 glyphs x 8 bytes
TM_MAP          EQU 04800H          ; 2 bytes per cell (char, attribute)
TM_COLS         EQU 80
TM_ROWS         EQU 24

; ---- esxDOS / NextZXOS hooks (RST 08H) -----------------------------------
M_DOSVERSION    EQU 088H
M_P3DOS         EQU 094H
F_OPEN          EQU 09AH
F_CLOSE         EQU 09BH
F_SYNC          EQU 09CH
F_READ          EQU 09DH
F_WRITE         EQU 09EH
F_SEEK          EQU 09FH
F_FSTAT         EQU 0A1H
F_MKDIR         EQU 0AAH
F_OPENDIR       EQU 0A3H            ; the filer
F_READDIR       EQU 0A4H
F_GETCWD        EQU 0A8H
F_CHDIR         EQU 0A9H
M_GETSETDRV     EQU 089H
F_UNLINK        EQU 0ADH
F_RENAME        EQU 0B0H
IDE_BANK        EQU 01BDH

; ---- NextReg ports --------------------------------------------------------
NR_SELECT       EQU 0243BH
NR_ACCESS       EQU 0253BH

; ---- Gate argument / result block (in the gate page) ----------------------
; The kernel maps the gate page at MMU4, fills these fields, calls GATE_CALL
; and reads the results back from the same fields.
GA_HOOK         EQU G_ARGS+000H     ; RST 08H hook byte
GA_TIMED        EQU G_ARGS+001H     ; 1 = enable the IM2 frame counter during the call
GA_AF           EQU G_ARGS+002H     ; F at +0, A at +1 (PUSH AF / POP HL order)
GA_BC           EQU G_ARGS+004H
GA_DE           EQU G_ARGS+006H
GA_HL           EQU G_ARGS+008H
GA_IX           EQU G_ARGS+00AH
GA_WIN          EQU G_ARGS+00CH     ; physical page for MMU5 (A000H) or 0FFH = host page
GA_FRAMES       EQU G_ARGS+00EH     ; frame counter (word), counted only in timed calls
GA_ALT_HL       EQU G_ARGS+010H     ; HL' for M_P3DOS
GA_ALT_DE       EQU G_ARGS+012H     ; DE' for M_P3DOS
GA_NAME         EQU G_ARGS+080H     ; 64-byte file name buffer (NUL terminated)
GA_NAME_MAX     EQU 63
GA_NAME2        EQU G_ARGS+0C0H     ; second name (F_RENAME), 64 bytes

; ---- Kernel entry used by the reserved area --------------------------------
K_RETURN_VEC    EQU K_BASE+04BH     ; JP K_RETURN (jump table slot)

; ---- User image -------------------------------------------------------------
USER_BASE       EQU 08000H          ; raw binaries load and start here (zxn ORG)
USER_LIMIT      EQU RT_BASE         ; first byte the image may not use
GUARD_ADDR      EQU 0DC00H          ; default stack guard (SP E000H, 1K stack)
GUARD_SIZE      EQU 16

; ---- Kernel stack and session records --------------------------------------
K_STACK_SIZE    EQU 00200H
SYS_SAVE        EQU 05B00H          ; sysvars saved before a run, restored after
SYS_SAVE_LEN    EQU 001CBH          ; 5B00-5CCA
FA_READ         EQU 001H
FA_CREATE_TRUNC EQU 00EH            ; write, create or truncate
FA_CREATE_NEW_W EQU 006H            ; write, create; fails if it is there (the filer)
REC_SIZE        EQU 32              ; SESSn.DAT record
REC_GEN         EQU 4               ; generation (word)
REC_STATE       EQU 8               ; STATE_*
REC_SLOT        EQU 9               ; autosave slot (0/1)
REC_LEN         EQU 10              ; autosave length (word)
REC_CRC         EQU 12              ; autosave CRC16 (word)
REC_RCRC        EQU 30              ; CRC16 of bytes 0..29
STATE_RUNNING   EQU 1
STATE_CLEAN     EQU 2
; Run result block (K_LASTRUN)
RI_REASON       EQU 0               ; RR_*, 0FFH = no run yet, 0FEH = run refused
RI_FLAGS        EQU 1               ; RF_*
RI_CLOSED       EQU 2               ; user files closed by the kernel
RI_STEP         EQU 3               ; failing step (refused run)
RI_CODE         EQU 4               ; error code (refused run)
RI_TEXTLOST     EQU 5               ; 1 = text damaged and not restored
RI_SIZE         EQU 8
RF_GATE         EQU 001H            ; gate page differed and was restored
RF_RES          EQU 002H            ; resource page reloaded from the NEX
RF_DEMO         EQU 004H            ; code page (demo, compiler, library) reloaded from the NEX
RF_TEXT         EQU 008H            ; text reloaded from the autosave
RF_STACK        EQU 010H            ; stack guard damaged
RF_HOVER        EQU 020H            ; a user file could not be tracked
RF_CLOSEERR     EQU 040H            ; closing a user file failed
RF_SESSION      EQU 080H            ; CLEAN session record not written
