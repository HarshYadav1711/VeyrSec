"""Single-container process supervisor for Render's free web service (one public port, 512 MB).

FastAPI listens on 127.0.0.1:8000 (private); Next.js listens on $PORT and proxies /api to it. Either process dying stops the
other and exits non-zero so Render restarts the service; SIGTERM (a deploy or restart) is forwarded to both for a clean stop."""
import json
import os
import signal
import subprocess
import sys
import time

env = dict(os.environ)
if not env.get("VEYRSEC_ALLOWED_ORIGINS") and env.get("RENDER_EXTERNAL_URL"):
    env["VEYRSEC_ALLOWED_ORIGINS"] = json.dumps([env["RENDER_EXTERNAL_URL"]])  # Render-provided public https origin
env.update(HOSTNAME="0.0.0.0", PORT=env.get("PORT", "10000"), API_INTERNAL_URL="http://127.0.0.1:8000")

procs = {
    "api": subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000",
                             "--no-proxy-headers", "--no-access-log"], cwd="/app/backend", env=env),
    "web": subprocess.Popen(["node", "server.js"], cwd="/app/web", env=env),
}


stopping = False


def stop(*_: object) -> None:
    for p in procs.values():
        if p.poll() is None:
            p.terminate()


def on_signal(*_: object) -> None:
    global stopping
    stopping = True  # a requested stop (deploy/restart) is a clean exit; a process dying by itself is not
    stop()


signal.signal(signal.SIGTERM, on_signal)
signal.signal(signal.SIGINT, on_signal)

code = None
while code is None:
    time.sleep(0.5)
    for name, p in procs.items():
        if p.poll() is not None:
            print(json.dumps({"event": "process_exit", "process": name, "code": p.returncode}), flush=True)
            code = p.returncode or 1  # a clean exit of either process is still a failure of the service
            break
stop()
deadline = time.time() + 20
for p in procs.values():
    try:
        p.wait(max(0.1, deadline - time.time()))
    except subprocess.TimeoutExpired:
        p.kill()
sys.exit(0 if stopping else code)
