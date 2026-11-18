# SLANG IDE for ZX Spectrum Next

**A development environment that lets you write a program, run it straight away and turn it into a NEX, all on the ZX Spectrum Next itself.**

日本語: [README.md](manual/README.md)

![The SLANG IDE editor, with HELLO.SL open just after EXTEND W wrote its NEX](manual/images/editor.png)

## What it is

SLANG IDE is an editor and a compiler that run on the Next. You need no PC and no cable.

1. Write a program in the editor.
2. Press **EXTEND R**: the program is compiled and runs straight away.
3. When the program ends, you are back in the editor. Fix it and run it again.
4. When it is done, press **EXTEND W** to make a NEX. It starts from the Browser, and you can give it to other people, too.

Programs are written in a language called SLANG.

## What SLANG is

First, have a look at a short program.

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
| `VAR I;` | Declares that the program uses a variable `I` |
| `MAIN()` | The program starts here |
| `BEGIN` ... `END;` | Group a block of statements |
| `PRINT("HELLO, WORLD!", /);` | Prints text on the screen. `/` is a new line |
| `FOR I = 1 TO 9` | Repeats the next `BEGIN` ... `END;` with `I` going from 1 to 9 |
| `PRINT(I, " X ", I, " = ", I * I, /);` | Prints lines such as `1 X 1 = 1` |

If you have used BASIC, these are the three differences.

- **There are no line numbers.** Blocks of statements go between `BEGIN` and `END`. Instead of `GOTO`, you write functions with names and call them.
- **The program is compiled before it runs.** Everything you wrote is translated into machine code in one go and then run, so it is faster than BASIC.
- **The Next's features are functions you can call.** Sprites, the tilemap, Layer 2, AY sound, memory pages and more. If something is missing, you can write Z80N assembler in place with `#ASM`.

SLANG is the S-OS language published in Oh!X in 1988. SLANG IDE lets you write and run it on the Next.

## Why it is handy

- **Everything happens on one Next.** Writing, compiling, running and making a NEX are all done on the Next. No work on a PC and no file transfers.
- **You can try things as soon as you write them.** Press EXTEND R and it runs straight away, with no waiting around. If there is a compile error, EXTEND E takes you to that line.
- **Programs run as machine code.** They are faster than BASIC, so you can write programs that move the screen every frame, like games.
- **You can use the Next's features.** Sprites, the tilemap, Layer 2, AY sound, Arkos Tracker songs, files and memory pages. The CATCH sample (picture below) is a game that uses sprites, tiles, sound effects and a high-score file.
- **You can give your NEX to other people.** A NEX written with EXTEND W starts from the Browser without the IDE. Pictures and music can go inside the NEX as well.
- **You can experiment without worry.** The text is saved automatically before each run. If a program hangs and you switch the Next off, you can get the text back the next time you start the IDE.

![The CATCH sample: a game where a possum catches falling balls](manual/images/catch.png)

## First steps

Open the downloaded zip on your PC, then do these five things on the Next.

1. Copy the contents of the `SLANGIDE` folder in the zip to `C:/SLANGIDE/` on the SD card (make the folder if it is not there).
2. In the NextZXOS Browser, select `C:/SLANGIDE/SLANGIDE.NEX` and press ENTER. The editor appears.
3. Press **EXTEND** (CAPS SHIFT and SYMBOL SHIFT together), then **L**. A list of files appears: select `HELLO.SL` and press ENTER.
4. Press **EXTEND R**. A table appears, then `PRESS A KEY`. Press any key to go back to the editor.
5. In the `PRINT("HELLO, WORLD!", /);` line, change `HELLO, WORLD!` to any text you like and press EXTEND R again. When that works, press **EXTEND W** to make `HELLO.NEX`. Leave the IDE with EXTEND Q (when asked `Go on anyway (Y/N)?`, press Y to leave without saving) and start `HELLO.NEX` from the Browser.

The next steps (saving, looking at the program's screen again, and so on) continue in "はじめてのプログラム" (your first program) in [user-guide.md](manual/user-guide.md).

## What to do next

There are 15 sample programs. Open them in this order, run each one with EXTEND R and read through it.

1. **The basics**: HELLO → STARS (moving things with keys) → FMANDEL (decimal maths)
2. **The Next's screens**: PICTURE (a picture) → SPRITES (sprites) → TILES (the tilemap)
3. **Sound and files**: SOUND (AY sound) → MUSIC (an Arkos Tracker song) → REACT (keeping a record in a file)
4. **Putting it together**: CATCH (a game). After that: BANKS (memory pages), RAINBOW (`#ASM`), MODULE (big programs), FURUI, TONE

What each sample does and how to use it is in [samples.md](manual/samples.md).

## Keys you will use most

| Key | What it does |
|---|---|
| EXTEND R | Compile and run |
| EXTEND E | Go to the line of the compile error |
| EXTEND W | Write a NEX |
| EXTEND L | The list of files (open, copy, rename, delete) |
| EXTEND S | Save |
| EXTEND Q | Leave the IDE |
| BREAK (CAPS SHIFT + SPACE) | Stop the running program (hold it a little) |

All the keys and commands are in [user-guide.md](manual/user-guide.md).

## Map of the manual

| What you want to know | Read |
|---|---|
| Everything about using the IDE (keys, files, saving, NEX, data files, memory, trouble) | [user-guide.md](manual/user-guide.md) |
| What is inside the sample programs | [samples.md](manual/samples.md) |
| All of the SLANG language, and the list of errors | [language.md](manual/language.md) |
| Functions for the screen, keys, sprites, sound and more | [library.md](manual/library.md) |
| Using decimals (FLOAT) | [float.md](manual/float.md) |
| Writing assembler (`#ASM`) | [asm.md](manual/asm.md) |

The other manual pages, and the documents for development (`docs/`), are in Japanese for now.

## When something goes wrong

- **It does not start** (`SLANG IDE: startup failed`): reset the Next and start it again.
- **The program does not stop**: hold BREAK (CAPS SHIFT + SPACE) a little and you are back in the editor.
- **It hung**: you may switch the Next off. The next time you start the IDE, it asks whether to bring back the text from before the run.
- For anything else, see "つまずきやすい所" (common pitfalls) and "メッセージ" (messages) in [user-guide.md](manual/user-guide.md).

## What you need, and limits

- A ZX Spectrum Next (core 3.1.10 or later, NextZXOS 2.08 or later, 1MB or 2MB) and an SD card you can write to.
- The text can be up to 64K. A program larger than 32K is split with `#MODULE`.
- The IDE uses memory pages 30-55. If other software is using them, it does not start: reset the Next in that case.
- There are a few differences from the SLANG compiler for the PC (the end of [language.md](manual/language.md)).
- The version and what changed are in `CHANGES.md` in the zip.

## Licence

- SLANG IDE is under the MIT licence (`LICENSE.txt` in the zip, `LICENSE` in the repository).
- Other people's work included in it is listed in `THIRD_PARTY_NOTICES.md` (in `dist/` in the repository, with `LICENSE-SLANG.txt` and `LICENSE-APACHE-2.0.txt`).
- **When you give a NEX made with EXTEND W to other people, include `LICENSE-SLANG.txt` and `LICENSE-APACHE-2.0.txt` from the zip with it.** See `THIRD_PARTY_NOTICES.md` and "NEX にする" (making a NEX) in [user-guide.md](manual/user-guide.md).

## Contact and downloads

- Please report bugs and ask questions in the GitHub Issues.
- The latest zip is in the GitHub Releases.
- Repository: https://github.com/h-o-soft/zxslang
- How to build and test it (for people changing the IDE): https://github.com/h-o-soft/zxslang/blob/main/docs/development.md (in Japanese)
