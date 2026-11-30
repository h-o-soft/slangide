; Editor host: the keys on the status row after its numbers (E_STR_HELP).
; x1: ESC is the command key. 33 characters: with the longest name and
; numbers before it (44: "NAMEXXXX.EXT* Line 65535 Col 65535 Len 65535")
; the row of 80 holds it whole. Included by common/editor/ESCREEN.ASM.
 DB "  ESC: R run S save L load Q quit",0
