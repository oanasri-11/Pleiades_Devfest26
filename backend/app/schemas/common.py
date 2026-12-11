"""Shared Pydantic v2 base classes, constrained numeric types, and binary encoders."""

import base64
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer


def _decode_binary_payload(value: Any) -> bytes:
    """Accept raw bytes (e.g., from ORM LargeBinary) or strict base64 strings."""
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    if isinstance(value, str):
        try:
            return base64.b64decode(value.encode("ascii"), validate=True)
        except Exception as exc:
            raise ValueError("Invalid base64-encoded binary payload") from exc
    raise ValueError("Expected bytes or base64-encoded string")


BinaryPayload = Annotated[
    bytes,
    BeforeValidator(_decode_binary_payload),
    PlainSerializer(
        lambda v: base64.b64encode(v).decode("ascii"),
        return_type=str,
        when_used="json",
    ),
]

Latitude = Annotated[Decimal, Field(ge=Decimal("-90"), le=Decimal("90"))]
Longitude = Annotated[Decimal, Field(ge=Decimal("-180"), le=Decimal("180"))]
NonNegativeQuantity = Annotated[Decimal, Field(ge=Decimal("0"))]
PositiveQuantity = Annotated[Decimal, Field(gt=Decimal("0"))]
PhoneStr = Annotated[str, Field(min_length=5, max_length=32)]


class ORMReadSchema(BaseModel):
    """Base schema for read/response models hydrated from SQLAlchemy ORM instances."""

    model_config = ConfigDict(from_attributes=True)


class TimestampedReadSchema(ORMReadSchema):
    """Base read schema including standard UTC creation and update timestamps."""

    created_at: datetime
    updated_at: datetime
