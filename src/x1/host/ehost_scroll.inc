; Editor host: at E_DRAW_ALL's start (common/editor/ESCREEN.ASM). x1: the
; view moved a line with the cursor: EX1 moves the rows the screen
; keeps and the new row is drawn (ehost_screen.inc X_SCROLL); then the bars.
 CALL X_SCROLL
 JP Z,E_DRAW_BARS
