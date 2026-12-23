; x1 kernel (EMM.ASM): the pages the storage has. x1cli: the command-line
; compiler's 38 (docs/x1cli.md): no editor, no run, no demo; the compiler's
; resident page and CX1 are not here: SLANG.DAT puts them in RAM, and when
; the compiler starts a second time K_RUNCOMP reads them again from
; SLANG.DAT (DAT.ASM D_RAMAGAIN). Page n is in the EMM's 8K slot
; n + 1 (kptraw.inc; slot 0 is the header): a page never crosses a 64K.
; The slots that start a 64K (8, 16, 24, 32: n = 7, 15, 23, 31) hold a page
; SLANG.DAT gives whole, whose bytes 0, 200H and 400H are not a RAM disk's
; marks (tools/build.py checks): what a compile writes never looks like one.
; tools/build.py also checks that none is twice, that every page the
; compiler uses is here, and that the slots fit 320KB.
EM_PAGES:
 DB PG_DATA, PG_LINES, PG_MAP, PG_ASMFIX, PG_INC, PG_INC+1, PG_INC+2     ; slots 1-7
 DB PG_COMP1                                                            ; 8 (64K)
 DB PG_INC+3, PG_FILER, PG_TEXT, PG_TEXT+1, PG_TEXT+2, PG_TEXT+3, PG_TEXT+4   ; 9-15
 DB PG_COMP2                                                            ; 16 (128K)
 DB PG_TEXT+5, PG_TEXT+6, PG_TEXT+7, PG_OUT0, PG_OUT0+1, PG_OUT0+2, PG_OUT0+3 ; 17-23
 DB PG_COMP3                                                            ; 24 (192K)
 DB PG_OUT0+4, PG_OUT0+5, PG_OUT0+6, PG_COMP4, PG_SLB0, PG_SLB0+1, PG_SLB0+2  ; 25-31
 DB PG_SLB0+3                                                           ; 32 (256K)
 DB PG_SLB0+4, PG_SLB0+5, PG_SLB0+6, PG_LIBB, PG_LIBB+1, PG_LIBB+2      ; 33-38
EM_NPAGES       EQU $-EM_PAGES
 DB 0FFH
