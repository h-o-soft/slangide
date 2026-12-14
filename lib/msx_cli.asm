; The command-line compiler for MSX-DOS 2 / Nextor (host msx): what its link
; needs besides slang's msx2 runtime. tools/libpack.py packs it with that
; runtime into SLANGMSX2.SLB (ENV_OVERRIDES["msx2"]).
;
; The compiler (src/common/compiler/STMT.ASM) puts CALL __IYCHK after each
; function's frame is made (ADD IY,BC): the IDEs check the IY frame there
; (lib/zxn_ide.asm, lib/x1_ide.asm). A COM of the command line runs on its
; own, as slangc's, where there is no such check: it returns at once.

; @name __IYCHK
RET
