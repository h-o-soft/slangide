# SLANG IDE

**A self-contained development environment that runs directly on 8-bit hardware: edit SLANG programs, compile and run them immediately, and build standalone executables.** Supports the ZX Spectrum Next and Sharp X1 (X1turbo).

日本語: [README.md](README.md)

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
| X1 (X1turbo) | LSX-Dodgers 1.63 / 1.62c | COM | `SLANGIDE-X1-<version>.zip` | [manual-x1/README.md](manual-x1/README.md) |

The editor, compiler, filer, and SLANG language are shared across both platforms. Platform-specific details are documented in each manual. Key differences:

- **Command keys**: `EXTEND` + letter on the Next (e.g., `EXTEND R` to run); `ESC` + letter on the X1 (e.g., `ESC R` to run).
- **Requirements**:
  - Next: ZX Spectrum Next (core 3.1.10 or later, NextZXOS 2.08 or later) and a writable SD card.
  - X1: X1turbo, LSX-Dodgers 1.63 or 1.62c, and either 512 KB EMM or a hard disk.
- **Libraries**: The Next edition provides built-in functions for Next hardware (sprites, tilemap, Layer 2, AY sound, etc.); the X1 edition includes functions and `.LIB` libraries for X1 text, PCG, graphics, and sound.
- **Manuals**: The Next manual is available in Japanese and English; the X1 manual is currently in Japanese only.

## X1 Edition and LSX-Dodgers

- The X1 edition **supports LSX-Dodgers 1.63 and 1.62c only**, as it relies on fixed internal addresses and behaviour shared by those two versions.
- On startup, the IDE checks the LSX-Dodgers version. If it is not 1.62 or 1.63 for the X1, it prints `SLANGIDE: needs LSX-Dodgers 1.62c or 1.63 for the X1.` and returns cleanly to LSX-Dodgers without changing anything.
  - LSX-Dodgers only reports its version up to `1.62` or `1.63`, so the IDE cannot distinguish `1.62c` from other `1.62` builds. If using 1.62, make sure it is 1.62c.
- The X1 distribution ZIP contains three formats:
  - **VHD** (`SLANGIDE.VHD`): a bootable LSX-Dodgers 1.63 hard disk image containing the IDE, all samples, and all libraries.
  - **D88** (`SLANGIDE.D88`): a bootable LSX-Dodgers 1.63 floppy image (2D) containing the IDE, libraries, and a subset of samples.
  - **Standalone files** (`SLANGIDE` folder): files to copy onto your own LSX-Dodgers 1.63 disk (on 1.62c, expanding a directory can trigger an LSX-Dodgers bug; use the VHD or D88 image instead).
- The LSX-Dodgers bundled in the VHD and D88 images is version 1.63 from [tablacus/LSX-Dodgers](https://github.com/tablacus/LSX-Dodgers) (MIT License).

## Licence

- SLANG IDE itself is released under the MIT Licence (`LICENSE` in the repository, `LICENSE.txt` in distribution ZIPs).
- Third-party components and licences are listed in each package's `THIRD_PARTY_NOTICES.md` (under `dist/` in the repository).
- When redistributing a `.NEX` or `.COM` file built with the IDE, include `LICENSE-SLANG.txt` and `LICENSE-APACHE-2.0.txt` from the distribution package. For an X1 `.COM` file that includes `GRAPH.LIB` or `GRAPHF.LIB`, also include `LICENSE-GRAPH_LIB.txt` (see each platform's manual for details).

## Contact and Downloads

- Please report bugs and ask questions on GitHub Issues.
- The latest distribution ZIPs are available on GitHub Releases (separate packages for Next and X1).
- Changelog: [dist/CHANGES.md](dist/CHANGES.md)
- Repository: https://github.com/h-o-soft/slangide
- Building and testing (for developers): [docs/development.md](docs/development.md)
