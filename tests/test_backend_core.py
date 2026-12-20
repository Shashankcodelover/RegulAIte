"""
Unit and API integration tests for RegulAIte's core backend modules:
  - backend/logic/validator.py (Z3 SMT contradiction detection & circular DFS)
  - backend/logic/patterns.py (clause tag extraction & regulatory citations)
  - backend/ai_orchestration/pipeline.py (risk scoring & full offline pipeline)
  - backend/server.py (FastAPI endpoints via TestClient)
"""

import asyncio
import os
import sys
import unittest

from fastapi.testclient import TestClient

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
for p in (ROOT_DIR, BACKEND_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_orchestration.pipeline import _compute_overall_risk, run_pipeline
from logic.patterns import detect_legal_violations
from logic.validator import extract_tags, validate_clauses
import server


class TestLogicValidator(unittest.TestCase):
    def test_z3_detects_data_destruction_vs_retention(self):
        clauses = [
            {"number": "3.2", "text": "Vendor shall permanently destroy all data within 30 days of termination."},
            {"number": "3.3", "text": "Vendor shall retain backups of all transactional data for three years."},
        ]
        conflicts = validate_clauses(clauses)
        self.assertGreaterEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["contradiction_type"], "MUTUAL_EXCLUSION")
        self.assertIn("UNSAT", conflicts[0]["z3_proof"])

    def test_detects_circular_obligations(self):
        clauses = [
            {"number": "1", "text": "Payment obligation under Clause 1 becomes due after completion of Clause 2."},
            {"number": "2", "text": "Delivery under Clause 2 requires prior confirmation of Clause 1."},
        ]
        conflicts = validate_clauses(clauses)
        types = [c["contradiction_type"] for c in conflicts]
        self.assertIn("CIRCULAR_OBLIGATION", types)

    def test_extract_tags_detects_internal_conflict(self):
        tags, _ = extract_tags(
            "Vendor shall permanently destroy all data and simultaneously retain backups of all data."
        )
        self.assertEqual(tags.get("data_retained"), 0)

    def test_detect_legal_violations_flags_missing_gdpr_basis(self):
        clauses = [
            {"number": "4.1", "text": "Vendor will process personal data of EU customers for analytics."},
        ]
        violations = detect_legal_violations(clauses)
        self.assertGreaterEqual(len(violations), 1)
        laws = [v.get("law", "") for v in violations]
        self.assertTrue(any("GDPR" in law for law in laws))


class TestRiskAggregationAndPipeline(unittest.TestCase):
    def test_overall_risk_zero_for_clean_clauses(self):
        clauses = [
            {"number": "1", "text": "Standard services clause with balanced mutual obligations.", "risk_score": 0},
            {"number": "2", "text": "Each party maintains standard confidentiality.", "risk_score": 0},
        ]
        self.assertEqual(_compute_overall_risk(clauses, [], []), 0)

    def test_overall_risk_reflects_critical_hazards_and_contradictions(self):
        clauses = [
            {"number": "1", "text": "Standard header and definitions for the agreement.", "risk_score": 0},
            {"number": "2", "text": "Vendor indemnifies Client regardless of fault.", "risk_score": 65},
        ]
        score = _compute_overall_risk(
            clauses,
            contradictions=[{"severity": "Critical"}],
            violations=[{"law": "GDPR Art. 6"}, {"law": "Indian Contract Act S.27"}],
        )
        self.assertGreaterEqual(score, 55)
        self.assertLessEqual(score, 100)

    def test_offline_pipeline_scores_hazardous_contract_as_high_risk(self):
        contract = (
            "1.1 Vendor shall indemnify Client for all losses regardless of fault.\n"
            "2.1 Client may terminate at any time without cause on 5 days notice.\n"
            "3.1 All data must be permanently destroyed within 30 days of termination.\n"
            "3.2 Vendor shall retain complete backups of all records for 3 years.\n"
            "4.1 Vendor agrees to a perpetual non-compete following termination.\n"
        )
        result = asyncio.run(run_pipeline(contract, anthropic_api_key="", filename="risky.pdf"))
        self.assertGreaterEqual(result["overall_risk_score"], 50)
        self.assertIn(result["verdict"], ("High Risk", "Critical Risk"))
        self.assertGreaterEqual(len(result["logic_conflicts"]), 1)


class TestFastAPIEndpoints(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)

    def test_health_endpoint(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["pipeline"], "ai_orchestration")

    def test_analyse_json_rejects_short_text(self):
        res = self.client.post("/analyse/json", json={"text": "Too short"})
        self.assertEqual(res.status_code, 422)

    def test_analyse_json_returns_high_risk_for_hazardous_contract(self):
        payload = {
            "text": (
                "1.1 Vendor shall indemnify Client regardless of fault for all claims.\n"
                "1.2 Client may terminate at any time without cause on 5 days notice.\n"
                "2.1 All data must be permanently destroyed on exit.\n"
                "2.2 Vendor shall retain all records and backups for 5 years.\n"
                "3.1 Vendor accepts a perpetual non-compete restriction."
            )
        }
        res = self.client.post("/analyse/json", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(data["score"], 50)
        self.assertGreaterEqual(len(data["logic_conflicts"]), 1)

    def test_analyse_rejects_empty_request(self):
        res = self.client.post("/analyse")
        self.assertEqual(res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
