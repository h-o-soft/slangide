; Compiler host: an #INCLUDE file read into PG_INC: what the host keeps of
; the text dropped; a built library's .LIB gets its text instead
; (F_LIBSWAP in the back end's page, src/x1/host/chost_libswap.inc,
; the overlay before it mapped again).
; x1cli (as the x1): included by common/compiler/PREPROC.ASM at this place (src/x1/compiler/CX1.ASM).

 CALL X_TEXTDROP                ; (first: the swap reads the file)
 LD HL,(CV_OVL)                 ; L = the overlay now
 PUSH HL
 LD E,PG_COMP2
 CALL C_OVERLAY
 CALL F_LIBSWAP
 POP HL
 LD E,L
 CALL C_OVERLAY
