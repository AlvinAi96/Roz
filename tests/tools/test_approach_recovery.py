import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from roz.tools.planning.single.approach import descent_near_goal
from roz.tools.planning.single.approach_recovery import eligible, initial_cap, recover
from roz.tools.action.single.tracking import approach_over_budget


class DescentSettleTests(unittest.TestCase):
    def test_requires_actual_near_terminal_stop_without_collision(self):
        plan = dict(
            status="PASS",
            plan_id="plan",
            target_pose={"frame": "base"},
            contact_region={"candidate_id": "target"},
            waypoints=[[0], [1]],
        )
        stopped = dict(
            plan_id="plan",
            status="FAIL",
            stop_code="step_limit",
            actual_steps=155,
            contacts=[],
            final_joint_error_rad=0.002506,
            position_error_m=0.00056,
            orientation_error_rad=0.00213,
        )
        self.assertTrue(descent_near_goal(plan, stopped))
        rejected = (
            dict(plan_id="other"),
            dict(stop_code="stalled"),
            dict(actual_steps=0),
            dict(contacts=[{"source": "可见障碍"}]),
            dict(position_error_m=0.005),
            dict(orientation_error_rad=0.03),
            dict(final_joint_error_rad=0.02),
        )
        for change in rejected:
            with self.subTest(change=change):
                self.assertFalse(descent_near_goal(plan, {**stopped, **change}))
        self.assertFalse(descent_near_goal({**plan, "held_profile": {"opening_m": 0.06}}, stopped))


class ApproachRecoveryTests(unittest.TestCase):
    def test_only_motion_stops_with_remaining_budget_allow_recovery(self):
        state = Mock()
        state.remaining.return_value = 124
        for reason in ("step_limit", "stalled", "pace_limit"):
            self.assertTrue(eligible(state, {"stop_code": reason, "actual_steps": 2}))
            self.assertFalse(eligible(state, {"stop_code": reason, "actual_steps": 0}))
        self.assertFalse(eligible(state, {"actual_steps": 5, "status": "FAIL"}))
        state.remaining.return_value = 123
        self.assertFalse(eligible(state, {"stop_code": "step_limit", "actual_steps": 20}))
        for remaining, cap in ((600, 400), (375, 251), (123, 400)):
            state.remaining.return_value = remaining
            self.assertEqual(initial_cap(state), cap)

    def test_pace_estimate_ignores_short_paths_and_early_waypoints(self):
        self.assertFalse(approach_over_budget(90, 8, 87, 400))
        self.assertFalse(approach_over_budget(130, 13, 20, 400))
        self.assertFalse(approach_over_budget(130, 40, 87, 400))
        self.assertTrue(approach_over_budget(130, 15, 87, 400))

    def test_recovery_keeps_identity_and_checks_different_pose_before_motion(self):
        state = Mock(
            runtime=SimpleNamespace(
                backend=SimpleNamespace(
                    grasp_prior={
                        "maximum_opening_m": 0.08,
                    }
                )
            )
        )
        observation = {"candidate_id": "old", "camera": "any-camera", "target": "selected"}
        pose = {"position": [0.3, 0, 0.2], "quaternion_wxyz": [1, 0, 0, 0]}
        plan = {"target_pose": pose, "plan_id": "old-plan"}
        alternative = {**pose, "position": [0.32, 0, 0.2]}
        choices = [
            {"approach_pose": pose, "grasp_pose": pose},
            {"approach_pose": alternative, "grasp_pose": alternative},
        ]
        rank = Mock(return_value=([], choices))
        state.match.return_value = {"status": "UNKNOWN"}
        self.assertEqual(
            recover(state, 41, observation, plan, rank_grasps=rank)[0]["status"], "UNKNOWN"
        )
        state.call.assert_not_called()
        state.move.assert_not_called()

        state.match.return_value = {"status": "PASS", "candidate_id": "new-view"}
        state.remaining.return_value = 180
        checked_plan = {"plan_id": "checked-plan"}
        state.call.side_effect = [
            {"status": "PASS", "candidates": choices},
            {"status": "PASS", "plan": checked_plan},
        ]
        state.move.return_value = {"status": "PASS"}
        with patch("roz.functions.evidence.evidence.sample", return_value={"opening": 0.079}):
            execution, candidate_id, checked = recover(
                state, 41, observation, plan, rank_grasps=rank
            )
        state.match.assert_called_with(41, "old", "before_grasp", "any-camera", "selected")
        state.call.assert_called_with(
            "approach_retry_plan",
            "plan_candidates",
            candidates=[{"target_pose": alternative, "preview_grasp": alternative}],
        )
        state.move.assert_called_once_with("approach_retry", checked_plan, -1, 80)
        self.assertEqual(
            (execution["status"], candidate_id, checked), ("PASS", "new-view", checked_plan)
        )
