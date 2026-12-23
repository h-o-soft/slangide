; Compiler host: the built libraries (docs/libbin.md).
; x1cli (as the x1): the bundle in PG_LIBB (src/x1/compiler/CX1.ASM). Included by
; common/compiler/SYM.ASM at this place.

C_LIBNAME:      JP X_LIBNAME        ; CD_NAME not found: a built library's name? -> HL, NC
C_LIBBLOCK:     JP X_LIBBLOCK       ; this #ASM starts a built unit? -> HL = item, NC
C_LIBBYTE:      JP X_LIBBYTE        ; HL = bundle offset -> A
C_LIBBASE:      JP X_LIBBASE        ; A = segment, DE = its place
C_LIBGETBASE:   JP X_LIBGETBASE     ; A = segment -> DE = its place
C_LIBVALUE:     JP X_ENTRYVALUE     ; HL = a name's entry -> DE = its value
C_LIBDONE:      JP X_LIBDONE        ; the unit is placed
C_LIBNAMETO:    JP X_LIBNAMETO      ; HL = a name in the bundle -> CD_NAME, HL past it
C_LIBTAIL:      JP X_LIBTAIL        ; DE = the scope the unit at hand leaves
C_LIBLASTOF:    JP X_LIBLASTOF      ; CD_NAME a unit's last label -> DE = its scope's 2 bytes, NC
