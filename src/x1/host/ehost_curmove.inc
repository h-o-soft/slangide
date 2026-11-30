; Editor host: in E_DRAW, the view as when last drawn, before the cursor's
; rows are drawn again (common/editor/ESCREEN.ASM). x1: after a
; move with the text as it was, the two cursor cells only (X_CURMOVE,
; ehost_screen.inc), then the bars.
 CALL X_CURMOVE
 JP Z,E_DRAW_BARS
