"""Royal Labyrinth stage definitions and progression rules."""

STAGES = (
    {
        "number": 1,
        "id": "warriors-awakening",
        "name": "The Warrior's Awakening",
        "title": "Warrior",
        "description": (
            "Royal Gates, Observation and Memory. "
            "Observe carefully, remember information, identify "
            "inconsistencies and make sound decisions."
        ),
        "mission_ids": (
            "mission-001",
            "mission-007",
            "mission-008",
            "mission-002",
            "mission-004",
            "mission-009",
            "mission-003",
            "mission-022",
        ),
    },
    {
        "number": 2,
        "id": "path-of-champions",
        "name": "The Path of Champions",
        "title": "Champion",
        "description": (
            "Memory, Strategy and Maze. Apply strategy, evaluate risks, "
            "solve route problems and make decisions under pressure."
        ),
        "mission_ids": (
            "mission-010",
            "mission-011",
            "mission-005",
            "mission-012",
            "mission-013",
            "mission-006",
            "mission-014",
            "mission-015",
        ),
    },
    {
        "number": 3,
        "id": "royal-council",
        "name": "The Royal Council",
        "title": "Royal Strategist",
        "description": (
            "Intelligence, Archive and Royal Council. Evaluate evidence, "
            "detect unreliable information, solve complex problems and "
            "make responsible decisions."
        ),
        "mission_ids": (
            "mission-016",
            "mission-017",
            "mission-018",
            "mission-019",
            "mission-020",
            "mission-021",
        ),
    },
)

STAGE_BY_NUMBER = {
    stage["number"]: stage
    for stage in STAGES
}


def validate_stage_catalogue(challenges):
    """Ensure every challenge belongs to exactly one stage."""
    challenge_ids = [challenge["id"] for challenge in challenges]
    assigned_ids = [
        mission_id
        for stage in STAGES
        for mission_id in stage["mission_ids"]
    ]

    if len(challenge_ids) != len(set(challenge_ids)):
        raise ValueError("Challenge catalogue contains duplicate mission IDs.")

    if len(assigned_ids) != len(set(assigned_ids)):
        raise ValueError("A mission is assigned to more than one stage.")

    if set(challenge_ids) != set(assigned_ids):
        missing = sorted(set(challenge_ids) - set(assigned_ids))
        unknown = sorted(set(assigned_ids) - set(challenge_ids))
        raise ValueError(
            f"Stage catalogue mismatch. Missing: {missing}; unknown: {unknown}"
        )

    return True


def completed_stage_number(completed_ids):
    """Return the highest consecutively completed stage, or zero."""
    completed_ids = set(completed_ids)
    highest_completed = 0

    for stage in STAGES:
        if set(stage["mission_ids"]).issubset(completed_ids):
            highest_completed = stage["number"]
        else:
            break

    return highest_completed


def progression_for(completed_ids):
    """Calculate unlocked stages and the earned royal title."""
    completed = completed_stage_number(completed_ids)
    highest_unlocked = min(completed + 1, len(STAGES))

    title = (
        STAGE_BY_NUMBER[completed]["title"]
        if completed
        else "Unranked"
    )

    return {
        "highest_completed_stage": completed,
        "highest_stage_unlocked": highest_unlocked,
        "earned_title": title,
        "all_stages_completed": completed == len(STAGES),
    }


def get_stage(stage_number):
    """Return a stage by number, or None if it does not exist."""
    return STAGE_BY_NUMBER.get(stage_number)


def get_stage_for_mission(challenge_id):
    """Return the stage containing a mission, or None."""
    for stage in STAGES:
        if challenge_id in stage["mission_ids"]:
            return stage
    return None


def stage_progress(stage, completed_ids):
    """Return mission completion counts for one stage."""
    completed = set(completed_ids)
    total = len(stage["mission_ids"])
    count = sum(
        mission_id in completed
        for mission_id in stage["mission_ids"]
    )

    return {
        "total_missions": total,
        "completed_missions": count,
        "remaining_missions": total - count,
        "is_completed": count == total,
    }
