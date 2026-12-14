"""Run COM files on openMSX: a C-BIOS MSX2+ (or turbo R) booting Nextor from a
720KB floppy made for each run, with no window and no real-machine ROM.

The machines and DOS files come from tools/msx/setup.py (outside the
repository); openMSX is `openmsx` on PATH or $OPENMSX. Without either, the
tests that use this skip. docs/msx-emulator.md has the whole picture.

A Session is a script of steps, run in one openMSX start:

    s = Session({"HELLO.COM": data})
    s.command("HELLO")                  # type it, wait for the DOS prompt again
    s.screen("after")                   # the text screen, as a string
    s.peek16("tpa", 0x0006)
    result = s.run()
    result.screens["after"], result.values["tpa"], result.files["OUT.TXT"]

Times are MSX seconds; openMSX runs unthrottled, so a run of 30 MSX seconds
takes about a second.
"""
import base64
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import libpack  # noqa: E402

MSX2P = "C-BIOS_MSX2+_FDD_JP"       # V9958, MSX-MUSIC, Kanji, 512KB mapper, Nextor + FDD
TURBOR = "C-BIOS_MSXturboR_FDD"     # the same with an R800
BOOT_LIMIT = 60                     # MSX seconds to the first prompt
COMMAND_LIMIT = 60                  # ... and back to it after a command


def cache_dir():
    """Where tools/msx/setup.py put the files, resolved the same way it does
    (a relative or ~ path: the session links to it from another folder)."""
    return Path(os.environ.get("SLANGIDE_MSX_HOME") or Path.home() / ".cache/slangide/msx").expanduser().resolve()


def openmsx():
    return os.environ.get("OPENMSX") or shutil.which("openmsx")


def require():
    """Skip the calling test unless openMSX and the setup's files are there."""
    if not openmsx():
        raise unittest.SkipTest("openMSX not found (install it, or set OPENMSX)")
    if not (cache_dir() / "READY").is_file():
        raise unittest.SkipTest(f"MSX test files not in {cache_dir()} (run tools/msx/setup.py)")


def slangc():
    """slangc from $SLANG_HOME (or $SLANGC), or None."""
    path = os.environ.get("SLANGC")
    if path:
        return Path(path).expanduser().resolve()     # run from another folder below
    home = libpack.slang_home()
    found = sorted((home / "src/SLANGCompiler.CLI/bin/Release").glob("net*/slangc"),
                   key=lambda p: tuple(int(n) for n in p.parent.name[3:].split(".")))
    return found[-1] if found else None


def compile_com(source, env, work, includes=()):
    """A SLANG source (text) -> the COM bytes slangc and AILZ80ASM make for env.
    includes: paths copied next to it (#INCLUDE files)."""
    tool = slangc()
    if not tool or not tool.is_file():
        raise unittest.SkipTest("slangc not found in $SLANG_HOME")
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    (work / "T.SL").write_bytes(source.encode("latin-1"))
    for path in includes:
        shutil.copyfile(path, work / Path(path).name)
    environment = dict(os.environ, SLANG_HOME=str(libpack.slang_home()),
                       DOTNET_ROOT=os.environ.get("DOTNET_ROOT", str(Path.home() / ".dotnet")))
    result = subprocess.run([str(tool), "-E", env, "-o", "T.ASM", "T.SL"], cwd=work,
                            env=environment, capture_output=True, text=True)
    if result.returncode:
        raise AssertionError("slangc: " + result.stdout + result.stderr)
    assembler = str(Path(build.find_assembler(None)).resolve())
    result = subprocess.run([assembler, "-i", "T.ASM", "-bin", "T.BIN", "-f"],
                            cwd=work, capture_output=True, text=True)
    if result.returncode or not (work / "T.BIN").is_file():
        raise AssertionError("AILZ80ASM: " + result.stdout + result.stderr)
    return (work / "T.BIN").read_bytes()


def imports(content):
    """Tcl that puts the files of the folder content on the disk, its folders
    as folders (diskmanipulator import of a folder puts what is in it in the
    disk's current folder: each one is made and gone into first)."""
    lines = []
    for folder in [content] + sorted(p for p in content.rglob("*") if p.is_dir()):
        parts = folder.relative_to(content).parts
        files = sorted(p for p in folder.iterdir() if p.is_file())
        lines.append("diskmanipulator chdir virtual_drive /")
        for i, part in enumerate(parts):
            if i == len(parts) - 1:
                lines.append(f"diskmanipulator mkdir virtual_drive {tcl_string(part)}")
            lines.append(f"diskmanipulator chdir virtual_drive {tcl_string(part)}")
        if files:
            lines.append("diskmanipulator import virtual_drive " + " ".join(tcl_string(str(f)) for f in files))
    lines.append("diskmanipulator chdir virtual_drive /")
    return "\n    ".join(lines)


def tcl_string(text):
    """text as one Tcl word that gives back exactly text (any characters)."""
    data = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return f"[encoding convertfrom utf-8 [binary decode base64 {data}]]"


class Result:
    def __init__(self, screens, values, files, log):
        self.screens = screens      # name -> text screen ("" in a graphic mode)
        self.values = values        # name -> int, list of ints (read_bytes), bytes (read_block)
        self.files = files          # name -> bytes, the disk after the run (root folder and below)
        self.log = log              # openMSX's own output, for failures


class Session:
    """One openMSX start. files: name -> bytes for the disk ("DIR/NAME" in a
    folder); folders: names of empty folders to make in the root. NEXTOR.SYS and
    COMMAND2.COM are added."""

    def __init__(self, files=None, machine=MSX2P, folders=()):
        self.files = dict(files or {})
        self.machine = machine
        self.folders = list(folders)
        self.steps = []

    # --- steps ---
    def command(self, text, limit=COMMAND_LIMIT):
        """Type text and Enter at the prompt; wait until the prompt is back.
        The keys go into the BIOS's key buffer (type_via_keybuf): pressed on
        the matrix (type) right after a program, the first one came twice
        now and then (more often after SLANG, which uses all of the TPA)."""
        self.steps.append(f"command {tcl_string(text)} {limit}")

    def start(self, text):
        """Type text and Enter at the prompt and go on at once (the program
        runs while the next steps look at it); finish() waits for its end."""
        self.steps.append(f"pause 0.3; set ::before [screen]; type_via_keybuf {tcl_string(text + chr(13))}")

    def finish(self, limit=COMMAND_LIMIT):
        """Wait until the prompt is back after start()."""
        self.steps.append(f"wait_prompt {limit} $::before")

    def wait(self, seconds):
        self.steps.append(f"pause {seconds}")

    def wait_until(self, condition, limit=COMMAND_LIMIT):
        """Wait until a Tcl expression is true, e.g.
        "([debug read {VDP regs} 0] & 0x0E) == 2" (looked at every 0.1 s)."""
        self.steps.append(f"wait_until {tcl_string(condition)} {limit}")

    def mark(self, name, condition, limit=COMMAND_LIMIT):
        """Wait frame by frame (openMSX's "after frame") until a Tcl expression
        is true, then keep the frame's number as the mark name. Two COMs that
        do the same thing at a different time (their sizes and starts differ)
        are looked at the same number of frames (the VDP's interrupt: one
        each) after the same event (wait_ticks). Frames, not JIFFY (FC9EH):
        a program may write JIFFY (MSXGRP.LIB's WAIT_VSYNC puts it to 0)."""
        self.steps.append(f"mark {name} {tcl_string(condition)} {limit}")

    def wait_ticks(self, name, ticks, limit=COMMAND_LIMIT):
        """Wait until ticks frames have passed since the mark name."""
        self.steps.append(f"wait_ticks {name} {ticks} {limit}")

    def frame_of(self, name):
        """The frame's number kept by the mark name, as a value."""
        self.steps.append(f"R {name} N $::mark_{name}")

    def key(self, row, bits, down):
        """Hold (down) or let go of keys on the matrix: row, bit mask (as the
        MSX reads them; row 8: SPACE 01H, LEFT 10H, UP 20H, DOWN 40H, RIGHT
        80H)."""
        self.steps.append(f"keymatrix{'down' if down else 'up'} {row} {bits}")

    def type(self, text):
        """Keys into the BIOS's key buffer now (a program reading them)."""
        self.steps.append(f"type_via_keybuf {tcl_string(text)}")

    def screen(self, name):
        self.steps.append(f"R {name} S [screen]")

    def peek16(self, name, address):
        """A word as the CPU sees memory at that moment. At the DOS prompt the
        CPU is mostly in the BIOS (ROM in page 0), so read page 0 from a COM."""
        self.steps.append(f"R {name} N [expr {{[peek {address}] + 256 * [peek {address + 1}]}}]")

    def read_bytes(self, name, debuggable, start, count):
        """count bytes of an openMSX debuggable ("memory", "VRAM", "PSG regs",
        "VDP regs") from start."""
        self.steps.append(f"R {name} B [bytes {tcl_string(debuggable)} {start} {count}]")

    def read_block(self, name, debuggable, start, count):
        """As read_bytes, in one read (debug read_block): for big ones (VRAM).
        The value is bytes."""
        self.steps.append(f"R {name} H [binary encode hex [debug read_block {tcl_string(debuggable)} {start} {count}]]")

    def shot(self, path):
        """A PNG of the MSX screen. Taken with the speed limit on (unthrottled,
        the frames are not drawn and the picture is black)."""
        self.steps.append(f"shot {tcl_string(str(path))}")

    # --- running ---
    def run(self, timeout=180):
        require()
        with tempfile.TemporaryDirectory(prefix="slangide-msx-") as temp:
            temp = Path(temp)
            home = temp / "home"
            (home / "share").mkdir(parents=True)
            for part in ("machines", "systemroms"):
                (home / "share" / part).symlink_to(cache_dir() / "home/share" / part)
            content = temp / "content"
            content.mkdir()
            for name in ("NEXTOR.SYS", "COMMAND2.COM"):
                shutil.copyfile(cache_dir() / "dos" / name, content / name)
            for name, data in self.files.items():         # ("DIR/NAME": in a folder)
                (content / name).parent.mkdir(parents=True, exist_ok=True)
                (content / name).write_bytes(data)
            out = temp / "out"
            out.mkdir()
            log = temp / "result.txt"
            script = temp / "run.tcl"
            script.write_text(SCRIPT.format(
                log=tcl_string(str(log)), disk=tcl_string(str(temp / "disk.dsk")),
                content=tcl_string(str(content)), out=tcl_string(str(out)), imports=imports(content),
                folders=" ".join(tcl_string(name) for name in self.folders),
                boot_limit=BOOT_LIMIT, steps="\n    ".join(self.steps)), encoding="utf-8")
            environment = dict(os.environ, OPENMSX_HOME=str(home), SDL_VIDEODRIVER="dummy",
                               SDL_AUDIODRIVER="dummy")
            process = subprocess.run([openmsx(), "-machine", self.machine, "-script", str(script)],
                                     env=environment, capture_output=True, text=True, timeout=timeout)
            output = process.stdout + process.stderr
            screens, values, error, done = {}, {}, None, False
            if log.is_file():
                for line in log.read_text(encoding="utf-8").splitlines():
                    name, kind, data = line.split(" ", 2)
                    text = base64.b64decode(data).decode("utf-8")
                    if kind == "S":
                        screens[name] = text
                    elif kind == "N":
                        values[name] = int(text)
                    elif kind == "B":
                        values[name] = [int(v) for v in text.split()]
                    elif kind == "H":
                        values[name] = bytes.fromhex(text)
                    elif kind == "E":
                        error = text
                    elif kind == "D":
                        done = True
            if error or not done:
                last = screens.get("_last", "")
                raise AssertionError(f"openMSX run failed: {error or 'did not finish'}\n"
                                     f"screen:\n{last}\nopenMSX:\n{output[-2000:]}")
            files = {}
            for path in sorted(out.rglob("*")):
                if path.is_file():
                    files[path.relative_to(out).as_posix().upper()] = path.read_bytes()
            return Result(screens, values, files, output)


# The run: a coroutine that yields to openMSX's MSX-time scheduler between
# steps. R writes "name kind base64" lines; E is an error, D the end. After
# the first prompt it waits a second: keys typed at once are lost on the
# turbo R. openMSX's settings are global variables: ::throttle, not throttle.
SCRIPT = r"""
set ::log [open {log} w]
fconfigure $::log -translation lf -encoding utf-8
proc R {{name kind value}} {{
    puts $::log "$name $kind [binary encode base64 [encoding convertto utf-8 $value]]"
    flush $::log
}}
proc pause {{seconds}} {{ after time $seconds [info coroutine]; yield }}
proc screen {{}} {{ if {{[catch {{get_screen}} text]}} {{ return "" }}; return $text }}
proc last_line {{}} {{
    foreach line [lreverse [split [screen] "\n"]] {{
        set line [string trim $line]
        if {{$line ne ""}} {{ return $line }}
    }}
    return ""
}}
proc at_prompt {{}} {{ return [regexp {{^[A-Z]:.*>$}} [last_line]] }}
proc wait_prompt {{limit before}} {{
    set waited 0
    while {{!([at_prompt] && [screen] ne $before)}} {{
        if {{$waited >= $limit}} {{ error "no DOS prompt after $limit s" }}
        pause 0.25
        set waited [expr {{$waited + 0.25}}]
    }}
}}
proc wait_until {{condition limit}} {{
    set waited 0
    while {{![uplevel #0 [list expr $condition]]}} {{
        if {{$waited >= $limit}} {{ error "not true after $limit s: $condition" }}
        pause 0.1
        set waited [expr {{$waited + 0.1}}]
    }}
}}
proc next_frame {{}} {{ after frame [info coroutine]; yield }}
set ::frame 0
proc count_frames {{}} {{ incr ::frame; after frame count_frames }}
proc mark {{name condition limit}} {{
    set frames 0
    while {{![uplevel #0 [list expr $condition]]}} {{
        if {{$frames >= $limit * 60}} {{ error "not true after $limit s: $condition" }}
        next_frame
        incr frames
    }}
    set ::mark_$name $::frame
}}
proc wait_ticks {{name ticks limit}} {{
    set frames 0
    while {{$::frame - [set ::mark_$name] < $ticks}} {{
        if {{$frames >= $limit * 60}} {{ error "not $ticks frames past $name after $limit s" }}
        next_frame
        incr frames
    }}
}}
proc command {{text limit}} {{
    pause 0.3
    set before [screen]
    type_via_keybuf "$text\r"
    wait_prompt $limit $before
}}
proc bytes {{debuggable start count}} {{
    set values {{}}
    for {{set i 0}} {{$i < $count}} {{incr i}} {{
        lappend values [debug read $debuggable [expr {{$start + $i}}]]
    }}
    return [join $values " "]
}}
proc shot {{path}} {{
    set ::throttle on
    pause 0.1
    screenshot -raw $path
    set ::throttle off
}}
proc main {{}} {{
    if {{[catch {{
    set ::throttle off
    count_frames
    wait_prompt {boot_limit} ""
    pause 1
    {steps}
    R _last S [screen]
    diska eject
    virtual_drive {disk}
    diskmanipulator export virtual_drive {out}
    R _end D ""
    }} message]}} {{
        R _last S [screen]
        R _error E $message
    }}
    exit
}}
if {{[catch {{
    diskmanipulator create {disk} 720
    virtual_drive {disk}
    {imports}
    foreach folder [list {folders}] {{ diskmanipulator mkdir virtual_drive $folder }}
    diska {disk}
}} message]}} {{
    R _error E $message
    exit
}}
coroutine run main
"""
