; Compiler host: the link's mode (common/compiler/PRESCAN.ASM). HL = IDE_MODE
; in the IDE block. The x1 links stand-alone (the x1 runtime's own fragments)
; for every mode but IDE_RUN: ESC C makes what ESC W writes, a COM that runs
; on its own. Only ESC R takes the IDE's fragments (lib/x1_ide.asm). The
; mode goes to IDE_LINKMODE, for the link (chost_linkalone.inc: the SLB's
; X__ORIG read in X's place) and for the editor's EXTEND W
; (ehost_nexready.inc). The names are looked up as they are (A = 0: no
; NAME__NEX, NAME__ORIG first, SLB.ASM C_SLBLOOKUP).
 LD A,(HL)
 SUB IDE_RUN+1
 SBC A,A                        ; 0FFH for IDE_RUN
 CPL                            ; 0FFH for the others (stand-alone)
 LD DE,IDE_LINKMODE-IDE_MODE
 ADD HL,DE
 LD (HL),A
 INC HL                         ; IDE_MAPWARN: none yet (chost_mapwarn.inc)
 LD (HL),0
 XOR A
