; Common end: the IDE runtime (generated from lib/zxn_ide.asm), stand-ins for
; the zxn file fragments, and the symbols a linker would provide.
 INCLUDE "zxn_ide_gen.asm"
 INCLUDE "STANDIN.inc"
RUNTIME_INIT:
 RET
__WORK__   EQU 0D000H
__IYWORK   EQU 0D100H
__IYEND    EQU 0D200H
__WORKEND__ EQU 0D200H
__STACKTOP EQU 0E000H
__LOWRAM   EQU 40
PROGRAM_END:
