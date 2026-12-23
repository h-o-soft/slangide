; Kernel entry points only the zxn host has (included by src/kapi.inc). The
; x1cli kernel keeps their places in the jump table and answers "not here"
; (CF = 1, A = 0FFH: K_UNSUPPORTED), but for K_GETSPEED: A = 0 (the X1's one
; speed), CF = 0 (x1/kernel/TEXT.ASM).
K_FRAMES      EQU K_BASE+02DH
K_SETSPEED    EQU K_BASE+030H
K_TIMED       EQU K_BASE+036H
K_GETSPEED    EQU K_BASE+039H
K_LASTMETHOD  EQU K_BASE+03FH
K_FRAMESRESET EQU K_BASE+042H
K_LOADFRAMES  EQU K_BASE+045H
K_PAGEPHYS    EQU K_BASE+057H
K_SHOWUSER    EQU K_BASE+06AH
K_BANK        EQU K_BASE+07FH     ; B: IDE_BANK (the page map)
K_SETRAW      EQU K_BASE+082H     ; //#PAGE: E = physical page for PG_RAW
K_WIDEHOLD    EQU K_BASE+085H     ; #MODULE: pages 56-185 reserved until K_WIDEFREE (CF: not all)
K_WIDEFREE    EQU K_BASE+088H     ; #MODULE: and given back (also after a run)
; x1cli: the compile stopped by BREAK (the compiler's X_SPIN): the kernel
; cleans up, says so and goes back to LSX-Dodgers. In the place of the X1
; IDE's K_RETURN (never a run here).
K_STOPPED     EQU K_BASE+04BH
