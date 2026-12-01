from skilllens.analyzer import analyze, estimate_tokens, metadata
from support import IsolatedCase


def record(folder, description, order=0, name=None, enabled=True):
    return dict(id=f"{order}::{folder}", name=name or folder, folder_name=folder, description=description,
                root_id=str(order), root_order=order, root_label=f"目录 {order}", enabled=enabled)


class AnalyzerTests(IsolatedCase):
    def test_costs_unicode(self):
        self.assertEqual(estimate_tokens("  \n"), 0)
        self.assertEqual(estimate_tokens("科研 A-b SQL ！🙂"), 7)
        self.assertEqual(metadata("A", "🙂文")["meta_chars"], 19)
        self.assertEqual(metadata("A", "🙂文")["est_tokens"], 9)

    def test_status_boundaries_and_truncation(self):
        for used, status in [(74, "healthy"), (75, "warning"), (94, "warning"), (95, "critical")]:
            row = record("a", "x" * (used - 17))
            self.assertEqual(analyze([row], {"budget_limit_chars": 100})["budget"]["status"], status)
        rows = [record("z", "long"), record("A", "hi"), record("b", "long", 1, enabled=False)]
        result = analyze(rows, {"budget_limit_chars": 19, "token_killer_chars": 4})
        b = result["budget"]
        self.assertEqual(b["ordered_enabled_ids"], ["0::A", "0::z"])
        self.assertEqual(b["truncation_risk_ids"], ["0::z"])
        self.assertEqual(b["token_killer_ids"], ["0::z"])
        self.assertEqual(result["skills"][-1]["cumulative_cost"], 0)
        self.assertEqual(analyze(rows, {"budget_unit": "tokens"})["budget"]["total_used"], b["total_est_tokens"])

    def test_enabled_conflicts_and_all_document_idf(self):
        rows = [record("a", "latex glyph typography citation", name="Ref"),
                record("b", "spectral prism wavelength", 1, " ref "),
                record("c", "matplotlib scatter axes 图表 排版 色标"),
                record("d", "matplotlib scatter axes 图表 排版 色标"),
                record("e", "matplotlib scatter axes 图表 排版 色标", enabled=False)]
        r = analyze(rows)["conflicts"]
        self.assertEqual(r["exact_duplicates"][0]["skill_ids"], ["0::a", "1::b"])
        self.assertEqual(r["overlap_groups"][0]["skill_ids"], ["0::c", "0::d"])
        self.assertEqual(r["overlap_groups"][0]["severity"], "high")
        self.assertEqual(r["total_conflict_groups"], 2)
        self.assertEqual(analyze([dict(s, enabled=i in (0, 2)) for i, s in enumerate(rows)])["conflicts"]["total_conflict_groups"], 0)
