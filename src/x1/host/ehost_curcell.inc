; Editor host: in E_DRAWCURSOR, HL = the cursor cell's attribute, before it
; is made inverse (common/editor/ESCREEN.ASM). x1: the cell and
; its attribute kept, for a move's quick redraw (ehost_curmove.inc).
 LD (X_CURCELL),HL
 LD A,(HL)
 LD (X_CURATTR),A
