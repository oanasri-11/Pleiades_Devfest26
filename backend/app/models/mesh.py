"""Mesh (offline phone-to-phone) packet ingestion: sealed SOS envelopes and signed acknowledgments."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, LargeBinary, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, utc_now


class MeshPacket(Base):
    """One accepted sealed envelope, keyed by its 16-byte message id (at most one case per id)."""

    __tablename__ = "mesh_packets"

    msg_id: Mapped[bytes] = mapped_column(LargeBinary(16), primary_key=True)
    content_hash: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    sender_pk: Mapped[bytes] = mapped_column(LargeBinary(32), index=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    plaintext: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MeshAck(Base):
    """Signed acknowledgment issued to the mesh; `seq` is a global increasing counter."""

    __tablename__ = "mesh_acks"

    seq: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    msg_id: Mapped[bytes] = mapped_column(LargeBinary(16), index=True, nullable=False)
    state: Mapped[int] = mapped_column(Integer, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    raw: Mapped[bytes] = mapped_column(LargeBinary(98), nullable=False)
