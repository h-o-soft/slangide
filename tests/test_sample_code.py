"""sample_code.code_only: it sees the code and not the comments."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))   # (also as tests.test_sample_code)
from sample_code import code_only  # noqa: E402


class CodeOnly(unittest.TestCase):

    def test_code_only_sees_code_not_comments(self):
        base = b"MAIN() // a\r\nBEGIN /* b\r\n c */ PRINT(\"//\", \'/\');\r\n#ASM\r\n LD A,\';\' ; d\r\n#END\r\nEND;\r\n"
        self.assertEqual(code_only(base), code_only(base.replace(b"a", b"x").replace(b" c ", b" y ").replace(b"; d", b"; z")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"MAIN", b"MAIM")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"\"//\"", b"\"/\"")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"\';\'", b"\':\'")))
        self.assertNotEqual(code_only(base), code_only(base.replace(b"BEGIN", b"BE/**/GIN")))   #
        self.assertEqual(code_only(base), code_only(base.replace(b" c */", b" c\r\n more */")))


if __name__ == "__main__":
    unittest.main()
