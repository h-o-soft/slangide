# SLANG IDE

**A self-contained development environment that runs directly on 8-bit hardware: edit SLANG programs, compile and run them immediately, and build standalone executables.** Supports the ZX Spectrum Next and Sharp X1 (X1turbo). Command-line compilers are also available for the MSX (MSX2 or later; MSX-DOS 2 / Nextor) and for the MZ-2500 (slash).

日本語: [README.md](README.md)

Download: [latest release ZIPs (GitHub Releases)](https://github.com/h-o-soft/slangide/releases/latest)

![SLANG IDE editor (Next version): HELLO.SL open just after exporting a NEX file with EXTEND W](manual/images/editor.png)

## Overview

SLANG IDE is an on-machine editor and compiler. No PC or transfer cable is required.

1. Write a program in the editor.
2. Compile and run it immediately with a single shortcut.
3. When the program exits, you return to the editor to edit and rerun right away.
4. Once finished, export a standalone executable (`.NEX` on the Next, `.COM` on the X1) that runs without the IDE and can be distributed to others.

Programs are written in **SLANG**, a structured language originally created for S-OS and published in the Japanese computer magazine *Oh!X* in 1988.

## Supported Platforms

| Platform | OS / Environment | Output | Distribution | Manual |
|---|---|---|---|---|
| ZX Spectrum Next | NextZXOS | NEX | `SLANGIDE-<version>.zip` | [manual/README.en.md](manual/README.en.md) |
| X1 (X1turbo) | LSX-Dodgers 1.62c or later | COM | `SLANGIDE-X1-<version>.zip` | [manual-x1/README.md](manual-x1/README.md) |
| MSX (MSX2 or later; command-line compiler only) | MSX-DOS 2, Nextor | COM | `SLANGIDE-MSX-<version>.zip` | [manual-msx/README.md](manual-msx/README.md) |
| MZ-2500 (command-line compiler only) | slash v0.31 | OBJ (a slash program) | `SLANGIDE-MZ2500-<version>.zip` | [manual-mz2500/README.md](manual-mz2500/README.md) |

The editor, compiler, filer, and SLANG language are shared by the Next and X1 editions. The MSX edition has no editor: at the MSX-DOS 2 / Nextor command line, `SLANG HOGE` compiles `HOGE.SL` into `HOGE.COM`. Likewise the MZ-2500 edition (by issaUt): at the slash shell, `./slc HOGE.SL` makes `HOGE.OBJ` (the compiler and the language are the same). Platform-specific details are documented in each manual. Key differences:

- **Command keys**: `EXTEND` + letter on the Next (e.g., `EXTEND R` to run); `ESC` + letter on the X1 (e.g., `ESC R` to run).
- **Requirements**:
  - Next: ZX Spectrum Next (core 3.1.10 or later, NextZXOS 2.08 or later) and a writable SD card.
  - X1: X1turbo, LSX-Dodgers 1.62c or later (the package ships 1.64), and either 512 KB EMM or a hard disk (also with a smaller EMM, such as 320 KB). The command-line compiler `SLANG.COM`, which has no editor, needs an EMM of 312 KB or more (the standard 320 KB EMM is enough) and runs from floppy disks alone.
  - MSX: MSX2 or later, MSX-DOS 2 or Nextor, and a memory mapper of 512 KB or more.
  - MZ-2500: an MZ-2500, slash v0.31 (recommended) and a writable floppy disk. EMM is needed only for `-ve`.
- **Libraries**: The Next edition provides built-in functions for Next hardware (sprites, tilemap, Layer 2, AY sound, PCM sound, DMA, etc.); the X1 edition includes functions and `.LIB` libraries for X1 text, PCG, graphics, and sound; the MSX edition provides the same functions as the PC SLANG compiler's `msx2` environment (MSX2 VDP, PSG, sprite driver, etc.); the MZ-2500 edition has text output and key input built in, and sample libraries (`.LIB`) for files, graphics and PCG.
- **Manuals**: The Next manual is available in Japanese and English; the X1, MSX and MZ-2500 manuals are currently in Japanese only.

## X1 Edition and LSX-Dodgers

- The X1 edition **supports LSX-Dodgers 1.62c or later**. It relies on fixed internal addresses and behaviour of LSX-Dodgers, which have been confirmed to be the same in 1.62c, 1.63, and 1.64.
- On startup, the IDE checks the LSX-Dodgers version and where its internal work area is. If it is not 1.62 or later for the X1, or the work area is elsewhere, it prints `SLANGIDE: needs LSX-Dodgers 1.62c or later for the X1.` and returns cleanly to LSX-Dodgers without changing anything.
  - LSX-Dodgers reports its version only as `1.62`, `1.63` and so on, so the IDE cannot distinguish `1.62c` from other `1.62` builds. If using 1.62, make sure it is 1.62c.
- The X1 distribution ZIP contains four formats:
  - **VHD** (`SLANGIDE.VHD`): a bootable LSX-Dodgers 1.64 hard disk image containing the IDE, the command-line compiler, all samples, and all libraries.
  - **D88** (`SLANGIDE.D88`): a bootable LSX-Dodgers 1.64 floppy image (2D) containing the IDE, libraries, and a subset of samples.
  - **D88** (`SLANG.D88`): a bootable LSX-Dodgers 1.64 floppy image (2D) containing the command-line compiler, libraries, and nearly all samples (no IDE; for an X1 with a 320 KB EMM and floppy disks).
  - **Standalone files** (`SLANGIDE` folder): files to copy onto your own LSX-Dodgers disk, 1.63 or later (on 1.62c, expanding a directory can trigger an LSX-Dodgers bug; use the VHD or D88 image instead).
- The LSX-Dodgers bundled in the VHD and D88 images is version 1.64 from [tablacus/LSX-Dodgers](https://github.com/tablacus/LSX-Dodgers) (MIT License).

## Licence

- SLANG IDE itself is released under the MIT Licence (`LICENSE` in the repository, `LICENSE.txt` in distribution ZIPs).
- Third-party components and licences are listed in each package's `THIRD_PARTY_NOTICES.md` (under `dist/` in the repository).
- When redistributing a `.NEX` or `.COM` file built with the IDE or the command-line compiler, include `LICENSE-SLANG.txt` and `LICENSE-APACHE-2.0.txt` from the distribution package. For an X1 `.COM` file that includes `GRAPH.LIB` or `GRAPHF.LIB`, also include `LICENSE-GRAPH_LIB.txt`. With an `.OBJ` file built by the MZ-2500 edition, also include `LICENSE-slash.txt` (see each platform's manual for details).

## Contact and Downloads

- Please report bugs and ask questions on GitHub Issues.
- The latest distribution ZIPs are available on [GitHub Releases](https://github.com/h-o-soft/slangide/releases/latest) (separate packages for Next, X1, MSX and MZ-2500).
- Changelog: [dist/CHANGES.md](dist/CHANGES.md)
- Repository: https://github.com/h-o-soft/slangide
- Building and testing (for developers): [docs/development.md](docs/development.md)
