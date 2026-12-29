from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, UniqueConstraint
from datetime import datetime, timezone

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Player(Base):
    __tablename__ = "players"

    id = Column(Integer, primary_key=True, index=True)
    royal_id = Column(String, unique=True, index=True)
    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    country = Column(String, nullable=False)
    alias = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)

    xp = Column(Integer, default=0)
    royal_tokens = Column(Integer, default=0)

    level = Column(String, default="Unranked")
    badge = Column(String, default="Founding Player")

    # Royal Labyrinth stage progression.
    current_stage = Column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )
    highest_stage_unlocked = Column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )


class ChallengeAttempt(Base):
    __tablename__ = "challenge_attempts"

    id = Column(Integer, primary_key=True, index=True)

    player_id = Column(
        Integer,
        ForeignKey("players.id"),
        nullable=False,
        index=True
    )

    challenge_id = Column(
        String,
        nullable=False,
        index=True
    )

    answer = Column(
        String,
        nullable=False
    )

    correct = Column(
        Integer,
        nullable=False,
        default=0
    )

    score = Column(
        Integer,
        nullable=False,
        default=0
    )

    xp_awarded = Column(
        Integer,
        nullable=False,
        default=0
    )

    tokens_awarded = Column(
        Integer,
        nullable=False,
        default=0
    )

    completed_at = Column(DateTime, default=utcnow, nullable=False)



class ChallengeCompletion(Base):
    """One permanent successful completion per player and mission."""

    __tablename__ = "challenge_completions"

    id = Column(Integer, primary_key=True, index=True)
    player_id = Column(
        Integer,
        ForeignKey("players.id"),
        nullable=False,
        index=True,
    )
    challenge_id = Column(String, nullable=False, index=True)
    completed_at = Column(DateTime, default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "challenge_id",
            name="uq_player_challenge_completion",
        ),
    )



class NewsPost(Base):
    __tablename__ = "news_posts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    category = Column(String, nullable=False, default="General")
    published = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, nullable=False)


class CatalogItem(Base):
    """Livestock listings and Damba Royal Luxury products."""

    __tablename__ = "catalog_items"

    id = Column(Integer, primary_key=True, index=True)
    section = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    category = Column(String, nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    price_note = Column(String, nullable=False, default="")
    status = Column(String, nullable=False, default="available")
    published = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, nullable=False)


class Enquiry(Base):
    __tablename__ = "enquiries"

    id = Column(Integer, primary_key=True, index=True)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False, index=True)
    section = Column(String, nullable=False, index=True)
    subject = Column(String, nullable=False, default="")
    message = Column(Text, nullable=False)
    contact = Column(String, nullable=False, default="")
    item_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"

    bucket_key = Column(String(64), primary_key=True)
    window_started = Column(DateTime, nullable=False)
    request_count = Column(Integer, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
