; SLANG IDE kernel - variables (included by KERNEL.ASM after the code).
K_TEXTLEN:     DW 0
K_SESS_VALID:  DB 0
K_SESS_SLOT:   DB 0
K_SLOTTMP:     DB 0
K_STATETMP:    DB 0
K_HANDLE_TMP:  DB 0
K_RUNSTEP:     DB 0
K_WIDE_N:      DB 0               ; B: pages reserved from PG_WIDE_FIRST for the run
K_AUTO_SLOT:   DB 0
K_AUTO_LEN:    DW 0
K_AUTO_CRC:    DW 0
K_LA_SLOT:     DB 0               ; autosave being loaded: slot, length, CRC
K_LA_LEN:      DW 0
K_LA_CRC:      DW 0
K_CRC_RES:     DW 0
K_CRC_CODE:    DS 2*K_CODEPAGES_N     ; demo, compiler and library pages (K_CODEPAGES)
K_RELOAD_HIGH: DW 0                   ; NEX offset bits 16-23 for K_RELOAD
K_CHUNKFN:     DW 0                   ; K_CHUNKS: routine for each page
K_CRCACC:      DW 0                   ; CRC carried over the pages
K_SHORTWR:     DB 0                   ; a text page was written short
K_IDE:         DB COMP_EDITOR         ; IDE hand-over block (IDE_*)
               DS IDE_SIZE-1
K_CRC_TEXT:    DW 0
K_CRC_GATE:    DW 0
K_RUN_ENTRY:   DW 0               ; entry and stack guard of the next run
K_RUN_GUARD:   DW 0
K_RUNINFO:     DS RI_SIZE
K_RTHANDLES:   DS RT_NHANDLES
K_SESS_REC:    DS REC_SIZE
K_RECBUF:      DS REC_SIZE
K_RECBUF2:     DS REC_SIZE
K_FILENAME:    DS 24
K_SYSSAVE:     DS SYS_SAVE_LEN
 ALIGN 256
K_CRCHI:       DS 256
K_CRCLO:       DS 256
