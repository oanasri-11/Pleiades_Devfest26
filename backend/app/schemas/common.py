"""Shared Pydantic v2 base classes, constrained integer types, hex/base64url wire types."""

import base64
from datetime import datetime
from decimal import Decimal
import re
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer

T = TypeVar("T")
_BASE64URL_RE = re.compile(r"^[A-Za-z0-9_-]*={0,2}$")


def _decode_base64url(value: Any) -> bytes:
    """Accept raw bytes or strict base64url strings (padded or unpadded)."""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    if isinstance(value, str):
        if value == "":
            return b""
        if not _BASE64URL_RE.fullmatch(value) or len(value.rstrip("=")) % 4 == 1:
            raise ValueError("Invalid base64url-encoded binary payload")
        padded = value + "=" * (-len(value) % 4)
        try:
            return base64.urlsafe_b64decode(padded.encode("ascii"))
        except Exception as exc:
            raise ValueError("Invalid base64url-encoded binary payload") from exc
    raise ValueError("Expected bytes or base64url string")


def _encode_base64url_unpadded(value: bytes) -> str:
    """Encode bytes as unpadded base64url per GAITH offline HTTP contracts."""
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode_hex_bytes(expected_len: int):
    def _validator(value: Any) -> bytes:
        if isinstance(value, (bytes, bytearray)):
            raw = bytes(value)
        elif isinstance(value, str):
            try:
                raw = bytes.fromhex(value)
            except ValueError as exc:
                raise ValueError("Invalid hexadecimal byte string") from exc
        else:
            raise ValueError("Expected bytes or hexadecimal string")
        if len(raw) != expected_len:
            raise ValueError(f"Expected {expected_len} bytes, got {len(raw)}")
        return raw

    return _validator


Base64UrlBytes = Annotated[
    bytes,
    BeforeValidator(_decode_base64url),
    PlainSerializer(_encode_base64url_unpadded, return_type=str, when_used="json"),
]

HexBytes16 = Annotated[
    bytes,
    BeforeValidator(_decode_hex_bytes(16)),
    PlainSerializer(lambda v: v.hex(), return_type=str, when_used="json"),
]

HexBytes32 = Annotated[
    bytes,
    BeforeValidator(_decode_hex_bytes(32)),
    PlainSerializer(lambda v: v.hex(), return_type=str, when_used="json"),
]

Latitude = Annotated[Decimal, Field(ge=Decimal("-90"), le=Decimal("90"))]
Longitude = Annotated[Decimal, Field(ge=Decimal("-180"), le=Decimal("180"))]
NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveInt = Annotated[int, Field(gt=0)]
RowVersionInt = Annotated[int, Field(ge=1)]
PhoneStr = Annotated[str, Field(min_length=5, max_length=32)]


class StrictInputSchema(BaseModel):
    """Base schema for API/command inputs rejecting unknown fields."""

    model_config = ConfigDict(extra="forbid")


class ORMReadSchema(BaseModel):
    """Base schema for read/response models hydrated from SQLAlchemy ORM instances."""

    model_config = ConfigDict(from_attributes=True)


class TimestampedReadSchema(ORMReadSchema):
    """Base read schema including standard UTC creation and update timestamps."""

    created_at: datetime
    updated_at: datetime


class Page(BaseModel, Generic[T]):
    """Keyset-paginated response envelope."""

    items: list[T]
    next_cursor: str | None = None
