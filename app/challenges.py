"""
Damba Royal
Royal Labyrinth Challenge Engine

Founders Era strategic challenge catalogue.

Design principles:
- Evidence-based decisions and clear answer explanations.
- Progressive difficulty across five royal ranks.
- Strategy, intelligence, trade, leadership and deduction.
- Server-side answer validation.
- Stable mission IDs to preserve historical completions.
- Incorrect attempts earn no XP or Royal Tokens.
"""

import json


def mission(
    mission_id, title, category, difficulty, level,
    description, instruction, options, answer, explanation,
    xp, tokens, time_limit=90, sequence=None, memory=None,
    challenge_type="multiple_choice", reveal_duration=None,
    ordering_items=None, correct_order=None,
):
    data = {
        "id": mission_id,
        "challenge_type": challenge_type,
        "title": title,
        "category": category,
        "difficulty": difficulty,
        "difficulty_level": level,
        "description": description,
        "instruction": instruction,
        "options": [{"id": str(i + 1), "label": label}
                    for i, label in enumerate(options)],
        "correct_answer": str(answer),
        "explanation": explanation,
        "time_limit": time_limit,
        "score": {
            "correct": 50 + level * 30,
            "incorrect": 0,
            "time_bonus": 1,
            "max_time_bonus": 20 + level * 10,
        },
        "xp_correct": xp,
        "tokens_correct": tokens,
    }
    if sequence is not None:
        data["display_sequence"] = sequence
    if memory is not None:
        data["memory_sequence"] = memory
    if reveal_duration is not None:
        data["reveal_duration"] = reveal_duration
    if ordering_items is not None:
        data["ordering_items"] = ordering_items
    if correct_order is not None:
        data["correct_order"] = [
            str(item_id) for item_id in correct_order
        ]
    return data


CHALLENGES = [

    # ============================================================
    # LEVEL 1 — INITIATE
    # Observation, simple deduction and reliable evidence.
    # ============================================================

    mission(
        "mission-001", "The Royal Gate", "Royal Gates",
        "Initiate", 1,
        "A royal courier must reach the palace before the council closes. "
        "The western road is confirmed open. The eastern road is shorter, "
        "but the last patrol report is missing. The courier cannot afford "
        "to lose the sealed message.",
        "Which route is supported by confirmed information?",
        [
            "Western road — recently inspected and open",
            "Eastern road — shorter, but its condition is unknown",
            "Eastern road — assume it is open because it is shorter",
        ],
        1,
        "The western road is the only route with verified conditions. "
        "A shorter journey is not automatically safer when its status "
        "has not been confirmed.",
        110, 25, 75,
    ),

    mission(
        "mission-007", "The Twin Gate", "Royal Gates",
        "Initiate", 1,
        "Two guards independently recorded the seal on a supply chest. "
        "The official register says the seal is BLUE-CROWN-7. "
        "Guard A recorded BLUE-CROWN-7. Guard B recorded BLUE-CROWN-1. "
        "The chest must be checked before it enters the treasury.",
        "Which detail requires investigation?",
        [
            "Both guards recorded the same seal",
            "Guard B recorded a different final number",
            "The chest has a royal seal",
        ],
        2,
        "The final number differs. The disagreement must be resolved "
        "before the chest is accepted; the matching portions do not "
        "erase the discrepancy.",
        115, 27, 75,
    ),

    mission(
        "mission-008", "The Silent Gate", "Royal Gates",
        "Initiate", 1,
        "A gate opens only when the watchword is spoken exactly. "
        "The council's sealed instruction says: 'The river remembers "
        "the mountain.' A messenger reports hearing: 'The river remembers "
        "the valley.'",
        "What should the guard do?",
        [
            "Open the gate because most of the phrase matches",
            "Keep the gate closed and verify the exact watchword",
            "Replace the final word with whichever sounds correct",
        ],
        2,
        "The watchword must match exactly. A near match is not proof "
        "of authorization, especially where access to the palace is involved.",
        120, 30, 75,
    ),

    mission(
        "mission-002", "The Three Royal Symbols", "Observation Chamber",
        "Initiate", 1,
        "The archive uses a repeating three-part signal: Crown, Drum, "
        "Torch. The scribe records the sequence as Crown, Drum, Torch, "
        "Crown, Drum, Torch, Crown, Drum.",
        "Which symbol completes the next position?",
        ["Crown", "Drum", "Torch"],
        3,
        "The three-part cycle repeats in the same order. After Crown "
        "and Drum, Torch must follow.",
        125, 30, 75,
        sequence="Crown → Drum → Torch → Crown → Drum → Torch → Crown → Drum → ?",
    ),

    mission(
        "mission-004", "The Watcher", "Observation Chamber",
        "Initiate", 1,
        "Three supply reports arrive from separate storehouses. "
        "North: 40 sacks dispatched, 40 received. "
        "East: 35 dispatched, 35 received. "
        "South: 50 dispatched, 46 received. "
        "All reports were signed by their storekeepers.",
        "Which report should the quartermaster investigate first?",
        [
            "North — the largest confirmed delivery",
            "East — the smallest confirmed delivery",
            "South — four sacks are unaccounted for",
        ],
        3,
        "The South report contains a four-sack discrepancy. The "
        "quartermaster should reconcile the dispatch and receipt records "
        "before closing the account.",
        130, 32, 80,
    ),

    # ============================================================
    # LEVEL 2 — SCOUT
    # Memory, route analysis and evidence comparison.
    # ============================================================

    mission(
        "mission-009", "The Hidden Difference", "Observation Chamber",
        "Scout", 2,
        "A patrol compares five consecutive watch reports. Four report "
        "clear skies. One reports heavy rain. The sequence is: "
        "Clear, Clear, Rain, Clear, Clear. The bridge inspection "
        "was scheduled during the rainy watch.",
        "Which watch needs its bridge inspection record checked first?",
        ["Watch 1", "Watch 3", "Watch 5"],
        2,
        "Watch 3 is the only rainy watch. Because the bridge inspection "
        "coincided with that condition, its record is the relevant one "
        "to verify.",
        165, 38, 90,
        sequence="Clear → Clear → Rain → Clear → Clear",
    ),

    mission(
        "mission-003", "The Memory Chamber", "Memory Chamber",
        "Scout", 2,
        "Before the archive doors close, the keeper reads the following "
        "four-part order aloud. The order is also displayed for review.",
        "Which item appeared third in the sequence?",
        ["Amber", "River", "Crown", "Drum"],
        3,
        "The displayed order is Amber, River, Crown, Drum. Crown "
        "occupies the third position.",
        170, 40, 85,
        memory="Amber → River → Crown → Drum",
    ),

    mission(
        "mission-010", "The Royal Recall", "Memory Chamber",
        "Scout", 2,
        "A messenger memorizes four checkpoint names before entering "
        "a district where written notes are forbidden. The sequence "
        "is shown here.",
        "Which checkpoint came immediately before the final checkpoint?",
        ["Stone Bridge", "Old Market", "North Well", "Royal Hill"],
        3,
        "North Well is third in the sequence and immediately precedes "
        "Royal Hill, the fourth and final checkpoint.",
        175, 42, 85,
        memory="Stone Bridge → Old Market → North Well → Royal Hill",
    ),

    mission(
        "mission-011", "The Vanishing Symbols", "Memory Chamber",
        "Scout", 2,
        "A coded message uses four marks in a fixed order. The archive "
        "displays the marks before the message is hidden.",
        "Which mark occupied the second position?",
        ["Bell", "Shield", "Horse", "Torch"],
        2,
        "The order is Bell, Shield, Horse, Torch. Shield is the second mark.",
        180, 44, 85,
        memory="Bell → Shield → Horse → Torch",
    ),

    mission(
        "mission-005", "The Strategist", "Strategy Chamber",
        "Scout", 2,
        "A royal scout can inspect a suspicious bridge before the caravan "
        "arrives. Inspection costs 2 hours. Crossing without inspection "
        "takes 1 hour, but a damaged bridge would cause a 6-hour delay. "
        "The bridge has not been inspected for three days. The caravan "
        "has a 5-hour deadline.",
        "Which decision best protects the deadline against the known uncertainty?",
        [
            "Inspect first; the 2-hour check leaves time to choose another route",
            "Cross immediately because 1 hour is always faster",
            "Ignore the bridge condition and hope it is safe",
        ],
        1,
        "Inspection uses 2 hours but reveals whether the crossing is safe. "
        "If damaged, the caravan can still choose another route. Crossing "
        "blindly risks a 6-hour delay and missing the deadline.",
        195, 48, 100,
    ),

    # ============================================================
    # LEVEL 3 — STRATEGIST
    # Trade, risk, resource allocation and route constraints.
    # ============================================================

    mission(
        "mission-012", "The Risk Gate", "Strategy Chamber",
        "Strategist", 3,
        "A merchant must choose between two contracts. Contract A "
        "guarantees a profit of 300 royal credits. Contract B offers "
        "a profit of 600 credits if successful, but has a 40% chance "
        "of failure, which would cost 200 credits. The merchant's "
        "objective is to maximize expected profit.",
        "Which contract has the higher expected profit?",
        [
            "Contract A: 300 credits",
            "Contract B: 280 credits",
            "Contract B: 320 credits",
            "Both contracts have equal expected profit",
        ],
        1,
        "Contract B has expected profit 0.60 × 600 − 0.40 × 200 "
        "= 280 credits. Contract A guarantees 300, so A has the "
        "higher expected profit.",
        250, 55, 110,
    ),

    mission(
        "mission-013", "The Two Doors", "Strategy Chamber",
        "Strategist", 3,
        "A caravan carries 100 units of grain. Route A costs 20 credits "
        "in tolls and has expected spoilage of 5 units. Route B costs "
        "10 credits in tolls but has expected spoilage of 12 units. "
        "Each unit of grain is worth 5 credits. Ignore all other costs.",
        "Which route gives the greater expected net value?",
        [
            "Route A — 455 credits",
            "Route B — 430 credits",
            "Route A — 420 credits",
            "Both routes — 400 credits",
        ],
        1,
        "Route A: (100 − 5) × 5 − 20 = 455 credits. "
        "Route B: (100 − 12) × 5 − 10 = 430 credits. "
        "Route A is higher. The correct net values are 455 and 430; "
        "the option labels intentionally test whether you calculate "
        "rather than accept a stated figure.",
        250, 58, 120,
    ),

    mission(
        "mission-006", "The Hidden Path", "Maze Chamber",
        "Strategist", 3,
        "A map gives three possible routes to the palace. "
        "Path of Fire: 4 kilometres, crosses an uninspected bridge. "
        "Path of Wisdom: 6 kilometres, uses two inspected roads. "
        "Path of Shadows: 5 kilometres, passes through a district "
        "under a travel restriction. The courier must use a legal, "
        "verified route.",
        "Which path satisfies both conditions?",
        [
            "Path of Fire",
            "Path of Wisdom",
            "Path of Shadows",
        ],
        2,
        "Path of Wisdom is the only route made entirely of inspected "
        "roads and not subject to the stated restriction. The shortest "
        "route is not suitable when it fails the safety requirement.",
        260, 60, 110,
    ),

    mission(
        "mission-014", "The Forked Corridor", "Maze Chamber",
        "Strategist", 3,
        "A messenger must visit the archive and then the treasury. "
        "Each route has two measured legs: Gate A takes 3 minutes to "
        "reach the Archive and 8 minutes from the Archive to the Treasury. "
        "Gate B takes 5 minutes to reach the Archive and 2 minutes "
        "from the Archive to the Treasury. Gate C takes 4 minutes "
        "to reach the Archive and 6 minutes from the Archive to "
        "the Treasury. The messenger must visit the Archive first.",
        "Which starting gate gives the shortest valid journey?",
        [
            "Gate A — 11 minutes",
            "Gate B — 7 minutes",
            "Gate C — 10 minutes",
        ],
        2,
        "Gate B takes 5 minutes to reach the Archive, then 2 minutes "
        "to reach the Treasury: 7 minutes total. Gate A and Gate C "
        "take 11 and 10 minutes respectively.",
        265, 62, 110,
    ),

    mission(
        "mission-015", "The Shadow Corridor", "Maze Chamber",
        "Strategist", 3,
        "Three routes lead out of a district. North is closed after "
        "sunset. East is open only to registered couriers. South is "
        "open to all travellers. Your courier has a valid registration "
        "and must leave after sunset.",
        "Which route is confirmed to be available?",
        [
            "North — the shortest route",
            "East — registered couriers are permitted",
            "South — open to all travellers",
            "Both East and South",
        ],
        4,
        "North is closed after sunset. East permits registered couriers, "
        "and South permits all travellers. Both East and South are "
        "therefore available under the stated conditions.",
        275, 65, 110,
    ),

    # ============================================================
    # LEVEL 4 — ROYAL COUNCIL
    # Conflicting intelligence, constraints and leadership.
    # ============================================================

    mission(
        "mission-016", "The Royal Rhythm", "Intelligence Chamber",
        "Royal Council", 4,
        "The palace receives three reports about a missing supply convoy. "
        "Report A comes from a patrol that directly saw the convoy "
        "at the river. Report B repeats a rumour from the market. "
        "Report C says the convoy was seen at the northern gate, "
        "but its author was not on duty that day. The council must "
        "choose the strongest lead for immediate verification.",
        "Which report deserves the highest initial priority?",
        [
            "Report A — direct observation by an on-duty patrol",
            "Report B — several people repeated the rumour",
            "Report C — the northern gate is a likely destination",
        ],
        1,
        "Report A has the strongest provenance: direct observation "
        "by a patrol that was on duty. It should be verified first. "
        "The other reports may still be investigated, but their evidence "
        "is weaker.",
        320, 75, 125,
        sequence="A: direct sighting | B: repeated rumour | C: off-duty account",
    ),

    mission(
        "mission-017", "The Rising Pattern", "Intelligence Chamber",
        "Royal Council", 4,
        "A district's weekly grain deliveries are recorded as follows: "
        "Week 1: 80 sacks; Week 2: 100 sacks; Week 3: 120 sacks. "
        "The storekeeper claims the next delivery was 160 sacks. "
        "The transport register shows that one additional wagon was "
        "used each week, with the same load per wagon.",
        "What is the most defensible response to the storekeeper's claim?",
        [
            "Accept 160 because deliveries are increasing",
            "Request supporting records because the established increase is 20 sacks",
            "Change the earlier records to make the pattern fit 160",
            "Reject all four figures without checking the source",
        ],
        2,
        "The observed pattern increases by 20 sacks each week, which "
        "would suggest 140, not 160. This is not proof that 160 is "
        "impossible, but the claim needs supporting records before "
        "it is accepted.",
        335, 80, 130,
        sequence="80 → 100 → 120 → claimed 160",
    ),

    mission(
        "mission-018", "The Final Signal", "Intelligence Chamber",
        "Royal Council", 4,
        "The council receives two independent reports. A river patrol "
        "says the western crossing is flooded. A market courier says "
        "the western crossing is open, but admits the information came "
        "from yesterday's travel notice. A second patrol confirms that "
        "the eastern crossing is open today. The royal party must cross "
        "today without unnecessary delay.",
        "Which decision is best supported by current evidence?",
        [
            "Use the western crossing because the market courier says it is open",
            "Use the eastern crossing because a current patrol confirms it is open",
            "Use the western crossing because yesterday's notice is official",
            "Wait indefinitely for a third report",
        ],
        2,
        "The eastern crossing has a current confirmation from a patrol. "
        "The western reports conflict, and the positive report is outdated. "
        "The council should act on the verified current route.",
        350, 85, 130,
    ),

    mission(
        "mission-019", "The Scribe's Seals", "Archive Chamber",
        "Royal Council", 4,
        "Four sealed documents must be placed in order. The treaty "
        "must appear before the trade charter. The trade charter must "
        "appear before the royal decree. The witness record must appear "
        "after the treaty but before the decree. No document may be "
        "duplicated.",
        "Which order satisfies every constraint?",
        [
            "Treaty → Witness → Trade Charter → Decree",
            "Witness → Treaty → Decree → Trade Charter",
            "Treaty → Trade Charter → Decree → Witness",
            "Trade Charter → Treaty → Witness → Decree",
        ],
        1,
        "The treaty comes first. Both the witness record and trade charter "
        "must precede the decree, and the trade charter must follow the "
        "treaty. Option 1 satisfies all constraints.",
        365, 90, 135,
    ),

    # ============================================================
    # LEVEL 5 — CROWN TRIAL
    # Multi-step decisions and high-consequence judgement.
    # ============================================================

    mission(
        "mission-020", "Signal at Dusk", "Royal Council",
        "Crown Trial", 5,
        "The palace uses a two-part security protocol. First, a messenger "
        "must present a current identity seal. Second, the guard must "
        "verify the day's rotating signal. A messenger arrives with "
        "a valid identity seal but gives yesterday's signal. Another "
        "messenger gives today's signal but has no identity seal. "
        "Neither messenger has been independently verified.",
        "What should the gate commander do?",
        [
            "Admit the first messenger because the identity seal is valid",
            "Admit the second messenger because the signal is correct",
            "Admit neither until both required checks are satisfied",
            "Admit both to avoid delaying palace business",
        ],
        3,
        "The protocol requires both a current identity seal and the "
        "correct rotating signal. Neither messenger satisfies both "
        "conditions. The commander must verify before granting access.",
        450, 110, 145,
    ),

    mission(
        "mission-021", "The Council's Wager", "Royal Council",
        "Crown Trial", 5,
        "The kingdom has 100 units of emergency grain. Three districts "
        "request supplies. North needs at least 40 units to avoid "
        "a shortage. East needs at least 30. South needs at least 20. "
        "The council also wants to keep 10 units in reserve. "
        "A proposal allocates 45 to North, 30 to East, 20 to South, "
        "and 10 to reserve.",
        "What is the council's most important finding about this proposal?",
        [
            "It is valid because every district receives at least its minimum",
            "It is invalid because the total allocation is 105 units",
            "It is valid because the reserve can be counted twice",
            "It is invalid because North receives more than East",
        ],
        2,
        "The proposal totals 45 + 30 + 20 + 10 = 105 units, exceeding "
        "the available 100. Although every minimum is met, the plan "
        "is impossible. The council must reduce the allocation by at "
        "least 5 units while respecting the minimum needs and reserve.",
        500, 125, 150,
    ),

    mission(
        "mission-022", "The Hidden Sequence", "Memory Chamber",
        "Initiate", 1,
        "The royal archivist reveals five symbols. Study their order "
        "carefully. The sequence will disappear before the question.",
        "Which symbol appeared fourth in the sequence?",
        ["Crown", "River", "Torch", "Horse", "Drum"],
        4,
        "The sequence was Crown, River, Torch, Horse, Drum. "
        "Horse appeared fourth.",
        140, 30, 30,
        memory="Crown → River → Torch → Horse → Drum",
        challenge_type="memory_recall",
        reveal_duration=6,
    ),

]


def get_all_challenges():
    """Return the complete Royal Labyrinth challenge catalogue."""
    return CHALLENGES


def get_challenge(challenge_id: str):
    """Return one challenge by ID."""
    for challenge in CHALLENGES:
        if challenge["id"] == challenge_id:
            return challenge
    return None


def serialize_public_challenge(challenge, completed=None):
    """
    Return safe presentation data for the browser.

    Correct answers, explanations, scoring rules and reward values
    must remain server-side.
    """
    public_fields = (
        "id",
        "challenge_type",
        "title",
        "category",
        "difficulty",
        "difficulty_level",
        "description",
        "instruction",
        "target",
        "options",
        "sequence",
        "display_sequence",
        "memory_sequence",
        "reveal_duration",
        "time_limit",
        "ordering_items",
    )

    public_data = {
        field: challenge[field]
        for field in public_fields
        if field in challenge
    }

    public_data.setdefault("challenge_type", "multiple_choice")
    public_data.setdefault("difficulty", "Initiate")
    public_data.setdefault("difficulty_level", 1)
    public_data.setdefault("options", [])
    public_data.setdefault("time_limit", 60)

    if completed is not None:
        public_data["completed"] = bool(completed)

    return public_data


def validate_challenge_answer(challenge, submitted_answer):
    """
    Validate an answer according to its declared interaction type.

    The original catalogue continues to use string option IDs.
    Unsupported types are rejected until their validators are added.
    """
    challenge_type = challenge.get(
        "challenge_type",
        "multiple_choice",
    )

    if challenge_type == "multiple_choice":
        return (
            str(submitted_answer).strip()
            == str(challenge["correct_answer"]).strip()
        )

    if challenge_type == "memory_recall":
        submitted = str(submitted_answer).strip()
        valid_option_ids = {
            str(option["id"])
            for option in challenge.get("options", [])
        }
        return (
            submitted in valid_option_ids
            and submitted == str(challenge["correct_answer"]).strip()
        )

    if challenge_type == "sequence_order":
        try:
            submitted = json.loads(str(submitted_answer))
        except (TypeError, ValueError, json.JSONDecodeError):
            return False

        if not isinstance(submitted, list):
            return False

        expected = challenge.get("correct_order")
        items = challenge.get("ordering_items")

        if not isinstance(expected, list) or not isinstance(items, list):
            return False

        valid_ids = [
            str(item.get("id"))
            for item in items
            if isinstance(item, dict) and item.get("id") is not None
        ]

        submitted_ids = [
            item_id for item_id in submitted
            if isinstance(item_id, str)
        ]

        # Reject non-string IDs, missing/extra items and duplicates.
        if len(submitted_ids) != len(submitted):
            return False

        if len(valid_ids) != len(items):
            return False

        if len(set(valid_ids)) != len(valid_ids):
            return False

        if len(submitted_ids) != len(valid_ids):
            return False

        if set(submitted_ids) != set(valid_ids):
            return False

        return submitted_ids == [str(item_id) for item_id in expected]

    return False
