import json
from pathlib import Path
from urllib.parse import parse_qs

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "app" / "templates" / "challenge.html"

CHALLENGE = {
    "id": "browser-sequence-test",
    "challenge_type": "sequence_order",
    "title": "The Royal Sequence Test",
    "category": "Browser Test",
    "difficulty": "Initiate",
    "difficulty_level": 1,
    "description": "Arrange these test items in the correct order.",
    "instruction": "Arrange the items from first to last.",
    "time_limit": 30,
    "ordering_items": [
        {"id": "c", "label": "Third"},
        {"id": "a", "label": "First"},
        {"id": "b", "label": "Second"},
    ],
}

EXPECTED_ORDER = ["a", "b", "c"]


def main():
    errors = []
    submissions = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))

        def mock_api(route):
            request = route.request
            url = request.url

            if url.endswith("/api/player"):
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "royal_id": "TEST-ROYAL",
                        "level": "Unranked",
                        "xp": 0,
                        "royal_tokens": 0,
                    }),
                )
                return

            if url.endswith("/api/stages"):
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "earned_title": "Warrior",
                        "stages": [],
                    }),
                )
                return

            if url.endswith("/api/challenges/next"):
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "completed": False,
                        "stage": {
                            "number": 1,
                            "name": "Browser Test Stage",
                            "title": "Warrior",
                        },
                        "challenge": CHALLENGE,
                    }),
                )
                return

            if url.endswith("/api/challenges/browser-sequence-test/complete"):
                body = parse_qs(request.post_data or "")
                answer = body.get("answer", [""])[0]

                submissions.append({
                    "answer": answer,
                    "time_left": body.get("time_left", [""])[0],
                })

                try:
                    submitted_order = json.loads(answer)
                except (ValueError, TypeError):
                    submitted_order = []

                correct = submitted_order == EXPECTED_ORDER

                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "correct": correct,
                        "message": (
                            "Correct order."
                            if correct
                            else "That order is incorrect."
                        ),
                        "explanation": "Browser test response.",
                        "score": 80 if correct else 0,
                        "xp_awarded": 0,
                        "tokens_awarded": 0,
                        "practice": True,
                    }),
                )
                return

            if url.endswith("/api/player"):
                route.fulfill(status=200, body="{}")
                return

            route.continue_()

        page.route("**/api/**", mock_api)

        # Load the actual challenge template directly. This avoids the
        # authentication redirect while preserving the real frontend code.
        html = TEMPLATE.read_text().replace(
            "{{ csrf|tojson }}",
            '"browser-test-csrf"',
        )

        def load_challenge_page():
            response = page.goto("http://127.0.0.1:8000/login")

            if response is None or response.status != 200:
                raise AssertionError(
                    "Could not reach the local application. "
                    "Check that the server is running."
                )

            page.set_content(html, wait_until="domcontentloaded")
            page.locator(
                "#orderingList .ordering-item"
            ).first.wait_for(timeout=10000)

        load_challenge_page()

        print("\n===== TEST 1: INITIAL RENDERING =====")

        labels = page.locator(
            "#orderingList .ordering-label"
        ).all_text_contents()

        assert labels == ["Third", "First", "Second"], labels
        assert page.locator("#options").is_hidden()
        assert page.locator("#orderingList").is_visible()
        assert page.locator("#submitBtn").is_enabled()

        print("PASS: all items rendered in the supplied initial order.")
        print("PASS: ordinary multiple-choice options are hidden.")

        print("\n===== TEST 2: MOVE CONTROLS =====")

        page.get_by_role(
            "button",
            name="Move First up",
        ).click()

        labels = page.locator(
            "#orderingList .ordering-label"
        ).all_text_contents()

        assert labels == ["First", "Third", "Second"], labels

        page.get_by_role(
            "button",
            name="Move Second up",
        ).click()

        labels = page.locator(
            "#orderingList .ordering-label"
        ).all_text_contents()

        assert labels == ["First", "Second", "Third"], labels

        print("PASS: Move up controls produce the expected order.")

        print("\n===== TEST 3: CORRECT ORDER SUBMISSION =====")

        page.locator("#submitBtn").click()

        page.locator("#result").wait_for(state="visible")

        assert len(submissions) == 1, submissions

        submitted = json.loads(submissions[0]["answer"])
        assert submitted == EXPECTED_ORDER, submitted

        assert page.locator("#resultTitle").inner_text() == (
            "Royal Gate Cleared"
        )

        print("PASS: exact ordered IDs were submitted as JSON.")
        print(f"Submitted order: {submitted}")

        print("\n===== TEST 4: WRONG ORDER REJECTION =====")

        # Reload the same test challenge and submit its incorrect
        # initial order without moving any items.
        load_challenge_page()
        page.locator("#orderingList .ordering-item").first.wait_for()

        page.locator("#submitBtn").click()
        page.locator("#result").wait_for(state="visible")

        assert len(submissions) == 2, submissions

        wrong_order = json.loads(submissions[1]["answer"])
        assert wrong_order == ["c", "a", "b"], wrong_order

        assert page.locator("#resultTitle").inner_text() == (
            "Mission Attempt Recorded"
        )

        print("PASS: an incorrect order received an unsuccessful result.")

        print("\n===== TEST 5: TIMER SUBMISSION =====")

        # Reload and shorten the timer in the browser only.
        load_challenge_page()
        page.locator("#orderingList .ordering-item").first.wait_for()

        page.evaluate(
            """() => {
                stopTimer();
                startTimer(1);
            }"""
        )

        page.wait_for_function(
            "() => document.querySelector('#result').style.display === 'block'",
            timeout=5000,
        )

        assert len(submissions) == 3, submissions

        timed_order = json.loads(submissions[2]["answer"])
        assert timed_order == ["c", "a", "b"], timed_order

        assert submissions[2]["time_left"] == "0"

        print("PASS: timer expiry submitted the current order.")
        print(f"Timed-out order: {timed_order}")

        print("\n===== TEST 6: MEMORY-RECALL TO SEQUENCE-ORDER TRANSITION =====")

        load_challenge_page()

        page.evaluate("""() => {
            const memoryChallenge = {
                id: "browser-memory-test",
                challenge_type: "memory_recall",
                title: "Memory Transition Test",
                category: "Memory",
                memory_sequence: "Crown → River → Torch",
                reveal_duration: 6,
                time_limit: 30,
                instruction: "Recall the sequence.",
                options: [
                    {id: "4", label: "Correct"},
                    {id: "2", label: "Incorrect"}
                ]
            };

            currentChallenge = memoryChallenge;
            renderChallenge(memoryChallenge);
        }""")

        assert page.locator("#submitBtn").is_hidden()
        assert page.locator("#sequence").is_visible()

        page.evaluate("""(challenge) => {
            currentChallenge = challenge;
            renderChallenge(challenge);
        }""", CHALLENGE)

        assert page.locator("#submitBtn").is_visible()
        assert page.locator("#submitBtn").is_enabled()
        assert page.locator("#orderingList").is_visible()

        page.locator("#submitBtn").click()
        page.locator("#result").wait_for(state="visible")

        assert len(submissions) == 4, submissions

        transition_order = json.loads(submissions[3]["answer"])
        assert transition_order == ["c", "a", "b"], transition_order

        print("PASS: interrupted memory reveal was cancelled.")
        print("PASS: sequence-order submit button became visible and usable.")
        print("PASS: sequence order submitted successfully after transition.")

        print("\\n===== TEST 7: BROWSER ERRORS =====")

        assert errors == [], errors

        print("PASS: no uncaught browser JavaScript errors.")

        print("\n===== ALL SEQUENCE-ORDER AND TRANSITION TESTS PASSED =====")
        browser.close()


if __name__ == "__main__":
    main()
