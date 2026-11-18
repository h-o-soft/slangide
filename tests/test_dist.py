"""Tests for the release package (tools/dist.py).

The package is made from a copy of the tree (dist/, LICENSE, src/version.inc,
samples/, manual/) and the NEX the harness built, so each broken copy below
needs no new build. The slang tree is the one the runtime comes from.
"""
import hashlib
import io
from pathlib import Path
import re
import shutil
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
SAMPLES = ["BANKS", "CATCH", "FMANDEL", "FURUI", "HELLO", "MODULE", "MUSIC", "PICTURE",
           "RAINBOW", "REACT", "SOUND", "SPRITES", "STARS", "TILES", "TONE"]
DATA = ["ARKOS.TXT", "BGM.AKM", "BLOCK.NXP", "BLOCK.TIL", "PSGAKM.BIN", "SE.AKX",
        "SPR.SPR", "ZXNEXT.NXI", "ZXNEXT.NXP"]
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
        cases = [("## What it is\n", "## What it is\n\n## Extra\n", "headings"),
                 ("| EXTEND S | Save |\n", "", "tables"),
                 ("  FOR I = 1 TO 9\n", "  FOR I = 1 TO 8\n", "code"),
                 ("is in [samples.md](samples.md).", "is in [language.md](language.md).", "links"),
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

    def test_repository_readme_is_made_from_the_manual(self):
        """README.md and README.en.md at the top of the repository: tools/dist.py --readme."""
        for name in ("README.md", "README.en.md"):
            self.assertEqual((ROOT / name).read_text(encoding="utf-8"),
                             dist.top_readme((ROOT / "manual" / name).read_text(encoding="utf-8")), name)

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



if __name__ == "__main__":
    unittest.main()
