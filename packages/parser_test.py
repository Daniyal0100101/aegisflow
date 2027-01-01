import unittest

from packages.evaluation.scoring import generate_confidence_profile
from packages.orchestration.engine import (
    _parse_proposal_response,
    _parse_review_response,
)
from packages.shared_types.models import AgentProposal, ReviewReport


class TestProposalParsing(unittest.TestCase):

    def test_plain_labels_are_parsed(self):
        parsed = _parse_proposal_response(
            "Recommended Action: Activate cath lab\n"
            "Short Reason: Reperfusion is required.\n"
            "Urgency: critical\n"
            "Expected Effect: Restored perfusion\n"
            "Target Metric: stability\n"
            "Action Type: escalate\n"
        )
        self.assertEqual(parsed["recommended_action"], "Activate cath lab")
        self.assertEqual(parsed["action_type"], "escalate")

    def test_markdown_bold_labels_are_parsed(self):
        parsed = _parse_proposal_response(
            "**Recommended Action:** Activate cath lab\n"
            "**Short Reason:** Reperfusion is required.\n"
            "**Urgency:** critical\n"
            "**Target Metric:** stability\n"
            "**Action Type:** escalate\n"
        )
        self.assertEqual(parsed["recommended_action"], "Activate cath lab")
        self.assertEqual(parsed["short_reason"], "Reperfusion is required.")
        self.assertEqual(parsed["urgency"], "critical")
        self.assertEqual(parsed["action_type"], "escalate")


class TestReviewParsing(unittest.TestCase):

    def test_no_safety_flags_reported_as_none(self):
        parsed = _parse_review_response(
            "Criticism: Proposals are sound.\n"
            "Suggested Modification: None\n"
            "Safety Flags: None\n"
            "Confidence Score: 95\n"
        )
        self.assertEqual(parsed["safety_flags"], [])
        self.assertTrue(parsed["is_approved"])
        self.assertEqual(parsed["confidence_score"], 95)

    def test_markdown_bold_review_labels_are_parsed(self):
        parsed = _parse_review_response(
            "**Criticism:** Proposals are sound.\n"
            "**Safety Flags:** None\n"
            "**Confidence Score:** 95\n"
        )
        self.assertEqual(parsed["safety_flags"], [])
        self.assertEqual(parsed["confidence_score"], 95)

    def test_blank_safety_flags_line_reports_no_flags(self):
        parsed = _parse_review_response(
            "Criticism: Proposals are sound.\n"
            "Safety Flags:\n"
            "Confidence Score: 90\n"
        )
        self.assertEqual(parsed["safety_flags"], [])
        self.assertEqual(parsed["confidence_score"], 90)

    def test_bulleted_labels_are_parsed(self):
        parsed = _parse_review_response(
            "- Criticism: Proposals are sound.\n"
            "- Safety Flags: None\n"
            "- Confidence Score: 90\n"
        )
        self.assertEqual(parsed["criticism"], "Proposals are sound.")
        self.assertEqual(parsed["safety_flags"], [])

    def test_flag_description_with_a_colon_is_kept(self):
        parsed = _parse_review_response(
            "Safety Flags:\n"
            "- Bleeding hazard: excessive dose\n"
            "Confidence Score: 60\n"
        )
        self.assertEqual(parsed["safety_flags"], ["Bleeding hazard: excessive dose"])
        self.assertFalse(parsed["is_approved"])

    def test_a_label_quoted_mid_sentence_is_not_a_field(self):
        parsed = _parse_review_response(
            "Criticism: The draft says Safety Flags: None\n"
            "Suggested Modification: Correct the assessment.\n"
            "Safety Flags: Bleeding hazard\n"
            "Confidence Score: 60\n"
        )
        self.assertEqual(parsed["criticism"], "The draft says Safety Flags: None")
        self.assertEqual(parsed["safety_flags"], ["Bleeding hazard"])
        self.assertFalse(parsed["is_approved"])

    def test_real_safety_flags_are_kept(self):
        parsed = _parse_review_response(
            "Criticism: Bleeding risk.\n"
            "Safety Flags: High risk of acute thrombosis, Bleeding hazard\n"
            "Confidence Score: 60\n"
        )
        self.assertEqual(
            parsed["safety_flags"],
            ["High risk of acute thrombosis", "Bleeding hazard"],
        )
        self.assertFalse(parsed["is_approved"])


class TestScoringAlignment(unittest.TestCase):

    def _proposal(self, action_type: str) -> AgentProposal:
        return AgentProposal(
            recommended_action="Action",
            short_reason="Reason",
            urgency="critical",
            target_metric="stability",
            action_type=action_type,
        )

    def test_complementary_specialists_stay_qualified(self):
        review = ReviewReport(
            safety_flags=[],
            confidence_score=95,
            criticism="No safety blocks.",
            is_approved=True,
        )
        profile = generate_confidence_profile(
            [self._proposal("escalate"), self._proposal("rhythm_support")],
            review,
            active_directive=False,
        )
        self.assertGreaterEqual(profile["final_reliability_score"], 60)

    def test_identical_specialists_keep_full_alignment(self):
        review = ReviewReport(
            safety_flags=[],
            confidence_score=90,
            criticism="Aligned.",
            is_approved=True,
        )
        profile = generate_confidence_profile(
            [self._proposal("mitigate"), self._proposal("mitigate")],
            review,
            active_directive=False,
        )
        self.assertEqual(profile["final_reliability_score"], 90)


if __name__ == "__main__":
    unittest.main()
