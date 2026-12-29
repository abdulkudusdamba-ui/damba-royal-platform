import os
import re
import tempfile
from pathlib import Path

TEST_DATABASE = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(TEST_DATABASE.name) / 'test.db'}"
os.environ["SESSION_SECRET_KEY"] = "test-only-session-secret-for-isolated-tests"
os.environ["DAMBA_ADMIN_EMAILS"] = "admin@example.com"
os.environ["DAMBA_LIVESTOCK_ADMIN_EMAILS"] = "stock@example.com"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ecosystem import SECTIONS
from app.challenges import get_challenge, get_all_challenges
from app.database import SessionLocal
from app.models import Player, NewsPost, CatalogItem, Enquiry


def register(client, email, alias):
    token = csrf(client, "/register")
    client.post("/auth/register", data={
        "full_name": "T " + alias, "email": email, "country": "Ghana",
        "alias": alias, "password": "pass1234", "csrf": token})
    client.post("/auth/login", data={
        "email": email, "password": "pass1234", "csrf": csrf(client, "/login")})


def csrf(client, path="/ecosystem/resort"):
    return re.search(r'name="csrf" value="([^"]+)"', client.get(path).text).group(1)


@pytest.fixture(scope="module")
def cleanup():
    yield
    db = SessionLocal()
    emails = ["admin@example.com", "stock@example.com", "user@example.com"]
    ids = [p.id for p in db.query(Player).filter(Player.email.in_(emails))]
    db.query(Enquiry).filter(Enquiry.player_id.in_(ids)).delete(synchronize_session=False)
    db.query(CatalogItem).filter(CatalogItem.name.like("TEST%")).delete(synchronize_session=False)
    db.query(NewsPost).filter(NewsPost.title.like("TEST%")).delete(synchronize_session=False)
    db.query(Player).filter(Player.id.in_(ids)).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_all_pages_and_links(cleanup):
    c = TestClient(app)
    assert "dambaroyal@gmail.com" in c.get("/").text
    assert c.get("/ecosystem").status_code == 200
    for slug in SECTIONS:
        r = c.get(f"/ecosystem/{slug}")
        assert r.status_code == 200
        assert "Current availability" in r.text
    assert c.get("/ecosystem/nope").status_code == 404

    register(c, "user@example.com", "testuser1")
    dash = c.get("/dashboard")
    assert dash.status_code == 200
    assert "Royal News" in dash.text and "under development" in dash.text
    assert "Royal Genuine Crown Galaxy" in dash.text
    assert "/ecosystem/crown-galaxy" in dash.text
    assert "Global Leaderboard" not in dash.text
    for href in set(re.findall(r'href="(/[^"#]*)"', dash.text)):
        if href == "/auth/logout":
            continue
        assert c.get(href, follow_redirects=False).status_code in (200, 303, 403), href
    assert c.get("/challenge").status_code == 200


def test_crown_galaxy_is_a_separate_development_destination():
    assert "crown-galaxy" in SECTIONS
    section = SECTIONS["crown-galaxy"]
    assert section["title"] == "Royal Genuine Crown Galaxy"
    assert section["status"] == "Under development"
    assert section["enquiry"] is False

    page = TestClient(app).get("/ecosystem/crown-galaxy")
    assert page.status_code == 200
    assert "Royal Genuine Crown Galaxy" in page.text
    assert "not yet operational" in page.text


def test_auth_csrf_and_post_logout():
    c = TestClient(app)
    token = csrf(c, "/register")
    account = {
        "full_name": "CSRF Test",
        "email": "csrf@example.com",
        "country": "Ghana",
        "alias": "csrftest",
        "password": "pass1234",
    }
    assert c.post("/auth/register", data=account).status_code == 403
    assert c.post(
        "/auth/register",
        data={**account, "csrf": token},
        follow_redirects=False,
    ).status_code == 303
    login_token = csrf(c, "/login")
    assert c.post(
        "/auth/login",
        data={"email": account["email"], "password": account["password"]},
    ).status_code == 403
    assert c.post(
        "/auth/login",
        data={"email": account["email"], "password": account["password"], "csrf": login_token},
        follow_redirects=False,
    ).status_code == 303
    assert c.get("/auth/logout").status_code == 405
    assert c.post("/auth/logout").status_code == 403
    assert c.post(
        "/auth/logout",
        data={"csrf": csrf(c, "/dashboard")},
        follow_redirects=False,
    ).status_code == 303
    assert c.get("/api/player").json() == {"error": "Not authenticated"}


def test_training_challenge_requires_csrf_and_preserves_progress():
    c = TestClient(app)
    register(c, "challenge@example.com", "testchallenge")

    challenge = c.get("/api/challenges/next").json()["challenge"]

    # Public mission data must never disclose private answer information.
    assert "correct_answer" not in challenge
    assert "explanation" not in challenge
    assert "difficulty" in challenge
    assert "difficulty_level" in challenge

    challenge_id = challenge["id"]
    answer = str(get_challenge(challenge_id)["correct_answer"])

    # A failed answer is recorded but gives no rewards.
    wrong_form = {
        "answer": "__definitely_wrong_answer__",
        "time_left": "30",
    }

    assert c.post(
        f"/api/challenges/{challenge_id}/complete",
        data=wrong_form,
    ).status_code == 403

    failed = c.post(
        f"/api/challenges/{challenge_id}/complete",
        data={**wrong_form, "csrf": csrf(c, "/dashboard")},
    )
    assert failed.status_code == 200
    assert failed.json()["success"] is True
    assert failed.json()["correct"] is False
    assert failed.json()["xp_awarded"] == 0
    assert failed.json()["tokens_awarded"] == 0

    # Another failed attempt is allowed and the same mission remains next.
    failed_again = c.post(
        f"/api/challenges/{challenge_id}/complete",
        data={**wrong_form, "csrf": csrf(c, "/dashboard")},
    )
    assert failed_again.status_code == 200
    assert failed_again.json()["correct"] is False

    next_after_failures = c.get("/api/challenges/next").json()["challenge"]
    assert next_after_failures["id"] == challenge_id

    # A correct retry completes the mission but earns no rewards.
    correct_form = {"answer": answer, "time_left": "30"}
    completed = c.post(
        f"/api/challenges/{challenge_id}/complete",
        data={**correct_form, "csrf": csrf(c, "/dashboard")},
    )
    assert completed.status_code == 200
    assert completed.json()["correct"] is True
    assert completed.json()["first_attempt"] is False
    assert completed.json()["score"] == 0
    assert completed.json()["xp_awarded"] == 0
    assert completed.json()["tokens_awarded"] == 0

    # A successful mission cannot be rewarded again.
    duplicate = c.post(
        f"/api/challenges/{challenge_id}/complete",
        data={**correct_form, "csrf": csrf(c, "/dashboard")},
    )
    assert duplicate.json()["already_completed"] is True

    next_after_success = c.get("/api/challenges/next").json()["challenge"]
    assert next_after_success["id"] != challenge_id


def test_enquiry_requires_login_and_csrf():
    anon = TestClient(app)
    r = anon.post("/ecosystem/resort/enquiry", data={"message": "x"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
    c = TestClient(app)
    register(c, "user@example.com", "testuser1")
    assert c.post("/ecosystem/resort/enquiry", data={"message": "x", "csrf": "bad"}).status_code == 403
    ok = c.post("/ecosystem/resort/enquiry", data={"message": "hi", "csrf": csrf(c)},
                follow_redirects=False)
    assert ok.status_code == 303


def test_admin_protection():
    anon = TestClient(app)
    assert anon.get("/admin/news", follow_redirects=False).status_code == 303
    user = TestClient(app)
    register(user, "user@example.com", "testuser1")
    for path in ("/admin/news", "/admin/catalog/livestock", "/admin/catalog/luxury", "/admin/enquiries"):
        assert user.get(path).status_code == 403
    assert user.post("/admin/news", data={"title": "TEST", "body": "b", "csrf": csrf(user)}).status_code == 403


def test_news_admin_flow():
    c = TestClient(app)
    register(c, "admin@example.com", "testadmin1")
    assert c.get("/admin/news").status_code == 200
    r = c.post("/admin/news", data={"title": "TEST post", "body": "hello", "category": "Resort",
                                    "published": "1", "csrf": csrf(c, "/admin/news")})
    assert r.status_code == 200
    assert "TEST post" in c.get("/dashboard").text
    post = SessionLocal().query(NewsPost).filter(NewsPost.title == "TEST post").one()
    c.post(f"/admin/news/{post.id}/toggle", data={"csrf": csrf(c, "/admin/news")})
    assert "TEST post" not in c.get("/dashboard").text
    assert c.post(f"/admin/news/{post.id}/toggle", data={"csrf": "bad"}).status_code == 403


def test_livestock_admin_scope():
    c = TestClient(app)
    register(c, "stock@example.com", "teststock1")
    assert c.get("/admin/catalog/livestock").status_code == 200
    assert c.get("/admin/catalog/luxury").status_code == 403
    assert c.get("/admin/news").status_code == 403
    r = c.post("/admin/catalog/livestock", data={
        "name": "TEST cow", "status": "available", "published": "1",
        "csrf": csrf(c, "/admin/catalog/livestock")})
    assert r.status_code == 200
    page = c.get("/ecosystem/livestock").text
    assert "TEST cow" in page and "Available" in page

def test_royal_labyrinth_catalogue_integrity():
    challenges = get_all_challenges()

    expected_ids = [
        "mission-001", "mission-007", "mission-008",
        "mission-002", "mission-004", "mission-009",
        "mission-003", "mission-010", "mission-011",
        "mission-005", "mission-012", "mission-013",
        "mission-006", "mission-014", "mission-015",
        "mission-016", "mission-017", "mission-018",
        "mission-019", "mission-020", "mission-021",
        "mission-022",
    ]

    assert [c["id"] for c in challenges] == expected_ids
    assert len({c["id"] for c in challenges}) == 22

    original_challenges = [
        challenge for challenge in challenges
        if challenge["id"] != "mission-022"
    ]
    levels = [c["difficulty_level"] for c in original_challenges]
    assert levels == sorted(levels)
    assert set(levels) == {1, 2, 3, 4, 5}

    memory_mission = next(
        c for c in challenges if c["id"] == "mission-022"
    )
    assert memory_mission["difficulty_level"] == 1

    for challenge in challenges:
        assert challenge["difficulty"]
        assert challenge["description"]
        assert challenge["instruction"]
        assert challenge["explanation"]
        assert challenge["options"]

        option_ids = {option["id"] for option in challenge["options"]}
        assert str(challenge["correct_answer"]) in option_ids

        assert challenge["xp_correct"] > 0
        assert challenge["tokens_correct"] > 0

    missions = {c["id"]: c for c in challenges}
    assert missions["mission-014"]["correct_answer"] == "2"
    assert missions["mission-017"]["correct_answer"] == "2"
