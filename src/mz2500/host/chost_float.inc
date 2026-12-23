; The X1 helper skips call tracking. MZ needs it for #MODULE link checks.
C_FLOATOP:
 EX (SP),HL
 PUSH AF
 LD A,(HL)
 CP FOP_CALL
 JP Z,X_FOP_PAGE
 POP AF
 EX (SP),HL
 JP X_FLOATOP
