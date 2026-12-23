"""The manual's writing rules (docs/development.md), on every page of
manual/ (DONE is the list of them, and must stay the whole of manual/),
plus top-level README, the X1, MSX and MZ-2500 manuals, dist notices/changes,
and the samples-x1, samples-msx and samples-mz2500 READMEs.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "manual"
X1_MANUAL = ROOT / "manual-x1" / "README.md"
MSX_MANUAL = ROOT / "manual-msx" / "README.md"
MZ_MANUAL = ROOT / "manual-mz2500" / "README.md"
USER_DOCS = [
    ROOT / "README.md",
    ROOT / "dist" / "CHANGES.md",
    ROOT / "dist" / "THIRD_PARTY_NOTICES.md",
    ROOT / "dist" / "x1" / "THIRD_PARTY_NOTICES.md",
    ROOT / "dist" / "msx" / "THIRD_PARTY_NOTICES.md",
    ROOT / "dist" / "mz2500" / "THIRD_PARTY_NOTICES.md",
    ROOT / "samples-x1" / "README.md",
    ROOT / "samples-msx" / "README.md",
    ROOT / "samples-mz2500" / "README.md",
]
DONE = ["README.md", "README.en.md", "user-guide.md", "samples.md",
        "language.md", "float.md", "asm.md", "library.md"]

# Words of the work behind the manual, not of the IDE.
INTERNAL = re.compile(r"plan\.md|一式|\b(?:[PM][0-9]|E1|R1|D1)\b")
# Forced translations and awkward phrasing replaced by standard IT Japanese
# (アドレス, コメント, ローカル変数, コピー, サンプル, 実行, エラー, メッセージ,
# マップ, クロック, バイアス, シンボルテーブル, ビルド, バージョン, etc.).
OLD_WORDS = ["番地", "注釈", "局所変数", "写す", "写し", "である。",
             # Table headings and names: 理由, 理由・対策, 内容, Copper, and
             # the sprite is a possum (Positive Possum), not a bear.
             "わけ", "見せるもの", "コッパー", "熊",
             # Awkward literal / forced-Yamato translations removed in polish.
             "動く上", "書き出す物", "配る zip", "ほかの人のもの", "変わったこと",
             "PSG の時計", "かたより", "一時止め", "名前の表", "見本", "模型",
             "手引き", "誤り", "知らせ", "組み立て", "地図", "走らせる"]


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

    def test_the_x1_msx_and_mz_manuals(self):
        for path in (X1_MANUAL, MSX_MANUAL, MZ_MANUAL):
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(INTERNAL.search(text), (path.parent.name, INTERNAL.findall(text)))
            self.assertEqual([word for word in OLD_WORDS if word in text], [], path.parent.name)
            for word in ("段" "階", "Secre" "tary", "ひ" "ろし", "レビュー"):   # (split: not words of the file itself)
                self.assertNotIn(word, text, path.parent.name)

    def test_other_user_docs(self):
        for path in USER_DOCS:
            text = path.read_text(encoding="utf-8")
            name = str(path.relative_to(ROOT))
            self.assertIsNone(INTERNAL.search(text), (name, INTERNAL.findall(text)))
            found = [word for word in OLD_WORDS if word in text]
            self.assertEqual(found, [], name)


if __name__ == "__main__":
    unittest.main()
