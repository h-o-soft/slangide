; Editor host: the save steps found the old file under the name: whether it
; may be put aside. x1: not when EXTEND W saw no COM there and so asked
; nothing (E_COMNEW): the new one goes, nothing is replaced.
; Included by common/editor/EFILE.ASM at this place.
 LD A,(E_COMNEW)
 OR A
 JP NZ,E_SAVEFILE_GONE
