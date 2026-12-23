; Compiler host: a character of the source text.
; x1cli: included by common/compiler/LEX.ASM at this place (src/x1/compiler/CX1.ASM).

C_TEXTCHAR: JP X_TEXTCHAR

; ---------------------------------------------------------------------------
; X_SPIN looks at BREAK. XCACHE.inc calls it before it loads a block into a
; copy (the IDE shows something moving there), and C_FLOATOP before each
; FLOAT operation. The compiler runs with interrupts off (C_MAIN's DI), so
; LSX-Dodgers reads no keys while it works; the 8255's port B bit 0 (BREAK:
; 0 while SHIFT+BREAK is held, as the IDE's watch over a run reads it) is
; read here instead. Held: the kernel's K_STOPPED (it does not come back).
; Neither output file has been opened at these points: NAME.MAP is written
; at the end of the map without loading a block (X_MAPWRITE), and NAME.COM
; by the kernel after the compiler. Else every register and the flags are
; kept.
; ---------------------------------------------------------------------------
X_SPIN:
 PUSH AF
 PUSH BC
 LD BC,PPI_B
 IN A,(C)
 RRCA
 JP NC,K_STOPPED
 POP BC
 POP AF
 RET
