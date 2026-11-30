"""Build artefacts and the boot / kernel / gate / demo on the model.

Run from the repository root (AILZ80ASM must be set or on PATH):
    AILZ80ASM=/path/to/AILZ80ASM python3 -B -m unittest discover -s tests -v
The model (tests/machine.c) is not NextZXOS: see tests/README.md.
"""
import json
import struct
import unittest

from harness import BUILD, NEX, USER_PAGES, Machine, build, setup
from test_kernel import FIRST_LINE


def setUpModule():
    global LAYOUT
    LAYOUT = setup()["layout"]


class ArtifactTests(unittest.TestCase):
    def test_nex_header_and_payload(self):
        data = (BUILD / "sd/SLANGIDE" / NEX).read_bytes()
        self.assertEqual(data[:8], b"NextV1.2")
        self.assertEqual(data[9], 1)
        self.assertEqual(data[20], 1)
        self.assertEqual(struct.unpack_from("<HH", data, 12), (0x9FE0, 0x8000))
        self.assertEqual(struct.unpack_from("<H", data, 140)[0], 1)
        self.assertEqual(len(data), LAYOUT["OFF_END"])
        self.assertEqual(data[LAYOUT["OFF_KERNEL"] + 0x60:LAYOUT["OFF_KERNEL"] + 0x64], b"SLK0")
        self.assertEqual(data[LAYOUT["OFF_DEMO"] + 3:LAYOUT["OFF_DEMO"] + 7], b"SLC0")

    def test_size_report(self):
        report = json.loads((BUILD / "sizes.json").read_text())
        for name in ("GATE", "KERNEL", "DEMO"):
            self.assertLessEqual(report[name]["used"], report[name]["image"])
        self.assertEqual(report["pages"]["allocated"], LAYOUT["PG_COUNT"])


class MachineTests(Machine):
    # -- boot ------------------------------------------------------------------
    def test_boot_maps_kernel_and_bank_component(self):
        lines = self.boot()
        self.assertEqual(lines[0], "SLANG IDE demo component")
        self.assertEqual(lines[1], "Loaded by BANK")
        self.assertIn("Last run: none", lines)
        self.assertIn("Text: " + FIRST_LINE, lines)
        self.assertIn("S: SD speed test", self.text())
        self.assertEqual(self.m.nx_allocated(), LAYOUT["PG_COUNT"] + USER_PAGES)
        pages = self.pages()
        self.assertEqual(len(set(pages)), LAYOUT["PG_COUNT"])
        self.assertEqual(self.m.nx_nextreg(0x53), pages[LAYOUT["PG_KERNEL"]])
        self.assertEqual(self.m.nx_nextreg(0x54), pages[LAYOUT["PG_DEMO"]])
        self.assertEqual([self.m.nx_nextreg(0x50 + i) for i in (0, 1, 2, 5, 6, 7)], [255, 255, 10, 5, 0, 1])
        self.assertEqual(self.m.nx_nextreg(0x6B), 0xC9)
        self.assertEqual(self.m.nx_nextreg(0x07), 3)
        self.assertEqual(self.m.nx_reg(8), 0, "interrupts stay disabled in the IDE")
        self.assertEqual((self.m.nx_reg(9), self.m.nx_reg(10)), (2, LAYOUT["G_IM2_TABLE"] >> 8))
        self.assertEqual(self.m.nx_open_handles(), 1, "only the NEX handle is open")
        font = build.font_bytes()
        self.assertEqual(bytes(self.m.nx_phys(10, i) for i in range(2048)), font)

    def test_quit_releases_everything_and_resets(self):
        self.boot()
        self.press("Q")
        self.assertEqual(self.m.nx_run(1_000_000, 1), 2, "soft reset expected")
        self.assertEqual(self.m.nx_allocated(), 0)
        self.assertEqual(self.m.nx_free_calls(), LAYOUT["PG_COUNT"] + USER_PAGES)
        self.assertEqual(self.m.nx_open_handles(), 0)
        self.assertEqual(self.m.nx_nextreg(0x07), 0, "host CPU speed restored")
        self.assertEqual(self.m.nx_nextreg(0x6B), 0)
        self.assertEqual([self.m.nx_palette(3, i) for i in range(16)], self.palette0)
        self.assertEqual(self.m.nx_reg(9), 1, "IM 1 before reset")

    # -- components -------------------------------------------------------------
    def test_file_method_reloads_identical_code(self):
        self.boot()
        reads = self.m.nx_api_hook(0x9D)
        self.press("F")
        self.wait_key()
        lines = self.screen()
        self.assertTrue(lines[1].startswith("Loaded by FILE in "), lines[1])
        self.assertTrue(lines[1].endswith(" frames"), lines[1])
        self.assertEqual(self.m.nx_api_hook(0x9D), reads + 1)
        page = self.pages()[LAYOUT["PG_DEMO"]]
        nex = (self.root / NEX).read_bytes()
        code = self.syms["DEMO"]["OLD_SPEED"] - 0x8000   # variables follow the code
        demo = nex[LAYOUT["OFF_DEMO"]:LAYOUT["OFF_DEMO"] + code]
        self.assertEqual(self.phys_bytes(page, 0, code), demo)
        self.press("B")
        self.wait_key()
        self.assertEqual(self.screen()[1], "Loaded by BANK")
        self.assertEqual(self.m.nx_allocated(), LAYOUT["PG_COUNT"] + USER_PAGES)

    def test_file_method_read_error_exits_cleanly(self):
        self.boot()
        self.m.nx_fault(2, 1)
        self.press("F")
        self.wait_key()
        self.assertIn("Component load failed. Press a key to exit.", self.screen())
        self.press("Q")
        self.assertEqual(self.m.nx_run(1_000_000, 1), 2)
        self.assertEqual(self.m.nx_allocated(), 0)
        self.assertEqual(self.m.nx_open_handles(), 0)

    # -- speed test --------------------------------------------------------------
    def test_speed_test_reports_all_measurements(self):
        self.boot()
        self.press("S")
        self.wait_key()
        text = "\n".join(self.screen())
        self.assertNotIn("ERROR", text)
        for label in ("write 64K (8 x 8K):", "read 8K:", "read 24K (3 x 8K):",
                      "read 64K (8 x 8K):", "read 1M (128 x 8K):"):
            self.assertEqual(text.count(label), 2, label)  # 3.5MHz and 28MHz
        self.assertIn("CPU 3.5MHz", text)
        self.assertIn("CPU 28MHz", text)
        self.assertIn("Done. Press a key.", text)
        one_meg = [line for line in text.splitlines() if "read 1M" in line]
        frames = [int(line.split(":")[1].split()[0]) for line in one_meg]
        self.assertTrue(all(f > 0 for f in frames), "IM2 counter ran inside timed calls")
        self.assertFalse((self.root / "SLIDESPD.TMP").exists(), "test file removed")
        self.assertEqual(self.m.nx_open_handles(), 1)
        self.assertEqual(self.m.nx_nextreg(0x07), 3, "IDE speed restored")
        self.assertEqual(self.m.nx_reg(8), 0, "interrupts disabled again")
        self.press("A")
        self.wait_key()
        self.assertEqual(self.screen()[0], "SLANG IDE demo component")

    def test_speed_test_open_error_is_reported(self):
        self.boot()
        self.m.nx_fault(1, 1)
        self.press("S")
        self.wait_key()
        text = "\n".join(self.screen())
        self.assertIn("ERROR at step W code 5", text)
        self.assertIn("Done. Press a key.", text)
        self.assertEqual(self.m.nx_open_handles(), 1)

    def test_speed_test_read_error_closes_file(self):
        self.boot()
        self.m.nx_fault(2, 1)
        self.press("S")
        self.wait_key()
        text = "\n".join(self.screen())
        self.assertIn("ERROR at step R code 6", text)
        self.assertEqual(self.m.nx_open_handles(), 1, "test file closed after the error")
        self.assertFalse((self.root / "SLIDESPD.TMP").exists(), "file created by this run removed")

    def test_speed_test_never_touches_an_existing_file(self):
        existing = bytes(range(256)) * 3
        (self.root / "SLIDESPD.TMP").write_bytes(existing)
        self.boot()
        self.press("S")
        self.wait_key()
        text = "\n".join(self.screen())
        self.assertEqual(text.count("ERROR at step W code 18"), 2)
        self.assertNotIn("read 1M", text)
        self.assertEqual((self.root / "SLIDESPD.TMP").read_bytes(), existing)
        self.assertEqual(self.m.nx_api_hook(0xAD), 0, "no unlink")
        self.assertEqual(self.m.nx_open_handles(), 1)

    # -- kernel API ----------------------------------------------------------------
    def test_fread_rejects_ranges_outside_the_page(self):
        self.boot()
        a, carry = self.call("K_FREAD", af=0x0100, bc=0x1001, de=LAYOUT["PG_DATA"], hl=0x1000)
        self.assertEqual((a, carry), (0xFD, 1))
        a, carry = self.call("K_FREAD", af=0x0100, bc=0x0001, de=LAYOUT["PG_DATA"], hl=0xFFFF)
        self.assertEqual((a, carry), (0xFD, 1))

    def test_both_hosts_entries(self):
        # src/kapi.inc K_SCANKEY..K_SCRADDR: the zxn kernel has the places;
        # the storage entries and K_SCANKEY say "not here" on the Next
        self.boot()
        entries = build.kapi_entries("zxn")
        base = LAYOUT["K_BASE"]

        def call(name, af=0, hl=0):
            result = self.m.nx_call(base + entries[name], af, 0, 0, hl, LAYOUT["K_DATA"] - 0x180,
                                    LAYOUT["K_DATA"] - 0x100, 5_000_000)
            self.assertEqual(result, 3, name)
            return self.m.nx_reg(2) >> 8, self.m.nx_reg(2) & 1, self.m.nx_reg(5)
        for name in ("K_SCANKEY", "K_SREAD", "K_SWRITE", "K_SPEEK", "K_SPOKE", "K_SPEEKW",
                     "K_SPOKEW", "K_SCOPY", "K_SMAP", "K_SFLUSH"):
            self.assertEqual(call(name)[:2], (0xFF, 1), name)
        self.assertEqual(call("K_PRESENT", af=0x0001)[1], 0)
        self.assertEqual(call("K_SCRADDR", af=0x0500)[2], LAYOUT["TM_MAP"] + 5 * 160)
        facts = call("K_HOSTINFO")[2]
        self.assertEqual([self.m.nx_peek(facts + i) for i in range(4)], [0, 80, 24, 3])

    def fopen_name(self, length):
        address = LAYOUT["K_DATA"] - 0x180
        for i, byte in enumerate(b"A" * length + b"\0"):
            self.m.nx_poke(address + i, byte)
        return self.call("K_FOPEN", bc=0x0100, hl=address)

    def test_fopen_name_length_limit(self):
        self.boot()
        maximum = LAYOUT["GA_NAME_MAX"]
        opens = self.m.nx_api_hook(0x9A)
        self.assertEqual(self.fopen_name(maximum), (5, 1), "maximum length reaches F_OPEN")
        self.assertEqual(self.m.nx_api_hook(0x9A), opens + 1)
        self.assertEqual(self.fopen_name(maximum + 1), (0xFE, 1))
        self.assertEqual(self.fopen_name(70), (0xFE, 1))
        self.assertEqual(self.m.nx_api_hook(0x9A), opens + 1, "too-long names never reach F_OPEN")
        self.assertEqual(self.m.nx_open_handles(), 1)

    def test_gate_restores_the_ide_map(self):
        self.boot()
        before = [self.m.nx_nextreg(0x50 + i) for i in range(8)]
        handle = self.m.nx_peek(LAYOUT["KD_NEXHANDLE"])
        self.assertEqual(self.call("K_FSEEK", af=handle << 8, bc=0, de=0x10), (0, 0))
        self.assertEqual([self.m.nx_nextreg(0x50 + i) for i in range(8)], before)


class FailureTests(MachineTests):
    """Boot failures release what was taken and print the ROM message."""

    def boot_fail(self):
        self.assertEqual(self.m.nx_run(20_000_000, 1), 1, "HALT after the failure message")
        self.assertIn(b"SLANG IDE: startup failed", self.m.nx_output())
        self.assertEqual(self.m.nx_allocated(), 0)
        self.assertEqual(self.m.nx_open_handles(), 0)
        self.assertEqual(self.m.nx_nextreg(0x07), 0)
        self.assertEqual([self.m.nx_palette(3, i) for i in range(16)], self.palette0)

    def test_allocation_failure(self):
        self.m.nx_fault(0, 3)
        self.boot_fail()
        self.assertEqual(self.m.nx_free_calls(), 2 + USER_PAGES)

    def test_old_nextzxos(self):
        self.m.nx_dos_version(2, 7)
        self.boot_fail()
        self.assertEqual(self.m.nx_alloc_calls(), 0)

    def test_old_core(self):
        self.m.nx_core_version(0x30)
        self.boot_fail()
        self.assertEqual(self.m.nx_alloc_calls(), 0)

    def test_payload_read_failure(self):
        self.m.nx_fault(2, 1)
        self.boot_fail()
        self.assertEqual(self.m.nx_free_calls(), LAYOUT["PG_COUNT"] + USER_PAGES)

    # The inherited MachineTests cases are not repeated here.
    for _name in [n for n in dir(MachineTests) if n.startswith("test_")]:
        locals()[_name] = None
    del _name


if __name__ == "__main__":
    unittest.main()
