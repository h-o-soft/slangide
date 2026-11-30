; Editor host: values the editor reads from its host (zxn).
; Included by common/editor/EDITOR.ASM before any code.

; As FE on LSX-Dodgers (25 frames, then every 3): at 28MHz a scan is about
; 34,230 T, and a key's handling and redraw about 0.05-0.22M T (the
; cursor's rows only, or everything when the screen moves), so the
; first repeat comes after E_DELAY + E_RATE scans (about 0.5 s) and then
; every E_RATE scans and a redraw (about 58-64 ms).
E_DELAY         EQU 360             ; scans before a held key repeats
E_RATE          EQU 46              ; then every this many scans

E_MARK_TAB      EQU 9               ; the font's marks (tools/font.py)
E_MARK_EOL      EQU 13
