"""The manual's writing rules (docs/development.md), on every page of
manual/ (DONE is the list of them, and must stay the whole of manual/).
"""
from pathlib import Path
import re
import unittest

MANUAL = Path(__file__).resolve().parent.parent / "manual"
DONE = ["README.md", "README.en.md", "user-guide.md", "samples.md",
        "language.md", "float.md", "asm.md", "library.md"]

# Words of the work behind the manual, not of the IDE.
INTERNAL = re.compile(r"plan\.md|一式|\b(?:[PM][0-9]|E1|R1|D1)\b")
# Forced translations replaced by the usual words (アドレス, コメント,
# ローカル変数, コピー), and the plain style the pages left. (地図 stays:
# README's "マニュアルの地図" is a map of the manual; EXTEND M is マップ.)
OLD_WORDS = ["番地", "注釈", "局所変数", "写す", "写し", "である。",
             # Table headings and names: 理由, 理由・対策, 内容, Copper, and
             # the sprite is a possum (Positive Possum), not a bear.
             "わけ", "見せるもの", "コッパー", "熊"]


class Manual(unittest.TestCase):
    def test_done_is_all_of_the_manual(self):
        self.assertEqual(sorted(DONE), sorted(p.name for p in MANUAL.glob("*.md")))

    def test_no_internal_words(self):
        for name in DONE:
            text = (MANUAL / name).read_text(encoding="utf-8")
            self.assertIsNone(INTERNAL.search(text), (name, INTERNAL.findall(text)))

    def test_usual_words_and_style(self):
        for name in DONE:
            text = (MANUAL / name).read_text(encoding="utf-8")
            found = [word for word in OLD_WORDS if word in text]
            self.assertEqual(found, [], name)


if __name__ == "__main__":
    unittest.main()
