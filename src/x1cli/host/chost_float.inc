; Compiler host: C_FLOATOP, an operation of the FLOAT page.
; x1cli: BREAK is looked at first (X_SPIN, chost_text.inc: SHIFT+BREAK stops
; the compile). Converting a FLOAT constant to its exact value can run for
; seconds without loading another block, so X_SPIN's own calls before each
; block are not enough there.
C_FLOATOP:
 CALL X_SPIN
 JP X_FLOATOP
