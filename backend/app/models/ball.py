import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Ball(Base):
    __tablename__ = "balls"
    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_balls_match_seq"),
        Index("ix_balls_match_seq", "match_id", "seq"),
        Index("ix_balls_match_innings_over", "match_id", "innings_number", "over_number"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    match_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("matches.id", ondelete="CASCADE"), index=True, nullable=False
    )
    innings_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("innings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batter: Mapped[str] = mapped_column(String(120), nullable=False)
    bowler: Mapped[str] = mapped_column(String(120), nullable=False)
    batter_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extras: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    innings_total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    innings_wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extra_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_legal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    wicket: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dismissal_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    dismissed_batter: Mapped[str | None] = mapped_column(String(120), nullable=True)
    commentary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ai_commentary_status: Mapped[str] = mapped_column(String(20), nullable=False, default="fallback")
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    match = relationship("Match", back_populates="balls")
    innings = relationship("Innings", back_populates="balls")
