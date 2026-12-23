; Startup-only routines in Stage. NextArg advances IX, B counts
; arguments including the current one. A4 strings are in page 2Fxx.
ParseOption:
 INC HL
 LD A,(HL)
 OR 20H
 INC HL
 CP 'o'
 JR Z,OutputOption
 CP 'v'
 JP NZ,Usage
 LD A,(AllowVideo)
 OR A
 JP NZ,Usage
 LD A,(HL)
 OR A
 JR Z,VideoOnly
 OR 20H
 CP 'e'
 JP NZ,Usage
 INC HL
 LD A,(HL)
 OR A
 JP NZ,Usage
 PUSH BC
 CALL EmOpen
 POP BC
VideoOnly:
 LD A,1
 LD (AllowVideo),A
 RET
OutputOption:
 LD A,(HL)
 OR A
 JP NZ,Usage
 LD A,(OutputArg+1)
 OR A
 JP NZ,Usage
 DEC B
 JP Z,Usage
 CALL NextArg
 CP '-'
 JP Z,Usage
 LD (OutputArg),HL
 RET
OutputArg: DW 0

; One BSD source and an optional literal output name, current directory only.
CopyName:
 LD DE,InputName
 LD B,60
 CALL NameLoop
 LD A,60
 SUB B
 CP 4
 JP C,Usage
 LD C,A
 LD B,0
 LD HL,InputName
 LD DE,OutputName
 LDIR
 DEC DE
 LD A,(DE)
 AND 0DFH
 CP 'L'
 JP NZ,Usage
 DEC DE
 LD A,(DE)
 AND 0DFH
 CP 'S'
 JP NZ,Usage
 DEC DE
 LD A,(DE)
 CP '.'
 JP NZ,Usage
 LD HL,(OutputArg)
 LD A,H
 OR A
 JR NZ,CustomName
 LD (SuffixPtr),DE
 LD HL,Suffix
 JP CopySuffix

; Keep the exact main name. Replace only its final extension for .Mnn.
CustomName:
 LD DE,OutputName
 LD B,18
 CALL NameLoop
 LD H,D
 LD L,E
 DEC HL
 LD A,(HL)
 CP '.'
 JP Z,Usage
 LD A,18
 SUB B
 DEC A
 JR Z,HaveStem
 LD B,A
FindSuffix:
 LD A,(HL)
 CP '.'
 JR Z,HaveSuffix
 DEC HL
 DJNZ FindSuffix
HaveStem:
 EX DE,HL
HaveSuffix:
 LD (SuffixPtr),HL
 LD DE,Suffix
 JP CopySuffix

NameLoop:
 LD A,(HL)
 OR A
 JR Z,NameEnd
 CP 33
 JP C,Usage
 CP '*'
 JP Z,Usage
 CP '?'
 JP Z,Usage
 CP ':'
 JP Z,Usage
 CP '/'
 JP Z,Usage
 LD (DE),A
 INC HL
 INC DE
 DJNZ NameLoop
 JP Usage
NameEnd:
 LD (DE),A
 RET
