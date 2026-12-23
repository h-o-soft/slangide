C_TEXTCHAR: JP X_TEXTCHAR

; The first module can be a long way into the code pass. Count cache
; refills before it, independently of the kernel's module and I/O ticks.
; The resident compiler is loaded afresh for each slc invocation.
X_SPIN:
 PUSH AF
 LD A,(CV_MODN)
 OR A
 JR NZ,MZ25_SPIN_DONE
 LD A,(CV_ERRORS)
 OR A
 JR NZ,MZ25_SPIN_DONE
 LD A,(MZ25_SPIN_LEFT)
 OR A
 JR Z,MZ25_SPIN_DONE
 LD A,(MZ25_SPIN_COUNT)
 DEC A
 LD (MZ25_SPIN_COUNT),A
 JR NZ,MZ25_SPIN_DONE
 LD A,48
 LD (MZ25_SPIN_COUNT),A
 LD A,(MZ25_SPIN_LEFT)
 DEC A
 LD (MZ25_SPIN_LEFT),A
 LD A,'.'
 CALL K_PUTC
MZ25_SPIN_DONE:
 POP AF
 RET
MZ25_SPIN_COUNT: DB 16
MZ25_SPIN_LEFT: DB 12
