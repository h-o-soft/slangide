; SLANG for LSX-Dodgers (X1) - the command-line compiler (host x1cli).
; Every x1cli part includes this file. It is the X1 IDE's layout
; (src/x1/layout.inc) with the same addresses and page numbers, so that the
; compiler works as it does in the IDE; the hand-over block has the map's
; name (as the msx host's). docs/x1cli.md.

; ---- The 64K while SLANG.COM runs (a COM on LSX-Dodgers) -----------------
; x1cli has no screen copy: the names of the IDE's (SCR_SHADOW, C_ROWS ...)
; stay for the addresses made from them. Its 3000H-377FH holds the
; kernel's buffers (KERNEL.ASM K_LOW: the CRC table, SLANG.DAT's table, the
; names, the paths); the compiler's stack is below the kernel's
; (CSTK_LOW-CSTK_TOP), and the console is LSX's (CONSOLE.ASM).
K_BASE          EQU 00100H          ; jump table; 0100H is the COM's entry (JP K_COLD)
K_CODE_MAX      EQU 02E00H          ; the kernel's code and data end by 2F00H
K_XFER          EQU 02F00H          ; 256-byte buffer: BDOS records, EMM transfers
K_XFER_SIZE     EQU 00100H
SCR_SHADOW      EQU 03000H          ; (the IDE's screen copy: 80 x 24 cells; x1cli: K_LOW)
SCR_COLS        EQU 80              ;  of character + attribute (as the Next's TM_MAP)
SCR_ROWS        EQU 24
TM_COLS         EQU SCR_COLS        ; (the editor's names for them)
TM_ROWS         EQU SCR_ROWS
K_STACK_TOP     EQU 04000H          ; kernel stack (3F00H-3FFFH)
K_STACK_SIZE    EQU 00100H

; Where the components see their pages (the same names as on the Next; on
; 8K boundaries: the components make window addresses with OR WIN_HI).
COMP_BASE       EQU 04000H          ; component code (the Next's MMU4)
OVL_BASE        EQU 06000H          ; compiler overlay, editor's second page (MMU5)
CDATA_BASE      EQU 08000H          ; compiler data page PG_CDATA (MMU6)
; The compiler's stack while it runs: where the IDE has the lower half of its
; screen copy (x1cli: below it, the kernel's buffers), so that its symbols
; (CVARS.inc CD_SYM..CD_SYMEND) have the rest of its data page, up to
; CD_NEXOUT and CD_NEXNAME (41 bytes) at the end (3,799 -> 5,591 bytes).
C_ROWS          EQU 12
CSTK_LOW        EQU SCR_SHADOW+C_ROWS*SCR_COLS*2        ; 3780H
CSTK_TOP        EQU SCR_SHADOW+SCR_ROWS*SCR_COLS*2      ; 3F00H (the kernel's stack above)
CSYM_END        EQU CDATA_BASE+02000H-41                ; 9FD7H
WIN_BASE        EQU 0A000H          ; the window: a copy of one page (MMU7)
WIN_HI          EQU 0A0H
EDIT_CODE1      EQU 01000H          ; editor code in its second page (6000-6FFF); data from 7000H

; ---- LSX-Dodgers ------------------------------------------------------------
BDOS            EQU 00005H
TPA_MIN         EQU 0CF00H          ; the BDOS entry (0006H) must be at least this
CMDLINE         EQU 00080H          ; length, then the command line

; File modes (K_FOPEN B), the same values as the Next's
FA_READ         EQU 001H
FA_CREATE_TRUNC EQU 00EH            ; write, create or truncate
FA_CREATE_NEW_W EQU 006H            ; write, create; fails if it is there

; ---- Hardware ---------------------------------------------------------------
EMM_PORT        EQU 00D00H          ; +0..+2 address (24 bits), +3 data (address + 1)
TVRAM           EQU 03000H          ; text: I/O 3000H + row * 80 + column
AVRAM           EQU 02000H          ; attributes: I/O 2000H + ...
CRTC_ADDR       EQU 01800H
CRTC_DATA       EQU 01801H
SUB_DATA        EQU 01900H          ; sub CPU (80C49)
PPI_B           EQU 01A01H          ; 8255 port B: bit6 0 = sub CPU takes a byte,
                                    ;  bit5 0 = it has one, bit0 0 = BREAK
SUB_KEY         EQU 0E6H            ; sub CPU command: the key now (flags, ASCII)
SUB_SETVEC      EQU 0E4H            ; sub CPU command: its key interrupt's vector (then the
                                    ;  vector; 0: no interrupt)
LSX_KEYVEC      EQU 0C8H            ; the vector LSX-Dodgers 1.62c-1.64 gives it (X1CHECK)
PPI_C           EQU 01A03H          ; 8255 port C
CRT_MODE        EQU 01FD0H          ; display mode (turbo)
CRT_SWITCH      EQU 01FF0H          ; bit0: 1 = 15kHz (X1), 0 = 24kHz (turbo high resolution)
PALETTE_B       EQU 01000H          ; palette: blue, red, green planes (AAH, CCH, F0H as LSX)
CTC_CH1         EQU 01FA1H          ; Z80 CTC channel 1 (PSG drivers' timer)
PSG_REG         EQU 01C00H          ; AY-3-8910: register select
PSG_DATA        EQU 01B00H          ;  and its data
LSX_INTTAB      EQU 0EEC0H          ; LSX's IM 2 table (I = EEH): CTC channel 1 at +2
; The turbo (LSX's _CTC is the turbo's own CTC).
LSX_CTC         EQU 0EE8CH          ; LSX-Dodgers 1.62c-1.64's _CTC: the CTC it chose (channel 2's port)
TURBO_CTC2      EQU 01FA2H          ;  the turbo's CTC (1FA0H) as it is there
CTC_CH0         EQU 01FA0H          ; channel 0: the BREAK watch while a program runs
DMA_PORT        EQU 01F87H          ; Z80 DMA (1F80H-1F8FH; LSX writes 1F87H)
X1_DMA          EQU 1               ; 0: the EMM by the CPU only (no DMA tried)
X1_CTCBREAK     EQU 1               ; 0: no CTC watch, RT_BDOS straight to LSX's
X1_HDDONLY      EQU 0               ; 1: the hard disk's storage (HDDRV.ASM) even with an EMM (a build
                                    ;  for trying it on the real machine; the EMM is not used)
LSX_CRTCD       EQU 0EEB0H          ; LSX's CRTC table (R0-R9 ...): never written by the IDE;
LSX_WIDTH       EQU 0EEB1H          ;  the warm boot sets the CRTC from it again

; ---- Logical pages (index into G_PAGES / K_PAGES) -----------------------
PG_KERNEL       EQU 0               ; kernel K, mapped at MMU3 while the IDE runs
PG_RES          EQU 1               ; resources: font master at offset 0
PG_DEMO         EQU 2               ; demo component code (bank method)
PG_DATA         EQU 3               ; scratch data page (speed test, read-back checks)
PG_USCREEN      EQU 4               ; the user's ULA screen kept after a run
PG_GSAVE        EQU 5               ; copy of the gate page taken before each run
PG_U4           EQU 37              ; the Next's user pages U4..U7; on the X1, the editor
PG_U5           EQU 38              ;  clears PG_U4..PG_U7 before EXTEND W: here they are
PG_U6           EQU 39              ;  the output pages PG_OUT0..PG_OUT0+6 (below)
PG_U7           EQU 43
PG_COMP0        EQU 10              ; compiler: its resident page (COMP_BASE 4000-5FFF; x1cli: in RAM)
PG_COMP1        EQU 11              ; compiler front end (OVL_BASE 6000-7FFF): passes 1 and 2
PG_CDATA        EQU 12              ; compiler data (CDATA_BASE 8000-9FFF, RAM; its stack: CSTK_LOW-CSTK_TOP)
PG_MAP          EQU 16              ; map text of the last compile
PG_TEXT         EQU 17              ; source text: PG_TEXTN pages in a row
PG_TEXTN        EQU 8
TEXT_MAX        EQU 0FFFFH          ; longest text (bytes)
PG_EDIT0        EQU 25              ; (the IDE's editor code, COMP_BASE 4000-5FFF: not used here)
PG_EDIT1        EQU 26              ; (the IDE's editor code and data, OVL_BASE 6000-7FFF: not used here)
PG_LINES        EQU 27              ; compiler: first code address of each line
PG_COMP2        EQU 28              ; compiler back end (OVL_BASE 6000-7FFF): link and map
PG_INC          EQU 29              ; compiler: #INCLUDE files, PG_INCN pages in a row
PG_INCN         EQU 5               ;  (the last is PG_FILER's)
PG_FILER        EQU 33              ; editor: the filer's folder list (read again each time
                                    ;  the filer opens; a compile's #INCLUDE pool too)
PG_COMP3        EQU 34              ; compiler: the #ASM assembler (OVL_BASE 6000-7FFF)
PG_ASMFIX       EQU 35              ; compiler: #ASM forward references
PG_COMP4        EQU 36              ; compiler: FLOAT (OVL_BASE 6000-7FFF)
PG_OUT0         EQU 37              ; compiler: the output, run address 0000H-DFFFH
PG_OUTN         EQU 7               ;  (8K each; PG_OUT0 + address / 8K)
PG_COMPX        EQU 44              ; compiler: CX1, the x1 helper (C000-CCFF; x1cli: in RAM)
PG_SLB0         EQU 45              ; runtime library SLANGX1.SLB, PG_SLBN pages
PG_SLBN         EQU 8               ; (64K: the compiler reads it with 16-bit offsets)
PG_LIBB         EQU 6               ; compiler: the built libraries (docs/libbin.md),
PG_LIBBN        EQU 3               ;  PG_LIBBN pages in a row
PG_SAVE0        EQU 53              ; a run: the IDE's 0100H-SAVE_END kept, PG_SAVEN pages
PG_SAVEN        EQU 2               ;  (PG_SAVE0 + address / 8K)
SAVE_END        EQU 04000H          ;  (the kernel, the screen's copy, the kernel's stack)
PG_MAX          EQU 55              ; size of the page tables
; B: the user's 8K pages, reserved at start-up (docs/pages.md). 16K aligned.
PG_USER_FIRST   EQU 30
PG_USER_LAST    EQU 55
; B: with CONST __RAM2MB (a 2MB Next only), reserved for each run.
PG_WIDE_FIRST   EQU 56
PG_WIDE_LAST    EQU 185
; //#PAGE and #MODULE (the Next's): not a page of the X1's storage.
PG_RAW          EQU 0FEH

; ---- Component ids --------------------------------------------------------
COMP_DEMO       EQU 0
COMP_COMPILER   EQU 1
COMP_KERNEL     EQU 0FFH            ; x1cli: IDE_HOME, back to the kernel (the end of a compile)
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
IDE_CODEEND     EQU 36              ; from the compiler: where the output ends (word; IR_OK only)
IDE_EXTREAD     EQU 38              ; from the compiler: 1 = it read a file besides the text
IDE_LINKMODE    EQU 40              ; from the compiler: 0FFH = linked stand-alone (ESC C, ESC W), 0 = for the IDE (ESC R)
IDE_MAPWARN     EQU 41              ; from the compiler: 1 = SOURCE.MAP was not written (the editor adds it to its message)
IDE_RUNGUARD    EQU 42              ; from the compiler (ESC R): its stack guard (word)
IDE_OUTCRC      EQU 44              ;  and the CRC of 0100H-IDE_CODEEND (word): ESC R again uses it
IDE_WORKAT      EQU 46              ; for the compiler: WORK at this address, not 0 (word)
IDE_MAPNAME     EQU 48              ; x1cli: NAME.MAP for SLANG /M (0: no map), 64 bytes
IDE_MAPHIT      EQU 112             ; x1cli: 1 = the compile read a file named as NAME.MAP
IDE_SIZE        EQU 113
IDE_RUN         EQU 0
IDE_COMPILEONLY EQU 1
IDE_NEXOUT      EQU 2               ; A: compile for a stand-alone NEX (EXTEND W)
IR_NONE         EQU 0
IR_OK           EQU 1               ; compiled (and run, in IDE_RUN mode)
IR_ERRORS       EQU 2
IR_REFUSED      EQU 3               ; compiled, but the run was refused
METHOD_BANK     EQU 0
METHOD_FILE     EQU 1


; Names (K_FOPEN): at most this many characters, as the Next's
GA_NAME_MAX     EQU 63

; Run result block (K_LASTRUN)
RI_REASON       EQU 0               ; RR_*, 0FFH = no run yet, 0FEH = run refused
RI_FLAGS        EQU 1
RI_CLOSED       EQU 2
RI_STEP         EQU 3               ; failing step (refused run)
RI_CODE         EQU 4               ; error code (refused run)
RI_TEXTLOST     EQU 5
RI_SIZE         EQU 8
RF_STACK        EQU 010H            ; RI_FLAGS: the stack guard was broken
RF_INFILE       EQU 020H            ;  it ended inside a file function (RT_CRIT)
RF_OPEN         EQU 040H            ;  a file may be left open (RT_FILES after the close)

; ---- While a program runs: the reserved area (slang's lib/x1_ide.asm)
; ~/shared/zxslang/x1-port/x1-reserved-area.md
RT_BASE         EQU 0CD00H
RT_BDOS         EQU 0CD00H          ; JP the BDOS; the lowered (0006H) points here
RT_RETURN       EQU 0CD03H          ; JP: A = reason, never returns to the caller
RT_CRIT         EQU 0CD06H          ; 1 = inside a deferred-break section
RT_PEND         EQU 0CD07H          ; 1 = break requested inside a section
RT_CLOSEHOOK    EQU 0CD08H          ; __RTCLOSE (word), 0 = none
RT_FILES        EQU 0CD0AH          ; open fnums 0-7 (a bit each)
X1_STACK        EQU 00400H          ; a program's stack below RT_BASE
USER_LIMIT      EQU RT_BASE-X1_STACK
RT_END          EQU 0CF00H          ; the reserved area ends (TPA_MIN): CEE0H-CEFFH its stack
RT_STACK        EQU 0CEE0H          ;  (the read-back and LSX's 09H after it)
HD_BASE         EQU 0CF00H          ; no EMM: the hard disk's storage code (HDDRV.ASM), from
HD_LIMIT        EQU 0D106H          ;  RT_END to LSX-Dodgers 1.62c-1.64's BDOS with LD-hdd (518 bytes)
LOAD_AT         EQU 0CA00H          ; a run's loader: in the program's stack, above the guard
GATE_STACK      EQU LOAD_AT         ; the gate's stack until the read-back: in the
                                    ;  program's (done with), below the loader
GUARD_SIZE      EQU 16              ; the stack guard (A5H, +3 each byte, as the Next's)
K_RETURN_JP     EQU 0014BH          ; the kernel's entry back from a run (jump table)

; Return reasons
RR_END          EQU 0               ; MAIN returned
RR_STOP         EQU 1               ; STOP()
RR_BREAK        EQU 2               ; BREAK (the IDE's watch, INKEY, PRT, ...) or Ctrl+C in line input
RR_FRAME        EQU 3               ; IY frame overflow (__IYCHK)
RR_NMI          EQU 4               ; NMI (the IDE's own)
RR_WBOOT        EQU 5               ; a warm boot: LSX's Ctrl+C, LSX's "Error!", JP 0
                                    ;  ("BREAK" to the user, as before, but the IDE waits for a key)

; The run's backup record (the editor, src/x1/host/ehost_backup.inc).
; Before a run (ESC R) the editor writes it, after the run it checks the text
; against it and marks it done, and at the first start it offers the text
; back when a run never came back (an IPL reset). EMM form: the record in
; PG_SAVE0 0000H-007FH (the IDE's save is from 0100H), the text stays in
; PG_TEXT. Only there: the SWP form (HI_SWP; the storage in E:SLANGIDE.SWP,
; made again at each start) has no record and asks nothing.
X1_BACKUP       EQU 1               ; 0: no record written, read or checked
HI_SWP          EQU 4               ; K_HOSTINFO: 1 = the storage is E:SLANGIDE.SWP
HI_GDISK        EQU 5               ; K_HOSTINFO: not 0 = G: holds LSX's RAM disk (in the graphics)
HI_DIRTY        EQU 6               ; K_HOSTINFO: the address of S_DIRTY (a bit per row of the copy)
LSX_HEIGHT      EQU 0EE97H          ; LSX-Dodgers' _HEIGHT: the console's rows (WIDTH sets it)
BK_SIZE         EQU 128
BK_STATE        EQU 4               ; "SLB1", then: 1 a run, 2 done
BK_LEN          EQU 5               ; the text's length (word)
BK_CRC          EQU 7               ; its CRC-16/CCITT (word, from 0FFFFH)
BK_NL           EQU 9               ; E_NL (1-3)
BK_DIRTY        EQU 10              ; E_DIRTY
BK_CUR          EQU 11              ; the cursor (word, <= the length)
BK_NAME         EQU 13              ; the file's name, 40 bytes, NUL within
BK_DIR          EQU 53              ; the editor's folder (E_DIR), 64 bytes, NUL within
BK_RCRC         EQU 126             ; CRC of bytes 0-125 (word)
PG_EX1          EQU 13              ; the editor's helper part EX1 (src/x1/editor)
EX1_BASE        EQU 08000H          ; where it runs (CDATA_BASE's page: free while
EX1_MAX         EQU 00800H          ;  the editor runs); the most read (build checks)
SCR_MIRROR      EQU 08800H          ; what the VRAM shows of the copy's 24 rows (the editor's
                                    ;  X_PRESENT): 3840 bytes, free while the editor runs (above EX1)
X_RCACHE        EQU 09700H          ; 4 x 256 bytes of the text for the editor's E_RDB: free
                                    ;  while the editor runs (after SCR_MIRROR); by the DMA on a turbo
                                    ;  (X_RCDROP's tags for none are for the pages 97H...9AH)
X_ATTRTAB       EQU 09B00H          ; 32: the editor's attributes -> the X1's (EX1's X_ENTERED copies its
                                    ;  X_ATTRS here at each E_ENTER; X_PUTATTR: 256-aligned)
X1_SCRDMA       EQU 1               ; 0: the editor's scroll never uses the DMA (EX1 X_SCROLLGO)
X_RCTAGS        EQU 09B00H          ; +97H...+9AH (+ a slot's page): the slot's buffer position's high
                                    ;  byte (E_RDB; none: X_RCDROP); the rest of the page not in use
BK_TAB          EQU 09C00H          ; work RAM while the editor runs (CDATA_BASE's
BK_REC          EQU 09E00H          ;  page: the compiler's, not in use): the CRC
BK_SAY          EQU BK_REC+0A0H     ; what EX1's X_BKBACK says after a run (96)
BK_BUF          EQU 09F00H          ;  table (512), the record (64), 256 bytes

; (x1cli: the kernel's start-up is in its COM image with the rest, not moved
; as the X1 IDE's KSTART.ASM is.)
