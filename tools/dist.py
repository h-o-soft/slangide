#!/usr/bin/env python3
"""Make the release package SLANGIDE-<version>.zip. Standard library only.

Usage: python3 tools/dist.py [--output DIR] [--runtime DIR] [--assembler PATH] [--allow-dirty]
       python3 tools/dist.py --readme    (only rewrite README.md and README.en.md at the top)

1. The working tree must have no uncommitted changes to tracked files
   (--allow-dirty lets it through and names the package ...-dirty).
2. tools/build.py builds the NEX into <output>/build.
3. The files are gathered and checked; any missing piece stops the tool.
4. <output>/SLANGIDE-<version>.zip and .sha256 are written. The same commit
   gives the same bytes (names in order, the commit's time, fixed attributes).

The READMEs at the top of the package (and of the repository) are made from
manual/README.md and manual/README.en.md, their links into manual/ given the
"manual/" prefix. The two must have the same structure (readme_shape).
The version is the DB "n.n.n" line of src/version.inc. LICENSE-SLANG.txt and
LICENSE-APACHE-2.0.txt are dist/'s, copies of the SLANG-compiler tree's
LICENSE and LICENSE-APACHE-2.0.txt (tests/test_dist.py checks they match).
"""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import libpack  # noqa: E402  (runtime_dir(), the same default as tools/build.py)

TITLE = "SLANG IDE {} for ZX Spectrum Next"
PAGE_LINE = re.compile(r"^//#PAGE\s+\d+\s+(\S+)", re.M)
LINK = re.compile(r"\]\(([^)\s]+)\)")
LOCAL_LINK = re.compile(r"\]\((?![a-z]+:|#)([^)\s]+)\)")
MANUAL_NAME = re.compile(r"manual/([\w.-]+\.md)")


class DistError(Exception):
    pass


def version(root):
    text = (root / "src/version.inc").read_text(encoding="utf-8")
    found = re.findall(r'^\s+DB\s+"(\d+\.\d+\.\d+)"\s*$', text, re.M)
    if len(found) != 1 or len(re.findall(r"^\s*[^;\s]", text, re.M)) != 1:
        raise DistError('src/version.inc: not one line DB "n.n.n"')
    return found[0]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True).stdout


def dirty(root):
    return git(root, "status", "--porcelain", "--untracked-files=no").strip() != ""


def commit_time(root):
    return int(git(root, "log", "-1", "--format=%ct").strip())


def top_readme(text):
    """manual/README.md as read from the folder above manual/."""
    return LOCAL_LINK.sub(r"](manual/\1)", text)


READMES = ("README.md", "README.en.md")
URL_MARK = "【URL 未定】"


def readme_shape(text):
    """What the Japanese and English READMEs must share: heading levels,
    table sizes, the code, link and picture ("!") targets (the language
    switch counted as one), and the URL mark."""
    code = re.findall(r"^```\n(.*?)^```$", text, re.M | re.S)
    prose = re.sub(r"^```\n.*?^```$", "", text, flags=re.M | re.S)
    headings = [len(m) for m in re.findall(r"^(#+) ", prose, re.M)]
    tables, rows = [], 0
    for line in prose.split("\n") + [""]:
        if line.startswith("|"):
            rows += 1
        elif rows:
            tables.append(rows)
            rows = 0
    links = [bang + ("README" if t in READMES else t)
             for bang, t in re.findall(r"(!?)\[[^\]]*\]\(([^)\s]+)\)", prose)]
    return {"headings": headings, "tables": tables, "code": code, "links": links,
            "URL mark": prose.count(URL_MARK)}


def read_text(path):
    if not path.is_file():
        raise DistError(f"missing: {path}")
    return path.read_text(encoding="utf-8")


def gather(root, nex, ver):
    """{path in the package: bytes} for the tree at root and the built NEX.
    Checks every rule; raises DistError."""
    files = {}
    manual = root / "manual"
    shapes = {}
    for name in READMES:
        if not (manual / name).is_file():
            raise DistError(f"manual/{name}: missing")
        text = read_text(manual / name)
        shapes[name] = readme_shape(text)
        files[name] = top_readme(text).encode("utf-8")
    for key, value in shapes["README.md"].items():
        if shapes["README.en.md"][key] != value:
            raise DistError(f"manual/README.en.md does not match manual/README.md: {key}")
    changes = read_text(root / "dist/CHANGES.md")
    if not re.search(rf"^## {re.escape(ver)}$", changes, re.M):
        raise DistError(f"dist/CHANGES.md: no section ## {ver}")
    files["CHANGES.md"] = changes.encode("utf-8")
    files["THIRD_PARTY_NOTICES.md"] = read_text(root / "dist/THIRD_PARTY_NOTICES.md").encode("utf-8")
    sources = {"LICENSE.txt": root / "LICENSE",
               "LICENSE-SLANG.txt": root / "dist/LICENSE-SLANG.txt",
               "LICENSE-APACHE-2.0.txt": root / "dist/LICENSE-APACHE-2.0.txt"}
    for name, path in sources.items():
        if not path.is_file():
            raise DistError(f"missing: {path}")
        files[name] = path.read_bytes()
    head = [line.strip() for line in files["LICENSE-APACHE-2.0.txt"].decode("utf-8").splitlines()
            if line.strip()][:2]
    if head != ["Apache License", "Version 2.0, January 2004"]:
        raise DistError(f"{sources['LICENSE-APACHE-2.0.txt']}: not the Apache License 2.0")

    notices = read_text(root / "dist/notices.txt").split()
    if not notices:
        raise DistError("dist/notices.txt is empty")
    for name in notices:
        if name not in files:
            raise DistError(f"dist/notices.txt: {name} is not in the package")
        for doc in READMES + ("THIRD_PARTY_NOTICES.md",):
            if name not in files[doc].decode("utf-8"):
                raise DistError(f"{doc} does not name {name}")

    if TITLE.format(ver).encode("ascii") not in nex:
        raise DistError(f"the NEX has no title \"{TITLE.format(ver)}\"")
    files["SLANGIDE/SLANGIDE.NEX"] = nex

    samples = root / "samples"
    data = set()
    for program in sorted(samples.glob("*.SL")):
        files[f"SLANGIDE/{program.name}"] = program.read_bytes()
        data.update(PAGE_LINE.findall(program.read_text(encoding="utf-8")))
    if not any(name.endswith(".SL") for name in files):
        raise DistError("samples/: no .SL")
    for name in sorted(data | {"ARKOS.TXT"}):
        if not (samples / name).is_file():
            raise DistError(f"samples/{name}: missing (read by //#PAGE)")
        files[f"SLANGIDE/{name}"] = (samples / name).read_bytes()
    for path in samples.iterdir():
        if f"SLANGIDE/{path.name}" not in files:
            raise DistError(f"samples/{path.name}: not a sample, nor read by one")

    # The top documents send readers to manual/ pages (README.md first); each
    # must be there, and every page links on to the rest (checked below).
    named = set()
    for doc in READMES + ("THIRD_PARTY_NOTICES.md", "CHANGES.md"):
        named.update(MANUAL_NAME.findall(files[doc].decode("utf-8")))
    for name in sorted(named):
        if not (manual / name).is_file():
            raise DistError(f"manual/{name}: missing")
    # Pages may link to each other and to images/ (the pictures): nothing
    # outside manual/, nothing missing, and no picture left unused.
    images = sorted((manual / "images").glob("*")) if (manual / "images").is_dir() else []
    used = set()
    for page in sorted(manual.glob("*.md")):
        text = page.read_text(encoding="utf-8")
        for target in LINK.findall(text):
            if re.match(r"[a-z]+:", target) or target.startswith("#"):
                continue
            target = target.split("#")[0]
            if not re.fullmatch(r"(images/)?[\w.-]+", target) or not (manual / target).is_file():
                raise DistError(f"manual/{page.name}: broken link {target}")
            used.add(target)
        files[f"manual/{page.name}"] = page.read_bytes()
    for image in images:
        if f"images/{image.name}" not in used:
            raise DistError(f"manual/images/{image.name}: not used by any page")
        files[f"manual/images/{image.name}"] = image.read_bytes()
    return files


def write_zip(path, folder, files, when):
    stamp = time.gmtime(max(when, 315532800))[:6]          # zip times start at 1980
    with zipfile.ZipFile(path, "w") as package:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{folder}/{name}", stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, files[name], compresslevel=9)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def make(root, output, nex, when, suffix=""):
    """Gather, check and write; returns the zip path."""
    ver = version(root)
    files = gather(root, nex, ver)
    folder = f"SLANGIDE-{ver}{suffix}"
    output.mkdir(parents=True, exist_ok=True)
    package = output / f"{folder}.zip"
    write_zip(package, folder, files, when)
    lines = [f"{sha256(package.read_bytes())}  {package.name}"]
    lines += [f"{sha256(files[name])}  {folder}/{name}" for name in sorted(files)]
    (output / f"{folder}.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return package


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(ROOT / "build/dist"))
    parser.add_argument("--runtime", type=Path,
                        help="default: $SLANG_RUNTIME, else $SLANG_HOME/runtime")
    parser.add_argument("--assembler")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--readme", action="store_true",
                        help="only write README.md and README.en.md at the top of the repository from manual/")
    args = parser.parse_args(argv)
    if args.readme:
        for name in READMES:
            text = (ROOT / "manual" / name).read_text(encoding="utf-8")
            (ROOT / name).write_text(top_readme(text), encoding="utf-8")
            print(f"Wrote {ROOT / name}")
        return
    output = Path(args.output).resolve()
    runtime = (args.runtime or libpack.runtime_dir()).resolve()
    try:
        suffix = ""
        if dirty(ROOT):
            if not args.allow_dirty:
                raise DistError("uncommitted changes (commit them, or --allow-dirty)")
            suffix = "-dirty"
        build = [sys.executable, "-B", str(ROOT / "tools/build.py"),
                 "--output", str(output / "build"), "--runtime", str(runtime)]
        if args.assembler:
            build += ["--assembler", args.assembler]
        subprocess.run(build, check=True)
        nex = (output / "build/sd/SLANGIDE/SLANGIDE.NEX").read_bytes()
        package = make(ROOT, output, nex, commit_time(ROOT), suffix)
    except DistError as error:
        sys.exit(f"dist: {error}")
    print(f"Wrote {package}")


if __name__ == "__main__":
    main()
