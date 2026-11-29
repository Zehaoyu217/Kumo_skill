"""The HTML manual: it renders from the current build, its ids are unique, every in-page link and every
citation resolves, no raw citation markup leaks through, and it quotes the K0-09 output of the current examples."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / ".specs" / "kumo" / "harness"))
import kb  # noqa: E402
import manual  # noqa: E402


class Manual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:                                   # a stale K0-09 record raises SystemExit; fail these tests, not the run
            cls.page, cls.why = manual.render(), ""
        except SystemExit as error:
            cls.page, cls.why = "", str(error)

    def setUp(self):
        self.assertTrue(self.page, self.why)

    def test_ids_unique_and_links_resolve(self):
        ids = re.findall(r'\sid="([^"]+)"', self.page)
        dup = sorted({i for i in ids if ids.count(i) > 1})
        self.assertEqual(dup, [])
        missing = sorted(set(re.findall(r'href="#([^"]+)"', self.page)) - set(ids))
        self.assertEqual(missing, [])

    def test_citations_are_claims(self):
        claims = kb.load_claims()
        cited = set(re.findall(r'href="#claim-([^"]+)"', self.page))
        self.assertTrue(cited)
        self.assertEqual(sorted(cited - set(claims)), [])
        self.assertNotIn("[claim:", self.page)
        self.assertNotIn("[doc:", self.page)

    def test_quotes_current_examples(self):
        rec, scripts = manual.example_record()          # raises SystemExit when the record is stale
        for name in scripts:
            first = rec["metrics"]["outputs"][name].splitlines()[0]
            self.assertIn(first.split(";")[0], self.page)


if __name__ == "__main__":
    unittest.main()
