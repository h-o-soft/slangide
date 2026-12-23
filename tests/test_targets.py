"""tools/targets.py: targets/targets.json -> targets.inc (no model needed)."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import targets  # noqa: E402


class Targets(unittest.TestCase):
    def table(self, rows):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "targets.json"
        path.write_text(json.dumps({"targets": rows}), encoding="utf-8")
        return path

    def test_the_table_makes_an_inc_for_zxn(self):
        text = targets.inc_text("zxn")
        self.assertIn(' DB 3,"zxn"', text)
        self.assertIn(" DW 08000H,0FD00H,0D000H,00100H,0E000H,00006H,00005H", text)
        self.assertIn(' DB 2,"x1"', text)          # known by name, not for this host
        self.assertTrue(text.rstrip().endswith(" DB 0"))

    def test_mz2500_slash_layout(self):
        text = targets.inc_text("mz2500")
        self.assertIn(' DB 9,"mz25slash"', text)
        self.assertIn(" DW 04000H,0FF00H,0E000H,00100H,0FF00H,00007H,00000H", text)
        for host in ("zxn", "x1", "msx"):
            self.assertNotIn('"mz25slash"', targets.inc_text(host))

    def test_rows_are_all_the_same_size(self):
        # count the bytes each row's lines make (DB items, DW words, DS n): the
        # compiler steps from row to row by TG_SIZE
        size = sum(n for _, n in targets.ROW)
        text = targets.inc_text("zxn")
        self.assertIn(f"TG_SIZE         EQU {size}", text.splitlines())   # the whole line
        body = text.split("C_TARGETS:\n")[1].splitlines()
        rows, count = [], 0
        for line in body:
            op, _, args = line.strip().partition(" ")
            if op == "DB" and line.strip().startswith("DB ") and args.split(",")[0].isdigit() \
                    and '"' in args and count:
                rows.append(count)
                count = 0
            items = [a for a in args.split(",") if a]
            if op == "DB":
                count += sum(len(a.strip('"')) if a.startswith('"') else 1 for a in items)
            elif op == "DW":
                count += 2 * len(items)
            elif op == "DS":
                count += int(args)
        rows.append(count - 1)                  # the last row, then the end mark DB 0
        listed = [row for row in targets.rows()   # (a row of another host with "elsewhere":
                  if row["host"] == "zxn" or row.get("elsewhere", True) is not False]   #  false: not there)
        self.assertEqual(rows, [size] * len(listed))

    def test_a_row_not_elsewhere(self):
        # "elsewhere": false: only in its own host's table (a host added after
        # the others' IDE was released keeps their bytes)
        rows = [{"name": "a", "host": "zxn", "org": "8000", "limit": "FD00", "work": "D000",
                 "iysize": "0100", "stacktop": "E000", "env_type": 6, "os_type": 5},
                {"name": "b", "host": "msx", "elsewhere": False, "org": "0100", "limit": "D000",
                 "work": "A000", "iysize": "0100", "stacktop": "D000", "env_type": 3, "os_type": 2}]
        with tempfile.TemporaryDirectory() as temp:
            table = Path(temp) / "t.json"
            table.write_text(json.dumps({"targets": rows}), encoding="utf-8")
            self.assertNotIn('"b"', targets.inc_text("zxn", table))
            self.assertIn('"b"', targets.inc_text("msx", table))

    def test_refused(self):
        good = {"name": "a", "host": "zxn", "org": "8000", "limit": "FD00", "work": "D000",
                "iysize": "0100", "stacktop": "E000", "env_type": 6, "os_type": 5}
        for rows, host in (([good, dict(good)], "zxn"),                      # a name twice
                           ([dict(good, name="Big")], "zxn"),                # not a-z0-9_
                           ([dict(good, name="x" * 16)], "zxn"),             # too long
                           ([dict(good, features=["fast"])], "zxn"),         # unknown feature
                           ([dict(good, features=["module", "module"])], "zxn"),  # twice
                           ([dict(good, name="caf\u00e9")], "zxn"),          # not ASCII
                           ([dict(good, org="8101")], "zxn"),                # not on 100H
                           ([dict(good, limit="FCE0")], "zxn"),
                           ([good], "x1")):                                  # nothing for the host
            with self.subTest(rows=rows, host=host), self.assertRaises(ValueError):
                targets.inc_text(host, self.table(rows))


if __name__ == "__main__":
    unittest.main()
