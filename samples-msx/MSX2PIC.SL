// Shows a SCREEN 5 picture file (as BASIC's BSAVE "PIC.SC5",&H0,&H69FF,S writes it), read with VDP_BLOAD (msx2, msxlsx)
//   slangbuild examples/MSX2PIC.SL -E msx2
// VDP_BLOAD opens the file, reads it into the given page at the address in BSAVE's header, and closes it.
// The picture need not be in the program. A key ends it

VAR R;

MAIN()
{
    MSX_SCREEN(5);
    R = VDP_BLOAD(0, "PIC.SC5", 0);    // opened as file number 0, into page 0
    IF R <> 0 THEN {
        MSX_SCREEN(0);
        PRINT("PIC.SC5 ERROR ", R, /);   // 1 = cannot open, 2 = not a BSAVE file, 3 = cannot read it all
        RETURN;
    }
    WHILE INKEY(0) == 0 DO { }
}
