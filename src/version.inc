; SLANG IDE for ZX Spectrum Next - the version, in this one place.
; INCLUDEd in the middle of the kernel's title (K_TITLE, the start screen);
; tools/dist.py reads it and names the release package SLANGIDE-<version>.zip.
; How to raise it: README.md. (A string EQU cannot go to AILZ80ASM's -sym file.)
 DB "0.3.0"
