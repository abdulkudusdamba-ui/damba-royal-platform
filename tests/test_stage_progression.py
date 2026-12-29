import re
import secrets
import unittest
import os
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.challenges import get_all_challenges, get_challenge
from app.database import SessionLocal
from app.main import app
from app.models import ChallengeAttempt, ChallengeCompletion, Player
from app.stages import STAGES


class StageProgressionTests(unittest.TestCase):

    def setUp(self):
        # Keep test registrations below the shared rate limit without
        # changing production security settings.
        self.registration_rate_limit_patch = patch.dict(
            os.environ,
            {"RATE_LIMIT_REGISTRATION_MAX": "1000"},
        )
        self.registration_rate_limit_patch.start()
        self.addCleanup(self.registration_rate_limit_patch.stop)

        self.client = TestClient(app)
        unique = secrets.token_hex(8)

        self.account = {
            "full_name": "Stage Test Player",
            "email": f"stage-{unique}@example.test",
            "country": "Ghana",
            "alias": f"StageTest{unique}",
            "password": "stage-test-password",
        }

        register_page = self.client.get("/register")
        register_csrf = re.search(
            r'name="csrf" value="([^"]+)"',
            register_page.text,
        ).group(1)

        registered = self.client.post(
            "/auth/register",
            data={
                **self.account,
                "csrf": register_csrf,
            },
            follow_redirects=False,
        )
        self.assertEqual(registered.status_code, 303)

        login_page = self.client.get("/login")
        login_csrf = re.search(
            r'name="csrf" value="([^"]+)"',
            login_page.text,
        ).group(1)

        logged_in = self.client.post(
            "/auth/login",
            data={
                "email": self.account["email"],
                "password": self.account["password"],
                "csrf": login_csrf,
            },
            follow_redirects=False,
        )
        self.assertEqual(logged_in.status_code, 303)

        # Confirm that login established an authenticated session.
        player_response = self.client.get("/api/player")
        self.assertEqual(player_response.status_code, 200)

        # The login form and authenticated endpoints share this session token.
        self.csrf = login_csrf

        with SessionLocal() as session:
            player = session.query(Player).filter_by(
                email=self.account["email"]
            ).one()
            self.player_id = player.id

    def tearDown(self):
        self.client.close()

    def complete_stage_records(self, stage_number):
        stage = next(
            item for item in STAGES
            if item["number"] == stage_number
        )

        with SessionLocal() as session:
            for challenge_id in stage["mission_ids"]:
                existing = session.query(ChallengeCompletion).filter_by(
                    player_id=self.player_id,
                    challenge_id=challenge_id,
                ).first()

                if existing is None:
                    session.add(
                        ChallengeCompletion(
                            player_id=self.player_id,
                            challenge_id=challenge_id,
                        )
                    )

            session.commit()

    def test_new_player_starts_at_stage_one(self):
        response = self.client.get("/api/stages")

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["current_stage"], 1)
        self.assertEqual(data["highest_stage_unlocked"], 1)
        self.assertEqual(data["highest_completed_stage"], 0)
        self.assertEqual(data["earned_title"], "Unranked")

        self.assertTrue(data["stages"][0]["is_unlocked"])
        self.assertTrue(data["stages"][0]["is_current"])
        self.assertFalse(data["stages"][1]["is_unlocked"])
        self.assertFalse(data["stages"][2]["is_unlocked"])

    def test_completing_stage_one_unlocks_stage_two_and_awards_warrior(self):
        self.complete_stage_records(1)

        response = self.client.get("/api/stages")

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["highest_completed_stage"], 1)
        self.assertEqual(data["highest_stage_unlocked"], 2)
        self.assertEqual(data["earned_title"], "Warrior")

        self.assertTrue(data["stages"][0]["is_completed"])
        self.assertTrue(data["stages"][1]["is_unlocked"])
        self.assertFalse(data["stages"][2]["is_unlocked"])

    def test_stage_three_remains_locked_until_stage_two_is_completed(self):
        self.complete_stage_records(1)

        response = self.client.get("/api/stages")
        self.assertEqual(response.json()["highest_stage_unlocked"], 2)

        self.complete_stage_records(2)

        response = self.client.get("/api/stages")

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["highest_completed_stage"], 2)
        self.assertEqual(data["highest_stage_unlocked"], 3)
        self.assertEqual(data["earned_title"], "Champion")
        self.assertTrue(data["stages"][2]["is_unlocked"])

    def test_new_player_receives_first_stage_one_mission(self):
        response = self.client.get("/api/challenges/next")

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertTrue(data["success"])
        self.assertFalse(data["completed"])
        self.assertEqual(data["stage"]["number"], 1)
        self.assertEqual(data["challenge"]["id"], "mission-001")
        self.assertNotIn("answer", data["challenge"])
        self.assertNotIn("correct_answer", data["challenge"])

    def test_next_mission_skips_already_completed_missions(self):
        with SessionLocal() as session:
            session.add(
                ChallengeCompletion(
                    player_id=self.player_id,
                    challenge_id="mission-001",
                )
            )
            session.commit()

        response = self.client.get("/api/challenges/next")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["challenge"]["id"],
            "mission-007",
        )

    def test_selecting_unlocked_stage_two_delivers_its_first_mission(self):
        self.complete_stage_records(1)

        selected = self.client.post(
            "/api/stages/2/select",
            data={"csrf": self.csrf},
        )

        self.assertEqual(selected.status_code, 200)
        self.assertTrue(selected.json()["success"])
        self.assertEqual(selected.json()["current_stage"], 2)

        response = self.client.get("/api/challenges/next")

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertFalse(data["completed"])
        self.assertEqual(data["stage"]["number"], 2)
        self.assertEqual(data["challenge"]["id"], "mission-010")

    def test_completed_stage_can_be_selected_again(self):
        self.complete_stage_records(1)

        selected = self.client.post(
            "/api/stages/1/select",
            data={"csrf": self.csrf},
        )

        self.assertEqual(selected.status_code, 200)
        self.assertTrue(selected.json()["success"])
        self.assertEqual(selected.json()["current_stage"], 1)

    def test_practice_replay_records_attempt_without_rewards_or_progression(self):
        self.complete_stage_records(1)

        challenge = get_challenge("mission-001")
        self.assertIsNotNone(challenge)

        with SessionLocal() as session:
            player = session.query(Player).filter_by(
                id=self.player_id
            ).one()
            original_xp = player.xp or 0
            original_tokens = player.royal_tokens or 0
            original_title = player.level
            original_stage = player.current_stage

        response = self.client.post(
            "/api/challenges/mission-001/complete",
            data={
                "answer": str(challenge["correct_answer"]),
                "time_left": "30",
                "csrf": self.csrf,
                "practice": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertTrue(data["practice"])
        self.assertTrue(data["correct"])
        self.assertEqual(data["score"], 0)
        self.assertEqual(data["xp_awarded"], 0)
        self.assertEqual(data["tokens_awarded"], 0)

        with SessionLocal() as session:
            player = session.query(Player).filter_by(
                id=self.player_id
            ).one()

            self.assertEqual(player.xp or 0, original_xp)
            self.assertEqual(player.royal_tokens or 0, original_tokens)
            self.assertEqual(player.level, original_title)
            self.assertEqual(player.current_stage, original_stage)

            completion_count = session.query(ChallengeCompletion).filter_by(
                player_id=self.player_id,
                challenge_id="mission-001",
            ).count()

            attempt_count = session.query(ChallengeAttempt).filter_by(
                player_id=self.player_id,
                challenge_id="mission-001",
            ).count()

            self.assertEqual(completion_count, 1)
            self.assertEqual(attempt_count, 1)

    def test_stage_mission_list_returns_safe_mission_data(self):
        self.complete_stage_records(1)

        response = self.client.get("/api/stages/1/missions")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["stage"]["number"], 1)
        self.assertEqual(len(data["missions"]), 8)

        first = next(
            mission for mission in data["missions"]
            if mission["id"] == "mission-001"
        )
        self.assertTrue(first["completed"])
        self.assertNotIn("correct_answer", first)

    def test_stage_mission_list_rejects_unselected_stage(self):
        self.complete_stage_records(1)

        response = self.client.get("/api/stages/1/missions")
        self.assertEqual(response.status_code, 200)

        self.client.post(
            "/api/stages/2/select",
            data={"csrf": self.csrf},
        )

        rejected = self.client.get("/api/stages/1/missions")
        self.assertEqual(rejected.status_code, 409)
        self.assertFalse(rejected.json()["success"])

    def test_practice_rejects_completed_mission_from_another_stage(self):
        self.complete_stage_records(1)

        selected = self.client.post(
            "/api/stages/2/select",
            data={"csrf": self.csrf},
        )
        self.assertEqual(selected.status_code, 200)

        challenge = get_challenge("mission-001")
        response = self.client.post(
            "/api/challenges/mission-001/complete",
            data={
                "answer": str(challenge["correct_answer"]),
                "time_left": "30",
                "csrf": self.csrf,
                "practice": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["success"])
        self.assertTrue(response.json()["practice"])
        self.assertIn("unlocked stage", response.json()["error"])

        with SessionLocal() as session:
            self.assertEqual(
                session.query(ChallengeAttempt).filter_by(
                    player_id=self.player_id,
                    challenge_id="mission-001",
                ).count(),
                0,
            )

    def test_practice_is_rejected_for_uncompleted_mission(self):
        challenge = get_challenge("mission-001")

        response = self.client.post(
            "/api/challenges/mission-001/complete",
            data={
                "answer": str(challenge["correct_answer"]),
                "time_left": "30",
                "csrf": self.csrf,
                "practice": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["success"])
        self.assertTrue(response.json()["practice"])
        self.assertIn("only available for completed missions", response.json()["error"])

        with SessionLocal() as session:
            self.assertEqual(
                session.query(ChallengeAttempt).filter_by(
                    player_id=self.player_id,
                    challenge_id="mission-001",
                ).count(),
                0,
            )

    def test_normal_submission_rejects_mission_from_locked_stage(self):
        challenge = get_challenge("mission-010")

        response = self.client.post(
            "/api/challenges/mission-010/complete",
            data={
                "answer": str(challenge["correct_answer"]),
                "time_left": "30",
                "csrf": self.csrf,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["success"])
        self.assertTrue(response.json()["stage_rejected"])
        self.assertIn("selected unlocked stage", response.json()["error"])

        with SessionLocal() as session:
            self.assertEqual(
                session.query(ChallengeAttempt).filter_by(
                    player_id=self.player_id,
                    challenge_id="mission-010",
                ).count(),
                0,
            )

    def test_normal_submission_rejects_unselected_unlocked_stage(self):
        self.complete_stage_records(1)

        # Stage 2 is unlocked, but the player has not selected it.
        challenge = get_challenge("mission-010")

        response = self.client.post(
            "/api/challenges/mission-010/complete",
            data={
                "answer": str(challenge["correct_answer"]),
                "time_left": "30",
                "csrf": self.csrf,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["success"])
        self.assertTrue(response.json()["stage_rejected"])
        self.assertIn("selected unlocked stage", response.json()["error"])

        with SessionLocal() as session:
            self.assertEqual(
                session.query(ChallengeAttempt).filter_by(
                    player_id=self.player_id,
                    challenge_id="mission-010",
                ).count(),
                0,
            )

    def test_normal_submission_still_rejects_completed_mission(self):
        self.complete_stage_records(1)
        challenge = get_challenge("mission-001")

        response = self.client.post(
            "/api/challenges/mission-001/complete",
            data={
                "answer": str(challenge["correct_answer"]),
                "time_left": "30",
                "csrf": self.csrf,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["success"])
        self.assertTrue(response.json()["already_completed"])

    def test_player_cannot_select_a_locked_stage(self):
        response = self.client.post(
            "/api/stages/2/select",
            data={"csrf": self.csrf},
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.json()["success"])

        stages = self.client.get("/api/stages").json()
        self.assertEqual(stages["current_stage"], 1)


if __name__ == "__main__":
    unittest.main()
