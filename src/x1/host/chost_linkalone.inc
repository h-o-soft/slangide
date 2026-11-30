; Compiler host: the stand-alone link's variant (common/compiler/LINK.ASM),
; after C_LINKVARIANTS. x1: a stand-alone link (IDE_LINKMODE,
; chost_linkmode.inc) reads each piece X the IDE replaces from the record of
; its original X__ORIG (libpack ALONE_VARIANT, bit 2 of CV_VARIANTS): the
; runtime's own pieces call X by its index, so all of them get the original.
 CALL K_IDEBLOCK
 LD DE,IDE_LINKMODE
 ADD HL,DE
 LD A,(HL)
 AND 4
 LD HL,CV_VARIANTS
 OR (HL)
 LD (HL),A
