"""The x1 host's test harness: build SLANGIDE.COM / .DAT once, build the X1
model (x1machine.c) and start the COM on it as LSX-Dodgers would.

tests/x1 is a package so that `python3 -B -m unittest discover -s tests`
runs these tests with the others. docs/x1.md: what the model has.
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

BUILD = Path(os.environ.get("SLANGIDE_BUILD_X1", str(ROOT / "build/test-x1")))
TPA_TOP = 0xD706            # LSX-Dodgers 1.62c without hdd.com (the BDOS entry)
EMM_512K = 0x80000
HEADER = b"SLSWHEAD"        # the IDE's EMM (src/x1/kernel/EMM.ASM EM_MAGIC)
CALL_SP = 0x3F80            # kernel entries called from a test: the kernel's stack
CALL_STOP = 0xC000          # a free address: the return there stops the run
DOWN = 0xBF                 # sub CPU flags: a key down (bit6 0), not a function key, no shift
NONE = 0xFF

_state = {}


def setup():
    """Build the x1 host and the model once per process."""
    if _state:
        return _state
    assembler = build.find_assembler(None)
    report = build.build_x1(assembler, BUILD)
    suffix = ".dylib" if sys.platform == "darwin" else ".so"
    library = BUILD / ("x1machine" + suffix)
    subprocess.run([os.environ.get("CC", "cc"), "-O2", "-shared", "-fPIC", "-o", str(library),
                    str(HERE / "x1machine.c"), str(ROOT / "tests/vendor/z80.c")], check=True)
    lib = ctypes.CDLL(str(library.resolve()))
    lib.x1_load.argtypes = [ctypes.c_uint, ctypes.c_char_p, ctypes.c_uint]
    lib.x1_cmdline.argtypes = [ctypes.c_char_p]
    lib.x1_console.restype = ctypes.c_char_p
    lib.x1_total_steps.restype = ctypes.c_ulonglong
    lib.x1_cycles.restype = ctypes.c_ulonglong
    lib.x1_prof_at.restype = ctypes.c_ulonglong
    lib.x1_emm_writes.restype = ctypes.c_ulonglong
    lib.x1_typeahead.argtypes = [ctypes.c_char_p]
    lib.x1_disk.argtypes = [ctypes.c_char_p]
    lib.x1_efile_put.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    lib.x1_efile_get.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    lib.x1_edelete.argtypes = [ctypes.c_char_p]
    lib.x1_efirst_cluster_addr.argtypes = [ctypes.c_char_p]
    lib.x1_cwd.restype = ctypes.c_char_p
    lib.x1_set_cwd.argtypes = [ctypes.c_uint, ctypes.c_char_p]
    _state.update(lib=lib, report=report, layout=build.layout("x1"),
                  kernel=build.symbols(BUILD / "KERNEL.sym"),
                  com=(BUILD / "SLANGIDE.COM").read_bytes(), dat=(BUILD / "DEMO.DAT").read_bytes(),
                  editor_dat=(BUILD / "SLANGIDE.DAT").read_bytes())
    return _state


class X1Machine(unittest.TestCase):
    """A fresh model for every test, with the COM at 0100H."""

    def setUp(self):
        state = setup()
        self.m, self.lay, self.ksym = state["lib"], state["layout"], state["kernel"]
        # the disks: drives A:-D: are folders; the IDE's home is A:\SLANGIDE
        self.temp = tempfile.TemporaryDirectory(prefix="slangide-x1-")
        self.addCleanup(self.temp.cleanup)
        self.disk = Path(self.temp.name)
        for drive in "ABCD":
            (self.disk / drive).mkdir()
        self.home = self.disk / "A" / "SLANGIDE"
        self.home.mkdir()
        (self.home / "SLANGIDE.DAT").write_bytes(state["dat"])
        self.m.x1_disk(str(self.disk).encode())
        self.emm(EMM_512K, header=True)
        self.start()

    def emm(self, size, fill=0, header=False, edisk=False, ebase=0x200):
        """A new EMM (it keeps its contents across start(), as through an IPL
        reset); edisk: LSX's E: formatted on it, from ebase."""
        self.m.x1_emm(size, fill)
        self.m.x1_edisk(1 if edisk else 0, ebase)
        if header:
            for i, b in enumerate(HEADER):
                self.m.x1_emm_poke(i, b)

    def efile(self, name):
        """An E: file's contents (None: not there)."""
        buf = ctypes.create_string_buffer(0x80000)
        n = self.m.x1_efile_get(name.encode(), buf, 0x80000)
        return None if n < 0 else buf.raw[:n]

    def emm_bytes(self, address, count):
        return bytes(self.m.x1_emm_peek(address + i) for i in range(count))

    def call(self, name, af=0, bc=0, de=0, hl=0, steps=5_000_000):
        """A kernel entry (src/kapi.inc), the kernel already started:
        -> (A, CF, BC, DE, HL)."""
        entries = build.kapi_entries("x1")
        address = self.lay["K_BASE"] + entries[name] if name in entries else self.ksym[name]
        self.assertEqual(self.m.x1_call(address, af, bc, de, hl, CALL_SP, CALL_STOP, steps), 3,
                         f"{name}: PC {self.m.x1_reg(0):04X}")
        r = self.m.x1_called_reg            # (the machine goes on as it was)
        return r(2) >> 8, r(2) & 1, r(3), r(4), r(5)

    tpa_top = TPA_TOP           # (a class's own: the hard disk's tests, LSX with LD-hdd)
    lsx_version = 0x0162        # 6FH's DE: 0164H (or later) the model's LSX-Dodgers 1.64 folder calls
    disk_size = (1000, 800)     # 1BH's clusters and free ones on A:-D: (1MB: an FD's)

    def start(self, tpa_top=None, iff=1, cmdline=""):
        self.m.x1_init(tpa_top or self.tpa_top, iff)
        self.m.x1_lsx_version(0x011D, self.lsx_version, 0)
        self.m.x1_disk_size(*self.disk_size)
        self.m.x1_disk(str(self.disk).encode())
        com = setup()["com"]
        self.m.x1_load(0x0100, com, len(com))
        self.m.x1_cmdline(cmdline.encode())
        self.page0 = bytes(self.m.x1_peek(a) for a in range(8))

    def tearDown(self):
        self.assertEqual(self.m.x1_violation(), 0, "the kernel did something the model does not have")

    def to_key_wait(self, steps=5_000_000):
        """Run until the kernel waits for a key."""
        self.m.x1_break_at(self.ksym["K_GETKEY_IDLE"])
        result = self.m.x1_run(steps)
        self.m.x1_break_at(65536)
        self.assertEqual(result, 3, f"no key wait (PC {self.m.x1_reg(0):04X})")

    def key(self, ascii, flags=DOWN):
        """A key pressed while the kernel waits, then let go."""
        self.to_key_wait()
        self.m.x1_key(flags, ascii)
        self.m.x1_break_at(self.ksym["K_GETKEY"])        # pressed: taken
        self.m.x1_run(2_000_000)
        self.m.x1_break_at(65536)
        self.m.x1_key(NONE, 0)

    def run_to_lsx(self, steps=20_000_000):
        """Run until the warm boot (back in LSX)."""
        result = self.m.x1_run(steps)
        self.assertEqual(result, 1, f"not back in LSX (result {result}, PC {self.m.x1_reg(0):04X})")

    def console(self):
        return self.m.x1_console().decode("latin-1")
