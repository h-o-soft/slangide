; SLANG for MSX-DOS 2 / Nextor - the command-line compiler (host msx).
; Every msx part includes this file; the compiler (src/common) sees the same
; names as on the Next and the X1. docs/msx.md.

; ---- The 64K while it runs (SLANG.COM on MSX-DOS 2) ------------------------
; Pages 0, 1 and 3 keep the segments DOS gave; only page 2 (8000H-BFFFH) is
; ever switched (to the storage's segments, through the mapper support's
; PUT_P2), and nothing the kernel or the compiler keeps is there. The kernel
; and CDATA in page 0, the compiler in page 1, CMX and the stacks in page 3.
K_BASE          EQU 00100H          ; jump table; 0100H is the COM's entry (JP K_COLD)
K_CODE_MAX      EQU 01A00H          ; the kernel's code and data end by 1B00H
D_CRCTAB        EQU 01C00H          ; 512 bytes: the CRC table (SLANG.DAT's check; on 256)
K_XFER          EQU 01E00H          ; 256 bytes: a record the kernel reads (SLANG.DAT's header)
K_XFER_SIZE     EQU 00100H
CDATA_BASE      EQU 02000H          ; the compiler's data: its variables and symbols (RAM,
                                    ;  not a storage page; as the X1's 8000H-9FFFH)
CSYM_END        EQU CDATA_BASE+02000H-41
COMP_BASE       EQU 04000H          ; the compiler's resident page
OVL_BASE        EQU 06000H          ; its overlay (copied in from the storage)
WIN_BASE        EQU 08000H          ; the window: page 2, an even page's segment put there
WIN_HI          EQU 080H
; Page 3: the stacks are here, not in page 0. The extended BIOS (EXTBIO) wants
; the stack in page 3, the mapper support's ALL_SEG and FRE_SEG not in page 0
; or 2 (MSX-DOS 2 Program Interface Specification), and the compiler calls the
; kernel, which calls them, on its stack.
CMX_BASE        EQU 0C000H          ; the compiler's helper CMX (src/msx/compiler/CMX.ASM)
CMX_BUFS        EQU 0C500H          ;  and its seven 256-byte copies (C500H-CBFFH)
CMX_END         EQU 0CC00H
CSTK_LOW        EQU 0CC00H          ; the compiler's stack while it runs (2K)
CSTK_TOP        EQU 0D400H
K_STACK_TOP     EQU 0D500H          ; the kernel's stack (D400H-D4FFH)
K_STACK_SIZE    EQU 00100H
TPA_MIN         EQU 0D600H          ; the BDOS entry (0006H) must be at least this

; ---- MSX-DOS 2 -------------------------------------------------------------
BDOS            EQU 00005H
CMDLINE         EQU 00080H          ; length, then the command line
EXTBIO          EQU 0FFCAH          ; the extended BIOS (D = 4, E = 2: the mapper support)
HOKVLD          EQU 0FB20H          ; bit 0: the extended BIOS is there

; File modes (K_FOPEN B), the same values as the Next's and the X1's
FA_READ         EQU 001H
FA_CREATE_TRUNC EQU 00EH            ; write, create or truncate
FA_CREATE_NEW_W EQU 006H            ; write, create; fails if it is there

; ---- Logical pages (8K) ------------------------------------------------------
; Page p is half p & 1 of the storage's segment pair p / 2 (16K, borrowed when
; either half is first used). The pages the compiler puts in the window
; (C_WIN: PG_DATA = PG_CALLS, PG_MAP, PG_ASMFIX, PG_INC) are even: at 8000H
; when their segment is in page 2 (tools/build.py checks).
PG_DATA         EQU 0               ; scratch (W)
PG_LINES        EQU 1               ; the first code address of each line
PG_MAP          EQU 2               ; the map text (W)
PG_COMPX        EQU 3               ; CMX as SLANG.DAT has it
PG_ASMFIX       EQU 4               ; #ASM forward references (W)
PG_COMP0        EQU 5               ; the compiler: resident (COMP_BASE)
PG_INC          EQU 6               ; #INCLUDE files, PG_INCN pages in a row (the first: W)
PG_INCN         EQU 5
PG_FILER        EQU 10              ;  (the pool's last: the X1's filer page)
PG_COMP1        EQU 11              ; the compiler's overlays (OVL_BASE): front end,
PG_COMP2        EQU 12              ;  back end,
PG_COMP3        EQU 13              ;  the #ASM assembler,
PG_COMP4        EQU 14              ;  FLOAT
PG_CDATA        EQU 15              ; (not a page of the storage: CDATA_BASE is RAM)
PG_TEXT         EQU 16              ; the source text, PG_TEXTN pages in a row
PG_TEXTN        EQU 8
TEXT_MAX        EQU 0FFFFH
PG_OUT0         EQU 24              ; the output, run address 0000H-DFFFH
PG_OUTN         EQU 7               ;  (PG_OUT0 + address / 8K)
PG_SLB0         EQU 31              ; the runtime library SLANGMSX2.SLB, PG_SLBN pages
PG_SLBN         EQU 8
PG_MAX          EQU 39              ; pages 0..PG_MAX-1; others are not the storage's
PG_GSAVE        EQU 0FDH            ; #MODULE (the Next's): not a page here (C_WIN falls back
                                    ;  to PG_DATA, the compile stops with an error)
PG_RAW          EQU 0FEH            ; //#PAGE (the Next's): neither
; #MODULE's page numbers (the Next's): only as numbers in its tables
PG_USER_FIRST   EQU 30
PG_USER_LAST    EQU 55
PG_WIDE_FIRST   EQU 56
PG_WIDE_LAST    EQU 185

; ---- Component ids ------------------------------------------------------------
COMP_KERNEL     EQU 0FFH            ; IDE_HOME: back to the kernel (the end of a compile)
COMP_COMPILER   EQU 1

; ---- IDE hand-over block (K_IDEBLOCK -> HL), as the X1's ---------------------------
IDE_HOME        EQU 0
IDE_MODE        EQU 1
IDE_RESULT      EQU 2
IDE_ERRORS      EQU 3
IDE_ERRLINE     EQU 4
IDE_LINESOK     EQU 6
IDE_WIDE        EQU 7
IDE_PC          EQU 8
IDE_SP          EQU 10
IDE_DATAPG      EQU 12
IDE_MODPAGES    EQU 16
IDE_MODPAGESN   EQU 20
IDE_CODEEND     EQU 36
IDE_EXTREAD     EQU 38
IDE_LINKMODE    EQU 40
IDE_MAPWARN     EQU 41
IDE_RUNGUARD    EQU 42
IDE_OUTCRC      EQU 44
IDE_WORKAT      EQU 46
IDE_MAPNAME     EQU 48              ; msx: NAME.MAP for SLANG /M (0: no map), 64 bytes
IDE_MAPHIT      EQU 112             ; msx: 1 = the compile read a file named as NAME.MAP
IDE_SIZE        EQU 113
IDE_RUN         EQU 0
IDE_COMPILEONLY EQU 1
IDE_NEXOUT      EQU 2
IR_NONE         EQU 0
IR_OK           EQU 1
IR_ERRORS       EQU 2
IR_REFUSED      EQU 3
METHOD_BANK     EQU 0
METHOD_FILE     EQU 1

GA_NAME_MAX     EQU 63              ; names (K_FOPEN): at most this many characters

; Run result block (K_LASTRUN: never a run here)
RI_REASON       EQU 0
RI_STEP         EQU 3
RI_CODE         EQU 4
RI_SIZE         EQU 8
