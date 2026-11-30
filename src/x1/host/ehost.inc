; Editor host: values the editor reads from its host (x1).
; Included by common/editor/EDITOR.ASM before any code.

; A scan (K_SCANKEY, the sub CPU) and E_PAUSE (ehost_pause.inc: to the next
; vertical blank) take a frame (1/60 s): the first repeat after E_DELAY +
; E_RATE frames, about 0.5 s, then each frame, or as soon as the key's work
; is done when it takes longer (as FE on the X1; counted
; scans of 2.8 ms, and a long redraw put the next repeat off).
E_DELAY         EQU 30              ; frames before a held key repeats
E_RATE          EQU 1               ; then every this many frames
E_FRAME_LOOPS   EQU 1360            ; E_PAUSE's polls in a frame (49 T each at 4 MHz)

E_MARK_TAB      EQU 01CH            ; the CG ROM's marks: right arrow,
E_MARK_EOL      EQU 01FH            ;  down arrow

; x1's own editor data, after the common data (E_DATATAB ends at
; E_DATA+0F40H; tools/build.py checks it)
E_RDBUF         EQU E_DATA+0F40H    ; a piece of the text for a line
E_RDBUF_SIZE    EQU 64              ; (a row needs about a line; a longer
                                    ;  line takes another piece)
E_SCARGS        EQU E_RDBUF+E_RDBUF_SIZE    ; K_SCOPY's arguments (8)
E_XRAW          EQU E_SCARGS+8      ; the key K_SCANKEY gave last
E_XPEND         EQU E_XRAW+1        ; a letter to give next (a function key)
E_XKEPT         EQU E_XPEND+1       ; 1: a save kept both its files (savemsg)
E_COMLEN        EQU E_XKEPT+1       ; EXTEND W: the COM's length (word)
E_COMNEW        EQU E_COMLEN+2      ; EXTEND W: 1 = no COM seen and nothing asked
X_BKPEND        EQU E_COMNEW+1      ; 1: ESC R wrote a backup record, 2: BK_SAY to add (ehost_backup.inc)
X_BKNL          EQU X_BKPEND+1      ; a restored text's E_NL, put after E_ENTER's (0: none)
X_SCRPEND       EQU X_BKNL+1        ; 1: ESC R asked; after its result the screen is made the IDE's
X_LSXSAVED      EQU X_SCRPEND+1     ; 1: X_LSXCRTC holds LSX's table from the first start
X_LSXCRTC       EQU X_LSXSAVED+1    ; LSX's CRTC table (LSX_CRTCD, 16) as it was at the first start
X_LSXHEIGHT     EQU X_LSXCRTC+16    ;  and its _HEIGHT (LSX_HEIGHT)
X_MIRRORED      EQU X_LSXHEIGHT+1   ; 1: SCR_MIRROR holds what the VRAM shows (X_PRESENT)
X_DIRTYAT       EQU X_MIRRORED+1    ; the kernel's S_DIRTY (K_HOSTINFO HI_DIRTY), taken by X_PRESENT
X_CURCELL       EQU X_DIRTYAT+2     ; the cursor's cell's attribute in the copy (E_DRAWCURSOR)
X_CURATTR       EQU X_CURCELL+2     ;  and what it was before it was made inverse
X_MSGBLANK      EQU X_CURATTR+1     ; 1: row 23 drawn blank by E_DRAWMSG since (ehost_drawmsg.inc)
X_EX1HERE       EQU X_MSGBLANK+1    ; 1: EX1 read and its mark found (X_EX1; 0 before it reads)
X_SCRDMAOK      EQU X_EX1HERE+1     ; the scroll's DMA (EX1 X_ENTERED, once): 0 not tried, 1 good, 2 not
X_ATTROK        EQU X_SCRDMAOK+1    ; 1: X_ATTRTAB made at this E_ENTER (EX1 X_ENTERED); 0: the mirror
                                    ;  kept unknown (X_PRESENT: the kernel's K_PRESENT)
E_X1END         EQU X_ATTROK+1

; K_SCANKEY's function keys (src/x1/kernel/KEYS.ASM)
EK_F1           EQU 001H
EK_F5           EQU 005H
