; Compiler host: a byte of the SLB.
; msx: included by common/compiler/SLB.ASM at this place. The runtime library
; has four 256-byte copies here (M_SLBBYTE, src/msx/compiler/CMX.ASM), not the
; one of the X1's.

C_SLBBYTE: JP M_SLBBYTE
