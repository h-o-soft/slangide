; Kernel entry points for components (jump table in src/zxn/kernel/KERNEL.ASM).
; Entries only one host has are in its host/kapi_host.inc (included at the end).
K_PUTC        EQU K_BASE+003H
K_PUTS        EQU K_BASE+006H
K_LOCATE      EQU K_BASE+009H
K_CLS         EQU K_BASE+00CH
K_GETKEY      EQU K_BASE+00FH
K_FOPEN       EQU K_BASE+012H
K_FCLOSE      EQU K_BASE+015H
K_FREAD       EQU K_BASE+018H
K_FWRITE      EQU K_BASE+01BH
K_FSEEK       EQU K_BASE+01EH
K_FUNLINK     EQU K_BASE+021H
K_PAGEFILL    EQU K_BASE+024H
K_RUNCOMP     EQU K_BASE+027H
K_EXIT        EQU K_BASE+02AH
K_PUTDEC      EQU K_BASE+033H
K_REFRESH     EQU K_BASE+03CH
K_RUNUSER     EQU K_BASE+048H
K_LASTRUN     EQU K_BASE+04EH
K_TEXTCOPY    EQU K_BASE+051H
K_SESSION     EQU K_BASE+054H
K_TEXTLOAD    EQU K_BASE+05AH
K_RUNIMAGE    EQU K_BASE+05DH
K_FSYNC       EQU K_BASE+064H     ; after the magic word at 6060H
K_IDEBLOCK    EQU K_BASE+067H
K_SETTEXTLEN  EQU K_BASE+06DH
K_FRENAME     EQU K_BASE+070H
K_OPENDIR     EQU K_BASE+073H     ; the filer
K_READDIR     EQU K_BASE+076H
K_CHDIR       EQU K_BASE+079H
K_GETCWD      EQU K_BASE+07CH
K_SCANKEY     EQU K_BASE+08BH     ; the key down now -> A = EK_* / character, 0 = none (no wait)
K_HOSTINFO    EQU K_BASE+08EH     ; -> HL = the host's facts (HI_*)
K_SREAD       EQU K_BASE+091H     ; A = page, HL = offset, DE = RAM, BC = count: storage -> RAM; CF: no page
K_SWRITE      EQU K_BASE+094H     ; the same, RAM -> storage (the storage entries: A = page)
K_SPEEK       EQU K_BASE+097H     ; A = page, HL = offset -> A
K_SPOKE       EQU K_BASE+09AH     ; A = page, HL = offset, E = byte
K_SPEEKW      EQU K_BASE+09DH     ; A = page, HL = offset -> DE = word
K_SPOKEW      EQU K_BASE+0A0H     ; A = page, HL = offset, DE = word
K_SCOPY       EQU K_BASE+0A3H     ; storage -> storage (the gap)
K_SMAP        EQU K_BASE+0A6H     ; A = page, E = 0 read / 1 write -> the window (WIN_BASE) holds it
K_SFLUSH      EQU K_BASE+0A9H     ; the window back to its page if written
K_PRESENT     EQU K_BASE+0ACH     ; the screen copy to the screen (zxn: nothing to do)
K_SCRADDR     EQU K_BASE+0AFH     ; A = row -> HL = its first cell (character, attribute)
; Host facts (K_HOSTINFO): bytes at HL+HI_*
HI_HOST       EQU 0               ; 0 zxn, 1 x1
HI_COLS       EQU 1               ; the screen the editor writes (K_SCRADDR)
HI_ROWS       EQU 2
HI_FLAGS      EQU 3               ; HIF_*
HIF_MKDIR     EQU 001H            ; folders can be made
HIF_LONGNAME  EQU 002H            ; names longer than 8.3
 INCLUDE "host/kapi_host.inc"
