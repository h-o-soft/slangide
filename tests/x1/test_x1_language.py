"""x1 host: the language tests' sources on the X1 ("same_as_slangc
X1 version"). The Next's tests are not written twice: every source a Next
test gives to same_as_slangc (tests/test_compiler.py, test_language.py,
test_float.py, test_asm.py) is taken from it and compiled here with ESC W;
the COM and slangc -E x1's run in the model and show the same screen.

Every source must be compared: a source that is the Next's only (slangc
-E x1 does not build it, or the IDE refuses it as "Not available on this
target") is named in NEXT_ONLY, and any other failure fails the test
."""
import ast
from pathlib import Path
import unittest

from harness import SLANGC
from x1.harness_x1 import setup
from x1.test_x1_compiler import X1Compiler, slangc_com
import test_asm
import test_compiler
import test_float
import test_language

MODULES = (test_compiler, test_language, test_float, test_asm)
# "Class.test_name" of a Next test whose same_as_slangc source is the Next's
# only; and the sources of the ones the collector cannot reach (a
# compile_run of the Next's first). Every test with a same_as_slangc call is
# one of: collected, MANUAL, NEXT_ONLY.
NEXT_ONLY = {"C8Include.test_forward_typed_calls_into_an_include"}    # (ENV_TYPE == 6)
MANUAL = {
    "C8If.test_const_without_semicolon_before_if":
        [("CONST Z = 5;\nCONST A = Z\n#IF Z\nCONST R = 7;\n#ENDIF\nMAIN() BEGIN PRINT(A, R, /); END;\n", {})],
    "C8If.test_if_inside_an_unfinished_const":
        [("CONST A = 1 +\n#IF 1\n2;\n#ELSE\n5;\n#ENDIF\nMAIN() BEGIN PRINT(A, /); END;\n", {})],
    "F3Functions.test_parameter_bytes":
        [(test_float.program(
            "PRINT(FL$(S5(1, 2, 3, 4.5, 5)), \" \", FL$(S6(1.5, 2, 3, 4, 7, 9)), /);",
            extra="S5:FLOAT(FLOAT A, FLOAT B, FLOAT C, FLOAT D, FLOAT E) BEGIN RETURN A + B * C - D / E; END;\n"
                  "S6:FLOAT(FLOAT A, FLOAT B, FLOAT C, FLOAT D, W, V) BEGIN RETURN A + B + C + D + W * V; END;\n"),
          {})],
}


def call_sites():
    """"Class.test_name" of every Next test that calls same_as_slangc."""
    sites = set()
    for module in MODULES:
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        for cls in (n for n in tree.body if isinstance(n, ast.ClassDef)):
            for fn in (n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")):
                if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                       and n.func.attr == "same_as_slangc" for n in ast.walk(fn)):
                    sites.add(f"{cls.name}.{fn.name}")
    return sites


def setUpModule():
    setup()


class _Stop(Exception):
    pass


def next_sources():
    """[(test name, source, {#INCLUDE name: bytes})] from the Next's tests: each
    test method runs with same_as_slangc recording its source (and put()
    the files it writes); anything else it asks of the machine stops it."""
    found = []
    for module in MODULES:
        for cls in vars(module).values():
            if not (isinstance(cls, type) and issubclass(cls, unittest.TestCase)
                    and cls.__module__ == module.__name__):
                continue
            for name in sorted(n for n in dir(cls) if n.startswith("test_")):
                test = cls(name)
                extra = {}
                test.extra = extra
                test.put = lambda n, text, e=extra: e.__setitem__(n, text.encode("latin-1"))
                where = getattr(cls, name).__qualname__          # (the class that defines it)
                test.same_as_slangc = lambda source, t=where, e=extra: found.append((t, source, dict(e)))

                def stop(*args, **kwargs):
                    raise _Stop
                for method in ("compile_run", "boot", "press", "power_on", "slangc_run"):
                    setattr(test, method, stop)
                try:
                    getattr(test, name)()
                except Exception:           # (after its sources: what it checks of the Next's run)
                    pass
    unique = []
    for item in found:                      # (a method inherited by another class: once)
        if item not in unique:
            unique.append(item)
    return unique


def crlf(text):
    return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("latin-1")


class SameAsSlangcX1(X1Compiler):

    def test_the_next_tests_sources(self):
        if not SLANGC.is_file():                            # (all or nothing)
            self.skipTest("slangc (net8 or later) not found")
        sources = next_sources()
        collected = {name for name, _, _ in sources}
        missed = call_sites() - collected - set(MANUAL) - NEXT_ONLY
        self.assertEqual(missed, set(), "same_as_slangc sources not collected")
        sources += [(name, source, {n: d.encode("latin-1") for n, d in extra.items()})
                    for name, items in MANUAL.items() for source, extra in items]
        passed, not_x1 = 0, []
        for name, source, extra in sources:
            with self.subTest(name):
                source = crlf(source)
                extra = {n: crlf(d.decode("latin-1")) for n, d in extra.items()}
                if name in NEXT_ONLY:
                    not_x1.append(name)
                    continue
                theirs = slangc_com(source, extra)
                for n, data in extra.items():
                    (self.home / n).write_bytes(data)
                (self.home / "SOURCE.COM").unlink(missing_ok=True)     # (no "Overwrite?")
                status = self.compile(source, "W")
                self.assertIn("Wrote SOURCE.COM", status, "\n".join(self.copy()))
                ours = (self.home / "SOURCE.COM").read_bytes()
                (screen, files), (their_screen, their_files) = self.run_both(ours, theirs)
                self.assertEqual(screen, their_screen)
                self.assertEqual(files, their_files)           # (what a program writes)
                passed += 1
        print(f"\n[x1] the Next's sources: {passed} the same as slangc -E x1, {len(not_x1)} the Next's only")
        self.assertEqual(passed + len(not_x1), len(sources))


if __name__ == "__main__":
    unittest.main()
