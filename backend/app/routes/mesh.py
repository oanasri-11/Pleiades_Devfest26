"""Anonymous mesh gateway: phones upload sealed SOS envelopes and fetch signed acknowledgments."""

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.routes.deps import DBSession
from app.services import mesh as mesh_service

router = APIRouter(prefix="/offline", tags=["offline-mesh"])


class PacketIn(BaseModel):
    id: str = Field(max_length=32)
    envelope: str = Field(max_length=4096)


class PacketsIn(BaseModel):
    packets: list[PacketIn] = Field(max_length=100)


@router.post("/packets")
def upload_packets(payload: PacketsIn, db: DBSession) -> dict:
    results, acks = mesh_service.ingest(db, [p.model_dump() for p in payload.packets])
    return {"results": results, "acks": acks}


@router.get("/acks")
def get_acks(db: DBSession, since_seq: int = Query(default=0, ge=0)) -> dict:
    return {"acks": mesh_service.acks_since(db, since_seq)}
