from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Meeting(Base):
    __tablename__ = "meetings"
    __table_args__ = (
        CheckConstraint("starts_at < ends_at", name="ck_meetings_valid_period"),
        CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_meetings_valid_status"),
        ExcludeConstraint(
            ("room_id", "="),
            (text("tstzrange(starts_at, ends_at, '[)')"), "&&"),
            where=text("status = 'confirmed'"),
            name="meetings_no_room_overlap",
            using="gist",
        ),
        Index("ix_meetings_organizer_starts", "organizer_id", "starts_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    room_id: Mapped[UUID] = mapped_column(ForeignKey("rooms.id", name="fk_meetings_room_id"))
    organizer_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", name="fk_meetings_organizer_id"))
    title: Mapped[str] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), server_default="confirmed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    participants: Mapped[list["MeetingParticipant"]] = relationship(
        cascade="all, delete-orphan", lazy="raise"
    )


class MeetingParticipant(Base):
    __tablename__ = "meeting_participants"
    __table_args__ = (Index("ix_meeting_participants_user", "user_id"),)

    meeting_id: Mapped[UUID] = mapped_column(
        ForeignKey("meetings.id", name="fk_meeting_participants_meeting_id"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", name="fk_participants_user_id"), primary_key=True
    )
