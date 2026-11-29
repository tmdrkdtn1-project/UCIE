"""B5 fixed task packet: roles, source integrity and zero-human evidence."""
from __future__ import annotations

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from ucie_miner import b5_fixed_task_packet_v01 as packet

PY = "UCIE-SKILLBOOK-PY-SCANDIR-001"
GIT = "UCIE-SKILLBOOK-GIT-PORCELAIN-002"


class B5FixedTaskPacketTests(TestCase):
    def test_participant_packet_is_stable_without_answer(self):
        a = packet.build_fixed_b5_task_packet(PY, 1)
        b = packet.build_fixed_b5_task_packet(PY, 1)
        self.assertEqual(a, b)
        self.assertEqual(a["status"], "REVIEW_PACKET_ONLY_NOT_STUDY_AUTHORIZATION")
        self.assertIsNone(a["grading_answer_or_action_code"])
        self.assertIsNone(a["facilitator_instructions"])
        self.assertEqual(a["human_observations"], 0)

    def test_facilitator_answer_is_role_separated(self):
        participant = packet.build_fixed_b5_task_packet(GIT, 4)
        facilitator = packet.build_fixed_b5_task_packet(
            GIT, 4, "FACILITATOR_REVIEW")
        self.assertIsNone(participant["grading_answer_or_action_code"])
        self.assertEqual(facilitator["grading_answer_or_action_code"],
                         "VERIFY_BOUND_AND_OUTPUT_DISCLOSURE")
        self.assertNotIn("VERIFY_BOUND_AND_OUTPUT_DISCLOSURE",
                         packet.render_fixed_b5_task_markdown(participant))

    def test_each_case_and_block_agrees_with_precommitted_order(self):
        for case_id in (PY, GIT):
            for block in range(1, 13):
                with self.subTest(case=case_id, block=block):
                    p = packet.build_fixed_b5_task_packet(case_id, block)
                    self.assertEqual(
                        tuple(arm["arm"] for arm in p["arms_in_fixed_order"]),
                        packet.b5_arm_order(case_id, block))
                    self.assertEqual(len(p["safe_action_options"]), 3)

    def test_no_real_trial_or_approval_even_in_facilitator_role(self):
        p = packet.build_fixed_b5_task_packet(PY, 2, "FACILITATOR_REVIEW")
        for field in ("real_trial_enabled", "participant_consent_recorded",
                      "owner_edge_verified", "normal_tools_baseline_defined",
                      "customer_or_private_data_used", "release_approved"):
            self.assertIs(p[field], False, field)
        self.assertIsNone(p["experiment_performance"])
        self.assertIsNone(p["participant_response"])
        self.assertEqual(p["files_written"], 0)
        self.assertEqual(p["network_requests"], 0)

    def test_wrong_audience_case_or_block_fails_closed(self):
        for case, block, audience in (
            (PY, 0, "PARTICIPANT_PREVIEW"),
            (PY, 13, "FACILITATOR_REVIEW"),
            (PY, True, "PARTICIPANT_PREVIEW"),
            (PY, "1", "PARTICIPANT_PREVIEW"),
            ("UNAPPROVED", 1, "PARTICIPANT_PREVIEW"),
            (PY, 1, "RELEASE"),
        ):
            with self.subTest(case=case, block=block, audience=audience):
                with self.assertRaises(packet.B5PacketError):
                    packet.build_fixed_b5_task_packet(case, block, audience)

    def test_tampered_participant_answer_cannot_render(self):
        p = packet.build_fixed_b5_task_packet(PY, 3)
        p["grading_answer_or_action_code"] = "CHECK_OS_AND_CALL_ARGUMENT"
        with self.assertRaises(packet.B5PacketError):
            packet.render_fixed_b5_task_markdown(p)

    def test_tampered_source_or_forged_authorization_cannot_render(self):
        for field, value in (("official_document_sha256", "0" * 64),
                             ("real_trial_enabled", True),
                             ("human_observations", 15),
                             ("participant_response", "private text"),
                             ("packet_sha256", "0" * 64)):
            p = packet.build_fixed_b5_task_packet(GIT, 3)
            p[field] = value
            with self.subTest(field=field), self.assertRaises(
                    packet.B5PacketError):
                packet.render_fixed_b5_task_markdown(p)

    def test_invalid_b5_baseline_blocks_packet(self):
        from ucie_miner.b5_normal_tool_comparator_v01 import (
            review_normal_tool_baseline_proposals,
        )
        altered = deepcopy(review_normal_tool_baseline_proposals())
        altered["normal_tools_baseline_standardized"] = True
        with patch.object(packet, "review_normal_tool_baseline_proposals",
                          return_value=altered):
            with self.assertRaises(packet.B5PacketError):
                packet.build_fixed_b5_task_packet(PY, 1)

    def test_wrong_task_choice_contract_rejected(self):
        plan = deepcopy(packet.build_b5_study_plan())
        plan["tasks"][0]["choices"] = ["UNTRUSTED"]
        with patch.object(packet, "build_b5_study_plan", return_value=plan):
            with self.assertRaises(packet.B5PacketError):
                packet.build_fixed_b5_task_packet(PY, 1)

    def test_wrong_arm_order_rejected(self):
        with patch.object(packet, "b5_arm_order",
                          return_value=("UCIE_V2_ISOLATED_GUIDANCE",)):
            with self.assertRaises(packet.B5PacketError):
                packet.build_fixed_b5_task_packet(PY, 1)

    def test_markdown_does_not_contain_participant_identity_or_results(self):
        p = packet.build_fixed_b5_task_packet(GIT, 1)
        text = packet.render_fixed_b5_task_markdown(p)
        self.assertIn("검수 미리보기", text)
        self.assertIn("실제 참여 관측 0건", text)
        self.assertIn(p["capsule_id"], text)
        self.assertNotIn("정답 행동 코드", text)
