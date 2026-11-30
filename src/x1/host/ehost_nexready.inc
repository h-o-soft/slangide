; Editor host: EXTEND W may write what the last compile made without
; compiling again. x1: a COM is linked as ESC C links it (stand-alone,
; chost_linkmode.inc), so when the last compile was a success (IDE_LINESOK:
; 1 from the compile on, 0 again at a change of the text) and was linked
; stand-alone (IDE_LINKMODE: not ESC R's link for the IDE), NAME.COM is
; written from the output as it is. An #INCLUDE file
; is taken as unchanged (the text alone decides; after changing
; one outside the IDE, ESC C once).
; A text named SOURCE.MAP is refused here, as E_COMPILE refuses it, and
; before the output pages are cleared: the last compile's output stays
; whole for a later EXTEND W.
; Included by common/editor/EDITOR.ASM at this place.
 LD HL,E_NAME
 LD DE,E_MAPFILE
 CALL E_SAMENAME_NEXT
 LD HL,E_MSG_MAPNAME
 JP Z,E_SETMSG
 CALL K_IDEBLOCK
 LD DE,IDE_LINESOK
 ADD HL,DE
 LD A,(HL)
 DEC A
 JR NZ,E_NEXREADY_NO
 CALL K_IDEBLOCK
 LD DE,IDE_LINKMODE
 ADD HL,DE
 LD A,(HL)
 OR A
 JP NZ,E_WRITENEX
E_NEXREADY_NO:
