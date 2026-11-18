; Common start of a test program (test_kernel.py): raw binary at USER_BASE, entry first.
; PARAMS (16 bytes at 8010H) are patched by the test harness.
 INCLUDE "layout.inc"
 ORG USER_BASE
 JP SLANGINIT
 DS 08010H-$
PARAMS: DS 16
