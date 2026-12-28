from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Player
from app.security import hash_password, verify_password
from app.csrf import verify_csrf


router = APIRouter(prefix="/auth", tags=["Authentication"])
DUMMY_PASSWORD_HASH = hash_password("invalid-login-placeholder")


def generate_royal_id(player_id: int, country: str):
    country_codes = {
        "Ghana": "GHA",
        "Nigeria": "NGA",
        "United States": "USA",
        "United Kingdom": "GBR",
        "Canada": "CAN",
        "Philippines": "PHL",
        "Japan": "JPN",
        "Germany": "DEU",
        "Brazil": "BRA",
        "South Africa": "ZAF",
    }
    code = country_codes.get(country, "INT")
    return f"DR-{code}-2026-{player_id:06d}"


@router.post("/register")
def register(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    country: str = Form(...),
    alias: str = Form(...),
    password: str = Form(...),
    csrf: str = Form("")
):
    verify_csrf(request, csrf)

    db: Session = SessionLocal()
    try:
        player = Player(
            full_name=full_name.strip(),
            email=email.strip().lower(),
            country=country.strip(),
            alias=alias.strip(),
            xp=0,
            royal_tokens=0,
            level="Unranked",
            badge="Founding Player"
        )
        player.password = hash_password(password)
        db.add(player)
        db.flush()

        player.royal_id = generate_royal_id(player.id, player.country)
        db.commit()

        return RedirectResponse(url="/login", status_code=303)

    except IntegrityError:
        db.rollback()
        # Do not disclose whether the email or alias already exists.
        return RedirectResponse(url="/login", status_code=303)

    finally:
        db.close()


@router.post("/login")
def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    csrf: str = Form("")
):
    verify_csrf(request, csrf)

    db: Session = SessionLocal()
    try:
        player = (
            db.query(Player)
            .filter(func.lower(Player.email) == email.strip().lower())
            .first()
        )

        if player is None:
            verify_password(password, DUMMY_PASSWORD_HASH)
            return JSONResponse(
                {"status": "error", "message": "Invalid email or password."},
                status_code=401
            )

        if not verify_password(password, player.password):
            return JSONResponse(
                {"status": "error", "message": "Invalid email or password."},
                status_code=401
            )

        request.session["player_id"] = player.id
        return RedirectResponse(url="/dashboard", status_code=303)

    finally:
        db.close()


@router.post("/logout")
def logout(request: Request, csrf: str = Form("")):
    verify_csrf(request, csrf)
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)
