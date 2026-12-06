import os
import unittest
from pathlib import Path

from pipeline.analyzer import analyze_document
from test_documents.generate_samples import generate_all_samples


class TestEndToEndPipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.sample_dir = Path(__file__).resolve().parent.parent / "test_documents"
        generate_all_samples()

    def _assert_category_counts_match_evidence(self, case: dict):
        evidence = case["evidence"]
        for cat, info in case["categories"].items():
            expected_count = sum(1 for e in evidence if e["category"] == cat)
            self.assertEqual(
                info["findings"],
                expected_count,
                f"Category {cat} count {info['findings']} != evidence count {expected_count}",
            )

    def test_genuine_certificate_low_concern(self):
        pdf = self.sample_dir / "Certificate_Genuine.pdf"
        res = analyze_document(str(pdf), "Certificate_Genuine.pdf")
        self.assertEqual(res["summary"]["severity"], "LOW")
        self.assertEqual(res["summary"]["high"], 0)
        self._assert_category_counts_match_evidence(res)

    def test_suspicious_invoice_elevated_or_high(self):
        pdf = self.sample_dir / "Invoice_4582.pdf"
        res = analyze_document(str(pdf), "Invoice_4582.pdf")
        self.assertIn(res["summary"]["severity"], ["ELEVATED", "HIGH"])
        self.assertGreater(res["summary"]["total_findings"], 0)
        self._assert_category_counts_match_evidence(res)

    def test_modified_certificate_high_concern(self):
        pdf = self.sample_dir / "Certificate_2026.pdf"
        res = analyze_document(str(pdf), "Certificate_2026.pdf")
        self.assertEqual(res["summary"]["severity"], "HIGH")
        self.assertGreaterEqual(res["summary"]["high"], 2)
        self.assertGreater(len(res["regions"]), 0)
        self.assertEqual(res["origin_indicators"]["synthetic_ai"], "POSSIBLE")
        self.assertEqual(res["origin_indicators"]["image_manipulation"], "DETECTED")
        self._assert_category_counts_match_evidence(res)


if __name__ == "__main__":
    unittest.main()
