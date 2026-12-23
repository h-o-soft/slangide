; x1 kernel (EMM.ASM): the pages the storage has. x1: the IDE's.
; The pages the storage has, in order (n = 0, 1, ...). build.py checks that
; none is twice and that they fit.
EM_PAGES:
 DB PG_DEMO, PG_DATA, PG_COMP0, PG_COMP1
 DB PG_TEXT, PG_TEXT+1, PG_TEXT+2, PG_TEXT+3, PG_TEXT+4, PG_TEXT+5, PG_TEXT+6, PG_TEXT+7
 DB PG_EDIT0, PG_EDIT1, PG_EX1, PG_LINES, PG_MAP, PG_FILER   ; (EX1)
 DB PG_COMP2, PG_COMP3, PG_COMP4, PG_COMPX           ; the compiler
 DB PG_SLB0, PG_SLB0+1, PG_SLB0+2, PG_SLB0+3, PG_SLB0+4
 DB PG_INC, PG_INC+1, PG_INC+2, PG_INC+3, PG_ASMFIX
 DB PG_OUT0, PG_OUT0+1, PG_OUT0+2, PG_OUT0+3, PG_OUT0+4, PG_OUT0+5, PG_OUT0+6
 DB PG_SAVE0, PG_SAVE0+1                             ; a run
 DB PG_SLB0+5, PG_SLB0+6, PG_SLB0+7                  ; the SLB's last 3: at the
                                                    ;  end, so that each page before keeps its
                                                    ;  place in the EMM (a run's record)
 DB PG_LIBB, PG_LIBB+1, PG_LIBB+2                    ; the built libraries: at the end too
EM_NPAGES       EQU $-EM_PAGES
 DB 0FFH
