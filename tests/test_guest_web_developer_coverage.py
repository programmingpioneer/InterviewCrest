"""Proposed engineering corpus: exact evidence, not a human-calibrated benchmark."""
import json
from pathlib import Path
import unittest

from app.modules.evaluation.reference import detect, rubrics

CORPUS = json.loads((Path(__file__).resolve().parents[1] / "docs/WEB_DEVELOPER_COVERAGE_CORPUS.json").read_text(encoding="utf-8"))["cases"]

class WebDeveloperCoverageTests(unittest.TestCase):
    def test_curated_corpus(self):
        from app.modules.evaluation.web_developer_reference import RULES, CHECKERS, detect_web_developer, reference_tip
        self.assertEqual(len(RULES), 6)
        self.assertEqual(len(CHECKERS), 6)
        for case in CORPUS:
            with self.subTest(lesson=case["lesson"], case=case["case"]):
                text, rule = RULES[case["lesson"]]
                self.assertEqual(rule, case["rule"])
                question = {"text": text, "reference_rule": rule, "checks": [{"label": label} for label in case["labels"]]}
                coverage = detect_web_developer(case["answer"], question)
                actual = [i for i,c in enumerate(coverage["checks"]) if c["detected"]]
                self.assertEqual(actual, case["expected_indices"])
                self.assertEqual(coverage["matched"], len(actual))
                self.assertEqual(coverage["total"], 3)
                self.assertEqual(coverage["score"], round(len(actual) * 100 / 3))
                self.assertEqual(coverage["noEvidence"], not actual)
                self.assertEqual(coverage["rubric_version"], "web-developer-reference-v6")
                self.assertTrue(reference_tip(question, coverage))
                for check in coverage["checks"]:
                    if check["detected"]:
                        self.assertIn(check["evidence"], case["answer"])
                        self.assertGreater(len(check["evidence"]), 8)
                    else:
                        self.assertEqual(check["evidence"], "")

    def test_unknown_rules_fail_closed(self):
        from app.modules.evaluation.web_developer_reference import detect_web_developer
        with self.assertRaises(ValueError):
            detect_web_developer("I would use a transaction.", {"reference_rule": "fake", "checks": []})

if __name__ == "__main__":
    unittest.main()
