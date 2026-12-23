; Compiler host: the map is about to be written (common/compiler/MAP.ASM).
; x1cli (as the msx): CV_MAPSKIP (a file read was named SOURCE.MAP: F_NOTMAP, the X1's and
; the Next's fixed map name) is not this host's: its map is NAME.MAP, and the
; kernel says when a file read had that name (IDE_MAPHIT, chost_mapfile.inc).
; Keeps every register.

 PUSH AF
 XOR A
 LD (CV_MAPSKIP),A
 POP AF
