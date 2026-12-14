# SLANG IDE for ZX Spectrum Next

**A self-contained development environment for the ZX Spectrum Next: edit SLANG programs, compile and run them immediately, and export standalone `.NEX` executables right on the machine.**

日本語: [README.md](README.md)

![SLANG IDE editor with HELLO.SL open just after exporting a NEX file with EXTEND W](images/editor.png)

## Overview

SLANG IDE is an editor and compiler that runs directly on the ZX Spectrum Next. No PC or transfer cable is needed.

1. Write a program in the editor.
2. Press **EXTEND R** to compile and run it immediately.
3. When the program exits, you return to the editor to edit and rerun right away.
4. Once finished, press **EXTEND W** to export a standalone `.NEX` file that launches from the NextZXOS Browser and can be shared with others.

Programs are written in a structured language called **SLANG**.

## About SLANG

First, take a look at a short example program:

```
VAR I;
MAIN()
BEGIN
  PRINT("HELLO, WORLD!", /);
  FOR I = 1 TO 9
  BEGIN
    PRINT(I, " X ", I, " = ", I * I, /);
  END;
END;
```

| Line | Meaning |
|---|---|
| `VAR I;` | Declares a variable `I` |
| `MAIN()` | Program entry point (main function) |
| `BEGIN` ... `END;` | Groups a block of statements |
| `PRINT("HELLO, WORLD!", /);` | Prints text to the screen (`/` outputs a newline) |
| `FOR I = 1 TO 9` | Repeats the following `BEGIN` ... `END;` block for `I` from 1 to 9 |
| `PRINT(I, " X ", I, " = ", I * I, /);` | Prints lines such as `1 X 1 = 1` |

If you are coming from BASIC, here are the three main differences:

- **No line numbers.** Statement blocks are enclosed in `BEGIN` and `END`. Instead of `GOTO`, you define and call named functions.
- **Compiled ahead of time.** Your source code is compiled into native Z80/Z80N machine code before running, making it much faster than BASIC.
- **Direct access to Next hardware.** Call built-in functions for sprites, tilemaps, Layer 2, AY sound, PCM sound, DMA, memory paging, and more — or drop into inline Z80N assembly with `#ASM`.

SLANG is a language originally created for S-OS and published in the Japanese computer magazine *Oh!X* in 1988. SLANG IDE lets you write and run it natively on the Next.

## Key Features

- **Self-contained on the Next.** Editing, compiling, running, and exporting `.NEX` files all happen on the Next — no PC toolchain or file transfers required.
- **Instant edit-run cycle.** Press `EXTEND R` to compile and run immediately. If a compile error occurs, `EXTEND E` jumps directly to the offending line.
- **Native machine-code speed.** Fast enough to update the display every frame for action games and real-time demos.
- **Full Next hardware support.** Sprites, tilemaps, Layer 2, AY sound, Arkos Tracker music, PCM sound, file I/O, and memory pages. The `CATCH` sample (pictured below) combines sprites, tiles, sound effects, and a high-score file.
- **Shareable standalone `.NEX` executables.** A `.NEX` file exported with `EXTEND W` launches directly from the NextZXOS Browser without the IDE, and can bundle graphics and music assets inside.
- **Safe experimentation.** Your source code is automatically saved before every run. Even if a program hangs and you power-cycle the Next, you can recover your unsaved code the next time you start the IDE.

![The CATCH sample: catch falling balls with Positive Possum](images/catch.png)

## First Steps

Unzip the release package on your PC, then follow these five steps on the Next:

1. Copy the contents of the `SLANGIDE` folder from the zip into `C:/SLANGIDE/` on your SD card (create the folder if it does not exist).
2. In the NextZXOS Browser, select `C:/SLANGIDE/SLANGIDE.NEX` and press ENTER. The editor opens preloaded with a short example program that you can run immediately with `EXTEND R`.
3. Press **EXTEND** (`CAPS SHIFT` + `SYMBOL SHIFT`), then **L**. The filer opens: select `HELLO.SL` and press ENTER.
4. Press **EXTEND R**. A list of squares (`1 X 1` to `9 X 9`) appears, followed by `PRESS A KEY`. Press any key to return to the editor.
5. In `PRINT("HELLO, WORLD!", /);`, change `HELLO, WORLD!` to any text you like and press `EXTEND R` again. Once it works, press **EXTEND W** to export `HELLO.NEX`. Exit the IDE with `EXTEND Q` (when prompted `Go on anyway (Y/N)?`, press `Y` to exit without saving) and launch `HELLO.NEX` from the NextZXOS Browser.

Further steps (saving, viewing the program's output screen again, etc.) continue in "はじめてのプログラム" (your first program) in [user-guide.md](user-guide.md).

## Sample Programs

22 sample programs are included. Try opening them in this order, running each with `EXTEND R`, and reading the source code:

1. **Basics**: `HELLO` → `STARS` (bouncing stars with key controls) → `FMANDEL` (floating-point maths) → `INPUT` (number input)
2. **Next graphics**: `PICTURE` (Layer 2 image) → `L2DRAW` (lines, boxes and dots on Layer 2) → `SPRITES` (sprites) → `SPR16` (16-colour sprites) → `TILES` (tilemap)
3. **Sound and files**: `SOUND` (AY sound) → `MUSIC` (Arkos Tracker playback) → `NEXTDAW` (playing a NextDAW Pro song; needs NextDAW Pro) → `PCM` (sampled sounds) → `REACT` (saving best records to a file) → `PAGELOAD` (loading an image from its file while running)
4. **Putting it together**: `CATCH` (mini-game). Beyond that: `BANKS` (memory pages), `DMA` (how fast DMA copies), `RAINBOW` (inline `#ASM`), `MODULE` (splitting large programs), `FURUI`, `TONE`

Details and controls for each sample are in [samples.md](samples.md).

## Common Shortcuts

| Key | Action |
|---|---|
| `EXTEND R` | Compile and run |
| `EXTEND E` | Jump to the first compile error |
| `EXTEND W` | Export a `.NEX` file |
| `EXTEND L` | Open the filer (load, copy, rename, delete) |
| `EXTEND S` | Save |
| `EXTEND Q` | Quit the IDE |
| `BREAK` (`CAPS SHIFT + SPACE`) | Stop the running program (hold briefly) |

All shortcuts and commands are listed in [user-guide.md](user-guide.md).

## Documentation Overview

| Topic | Guide |
|---|---|
| Full IDE guide (keys, filer, saving, `.NEX` export, bundled data, memory, troubleshooting) | [user-guide.md](user-guide.md) |
| Sample program walkthroughs | [samples.md](samples.md) |
| SLANG language reference and compiler errors | [language.md](language.md) |
| Library functions (screen, input, sprites, sound, files, etc.) | [library.md](library.md) |
| Floating-point numbers (`FLOAT`) | [float.md](float.md) |
| Inline assembly (`#ASM`) | [asm.md](asm.md) |

The remaining manual pages and developer documentation (`docs/`) are currently in Japanese.

## Troubleshooting

- **IDE fails to start** (`SLANG IDE: startup failed`): reset the Next and launch it again.
- **Program will not stop**: hold `BREAK` (`CAPS SHIFT + SPACE`) briefly to return to the editor.
- **Machine hangs**: it is safe to power-cycle the Next. On the next launch, the IDE will ask whether to restore the source code saved before the run.
- For other issues, see "つまずきやすいポイント" (common pitfalls) and "メッセージ一覧" (messages) in [user-guide.md](user-guide.md).

## Requirements and Limits

- A ZX Spectrum Next (core 3.1.10 or later, NextZXOS 2.08 or later; 1MB or 2MB RAM) and a writable SD card.
- Source files can be up to 64KB. Programs larger than 32KB can be split across pages with `#MODULE`.
- The IDE reserves memory pages 30–55 at startup for user programs. If other software is occupying them, startup fails — reset the Next in that case.
- There are minor differences from the PC SLANG compiler (`slangc`); see the end of [language.md](language.md).
- Version information and release notes are in `CHANGES.md` inside the distribution zip.

## Licence

- SLANG IDE itself is released under the MIT Licence (`LICENSE.txt` in the zip, `LICENSE` in the repository).
- Third-party components and licences are listed in `THIRD_PARTY_NOTICES.md` (under `dist/` in the repository, alongside `LICENSE-SLANG.txt` and `LICENSE-APACHE-2.0.txt`).
- **When redistributing a `.NEX` file exported with `EXTEND W`, include `LICENSE-SLANG.txt` and `LICENSE-APACHE-2.0.txt` from the zip.** See `THIRD_PARTY_NOTICES.md` and "NEX に書き出す（EXTEND W）" in [user-guide.md](user-guide.md) for details.

## Contact and Downloads

- Please report bugs and ask questions on GitHub Issues.
- The latest distribution zip is available on GitHub Releases.
- Repository: https://github.com/h-o-soft/slangide
- Building and testing (for developers): https://github.com/h-o-soft/slangide/blob/main/docs/development.md (in Japanese)
