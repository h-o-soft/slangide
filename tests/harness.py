"""Shared test harness: build once, load the model, drive keys and screen.

Imported by test_boot.py and test_kernel.py. It defines no test cases itself.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
import build      # noqa: E402
import fragments  # noqa: E402
import libpack    # noqa: E402

# The SLANG-compiler tree ($SLANG_HOME; unset, the tests stop) and the slangc
# built in it, which the tests compare with ($SLANGC points elsewhere).
SLANG_HOME = libpack.slang_home()


def dotnet_tool(project, name):
    """$SLANG_HOME's Release build of a tool, for whichever .NET it targets
    (net8.0 up to 7a5c4a2, net10.0 after): the newest there."""
    found = sorted((SLANG_HOME / "src" / project / "bin/Release").glob(f"net*/{name}"),
                   key=lambda p: tuple(int(n) for n in p.parent.name[3:].split(".")))
    return found[-1] if found else SLANG_HOME / "src" / project / "bin/Release/net8.0" / name


SLANGC = Path(os.environ.get("SLANGC") or dotnet_tool("SLANGCompiler.CLI", "slangc")).resolve()

BUILD = Path(os.environ.get("SLANGIDE_BUILD", str(ROOT / "build/test")))
# With SLANGIDE_IMAGE_LOG set, every compile that reaches K_RUNIMAGE and every
# NEX the IDE writes are logged there (JSON lines: test, n, kind, sha256) so
# two builds of the IDE can be compared output for output (docs/development.md).
IMAGE_LOG = os.environ.get("SLANGIDE_IMAGE_LOG")
NEX = "SLANGIDE.NEX"
_LAY = build.layout()
USER_PAGES = _LAY["PG_USER_LAST"] - _LAY["PG_USER_FIRST"] + 1     # B: reserved at start-up

# Key -> (row, bit) on the Spectrum matrix; row n is selected by address bit 8+n.
MATRIX = ["\0ZXCV", "ASDFG", "QWERT", "12345", "09876", "POIUY", "\rLKJH", " \0MNB"]
KEYS = {ch: (row, bit) for row, text in enumerate(MATRIX) for bit, ch in enumerate(text) if ch != "\0"}
# The Next's own keys -> (nextreg, bit): B0H / B1H (Extended Keys 0 / 1). The
# IDE's screens keep them out of the 8x5 rows (68H bit 4) and read them there.
EXT_KEYS = {"RIGHT": (0xB0, 0), "LEFT": (0xB0, 1), "DOWN": (0xB0, 2), "UP": (0xB0, 3),
            ".": (0xB0, 4), ",": (0xB0, 5), '"': (0xB0, 6), ";": (0xB0, 7),
            "EXT": (0xB1, 0), "CAPSLOCK": (0xB1, 1), "GRAPH": (0xB1, 2), "PGUP": (0xB1, 3),
            "PGDN": (0xB1, 4), "BREAK": (0xB1, 5), "EDIT": (0xB1, 6), "DELETE": (0xB1, 7)}

_state = {}


def setup():
    """Build the NEX and the model library once per process."""
    if _state:
        return _state
    assembler = build.find_assembler(None)
    report = build.build(assembler, BUILD)
    suffix = ".dylib" if sys.platform == "darwin" else ".so"
    library = BUILD / ("machine" + suffix)
    subprocess.run([os.environ.get("CC", "cc"), "-O2", "-shared", "-fPIC", "-o", str(library),
                    str(HERE / "machine.c"), str(HERE / "vendor/z80.c")], check=True)
    lib = ctypes.CDLL(str(library.resolve()))
    lib.nx_init.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    lib.nx_output.restype = ctypes.c_char_p
    lib.nx_total_steps.restype = ctypes.c_ulonglong
    lib.nx_cycles.restype = ctypes.c_ulonglong
    lib.nx_log_path.restype = ctypes.c_char_p
    _state.update(
        assembler=assembler, report=report, layout=build.layout(), lib=lib,
        syms={name: build.symbols(BUILD / f"{name}.sym") for name in ("GATE", "KERNEL", "DEMO", "RESERVED", "COMP", "EDITOR")})
    return _state


def program(name):
    """Assemble tests/programs/<name>.ASM against lib/zxn_ide.asm -> (bytes, symbols)."""
    state = setup()
    cache = state.setdefault("programs", {})
    if name not in cache:
        out = BUILD / "programs"
        out.mkdir(parents=True, exist_ok=True)
        lib = fragments.parse((ROOT / "lib/zxn_ide.asm").read_text(encoding="utf-8"))
        # only the fragments whose @calls are here (or stood in for by
        # STANDIN.inc)
        # (and theirs, until nothing more drops: __LOWRAMON calls the
        # runtime's ZXN_LOWRAM_RST8, so SLANGINIT__LOWRAM goes too)
        calls = {name: [c for c in (x.strip() for x in ",".join(meta.get("calls", [])).split(",")) if c]
                 for name, meta, _ in lib}
        keep = set(calls)
        while True:
            left = {name for name in keep
                    if all(c in keep or c.endswith("__ORIG") for c in calls[name])}
            if left == keep:
                break
            keep = left
        (out / "zxn_ide_gen.asm").write_text(fragments.to_asm(lib, keep), encoding="utf-8")
        data, sym = build.assemble(state["assembler"], f"tests/programs/{name}.ASM", out,
                                   includes=(HERE / "programs",))
        cache[name] = (data[:sym["PROGRAM_END"] - state["layout"]["USER_BASE"]], sym)
    return cache[name]


def crc16(data, crc=0xFFFF):
    """CRC-16/CCITT as computed by the kernel (poly 1021H, MSB first)."""
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


class _LoggingModel:
    """The model, but nx_run records what the IDE produced on the way
    (SLANGIDE_IMAGE_LOG): the image (and #MODULE code) when a compile has
    succeeded (C_COMPILED: run, compile only or NEX alike) and each NEX that
    EXTEND W wrote (E_WRITENEX_DONE; not the filer's copies). Everything else goes to the library."""

    def __init__(self, lib, test):
        self._lib, self._test = lib, test

    def __getattr__(self, name):
        return getattr(self._lib, name)

    def nx_run(self, steps, stop_on_halt):
        start = self._lib.nx_total_steps()
        while True:
            result = self._lib.nx_run(max(0, steps - (self._lib.nx_total_steps() - start)), stop_on_halt)
            if result != 5:
                return result
            kind = self._lib.nx_log_take()
            if kind == 1 and self._test.in_compiler():
                self._test.log_output_pages()
            elif kind == 2 and self._test.in_editor() and self._lib.nx_log_path():
                path = Path(self._lib.nx_log_path().decode())
                self._test.log_image("nex:" + path.name, path.read_bytes())


class Machine(unittest.TestCase):
    """Base class: a fresh model and SD directory for every test."""

    def setUp(self):
        state = setup()
        self.m, self.lay, self.syms = state["lib"], state["layout"], state["syms"]
        if IMAGE_LOG:
            self.m = _LoggingModel(self.m, self)
        self.temp = tempfile.TemporaryDirectory(prefix="slangide-")
        self.addCleanup(self.temp.cleanup)
        # the card: drives C: and D: (the filer); the NEX and the IDE start in
        # C:/SLANGIDE, which is self.root
        self.card = Path(self.temp.name)
        self.root = self.card / "C" / "SLANGIDE"
        self.droot = self.card / "D"
        self.root.mkdir(parents=True)
        self.droot.mkdir()
        shutil.copyfile(BUILD / "sd/SLANGIDE" / NEX, self.root / NEX)
        self.images = 0
        self.power_on()

    def power_on(self):
        """(Re)start the machine with the same SD directory."""
        self.assertEqual(self.m.nx_init(str(self.card).encode(), NEX.encode()), 1)
        self.ext_up()                                   # (the model keeps the registers)
        if IMAGE_LOG:
            self.m.nx_log_at(self.syms["COMP"]["C_COMPILED"], self.syms["EDITOR"]["E_WRITENEX_DONE"])
        else:
            self.m.nx_log_at(65536, 65536)
        self.palette0 = [self.m.nx_palette(3, i) for i in range(16)]

    def tearDown(self):
        self.assertEqual(self.m.nx_violation(), 0, "host-call contract violated")

    def log_image(self, kind, data):
        with open(IMAGE_LOG, "a", encoding="utf-8") as log:
            log.write(json.dumps({"test": self.id(), "n": self.images, "kind": kind,
                                  "sha256": hashlib.sha256(data).hexdigest()}) + "\n")
        self.images += 1

    def output_pages(self):
        """The output pages U4..U7 as the compiler left them (8000H-FFFFH when run)."""
        pages = self.pages()
        return b"".join(self.phys_bytes(pages[self.lay["PG_U4"] + i], 0, 0x2000) for i in range(4))

    def log_output_pages(self):
        """The image the compiler made: ORG to the end of the runtime (CV_ORG,
        CV_RTEND in its data page). The rest of U4..U7 holds what an earlier
        run left there (its variables and stack), which is not the compiler's."""
        comp = self.syms["COMP"]
        cdata = self.pages()[self.lay["PG_CDATA"]]
        org, end = (self.phys_bytes(cdata, comp[name] - self.lay.get("CDATA_BASE", 0xC000), 2) for name in ("CV_ORG", "CV_RTEND"))
        org, end = int.from_bytes(org, "little"), int.from_bytes(end, "little")
        pages = self.output_pages()
        self.log_image("image", pages[org - 0x8000:end - 0x8000] if 0x8000 <= org <= end else pages)
        # #MODULE code: "M address end page ..." lines of the map (PG_MAP: length, text)
        mapped = self.pages()[self.lay["PG_MAP"]]
        length = int.from_bytes(self.phys_bytes(mapped, 0, 2), "little")
        for line in self.phys_bytes(mapped, 2, min(length, 0x1FFE)).decode("latin-1").split("\r"):
            fields = line.split()
            if len(fields) >= 4 and fields[0] == "M":
                start, stop, page = (int(f, 16) for f in fields[1:4])
                self.log_image(f"module:{page}", self.phys_bytes(page, start & 0x1FFF, stop - start))

    def in_compiler(self):
        return self.m.nx_nextreg(0x54) == self.pages()[self.lay["PG_COMP0"]]

    # -- helpers ------------------------------------------------------------
    def k(self, name):
        return self.syms["KERNEL"][name]

    def run_to(self, address, steps=60_000_000):
        self.m.nx_break_at(address)
        result = self.m.nx_run(steps, 1)
        self.m.nx_break_at(65536)
        return result

    def in_editor(self):
        """The editor is the component at MMU4 (the compiler and the demo
        also run at 8000H, so an editor address alone says nothing)."""
        return self.m.nx_nextreg(0x54) == self.pages()[self.lay["PG_EDIT0"]]

    def left(self, start, steps):
        """What remains of a budget of STEPS counted from START."""
        return max(0, steps - (self.m.nx_total_steps() - start))

    def run_editor_to(self, address, steps=60_000_000):
        """run_to for an editor address: stops elsewhere at the same address
        are stepped over, within one budget of STEPS."""
        start = self.m.nx_total_steps()
        while True:
            result = self.run_to(address, self.left(start, steps))
            if result != 3 or self.in_editor():
                return result
            self.m.nx_run(1, 1)

    def wait_key(self, steps=60_000_000):
        """Until the kernel waits for a key (the demo menu and kernel prompts).
        If the IDE goes on to the editor instead, step over to the demo."""
        idle = self.syms["EDITOR"]["E_KEY_IDLE"]
        start = self.m.nx_total_steps()
        while True:
            self.m.nx_break_also(idle)
            result = self.run_to(self.k("K_KEY_IDLE"), self.left(start, steps))
            self.m.nx_break_also(65536)
            if result != 3 or self.m.nx_reg(0) != idle or self.in_editor():
                break
            self.m.nx_run(1, 1)                                 # the compiler or the demo
        self.assertEqual(result, 3, f"PC={self.m.nx_reg(0):04x} output={self.m.nx_output()!r}")
        if self.m.nx_reg(0) == idle:
            self.ed_keys("EXT")
            self.ed_keys("T")
            self.wait_key(steps)

    def ext_down(self, key):
        """One of the Next's own keys (EXT_KEYS) held down, alone."""
        reg, bit = EXT_KEYS[key]
        self.m.nx_set_nextreg(reg, self.m.nx_nextreg(reg) | 1 << bit)

    def ext_up(self):
        self.m.nx_set_nextreg(0xB0, 0)
        self.m.nx_set_nextreg(0xB1, 0)

    def press_ext(self, key):
        """press() with one of the Next's own keys: the kernel takes it."""
        self.ext_down(key)
        try:
            self.assertEqual(self.run_to(self.k("K_KEY_GOT")), 3)
        finally:
            self.ext_up()

    def ed_ext(self, key):
        """ed_keys() with one of the Next's own keys: the editor takes it."""
        self.wait_editor()
        self.ext_down(key)
        try:
            self.assertEqual(self.run_editor_to(self.syms["EDITOR"]["E_KEY_GOT"]), 3)
        finally:
            self.ext_up()

    def press(self, ch):
        row, bit = KEYS[ch]
        self.m.nx_keys(row, 0xFF ^ (1 << bit))
        self.assertEqual(self.run_to(self.k("K_KEY_GOT")), 3)
        self.m.nx_keys(8, 0)

    def screen(self):
        return [bytes(self.m.nx_phys(10, 0x800 + 2 * (y * 80 + x)) for x in range(80)).decode("latin-1").rstrip()
                for y in range(24)]

    def text(self):
        return "\n".join(self.screen())

    def boot(self, editor=False):
        """Start-up ends in the editor; most tests want the demo menu,
        reached with EXTEND T."""
        if editor:
            self.wait_editor()
        else:
            self.wait_key()
        return self.screen()

    # -- the editor (its own keyboard loop: E_KEY_IDLE / E_KEY_GOT) ----------
    def wait_editor(self, steps=60_000_000):
        result = self.run_editor_to(self.syms["EDITOR"]["E_KEY_IDLE"], steps)
        self.assertEqual(result, 3, f"PC={self.m.nx_reg(0):04x}")

    def ed_keys(self, key):
        """One key in the editor: a character, or EXT, LEFT, RIGHT, UP, DOWN,
        DELETE, GRAPH, EDIT, PGUP, PGDN, BREAK, CAPSLOCK, ENTER."""
        caps = {"EDIT": "1", "CAPSLOCK": "2", "PGUP": "3", "PGDN": "4", "LEFT": "5", "DOWN": "6", "UP": "7",
                "RIGHT": "8", "GRAPH": "9", "DELETE": "0", "BREAK": " "}
        # SYMBOL SHIFT + key (src/common/editor/EKEYS.ASM E_KEYS_SYM)
        sym = {":": "Z", "`": "X", "?": "C", "/": "V", "~": "A", "|": "S", "\\": "D", "{": "F",
               "}": "G", "<": "R", ">": "T", "=": "L", "!": "1", "@": "2", "#": "3", "$": "4",
               "%": "5", "_": "0", ")": "9", "(": "8", "'": "7", "&": "6", '"': "P", ";": "O",
               "]": "U", "[": "Y", "+": "K", "-": "J", "^": "H", ".": "M", ",": "N", "*": "B"}
        if key == "EXT":
            presses = [(0, 0), (7, 1)]
        elif key == "ENTER":
            presses = [KEYS["\r"]]
        elif key in caps:
            presses = [(0, 0), KEYS[caps[key]]]
        elif key.isalpha() and key.isupper():
            presses = [(0, 0), KEYS[key]]
        elif key.isalpha() or key.isdigit() or key == " ":
            presses = [KEYS[key.upper()]]
        else:
            presses = [(7, 1), KEYS[sym[key]]]
        self.wait_editor()
        first = True
        for row, bit in presses:
            if first:
                self.m.nx_keys(row, 0xFF ^ (1 << bit))
                first = False
            else:
                self.m.nx_key_add(row, 0xFF ^ (1 << bit))
        self.assertEqual(self.run_editor_to(self.syms["EDITOR"]["E_KEY_GOT"]), 3)
        self.m.nx_keys(8, 0)

    def ed_type(self, text):
        for ch in text:
            self.ed_keys("ENTER" if ch == "\n" else ch)

    def pages(self):
        return [self.m.nx_peek(self.lay["KD_PAGES"] + i) for i in range(self.lay["PG_COUNT"])]

    def phys_bytes(self, page, offset, size):
        return bytes(self.m.nx_phys(page, offset + i) for i in range(size))

    def call(self, name, af=0, bc=0, de=0, hl=0):
        stop = self.lay["K_DATA"] - 0x100   # inside the kernel page, below the stack in use
        result = self.m.nx_call(self.k(name), af, bc, de, hl, self.lay["K_DATA"] - 0x180, stop, 5_000_000)
        self.assertEqual(result, 3, f"{name}: PC={self.m.nx_reg(0):04x}")
        return self.m.nx_reg(2) >> 8, self.m.nx_reg(2) & 1
