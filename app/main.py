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
from app.challenges import (
    get_all_challenges,
    get_challenge,
    serialize_public_challenge,
    validate_challenge_answer,
)
from app.stages import (
    STAGES,
    get_stage,
    progression_for,
    stage_progress,
    get_stage_for_mission,
    validate_stage_catalogue,
)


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

@app.get("/api/stages")
async def get_player_stages(request: Request):
    player_id = request.session.get("player_id")

    if not player_id:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    db = SessionLocal()

    try:
        player = db.query(Player).filter(Player.id == player_id).first()

        if not player:
            return JSONResponse({"error": "Player not found"}, status_code=404)

        completed_rows = (
            db.query(ChallengeCompletion.challenge_id)
            .filter(ChallengeCompletion.player_id == player_id)
            .all()
        )
        completed_ids = {row.challenge_id for row in completed_rows}
        progression = progression_for(completed_ids)

        player.highest_stage_unlocked = progression["highest_stage_unlocked"]
        player.level = progression["earned_title"]

        if player.current_stage > player.highest_stage_unlocked:
            player.current_stage = player.highest_stage_unlocked

        db.commit()

        stage_data = []

        for stage in STAGES:
            progress = stage_progress(stage, completed_ids)
            stage_data.append({
                "number": stage["number"],
                "id": stage["id"],
                "name": stage["name"],
                "title": stage["title"],
                "description": stage["description"],
                "mission_count": progress["total_missions"],
                "completed_missions": progress["completed_missions"],
                "remaining_missions": progress["remaining_missions"],
                "is_completed": progress["is_completed"],
                "is_unlocked": stage["number"] <= progression["highest_stage_unlocked"],
                "is_current": stage["number"] == player.current_stage,
            })

        return {
            "success": True,
            "current_stage": player.current_stage,
            "highest_stage_unlocked": progression["highest_stage_unlocked"],
            "highest_completed_stage": progression["highest_completed_stage"],
            "earned_title": progression["earned_title"],
            "all_stages_completed": progression["all_stages_completed"],
            "stages": stage_data,
        }

    finally:
        db.close()


@app.post("/api/stages/{stage_number}/select")
async def select_player_stage(
    request: Request,
    stage_number: int,
    csrf: str = Form(""),
):
    player_id = request.session.get("player_id")

    if not player_id:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    verify_csrf(request, csrf)

    stage = get_stage(stage_number)

    if not stage:
        return JSONResponse(
            {"success": False, "error": "Stage not found."},
            status_code=404,
        )

    db = SessionLocal()

    try:
        player = db.query(Player).filter(Player.id == player_id).first()

        if not player:
            return JSONResponse({"error": "Player not found"}, status_code=404)

        completed_rows = (
            db.query(ChallengeCompletion.challenge_id)
            .filter(ChallengeCompletion.player_id == player_id)
            .all()
        )
        completed_ids = {row.challenge_id for row in completed_rows}
        progression = progression_for(completed_ids)

        player.highest_stage_unlocked = progression["highest_stage_unlocked"]
        player.level = progression["earned_title"]

        if stage_number > progression["highest_stage_unlocked"]:
            return JSONResponse(
                {
                    "success": False,
                    "error": "This stage is still locked.",
                    "highest_stage_unlocked": progression["highest_stage_unlocked"],
                },
                status_code=403,
            )

        player.current_stage = stage_number
        db.commit()

        progress = stage_progress(stage, completed_ids)

        return {
            "success": True,
            "current_stage": player.current_stage,
            "stage": {
                "number": stage["number"],
                "name": stage["name"],
                "title": stage["title"],
                "completed_missions": progress["completed_missions"],
                "mission_count": progress["total_missions"],
                "is_completed": progress["is_completed"],
            },
        }

    finally:
        db.close()


@app.get("/api/stages/{stage_number}/missions")
async def get_stage_missions(request: Request, stage_number: int):
    """Return safe mission data for a selected, unlocked stage."""
    player_id = request.session.get("player_id")

    if not player_id:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    stage = get_stage(stage_number)
    if stage is None:
        return JSONResponse(
            {"success": False, "error": "Stage not found."},
            status_code=404,
        )

    db = SessionLocal()

    try:
        player = db.query(Player).filter(Player.id == player_id).first()
        if not player:
            return JSONResponse(
                {"success": False, "error": "Player not found."},
                status_code=404,
            )

        completed_rows = (
            db.query(ChallengeCompletion.challenge_id)
            .filter(ChallengeCompletion.player_id == player_id)
            .all()
        )
        completed_ids = {row.challenge_id for row in completed_rows}
        progression = progression_for(completed_ids)

        if stage_number > progression["highest_stage_unlocked"]:
            return JSONResponse(
                {"success": False, "error": "This stage is still locked."},
                status_code=403,
            )

        if player.current_stage != stage_number:
            return JSONResponse(
                {
                    "success": False,
                    "error": "Select this stage before opening its missions.",
                },
                status_code=409,
            )

        missions = []

        for challenge_id in stage["mission_ids"]:
            challenge = get_challenge(challenge_id)
            if challenge is None:
                continue

            # Only safe public presentation fields are returned.
            missions.append(
                serialize_public_challenge(
                    challenge,
                    completed=challenge_id in completed_ids,
                )
            )

        return {
            "success": True,
            "stage": {
                "number": stage["number"],
                "name": stage["name"],
                "title": stage["title"],
            },
            "missions": missions,
        }

    finally:
        db.close()


@app.get("/api/challenges/next")
async def get_next_challenge(request: Request):

    player_id = request.session.get("player_id")

    if not player_id:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    db = SessionLocal()

    try:
        player = db.query(Player).filter(Player.id == player_id).first()

        if not player:
            return JSONResponse({"error": "Player not found"}, status_code=404)

        completed_rows = (
            db.query(ChallengeCompletion.challenge_id)
            .filter(ChallengeCompletion.player_id == player_id)
            .all()
        )
        completed_ids = {row.challenge_id for row in completed_rows}
        progression = progression_for(completed_ids)

        player.highest_stage_unlocked = progression["highest_stage_unlocked"]
        player.level = progression["earned_title"]

        if player.current_stage > player.highest_stage_unlocked:
            player.current_stage = player.highest_stage_unlocked

        db.commit()

        stage = get_stage(player.current_stage)

        if stage is None:
            return JSONResponse(
                {"success": False, "error": "Player stage is invalid."},
                status_code=500,
            )

        for challenge_id in stage["mission_ids"]:
            if challenge_id in completed_ids:
                continue

            challenge_data = get_challenge(challenge_id)

            if not challenge_data:
                continue

            public_challenge = serialize_public_challenge(
                challenge_data
            )

            return {
                "success": True,
                "completed": False,
                "stage": {
                    "number": stage["number"],
                    "name": stage["name"],
                    "title": stage["title"],
                },
                "challenge": public_challenge,
            }

        progress = stage_progress(stage, completed_ids)

        next_stage = get_stage(player.current_stage + 1)

        return {
            "success": True,
            "completed": True,
            "stage_completed": progress["is_completed"],
            "stage": {
                "number": stage["number"],
                "name": stage["name"],
                "title": stage["title"],
                "completed_missions": progress["completed_missions"],
                "mission_count": progress["total_missions"],
            },
            "next_stage_unlocked": (
                next_stage is not None
                and next_stage["number"] <= progression["highest_stage_unlocked"]
            ),
            "all_stages_completed": progression["all_stages_completed"],
            "message": (
                "You have completed every Royal Labyrinth stage."
                if progression["all_stages_completed"]
                else "You have completed this stage. Select your next unlocked stage to continue."
                if progress["is_completed"]
                else "All available missions in this stage have been completed."
            ),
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
    csrf: str = Form(""),
    practice: bool = Form(False),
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

        if practice:
            # Practice is exclusively for missions already conquered.
            if not existing_completion:
                return {
                    "success": False,
                    "practice": True,
                    "error": "Practice is only available for completed missions.",
                }

            mission_stage = get_stage_for_mission(challenge_id)

            completed_rows = (
                db.query(ChallengeCompletion.challenge_id)
                .filter(ChallengeCompletion.player_id == player_id)
                .all()
            )
            completed_ids = {row.challenge_id for row in completed_rows}
            progression = progression_for(completed_ids)

            if (
                mission_stage is None
                or mission_stage["number"] > progression["highest_stage_unlocked"]
                or mission_stage["number"] != player.current_stage
            ):
                return {
                    "success": False,
                    "practice": True,
                    "error": "This mission does not belong to an unlocked stage.",
                }

        elif existing_completion:
            return {
                "success": False,
                "already_completed": True,
                "error": "You have already completed this mission.",
            }

        else:
            # Normal submissions must belong to the player's
            # currently selected stage, and that stage must be unlocked.
            mission_stage = get_stage_for_mission(challenge_id)

            completed_rows = (
                db.query(ChallengeCompletion.challenge_id)
                .filter(ChallengeCompletion.player_id == player_id)
                .all()
            )
            completed_ids = {row.challenge_id for row in completed_rows}
            progression = progression_for(completed_ids)

            if (
                mission_stage is None
                or mission_stage["number"] > progression["highest_stage_unlocked"]
                or mission_stage["number"] != player.current_stage
            ):
                return {
                    "success": False,
                    "stage_rejected": True,
                    "error": (
                        "This mission is not in your currently selected "
                        "unlocked stage."
                    ),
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

        first_attempt = previous_attempt is None and not practice


        # -------------------------------------------------
        # SERVER-SIDE ANSWER
        # -------------------------------------------------

        submitted_answer = str(answer).strip()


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

        is_correct = validate_challenge_answer(
            challenge,
            submitted_answer,
        )


        if is_correct and first_attempt and not practice:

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

        if is_correct and not practice:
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

            "practice": practice,

            "mission_id": challenge_id,

            "correct": is_correct,

            "score": score,

            "xp_awarded": xp_awarded,

            "tokens_awarded": tokens_awarded,

            "total_xp": player.xp,

            "total_tokens": player.royal_tokens,

            "message": (

                "Practice complete. No progression rewards were awarded."

                if practice

                else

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