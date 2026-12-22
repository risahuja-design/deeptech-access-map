"""Run with: python -m unittest discover tests"""
import copy
from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import map as m

DAY = date(2026, 12, 22)


def company(**status):
    gates = [{"gate": g, "status": status.get(g, "cleared"), "detail": "x", "url": "https://example.org", "read": True} for g in m.GATES]
    return {"name": "Test Co", "sector": "chips", "product": "a chip", "stage": "pilot", "gates": gates,
            "next_event": "not found", "sources": [], "checked_on": "2026-12-22"}


class Rules(unittest.TestCase):
    def errors(self, c):
        return m.check([c], DAY)[0]

    def test_good_entry_passes(self):
        self.assertEqual(m.check([company()], DAY), ([], []))

    def test_cleared_needs_a_link(self):
        c = company(); c["gates"][0]["url"] = ""
        self.assertIn("no source link", self.errors(c)[0])

    def test_cleared_needs_an_opened_page(self):
        c = company(); c["gates"][1]["read"] = False
        self.assertIn("nobody opened", self.errors(c)[0])

    def test_unknown_needs_no_link(self):
        c = company(proof="unknown"); c["gates"][1]["url"] = ""
        self.assertEqual(self.errors(c), [])

    def test_missing_gate_and_duplicate_name(self):
        c = company(); c["gates"].pop()
        self.assertIn("four gates", self.errors(c)[0])
        self.assertIn("listed twice", m.check([company(), company()], DAY)[0][0])

    def test_old_entry_warns(self):
        c = company(); c["checked_on"] = "2026-09-01"
        self.assertIn("last checked 112 days ago", m.check([c], DAY)[1][0])

    def test_pending_beats_unknown(self):
        self.assertEqual(m.next_gate(company(permission="unknown", ownership="pending"))["gate"], "ownership")
        self.assertIsNone(m.next_gate(company()))

    def test_diff_reports_a_changed_gate(self):
        new = company(); old = copy.deepcopy(new); old["gates"][2]["status"] = "pending"
        self.assertEqual(m.changes([old], [new]), ["Test Co: buyer pending -> cleared"])

    def test_round_arithmetic(self):
        self.assertAlmostEqual(m.after_round(30, 20, 100), 44)
        self.assertAlmostEqual(m.after_round(40, 20, 100), 52)
        self.assertAlmostEqual(m.after_round(40, 20, 0), 32)
        with self.assertRaises(ValueError):
            m.after_round(130, 20, 100)

    def test_limits_sit_on_the_right_side(self):
        rules = {r["id"]: r for r in m.load(m.DATA / "rules.json")}
        self.assertEqual(m.access(rules["defence-iddm"], 49), "open")
        self.assertEqual(m.access(rules["defence-iddm"], 49.1), "closed")
        self.assertEqual(m.access(rules["chip-design"], 50), "closed")
        self.assertEqual(m.access(rules["space-launch"], 60), "approval")
        self.assertEqual(m.access(rules["space-satellites"], 60), "open")
        self.assertEqual(m.access(rules["defence-supplier"], 100), "open")

    def test_report_flags_a_market_lost(self):
        text = m.ownership_report(m.load(m.DATA / "rules.json"), 40, 52)
        self.assertEqual(text.count("CHANGES"), 4)

    def test_every_rule_has_a_source(self):
        for r in m.load(m.DATA / "rules.json"):
            self.assertTrue(r["url"].startswith("https://") and r["where"], r["id"])

    def test_page_escapes_text(self):
        c = company(); c["product"] = "<script>bad()"
        text = m.page([c], [{"note": "</script><b>"}])
        self.assertNotIn("<script>bad()", text)
        self.assertIn("&lt;script&gt;bad()", text)
        self.assertNotIn("</script><b>", text)


if __name__ == "__main__":
    unittest.main()
