; Editor host: at the start of E_PROTFILE (common/editor/EFILER.ASM): HL =
; whole path; RET Z when the IDE uses that file, else on with HL kept.
; x1: SLANGIDE.DAT anywhere too (its parts are read from it again after a
; run; SLANGIDE.COM is E_FPROT_NEX: ehost_protnames.inc), and SLANGIDE.SWP
; in any folder of E:: the kernel refuses that name anywhere on E:
; while the swap file is in use (F_SWAPNAME: a folder LSX cannot read falls
; back to the root, where the swap file is), but its own failures do not say
; why. The path is the filer's resolved one (X:/folders/NAME); another
; drive's SLANGIDE.SWP is a file as any other.

 PUSH HL
 LD DE,EH_PF_DAT
 CALL E_NAMEIS
 POP HL
 RET Z
 LD A,(HL)
 CALL E_UPPER
 CP 'E'
 JR NZ,EH_PF_ON
 INC HL
 LD A,(HL)
 DEC HL
 CP ':'
 JR NZ,EH_PF_ON
 PUSH HL
 LD DE,EH_PF_SWP
 CALL E_NAMEIS
 POP HL
 RET Z
 JR EH_PF_ON
EH_PF_DAT:   DB "SLANGIDE.DAT",0
EH_PF_SWP:   DB "SLANGIDE.SWP",0
EH_PF_ON:
