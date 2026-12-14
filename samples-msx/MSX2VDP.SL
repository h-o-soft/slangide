// Draws on SCREEN 5 with the MSX2's VDP (compiles for msx2, msxlsx and msxrom; runs on MSX2 and later)
//   slangbuild examples/MSX2VDP.SL -E msx2
// Draws frames, lines and filled boxes, copies a pattern drawn on page 1 with transparency, and scrolls vertically. A key ends it

VAR I, Y, T;

MAIN()
{
    MSX_SCREEN(5);

    // Palette: 1 is black (the background; colour 0 is transparent and shows the colour behind it), 2 to 8 red to yellow, 9 to 15 blue to light blue
    VDP_PALETTE(1, 0, 0, 0);
    FOR I = 2 TO 8 { VDP_PALETTE(I, 7, I - 1, 0); }
    FOR I = 9 TO 15 { VDP_PALETTE(I, 0, I - 8, 7); }

    VDP_CLS(0, 1);

    // Scrolling vertically brings lines 212 to 255, below the 212 shown, onto the screen. On page 0 these lines hold
    // the BIOS's sprite tables, so VDP_CLS leaves them. This example uses no sprites, so it turns the sprites
    // off (R#8's SPD) and paints these lines in the background colour too (with msx2 and msxlsx the runtime puts R#8 back at the end)
    VDP_WAIT();
    SET_VDP_REG(8, MEM[$FFE7] OR 2);
    VDP_BFILL(0, 212, 255, 255, 1);

    // frames shrinking inward
    FOR I = 0 TO 13 {
        VDP_BOX(I * 8, I * 7, 255 - I * 8, 211 - I * 7, I + 2);
    }

    // lines from the center outward (a line going off the screen is drawn only on the screen)
    FOR I = 0 TO 16 {
        VDP_LINE(128, 106, I * 20 - 32, -20, 15);
        VDP_LINE(128, 106, I * 20 - 32, 231, 9);
    }

    // a pattern on page 1 (colour 0 is transparent and not copied)
    VDP_CLS(1, 0);
    FOR I = 0 TO 7 {
        VDP_BFILL(I * 4, 256 + I * 4, 63 - I * 4, 256 + 63 - I * 4, I AND 1 ? 0 : 2 + I);
    }

    // page 1's pattern copied to 4 places, leaving colour 0 out (TIMP)
    VDP_LOGOP(8);
    VDP_COPY(0, 256, 64, 64, 16, 16);
    VDP_COPY(0, 256, 64, 64, 176, 16);
    VDP_COPY(0, 256, 64, 64, 16, 132);
    VDP_COPY(0, 256, 64, 64, 176, 132);
    VDP_LOGOP(0);

    // scroll vertically (1 line a frame). A key ends it
    Y = 0;
    WHILE INKEY(0) == 0 DO {
        T = MEMW[$FC9E];
        WHILE MEMW[$FC9E] == T DO { }
        Y++;
        VDP_VSCROLL(Y);
    }
    // at the end the runtime puts the screen mode, palette and scroll back (msx2, msxlsx)
}
