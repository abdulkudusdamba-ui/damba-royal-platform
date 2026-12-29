from app.challenges import (
    get_all_challenges,
    get_challenge,
    serialize_public_challenge,
    validate_challenge_answer,
)


def test_original_catalogue_is_preserved_and_new_mission_is_added():
    challenges = get_all_challenges()

    assert len(challenges) == 22

    ids = [challenge["id"] for challenge in challenges]

    assert len(ids) == len(set(ids))
    assert "mission-022" in ids

    original_ids = {
        f"mission-{number:03d}"
        for number in range(1, 22)
    }
    assert original_ids.issubset(set(ids))

    for challenge in challenges:
        assert challenge["challenge_type"] in (
            "multiple_choice",
            "memory_recall",
        )
        assert challenge["correct_answer"] is not None


def test_public_serializer_includes_type_and_safe_fields():
    challenge = get_challenge("mission-001")

    public = serialize_public_challenge(challenge)

    assert public["id"] == "mission-001"
    assert public["challenge_type"] == "multiple_choice"
    assert public["title"] == challenge["title"]
    assert public["options"] == challenge["options"]


def test_public_serializer_never_exposes_private_answer_data():
    challenge = get_challenge("mission-001")

    public = serialize_public_challenge(challenge)

    private_fields = {
        "correct_answer",
        "explanation",
        "score",
        "xp_correct",
        "tokens_correct",
    }

    assert private_fields.isdisjoint(public.keys())


def test_public_serializer_includes_completion_status_when_requested():
    challenge = get_challenge("mission-001")

    incomplete = serialize_public_challenge(
        challenge,
        completed=False,
    )
    completed = serialize_public_challenge(
        challenge,
        completed=True,
    )

    assert incomplete["completed"] is False
    assert completed["completed"] is True


def test_multiple_choice_validation_preserves_original_answer_ids():
    challenge = get_challenge("mission-001")
    correct_answer = str(challenge["correct_answer"])

    assert validate_challenge_answer(
        challenge,
        correct_answer,
    ) is True

    assert validate_challenge_answer(
        challenge,
        f" {correct_answer} ",
    ) is True

    assert validate_challenge_answer(
        challenge,
        "__wrong_answer__",
    ) is False


def test_unsupported_challenge_types_fail_closed():
    challenge = {
        "challenge_type": "unsupported_future_type",
        "correct_answer": "1",
    }

    assert validate_challenge_answer(challenge, "1") is False


def test_missing_challenge_type_defaults_to_multiple_choice():
    challenge = {
        "correct_answer": "2",
    }

    assert validate_challenge_answer(challenge, "2") is True


def test_memory_recall_mission_has_a_timed_reveal():
    challenge = get_challenge("mission-022")

    assert challenge is not None
    assert challenge["challenge_type"] == "memory_recall"
    assert challenge["reveal_duration"] == 6
    assert challenge["time_limit"] == 30


def test_memory_recall_answer_is_validated_server_side():
    challenge = get_challenge("mission-022")

    assert validate_challenge_answer(challenge, "4") is True
    assert validate_challenge_answer(challenge, "2") is False
    assert validate_challenge_answer(challenge, "99") is False


def test_memory_recall_serializer_does_not_expose_answer():
    challenge = get_challenge("mission-022")
    public = serialize_public_challenge(challenge)

    assert public["challenge_type"] == "memory_recall"
    assert public["reveal_duration"] == 6
    assert public["memory_sequence"] == (
        "Crown → River → Torch → Horse → Drum"
    )

    assert "correct_answer" not in public
    assert "explanation" not in public
    assert "xp_correct" not in public
    assert "tokens_correct" not in public


def make_sequence_order_test_challenge():
    return {
        "id": "test-sequence",
        "challenge_type": "sequence_order",
        "ordering_items": [
            {"id": "crown", "label": "Crown"},
            {"id": "river", "label": "River"},
            {"id": "torch", "label": "Torch"},
            {"id": "horse", "label": "Horse"},
        ],
        "correct_order": ["river", "crown", "torch", "horse"],
        "correct_answer": "private",
        "explanation": "Private explanation.",
        "score": {"correct": 100},
        "xp_correct": 100,
        "tokens_correct": 20,
    }


def test_sequence_order_validation_accepts_only_exact_complete_order():
    import json

    challenge = make_sequence_order_test_challenge()

    answer = json.dumps(["river", "crown", "torch", "horse"])

    assert validate_challenge_answer(challenge, answer) is True


def test_sequence_order_rejects_wrong_order():
    import json

    challenge = make_sequence_order_test_challenge()

    answer = json.dumps(["crown", "river", "torch", "horse"])

    assert validate_challenge_answer(challenge, answer) is False


def test_sequence_order_rejects_missing_items():
    import json

    challenge = make_sequence_order_test_challenge()

    answer = json.dumps(["river", "crown", "torch"])

    assert validate_challenge_answer(challenge, answer) is False


def test_sequence_order_rejects_duplicate_items():
    import json

    challenge = make_sequence_order_test_challenge()

    answer = json.dumps(["river", "crown", "torch", "torch"])

    assert validate_challenge_answer(challenge, answer) is False


def test_sequence_order_rejects_unknown_items():
    import json

    challenge = make_sequence_order_test_challenge()

    answer = json.dumps(["river", "crown", "torch", "unknown"])

    assert validate_challenge_answer(challenge, answer) is False


def test_sequence_order_rejects_malformed_json_and_non_lists():
    challenge = make_sequence_order_test_challenge()

    assert validate_challenge_answer(challenge, "not-json") is False
    assert validate_challenge_answer(challenge, '"river"') is False
    assert validate_challenge_answer(challenge, '{"id":"river"}') is False


def test_sequence_order_rejects_non_string_ids():
    import json

    challenge = make_sequence_order_test_challenge()

    answer = json.dumps(["river", "crown", "torch", 4])

    assert validate_challenge_answer(challenge, answer) is False


def test_sequence_order_serializer_exposes_items_but_not_answer():
    challenge = make_sequence_order_test_challenge()
    public = serialize_public_challenge(challenge)

    assert public["challenge_type"] == "sequence_order"
    assert public["ordering_items"] == challenge["ordering_items"]

    private_fields = {
        "correct_answer",
        "correct_order",
        "explanation",
        "score",
        "xp_correct",
        "tokens_correct",
    }

    assert private_fields.isdisjoint(public.keys())
