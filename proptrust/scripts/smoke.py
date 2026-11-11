"""Run a full P0 demo through a real local HTTP listener, then shut it down."""
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

from app.config import FACTORS


def main():
    env = {**os.environ, "JWT_SECRET": secrets.token_urlsafe(48), "GEMINI_MOCK": "true", "DEMO_AUTH_ENABLED": "true"}
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="proptrust-smoke-") as directory:
        env["UPLOAD_DIR"] = directory
        with open(Path(directory) / "server.log", "w", encoding="utf-8") as output:
            server = subprocess.Popen([sys.executable, "run.py", "--offline", "--port", str(port)], env=env, stdout=output, stderr=output)
            try:
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                    for _ in range(100):
                        if server.poll() is not None:
                            raise RuntimeError("Offline server exited before startup")
                        try:
                            if client.get("/health").status_code == 200:
                                break
                        except httpx.TransportError:
                            pass
                        time.sleep(0.1)
                    else:
                        raise RuntimeError("Offline server did not become ready")

                    def call(method, path, token=None, body=None):
                        response = client.request(method, path, headers={"Authorization": f"Bearer {token}"} if token else {}, json=body)
                        response.raise_for_status()
                        return response.json()

                    def login(user):
                        return call("POST", "/auth/demo-login", body={"userId": user})["access_token"]

                    buyer, admin, inspector = [login(user) for user in ("sample-buyer-1", "sample-admin", "sample-inspector-1")]
                    prop = call("POST", "/properties", buyer, {"title": "Fictional Smoke Home", "address": "1 Imaginary Road",
                        "locality": "Cloud Orchard", "city": "Example City", "type": "apartment"})
                    pid = prop["id"]
                    req = call("POST", f"/properties/{pid}/inspection-requests", buyer, {})
                    call("POST", f"/inspection-requests/{req['id']}/assign", admin,
                         {"inspectorId": "sample-inspector-1", "targetDate": "2026-11-01T10:00:00+05:30"})
                    draft = call("POST", "/inspections", inspector, {"requestId": req["id"]})
                    iid = draft["id"]
                    call("PUT", f"/inspections/{iid}", inspector, {"version": draft["version"], "visitedAt": "2026-11-01T10:00:00+05:30",
                        "season": "post_monsoon", "timeOfDay": "morning", "factors": {k: {"source": "observed", "score": 4} for k in FACTORS}})
                    draft = call("POST", f"/inspections/{iid}/ai-draft", inspector)
                    call("PUT", f"/inspections/{iid}/final", inspector, {"version": draft["version"], "finalSummary": "Reviewed fictional inspection.",
                        "aiDraftReviewed": True, "confirmedObservationIds": [o["id"] for o in draft["aiDraft"]["observations"]]})
                    published = call("POST", f"/inspections/{iid}/publish", inspector, {"inspectorApproved": True})
                    assert published["status"] == "published" and published["overallScore"] == 4
                    assert call("GET", f"/properties/{pid}")["latestInspection"]["id"] == iid
                    assert len(call("GET", f"/properties/compare?ids={pid},sample-property-1")) == 2
                    assert call("GET", "/properties/sample-property-1/history")["total"] == 2
                    print("PASS: real HTTP login -> property -> request -> assign -> factors -> AI draft -> review -> publish -> history/compare")
                    print("GEMINI_MOCK=true; disposable in-memory MongoDB adapter; no Atlas or live Gemini calls.")
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)


if __name__ == "__main__":
    main()
