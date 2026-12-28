import os

from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.middleware import OriginCSRFMiddleware, SharedRateLimitMiddleware
from app.models import Player, ChallengeAttempt, ChallengeCompletion
from app.routes.auth import router as auth_router
from app.csrf import csrf_token, verify_csrf
from app.routes.ecosystem import (
    router as ecosystem_router,
    can_manage_catalog,
    is_admin,
    published_news,
    seed_news,
    LoginRequired,
)
from app.routes.live import router as live_router
from app.routes.live_match import router as live_match_router
from app.challenges import get_all_challenges, get_challenge


session_secret = os.getenv("SESSION_SECRET_KEY")
if not session_secret or len(session_secret.encode("utf-8")) < 32:
    raise RuntimeError("SESSION_SECRET_KEY must contain at least 32 bytes.")

app = FastAPI(title="Damba Royal")


@app.exception_handler(LoginRequired)
async def login_required_handler(request: Request, exc: LoginRequired):
    return RedirectResponse(url="/login", status_code=303)
app.add_middleware(SharedRateLimitMiddleware)
app.add_middleware(OriginCSRFMiddleware)
production_environment = os.getenv("APP_ENV", "development").lower() == "production"


# =========================================================
# SESSIONS
# =========================================================

app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    max_age=int(os.getenv("SESSION_MAX_AGE_SECONDS", "3600")),
    same_site="lax",
    https_only=production_environment
    or os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
)


# =========================================================
# STATIC FILES
# =========================================================

app.mount(
    "/static",
    StaticFiles(directory="app/static"),
    name="static"
)


# =========================================================
# TEMPLATES
# =========================================================

templates = Jinja2Templates(
    directory="app/templates"
)


# =========================================================
# HOME
# =========================================================

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# =========================================================
# LOGIN PAGE
# =========================================================

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"csrf": csrf_token(request)}
    )


# =========================================================
# REGISTER PAGE
# =========================================================

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"csrf": csrf_token(request)}
    )


# =========================================================
# PLAYER DASHBOARD
# =========================================================

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):

    player_id = request.session.get("player_id")

    if not player_id:

        return RedirectResponse(
            url="/login",
            status_code=303
        )

    db = SessionLocal()

    try:

        player = (
            db.query(Player)
            .filter(Player.id == player_id)
            .first()
        )

        if not player:

            request.session.clear()

            return RedirectResponse(
                url="/login",
                status_code=303
            )

        seed_news(db)

        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={
                "player": player,
                "csrf": csrf_token(request),
                "news": published_news(db),
                "is_admin": is_admin(player),
                "can_livestock": can_manage_catalog(player, "livestock"),
            }
        )

    finally:

        db.close()


# =========================================================
# ROYAL LABYRINTH PAGE
# =========================================================

@app.get("/challenge", response_class=HTMLResponse)
async def challenge(request: Request):

    player_id = request.session.get("player_id")

    if not player_id:

        return RedirectResponse(
            url="/login",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="challenge.html",
        context={"csrf": csrf_token(request)}
    )


# =========================================================
# NEXT ROYAL LABYRINTH MISSION
# =========================================================

@app.get("/api/challenges/next")
async def get_next_challenge(request: Request):

    # -----------------------------------------------------
    # AUTHENTICATION
    # -----------------------------------------------------

    player_id = request.session.get("player_id")

    if not player_id:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)


    # -----------------------------------------------------
    # DATABASE
    # -----------------------------------------------------

    db = SessionLocal()

    try:

        # -------------------------------------------------
        # FIND COMPLETED MISSIONS
        # -------------------------------------------------

        completed_missions = (
            db.query(ChallengeCompletion.challenge_id)
            .filter(
                ChallengeCompletion.player_id == player_id
            )
            .all()
        )

        completed_ids = {
            completion.challenge_id
            for completion in completed_missions
        }


        # -------------------------------------------------
        # FIND FIRST UNCOMPLETED MISSION
        # -------------------------------------------------

        for challenge_data in get_all_challenges():

            challenge_id = challenge_data["id"]

            if challenge_id not in completed_ids:

                # -----------------------------------------
                # NEVER SEND CORRECT ANSWER TO BROWSER
                # -----------------------------------------

                public_challenge = {

                    "id": challenge_data["id"],

                    "title": challenge_data["title"],

                    "category": challenge_data["category"],

                    "difficulty": challenge_data.get("difficulty", "Initiate"),

                    "difficulty_level": challenge_data.get("difficulty_level", 1),

                    "description": challenge_data["description"],

                    "instruction": challenge_data["instruction"],

                    "target": challenge_data.get(
                        "target"
                    ),

                    "options": challenge_data.get(
                        "options",
                        []
                    ),

                    "display_sequence": challenge_data.get(
                        "display_sequence"
                    ),

                    "memory_sequence": challenge_data.get(
                        "memory_sequence"
                    ),

                    "time_limit": challenge_data.get(
                        "time_limit",
                        60
                    )
                }


                return {
                    "success": True,
                    "completed": False,
                    "challenge": public_challenge
                }


        # -------------------------------------------------
        # ALL AVAILABLE MISSIONS COMPLETED
        # -------------------------------------------------

        return {
            "success": True,
            "completed": True,
            "message": (
                "You have completed every available "
                "Royal Labyrinth mission."
            )
        }

    finally:

        db.close()


# =========================================================
# GENERIC MISSION COMPLETION
# =========================================================

@app.post("/api/challenges/{challenge_id}/complete")
async def complete_challenge(
    request: Request,
    challenge_id: str,
    answer: str = Form(...),
    time_left: int = Form(0),
    csrf: str = Form("")
):

    # -----------------------------------------------------
    # AUTHENTICATION
    # -----------------------------------------------------

    player_id = request.session.get("player_id")

    if not player_id:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    verify_csrf(request, csrf)

    # -----------------------------------------------------
    # FIND CHALLENGE
    # -----------------------------------------------------

    challenge = get_challenge(
        challenge_id
    )

    if not challenge:

        return {
            "success": False,
            "error": "Challenge not found."
        }


    # -----------------------------------------------------
    # DATABASE
    # -----------------------------------------------------

    db = SessionLocal()

    try:

        # -------------------------------------------------
        # FIND PLAYER
        # -------------------------------------------------

        player = (
            db.query(Player)
            .filter(
                Player.id == player_id
            )
            .first()
        )

        if not player:

            return {
                "success": False,
                "error": "Player not found."
            }


        # -------------------------------------------------
        # CHECK FOR PREVIOUS ATTEMPT
        # -------------------------------------------------

        existing_completion = (
            db.query(ChallengeCompletion)
            .filter(
                ChallengeCompletion.player_id == player_id,
                ChallengeCompletion.challenge_id == challenge_id,
            )
            .first()
        )

        if existing_completion:
            return {
                "success": False,
                "already_completed": True,
                "error": "You have already completed this mission.",
            }


        # -------------------------------------------------
        # FIRST-ATTEMPT ELIGIBILITY
        # -------------------------------------------------

        previous_attempt = (
            db.query(ChallengeAttempt)
            .filter(
                ChallengeAttempt.player_id == player_id,
                ChallengeAttempt.challenge_id == challenge_id,
            )
            .first()
        )

        first_attempt = previous_attempt is None


        # -------------------------------------------------
        # SERVER-SIDE ANSWER
        # -------------------------------------------------

        correct_answer = str(
            challenge["correct_answer"]
        )

        submitted_answer = str(
            answer
        ).strip()


        # -------------------------------------------------
        # SAFE TIME
        # -------------------------------------------------

        try:

            submitted_time = int(
                time_left
            )

        except (TypeError, ValueError):

            submitted_time = 0


        time_limit = int(
            challenge.get(
                "time_limit",
                60
            )
        )


        safe_time = max(
            0,
            min(
                submitted_time,
                time_limit
            )
        )


        # -------------------------------------------------
        # DETERMINE RESULT
        # -------------------------------------------------

        is_correct = (
            submitted_answer ==
            correct_answer
        )


        if is_correct and first_attempt:

            # -------------------------------------------------
            # FIRST-ATTEMPT ROYAL REWARDS
            # -------------------------------------------------

            scoring = challenge.get(
                "score",
                {}
            )

            base_score = int(
                scoring.get(
                    "correct",
                    50
                )
            )

            time_bonus_rate = float(
                scoring.get(
                    "time_bonus",
                    1
                )
            )

            max_time_bonus = int(
                scoring.get(
                    "max_time_bonus",
                    50
                )
            )

            calculated_time_bonus = int(
                safe_time * time_bonus_rate
            )

            time_bonus = min(
                calculated_time_bonus,
                max_time_bonus
            )

            score = (
                base_score
                + time_bonus
            )

            xp_awarded = int(
                challenge.get(
                    "xp_correct",
                    100
                )
            )

            tokens_awarded = int(
                challenge.get(
                    "tokens_correct",
                    50
                )
            )

        else:
            # Incorrect answers and correct retries earn no rewards.
            # Correct retries can still complete the mission.
            score = 0
            xp_awarded = 0
            tokens_awarded = 0


        # -------------------------------------------------
        # CREATE ATTEMPT
        # -------------------------------------------------

        attempt = ChallengeAttempt(

            player_id=player_id,

            challenge_id=challenge_id,

            answer=submitted_answer,

            correct=1 if is_correct else 0,

            score=score,

            xp_awarded=xp_awarded,

            tokens_awarded=tokens_awarded

        )


        db.add(attempt)

        if is_correct:
            # The unique database constraint on this record protects
            # rewards against simultaneous successful submissions.
            db.add(
                ChallengeCompletion(
                    player_id=player_id,
                    challenge_id=challenge_id,
                )
            )

            player.xp = (player.xp or 0) + xp_awarded
            player.royal_tokens = (
                (player.royal_tokens or 0) + tokens_awarded
            )


        # -------------------------------------------------
        # SAVE
        # -------------------------------------------------

        try:

            db.commit()

        except IntegrityError:

            db.rollback()

            return {
                "success": False,
                "already_completed": True,
                "error": (
                    "Mission already completed."
                )
            }


        # -------------------------------------------------
        # REFRESH PLAYER
        # -------------------------------------------------

        db.refresh(
            player
        )


        # -------------------------------------------------
        # RESULT
        # -------------------------------------------------

        return {

            "success": True,

            "already_completed": False,

            "mission_id": challenge_id,

            "correct": is_correct,

            "score": score,

            "xp_awarded": xp_awarded,

            "tokens_awarded": tokens_awarded,

            "total_xp": player.xp,

            "total_tokens": player.royal_tokens,

            "message": (

                "Royal mission conquered. First-attempt rewards earned."

                if is_correct and first_attempt

                else

                "Mission conquered. You may progress, but first-attempt "
                "rewards are no longer available."

                if is_correct

                else

                "The mission remains unconquered. "
                "Your attempt has been recorded."

            ),

            "first_attempt": first_attempt,

            "explanation": challenge.get(
                "explanation",
                "Review the evidence and reconsider your decision."
            ),

            "retry_allowed": not is_correct
        }

    finally:

        db.close()


# =========================================================
# PLAYER API
# =========================================================

@app.get("/api/player")
async def api_player(request: Request):

    player_id = request.session.get("player_id")

    if not player_id:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)


    db = SessionLocal()

    try:

        player = (
            db.query(Player)
            .filter(
                Player.id == player_id
            )
            .first()
        )

        if not player:

            return {
                "error": "Player not found"
            }


        return {

            "id": player.id,

            "royal_id": player.royal_id,

            "full_name": player.full_name,

            "email": player.email,

            "country": player.country,

            "alias": player.alias,

            "xp": player.xp,

            "royal_tokens": player.royal_tokens,

            "level": player.level,

            "badge": player.badge

        }

    finally:

        db.close()


# =========================================================
# AUTH ROUTES
# =========================================================

app.include_router(auth_router)
app.include_router(ecosystem_router)
app.include_router(live_router)
app.include_router(live_match_router)