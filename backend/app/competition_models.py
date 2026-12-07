"""Private identities and server-timed study intervals for student competition."""
from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base
from app.models import uid


class CompetitionMember(Base):
    __tablename__ = "competition_members"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True)
    running_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CompetitionInterval(Base):
    __tablename__ = "competition_intervals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
