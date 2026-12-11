"""Demo stand-in for the backend packet endpoint. Decrypts and prints SOS messages, returns signed acks.
Run: python3 wasl_demo_server.py   (needs: pip install pynacl). Keys are stored in demo_keys.json (git-ignored)."""
import base64, hashlib, json, os, struct
from http.server import BaseHTTPRequestHandler, HTTPServer
from nacl.public import PrivateKey, SealedBox
from nacl.signing import SigningKey, VerifyKey

KF = os.path.join(os.path.dirname(__file__), "demo_keys.json")
if os.path.exists(KF):
    k = json.load(open(KF)); box = PrivateKey(base64.b64decode(k["box"])); sign = SigningKey(base64.b64decode(k["sign"]))
else:
    box = PrivateKey.generate(); sign = SigningKey.generate()
    json.dump({"box": base64.b64encode(bytes(box)).decode(), "sign": base64.b64encode(bytes(sign)).decode()}, open(KF, "w"))
b64 = lambda b: base64.b64encode(bytes(b)).decode()
print("=== pin these in the app build ===")
print(f"-Pwasl.backendBoxPk={b64(box.public_key)} -Pwasl.backendSignPk={b64(sign.verify_key)}")
print("==================================")

seen = {}; seq = 0

def handle(env: bytes):
    global seq
    if len(env) < 66 + 49 + 69: return "rejected", "short"
    plen = struct.unpack(">H", env[64:66])[0]
    end = 66 + plen
    if len(env) != end + 64 + 5: return "rejected", "length"
    mid = env[1:17]; sender = env[24:56]; kid = env[56:64]; payload = env[66:end]; sig = env[end:end + 64]
    try: VerifyKey(sender).verify(b"WASL-ENV-1\x00" + env[:end], sig)
    except Exception: return "rejected", "bad signature"
    if kid != hashlib.sha256(bytes(box.public_key)).digest()[:8]: return "rejected", "wrong key id"
    h = mid.hex()
    if h in seen: return "duplicate", ""
    try: plain = SealedBox(box).decrypt(payload)
    except Exception: return "rejected", "cannot decrypt"
    seen[h] = plain; seq += 1
    print(f"\n*** NEW SOS {h[:12]} hops={env[end+64]} ***\n    DECRYPTED: {plain.decode(errors='replace')}\n")
    return "accepted", ""

def ack(mid: bytes, state=2):
    body = struct.pack(">B16sBQQ", 1, mid, state, seq, 0)
    return b64(body + sign.sign(b"WASL-ACK-1\x00" + body).signature)

class H(BaseHTTPRequestHandler):
    def _j(self, o, c=200):
        d = json.dumps(o).encode(); self.send_response(c); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
    def do_POST(self):
        if not self.path.startswith("/offline/packets"): return self._j({}, 404)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        res, acks = [], []
        for p in body["packets"]:
            st, why = handle(base64.b64decode(p["envelope"])); res.append({"id": p["id"], "status": st, "reason": why})
            if st in ("accepted", "duplicate"): acks.append(ack(bytes.fromhex(p["id"])))
        self._j({"results": res, "acks": acks})
    def do_GET(self):
        if not self.path.startswith("/offline/acks"): return self._j({}, 404)
        self._j({"acks": [ack(bytes.fromhex(h)) for h in seen]})
HTTPServer(("0.0.0.0", 8000), H).serve_forever()
