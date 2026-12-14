"""The msx host's test harness: build SLANG.COM / SLANG.DAT once, build the
MSX-DOS 2 model (msxmachine.c), and run SLANG.COM, or a COM it made, on it as
COMMAND2 would (docs/msx.md).

The build needs slang's msx2 env with its image at 0100H (tools/build.py
check_msx_runtime): with an older SLANG_HOME the tests are skipped, saying
why. SLANG_RUNTIME may name another runtime folder (libpack.runtime_dir).
"""
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import libpack  # noqa: E402

BUILD = Path(os.environ.get("SLANGIDE_BUILD_MSX", str(ROOT / "build/test-msx")))
TPA_TOP = 0xD906            # the BDOS entry ((0006H)) of Nextor on the C-BIOS machines (M2)
SEGMENTS = 32               # a 512K mapper
FREE = 28                   # all but the TPA's four
STEPS = 400_000_000

_state = {}


def setup():
    """Build the msx host and the model once per process (or skip)."""
    if "error" in _state:
        raise unittest.SkipTest(_state["error"])
    if _state:
        return _state
    try:
        runtime = libpack.runtime_dir()
        assembler = build.find_assembler(None)
        build.check_msx_runtime(runtime)
    except SystemExit as stop:
        _state["error"] = str(stop)
        raise unittest.SkipTest(str(stop))
    report = build.build_msx(assembler, BUILD, runtime)
    suffix = ".dylib" if sys.platform == "darwin" else ".so"
    library = BUILD / ("msxmachine" + suffix)
    subprocess.run([os.environ.get("CC", "cc"), "-O2", "-shared", "-fPIC", "-o", str(library),
                    str(HERE / "msxmachine.c"), str(ROOT / "tests/vendor/z80.c")], check=True)
    lib = ctypes.CDLL(str(library.resolve()))
    lib.msx_root.argtypes = [ctypes.c_char_p]
    lib.msx_program.argtypes = [ctypes.c_char_p]
    lib.msx_load.argtypes = [ctypes.c_uint, ctypes.c_char_p, ctypes.c_uint]
    lib.msx_cmdline.argtypes = [ctypes.c_char_p]
    lib.msx_type.argtypes = [ctypes.c_char_p]
    lib.msx_run.argtypes = [ctypes.c_ulonglong]
    lib.msx_console.restype = ctypes.c_char_p
    lib.msx_cycles.restype = ctypes.c_ulonglong
    lib.msx_count_at.restype = ctypes.c_ulonglong
    lib.msx_key_from.argtypes = [ctypes.c_ulonglong, ctypes.c_uint, ctypes.c_uint]
    lib.msx_watch_cycles.argtypes = [ctypes.POINTER(ctypes.c_ulonglong)]
    _state.update(lib=lib, report=report, layout=build.layout("msx"),
                  kernel=build.symbols(BUILD / "KERNEL.sym"), compiler=build.symbols(BUILD / "COMP.sym"),
                  com=(BUILD / "SLANG.COM").read_bytes(), dat=(BUILD / "SLANG.DAT").read_bytes())
    return _state


def compile_com(files, name):
    """SLANG name on the model, in a fresh folder with SLANG.COM, SLANG.DAT and
    files (name -> bytes or text; CR LF made for text) -> NAME.COM's bytes.
    AssertionError with the console when it did not compile."""
    state = setup()
    m = state["lib"]
    with tempfile.TemporaryDirectory(prefix="slangide-msx-cli-") as temp:
        disk = Path(temp)
        (disk / "SLANG.COM").write_bytes(state["com"])
        (disk / "SLANG.DAT").write_bytes(state["dat"])
        for file, data in files.items():
            if isinstance(data, str):
                data = data.replace("\r\n", "\n").replace("\n", "\r\n").encode("latin-1")
            (disk / file).parent.mkdir(parents=True, exist_ok=True)
            (disk / file).write_bytes(data)
        m.msx_init(TPA_TOP, SEGMENTS, FREE)
        m.msx_root(str(disk).encode())
        m.msx_program(b"A:\\SLANG.COM")
        m.msx_load(0x100, state["com"], len(state["com"]))
        m.msx_cmdline(name.encode("latin-1"))
        result = m.msx_run(STEPS)
        console = m.msx_console().decode("latin-1").replace("\r\n", "\n")
        com = disk / (name.rsplit("\\", 1)[-1] + ".COM")
        if (result, m.msx_violation(), m.msx_exit_code()) != (1, 0, 0) or not com.is_file():
            raise AssertionError(f"SLANG {name} on the model:\n{console}")
        return com.read_bytes()


class Run:
    """What a run left: the console (CR LF as "\\n"), how it ended, the disk."""

    def __init__(self, result, code, violation, console, disk, cycles):
        self.result, self.code, self.violation = result, code, violation
        self.console, self.disk, self.cycles = console, disk, cycles

    def file(self, name):
        path = self.disk / name
        return path.read_bytes() if path.is_file() else None


class MsxCli(unittest.TestCase):
    """A disk (a host folder) per test, with SLANG.COM and SLANG.DAT in its root."""

    def setUp(self):
        state = setup()
        self.m, self.lay = state["lib"], state["layout"]
        self.ksym, self.csym = state["kernel"], state["compiler"]
        self.temp = tempfile.TemporaryDirectory(prefix="slangide-msx-cli-")
        self.addCleanup(self.temp.cleanup)
        self.disk = Path(self.temp.name)
        (self.disk / "SLANG.COM").write_bytes(state["com"])
        (self.disk / "SLANG.DAT").write_bytes(state["dat"])

    def write(self, name, data):
        path = self.disk / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("latin-1") if isinstance(data, str) else data)

    def start(self, com, args, segments=SEGMENTS, free=FREE, tpa_top=TPA_TOP, program="A:\\SLANG.COM"):
        m = self.m
        m.msx_init(tpa_top, segments, free)
        m.msx_root(str(self.disk).encode())
        m.msx_program(program.encode())
        m.msx_load(0x100, com, len(com))
        m.msx_cmdline(args.encode("latin-1"))

    def watched(self):
        """The clock counts at which the run reached msx_watch's address."""
        n = self.m.msx_watch_n()
        times = (ctypes.c_ulonglong * max(n, 1))()
        self.m.msx_watch_cycles(times)
        return list(times[:n])

    def finish(self, steps=STEPS):
        m = self.m
        result = m.msx_run(steps)
        console = m.msx_console().decode("latin-1").replace("\r\n", "\n")
        return Run(result, m.msx_exit_code(), m.msx_violation(), console, self.disk, m.msx_cycles())

    def slang(self, args, **options):
        """SLANG args on the model, to its end."""
        self.start(setup()["com"], args, **{k: v for k, v in options.items() if k != "steps"})
        return self.finish(options.get("steps", STEPS))

    def run_com(self, name, args="", steps=50_000_000):
        """A COM on the disk, on a fresh model, to its end."""
        com = (self.disk / name).read_bytes()
        self.start(com, args)
        return self.finish(steps)

    def assert_ended(self, run, code=0):
        self.assertEqual((run.result, run.violation), (1, 0), run.console)
        self.assertEqual(run.code, code, run.console)
