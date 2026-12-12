"""Mesh packet ingestion: verify, open, dedupe and acknowledge sealed SOS envelopes from the offline mesh."""

import base64
import hashlib
import json
from pathlib import Path
import struct
import time

from nacl.exceptions import BadSignatureError, CryptoError
from nacl.public import PrivateKey, SealedBox
from nacl.signing import SigningKey, VerifyKey
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR
from app.models.mesh import MeshAck, MeshPacket

ENV_DOMAIN = b"WASL-ENV-1\x00"
ACK_DOMAIN = b"WASL-ACK-1\x00"
HEADER_FIXED = 1 + 16 + 1 + 1 + 4 + 1 + 32 + 8 + 2
SEAL_OVERHEAD = 48
MAX_PAYLOAD = 1024
ST_PLATFORM_RECEIVED = 2
KEY_FILE = Path(BACKEND_DIR / ".mesh_keys.json")


def load_keys() -> tuple[PrivateKey, SigningKey]:
    """Backend keypairs. Persisted in `.mesh_keys.json` (git-ignored) so dev builds keep a stable identity."""
    if KEY_FILE.exists():
        d = json.loads(KEY_FILE.read_text())
        return PrivateKey(base64.b64decode(d["box_sk"])), SigningKey(base64.b64decode(d["sign_sk"]))
    box, sign = PrivateKey.generate(), SigningKey.generate()
    KEY_FILE.write_text(json.dumps({"box_sk": base64.b64encode(bytes(box)).decode(), "sign_sk": base64.b64encode(bytes(sign)).decode()}))
    KEY_FILE.chmod(0o600)
    return box, sign


def public_keys() -> dict[str, str]:
    box, sign = load_keys()
    return {
        "wasl.backendBoxPk": base64.b64encode(bytes(box.public_key)).decode(),
        "wasl.backendSignPk": base64.b64encode(bytes(sign.verify_key)).decode(),
    }


class Rejected(Exception):
    pass


def _parse(raw: bytes) -> dict:
    if len(raw) < HEADER_FIXED + SEAL_OVERHEAD + 64 + 5 or len(raw) > HEADER_FIXED + MAX_PAYLOAD + 64 + 5:
        raise Rejected("size")
    ver, = struct.unpack_from("B", raw, 0)
    if ver != 1:
        raise Rejected("version")
    msg_id = raw[1:17]
    typ, prio, life, max_hops = struct.unpack_from(">BBIB", raw, 17)
    sender_pk = raw[24:56]
    kid = raw[56:64]
    plen, = struct.unpack_from(">H", raw, 64)
    if typ != 1 or prio > 3 or life == 0 or max_hops == 0:
        raise Rejected("header")
    if plen < SEAL_OVERHEAD + 1 or plen > MAX_PAYLOAD or len(raw) != HEADER_FIXED + plen + 64 + 5:
        raise Rejected("length")
    end = HEADER_FIXED + plen
    return {"id": msg_id, "prio": prio, "sender_pk": sender_pk, "kid": kid, "payload": raw[HEADER_FIXED:end], "sig": raw[end:end + 64], "signed": raw[:end]}


def _issue_ack(db: Session, msg_id: bytes, state: int, sign: SigningKey) -> bytes:
    row = MeshAck(msg_id=msg_id, state=state, raw=b"\x00" * 98)
    db.add(row)
    db.flush()  # assigns the global increasing seq
    now = int(time.time())
    body = struct.pack(">B16sBQQ", 1, msg_id, state, row.seq, now)
    row.raw = body + sign.sign(ACK_DOMAIN + body).signature
    db.flush()
    return row.raw


def ingest(db: Session, packets: list[dict]) -> tuple[list[dict], list[str]]:
    box, sign = load_keys()
    my_kid = hashlib.sha256(bytes(box.public_key)).digest()[:8]
    results: list[dict] = []
    acks: list[str] = []
    for item in packets:
        pid = str(item.get("id", ""))
        try:
            raw = base64.b64decode(item.get("envelope", ""), validate=True)
            env = _parse(raw)
            if pid and pid != env["id"].hex():
                raise Rejected("id mismatch")
            chash = hashlib.sha256(env["signed"] + env["sig"]).digest()
            existing = db.get(MeshPacket, env["id"])
            if existing is not None:
                if existing.content_hash != chash:
                    raise Rejected("conflicting content for known id")
                results.append({"id": env["id"].hex(), "status": "duplicate"})
                ack = db.scalars(select(MeshAck).where(MeshAck.msg_id == env["id"]).order_by(MeshAck.seq.desc())).first()
                if ack:
                    acks.append(base64.b64encode(ack.raw).decode())
                continue
            if env["kid"] != my_kid:
                raise Rejected("wrong recipient key")
            try:
                VerifyKey(env["sender_pk"]).verify(ENV_DOMAIN + env["signed"], env["sig"])
            except (BadSignatureError, ValueError, CryptoError):
                raise Rejected("bad signature")
            try:
                plain = SealedBox(box).decrypt(env["payload"]).decode()
                data = json.loads(plain)
            except (CryptoError, ValueError, UnicodeDecodeError):
                raise Rejected("cannot open payload")
            if not isinstance(data, dict) or not {"cat", "urg", "people", "lat", "lon"} <= data.keys():
                raise Rejected("invalid payload")
            if not (-90 <= float(data["lat"]) <= 90 and -180 <= float(data["lon"]) <= 180):
                raise Rejected("invalid coordinates")
            db.add(MeshPacket(msg_id=env["id"], content_hash=chash, sender_pk=env["sender_pk"], priority=env["prio"], plaintext=plain))
            acks.append(base64.b64encode(_issue_ack(db, env["id"], ST_PLATFORM_RECEIVED, sign)).decode())
            results.append({"id": env["id"].hex(), "status": "accepted"})
        except (Rejected, ValueError, TypeError) as e:
            results.append({"id": pid, "status": "rejected", "reason": str(e)})
    db.commit()
    return results, acks


def acks_since(db: Session, since_seq: int) -> list[str]:
    rows = db.scalars(select(MeshAck).where(MeshAck.seq > since_seq).order_by(MeshAck.seq).limit(200)).all()
    return [base64.b64encode(r.raw).decode() for r in rows]
