; Editor data, in its second page after the code (B000H-BFFFH). It
; survives switching to the compiler and back. The kernel checks and
; reloads only the code part of the page (EDIT_CODE1). The editor runs on
; the kernel's stack: the kernel maps its data window at MMU5 at times.

E_DATA          EQU OVL_BASE+EDIT_CODE1
E_MAGIC         EQU E_DATA+000H     ; "EDT1" once initialised
E_LEN           EQU E_DATA+004H     ; text length (word)
E_GS            EQU E_DATA+006H     ; gap start = cursor (buffer position)
E_GE            EQU E_DATA+008H     ; gap end (buffer position)
E_TOP           EQU E_DATA+00AH     ; text position of the first line shown
E_TOPLINE       EQU E_DATA+00CH     ; its line number (1-based)
E_LINE          EQU E_DATA+00EH     ; cursor line (1-based)
E_COL           EQU E_DATA+010H     ; cursor column (0-based)
E_WANT          EQU E_DATA+012H     ; column wanted when moving up and down
E_HS            EQU E_DATA+014H     ; first column shown
E_NL            EQU E_DATA+016H     ; new line: 1 CR, 2 LF, 3 CR LF
E_DIRTY         EQU E_DATA+017H     ; 1 = changed since loaded or saved
E_WIN6          EQU E_DATA+018H     ; logical page at MMU6 / MMU7 (0FFH none)
E_WIN7          EQU E_DATA+019H
E_CAPSL         EQU E_DATA+01AH     ; caps lock
E_HELD          EQU E_DATA+01BH     ; key held down (code) for repeating
E_HELDN         EQU E_DATA+01CH     ; scans it has been held (word)
E_SAVCUR        EQU E_DATA+020H     ; cursor (text position) while away
E_TMP           EQU E_DATA+024H     ; scratch (12 bytes)
E_CPS           EQU E_DATA+038H     ; gap moves: source, destination (words)
E_CPD           EQU E_DATA+03AH
E_NAME          EQU E_DATA+040H     ; file name (NUL), 40 bytes
E_NAMEMAX       EQU 34              ; longest name typed: + ".TMP" + NUL fits 40
E_MSG           EQU E_DATA+070H     ; message line (NUL), 82 bytes
E_RDPOS         EQU E_DATA+0C2H     ; the reader (ETEXT.ASM): next buffer position
E_RDTXT         EQU E_DATA+0C4H     ; the piece's text position
E_RDPTR         EQU E_DATA+0C6H     ; the piece's window address
E_RDEOT         EQU E_DATA+0C8H     ; 1: at the text end; then a 0 byte (E_RDEOT+1)
E_DLROW         EQU E_DATA+0CAH     ; drawing: the row being drawn
E_CURROW        EQU E_DATA+0CBH     ; the cursor's row
E_MSGATTR       EQU E_DATA+0CCH     ; the message row's colour (E_SETMSG)
E_FIND          EQU E_DATA+0D0H     ; search string (length + chars), 34 bytes
E_INPUT         EQU E_DATA+100H     ; prompt input (NUL), 64 bytes
E_NAME2         EQU E_DATA+140H     ; .TMP / .BAK names, 40 bytes each
E_NAME3         EQU E_DATA+168H
E_MAPN          EQU E_DATA+190H     ; map view: entries, first shown, current
E_MAPTOP        EQU E_DATA+192H
E_MAPCUR        EQU E_DATA+194H
E_MAPSORT       EQU E_DATA+196H     ; 0 as written, 1 by name, 2 by address
E_MAPIDX        EQU E_DATA+200H     ; map view: offset of each line (512 words)
E_MAPMAX        EQU 512
; The filer (EFILER.ASM): whole paths ("X:/A/B", 63 characters + NUL).
E_DIR           EQU E_DATA+600H     ; the folder of the file being edited
E_BOOTDIR       EQU E_DATA+640H     ; the IDE's folder when it started
E_FDIR          EQU E_DATA+680H     ; the folder seen
E_FDIR2         EQU E_DATA+6C0H     ; scratch
E_FSRC          EQU E_DATA+700H     ; the entry operated on
E_FDST          EQU E_DATA+740H     ; where it goes
E_FWORK         EQU E_DATA+780H     ; the work file of a copy
E_FBAK          EQU E_DATA+7C0H     ; the old destination put aside
E_FPART         EQU E_DATA+800H     ; a part of a typed path
E_FNAMEBUF      EQU E_DATA+840H     ; a name split off a path
E_FSELBUF       EQU E_DATA+880H     ; the current entry's name
E_FN            EQU E_DATA+8C0H     ; entries (word)
E_FTOP          EQU E_DATA+8C2H     ; first shown (word)
E_FCUR          EQU E_DATA+8C4H     ; current (word)
E_FPTR          EQU E_DATA+8C6H     ; next record in PG_FILER (word)
E_FDIGIT        EQU E_DATA+8C8H     ; the digit of a work name (word)
E_FNEW          EQU E_DATA+8CAH     ; E_FINSTALL: the new file (word)
E_FSELNAME      EQU E_DATA+8CCH     ; the current entry's name (word)
E_FFULL         EQU E_DATA+8CEH     ; 1: the list is full
E_FH1           EQU E_DATA+8CFH     ; handles (0FFH: closed)
E_FH2           EQU E_DATA+8D0H
E_FVERIFY       EQU E_DATA+8D1H     ; 1: verify the copy
E_FMOVE         EQU E_DATA+8D2H     ; 1: moving, 0: copying
E_FATTR         EQU E_DATA+8D3H     ; the entry's attribute
E_FEXISTS       EQU E_DATA+8D4H     ; 1: the destination is there
E_FKEEP         EQU E_DATA+8D5H     ; 1: both files were kept
E_FDRAW_ROWN    EQU E_DATA+8D6H     ; the row being drawn
E_FKEY          EQU E_DATA+8D8H     ; E_FSORT: the record being placed (word)
E_FMAX          EQU 400             ; entries in the list
E_DEST          EQU E_DATA+0C20H    ; A: the name E_SAVEFILE writes (E_NAME or E_NEXNAME)
E_NEXNAME       EQU E_DATA+0C40H    ; A: NAME.NEX, 40 bytes
E_DATAN         EQU E_DATA+0C80H    ; //#PAGE: //#PAGE lines found
E_DATALN        EQU E_DATA+0C81H    ; //#PAGE: the line being read (word)
E_DATAPG        EQU E_DATA+0C83H    ; //#PAGE: the page being read into
E_DATAH         EQU E_DATA+0C84H    ; //#PAGE: the data file's handle
E_DATAPAGES     EQU E_DATA+0C85H    ; //#PAGE: pages written (bit = page 30..61), 4 bytes
E_DATABANKS     EQU E_DATA+0C89H    ; //#PAGE: 16K banks to the NEX (bit = bank 15..30), 2 bytes
E_NEXBANKS      EQU E_DATA+0C8BH    ; //#PAGE: 16K banks in the NEX being written
E_DATACUR       EQU E_DATA+0C8CH    ; //#PAGE: the record being read (word; kernel calls may change IX)
E_ROWPOS        EQU E_DATA+0C90H    ; drawing: each text row's line start (text position), E_ROWS words
E_REDRAW        EQU E_DATA+0CBCH    ; 1: the last key changed only the cursor's row (E_DRAW)
E_LASTCURROW    EQU E_DATA+0CBDH    ; the cursor's row when last drawn
E_LASTTOP       EQU E_DATA+0CBEH    ; E_TOP when last drawn (0FFFFH: draw everything)
E_LASTTOPLINE   EQU E_DATA+0CC0H    ; E_TOPLINE when last drawn
E_LASTHS        EQU E_DATA+0CC2H    ; E_HS when last drawn
E_LASTLEN       EQU E_DATA+0CC4H    ; E_LEN when last drawn
E_LASTROWS      EQU E_DATA+0CC6H    ; rows with a line when last drawn whole (E_ROWPOS kept)
E_DATATAB       EQU E_DATA+0D00H    ; //#PAGE: 16 records: page, name (35)
E_FIDX          EQU E_DATA+900H     ; where each entry is in PG_FILER (words)
E_DATAEND       EQU E_FIDX+2*E_FMAX

E_CAP           EQU 0FFFFH          ; buffer size (text + gap)
E_ROWS          EQU 22              ; text rows; then the status and message rows
E_ROW_STATUS    EQU 22
E_ROW_MSG       EQU 23
E_ATTR          EQU 00EH            ; white (CON_ATTR)
E_ATTR_INV      EQU 010H            ; palette 16/17: black on white (the cursor)
E_ATTR_STATUS   EQU 00AH            ; cyan
E_ATTR_MARK     EQU 00CH            ; yellow: a line end's and a TAB's marks (as FE)
E_ATTR_CTRL     EQU 006H            ; magenta: other control characters, shown as ?
E_ATTR_EOF      EQU 00AH            ; cyan: [EOF]
E_ATTR_ERR      EQU 004H            ; red: a message that starts with E_ERR
E_ERR           EQU 1               ; first byte of an error message (not shown)
; E_MARK_TAB, E_MARK_EOL (the font's marks): host/ehost.inc

; key codes from E_GETKEY besides printable characters
EK_LEFT         EQU 008H
EK_RIGHT        EQU 009H
EK_DOWN         EQU 00AH
EK_UP           EQU 00BH
EK_BACK         EQU 00CH            ; DELETE (CAPS 0): the character before
EK_ENTER        EQU 00DH
EK_EDIT         EQU 00EH            ; EDIT (CAPS 1): line start / end
EK_PGUP         EQU 00FH            ; TRUE VIDEO (CAPS 3)
EK_PGDN         EQU 010H            ; INV VIDEO (CAPS 4)
EK_FDEL         EQU 011H            ; GRAPH (CAPS 9): the character at the cursor
EK_BREAK        EQU 01BH            ; BREAK (CAPS SPACE)
EK_EXT          EQU 01CH            ; EXTEND (CAPS SYMBOL)
EK_TAB          EQU 013H            ; a TAB into the text (the X1's TAB key; the
                                    ;  Next has no key for it)
