import base64
import hashlib
import json
import os
import struct

from nacl.public import SealedBox
from nacl.signing import SigningKey
import pytest

from app.services import mesh


@pytest.fixture(autouse=True)
def _keys(tmp_path, monkeypatch):
    monkeypatch.setattr(mesh, "KEY_FILE", tmp_path / "keys.json")


def make_env(sender: SigningKey, plain: dict, msg_id=None, tamper=False):
    from nacl.public import PrivateKey  # noqa: F401
    box, _ = mesh.load_keys()
    msg_id = msg_id or os.urandom(16)
    payload = SealedBox(box.public_key).encrypt(json.dumps(plain).encode())
    kid = hashlib.sha256(bytes(box.public_key)).digest()[:8]
    pk = bytes(sender.verify_key)
    signed = struct.pack(">B16sBBIB32s8sH", 1, msg_id, 1, 1, 3600, 5, pk, kid, len(payload)) + payload
    sig = sender.sign(mesh.ENV_DOMAIN + signed).signature
    if tamper:
        signed = signed[:-1] + bytes([signed[-1] ^ 1])
    return msg_id, base64.b64encode(signed + sig + b"\x00" + b"\x00\x00\x00\x00").decode()


PLAIN = {"cat": "medical", "urg": 2, "people": 3, "lat": 36.7, "lon": 3.05, "acc": 10, "loc": "x", "note": "", "rev": 1}


def test_accept_duplicate_and_ack(client):
    s = SigningKey.generate()
    mid, env = make_env(s, PLAIN)
    r = client.post("/api/v1/offline/packets", json={"packets": [{"id": mid.hex(), "envelope": env}]}).json()
    assert r["results"][0]["status"] == "accepted" and len(r["acks"]) == 1
    ack = base64.b64decode(r["acks"][0])
    assert len(ack) == 98 and ack[1:17] == mid
    r2 = client.post("/api/v1/offline/packets", json={"packets": [{"id": mid.hex(), "envelope": env}]}).json()
    assert r2["results"][0]["status"] == "duplicate"
    assert len(client.get("/api/v1/offline/acks?since_seq=0").json()["acks"]) == 1
    assert client.get("/api/v1/offline/acks?since_seq=5").json()["acks"] == []


def test_rejects_bad_signature_and_garbage(client):
    s = SigningKey.generate()
    mid, env = make_env(s, PLAIN, tamper=True)
    r = client.post("/api/v1/offline/packets", json={"packets": [{"id": mid.hex(), "envelope": env}, {"id": "aa", "envelope": "AAAA"}]}).json()
    assert [x["status"] for x in r["results"]] == ["rejected", "rejected"]
