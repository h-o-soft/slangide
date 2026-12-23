"""Tests for the release package (tools/dist.py).

The package is made from a copy of the tree (dist/, LICENSE, src/version.inc,
samples/, manual/) and the NEX the harness built, so each broken copy below
needs no new build. The slang tree is the one the runtime comes from.
"""
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

from harness import BUILD, ROOT, SLANG_HOME, setup

sys.path.insert(0, str(ROOT / "tools"))
import dist      # noqa: E402

WHEN = 1763000000                    # 2025-11-13 02:13:20 UTC
URL_MARK = "【URL 未定】"            # the repository URL, filled in when published

TOP = ["CHANGES.md", "LICENSE-APACHE-2.0.txt", "LICENSE-SLANG.txt", "LICENSE.txt",
       "README.en.md", "README.md", "THIRD_PARTY_NOTICES.md"]
SAMPLES = ["BANKS", "CATCH", "DMA", "FMANDEL", "FURUI", "HELLO", "INPUT", "L2DRAW", "MODULE", "MUSIC", "NEXTDAW", "PAGELOAD", "PCM", "PICTURE",
           "RAINBOW", "REACT", "SOUND", "SPR16", "SPRITES", "STARS", "TILES", "TONE"]
DATA = ["ARKOS.TXT", "BGM.AKM", "BLOCK.NXP", "BLOCK.TIL", "BOOM.PCM", "COIN.PCM", "ENGINE.PCM", "LASER.PCM",
        "PSGAKM.BIN", "SE.AKX", "SPR.SPR", "ZXNEXT.NXI", "ZXNEXT.NXP"]
MANUAL = ["README", "README.en", "asm", "float", "language", "library", "samples", "user-guide"]
IMAGES = ["catch.png", "editor.png"]
EXPECTED = sorted(TOP + ["SLANGIDE/SLANGIDE.NEX"] + [f"SLANGIDE/{s}.SL" for s in SAMPLES]
                  + [f"SLANGIDE/{d}" for d in DATA] + [f"manual/{m}.md" for m in MANUAL]
                  + [f"manual/images/{i}" for i in IMAGES])


def setUpModule():
    setup()


class Dist(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="dist-"))
        self.addCleanup(shutil.rmtree, self.temp)
        self.root = self.temp / "tree"
        for name in ("dist", "samples", "manual"):
            shutil.copytree(ROOT / name, self.root / name)
        (self.root / "src").mkdir()
        shutil.copy(ROOT / "src/version.inc", self.root / "src/version.inc")
        shutil.copy(ROOT / "LICENSE", self.root / "LICENSE")
        self.nex = (BUILD / "sd/SLANGIDE/SLANGIDE.NEX").read_bytes()
        self.version = dist.version(ROOT)

    def make(self, out="out", nex=None):
        return dist.make(self.root, self.temp / out, self.nex if nex is None else nex, WHEN)

    def stops(self, pattern):
        with self.assertRaisesRegex(dist.DistError, pattern):
            self.make()

    def edit(self, path, old, new):
        path = self.root / path
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new), encoding="utf-8")

    # ---- the package as made ------------------------------------------------

    def test_contents(self):
        package = self.make()
        folder = f"SLANGIDE-{self.version}"
        self.assertEqual(package.name, f"{folder}.zip")
        with zipfile.ZipFile(package) as z:
            names = z.namelist()
            files = {name[len(folder) + 1:]: z.read(name) for name in names}
        self.assertTrue(all(name.startswith(folder + "/") for name in names))
        self.assertEqual(sorted(files), EXPECTED)
        self.assertEqual(files["SLANGIDE/SLANGIDE.NEX"], self.nex)
        for name in DATA:
            self.assertEqual(files[f"SLANGIDE/{name}"], (ROOT / "samples" / name).read_bytes())
        self.assertEqual(files["LICENSE-SLANG.txt"], (ROOT / "dist/LICENSE-SLANG.txt").read_bytes())
        self.assertEqual(files["LICENSE-APACHE-2.0.txt"], (ROOT / "dist/LICENSE-APACHE-2.0.txt").read_bytes())
        self.assertEqual(files["LICENSE.txt"], (ROOT / "LICENSE").read_bytes())
        self.assertIn(b"Copyright (c) 2026 OGINO Hiroshi", files["LICENSE.txt"])
        title = f"SLANG IDE {self.version} for ZX Spectrum Next".encode()
        self.assertIn(title, self.nex)
        # The top README.md and README.en.md are the manual's with "manual/"
        # on their links.
        for name in ("README.md", "README.en.md"):
            text = (ROOT / "manual" / name).read_text(encoding="utf-8")
            self.assertEqual(files[f"manual/{name}"].decode("utf-8"), text)
            self.assertEqual(files[name].decode("utf-8"), dist.top_readme(text))
            self.assertTrue(text.startswith("# SLANG IDE for ZX Spectrum Next\n"))
        source = (ROOT / "manual/README.md").read_text(encoding="utf-8")
        readme = files["README.md"].decode("utf-8")
        for image in IMAGES:
            self.assertEqual(files[f"manual/images/{image}"], (ROOT / "manual/images" / image).read_bytes())
            self.assertIn(f"](images/{image})", source)
            self.assertIn(f"](manual/images/{image})", readme)
            self.assertTrue(files[f"manual/images/{image}"].startswith(b"\x89PNG\r\n\x1a\n"))
        for target in re.findall(r"\]\(([^)#\s]+)", readme):
            if not target.startswith("https://"):
                self.assertIn(target, files, target)
        for name in ("LICENSE.txt", "LICENSE-SLANG.txt", "LICENSE-APACHE-2.0.txt"):
            self.assertIn(name, readme)
            self.assertIn(name, files["README.en.md"].decode("utf-8"))
            self.assertIn(name, files["THIRD_PARTY_NOTICES.md"].decode("utf-8"))
        # The repository URL is one mark in manual/README.md (so also in the
        # top README.md) until it is published (test_published_url).
        texts = {n: d.decode("utf-8") for n, d in files.items() if n.endswith((".md", ".txt", ".TXT"))}
        marks = {n: t.count(URL_MARK) for n, t in texts.items() if URL_MARK in t}
        if marks:
            self.assertEqual(marks, {"README.md": 1, "README.en.md": 1,
                                     "manual/README.md": 1, "manual/README.en.md": 1})
        else:
            self.assertIn("リポジトリ: https://github.com/", readme)
        # Only slang's own LICENSE (copied as it is) names H.O SOFT.
        for name, text in texts.items():
            if name != "LICENSE-SLANG.txt":
                self.assertNotIn("H.O SOFT", text, name)
        # The record files the samples write are not shipped.
        self.assertNotIn("SLANGIDE/CATCH.DAT", files)

    def set_repository(self, name, value):
        """The "リポジトリ:" / "Repository:" line of manual/NAME, whatever it
        holds now (the mark before publishing, a URL after)."""
        path = self.root / "manual" / name
        text, count = re.subn(r"^(- (?:リポジトリ|Repository): ).*$", lambda m: m.group(1) + value,
                              path.read_text(encoding="utf-8"), flags=re.M)
        self.assertEqual(count, 1, name)
        path.write_text(text, encoding="utf-8")

    def test_published_url(self):
        """README.md (how to publish): the mark is replaced with the URL."""
        url = "https://github.com/example/slangide"
        self.set_repository("README.md", url)
        self.set_repository("README.en.md", url)
        with zipfile.ZipFile(self.make()) as z:
            readme = z.read(f"SLANGIDE-{self.version}/README.md").decode("utf-8")
        self.assertNotIn(URL_MARK, readme)
        self.assertIn(f"リポジトリ: {url}", readme)
        # Only one of the two given the URL: they no longer match.
        self.set_repository("README.en.md", URL_MARK)
        self.stops(r"README\.en\.md does not match manual/README\.md: URL mark")

    def test_stops_readmes_not_matching(self):
        """Japanese and English are changed together, or packaging stops."""
        cases = [("## Overview\n", "## Overview\n\n## Extra\n", "headings"),
                 ("| `EXTEND S` | Save |\n", "", "tables"),
                 ("  FOR I = 1 TO 9\n", "  FOR I = 1 TO 8\n", "code"),
                 ("are in [samples.md](samples.md).", "are in [language.md](language.md).", "links"),
                 ("![The CATCH sample", "The CATCH sample", "links")]
        original = (self.root / "manual/README.en.md").read_text(encoding="utf-8")
        for old, new, what in cases:
            with self.subTest(what=what, old=old):
                (self.root / "manual/README.en.md").write_text(original, encoding="utf-8")
                self.edit("manual/README.en.md", old, new)
                self.stops(rf"manual/README\.en\.md does not match manual/README\.md: {what}")
        (self.root / "manual/README.en.md").unlink()
        self.stops(r"manual/README\.en\.md: missing")

    def test_same_bytes_and_sums(self):
        first = self.make("a").read_bytes()
        second = self.make("b")
        self.assertEqual(second.read_bytes(), first)
        sums = (second.parent / f"SLANGIDE-{self.version}.sha256").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(sums), 1 + len(EXPECTED))
        self.assertTrue(sums[0].endswith(f"  {second.name}"))
        self.assertEqual(sums[0].split()[0], hashlib.sha256(first).hexdigest())
        with zipfile.ZipFile(io.BytesIO(first)) as z:
            for line, info in zip(sums[1:], z.infolist()):
                digest, name = line.split("  ")
                self.assertEqual(name, info.filename)
                self.assertEqual(digest, hashlib.sha256(z.read(info)).hexdigest())
                self.assertEqual(info.date_time, (2025, 11, 13, 2, 13, 20))

    # ---- what stops it ------------------------------------------------------

    def test_stops_missing_data(self):
        (self.root / "samples/SE.AKX").unlink()
        self.stops(r"samples/SE\.AKX: missing")

    def test_stops_stray_sample_file(self):
        (self.root / "samples/CATCH.DAT").write_bytes(b"\0\0")
        self.stops(r"samples/CATCH\.DAT: not a sample")

    def test_stops_broken_link(self):
        self.edit("manual/float.md", "\n", "\n[x](nothere.md)\n")
        self.stops(r"manual/float\.md: broken link nothere\.md")

    def test_stops_missing_manual(self):
        (self.root / "manual/README.md").unlink()
        self.stops(r"manual/README\.md: missing")
        shutil.rmtree(self.root / "manual")
        self.stops(r"manual/README\.md: missing")

    def test_stops_manual_named_by_readme(self):
        # samples.md is named by the top README.md (its links into manual/).
        (self.root / "manual/samples.md").unlink()
        self.stops(r"manual/samples\.md: missing")

    def test_stops_missing_or_unused_image(self):
        (self.root / "manual/images/catch.png").unlink()
        self.stops(r"manual/README(\.en)?\.md: broken link images/catch\.png")
        shutil.copy(ROOT / "manual/images/catch.png", self.root / "manual/images/catch.png")
        (self.root / "manual/images/old.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        self.stops(r"manual/images/old\.png: not used by any page")

    def test_repository_readme(self):
        """README.md and README.en.md at the top of the repository: the page for
        both machines, written by hand. Their links into the repository are
        there, the two have the same shape (a README link counted as one), and
        both say what the X1 version needs and name the MSX and MZ-2500 ones."""
        shapes = {}
        for name in ("README.md", "README.en.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for target in re.findall(r"\]\(([^)#\s]+)", text):
                if not re.match(r"[a-z]+:", target):
                    self.assertTrue((ROOT / target).is_file(), f"{name}: {target}")
            shape = dist.readme_shape(re.sub(r"README(\.en)?\.md\)", "README.md)", text))
            shapes[name] = shape
            for words in ("SLANGIDE-X1-<", "SLANGIDE-MSX-<", "SLANGIDE-MZ2500-<", "slash v0.31", "MSX-DOS 2", "SLANGIDE.VHD", "SLANGIDE.D88", "LSX-Dodgers 1.64",
                          "SLANGIDE: needs LSX-Dodgers 1.62c or later for the X1.",
                          "https://github.com/h-o-soft/slangide"):
                self.assertIn(words, text, name)
        self.assertEqual(shapes["README.md"], shapes["README.en.md"])
        for name, other, manual in (("README.md", "README.en.md", "manual/README.md"),
                                    ("README.en.md", "README.md", "manual/README.en.md")):
            links = re.findall(r"\]\(([^)#\s]+)", (ROOT / name).read_text(encoding="utf-8"))
            self.assertIn(other, links, name)                    # the other language
            self.assertIn(manual, links, name)                   # the Next manual in its language
            self.assertIn("manual-x1/README.md", links, name)
            self.assertIn("manual-msx/README.md", links, name)
            self.assertIn("manual-mz2500/README.md", links, name)

    def test_stops_link_outside_manual(self):
        self.edit("manual/float.md", "\n", "\n[x](../docs/editor.md)\n")
        self.stops(r"broken link \.\./docs/editor\.md")

    def test_stops_notice_not_in_package(self):
        with open(self.root / "dist/notices.txt", "a", encoding="utf-8") as f:
            f.write("LICENSE-OTHER.txt\n")
        self.stops(r"LICENSE-OTHER\.txt is not in the package")

    def test_stops_notice_not_named(self):
        text = (self.root / "manual/README.md").read_text(encoding="utf-8")
        (self.root / "manual/README.md").write_text(text.replace("LICENSE-APACHE-2.0.txt", "the Apache file"),
                                                    encoding="utf-8")
        self.stops(r"README\.md does not name LICENSE-APACHE-2\.0\.txt")
        shutil.copy(ROOT / "manual/README.md", self.root / "manual/README.md")
        self.edit("dist/THIRD_PARTY_NOTICES.md", "LICENSE-SLANG.txt", "slang")
        self.stops(r"THIRD_PARTY_NOTICES\.md does not name LICENSE-SLANG\.txt")

    def test_slang_licenses_as_slang_home(self):
        # dist/'s copies are the SLANG-compiler tree's, byte for byte (moving
        # the runtime to another commit without copying them again fails here)
        for ours, theirs in (("LICENSE-SLANG.txt", "LICENSE"),
                             ("LICENSE-APACHE-2.0.txt", "LICENSE-APACHE-2.0.txt")):
            self.assertEqual((ROOT / "dist" / ours).read_bytes(), (SLANG_HOME / theirs).read_bytes(), ours)

    def test_stops_wrong_or_missing_slang_files(self):
        apache = self.root / "dist/LICENSE-APACHE-2.0.txt"
        apache.write_text("MIT License\n", encoding="utf-8")
        self.stops(r"not the Apache License 2\.0")
        apache.unlink()
        self.stops(r"missing: .*dist/LICENSE-APACHE-2\.0\.txt")
        shutil.copy(ROOT / "dist/LICENSE-APACHE-2.0.txt", apache)
        (self.root / "dist/LICENSE-SLANG.txt").unlink()
        self.stops(r"missing: .*dist/LICENSE-SLANG\.txt$")

    def test_stops_version_mismatch(self):
        self.edit("src/version.inc", f'"{self.version}"', '"9.9.9"')
        self.stops(r"no section ## 9\.9\.9")
        self.edit("dist/CHANGES.md", f"## {self.version}", "## 9.9.9")
        self.stops(r'the NEX has no title "SLANG IDE 9\.9\.9 for ZX Spectrum Next"')
        self.edit("src/version.inc", '"9.9.9"', '"9.9"')
        self.stops(r"src/version\.inc")

    # ---- the clean tree -----------------------------------------------------

    def test_dirty(self):
        repo = self.temp / "repo"
        repo.mkdir()
        run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)
        run("init", "-q")
        (repo / "a").write_text("1")
        run("add", "a")
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "a")
        self.assertFalse(dist.dirty(repo))
        (repo / "untracked").write_text("x")
        self.assertFalse(dist.dirty(repo))           # untracked files are not looked at
        (repo / "a").write_text("2")
        self.assertTrue(dist.dirty(repo))

    def test_main_refuses_dirty_before_building(self):
        with mock.patch.object(dist, "dirty", return_value=True), \
                mock.patch.object(dist.subprocess, "run") as run:
            with self.assertRaises(SystemExit) as stop:
                dist.main(["--output", str(self.temp / "out")])
        self.assertIn("uncommitted changes", str(stop.exception))
        run.assert_not_called()





class X1Notices(unittest.TestCase):
    """The notices per machine: GRAPH.LIB and GRAPHF.LIB (MIT, their
    source's LICENSE as it is), MAGIC's lines as given, LSX-Dodgers and LD-hdd
    (MIT, as they are) in the X1's (dist/x1/); none of them in the Next's."""

    def test_graph_lib(self):
        text = (ROOT / "dist/LICENSE-GRAPH_LIB.txt").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("MIT License\n\nCopyright (c) 2021 Medamap\n"))
        self.assertIn("The above copyright notice and this permission notice shall be included", text)
        notices = (ROOT / "dist/x1/THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        self.assertIn("| MIT | `LICENSE-GRAPH_LIB.txt` |", notices)
        self.assertIn("MAGIC (graphics runtime)\nCopyright (c) Kotori Yoshimura\n"
                      "The author retains the copyright and has waived enforcement, permitting free use.\n",
                      notices)

    def test_lsx_and_ld_hdd(self):
        lsx = (ROOT / "dist/LICENSE-LSX-Dodgers.txt").read_text(encoding="utf-8")
        self.assertTrue(lsx.startswith("The MIT License (MIT)\nCopyright (c) 1995 Gaku\n"))
        ld = (ROOT / "dist/LICENSE-LD-hdd.txt").read_text(encoding="utf-8")
        self.assertTrue(ld.startswith("MIT License\n\nCopyright (c) 2022 ho-ogino\n"))
        notices = (ROOT / "dist/x1/THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for row in ("| MIT | `LICENSE-LSX-Dodgers.txt` |", "| MIT | `LICENSE-LD-hdd.txt` |",
                    "https://github.com/tablacus/LSX-Dodgers", "https://github.com/ho-ogino/LD-hdd"):
            self.assertIn(row, notices)

    def test_the_next_ones_are_the_next_ones(self):
        notices = (ROOT / "dist/THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for word in ("GRAPH", "MAGIC", "LSX-Dodgers 1.62c", "LSX-Dodgers 1.63", "LSX-Dodgers 1.64", "LD-hdd", "X1"):
            self.assertNotIn(word, notices)


class X1Package(unittest.TestCase):
    """tools/dist.py's X1 package (gather_x1, ldsys, ldhdd_vhd, make with x1):
    a system disk made here in ldsys.d88's shape (tests/test_d88.py) stands
    for LSX-Dodgers' (its SHA-256 put in LDSYS_SHA256 for the test), a VHD
    maker or a fake ldhdd.py for LD-hdd's. The real ones: by hand
    (docs/development.md)."""

    @classmethod
    def setUpClass(cls):
        from x1.harness_x1 import BUILD, setup as setup_x1
        import build
        import test_d88
        setup_x1()
        cls.com = (BUILD / "SLANGIDE.COM").read_bytes()
        cls.dat = (BUILD / "SLANGIDE.DAT").read_bytes()
        from x1.test_x1_cli import cli
        cls.cli = {"com": cli()["com"], "dat": cli()["dat"]}
        cls.include = build.x1_include(libpack_runtime())
        cls.keep = [(name, bytes([k + 1]) * 300) for k, name in enumerate(dist.X1_D88_SYSTEM)]
        cls.system = test_d88.make_disk(root_files=[("LD88.BIN", bytes(9728)), ("EMM.COM", b"\xC9" * 405)]
                                        + [f for f in cls.keep if f[0] != "EMM.COM"] + [("VIEW.COM", b"v")])
        cls.version = dist.version(ROOT)
        cls.make_disk = staticmethod(test_d88.make_disk)

    def setUp(self):
        patcher = mock.patch.object(dist, "LDSYS_SHA256", hashlib.sha256(self.system).hexdigest())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.vhds = []

    def make_vhd(self, folder):
        self.vhds.append(sorted(folder))
        return b"VHD " + " ".join(sorted(folder)).encode()

    def gather(self, system=None):
        return dist.gather_x1(ROOT, self.com, self.dat, self.cli, self.include, self.version,
                              self.system if system is None else system, self.make_vhd, WHEN)

    def test_contents(self):
        import d88
        files = self.gather()
        samples = sorted(p.name for p in (ROOT / "samples-x1").glob("*.SL"))
        libraries = sorted(build_tool().X1_SHIPPED)
        top = ["CHANGES.md", "README.md", "SAMPLES.md", "SLANGIDE.D88", "SLANG.D88", "SLANGIDE.VHD",
               "THIRD_PARTY_NOTICES.md"] + sorted(dist.X1_LICENSES)
        folder = ["SLANGIDE.COM", "SLANGIDE.DAT", "SLANG.COM", "SLANG.DAT"] + libraries + samples \
            + list(dist.X1_SAMPLE_DATA)
        manual = [f"manual/{m}.md" for m in MANUAL] + [f"manual/images/{i}" for i in IMAGES]
        self.assertEqual(sorted(files), sorted(top + [f"SLANGIDE/{n}" for n in folder] + manual))
        self.assertEqual(files["README.md"], (ROOT / "manual-x1/README.md").read_bytes())
        self.assertEqual(files["THIRD_PARTY_NOTICES.md"], (ROOT / "dist/x1/THIRD_PARTY_NOTICES.md").read_bytes())
        self.assertEqual(files["SAMPLES.md"], (ROOT / "samples-x1/README.md").read_bytes())
        for name in libraries:                                  # the very ones the DAT was built from
            self.assertEqual(files[f"SLANGIDE/{name}"], (self.include / name).read_bytes(), name)
        self.assertEqual(files["SLANGIDE/SLANGIDE.DAT"], self.dat)
        self.assertEqual(files["SLANGIDE/SLANG.COM"], self.cli["com"])
        self.assertEqual(files["SLANGIDE/SLANG.DAT"], self.cli["dat"])
        self.assertEqual(self.vhds, [sorted(folder)])
        disk = d88.Disk(files["SLANGIDE.D88"])
        on_disk = [n for n, _, _ in disk.listing("SLANGIDE")]
        self.assertEqual(sorted(on_disk), sorted(["SLANGIDE.COM", "SLANGIDE.DAT"] + libraries
                                                 + list(dist.X1_D88_SAMPLES) + list(dist.X1_SAMPLE_DATA)))
        for name in ("MUSIC.SL", "PSGAKM.BIN", "BGM.AKM", "SE.AKX", "ARKOS.TXT"):   # (named here)
            self.assertIn(name, on_disk)
        for name in dist.X1_SAMPLE_DATA:                        # MUSIC.SL's files, as they are
            self.assertEqual(files[f"SLANGIDE/{name}"], (ROOT / "samples-x1" / name).read_bytes(), name)
        for name in on_disk:
            self.assertEqual(disk.read_file("SLANGIDE", name), files[f"SLANGIDE/{name}"], name)
        self.assertEqual(disk.read_file(None, "EMM.COM"), b"\xC9" * 405)
        self.assertEqual(sorted(n for n, _, _ in disk.listing()), sorted(["SLANGIDE"] + list(dist.X1_D88_SYSTEM)))
        folder_start = disk.find(None, "SLANGIDE", folder=True)[3]
        self.assertEqual(len(disk.chain(folder_start)) * 32, dist.X1_D88_FOLDER_ENTRIES)
        with self.assertRaisesRegex(dist.DistError, "the system disk: no SC.COM"):
            self.gather(self.make_disk(root_files=[f for f in self.keep if f[0] != "SC.COM"]))

    def test_slang_d88(self):
        """The command-line compiler's disk: the same system files, \\SLANGIDE
        without the IDE, every sample but X1_CLI_D88_LEFT_OUT (which
        manual-x1 names), X1_CLI_D88_ROOM free."""
        import d88
        files = self.gather()
        disk = d88.Disk(files["SLANG.D88"])
        self.assertEqual(sorted(n for n, _, _ in disk.listing()), sorted(["SLANGIDE"] + list(dist.X1_D88_SYSTEM)))
        self.assertEqual(disk.read_file(None, "EMM.COM"), b"\xC9" * 405)
        samples = sorted(p.name for p in (ROOT / "samples-x1").glob("*.SL"))
        on_disk = [n for n, _, _ in disk.listing("SLANGIDE")]
        self.assertEqual(sorted(on_disk), sorted(["SLANG.COM", "SLANG.DAT"] + sorted(build_tool().X1_SHIPPED)
                                                 + [n for n in samples if n not in dist.X1_CLI_D88_LEFT_OUT]
                                                 + list(dist.X1_SAMPLE_DATA)))
        for name in dist.X1_CLI_D88_LEFT_OUT:
            self.assertIn(name, samples)
        for name in on_disk:
            self.assertEqual(disk.read_file("SLANGIDE", name), files[f"SLANGIDE/{name}"], name)
        folder_start = disk.find(None, "SLANGIDE", folder=True)[3]
        self.assertEqual(len(disk.chain(folder_start)) * 32, dist.X1_D88_FOLDER_ENTRIES)
        self.assertGreaterEqual(len(disk.free()) * d88.CLUSTER * d88.SECTOR, dist.X1_CLI_D88_ROOM)
        ide = [n for n, _, _ in d88.Disk(files["SLANGIDE.D88"]).listing("SLANGIDE")]
        self.assertNotIn("SLANG.COM", ide)
        self.assertNotIn("SLANG.DAT", ide)
        self.assertNotIn("SLANGIDE.COM", on_disk)
        readme = files["README.md"].decode("utf-8")                 # the samples left out: named
        for name in dist.X1_CLI_D88_LEFT_OUT:
            self.assertIn(f"`{name}`", readme.split("SLANG.D88", 1)[1], name)

    def test_stops_on_samples_files(self):
        # samples-x1/ in a copy of the tree: MUSIC.SL's file missing, or a
        # file that is neither a sample nor read by one
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for name in ("dist", "manual", "manual-x1", "samples-x1"):
                shutil.copytree(ROOT / name, root / name)
            shutil.copy(ROOT / "LICENSE", root / "LICENSE")
            gather = lambda: dist.gather_x1(root, self.com, self.dat, self.cli, self.include, self.version,
                                            self.system, self.make_vhd, WHEN)
            gather()
            (root / "samples-x1/SE.AKX").unlink()
            with self.assertRaisesRegex(dist.DistError, r"samples-x1/SE\.AKX: missing"):
                gather()
            shutil.copy(ROOT / "samples-x1/SE.AKX", root / "samples-x1/SE.AKX")
            for stray in ("TUNE.DAT", "SLANGIDE.DAT", "GRAPH.LIB"):         # (also a name the
                (root / "samples-x1" / stray).write_bytes(b"\0")         #  package has itself)
                with self.assertRaisesRegex(dist.DistError, rf"samples-x1/{re.escape(stray)}: not a sample"):
                    gather()
                (root / "samples-x1" / stray).unlink()

    def test_the_d88_holds_its_samples_or_stops(self):
        import d88
        others = [f for f in self.keep if f[0] != "LD.BIN"]
        free = len(d88.Disk(self.make_disk(root_files=others)).free())
        filler = ("LD.BIN", bytes(1024 * (free - 280)))         # a kept file: leaves less than the folder needs
        with self.assertRaisesRegex(dist.DistError, "SLANGIDE.D88: not enough room"):
            self.gather(self.make_disk(root_files=[filler] + [f for f in self.keep if f[0] != "LD.BIN"]))
        # SLANG.D88: what it has fits, but less than X1_CLI_D88_ROOM is left (SLANGIDE.D88 still fits)
        files = self.gather()
        cli_free = len(d88.Disk(files["SLANG.D88"]).free())
        room = dist.X1_CLI_D88_ROOM // (d88.CLUSTER * d88.SECTOR)
        more = cli_free - room + 1
        self.assertGreaterEqual(len(d88.Disk(files["SLANGIDE.D88"]).free()), more)
        ld = ("LD.BIN", bytes(300 + d88.CLUSTER * d88.SECTOR * more))       # (300: LD.BIN's one cluster)
        with self.assertRaisesRegex(dist.DistError, "SLANG.D88: .* less than X1_CLI_D88_ROOM"):
            self.gather(self.make_disk(root_files=[ld] + [f for f in self.keep if f[0] != "LD.BIN"]))

    def test_ldsys(self):
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            (work / "ldsys.d88").write_bytes(self.system)
            with zipfile.ZipFile(work / "ldsys_164.zip", "w") as package:
                package.writestr("ldsys.d88", self.system)
            for given in ("ldsys.d88", "ldsys_164.zip"):
                self.assertEqual(dist.ldsys(work / given), self.system, given)
            changed = bytearray(self.system)
            changed[0x1000] ^= 1
            (work / "ldsys.d88").write_bytes(changed)
            with zipfile.ZipFile(work / "ldsys_164.zip", "w") as package:
                package.writestr("ldsys.d88", bytes(changed))
            for given in ("ldsys.d88", "ldsys_164.zip"):
                with self.subTest(given), self.assertRaisesRegex(dist.DistError, "SHA-256"):
                    dist.ldsys(work / given)
            with self.assertRaises(dist.DistError):
                dist.ldsys(work / "none.d88")

    def test_version_and_notices(self):
        with self.assertRaisesRegex(dist.DistError, "not of version"):
            dist.gather_x1(ROOT, self.com, self.dat[:4] + b"9.9.9\0\0\0" + self.dat[12:], self.cli, self.include,
                           self.version, self.system, self.make_vhd, WHEN)
        old = dict(self.cli, dat=self.cli["dat"][:4] + b"9.9.9\0\0\0" + self.cli["dat"][12:])
        with self.assertRaisesRegex(dist.DistError, "SLANG.DAT is not of version"):
            dist.gather_x1(ROOT, self.com, self.dat, old, self.include,
                           self.version, self.system, self.make_vhd, WHEN)
        files = self.gather()
        for name in (ROOT / "dist/x1/notices.txt").read_text().split():
            self.assertIn(name, files)
            self.assertIn(name, files["README.md"].decode("utf-8"), name)
            self.assertIn(name, files["THIRD_PARTY_NOTICES.md"].decode("utf-8"), name)

    def test_ldhdd_vhd(self):
        """The fake ldhdd.py records its calls: new with the size and the
        system disk, then add with the system's root files and the folder."""
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            fake = work / "ldhdd.py"
            log = work / "log.txt"
            fake.write_text("import pathlib, sys\n"
                            f"log = pathlib.Path({str(log)!r})\n"
                            "args = sys.argv[1:]\n"
                            "if args[0] == 'new':\n"
                            f"    pathlib.Path(args[1]).write_bytes(pathlib.Path({str(work / 'fat16.img')!r}).read_bytes())\n"
                            "    log.write_text(' '.join([args[0], args[3], pathlib.Path(args[5]).name]) + '\\n')\n"
                            "else:\n"
                            "    names = []\n"
                            "    for a in args[3:]:\n"
                            "        p = pathlib.Path(a)\n"
                            "        tag = lambda f: f'{f.name}:{sum(f.read_bytes())}'\n"
                            "        names += [p.name + '/' + tag(c) for c in sorted(p.iterdir())] if p.is_dir() else [tag(p)]\n"
                            f"    pathlib.Path({str(work / 'added.txt')!r}).write_text(' '.join(names))\n"
                            "    log.write_text(log.read_text() + args[0] + ' ' + args[1] + '\\n')\n")
            (work / "fat16.img").write_bytes(make_fat16(chain=(2,)))
            vhd = dist.ldhdd_vhd(fake, self.system, WHEN)({"SLANGIDE.COM": b"c", "A.SL": b"a"})
            self.assertEqual(log.read_text(), f"new {dist.VHD_SIZE} ldsys.d88\nadd --no-backup\n")
            import d88
            disk = d88.Disk(self.system)                                     # the VHD: every root file
            root = " ".join(f"{n}:{sum(disk.read_file(None, n))}" for n, _, _ in sorted(disk.listing()))
            self.assertEqual((work / "added.txt").read_text(),               # (name:sum of the bytes staged)
                             f"{root} SLANGIDE/A.SL:{ord('a')} SLANGIDE/SLANGIDE.COM:{ord('c')}")
            self.assertEqual(vhd, dist.grow_folder(make_fat16(chain=(2,)), "SLANGIDE", dist.VHD_FOLDER_CLUSTERS))
            self.assertNotEqual(vhd, make_fat16(chain=(2,)))
            fake.write_text("import sys\nprint('no room', file=sys.stderr)\nsys.exit(1)\n")
            with self.assertRaisesRegex(dist.DistError, "ldhdd.py new: no room"):
                dist.ldhdd_vhd(fake, self.system, WHEN)({"A.SL": b"a"})

    def test_grow_folder(self):
        image = make_fat16(chain=(2,))
        grown = dist.grow_folder(image, "SLANGIDE", 4)
        self.assertEqual(len(grown), len(image))
        self.assertEqual(dist.grow_folder(grown, "SLANGIDE", 4), grown)
        fats = [512 * (2 + k * 32) for k in range(2)]
        self.assertEqual(grown[fats[0]:fats[0] + 512 * 32], grown[fats[1]:fats[1] + 512 * 32])
        chain, n = [], 2
        while n < 0xFFF8:
            chain.append(n)
            n = struct.unpack_from("<H", grown, fats[0] + 2 * n)[0]
        self.assertEqual(len(chain), 4)
        clusters = 512 * (2 + 64 + 32)
        self.assertEqual(grown[clusters:clusters + 2048], b"\xEE" * 2048)      # the folder's own: kept
        for c in chain[1:]:
            self.assertEqual(grown[clusters + (c - 2) * 2048:clusters + (c - 1) * 2048], bytes(2048), c)
        longer = dist.grow_folder(make_fat16(chain=(2, 3, 4, 5, 6)), "SLANGIDE", 4)
        self.assertEqual(longer, make_fat16(chain=(2, 3, 4, 5, 6)))          # long enough: as it was
        for what, image in (("no folder", make_fat16(folder=None)), ("no MBR", bytes(4096)),
                            ("a loop", fat16_link(make_fat16(chain=(2, 3)), 3, 2)),
                            ("out of range", fat16_link(make_fat16(chain=(2,)), 2, 0x7000))):
            with self.subTest(what), self.assertRaises(dist.DistError):
                dist.grow_folder(image, "SLANGIDE", 4)
        with self.assertRaisesRegex(dist.DistError, "no room"):
            dist.grow_folder(make_fat16(size=512 * (2 + 64 + 32) + 2048 * 2), "SLANGIDE", 4)
        # a fixed VHD: the partition, then the 512-byte footer; a full volume
        # stops, and nothing past the partition is a cluster
        small = make_fat16(size=512 * (2 + 64 + 32) + 2048 * 2)
        footer = b"conectix" + bytes(504)
        with self.assertRaisesRegex(dist.DistError, "no room"):
            dist.grow_folder(small + footer + bytes(2048 * 4), "SLANGIDE", 4)
        room = make_fat16(size=512 * (2 + 64 + 32) + 2048 * 4)
        grown = dist.grow_folder(room + footer, "SLANGIDE", 4)
        self.assertEqual(grown[-512:], footer)
        bad = bytearray(room + footer)
        struct.pack_into("<I", bad, 0x1CA, len(bad) // 512 - 1)          # the partition over the footer
        with self.assertRaisesRegex(dist.DistError, "within the disk"):
            dist.grow_folder(bytes(bad), "SLANGIDE", 4)
        with self.assertRaisesRegex(dist.DistError, "chain is broken"):       # the folder at cluster 1
            dist.grow_folder(make_fat16(chain=(1,)), "SLANGIDE", 4)
        differ = bytearray(make_fat16(chain=(2,)))
        struct.pack_into("<H", differ, 512 * (2 + 32) + 2 * 3, 0xFFFF)          # cluster 3: used in FAT 2 only
        with self.assertRaisesRegex(dist.DistError, "two FATs differ"):
            dist.grow_folder(bytes(differ), "SLANGIDE", 4)
        hidden = bytearray(make_fat16(chain=(2,)))
        root = 512 * (2 + 64)
        hidden[root + 32:root + 64] = hidden[root:root + 32]                  # after the end marker:
        hidden[root:root + 32] = bytes(32)                                     #  LSX does not see it
        with self.assertRaisesRegex(dist.DistError, "no folder"):
            dist.grow_folder(bytes(hidden), "SLANGIDE", 4)

    def test_the_package(self):
        with tempfile.TemporaryDirectory() as work:
            x1 = {"com": self.com, "dat": self.dat, "cli": self.cli, "include": self.include, "system": self.system,
                  "make_vhd": self.make_vhd}
            first = dist.make(ROOT, Path(work) / "a", None, WHEN, x1=x1)
            second = dist.make(ROOT, Path(work) / "b", None, WHEN, x1=x1)
            self.assertEqual(first.name, f"SLANGIDE-X1-{self.version}.zip")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as package:
                self.assertIn(f"SLANGIDE-X1-{self.version}/SLANGIDE/SLANGIDE.COM", package.namelist())


class MSXPackage(unittest.TestCase):
    """tools/dist.py's MSX package (gather_msx, make with msx): SLANG.COM and
    SLANG.DAT as tests/msx/harness_msxcli.py builds them (skipped with an
    older runtime), the rest from a copy of the tree, so each broken copy
    needs no new build."""

    @classmethod
    def setUpClass(cls):
        from msx.harness_msxcli import setup as setup_msx
        state = setup_msx()
        cls.com, cls.dat = state["com"], state["dat"]
        cls.version = dist.version(ROOT)

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="dist-msx-"))
        self.addCleanup(shutil.rmtree, self.temp)
        self.root = self.temp / "tree"
        for name in ("dist", "manual", "manual-msx", "samples-msx"):
            shutil.copytree(ROOT / name, self.root / name)
        shutil.copy(ROOT / "LICENSE", self.root / "LICENSE")

    def gather(self, com=None, dat=None):
        return dist.gather_msx(self.root, self.com if com is None else com,
                               self.dat if dat is None else dat, self.version)

    def stops(self, pattern, **kw):
        with self.assertRaisesRegex(dist.DistError, pattern):
            self.gather(**kw)

    def test_contents(self):
        files = self.gather()
        samples = sorted(p.name for p in (ROOT / "samples-msx").iterdir() if p.name != "README.md")
        top = ["CHANGES.md", "README.md", "SAMPLES.md", "THIRD_PARTY_NOTICES.md"] + sorted(dist.MSX_LICENSES)
        folder = ["SLANG.COM", "SLANG.DAT"] + samples
        manual = [f"manual/{m}.md" for m in MANUAL] + [f"manual/images/{i}" for i in IMAGES]
        self.assertEqual(sorted(files), sorted(top + [f"SLANGIDE/{n}" for n in folder] + manual))
        for name in ("MSXGRP.LIB", "PIC.SC5", "DEMO.BAT", "MSX2VDP.SL"):      # (named here)
            self.assertIn(name, samples)
        self.assertEqual(files["README.md"], (ROOT / "manual-msx/README.md").read_bytes())
        self.assertEqual(files["SAMPLES.md"], (ROOT / "samples-msx/README.md").read_bytes())
        self.assertEqual(files["THIRD_PARTY_NOTICES.md"], (ROOT / "dist/msx/THIRD_PARTY_NOTICES.md").read_bytes())
        self.assertEqual(files["SLANGIDE/SLANG.COM"], self.com)
        self.assertEqual(files["SLANGIDE/SLANG.DAT"], self.dat)
        for name in samples:
            self.assertEqual(files[f"SLANGIDE/{name}"], (ROOT / "samples-msx" / name).read_bytes(), name)

    def test_stops_on_samples_files(self):
        samples = self.root / "samples-msx"
        self.gather()
        for name, pattern in (("MSXGRP.LIB", r"samples-msx/MSXGRP\.LIB: missing \(MSXSPDR2\.SL's #INCLUDE\)"),
                              ("PIC.SC5", r"samples-msx/PIC\.SC5: missing \(a sample's data\)")):
            (samples / name).unlink()
            self.stops(pattern)
            shutil.copy(ROOT / "samples-msx" / name, samples / name)
            self.gather()
        for stray, pattern in (("TUNE.DAT", "not a sample, nor read by one"),
                               ("SLANG.DAT", "not a sample, nor read by one"),
                               ("MSXSPDRV2.SL", "not a name for the MSX folder"),
                               ("Demo2.BAT", "not a name for the MSX folder"),
                               ("SLANG.COM", "not a sample, nor read by one")):
            (samples / stray).write_bytes(b"\0")
            self.stops(rf"samples-msx/{re.escape(stray)}: {pattern}")
            (samples / stray).unlink()
        self.gather()

    def test_version(self):
        mark = self.version.encode()[:8].ljust(8, b"\0")
        self.stops("SLANG.DAT is not of version", dat=self.dat[:4] + b"9.9.9\0\0\0" + self.dat[12:])
        self.stops(r"SLANG\.DAT: not a SLANG\.DAT \(its header is not SLD1\)", dat=b"SLX1" + self.dat[4:])
        self.stops("SLANG.COM is not of version", com=self.com.replace(mark, b"9.9.9\0\0\0"))
        self.stops("SLANG.COM is not of version", com=self.com + mark)

    def test_stops_on_documents(self):
        for path, name in (("manual-msx/README.md", "manual-msx/README.md"),
                           ("samples-msx/README.md", "samples-msx/README.md")):
            text = (ROOT / path).read_text(encoding="utf-8")
            (self.root / path).write_text(text + "\n[x](../docs/msx.md)\n", encoding="utf-8")
            self.stops(rf"{re.escape(name)}: links into the repository \(\.\./docs/msx\.md\)")
            shutil.copy(ROOT / path, self.root / path)
        self.gather()
        text = (ROOT / "manual-msx/README.md").read_text(encoding="utf-8")
        (self.root / "manual-msx/README.md").write_text(text.replace("LICENSE-APACHE-2.0.txt", "the Apache file"),
                                                        encoding="utf-8")
        self.stops(r"README\.md does not name LICENSE-APACHE-2\.0\.txt")
        shutil.copy(ROOT / "manual-msx/README.md", self.root / "manual-msx/README.md")
        changes = (ROOT / "dist/CHANGES.md").read_text(encoding="utf-8")
        (self.root / "dist/CHANGES.md").write_text(changes.replace(f"## {self.version}\n", "## 0.0.0\n"),
                                                   encoding="utf-8")
        self.stops(rf"dist/CHANGES\.md: no section ## {re.escape(self.version)}")

    def test_the_package(self):
        (self.root / "src").mkdir()
        shutil.copy(ROOT / "src/version.inc", self.root / "src/version.inc")
        msx = {"com": self.com, "dat": self.dat}
        first = dist.make(self.root, self.temp / "a", None, WHEN, msx=msx)
        second = dist.make(self.root, self.temp / "b", None, WHEN, msx=msx)
        self.assertEqual(first.name, f"SLANGIDE-MSX-{self.version}.zip")
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(first) as package:
            names = package.namelist()
        self.assertIn(f"SLANGIDE-MSX-{self.version}/SLANGIDE/SLANG.COM", names)
        self.assertIn(f"SLANGIDE-MSX-{self.version}/README.md", names)
        sums = (self.temp / "a" / f"SLANGIDE-MSX-{self.version}.sha256").read_text(encoding="utf-8").splitlines()
        self.assertEqual(sums[0], f"{hashlib.sha256(first.read_bytes()).hexdigest()}  {first.name}")
        self.assertEqual(len(sums), 1 + len(names))


class MSXNotices(unittest.TestCase):
    """The MSX's notices (dist/msx/) name the runtime's MSX parts by others,
    as SLANG-compiler's LICENSE (dist/LICENSE-SLANG.txt) has them."""

    def test_the_runtimes_msx_parts(self):
        slang = (ROOT / "dist/LICENSE-SLANG.txt").read_text(encoding="utf-8")
        notices = (ROOT / "dist/msx/THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for words in ("Copyright (c) 2023 t.hara", "Copyright (c) 2021 aburi6800", "GORRY",
                      "https://github.com/aburi6800/msx-PSGSoundDriver", "https://github.com/uniabis/lzee",
                      "https://github.com/hra1129/msx_documents/tree/main/vdp/sprite_sample"):
            self.assertIn(words, slang)
            self.assertIn(words, notices)
        for word in ("GRAPH", "MAGIC", "LSX-Dodgers", "LD-hdd", "Arkos"):
            self.assertNotIn(word, notices)


class MZ2500Package(unittest.TestCase):
    """tools/dist.py's MZ-2500 package (gather_mz2500, make with mz2500).
    These tests use stand-ins for slc and for the D88, because building slc
    needs slash and making the D88 needs mzd88; MZ2500Tools tests those two
    when they are there. The rest comes from a copy of the tree, so each
    broken copy needs no new build."""

    SLC = b"\xC3" + bytes(dist.MZ_SLC_SIZE - 1)

    @staticmethod
    def make_d88(folder):
        return b"D88:" + ",".join(sorted(folder)).encode()

    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="dist-mz-"))
        self.addCleanup(shutil.rmtree, self.temp)
        self.root = self.temp / "tree"
        for name in ("dist", "manual", "manual-mz2500", "samples-mz2500"):
            shutil.copytree(ROOT / name, self.root / name)
        shutil.copy(ROOT / "LICENSE", self.root / "LICENSE")
        self.version = dist.version(ROOT)

    def gather(self, slc=None):
        return dist.gather_mz2500(self.root, self.SLC if slc is None else slc, self.version, self.make_d88)

    def stops(self, pattern, **kw):
        with self.assertRaisesRegex(dist.DistError, pattern):
            self.gather(**kw)

    def test_contents(self):
        files = self.gather()
        samples = sorted(p.name for p in (ROOT / "samples-mz2500").iterdir() if p.name != "README.md")
        top = ["CHANGES.md", "README.md", "SAMPLES.md", "THIRD_PARTY_NOTICES.md", dist.MZ_D88] + sorted(dist.MZ_LICENSES)
        folder = ["slc"] + samples
        manual = [f"manual/{m}.md" for m in MANUAL] + [f"manual/images/{i}" for i in IMAGES]
        self.assertEqual(sorted(files), sorted(top + [f"SLANGIDE/{n}" for n in folder] + manual))
        for name in ("HELLO.SL", "MZCHECK.SL", "MZMOD.SL", "MZIOCS.LIB", "NOTICE.TXT"):      # (named here)
            self.assertIn(name, samples)
        self.assertEqual(files["README.md"], (ROOT / "manual-mz2500/README.md").read_bytes())
        self.assertEqual(files["SAMPLES.md"], (ROOT / "samples-mz2500/README.md").read_bytes())
        self.assertEqual(files["THIRD_PARTY_NOTICES.md"], (ROOT / "dist/mz2500/THIRD_PARTY_NOTICES.md").read_bytes())
        self.assertEqual(files["LICENSE-slash.txt"], (ROOT / "dist/LICENSE-slash.txt").read_bytes())
        self.assertEqual(files["SLANGIDE/slc"], self.SLC)
        self.assertEqual(files[dist.MZ_D88], self.make_d88(dict.fromkeys(folder)))
        for name in samples:
            self.assertEqual(files[f"SLANGIDE/{name}"], (ROOT / "samples-mz2500" / name).read_bytes(), name)

    def test_stops_on_samples_files(self):
        samples = self.root / "samples-mz2500"
        self.gather()
        for name, pattern in (("MZIOCS.LIB", r"samples-mz2500/MZIOCS\.LIB: missing \(MZ\w+\.\w+'s #INCLUDE\)"),
                              ("NOTICE.TXT", r"samples-mz2500/NOTICE\.TXT: missing \(the libraries' notice\)")):
            (samples / name).unlink()
            self.stops(pattern)
            shutil.copy(ROOT / "samples-mz2500" / name, samples / name)
            self.gather()
        for stray, pattern in (("MZMOD.OBJ", "not a sample, nor read by one"),
                               ("MZMOD.M00", "not a sample, nor read by one"),
                               ("slc", "not a sample, nor read by one"),
                               ("Hello.SL", "not a name for the MZ-2500 disk"),
                               ("MZGRAPHICSTEST.SL", "not a name for the MZ-2500 disk")):
            (samples / stray).write_bytes(b"\0")
            self.stops(rf"samples-mz2500/{re.escape(stray)}: {pattern}")
            (samples / stray).unlink()
        self.gather()

    def test_slc(self):
        self.stops("slc: not a slash4000 slc", slc=self.SLC[:-1])
        self.stops("slc: not a slash4000 slc", slc=b"\0" + self.SLC[1:])

    def test_stops_on_documents(self):
        for path in ("manual-mz2500/README.md", "samples-mz2500/README.md"):
            text = (ROOT / path).read_text(encoding="utf-8")
            (self.root / path).write_text(text + "\n[x](../docs/mz2500.md)\n", encoding="utf-8")
            self.stops(rf"{re.escape(path)}: links into the repository \(\.\./docs/mz2500\.md\)")
            shutil.copy(ROOT / path, self.root / path)
        self.gather()
        text = (ROOT / "manual-mz2500/README.md").read_text(encoding="utf-8")
        (self.root / "manual-mz2500/README.md").write_text(text.replace("LICENSE-slash.txt", "slash's licence"),
                                                           encoding="utf-8")
        self.stops(r"README\.md does not name LICENSE-slash\.txt")
        shutil.copy(ROOT / "manual-mz2500/README.md", self.root / "manual-mz2500/README.md")
        (self.root / "dist/LICENSE-slash.txt").unlink()
        self.stops(r"missing: .*dist/LICENSE-slash\.txt")
        shutil.copy(ROOT / "dist/LICENSE-slash.txt", self.root / "dist/LICENSE-slash.txt")
        changes = (ROOT / "dist/CHANGES.md").read_text(encoding="utf-8")
        (self.root / "dist/CHANGES.md").write_text(changes.replace(f"## {self.version}\n", "## 0.0.0\n"),
                                                   encoding="utf-8")
        self.stops(rf"dist/CHANGES\.md: no section ## {re.escape(self.version)}")

    def test_the_package(self):
        (self.root / "src").mkdir()
        shutil.copy(ROOT / "src/version.inc", self.root / "src/version.inc")
        mz2500 = {"slc": self.SLC, "make_d88": self.make_d88}
        first = dist.make(self.root, self.temp / "a", None, WHEN, mz2500=mz2500)
        second = dist.make(self.root, self.temp / "b", None, WHEN, mz2500=mz2500)
        self.assertEqual(first.name, f"SLANGIDE-MZ2500-{self.version}.zip")
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(first) as package:
            names = package.namelist()
        for name in ("SLANGIDE/slc", "README.md", dist.MZ_D88, "LICENSE-slash.txt"):
            self.assertIn(f"SLANGIDE-MZ2500-{self.version}/{name}", names)
        sums = (self.temp / "a" / f"SLANGIDE-MZ2500-{self.version}.sha256").read_text(encoding="utf-8").splitlines()
        self.assertEqual(sums[0], f"{hashlib.sha256(first.read_bytes()).hexdigest()}  {first.name}")
        self.assertEqual(len(sums), 1 + len(names))


SLASH_HOME = os.environ.get("SLASH_HOME")
MZD88 = os.environ.get("MZD88")


class MZ2500Tools(unittest.TestCase):
    """What the MZ-2500 package is made with: slash (SLASH_HOME) and mzd88
    (MZD88, the path of mz2500-tools' mzd88); the tests that need them are
    skipped without them."""

    def test_mz_date(self):
        self.assertEqual(dist.mz_date(WHEN), "2025-11-13 11:13")           # (02:13 UTC)
        self.assertEqual(dist.mz_date(1797951600), "2026-12-23 00:00")     # (15:00 UTC the day before)

    def test_notices(self):
        notices = (ROOT / "dist/mz2500/THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        slash = (ROOT / "dist/LICENSE-slash.txt").read_text(encoding="utf-8")
        library = (ROOT / "samples-mz2500/NOTICE.TXT").read_text(encoding="utf-8")
        slang = (ROOT / "dist/LICENSE-SLANG.txt").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2026 issaUt", slash)
        self.assertIn("Copyright (c) 2026 issaUt", library)
        self.assertIn("Copyright (c) 2026 issaUt", notices)
        for line in ("Copyright (c) 2022-2026 H.O SOFT / OGINO Hiroshi and contributors",):
            self.assertIn(line, library)
            self.assertIn(line, slang)
            self.assertIn(line, notices)
        for name in ("MZ_GUARD.INC", "NOTICE.TXT", "LICENSE-slash.txt", "MZIOCS.LIB"):
            self.assertIn(name, notices)
        for word in ("GRAPH_LIB", "LSX-Dodgers", "LD-hdd", "Arkos", "t.hara"):
            self.assertNotIn(word, notices)

    def test_check_mzd88(self):
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaisesRegex(dist.DistError, "needs --mzd88"):
                dist.check_mzd88(None)
            with self.assertRaisesRegex(dist.DistError, "needs --mzd88"):
                dist.check_mzd88(Path(work) / "none")
            old = Path(work) / "old"
            old.write_text("#!/bin/sh\necho 'usage: mzd88 -add IMAGE.d88 SOURCE... [--name NAME]'\n")
            old.chmod(0o755)
            with self.assertRaisesRegex(dist.DistError, "takes no --date"):
                dist.check_mzd88(old)
            new = Path(work) / "new"
            new.write_text("#!/bin/sh\necho 'usage: mzd88 -add IMAGE.d88 SOURCE... [--date DATE]'\n")
            new.chmod(0o755)
            dist.check_mzd88(new)
            here = os.getcwd()
            self.addCleanup(os.chdir, here)
            os.chdir(work)
            dist.check_mzd88(Path("./new"))         # (in this folder, not one on PATH)
            os.chdir(here)

    def test_check_slash_refuses(self):
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaisesRegex(dist.DistError, "needs --slash or SLASH_HOME"):
                dist.check_slash(None, ROOT)
            guard = Path(work) / "src/sdk/native/MZ_GUARD.INC"
            guard.parent.mkdir(parents=True)
            guard.write_text("; another guard\n")
            with self.assertRaisesRegex(dist.DistError, "not slash v0.31's MZ_GUARD.INC"):
                dist.check_slash(Path(work), ROOT)

    def test_main_checks_before_building(self):
        with tempfile.TemporaryDirectory() as work, \
                mock.patch.object(dist.subprocess, "run", side_effect=AssertionError("built")):
            with self.assertRaisesRegex(SystemExit, "not slash v0.31's MZ_GUARD.INC"):
                dist.main(["--host", "mz2500", "--slash", work, "--output", work])

    @unittest.skipUnless(SLASH_HOME, "SLASH_HOME is not set")
    def test_main_relative_paths(self):
        """--slash and --mzd88 relative to the caller's folder reach the build
        (which runs in ROOT) and mzd88 as the same files."""
        work = Path(tempfile.mkdtemp(prefix="dist-mz-paths-")).resolve()
        self.addCleanup(shutil.rmtree, work)
        slash = work / "slash"
        shutil.copytree(Path(SLASH_HOME) / "src/sdk/native", slash / "src/sdk/native")
        shutil.copy(Path(SLASH_HOME) / "LICENSE", slash / "LICENSE")
        mzd88 = work / "mzd88"
        mzd88.write_text("#!/bin/sh\necho 'usage: mzd88 -add IMAGE.d88 SOURCE... [--date DATE]'\n")
        mzd88.chmod(0o755)
        calls = []

        def run(command, **kw):
            calls.append((command, kw))
            if command[0] == "git":
                return subprocess.CompletedProcess(command, 0, "", "")
            if command[0] == str(mzd88):
                return subprocess.CompletedProcess(command, 0, "usage: [--date DATE]", "")
            raise RuntimeError("built")
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(work)
        with mock.patch.object(dist.subprocess, "run", side_effect=run), \
                self.assertRaisesRegex(RuntimeError, "built"):
            dist.main(["--host", "mz2500", "--slash", "slash", "--mzd88", "./mzd88",
                       "--output", str(work / "out"), "--allow-dirty"])
        os.chdir(here)
        build, kw = calls[-1]
        self.assertIn("build_mz2500.py", build[2])
        self.assertEqual(build[build.index("--slash") + 1], str(slash))
        self.assertEqual(kw.get("cwd"), ROOT)
        self.assertIn([str(mzd88)], [c for c, _ in calls])

    @unittest.skipUnless(SLASH_HOME, "SLASH_HOME is not set")
    def test_slash_home(self):
        slash = Path(SLASH_HOME)
        self.assertEqual((slash / "LICENSE").read_bytes(), (ROOT / "dist/LICENSE-slash.txt").read_bytes())
        dist.check_slash(slash, ROOT)
        bad = Path(tempfile.mkdtemp(prefix="slash-"))
        self.addCleanup(shutil.rmtree, bad)
        shutil.copytree(slash / "src/sdk/native", bad / "src/sdk/native")
        (bad / "LICENSE").write_text("MIT License\n\nCopyright (c) someone else\n")
        with self.assertRaisesRegex(dist.DistError, "not dist/LICENSE-slash.txt"):
            dist.check_slash(bad, ROOT)

    @unittest.skipUnless(MZD88, "MZD88 is not set")
    def test_mzd88_d88(self):
        dist.check_mzd88(Path(MZD88))
        folder = {"slc": MZ2500Package.SLC, "HELLO.SL": (ROOT / "samples-mz2500/HELLO.SL").read_bytes(),
                  "NOTICE.TXT": (ROOT / "samples-mz2500/NOTICE.TXT").read_bytes()}
        make = dist.mzd88_d88(Path(MZD88), WHEN)
        with mock.patch.dict(os.environ, {"TZ": "UTC"}):
            first = make(folder)
        with mock.patch.dict(os.environ, {"TZ": "Asia/Tokyo"}):
            second = make(folder)
        self.assertEqual(first, second)
        with tempfile.TemporaryDirectory() as work:
            image = Path(work) / "a.d88"
            image.write_bytes(first)
            listing = subprocess.run([MZD88, "-list", str(image)], capture_output=True, text=True,
                                     check=True).stdout.splitlines()
            rows = [line.split() for line in listing[1:]]
            self.assertEqual([r[2] for r in rows], ["slc", "HELLO.SL", "NOTICE.TXT"])
            self.assertEqual(rows[0][1:4] + rows[0][5:7], ["OBJ", "slc", str(dist.MZ_SLC_SIZE), "4000", "4000"])
            self.assertEqual({r[1] for r in rows[1:]}, {"BSD"})
            self.assertEqual({" ".join(r[-2:]) for r in rows}, {"25-11-13 11:13"})
            extracted = Path(work) / "HELLO.SL"
            subprocess.run([MZD88, "-extract", str(image), "HELLO.SL", str(extracted)], capture_output=True,
                           check=True)
            self.assertEqual(extracted.read_bytes(), folder["HELLO.SL"])


def make_fat16(folder="SLANGIDE", chain=(2,), size=2 * 1024 * 1024):
    """A raw disk: an MBR whose first partition (from sector 1) is FAT16 (512-byte
    sectors, 4 per cluster, two FATs of 32 sectors, a root of 512) with the
    folder in the root on the clusters chain (None: no folder)."""
    data = bytearray(size)
    struct.pack_into("<II", data, 0x1C6, 1, size // 512 - 1)
    data[510:512] = b"\x55\xAA"
    b = 512
    struct.pack_into("<HBHBHHBH", data, b + 11, 512, 4, 1, 2, 512, 0, 0xF8, 32)
    struct.pack_into("<I", data, b + 32, size // 512 - 1)
    data[b + 54:b + 62] = b"FAT16   "
    fats = [b + 512 * (1 + k * 32) for k in range(2)]
    for at in fats:
        struct.pack_into("<HH", data, at, 0xFFF8, 0xFFFF)
        for a, n in zip(chain, list(chain[1:]) + [0xFFFF]):
            struct.pack_into("<H", data, at + 2 * a, n)
    root = b + 512 * (1 + 64)
    if folder:
        data[root:root + 11] = folder.ljust(11).encode()
        data[root + 11] = 0x10
        struct.pack_into("<H", data, root + 26, chain[0])
    clusters = root + 512 * 32
    for c in chain:                                      # (the folder's entries: some bytes)
        data[clusters + (c - 2) * 2048:clusters + (c - 1) * 2048] = b"\xEE" * 2048
    for c in range(10, 14):                              # (old bytes in free clusters)
        if clusters + (c - 1) * 2048 <= size:
            data[clusters + (c - 2) * 2048:clusters + (c - 1) * 2048] = b"\x55" * 2048
    return bytes(data)


def fat16_link(image, a, b):
    """image with cluster a's entry b in both FATs (make_fat16's)."""
    data = bytearray(image)
    for k in range(2):
        struct.pack_into("<H", data, 512 * (2 + k * 32) + 2 * a, b)
    return bytes(data)


def libpack_runtime():
    import libpack
    return libpack.runtime_dir()


def build_tool():
    import build
    return build


if __name__ == "__main__":
    unittest.main()
